"""
Auto-profiler for MED17/EDC17 TriCore ECU binaries.

Scans any binary (SGO, bench dump, FRF-extracted) and builds a complete
ECUProfile with everything the tool can detect:
  - ECU identification (variant, part number, processor, flash size)
  - MED17 block headers (Constants, Customer, Startup, ASW, CAL)
  - CD diagnostic code block (address + all 80 code positions)
  - CW codeword block (adjacent to CD block)
  - Scanner results (speed, ignition, VVT, boost, AOUV, torque, DTC)
  - DAMOS cross-reference (map names matched to scanner addresses)

Usage:
    from tricoretool.auto_profile import auto_profile
    profile = auto_profile(binary_data)
    print(profile.summary())
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from tricoretool.identify import identify_rom
from tricoretool.preset_engine import _find_cd_block
from tricoretool.scanner import (
    find_aouv_oil_pressure,
    find_boost_targets,
    find_dtc_blocks,
    find_ignition_maps,
    find_med17_blocks,
    find_speed_limiter,
    find_torque_limiter_pair,
    find_vvt_maps,
)

# ─── DAMOS reference data ────────────────────────────────────────────────────

# CD code names in order of their relative offset within the CD block.
# Offset 0 = first code (CDAAV on CCZB at 0x0591A6).
# This ordering is universal across all tested MED17.5 SW versions.
CCZB_CD_START = 0x0591A6

_CD_ORDERED: list[tuple[str, int]] = []  # Built from DAMOS at import time
_CW_BLOCK: dict[str, int] = {}  # CW codes in the CD/CW contiguous region

def _init_cd_order():
    """Build the CD code order from DAMOS reference."""
    from tricoretool.damos_db import DAMOS_CCZB
    global _CD_ORDERED, _CW_BLOCK
    _CD_ORDERED = sorted(
        [(n, a - CCZB_CD_START) for n, a in DAMOS_CCZB.cd_codes.items()],
        key=lambda x: x[1],
    )
    # CW codes in the 0x0591xx-0x0593xx range (adjacent to CD block)
    _CW_BLOCK = {
        n: a - CCZB_CD_START
        for n, a in DAMOS_CCZB.cw_codes.items()
        if 0x0591A0 <= a <= 0x059500
    }

_init_cd_order()


# ─── Profile dataclass ───────────────────────────────────────────────────────

@dataclass
class ECUProfile:
    """Complete auto-generated profile for one ECU binary."""

    # Identity
    source_file: str = ""
    vag_pn: str = ""
    variant: str = ""
    processor: str = ""
    flash_size: int = 0

    # MED17 block layout
    blocks: list[dict] = field(default_factory=list)

    # CD diagnostic code block
    cd_block_addr: int | None = None
    cd_codes: dict[str, int] = field(default_factory=dict)  # name → absolute addr
    cd_values: dict[str, int] = field(default_factory=dict)  # name → current value

    # CW codewords (block-adjacent)
    cw_block_codes: dict[str, int] = field(default_factory=dict)
    cw_block_values: dict[str, int] = field(default_factory=dict)

    # Scanner results
    speed_limiters: list[dict] = field(default_factory=list)
    ignition_maps: list[dict] = field(default_factory=list)
    vvt_maps: list[dict] = field(default_factory=list)
    boost_maps: list[dict] = field(default_factory=list)
    torque_maps: list[dict] = field(default_factory=list)
    lambda_maps: list[dict] = field(default_factory=list)
    rail_pressure_maps: list[dict] = field(default_factory=list)
    aouv_blocks: list[dict] = field(default_factory=list)
    dtc_blocks: list[dict] = field(default_factory=list)

    # Preset compatibility
    presets_available: list[str] = field(default_factory=list)

    def summary(self) -> str:
        """Human-readable profile summary."""
        lines = [
            f"ECU Profile: {self.vag_pn or 'Unknown'}",
            f"  Variant: {self.variant}  Processor: {self.processor}  "
            f"Flash: {self.flash_size / 1024:.0f}K",
        ]
        if self.blocks:
            lines.append(f"  Blocks: {len(self.blocks)}")
        if self.cd_block_addr is not None:
            enabled = sum(1 for v in self.cd_values.values() if v > 0)
            lines.append(
                f"  CD block: 0x{self.cd_block_addr:06X} "
                f"({len(self.cd_codes)} codes, {enabled} enabled)"
            )
        if self.cw_block_codes:
            cw_on = sum(1 for v in self.cw_block_values.values() if v > 0)
            lines.append(
                f"  CW block: {len(self.cw_block_codes)} codes, {cw_on} enabled"
            )

        scanners = [
            ("Speed", self.speed_limiters),
            ("Ignition", self.ignition_maps),
            ("VVT", self.vvt_maps),
            ("Boost", self.boost_maps),
            ("Torque", self.torque_maps),
            ("AOUV", self.aouv_blocks),
            ("DTC", self.dtc_blocks),
        ]
        for name, items in scanners:
            if items:
                lines.append(f"  {name}: {len(items)}")

        if self.presets_available:
            lines.append(f"  Presets: {', '.join(self.presets_available)}")

        return "\n".join(lines)


# ─── Auto-profiler ────────────────────────────────────────────────────────────

def auto_profile(data: bytes, source_file: str = "") -> ECUProfile:
    """
    Scan a binary and build a complete ECU profile.

    Works on SGO-unpacked binaries, raw bench dumps, or FRF-extracted blocks.
    """
    profile = ECUProfile(source_file=source_file, flash_size=len(data))

    # Skip blank/tiny images
    if len(data) < 0x40000:
        return profile
    sample = data[:0x10000]
    if all(b == 0xFF for b in sample) or all(b == 0x00 for b in sample):
        return profile

    # ── Identity ──────────────────────────────────────────────────────
    info = identify_rom(data)
    profile.vag_pn = info.vag_part_number or ""
    if info.variant:
        profile.variant = info.variant.name
        profile.processor = info.variant.processor.value

    # ── Block layout ──────────────────────────────────────────────────
    blocks = find_med17_blocks(data)
    profile.blocks = [
        {"offset": b.offset, "name": b.name, "size": b.size,
         "block_id": b.block_id, "identifier": b.identifier}
        for b in blocks
    ]

    # ── CD diagnostic code block ──────────────────────────────────────
    cd_start = _find_cd_block(data)
    if cd_start is not None:
        profile.cd_block_addr = cd_start
        for name, rel_offset in _CD_ORDERED:
            addr = cd_start + rel_offset
            if 0 <= addr < len(data):
                profile.cd_codes[name] = addr
                profile.cd_values[name] = data[addr]

        # CW codes adjacent to CD block
        for name, rel_offset in _CW_BLOCK.items():
            addr = cd_start + rel_offset
            if 0 <= addr < len(data):
                profile.cw_block_codes[name] = addr
                profile.cw_block_values[name] = data[addr]

    # ── Speed limiters ────────────────────────────────────────────────
    for h in find_speed_limiter(data):
        val = struct.unpack_from("<H", data, h.offset)[0]
        if 10000 <= val <= 35000:
            profile.speed_limiters.append({
                "addr": h.offset, "value": val,
                "km_h": val / 100, "confidence": h.confidence,
            })

    # ── AOUV oil pressure ─────────────────────────────────────────────
    for h in find_aouv_oil_pressure(data):
        profile.aouv_blocks.append({
            "addr": h.offset, "description": h.description[:80],
        })

    # ── Ignition maps ─────────────────────────────────────────────────
    for h in find_ignition_maps(data):
        profile.ignition_maps.append({
            "addr": h.offset, "confidence": h.confidence,
            "description": h.description[:60],
        })

    # ── VVT maps ──────────────────────────────────────────────────────
    for h in find_vvt_maps(data):
        if h.confidence == "high":
            profile.vvt_maps.append({
                "addr": h.offset, "description": h.description[:60],
            })

    # ── Boost targets ─────────────────────────────────────────────────
    for h in find_boost_targets(data):
        profile.boost_maps.append({
            "addr": h.offset, "description": h.description[:60],
        })

    # ── Torque limiters ───────────────────────────────────────────────
    for h in find_torque_limiter_pair(data):
        if h.confidence == "high":
            profile.torque_maps.append({
                "addr": h.offset, "description": h.description[:60],
            })

    # ── DTC blocks ────────────────────────────────────────────────────
    for b in find_dtc_blocks(data):
        profile.dtc_blocks.append({
            "addr": b.address, "length": b.length,
            "enabled": b.enabled_count, "disabled": b.disabled_count,
        })

    # ── Determine available presets ───────────────────────────────────
    presets = []
    if profile.speed_limiters:
        presets.append("speed_remove")
    if profile.aouv_blocks:
        presets.append("oil_pressure_high")
    if profile.vvt_maps:
        presets.append("vvt_disable")
    if profile.torque_maps:
        presets.append("torque_unlimit")
    if profile.cd_block_addr is not None:
        presets.extend([
            "emissions_full", "emissions_decat", "emissions_o2",
            "emissions_egr", "emissions_evap",
        ])
    if profile.cw_block_codes:
        presets.append("boost_plausibility")
    profile.presets_available = presets

    return profile


def batch_profile(file_list: list[tuple[str, bytes]]) -> list[ECUProfile]:
    """Profile multiple binaries and return sorted list of profiles."""
    profiles = []
    for name, data in file_list:
        try:
            p = auto_profile(data, source_file=name)
            if p.vag_pn or p.variant:
                profiles.append(p)
        except Exception:
            pass
    return sorted(profiles, key=lambda p: p.vag_pn)
