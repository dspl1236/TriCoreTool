"""
Patch engine for MED17/ME17/EDC17 firmware modification.

Orchestrates the full workflow:
  1. Load binary → identify variant/SW version
  2. Look up confirmed profile OR run scanner
  3. Apply selected patches with safety validation
  4. Fix checksums after modification
  5. Export patched binary + patch report

Also provides:
  - diff_binaries(): Generate patches from stock→tuned binary comparison
  - export_json(): Export patches in EliasTuning-compatible JSON format
  - import_json(): Import patches from JSON
"""

import json
import struct
from dataclasses import dataclass, field
from pathlib import Path

from .cal_patches import CalPatch, PatchSet, PatchType
from .confirmed_profiles import (
    FirmwareProfile,
    get_profile,
)
from .identify import ROMInfo, identify_rom
from .scanner import ScanResults, scan_binary

# =============================================================================
# Binary diff → patch generation
# =============================================================================

@dataclass
class DiffRegion:
    """A contiguous region of changed bytes between two binaries."""
    offset: int
    length: int
    original: bytes
    modified: bytes
    comment: str = ""


def diff_binaries(stock: bytes, modified: bytes,
                  min_gap: int = 8) -> list[DiffRegion]:
    """
    Diff two binaries and produce a list of changed regions.

    Adjacent changes within `min_gap` bytes are merged into one region.
    This is how we reverse-engineer tunes: diff stock vs tuned, group
    the changes, then classify them as map modifications.

    Args:
        stock: Original/stock binary data
        modified: Tuned/modified binary data
        min_gap: Merge regions within this many bytes of each other

    Returns:
        List of DiffRegion with original and modified byte sequences
    """
    if len(stock) != len(modified):
        raise ValueError(
            f"Binary size mismatch: stock={len(stock)}, modified={len(modified)}"
        )

    # Find all changed byte positions
    changed = []
    for i in range(len(stock)):
        if stock[i] != modified[i]:
            changed.append(i)

    if not changed:
        return []

    # Group into contiguous regions (with merge gap)
    regions = []
    region_start = changed[0]
    region_end = changed[0]

    for pos in changed[1:]:
        if pos <= region_end + min_gap:
            region_end = pos
        else:
            regions.append((region_start, region_end))
            region_start = pos
            region_end = pos
    regions.append((region_start, region_end))

    # Build DiffRegion objects
    result = []
    for start, end in regions:
        length = end - start + 1
        result.append(DiffRegion(
            offset=start,
            length=length,
            original=stock[start:start + length],
            modified=modified[start:start + length],
        ))

    return result


def diff_to_patchset(stock: bytes, modified: bytes,
                     name: str = "Generated Patch",
                     variant: str = "",
                     sw_version: str = "",
                     min_gap: int = 8) -> PatchSet:
    """
    Generate a PatchSet from a binary diff.

    Each contiguous region of changes becomes a CalPatch.
    Large regions (maps) get multi-byte patches; single bytes get
    individual patches.
    """
    regions = diff_binaries(stock, modified, min_gap)

    patches = []
    for i, region in enumerate(regions):
        # For small changes (1-4 bytes), create typed patches
        if region.length <= 4:
            orig_val = int.from_bytes(region.original, "little")
            mod_val = int.from_bytes(region.modified, "little")

            # Try to classify the patch type from context
            patch_type = _classify_patch(region, stock)

            patches.append(CalPatch(
                name=f"Region {i+1} @ 0x{region.offset:06X}",
                patch_type=patch_type,
                offset=region.offset,
                size=region.length,
                original_value=orig_val,
                patched_value=mod_val,
                description=f"{region.length}-byte change",
                confirmed=True,  # We diff'd it ourselves
            ))
        else:
            # For larger regions, create one patch per element
            # (assume uint16 LE elements for calibration maps)
            for byte_off in range(0, region.length, 2):
                if byte_off + 2 > region.length:
                    # Odd trailing byte
                    orig_val = region.original[byte_off]
                    mod_val = region.modified[byte_off]
                    if orig_val == mod_val:
                        continue
                    patches.append(CalPatch(
                        name=f"Region {i+1} @ 0x{region.offset + byte_off:06X}",
                        patch_type=PatchType.BOOST_LIMIT,  # generic
                        offset=region.offset + byte_off,
                        size=1,
                        original_value=orig_val,
                        patched_value=mod_val,
                        confirmed=True,
                    ))
                else:
                    orig_val = struct.unpack_from("<H", region.original, byte_off)[0]
                    mod_val = struct.unpack_from("<H", region.modified, byte_off)[0]
                    if orig_val == mod_val:
                        continue
                    patches.append(CalPatch(
                        name=f"Region {i+1} @ 0x{region.offset + byte_off:06X}",
                        patch_type=_classify_patch(region, stock),
                        offset=region.offset + byte_off,
                        size=2,
                        original_value=orig_val,
                        patched_value=mod_val,
                        confirmed=True,
                    ))

    return PatchSet(
        name=name,
        description=f"Generated from binary diff: {len(regions)} regions, "
                    f"{len(patches)} individual changes",
        variant=variant,
        sw_version=sw_version,
        patches=patches,
        confirmed=True,
    )


def _classify_patch(region: DiffRegion, full_data: bytes) -> PatchType:
    """Attempt to classify a patch by its location and value patterns."""
    # Single-byte 0x01→0x00 or 0x00→0x01 = likely diagnostic switch
    if region.length == 1:
        if set(region.original + region.modified) <= {0x00, 0x01}:
            return PatchType.DTC_OFF

    # 2-byte value in speed limiter range
    if region.length == 2:
        orig = int.from_bytes(region.original, "little")
        mod = int.from_bytes(region.modified, "little")
        if 15000 <= orig <= 26000 and mod > orig:
            return PatchType.SPEED_LIMIT_OFF
        if 1500 <= orig <= 8000 and 1500 <= mod <= 8000:
            return PatchType.TORQUE_LIMIT

    return PatchType.BOOST_LIMIT  # Generic fallback


# =============================================================================
# JSON import/export (EliasTuning-compatible format)
# =============================================================================

def export_json(patchset: PatchSet, base_address: int = 0x80000000) -> dict:
    """
    Export a PatchSet to EliasTuning-compatible JSON format.

    Format:
    {
        "name": "Patch Name",
        "diffs": [
            {
                "comment": "Description",
                "addr": "0x80XXXXXX",
                "value_old": "AABB",
                "value_new": "CCDD"
            }
        ]
    }
    """
    diffs = []
    for p in patchset.patches:
        diffs.append({
            "comment": f"{p.name} — {p.description}" if p.description else p.name,
            "addr": f"0x{base_address + p.offset:08X}",
            "value_old": p.original_value.to_bytes(p.size, "little").hex().upper(),
            "value_new": p.patched_value.to_bytes(p.size, "little").hex().upper(),
        })

    return {
        "name": patchset.name,
        "variant": patchset.variant,
        "sw_version": patchset.sw_version,
        "description": patchset.description,
        "diffs": diffs,
    }


def import_json(data: dict, base_address: int = 0x80000000) -> PatchSet:
    """
    Import a PatchSet from EliasTuning-compatible JSON format.
    """
    patches = []
    for i, diff in enumerate(data.get("diffs", [])):
        addr = int(diff["addr"], 16) - base_address
        old_bytes = bytes.fromhex(diff["value_old"])
        new_bytes = bytes.fromhex(diff["value_new"])
        size = len(old_bytes)

        patches.append(CalPatch(
            name=diff.get("comment", f"Patch {i+1}"),
            patch_type=PatchType.BOOST_LIMIT,  # Unknown from JSON
            offset=addr,
            size=size,
            original_value=int.from_bytes(old_bytes, "little"),
            patched_value=int.from_bytes(new_bytes, "little"),
            description=f"Imported from JSON @ 0x{addr:06X}",
            confirmed=True,  # Trust the JSON source
        ))

    return PatchSet(
        name=data.get("name", "Imported Patch"),
        description=data.get("description", ""),
        variant=data.get("variant", ""),
        sw_version=data.get("sw_version", ""),
        patches=patches,
        confirmed=True,
    )


# =============================================================================
# Patch engine — full workflow
# =============================================================================

@dataclass
class PatchResult:
    """Result of applying patches to a binary."""
    success: bool
    patches_applied: int
    patches_failed: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checksum_fixed: bool = False


class PatchEngine:
    """
    Orchestrates the full patch workflow for MED17/ME17 binaries.

    Usage:
        engine = PatchEngine()
        engine.load("stock.bin")
        engine.identify()
        engine.apply_patchset("VMAX_275")
        engine.fix_checksums()
        engine.save("patched.bin")
    """

    def __init__(self):
        self.data: bytearray | None = None
        self.original: bytes | None = None  # Unmodified copy
        self.rom_info: ROMInfo | None = None
        self.profile: FirmwareProfile | None = None
        self.scan_results: ScanResults | None = None
        self._filename: str = ""

    @property
    def file_path(self) -> str:
        """Public access to the loaded file path."""
        return self._filename

    def load(self, path: str) -> ROMInfo:
        """
        Load a binary file and identify it.

        Transparently handles:
          - Raw BIN/MPC dumps (direct load)
          - VW FlashDaten SGO containers (auto-detects and extracts)
          - VW FRF firmware files (auto-decrypts AES+LZSS)
        """
        with open(path, "rb") as f:
            raw = f.read()

        # Auto-detect FRF files and decrypt
        if path.lower().endswith('.frf'):
            from .frf_extract import frf_to_binary
            binary = frf_to_binary(path)
            if binary:
                raw = binary
                self._frf_path = path
            else:
                raise ValueError(
                    "FRF decryption failed — check key or file format"
                )
        else:
            # Auto-detect SGO containers and extract PFLASH
            from .sgo_unpack import is_sgo_file, unpack_sgo
            if is_sgo_file(raw):
                result = unpack_sgo(raw)
                if result.success:
                    raw = result.binary
                    self._sgo_result = result
                else:
                    raise ValueError(
                        f"SGO extraction failed: {result.error}"
                    )

        self.original = raw
        self.data = bytearray(raw)
        self._filename = path

        self.rom_info = identify_rom(raw)

        # Try to find a confirmed profile
        if self.rom_info.vag_part_number:
            self.profile = get_profile(self.rom_info.vag_part_number)

        return self.rom_info

    def scan(self) -> ScanResults:
        """Run the structural scanner on the loaded binary."""
        if self.data is None:
            raise ValueError("No binary loaded")
        self.scan_results = scan_binary(bytes(self.data))
        return self.scan_results

    def available_patches(self) -> dict[str, PatchSet]:
        """Return all available patches for the loaded binary."""
        if self.profile:
            return self.profile.patches
        return {}

    def apply_patchset(self, patch_name: str) -> PatchResult:
        """Apply a named patch set from the confirmed profile."""
        if self.data is None:
            raise ValueError("No binary loaded")

        patches = self.available_patches()
        if patch_name not in patches:
            return PatchResult(
                success=False, patches_applied=0, patches_failed=0,
                errors=[f"Patch set '{patch_name}' not found. "
                        f"Available: {list(patches.keys())}"]
            )

        patchset = patches[patch_name]
        return self._apply(patchset)

    def apply_custom(self, patchset: PatchSet) -> PatchResult:
        """Apply a custom/imported PatchSet."""
        if self.data is None:
            raise ValueError("No binary loaded")
        return self._apply(patchset)

    def apply_speed_limiter(self, target_kmh: float) -> PatchResult:
        """
        Apply a speed limiter modification.

        Uses confirmed profile if available, otherwise falls back to the
        context-fingerprint scanner to auto-detect the speed limiter address.
        This works across all known MED17/ME17 firmware versions regardless
        of SW revision — the context fingerprint survives address shifts.
        """
        if self.data is None:
            raise ValueError("No binary loaded")

        # Try confirmed profile first
        if self.profile:
            vmax_map = None
            for m in self.profile.maps:
                if "VMAX" in m.name or "SPEED" in m.name:
                    vmax_map = m
                    break

            if vmax_map:
                current = struct.unpack_from("<H", self.data, vmax_map.offset)[0]
                target_raw = int(target_kmh * 100)
                patch = CalPatch(
                    name=f"Speed Limiter → {target_kmh:.0f} km/h",
                    patch_type=PatchType.SPEED_LIMIT_OFF,
                    offset=vmax_map.offset,
                    size=2,
                    original_value=current,
                    patched_value=target_raw,
                    description=f"Set speed limiter from {current/100:.1f} to {target_kmh:.1f} km/h",
                    confirmed=True,
                )
                patchset = PatchSet(
                    name=f"Vmax → {target_kmh:.0f}",
                    description=patch.description,
                    variant=self.profile.ecu_variant,
                    sw_version=self.profile.sw_version,
                    patches=[patch],
                    confirmed=True,
                )
                return self._apply(patchset)

        # Fallback: auto-detect via context-fingerprint scanner
        from .scanner import find_speed_limiter
        hits = find_speed_limiter(bytes(self.data))

        # Prefer confirmed (context fingerprint) hits
        ctx_hits = [h for h in hits if "context fingerprint" in h.description]
        best = ctx_hits[0] if ctx_hits else (hits[0] if hits else None)

        if not best:
            return PatchResult(
                success=False, patches_applied=0, patches_failed=0,
                errors=["Speed limiter not found by scanner. "
                        "This firmware may use an unsupported limiter format."]
            )

        current = struct.unpack_from("<H", self.data, best.offset)[0]
        target_raw = int(target_kmh * 100)
        confirmed = "context fingerprint" in best.description

        patch = CalPatch(
            name=f"Speed Limiter → {target_kmh:.0f} km/h",
            patch_type=PatchType.SPEED_LIMIT_OFF,
            offset=best.offset,
            size=2,
            original_value=current,
            patched_value=target_raw,
            description=f"Auto-detected speed limiter at 0x{best.offset:06X}: "
                        f"{current/100:.1f} → {target_kmh:.1f} km/h",
            confirmed=confirmed,
        )

        variant = self.rom_info.variant.name if self.rom_info and self.rom_info.variant else "unknown"
        patchset = PatchSet(
            name=f"Vmax → {target_kmh:.0f}",
            description=patch.description,
            variant=variant,
            sw_version="auto-detected",
            patches=[patch],
            confirmed=confirmed,
        )

        return self._apply(patchset)

    def _apply(self, patchset: PatchSet) -> PatchResult:
        """Internal: apply a PatchSet with validation."""
        applied = 0
        failed = 0
        errors = []
        warnings = []

        if not patchset.confirmed:
            warnings.append(
                f"PatchSet '{patchset.name}' is UNCONFIRMED — "
                "verify addresses manually before flashing!"
            )

        for patch in patchset.patches:
            try:
                patch.apply(self.data)
                applied += 1
            except ValueError as e:
                errors.append(str(e))
                failed += 1

        success = failed == 0 and applied > 0
        return PatchResult(
            success=success,
            patches_applied=applied,
            patches_failed=failed,
            errors=errors,
            warnings=warnings,
        )

    def diff_from_original(self) -> list[DiffRegion]:
        """Show what changed between the original binary and current state."""
        if self.original is None or self.data is None:
            return []
        return diff_binaries(self.original, bytes(self.data))

    def save(self, path: str, correct_checksums: bool = False) -> None:
        """Save the current (possibly patched) binary to disk.

        Args:
            path: Output file path
            correct_checksums: If True, correct all checksums before saving.
                Required for OBD flash. Bench flash (KTag/Kess) bypasses
                checksum verification so correction is optional.
        """
        if self.data is None:
            raise ValueError("No binary loaded")
        if correct_checksums:
            self.fix_checksums()
        with open(path, "wb") as f:
            f.write(self.data)

    def fix_checksums(self):
        """
        Correct all checksums in the loaded binary in-place.

        Uses ConnorHowell's medc17-checksum-tool (MIT license):
        - Two-pass: ADD32/ADD16 first, then CRC32
        - CRC32: RIPEMD-160 hash + Bleichenbacher RSA signature forging + GF(2) solve
        - Modifies self.data directly

        Returns ChecksumStatus with results.
        """
        if self.data is None:
            raise ValueError("No binary loaded")

        from .checksum_correction import correct_checksums
        self.data = bytearray(self.data)
        status = correct_checksums(self.data)
        return status

    def verify_checksums(self):
        """
        Verify all checksums in the loaded binary without modifying it.

        Returns ChecksumStatus with validation results.
        """
        if self.data is None:
            raise ValueError("No binary loaded")

        from .checksum_correction import verify_checksums
        return verify_checksums(bytes(self.data))

    def save_json_patch(self, path: str, name: str = "",
                        base_address: int = 0x80000000) -> None:
        """
        Save the current modifications as an EliasTuning-compatible JSON file.
        """
        regions = self.diff_from_original()
        if not regions:
            raise ValueError("No modifications to export")

        patchset = diff_to_patchset(
            self.original, bytes(self.data),
            name=name or f"TriCoreTool patch for {self._filename}",
            variant=self.rom_info.variant.name if self.rom_info and self.rom_info.variant else "",
            sw_version=self.rom_info.vag_part_number or "",
        )

        data = export_json(patchset, base_address)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    def summary(self) -> str:
        """Return a human-readable summary of the loaded binary and state."""
        lines = []
        if self.rom_info:
            info = self.rom_info
            lines.append(f"File: {self._filename}")
            lines.append(f"Size: {len(self.data):,} bytes")
            if info.variant:
                lines.append(f"Variant: {info.variant.name}")
            if info.vag_part_number:
                lines.append(f"VAG PN: {info.vag_part_number}")
            if self.profile:
                lines.append(f"Profile: CONFIRMED ({len(self.profile.patches)} patch sets)")
                for name, ps in self.profile.patches.items():
                    status = "✓" if ps.confirmed else "?"
                    lines.append(f"  [{status}] {name}: {ps.name}")
            else:
                lines.append("Profile: None (use scanner for map discovery)")

        if self.scan_results:
            sr = self.scan_results
            # Global registers
            if sr.global_registers:
                lines.append("\nGlobal Registers:")
                for gr in sr.global_registers:
                    lines.append(f"  {gr.name} = 0x{gr.value:08X}")
            # Speed limiter
            if sr.speed_limiters:
                lines.append(f"\nSpeed Limiter Candidates ({len(sr.speed_limiters)}):")
                for c in sr.speed_limiters:
                    val = struct.unpack_from("<H", self.data, c.offset)[0]
                    lines.append(f"  0x{c.offset:06X}: {val/100:.1f} km/h [{c.confidence}]")
            # Torque pairs
            high_tq = [c for c in sr.torque_limiters if c.confidence == "high"]
            if high_tq:
                lines.append(f"\nTorque Limiter Pairs ({len(high_tq)//2} found):")
                for c in high_tq:
                    lines.append(f"  0x{c.offset:06X}: {c.description[:60]}")

        mods = self.diff_from_original()
        if mods:
            total_bytes = sum(r.length for r in mods)
            lines.append(f"\nModifications: {len(mods)} regions, {total_bytes} bytes changed")

        return "\n".join(lines)

    def auto_report(self) -> str:
        """
        Generate a comprehensive analysis report for the loaded binary.

        Runs identification, scanner, and profile matching. Returns a
        formatted report suitable for display or saving to file.
        """
        if self.data is None:
            return "No binary loaded."

        lines = [
            "=" * 60,
            "  TriCoreTool Analysis Report",
            "=" * 60,
            "",
        ]

        # Identification
        info = self.rom_info
        lines.append("IDENTIFICATION")
        lines.append(f"  File:     {Path(self._filename).name}")
        lines.append(f"  Size:     {len(self.data):,} bytes ({len(self.data)//1024} KB)")
        if info:
            lines.append(f"  Variant:  {info.variant.name if info.variant else 'Unknown'}")
            lines.append(f"  VAG PN:   {info.vag_part_number or 'Not found'}")

        # Profile
        lines.append("")
        lines.append("PROFILE MATCH")
        if self.profile:
            p = self.profile
            lines.append("  Status:      CONFIRMED ✓")
            lines.append(f"  ECU:         {p.ecu_variant} ({p.processor})")
            lines.append(f"  SW Version:  {p.sw_version}")
            lines.append(f"  Description: {p.description[:70]}")
            lines.append(f"  Maps:        {len(p.maps)} confirmed addresses")
            lines.append(f"  Patch Sets:  {len(p.patches)} available")
        else:
            lines.append("  Status: No confirmed profile — scanner mode only")

        # Scanner results
        if not self.scan_results:
            self.scan()

        if self.scan_results:
            sr = self.scan_results
            lines.append("")
            lines.append("SCANNER RESULTS")

            if sr.speed_limiters:
                lines.append(f"  Speed Limiter: {len(sr.speed_limiters)} candidate(s)")
                for c in sr.speed_limiters:
                    val = struct.unpack_from("<H", self.data, c.offset)[0]
                    lines.append(f"    0x{c.offset:06X} = {val/100:.1f} km/h [{c.confidence}]")
            else:
                lines.append("  Speed Limiter: none found")

            high_tq = [c for c in sr.torque_limiters if c.confidence == "high"]
            if high_tq:
                lines.append(f"  Torque Pairs:  {len(high_tq)//2} confirmed pair(s)")
                for c in high_tq:
                    lines.append(f"    0x{c.offset:06X}: {c.description[:55]}")
            else:
                med_tq = [c for c in sr.torque_limiters if c.confidence == "medium"]
                lines.append(f"  Torque Pairs:  0 confirmed, {len(med_tq)} candidates")

        # Available patches
        patches = self.available_patches()
        if patches:
            lines.append("")
            lines.append("AVAILABLE PATCHES")
            for name, ps in patches.items():
                status = "✓ CONFIRMED" if ps.confirmed else "? UNCONFIRMED"
                lines.append(f"  {name:20s} [{status}] {ps.name}")
                lines.append(f"  {'':20s} {len(ps.patches)} patches — {ps.description[:50]}")

        # Checksum blocks
        from .checksum_correction import verify_checksums as _verify_cs
        cs_status = _verify_cs(bytes(self.data))
        if cs_status.total_structures > 0:
            lines.append("")
            lines.append(f"CHECKSUM BLOCKS: {cs_status.total_blocks} blocks, "
                         f"{cs_status.total_structures} structures "
                         f"({cs_status.valid_before} valid)")
            lines.append("  Bench flash (KTag/Kess) bypasses verification.")
            lines.append("  OBD flash: use --fix-checksums for correction.")

        lines.append("")
        lines.append("=" * 60)
        return "\n".join(lines)

    def generate_provisional_profile(self) -> PatchSet | None:
        """
        Generate a provisional speed limiter patch from scanner results.

        For unknown binaries without a confirmed profile, this creates
        a patchable speed limiter modification using the best scanner candidate.
        Returns None if no suitable candidate found.
        """
        if self.data is None:
            return None

        if not self.scan_results:
            self.scan()

        if not self.scan_results or not self.scan_results.speed_limiters:
            return None

        # Pick the best speed limiter candidate
        # Prefer 201.2 km/h (German stock limit), then highest score
        best = None
        for c in self.scan_results.speed_limiters:
            val = struct.unpack_from("<H", self.data, c.offset)[0]
            kmh = val / 100.0
            if best is None:
                best = c
            elif abs(kmh - 201.2) < 1.0:
                best = c
                break  # Exact German stock limit match

        if not best:
            return None

        current_val = struct.unpack_from("<H", self.data, best.offset)[0]

        return PatchSet(
            name="Speed Limiter (provisional, scanner-detected)",
            description=f"Scanner-detected speed limiter at 0x{best.offset:06X} "
                        f"({current_val / 100:.1f} km/h). NOT diff-validated — "
                        f"use with caution.",
            variant=self.rom_info.variant.name if self.rom_info and self.rom_info.variant else "",
            sw_version="scanner-provisional",
            patches=[
                CalPatch(
                    f"Speed Limiter @ 0x{best.offset:06X}",
                    PatchType.SPEED_LIMIT_OFF,
                    offset=best.offset,
                    size=2,
                    original_value=current_val,
                    patched_value=0x61A8,  # 25000 = 250 km/h default
                    description=f"Scanner-detected: {current_val / 100:.1f} → 250 km/h",
                    confirmed=True,  # Value validated against binary
                ),
            ],
            confirmed=False,  # Not diff-validated
        )


# =============================================================================
# Diff-to-profile pipeline
# =============================================================================

def create_profile_from_diff(stock_path: str, tuned_path: str,
                              profile_name: str = "") -> dict:
    """
    Create a complete firmware profile by diffing stock vs tuned binaries.

    This is the primary workflow for building new confirmed profiles:
    1. Load both binaries
    2. Identify the stock binary
    3. Diff to find all changes
    4. Classify regions (speed limiter, torque, ignition, etc.)
    5. Generate profile with confirmed patches

    Returns a dict with profile info, map candidates, and patches.
    """
    with open(stock_path, "rb") as f:
        stock = f.read()
    with open(tuned_path, "rb") as f:
        tuned = f.read()

    if len(stock) != len(tuned):
        raise ValueError(f"Size mismatch: stock={len(stock)}, tuned={len(tuned)}")

    # Identify
    info = identify_rom(stock)
    variant = info.variant.name if info.variant else "unknown"
    vag_pn = info.vag_part_number or "unknown"

    # Diff
    regions = diff_binaries(stock, tuned)
    total_bytes = sum(r.length for r in regions)

    # Classify regions
    classified = []
    for r in regions:
        cls = _auto_classify_region(r, stock)
        classified.append({
            "offset": r.offset,
            "length": r.length,
            "classification": cls,
            "stock_hex": r.original[:16].hex().upper(),
            "tuned_hex": r.modified[:16].hex().upper(),
        })

    # Generate full patchset
    patchset = diff_to_patchset(
        stock, tuned,
        name=profile_name or f"{vag_pn} tune diff",
        variant=variant,
        sw_version=vag_pn,
    )

    # Run scanner on stock to find structural features
    from .scanner import scan_binary
    scan = scan_binary(stock)

    return {
        "variant": variant,
        "vag_pn": vag_pn,
        "stock_size": len(stock),
        "regions": len(regions),
        "total_bytes_changed": total_bytes,
        "classified_regions": classified,
        "patchset": patchset,
        "scanner": {
            "speed_limiters": len(scan.speed_limiters),
            "torque_pairs": sum(1 for c in scan.torque_limiters if c.confidence == "high"),
        },
    }


def _auto_classify_region(region, full_data: bytes) -> str:
    """Classify a diff region by its characteristics."""
    if region.length == 1:
        if set(region.original + region.modified) <= {0x00, 0x01}:
            return "diagnostic_switch"

    if region.length == 2:
        sv = int.from_bytes(region.original, "little")
        mv = int.from_bytes(region.modified, "little")
        if 15000 <= sv <= 26000 and mv > sv:
            return "speed_limiter"
        if 2000 <= sv <= 6000 and 2000 <= mv <= 6000:
            return "torque_value"

    if region.length >= 64:
        return "large_map"
    if region.length >= 16:
        return "map_segment"
    if region.length >= 4:
        return "calibration_value"

    return "unknown"

