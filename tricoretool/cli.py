"""
TriCoreTool CLI — command-line interface for headless operation.

Usage:
    python -m tricoretool                    # Launch GUI
    python -m tricoretool identify FILE      # Identify a binary
    python -m tricoretool scan FILE          # Run structural scanner
    python -m tricoretool patch FILE PATCH   # Apply a named patch
    python -m tricoretool diff STOCK TUNED   # Diff two binaries
    python -m tricoretool export-json FILE OUT  # Export JSON patch
"""

import argparse
import json
import os
import struct
import sys
from pathlib import Path


def _check_overwrite(path: str, force: bool = False) -> bool:
    """Check if output file exists. Returns True if OK to write."""
    if os.path.exists(path) and not force:
        print(f"✗ Output file already exists: {path}")
        print("  Use -f/--force to overwrite.")
        return False
    return True


def _load_image(path: str) -> bytes:
    """The flash image for ``path``: raw .bin/.MPC as-is, .sgo unpacked,
    .frf decrypted (via PatchEngine.load, like the GUI)."""
    from tricoretool.patch_engine import PatchEngine
    engine = PatchEngine()
    engine.load(path)
    return bytes(engine.data)


def _safe_stdio() -> None:
    """Don't crash on ✓/⚠/→ when output is redirected to a non-UTF-8 stream
    (e.g. a Windows pipe or file using cp1252) — that used to abort commands
    before they saved their output."""
    for stream in (sys.stdout, sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if enc != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except (ValueError, OSError):
                pass


def _check_tricore(data: bytes, warn_only: bool = False) -> bool:
    """Check if file is TriCore. Returns True if OK, prints warning if not."""
    from tricoretool.identify import identify_rom
    info = identify_rom(data)
    if info.variant and not info.variant.is_tricore:
        print(f"⚠  This is a {info.variant.name} ({info.variant.processor.value}) file.")
        print("   TriCoreTool can identify but cannot patch non-TriCore ECUs.")
        if info.variant.notes:
            print(f"   {info.variant.notes[:120]}")
        if not warn_only:
            return False
    return True


def cmd_identify(args):
    """Identify a binary file."""
    from tricoretool.patch_engine import PatchEngine

    engine = PatchEngine()
    engine.load(args.file)
    print(engine.auto_report())

    # Additional TriCore check (on the unpacked image for .sgo/.frf)
    _check_tricore(bytes(engine.data), warn_only=True)


def cmd_scan(args):
    """Run the structural scanner."""
    from tricoretool.patch_engine import PatchEngine
    from tricoretool.scanner import print_scan_results

    engine = PatchEngine()
    engine.load(args.file)

    data = bytes(engine.data)
    if not _check_tricore(data, warn_only=True):
        print("   Scanner results may not be accurate for non-TriCore files.\n")

    results = engine.scan()
    print(print_scan_results(results))


def cmd_patch(args):
    """Apply a named patch set."""
    from tricoretool.patch_engine import PatchEngine

    engine = PatchEngine()
    engine.load(args.file)

    if args.list:
        patches = engine.available_patches()
        if not patches:
            print("No patches available for this binary.")
            return
        print("Available patch sets:")
        for name, ps in patches.items():
            status = "✓" if ps.confirmed else "?"
            print(f"  [{status}] {name}: {ps.name} ({len(ps.patches)} patches)")
        return

    if not args.patch_name:
        print("Specify a patch name, or use --list to see available patches.")
        return

    result = engine.apply_patchset(args.patch_name)
    if result.success:
        print(f"✓ Applied {result.patches_applied} patches")

        if args.fix_checksums:
            print("Correcting checksums...")
            cs_status = engine.fix_checksums()
            print(f"✓ Checksums: {cs_status.corrected} corrected, "
                  f"{cs_status.valid_after}/{cs_status.total_structures} valid")

        out = args.output or args.file + ".patched"
        if not _check_overwrite(out, getattr(args, 'force', False)):
            return
        engine.save(out)
        print(f"✓ Saved to {out}")
    else:
        print(f"✗ Failed: {result.patches_failed} errors")
        for e in result.errors:
            print(f"  {e}")
        sys.exit(1)


def cmd_diff(args):
    """Diff two binaries and generate patch report."""

    from tricoretool.patch_engine import (
        diff_binaries,
        diff_to_patchset,
        export_json,
    )

    with open(args.stock, "rb") as f:
        stock = f.read()
    with open(args.tuned, "rb") as f:
        tuned = f.read()

    if len(stock) != len(tuned):
        print(f"✗ Size mismatch: stock={len(stock):,}, tuned={len(tuned):,}")
        sys.exit(1)

    regions = diff_binaries(stock, tuned)
    total = sum(r.length for r in regions)

    print(f"Stock: {Path(args.stock).name} ({len(stock):,} bytes)")
    print(f"Tuned: {Path(args.tuned).name} ({len(tuned):,} bytes)")
    print(f"Diff:  {len(regions)} regions, {total:,} bytes changed")

    if args.analyze:
        _print_diff_analysis(regions, stock, tuned)

    if args.verbose and not args.analyze:
        for i, r in enumerate(regions):
            if r.length <= 4:
                sv = int.from_bytes(r.original, "little")
                mv = int.from_bytes(r.modified, "little")
                print(f"  R{i+1:>3d}  0x{r.offset:06X}  {r.length}B  {sv} → {mv}")
            else:
                print(f"  R{i+1:>3d}  0x{r.offset:06X}  {r.length}B  {r.original[:8].hex().upper()}… → {r.modified[:8].hex().upper()}…")

    if args.json:
        if not _check_overwrite(args.json, getattr(args, 'force', False)):
            return
        ps = diff_to_patchset(stock, tuned, name=f"{Path(args.stock).stem} diff")
        data = export_json(ps)
        with open(args.json, "w") as f:
            json.dump(data, f, indent=2)
        print(f"✓ JSON patch saved to {args.json} ({len(ps.patches)} patches)")


def _classify_change(offset, size, stock_bytes, tuned_bytes):
    """Classify a diff region by type."""
    if size == 1:
        sv, tv = stock_bytes[0], tuned_bytes[0]
        if 100 <= sv <= 140 and 100 <= tv <= 140:
            return "LAMBDA", f"{sv} → {tv} (λ={sv/128:.3f} → {tv/128:.3f})"
        return "CONST_8b", f"{sv} → {tv}"

    if size == 2:
        sv = struct.unpack_from("<H", stock_bytes, 0)[0]
        tv = struct.unpack_from("<H", tuned_bytes, 0)[0]
        if 15000 <= sv <= 35000 or 15000 <= tv <= 35000:
            return "SPEED_LIMITER", f"{sv/100:.1f} → {tv/100:.1f} km/h"
        if 5000 <= sv <= 9000 and 5000 <= tv <= 9000:
            return "REV_LIMITER", f"{sv} → {tv} RPM"
        if 800 <= sv <= 3500 and 800 <= tv <= 3500:
            return "BOOST_POINT", f"{sv} → {tv} mbar (Δ{tv-sv:+d})"
        if 2000 <= sv <= 5500 and 2000 <= tv <= 5500:
            return "TORQUE_POINT", f"{sv/10:.0f} → {tv/10:.0f} Nm"
        return "CONST_16b", f"{sv} → {tv}"

    if size == 4:
        sv = struct.unpack_from("<I", stock_bytes, 0)[0]
        tv = struct.unpack_from("<I", tuned_bytes, 0)[0]
        # Check for doubled uint16 (rev limiter pattern)
        sv_lo = sv & 0xFFFF
        sv_hi = (sv >> 16) & 0xFFFF
        tv_lo = tv & 0xFFFF
        tv_hi = (tv >> 16) & 0xFFFF
        if sv_lo == sv_hi and tv_lo == tv_hi and 4000 <= sv_lo <= 9500:
            return "REV_LIMITER", f"{sv_lo} → {tv_lo} RPM (doubled)"
        # Check for doubled speed limiter
        if sv_lo == sv_hi and tv_lo == tv_hi and 15000 <= sv_lo <= 35000:
            return "SPEED_LIMITER", f"{sv_lo/100:.1f} → {tv_lo/100:.1f} km/h (doubled)"
        # Check for IEEE float
        import struct as _s
        try:
            sf = _s.unpack_from("<f", stock_bytes, 0)[0]
            tf = _s.unpack_from("<f", tuned_bytes, 0)[0]
            if 0.01 < abs(sf) < 1e6 and 0.01 < abs(tf) < 1e6:
                return "FLOAT_CONST", f"{sf:.4f} → {tf:.4f}"
        except Exception:
            pass
        return "CONST_32b", f"0x{sv:08X} → 0x{tv:08X}"

    if size >= 8 and size % 2 == 0:
        n = min(size, 32) // 2
        sv16 = [struct.unpack_from("<H", stock_bytes, j*2)[0] for j in range(n)]
        tv16 = [struct.unpack_from("<H", tuned_bytes, j*2)[0] for j in range(n)]
        s_min, s_max = min(sv16), max(sv16)
        if 800 <= s_min and s_max <= 3500:
            return "BOOST_MAP", f"{size//2}pts {s_min}-{s_max}→{min(tv16)}-{max(tv16)} mbar"
        if 2000 <= s_min and s_max <= 5500:
            return "TORQUE_MAP", f"{size//2}pts {s_min/10:.0f}-{s_max/10:.0f} Nm"
        if s_max <= 500:
            si8 = [struct.unpack_from("b", stock_bytes, j)[0] for j in range(min(size, 16))]
            if all(-30 <= v <= 100 for v in si8):
                return "IGNITION_MAP", f"{size}B {min(si8)/2:.0f}°–{max(si8)/2:.0f}°"
        if 1000 <= s_min and s_max <= 10000:
            return "RPM_TABLE", f"{size//2}pts {s_min}-{s_max}"

    return f"DATA_{size}B", ""


def _print_diff_analysis(regions, stock, tuned):
    """Print classified diff analysis."""
    from collections import defaultdict

    groups = defaultdict(list)
    for r in regions:
        cat, detail = _classify_change(r.offset, r.length, r.original, r.modified)
        groups[cat].append({"addr": r.offset, "size": r.length, "detail": detail})

    # Post-classify: detect strided patterns in CONST_8b groups
    if "CONST_8b" in groups and len(groups["CONST_8b"]) >= 5:
        items = groups["CONST_8b"]
        addrs = [c["addr"] for c in items]
        # Check for regular stride
        if len(addrs) >= 3:
            strides = [addrs[i+1] - addrs[i] for i in range(len(addrs)-1)]
            from collections import Counter
            stride_counts = Counter(strides)
            most_common_stride, count = stride_counts.most_common(1)[0]
            if count >= len(strides) * 0.6 and most_common_stride in (16, 32, 24):
                # Reclassify as torque request map modification
                strided = [c for i, c in enumerate(items)
                          if i == 0 or addrs[i] - addrs[i-1] == most_common_stride]
                if len(strided) >= 5:
                    groups["TORQUE_REQUEST_MOD"] = strided
                    groups["CONST_8b"] = [c for c in items if c not in strided]
                    if not groups["CONST_8b"]:
                        del groups["CONST_8b"]

    print(f"\n{'─'*60}")
    print("  CALIBRATION CHANGE ANALYSIS")
    print(f"{'─'*60}")

    # Print in logical order
    order = ["SPEED_LIMITER", "REV_LIMITER", "BOOST_POINT", "BOOST_MAP",
             "TORQUE_POINT", "TORQUE_MAP", "TORQUE_REQUEST_MOD", "LAMBDA",
             "IGNITION_MAP", "FLOAT_CONST", "RPM_TABLE"]
    seen = set()

    for cat in order:
        if cat not in groups:
            continue
        seen.add(cat)
        items = groups[cat]
        total_bytes = sum(c["size"] for c in items)
        print(f"\n  ■ {cat}: {len(items)} changes, {total_bytes} bytes")
        for c in items[:6]:
            d = f": {c['detail']}" if c['detail'] else ""
            print(f"    0x{c['addr']:06X} ({c['size']:>4d}B){d}")
        if len(items) > 6:
            print(f"    ... +{len(items)-6} more")

    # Remaining categories
    for cat in sorted(groups.keys()):
        if cat in seen:
            continue
        items = groups[cat]
        total_bytes = sum(c["size"] for c in items)
        print(f"\n  ■ {cat}: {len(items)} changes, {total_bytes} bytes")
        for c in items[:4]:
            d = f": {c['detail']}" if c['detail'] else ""
            print(f"    0x{c['addr']:06X} ({c['size']:>4d}B){d}")
        if len(items) > 4:
            print(f"    ... +{len(items)-4} more")


def cmd_checksum(args):
    """Scan for checksum blocks and optionally correct."""
    from tricoretool.checksum_correction import correct_checksums, verify_checksums

    data = _load_image(args.file)

    status = verify_checksums(data)
    print(f"Blocks: {status.total_blocks}")
    print(f"Checksums: {status.valid_before}/{status.total_structures} valid")
    for d in status.details:
        print(f"  {d}")

    if hasattr(args, 'fix') and args.fix:
        if status.valid_before == status.total_structures:
            print("\nAll checksums already valid — no correction needed.")
            return

        data = bytearray(data)
        result = correct_checksums(data, args.output or args.file + ".corrected")
        print(f"\nCorrected: {result.corrected} checksums")
        print(f"Valid after: {result.valid_after}/{result.total_structures}")
        if result.output_path:
            print(f"Saved to: {result.output_path}")


def cmd_export_json(args):
    """Export modifications as JSON patch."""
    from tricoretool.patch_engine import PatchEngine

    engine = PatchEngine()
    engine.load(args.file)

    if engine.original == engine.data:
        print("No modifications to export.")
        return

    engine.save_json_patch(args.output)
    print(f"✓ JSON patch saved to {args.output}")


def cmd_sgo_extract(args):
    """Extract raw BIN from SGO container(s)."""
    from pathlib import Path

    from tricoretool.sgo_unpack import extract_sgo_to_file

    inputs = []
    path = Path(args.file)
    if path.is_dir():
        inputs = sorted(path.glob("*.sgo"))
        if not inputs:
            print(f"No .sgo files found in {path}")
            return
        print(f"Batch mode: {len(inputs)} SGO files in {path}\n")
    else:
        inputs = [path]

    successes = 0
    failures = 0
    if args.output:
        Path(args.output).mkdir(parents=True, exist_ok=True)

    for sgo_path in inputs:
        out_dir = args.output if args.output else str(sgo_path.parent)
        out_name = sgo_path.stem + ".bin"
        out_path = str(Path(out_dir) / out_name)

        result = extract_sgo_to_file(str(sgo_path), out_path,
                                     verbose=not args.quiet)
        if result:
            successes += 1
            if args.identify:
                from tricoretool.identify import identify_rom
                with open(result, "rb") as f:
                    data = f.read()
                info = identify_rom(data)
                variant = info.variant.name if info.variant else "unknown"
                pn = info.vag_part_number or "?"
                print(f"    → {variant}, PN: {pn}")
        else:
            failures += 1
        if not args.quiet:
            print()

    if len(inputs) > 1:
        print(f"Done: {successes} extracted, {failures} failed "
              f"(of {len(inputs)} total)")


def cmd_dtc(args):
    """DTC switch analysis and patching."""
    from tricoretool.dtc_patches import (
        SWAP_PRESETS,
        classify_dtc_blocks,
        diff_dtc_blocks,
        dtc_all_off,
        dtc_enable_blocks_off,
        dtc_swap_kit,
    )
    from tricoretool.patch_engine import PatchEngine

    engine = PatchEngine()
    engine.load(args.file)

    analysis = classify_dtc_blocks(bytes(engine.data))

    print(f"DTC Analysis: {args.file}")
    print(f"  Variant: {engine.rom_info.variant.name if engine.rom_info and engine.rom_info.variant else '?'}")
    print(f"  PN: {engine.rom_info.vag_part_number if engine.rom_info else '?'}")
    print()

    if analysis.primary_block:
        b = analysis.primary_block
        print("Primary DFC Table:")
        print(f"  Address: 0x{b.address:06X}  Length: {b.length}B")
        print(f"  Enabled: {b.enabled_count}  Disabled: {b.disabled_count}  "
              f"({b.ratio:.0%} active)")

    if analysis.secondary_block:
        b = analysis.secondary_block
        print("\nSecondary DFC Table:")
        print(f"  Address: 0x{b.address:06X}  Length: {b.length}B")
        print(f"  Enabled: {b.enabled_count}  Disabled: {b.disabled_count}")

    if analysis.enable_blocks:
        print(f"\nDiagnostic Enable Blocks ({len(analysis.enable_blocks)}):")
        for b in analysis.enable_blocks:
            disabled = [i for i, v in enumerate(b.switches) if v == 0]
            d_str = f", {len(disabled)} disabled" if disabled else " (all ON)"
            print(f"  0x{b.address:06X}: {b.length}B{d_str}")

    total_active = sum(b.enabled_count for b in analysis.all_blocks)
    total_bytes = sum(b.length for b in analysis.all_blocks)
    print(f"\nTotal: {len(analysis.all_blocks)} blocks, "
          f"{total_bytes} switches ({total_active} active)")

    if not analysis.all_blocks:
        print("\nNo DFC blocks found in calibration area.")
        return

    # Apply preset if requested
    if args.preset:
        preset_name = args.preset.upper()
        if preset_name == "ALL_OFF":
            result = dtc_all_off(engine.data, analysis)
        elif preset_name == "EMISSIONS_OFF":
            result = dtc_enable_blocks_off(engine.data, analysis)
        elif preset_name in ("SWAP_KIT", "SWAP"):
            result = dtc_swap_kit(engine.data, analysis)
        else:
            print(f"\nUnknown preset: {args.preset}")
            print("Available presets:")
            for key, info in SWAP_PRESETS.items():
                print(f"  {key:<16s} {info['description']}")
            return

        print(f"\n{result.description}")
        for w in result.warnings:
            print(f"  ⚠ {w}")

        if result.success:
            # Fix checksums
            if args.fix_checksums:
                cs = engine.fix_checksums()
                print(f"\n  Checksums: {cs.valid_after}/{cs.total_structures} valid")

            out = args.output or args.file.replace(".bin", "_dtc_off.bin").replace(
                ".sgo", "_dtc_off.bin").replace(".MPC", "_dtc_off.MPC")
            engine.save(out)
            print(f"  Saved: {out}")

    elif args.kill_all:
        # Legacy flag — same as --preset ALL_OFF
        result = dtc_swap_kit(engine.data, analysis)
        print(f"\n{result.description}")
        for w in result.warnings:
            print(f"  ⚠ {w}")

        out = args.output or args.file.replace(".bin", "_dtc_off.bin").replace(
            ".sgo", "_dtc_off.bin")
        engine.save(out)
        print(f"  Saved: {out}")

    elif args.diff:
        # Diff DTC blocks against another binary
        with open(args.diff, "rb") as f:
            other = f.read()
        diffs = diff_dtc_blocks(bytes(engine.data), other)
        if not diffs:
            print("\nNo DFC differences found.")
        else:
            print(f"\nDFC Differences ({len(diffs)} switches changed):")
            newly_off = [d for d in diffs if d.now_disabled]
            newly_on = [d for d in diffs if d.now_enabled]
            if newly_off:
                print(f"  Newly disabled ({len(newly_off)}):")
                for d in newly_off[:20]:
                    print(f"    DFC[{d.index:3d}]: ON → OFF")
                if len(newly_off) > 20:
                    print(f"    ... and {len(newly_off) - 20} more")
            if newly_on:
                print(f"  Newly enabled ({len(newly_on)}):")
                for d in newly_on[:20]:
                    print(f"    DFC[{d.index:3d}]: OFF → ON")

    elif args.show_switches:
        block = analysis.primary_block
        if not block:
            print("\nNo primary DFC block found.")
            return

        print(f"\nDFC switches at 0x{block.address:06X} ({block.length} entries):")
        print(f"  {'Index':<8s} {'Offset':<10s} {'State'}")
        print(f"  {'-'*35}")
        for i in range(min(block.length, args.max_show)):
            addr = block.address + i
            val = block.switches[i]
            state = "ON " if val == 1 else "OFF"
            print(f"  [{i:4d}]   0x{addr:06X}   {state}")
        if block.length > args.max_show:
            print(f"  ... ({block.length - args.max_show} more, "
                  f"use --max-show to increase)")
    else:
        print("\nUse --preset SWAP_KIT to disable all DTCs for engine swap")
        print("Use --show-switches to list individual DFC entries")
        print("Use --diff OTHER.bin to compare DFC tables")


def cmd_swap(args):
    """Engine/chassis swap profiles and patching."""
    from tricoretool.swap_profiles import (
        SWAP_PROFILES,
        get_swap_profile,
        list_swap_profiles,
    )

    if args.list:
        print("Available swap profiles:\n")
        for name, desc in list_swap_profiles().items():
            print(f"  {name:<25s} {desc}")
        return

    if args.profile:
        profile = get_swap_profile(args.profile)
        if not profile:
            print(f"Unknown profile: {args.profile}")
            print(f"Available: {', '.join(SWAP_PROFILES.keys())}")
            return

        print(f"{'='*60}")
        print(f"  {profile.name}")
        print(f"  Difficulty: {profile.difficulty.value}")
        print(f"{'='*60}")
        print(f"\n{profile.description}\n")
        print(f"Source ECU: {profile.source_ecu_variant} ({profile.source_ecu_pn_pattern})")
        print(f"Source engine: {profile.source_engine}")
        print(f"Source trans: {profile.source_trans.value} → Target: {profile.target_trans.value}")
        print(f"Target chassis: {profile.target_chassis}")

        print(f"\nPatches ({len(profile.patches)}):")
        for i, p in enumerate(profile.patches, 1):
            status = "✓" if p.verified else "?"
            print(f"\n  [{status}] Step {i}: {p.name} [{p.category}]")
            print(f"      {p.description.split(chr(10))[0]}")
            if p.tricoretool_command:
                print(f"      Command: {p.tricoretool_command}")
            if p.manual_steps:
                for line in p.manual_steps.split('\n')[:3]:
                    print(f"      {line}")

        if profile.can_bus_notes:
            print("\nCAN Bus Notes:")
            for line in profile.can_bus_notes.split('\n'):
                print(f"  {line}")
        if profile.wiring_notes:
            print("\nWiring Notes:")
            for line in profile.wiring_notes.split('\n'):
                print(f"  {line}")
        if profile.known_issues:
            print("\nKnown Issues:")
            for line in profile.known_issues.split('\n'):
                print(f"  ⚠ {line}")
        return

    if args.apply:
        profile = get_swap_profile(args.apply)
        if not profile:
            print(f"Unknown profile: {args.apply}")
            return
        if not args.file:
            print("Specify a binary file to patch: tricoretool swap --apply PROFILE file.bin")
            return

        from tricoretool.checksum_correction import correct_checksums
        from tricoretool.dtc_patches import classify_dtc_blocks, dtc_swap_kit
        from tricoretool.patch_engine import PatchEngine

        engine = PatchEngine()
        engine.load(args.file)

        print(f"Applying swap profile: {profile.name}")
        print(f"  Loaded: {engine.rom_info.vag_part_number}")

        # Apply DTC swap kit
        analysis = classify_dtc_blocks(bytes(engine.data))
        result = dtc_swap_kit(engine.data, analysis)
        print(f"  DTC swap kit: {result.dtcs_disabled} DTCs disabled")

        # Fix checksums
        cs = correct_checksums(engine.data)
        print(f"  Checksums: {cs.valid_after}/{cs.total_structures} valid")

        out = args.output or args.file.replace(".bin", "_swap.bin").replace(
            ".MPC", "_swap.MPC").replace(".sgo", "_swap.bin")
        engine.save(out)
        print(f"  Saved: {out}")

        # Show remaining manual steps
        manual = [p for p in profile.patches if p.manual_steps and p.category != "DTC"]
        if manual:
            print("\n  Remaining manual steps:")
            for p in manual:
                print(f"    [{p.category}] {p.name}")
        return

    print("Usage:")
    print("  tricoretool swap --list                    # List profiles")
    print("  tricoretool swap --profile B6_TSI_TO_B7_25L  # Show profile details")
    print("  tricoretool swap --apply PROFILE file.bin  # Apply swap patches")


def _frf_decompress_blocks(frf_path: str) -> list:
    """
    Decompress all BCB blocks from an FRF.  Returns [(block_name, data), ...].
    Blocks that cannot be decompressed (AES-encrypted, unknown method) are skipped.
    """
    import binascii
    import xml.etree.ElementTree as ET

    from tricoretool.frf_extract import (
        _bcb_decompress,
        extract_odx_from_frf,
    )

    frf_data = open(frf_path, "rb").read()
    try:
        odx = extract_odx_from_frf(frf_data)
    except Exception:
        return []

    root = ET.fromstring(odx)

    fd_sizes: dict[str, int] = {}
    for db in root.findall(".//DATABLOCK"):
        ref = db.find(".//FLASHDATA-REF")
        seg = db.find(".//SEGMENT")
        if ref is not None and seg is not None:
            fd_sizes[ref.get("ID-REF", "")] = int(
                seg.findtext("UNCOMPRESSED-SIZE") or 0
            )

    blocks = []
    for fd in root.findall(".//FLASHDATA"):
        fd_id = fd.get("ID", "")
        dt = fd.findtext("DATA") or ""
        if len(dt) < 100:
            continue
        raw = binascii.unhexlify(dt)
        if raw[0] != 0x53:
            continue  # AES-encrypted or unknown — skip
        unc = fd_sizes.get(fd_id, 0)
        dec = bytes(_bcb_decompress(raw, unc))
        block_name = fd_id.split(".")[-1]
        blocks.append((block_name, dec))

    return blocks


def cmd_frf(args):
    """Decrypt FRF files and extract flash blocks."""
    import glob

    from tricoretool.frf_extract import process_frf

    files = []
    for path in args.files:
        if os.path.isdir(path):
            files.extend(sorted(glob.glob(os.path.join(path, "*.frf"))))
            files.extend(sorted(glob.glob(os.path.join(path, "**", "*.frf"))))
        else:
            files.append(path)

    if not files:
        print("No FRF files found.")
        return

    out_dir = args.output or "frf_output"
    do_scan = getattr(args, "scan", False)

    for frf_path in files:
        name = os.path.basename(frf_path)

        # Decompress BCB blocks (method 0x11 / 0x2A)
        blocks = _frf_decompress_blocks(frf_path)

        if blocks:
            total = sum(len(d) for _, d in blocks)
            print(f"  ✓ {name}: {len(blocks)} blocks, {total:,} bytes decompressed")

            # Save largest block as .bin (primary flash image)
            os.makedirs(out_dir, exist_ok=True)
            largest_name, largest_data = max(blocks, key=lambda x: len(x[1]))
            bin_name = name.replace(".frf", ".bin").replace("FL_", "")
            out_path = os.path.join(out_dir, bin_name)
            with open(out_path, "wb") as f:
                f.write(largest_data)
            print(f"    Saved: {out_path} (largest block: {largest_name})")

            # Block-aware scan
            if do_scan:
                from tricoretool.scanner import scan_frf_blocks
                results = scan_frf_blocks(blocks)
                print(f"    Speed: {len(results.speed_limiters)}, "
                      f"Rev: {len(results.rev_limiters)}, "
                      f"AOUV: {len(results.aouv_blocks)}, "
                      f"DTC: {len(results.dtc_blocks)}")
                for s in results.speed_limiters:
                    print(f"      → {s.description}")
                for r in results.rev_limiters:
                    print(f"      → {r.description}")
        else:
            # Fallback: show block metadata without decompression
            result = process_frf(frf_path)
            if result.success:
                methods = set(f"0x{b.encrypt_method:02X}"
                              for b in result.blocks if b.encrypt_method)
                total_kb = sum(len(b.data) for b in result.blocks) // 1024
                print(f"  ○ {name}: {len(result.blocks)} blocks "
                      f"({total_kb}KB raw), methods={sorted(methods) or ['none']}"
                      f" — AES key unknown")
            else:
                print(f"  ✗ {name}: {result.error or 'extraction failed'}")

    print(f"\nOutput: {out_dir}/")


def cmd_preset(args):
    """Apply standalone ECU presets."""
    from tricoretool.standalone_presets import PRESETS, list_presets

    if args.list:
        print("Available standalone presets:\n")
        for key, name, category in list_presets():
            preset = PRESETS[key]
            n_params = len(preset.params)
            reqs = f" (requires: {', '.join(preset.requires)})" if preset.requires else ""
            print(f"  {key:<22s} {name}")
            print(f"  {'':22s} {preset.description[:70]}")
            print(f"  {'':22s} {n_params} params, category: {category}{reqs}")
            print()
        return

    if not args.file or not args.apply:
        print("Usage: tricoretool preset FILE --apply PRESET [PRESET ...]")
        print("       tricoretool preset --list")
        return

    # Load binary (supports .bin, .sgo, .frf)
    from tricoretool.patch_engine import PatchEngine
    engine = PatchEngine()
    try:
        info = engine.load(args.file)
    except Exception as e:
        print(f"  ✗ Load failed: {e}")
        return

    variant = info.variant.name if info.variant else "Unknown"
    print(f"  Loaded: {os.path.basename(args.file)} ({len(engine.data):,} bytes) — {variant}")

    from tricoretool.preset_engine import apply_preset, format_apply_result

    for key in args.apply:
        if key not in PRESETS:
            print(f"  ✗ Unknown preset: {key}")
            print(f"    Available: {', '.join(PRESETS.keys())}")
            continue

        preset = PRESETS[key]
        # Check prerequisites
        for req in preset.requires:
            if req not in args.apply:
                print(f"  ⚠ {preset.name} requires '{req}' — adding automatically")
                args.apply.append(req)

        result = apply_preset(engine.data, preset, raise_factor=args.factor)
        print(format_apply_result(result))
        print()

    if args.fix_checksums:
        from tricoretool.checksum_correction import correct_checksums
        cs = correct_checksums(engine.data)
        print(f"  Checksums: {cs.valid_after}/{cs.total_structures} valid")

    out_path = args.output or args.file + ".patched.bin"
    with open(out_path, "wb") as f:
        f.write(engine.data)
    print(f"  ✓ Saved: {out_path}")


def cmd_cal(args):
    """Apply calibration patches (speed/rev/torque/boost)."""
    from tricoretool.cal_patches import AVAILABLE_PATCHES
    from tricoretool.checksum_correction import correct_checksums

    if args.list:
        print("Available calibration patches:")
        for name, info in AVAILABLE_PATCHES.items():
            print(f"  {name:<20s} {info['description']}")
            print(f"  {'':20s} Parameter: {info['parameter']}")
            print(f"  {'':20s} Verified: {', '.join(info['verified'])}")
        return

    if not args.file:
        print("Specify input file, or use --list to see patches.")
        return

    data = bytearray(_load_image(args.file))

    if not _check_tricore(bytes(data)):
        print("   Use 'tricoretool identify' to see file details.")
        return

    applied = []

    if args.speed is not None:
        ok, desc, _, _ = AVAILABLE_PATCHES["SPEED_LIMITER"]["function"](data, args.speed)
        print(f"  {'✓' if ok else '✗'} {desc}")
        if ok:
            applied.append("speed")

    if args.rev is not None:
        ok, desc, _, _ = AVAILABLE_PATCHES["REV_LIMITER"]["function"](data, args.rev)
        print(f"  {'✓' if ok else '✗'} {desc}")
        if ok:
            applied.append("rev")

    if args.torque is not None:
        ok, desc, _, _ = AVAILABLE_PATCHES["TORQUE_REQUEST"]["function"](data, args.torque)
        print(f"  {'✓' if ok else '✗'} {desc}")
        if ok:
            applied.append("torque")

    if args.boost is not None:
        ok, desc, _, _ = AVAILABLE_PATCHES["BOOST_TARGET"]["function"](data, args.boost)
        print(f"  {'✓' if ok else '✗'} {desc}")
        if ok:
            applied.append("boost")

    if not applied:
        print("No patches applied. Use --speed, --rev, --torque, --boost.")
        return

    if args.fix_checksums:
        result = correct_checksums(data)
        print(f"  ✓ Checksums: {result.valid_after}/{result.total_structures} valid")

    out = args.output or args.file.rsplit(".", 1)[0] + "_patched.bin"
    if not _check_overwrite(out, getattr(args, 'force', False)):
        return
    with open(out, "wb") as f:
        f.write(data)
    print(f"  ✓ {len(applied)} patches applied, saved to {out}")


def main():
    _safe_stdio()
    parser = argparse.ArgumentParser(
        prog="tricoretool",
        description="TriCoreTool — Bosch MED17/ME17/EDC17 TriCore ECU toolkit",
    )
    parser.add_argument("--version", action="store_true", help="Show version")
    parser.add_argument("-f", "--force", action="store_true",
                        help="Overwrite output files without prompting")

    sub = parser.add_subparsers(dest="command")

    # identify
    p_id = sub.add_parser("identify", help="Identify a binary file")
    p_id.add_argument("file", help="Path to binary file")

    # scan
    p_scan = sub.add_parser("scan", help="Run structural scanner")
    p_scan.add_argument("file", help="Path to binary file")

    # patch
    p_patch = sub.add_parser("patch", help="Apply a patch set")
    p_patch.add_argument("file", help="Path to binary file")
    p_patch.add_argument("patch_name", nargs="?", help="Patch set name")
    p_patch.add_argument("--list", action="store_true", help="List available patches")
    p_patch.add_argument("-o", "--output", help="Output file path")
    p_patch.add_argument("--fix-checksums", action="store_true",
                         help="Correct checksums after patching (required for OBD flash)")

    # diff
    p_diff = sub.add_parser("diff", help="Diff two binaries")
    p_diff.add_argument("stock", help="Stock binary")
    p_diff.add_argument("tuned", help="Tuned binary")
    p_diff.add_argument("-v", "--verbose", action="store_true", help="Show all regions")
    p_diff.add_argument("-a", "--analyze", action="store_true",
        help="Classify changes by type (speed/rev/torque/boost/lambda/ignition)")
    p_diff.add_argument("--json", help="Export as JSON patch file")

    # checksum
    p_chk = sub.add_parser("checksum", help="Scan for checksum blocks")
    p_chk.add_argument("file", help="Path to binary file")
    p_chk.add_argument("--fix", action="store_true", help="Correct invalid checksums")
    p_chk.add_argument("-o", "--output", help="Output path for corrected binary")

    # sgo-extract
    p_sgo = sub.add_parser("sgo-extract",
                           help="Extract raw BIN from SGO container(s)")
    p_sgo.add_argument("file", help="SGO file or directory for batch mode")
    p_sgo.add_argument("-o", "--output", help="Output directory")
    p_sgo.add_argument("-q", "--quiet", action="store_true",
                       help="Suppress progress output")
    p_sgo.add_argument("--identify", action="store_true",
                       help="Identify each extracted binary")

    # dtc
    p_dtc = sub.add_parser("dtc",
                           help="DTC switch analysis and patching")
    p_dtc.add_argument("file", help="Binary or SGO file")
    p_dtc.add_argument("--preset", metavar="NAME",
                       help="Apply DTC preset: ALL_OFF, EMISSIONS_OFF, SWAP_KIT")
    p_dtc.add_argument("--kill-all", action="store_true",
                       help="(Legacy) Same as --preset SWAP_KIT")
    p_dtc.add_argument("--show-switches", action="store_true",
                       help="Show individual switch states in DFC block")
    p_dtc.add_argument("--max-show", type=int, default=200,
                       help="Max switches to display (default 200)")
    p_dtc.add_argument("--diff", metavar="OTHER",
                       help="Diff DFC blocks against another binary")
    p_dtc.add_argument("--fix-checksums", action="store_true",
                       help="Correct checksums after patching")
    p_dtc.add_argument("-o", "--output", help="Output file for modified binary")

    # swap
    p_swap = sub.add_parser("swap",
                            help="Engine/chassis swap profiles and patching")
    p_swap.add_argument("--list", action="store_true",
                        help="List available swap profiles")
    p_swap.add_argument("--profile", metavar="NAME",
                        help="Show details for a specific swap profile")
    p_swap.add_argument("--apply", metavar="NAME",
                        help="Apply swap profile patches to a binary")
    p_swap.add_argument("file", nargs="?", help="Binary file to patch")
    p_swap.add_argument("-o", "--output", help="Output file path")

    # ── cal: calibration patches ──
    p_cal = sub.add_parser("cal",
        help="Apply calibration patches (speed/rev/torque/boost)")
    p_cal.add_argument("--list", action="store_true",
        help="List available calibration patches")
    p_cal.add_argument("file", nargs="?", help="Binary file to patch")
    p_cal.add_argument("--speed", type=float, metavar="KMH",
        help="Set speed limiter (km/h)")
    p_cal.add_argument("--rev", type=int, metavar="RPM",
        help="Set rev limiter (RPM)")
    p_cal.add_argument("--torque", type=float, metavar="NM",
        help="Set WOT torque request (Nm)")
    p_cal.add_argument("--boost", type=int, metavar="MBAR",
        help="Set boost target peak (mbar)")
    p_cal.add_argument("--fix-checksums", action="store_true",
        help="Fix checksums after patching")
    p_cal.add_argument("-o", "--output", help="Output file path")

    # ── frf-extract: decrypt FRF files ──
    p_frf = sub.add_parser("frf-extract",
        help="Decrypt FRF files and extract flash blocks")
    p_frf.add_argument("files", nargs="+", help="FRF file(s) or directory")
    p_frf.add_argument("-o", "--output", help="Output directory (default: frf_output)")
    p_frf.add_argument("--scan", action="store_true",
        help="Scan decrypted binary for calibration maps")

    # ── preset: apply standalone presets ──
    p_preset = sub.add_parser("preset",
        help="Apply standalone ECU presets (VVT disable, torque unlimit, etc.)")
    p_preset.add_argument("--list", action="store_true",
        help="List available presets")
    p_preset.add_argument("file", nargs="?", help="Binary file to patch (.bin/.sgo/.frf)")
    p_preset.add_argument("--apply", nargs="+", metavar="PRESET",
        help="Preset(s) to apply (e.g. vvt_disable torque_unlimit)")
    p_preset.add_argument("--factor", type=float, default=1.2,
        help="Raise factor for torque/boost (default: 1.20 = +20%%)")
    p_preset.add_argument("--fix-checksums", action="store_true",
        help="Correct checksums after patching")
    p_preset.add_argument("-o", "--output", help="Output file path")

    args = parser.parse_args()

    if args.version:
        from tricoretool import __version__
        print(f"TriCoreTool v{__version__}")
        return

    if not args.command:
        # No command — launch GUI
        try:
            from tricoretool.gui import main as gui_main
            gui_main()
        except ImportError:
            parser.print_help()
        return

    commands = {
        "identify": cmd_identify,
        "scan": cmd_scan,
        "patch": cmd_patch,
        "diff": cmd_diff,
        "checksum": cmd_checksum,
        "sgo-extract": cmd_sgo_extract,
        "dtc": cmd_dtc,
        "swap": cmd_swap,
        "cal": cmd_cal,
        "frf-extract": cmd_frf,
        "preset": cmd_preset,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
