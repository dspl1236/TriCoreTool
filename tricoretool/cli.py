"""
TriCoreTool CLI — command-line interface for headless operation.

Usage:
    python -m tricoretool                    # Launch GUI
    python -m tricoretool identify FILE      # Identify a binary
    python -m tricoretool scan FILE          # Run structural scanner
    python -m tricoretool patch FILE PATCH   # Apply a named patch
    python -m tricoretool diff STOCK TUNED   # Diff two binaries
    python -m tricoretool export-xdf FILE    # Export XDF definition
    python -m tricoretool export-json FILE OUT  # Export JSON patch
"""

import argparse
import json
import struct
import sys
from pathlib import Path


def cmd_identify(args):
    """Identify a binary file."""
    from tricoretool.patch_engine import PatchEngine

    engine = PatchEngine()
    engine.load(args.file)
    print(engine.auto_report())


def cmd_scan(args):
    """Run the structural scanner."""
    from tricoretool.patch_engine import PatchEngine
    from tricoretool.scanner import print_scan_results

    engine = PatchEngine()
    engine.load(args.file)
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
        create_profile_from_diff, diff_binaries, export_json, diff_to_patchset,
    )
    from collections import Counter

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

    if args.verbose:
        for i, r in enumerate(regions):
            if r.length <= 4:
                sv = int.from_bytes(r.original, "little")
                mv = int.from_bytes(r.modified, "little")
                print(f"  R{i+1:>3d}  0x{r.offset:06X}  {r.length}B  {sv} → {mv}")
            else:
                print(f"  R{i+1:>3d}  0x{r.offset:06X}  {r.length}B  {r.original[:8].hex().upper()}… → {r.modified[:8].hex().upper()}…")

    if args.json:
        ps = diff_to_patchset(stock, tuned, name=f"{Path(args.stock).stem} diff")
        data = export_json(ps)
        with open(args.json, "w") as f:
            json.dump(data, f, indent=2)
        print(f"✓ JSON patch saved to {args.json} ({len(ps.patches)} patches)")


def cmd_export_xdf(args):
    """Export TunerPro XDF from confirmed profile."""
    from tricoretool.patch_engine import PatchEngine
    from tricoretool.xdf_parser import export_xdf

    engine = PatchEngine()
    engine.load(args.file)

    if not engine.profile:
        print("✗ No confirmed profile for this binary — cannot export XDF")
        sys.exit(1)

    xdf = export_xdf(engine.profile)
    out = args.output or Path(args.file).stem + ".xdf"
    with open(out, "w") as f:
        f.write(xdf)
    print(f"✓ XDF saved to {out} ({len(engine.profile.maps)} maps)")


def cmd_checksum(args):
    """Scan for checksum blocks and optionally correct."""
    from tricoretool.checksum_correction import verify_checksums, correct_checksums

    with open(args.file, "rb") as f:
        data = f.read()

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
    from tricoretool.sgo_unpack import extract_sgo_to_file
    from pathlib import Path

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


def main():
    parser = argparse.ArgumentParser(
        prog="tricoretool",
        description="TriCoreTool — Bosch MED17/ME17/EDC17 TriCore ECU toolkit",
    )
    parser.add_argument("--version", action="store_true", help="Show version")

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
    p_diff.add_argument("--json", help="Export as JSON patch file")

    # checksum
    p_chk = sub.add_parser("checksum", help="Scan for checksum blocks")
    p_chk.add_argument("file", help="Path to binary file")
    p_chk.add_argument("--fix", action="store_true", help="Correct invalid checksums")
    p_chk.add_argument("-o", "--output", help="Output path for corrected binary")

    # export-xdf
    p_xdf = sub.add_parser("export-xdf", help="Export TunerPro XDF")
    p_xdf.add_argument("file", help="Path to binary file")
    p_xdf.add_argument("-o", "--output", help="Output XDF file path")

    # sgo-extract
    p_sgo = sub.add_parser("sgo-extract",
                           help="Extract raw BIN from SGO container(s)")
    p_sgo.add_argument("file", help="SGO file or directory for batch mode")
    p_sgo.add_argument("-o", "--output", help="Output directory")
    p_sgo.add_argument("-q", "--quiet", action="store_true",
                       help="Suppress progress output")
    p_sgo.add_argument("--identify", action="store_true",
                       help="Identify each extracted binary")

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
        "export-xdf": cmd_export_xdf,
        "sgo-extract": cmd_sgo_extract,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
