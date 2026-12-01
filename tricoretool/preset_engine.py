"""
Preset application engine for standalone ECU patches.

Bridges the gap between FR-named presets and scanner-discovered addresses.
Takes a binary + a StandalonePreset and applies the patches.

Application flow:
  1. Run scanner to find maps/blocks at their addresses
  2. Match scanner hits to FR parameter names
  3. Apply the preset's actions (zero, raise, disable, set scalar)
  4. Return a patch report showing what was changed

Supported actions:
  - ZERO: Fill all map cells with 0 (VVT disable, etc.)
  - RAISE: Multiply all map cells by a factor (torque/boost unlimit)
  - DISABLE_CD: Set DFC switch byte to 0x00 at the scanner-found block
  - DISABLE_CW: Set codeword value to 0x00 (feature disable)
  - SET_SCALAR: Write a specific value at a scanner-found address
  - COPY: Copy one map's data to another map's location
"""

import struct
from dataclasses import dataclass, field

from tricoretool.standalone_presets import (
    PresetAction,
    StandalonePreset,
)


@dataclass
class PatchResult:
    """Result of applying a single parameter patch."""
    param_name: str
    action: PresetAction
    success: bool = False
    address: int = 0
    size_bytes: int = 0
    old_value: str = ""
    new_value: str = ""
    notes: str = ""


@dataclass
class PresetApplyResult:
    """Result of applying a complete preset."""
    preset_key: str
    preset_name: str
    total_params: int = 0
    applied: int = 0
    skipped: int = 0
    failed: int = 0
    patches: list[PatchResult] = field(default_factory=list)

    @property
    def success_rate(self) -> float:
        return self.applied / self.total_params if self.total_params else 0


def apply_preset(data: bytearray, preset: StandalonePreset,
                 raise_factor: float = 1.2) -> PresetApplyResult:
    """
    Apply a standalone preset to a binary.

    Args:
        data: Mutable binary data (will be modified in-place)
        preset: The preset to apply
        raise_factor: Multiplier for RAISE actions (default 1.2 = +20%)

    Returns:
        PresetApplyResult with details of every patch attempted
    """
    from tricoretool.scanner import (
        find_aouv_oil_pressure,
        find_boost_targets,
        find_dtc_blocks,
        find_ignition_maps,
        find_speed_limiter,
        find_torque_request_map,
        find_vvt_maps,
    )

    result = PresetApplyResult(
        preset_key=preset.key,
        preset_name=preset.name,
        total_params=len(preset.params),
    )

    # Scan for addresses — lazily, and always against the snapshot taken
    # before any param is applied, so results are identical to scanning
    # everything up front but a preset only pays for the scans it uses
    # (e.g. a CD-only emissions preset never runs the ignition/VVT scans).
    binary = bytes(data)
    _memo: dict = {}

    def scan(name):
        if name not in _memo:
            _memo[name] = _SCANS[name](binary)
        return _memo[name]

    def _primary_dtc(b):
        # Search the full binary for DTC blocks — EDC17 cal area starts at
        # 0x1A0000 which is outside the default 0x80000 cap.
        dtc_blocks = find_dtc_blocks(b, cal_end=len(b))
        # Prefer the DTC block in the EDC17 diesel cal range (>= 0x040000).
        # 4MB EDC17 variants have cal starting at 0x060000, not 0x1A0000.
        edc17_blocks = [blk for blk in dtc_blocks if blk.address >= 0x040000]
        return (
            min(edc17_blocks, key=lambda blk: blk.address) if edc17_blocks
            else max(dtc_blocks, key=lambda blk: blk.length) if dtc_blocks
            else None
        )

    _SCANS = {
        "speed": find_speed_limiter,
        "aouv": find_aouv_oil_pressure,
        "vvt": lambda b: [h for h in find_vvt_maps(b) if h.confidence == "high"],
        "ign": find_ignition_maps,
        "boost": find_boost_targets,
        "torque": find_torque_request_map,
        "primary_dtc": _primary_dtc,
        # EDC17 CD block start from the unmodified snapshot: mutations made
        # by earlier params destroy the 0x01 run it depends on.
        "edc17_cd": find_edc17_cd_block_if_diesel,
        # MED17 CD block start, likewise from the snapshot: disabling CDKAT
        # zeroes a byte inside the signature that locates the block.
        "cd_block": _find_cd_block,
    }

    for pp in preset.params:
        patch = PatchResult(param_name=pp.name, action=pp.action)

        if pp.action == PresetAction.SET_SCALAR:
            patch = _apply_scalar(data, pp, scan("speed"), scan("aouv"))

        elif pp.action == PresetAction.ZERO:
            patch = _apply_zero_map(data, pp, scan("vvt"), scan("ign"))

        elif pp.action == PresetAction.RAISE:
            patch = _apply_raise_map(data, pp, scan("torque"), scan("boost"),
                                      scan("ign"), raise_factor)

        elif pp.action == PresetAction.DISABLE_CD:
            patch = _apply_disable_cd(data, pp, scan("primary_dtc"), scan("edc17_cd"),
                                      cd_block_start=scan("cd_block"))

        elif pp.action == PresetAction.DISABLE_CW:
            patch = _apply_disable_cw(data, pp, primary_dtc=scan("primary_dtc"),
                                       edc17_cd_start=scan("edc17_cd"),
                                       cd_block_start=scan("cd_block"))
            if not patch.success:
                result.skipped += 1

        elif pp.action == PresetAction.COPY:
            patch = _apply_copy_map(data, pp, scan("torque"))

        if patch.success:
            result.applied += 1
        elif not patch.notes.startswith("CW") and not patch.notes.startswith("Map copy"):
            result.failed += 1

        result.patches.append(patch)

    return result


def _apply_scalar(data: bytearray, pp, speed_hits, aouv_hits) -> PatchResult:
    """Apply a scalar value patch."""
    if pp.name == "speed_limiter":
        # Find best speed limiter: prefer context fingerprint, then confirmed,
        # then high, then medium — covers all MED17 variants
        best = None
        for priority in ["context fingerprint", "confirmed", "high", "medium"]:
            for h in speed_hits:
                if priority in h.description or h.confidence == priority:
                    best = h
                    break
            if best:
                break

        # Additional filter: value should be a plausible speed limit (100-350 km/h)
        if best:
            val = struct.unpack_from("<H", data, best.offset)[0]
            if val < 10000 or val > 35000:  # 100-350 km/h range
                best = None

        if best:
            addr = best.offset
            old_val = struct.unpack_from("<H", data, addr)[0]
            new_val = int(pp.target_value) if pp.target_value else 65535
            struct.pack_into("<H", data, addr, new_val)

            # Also patch any doubled value at addr+2 (common pattern)
            if addr + 2 < len(data):
                next_val = struct.unpack_from("<H", data, addr + 2)[0]
                if next_val == old_val:
                    struct.pack_into("<H", data, addr + 2, new_val)

            return PatchResult(
                param_name=pp.name, action=pp.action, success=True,
                address=addr, size_bytes=2,
                old_value=f"{old_val/100:.1f} km/h",
                new_value=f"{new_val/100:.1f} km/h",
                notes=f"Speed limiter patched [{best.confidence}]",
            )

    elif pp.name == "POELNMOT":
        # AOUV RPM threshold
        if aouv_hits:
            # Parse AOUV block to find POELNMOT address
            # The AOUV fingerprint scanner stores the address in description
            import re
            m = re.search(r'POELNMOT=\d+ RPM @ (0x[0-9A-Fa-f]+)',
                          aouv_hits[0].description)
            if m:
                addr = int(m.group(1), 16)
                old_val = struct.unpack_from("<H", data, addr)[0]
                struct.pack_into("<H", data, addr, int(pp.target_value))
                return PatchResult(
                    param_name=pp.name, action=pp.action, success=True,
                    address=addr, size_bytes=2,
                    old_value=f"{old_val} RPM",
                    new_value=f"{int(pp.target_value)} RPM",
                    notes="AOUV RPM threshold patched",
                )

    elif pp.name == "POELMILSOL":
        if aouv_hits:
            import re
            m = re.search(r'POELMILSOL=\d+ .* @ (0x[0-9A-Fa-f]+)',
                          aouv_hits[0].description)
            if m:
                addr = int(m.group(1), 16)
                old_val = struct.unpack_from("<H", data, addr)[0]
                struct.pack_into("<H", data, addr, int(pp.target_value))
                return PatchResult(
                    param_name=pp.name, action=pp.action, success=True,
                    address=addr, size_bytes=2,
                    old_value=f"{old_val*0.1:.1f} Nm",
                    new_value=f"{int(pp.target_value)*0.1:.1f} Nm",
                    notes="AOUV torque threshold patched",
                )

    return PatchResult(
        param_name=pp.name, action=pp.action, success=False,
        notes=f"Scanner could not find address for {pp.name}",
    )


def _apply_zero_map(data: bytearray, pp, vvt_hits, ign_hits) -> PatchResult:
    """Zero out a map (fill all cells with 0)."""
    # VVT maps — zero all high-confidence 12×12 VVT hits
    if pp.name.startswith("KFNW"):
        if vvt_hits:
            # Zero the first unpatched VVT map that hasn't been zeroed yet
            for h in vvt_hits:
                # Check if already zeroed
                block = data[h.offset:h.offset + h.size_bytes]
                if any(b != 0 for b in block):
                    old_sum = sum(struct.unpack_from("<H", data, h.offset + i*2)[0]
                                 for i in range(h.size_bytes // 2))
                    # Zero it
                    for i in range(h.size_bytes):
                        data[h.offset + i] = 0
                    return PatchResult(
                        param_name=pp.name, action=pp.action, success=True,
                        address=h.offset, size_bytes=h.size_bytes,
                        old_value=f"sum={old_sum}",
                        new_value="all zeros",
                        notes=f"Zeroed 12×12 VVT map at 0x{h.offset:06X}",
                    )
            return PatchResult(
                param_name=pp.name, action=pp.action, success=True,
                notes="All VVT maps already zeroed",
            )

    return PatchResult(
        param_name=pp.name, action=pp.action, success=False,
        notes=f"No scanner match for {pp.name}",
    )


def _apply_raise_map(data: bytearray, pp, torque_hits, boost_hits,
                      ign_hits, factor: float) -> PatchResult:
    """Raise all values in a map by a factor."""
    hits = []
    if pp.name in ("KFMIOP", "KFMIRL", "KFMIRLS"):
        hits = torque_hits
    elif pp.name.startswith(("KFLDR", "KFPSM", "KFLBK")):
        hits = boost_hits

    if hits:
        # For KFMIOP, find the confirmed 8×7 map (256B at stride=16)
        # The 480B maps are larger torque structures, not the KFMIOP pair
        best = None
        for h in hits:
            if h.size_bytes == 256 and h.confidence == "confirmed":
                best = h
                break
        if not best:
            best = hits[0]

        h = best
        n_vals = h.size_bytes // 2
        changed = 0
        for i in range(n_vals):
            addr = h.offset + i * 2
            old = struct.unpack_from("<H", data, addr)[0]
            new = min(int(old * factor), 65535)
            if new != old:
                struct.pack_into("<H", data, addr, new)
                changed += 1
        return PatchResult(
            param_name=pp.name, action=pp.action, success=True,
            address=h.offset, size_bytes=h.size_bytes,
            old_value="original",
            new_value=f"×{factor:.2f} ({changed}/{n_vals} cells changed)",
            notes=f"Raised map at 0x{h.offset:06X} by {factor:.0%}",
        )

    return PatchResult(
        param_name=pp.name, action=pp.action, success=False,
        notes=f"No scanner match for {pp.name}",
    )


def _apply_copy_map(data: bytearray, pp, torque_hits) -> PatchResult:
    """Copy one map's data to another map's location (KFMIRLS = KFMIOP)."""
    if pp.name == "KFMIRLS" and pp.source_name == "KFMIOP":
        # KFMIRLS is always 128 bytes after KFMIOP (112B map + 16B axis)
        # Find the confirmed KFMIOP (8×7 = 256B at stride=16)
        for h in torque_hits:
            if h.size_bytes == 256 and h.confidence == "confirmed":
                src_addr = h.offset
                dst_addr = src_addr + 128  # Fixed offset for safety copy
                map_bytes = 112  # 8×7×2 = 112B actual map data

                # Copy KFMIOP data to KFMIRLS position
                for i in range(map_bytes):
                    data[dst_addr + i] = data[src_addr + i]

                return PatchResult(
                    param_name=pp.name, action=pp.action, success=True,
                    address=dst_addr, size_bytes=map_bytes,
                    old_value=f"safety copy at 0x{dst_addr:06X}",
                    new_value=f"copied from KFMIOP at 0x{src_addr:06X}",
                    notes="Safety map synced to match torque request",
                )

    return PatchResult(
        param_name=pp.name, action=pp.action, success=False,
        notes=f"Map copy not implemented for {pp.source_name} → {pp.name}",
    )


_UNSET = object()


def _apply_disable_cd(data: bytearray, pp, primary_dtc,
                      edc17_cd_start=_UNSET,
                      cd_block_start=_UNSET) -> PatchResult:
    """Disable a diagnostic code by zeroing its DFC switch.

    Strategy A (MED17 gasoline): Find CD block via 16-byte CCZB signature,
    apply DAMOS-derived relative offset.  Tested on 46/46 MED17.5 files.

    Strategy B (EDC17 diesel): Use EDC17_CD_OFFSETS relative table against
    the structural CD block found by find_dtc_blocks().  Works for DPF/SCR/
    NOx params that are not in the CCZB DAMOS profile.

    Pass ``cd_block_start`` (from ``_find_cd_block`` on the unmodified
    image) when disabling several codes: zeroing CDKAT breaks the signature,
    so searching the partly patched data finds nothing for later codes.
    """
    from tricoretool.damos_db import DAMOS_CCZB, EDC17_CD_OFFSETS

    if edc17_cd_start is _UNSET:
        edc17_cd_start = find_edc17_cd_block_if_diesel(bytes(data))

    # Reference: CCZB CD block starts at 0x0591A6
    CCZB_CD_START = 0x0591A6

    damos_addr = DAMOS_CCZB.cd_codes.get(pp.name, 0)

    if damos_addr:
        # --- Strategy A: MED17 / CCZB DAMOS path ---
        cd_rel_offset = damos_addr - CCZB_CD_START
        if cd_block_start is _UNSET:
            cd_block_start = _find_cd_block(bytes(data))
        if cd_block_start is None:
            # Strategy A failed — fall through to B if param has EDC17 offset
            # and an EDC17 CD block was found (handles shared EGR names).
            if pp.name in EDC17_CD_OFFSETS and edc17_cd_start is not None:
                cd_block_start = edc17_cd_start
                cd_rel_offset = EDC17_CD_OFFSETS[pp.name]
            else:
                return PatchResult(
                    param_name=pp.name, action=pp.action, success=False,
                    notes="CD block not found — may not be MED17.5",
                )
    elif pp.name in EDC17_CD_OFFSETS:
        # --- Strategy B: EDC17 diesel path ---
        if edc17_cd_start is None:
            return PatchResult(
                param_name=pp.name, action=pp.action, success=False,
                notes=f"CD {pp.name}: EDC17 CD block not found (not a diesel binary?)",
            )
        cd_block_start = edc17_cd_start
        cd_rel_offset = EDC17_CD_OFFSETS[pp.name]
    else:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=False,
            notes=f"CD {pp.name} not in DAMOS or EDC17 offset table",
        )

    cd_addr = cd_block_start + cd_rel_offset
    if cd_addr >= len(data) or cd_addr < 0:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=False,
            notes=f"CD {pp.name} address 0x{cd_addr:06X} out of range",
        )

    old_val = data[cd_addr]
    if old_val == 0x00:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=True,
            address=cd_addr, size_bytes=1,
            old_value="already disabled",
            new_value="0x00 (disabled)",
            notes=f"CD already off — {pp.notes}",
        )

    data[cd_addr] = 0x00
    return PatchResult(
        param_name=pp.name, action=pp.action, success=True,
        address=cd_addr, size_bytes=1,
        old_value=f"0x{old_val:02X} (enabled)",
        new_value="0x00 (disabled)",
        notes=f"CD disabled via sig @ 0x{cd_block_start:06X} — {pp.notes}",
    )


# 16-byte signature from the middle of the CCZB CD block (offset +0x20)
# This pattern is stable across all tested MED17.5 SW versions.
_CD_BLOCK_SIGNATURE = bytes.fromhex("1c1a18161405ec06374049535c688080")
_CD_SIG_OFFSET = 0x20  # Signature sits at this offset into the CD block


def find_edc17_cd_block_if_diesel(data: bytes, variant=_UNSET) -> int | None:
    """``_find_edc17_cd_block``, but None for a file identified as petrol.

    The EDC17 finder only looks for a run of 0x01 bytes, which petrol files
    also contain (e.g. 07K906055 at 0x0415C8); applying diesel offsets there
    writes into unrelated calibration. Unidentified files keep the old
    behaviour. Pass ``variant`` (an ECUVariant or None) if already known;
    identifying the file takes ~0.2 s.
    """
    from tricoretool.identify import identify_rom
    from tricoretool.variants import FuelType

    if variant is _UNSET:
        variant = identify_rom(data).variant
    if variant is not None and variant.fuel_type != FuelType.DIESEL_CR:
        return None
    return _find_edc17_cd_block(data)


def _find_edc17_cd_block(data: bytes) -> int | None:
    """
    Find the EDC17 CD diagnostic block by scanning for a dense run of 0x01
    bytes in the diesel calibration area (0x180000 – 0x1FFFFF).

    EDC17 CD blocks are 20–60 bytes of predominantly 0x01 values, preceded
    and followed by arbitrary calibration data. Unlike the MED17 approach
    (signature-based), we scan for ≥20 consecutive 0x01 bytes — a pattern
    that only occurs in the diagnostic enable table.

    Returns the start address of the run, or None if not found.
    """
    # Search from the start of the calibration area.
    # 2MB EDC17 (03L906022):  cal at 0x1A0000
    # 4MB EDC17 (03L906018):  cal at 0x060000
    # Use 0x040000 as the lower bound to cover both variants.
    DIESEL_CAL_START = 0x040000
    DIESEL_CAL_END   = min(len(data), 0x400000)
    MIN_RUN = 20   # minimum consecutive 0x01 bytes to qualify

    # First start of >= MIN_RUN consecutive 0x01 bytes, with the run start
    # strictly below DIESEL_CAL_END - MIN_RUN (hence the END-1 bound).
    pos = bytes(data).find(b"\x01" * MIN_RUN, DIESEL_CAL_START, DIESEL_CAL_END - 1)
    return pos if pos >= 0 else None


def _find_cd_block(data: bytes) -> int | None:
    """Find the CD diagnostic code block by signature pattern.

    Returns the start address of the CD block, or None if not found.
    Tested on 46/46 files from the 06J SGO archive (100% hit rate).
    """
    pos = data.find(_CD_BLOCK_SIGNATURE)
    if pos >= 0:
        return pos - _CD_SIG_OFFSET
    # No fallback: a structural search used to stand in here, but across the
    # FlashDaten archive it returned the start of its search window (0x50000)
    # on nearly every file without the signature, and patching there corrupts
    # calibration data. Without the signature the block is unknown.
    return None


def _apply_disable_cw(data: bytearray, pp,
                      primary_dtc=None,
                      edc17_cd_start=_UNSET,
                      cd_block_start=_UNSET) -> PatchResult:
    """Disable a CW codeword using signature-based block finding.

    Strategy A (MED17/CCZB): CW codes near the CD block use the signature
    finder; scattered CW codes use cal-relative addressing.

    Strategy B (EDC17 diesel): Use EDC17_CW_OFFSETS relative to the
    primary DTC block found by find_dtc_blocks().
    """
    from tricoretool.damos_db import (
        DAMOS_CCZB,
        EDC17_CW_OFFSETS,
        EDC17_CW_REGION_OFFSET,
    )
    from tricoretool.scanner import find_cal_range

    if edc17_cd_start is _UNSET:
        edc17_cd_start = find_edc17_cd_block_if_diesel(bytes(data))

    damos_addr = DAMOS_CCZB.cw_codes.get(pp.name)

    if damos_addr is not None:
        # --- Strategy A: MED17 / CCZB DAMOS path ---
        CCZB_CD_START = 0x0591A6
        CCZB_CAL_START = 0x040000

        if 0x0591A0 <= damos_addr <= 0x059300:
            cd_block = (_find_cd_block(bytes(data)) if cd_block_start is _UNSET
                        else cd_block_start)
            if cd_block is not None:
                cw_addr = cd_block + (damos_addr - CCZB_CD_START)
            elif pp.name in EDC17_CW_OFFSETS and edc17_cd_start is not None:
                # Strategy A failed — fall through to B (shared param like CWAGR)
                cw_region_start = edc17_cd_start + EDC17_CW_REGION_OFFSET
                cw_addr = cw_region_start + EDC17_CW_OFFSETS[pp.name]
            else:
                return PatchResult(
                    param_name=pp.name, action=pp.action, success=False,
                    notes=f"CW {pp.name}: CD/CW block not found",
                )
        else:
            cal_start, _ = find_cal_range(bytes(data))
            cw_addr = cal_start + (damos_addr - CCZB_CAL_START)

    elif pp.name in EDC17_CW_OFFSETS:
        # --- Strategy B: EDC17 diesel path ---
        if edc17_cd_start is None:
            return PatchResult(
                param_name=pp.name, action=pp.action, success=False,
                notes=f"CW {pp.name}: EDC17 CD block not found (not a diesel binary?)",
            )
        cw_region_start = edc17_cd_start + EDC17_CW_REGION_OFFSET
        cw_addr = cw_region_start + EDC17_CW_OFFSETS[pp.name]

    else:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=False,
            notes=f"CW {pp.name} not in DAMOS or EDC17 offset table",
        )

    if cw_addr >= len(data) or cw_addr < 0:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=False,
            notes=f"CW {pp.name} address 0x{cw_addr:06X} out of range",
        )

    old_val = data[cw_addr]
    if old_val == 0x00:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=True,
            address=cw_addr, size_bytes=1,
            old_value="already disabled",
            new_value="0x00 (disabled)",
            notes=f"CW already off — {pp.notes}",
        )

    data[cw_addr] = 0x00
    return PatchResult(
        param_name=pp.name, action=pp.action, success=True,
        address=cw_addr, size_bytes=1,
        old_value=f"0x{old_val:02X} (enabled)",
        new_value="0x00 (disabled)",
        notes=f"CW disabled — {pp.notes}",
    )


def format_apply_result(result: PresetApplyResult) -> str:
    """Format a preset application result as readable text."""
    lines = [
        f"Preset: {result.preset_name}",
        f"Result: {result.applied}/{result.total_params} applied, "
        f"{result.skipped} skipped, {result.failed} need manual resolution",
        "",
    ]

    for patch in result.patches:
        icon = "✓" if patch.success else "○" if patch.notes.startswith(("CW", "Map copy", "DFC", "All VVT")) else "✗"
        if patch.success and patch.address:
            lines.append(
                f"  {icon} {patch.param_name}: "
                f"{patch.old_value} → {patch.new_value} "
                f"@ 0x{patch.address:06X}"
            )
        else:
            lines.append(f"  {icon} {patch.param_name}: {patch.notes}")

    return "\n".join(lines)
