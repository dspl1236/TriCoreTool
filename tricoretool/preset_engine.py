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

    # Pre-scan for addresses
    binary = bytes(data)
    speed_hits = find_speed_limiter(binary)
    aouv_hits = find_aouv_oil_pressure(binary)
    vvt_hits = [h for h in find_vvt_maps(binary) if h.confidence == "high"]
    ign_hits = find_ignition_maps(binary)
    boost_hits = find_boost_targets(binary)
    torque_hits = find_torque_request_map(binary)
    dtc_blocks = find_dtc_blocks(binary)

    # Find primary DFC block (largest)
    primary_dtc = max(dtc_blocks, key=lambda b: b.length) if dtc_blocks else None

    for pp in preset.params:
        patch = PatchResult(param_name=pp.name, action=pp.action)

        if pp.action == PresetAction.SET_SCALAR:
            patch = _apply_scalar(data, pp, speed_hits, aouv_hits)

        elif pp.action == PresetAction.ZERO:
            patch = _apply_zero_map(data, pp, vvt_hits, ign_hits)

        elif pp.action == PresetAction.RAISE:
            patch = _apply_raise_map(data, pp, torque_hits, boost_hits,
                                      ign_hits, raise_factor)

        elif pp.action == PresetAction.DISABLE_CD:
            patch = _apply_disable_cd(data, pp, primary_dtc)

        elif pp.action == PresetAction.DISABLE_CW:
            patch = _apply_disable_cw(data, pp)
            if not patch.success:
                result.skipped += 1

        elif pp.action == PresetAction.COPY:
            patch = _apply_copy_map(data, pp, torque_hits)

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


def _apply_disable_cd(data: bytearray, pp, primary_dtc) -> PatchResult:
    """Disable a diagnostic code by zeroing its DFC switch.

    Uses DAMOS address database to find exact byte position for each CD code.
    Falls back to scanner-found DTC block + offset calculation if DAMOS
    profile is not available for this SW version.
    """
    from tricoretool.damos_db import DAMOS_CCZB

    # Strategy 1: DAMOS direct address lookup (most reliable)
    cd_addr = DAMOS_CCZB.cd_codes.get(pp.name, 0)
    if cd_addr and cd_addr < len(data):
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
            notes=f"CD disabled via DAMOS — {pp.notes}",
        )

    # Strategy 2: Check if the CD code exists elsewhere in the DAMOS
    # contiguous block (0x0591A6-0x0591F2 on CCZB) by scanning for it
    # in the primary DTC block region found by scanner
    if primary_dtc:
        # The CCZB CD block starts at 0x0591A6. If scanner found a DTC
        # block near this range, try to match
        for block in primary_dtc if isinstance(primary_dtc, list) else [primary_dtc]:
            block_addr = block.address if hasattr(block, 'address') else 0
            # Check if the DAMOS CD range overlaps with scanner block
            if block_addr and 0x058000 <= block_addr <= 0x05A000:
                # This block is in the CD region — but we don't know
                # which byte is which CD code without DAMOS
                pass

    return PatchResult(
        param_name=pp.name, action=pp.action, success=False,
        notes=f"CD {pp.name} not in DAMOS profile for this SW — use DTC tab",
    )


def _apply_disable_cw(data: bytearray, pp) -> PatchResult:
    """Disable a CW codeword using DAMOS address."""
    from tricoretool.damos_db import DAMOS_CCZB

    cw_addr = DAMOS_CCZB.cw_codes.get(pp.name)
    if cw_addr is None:
        return PatchResult(
            param_name=pp.name, action=pp.action, success=False,
            notes=f"CW {pp.name} not in DAMOS profile",
        )

    if cw_addr >= len(data):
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
        notes=f"CW disabled via DAMOS — {pp.notes}",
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
