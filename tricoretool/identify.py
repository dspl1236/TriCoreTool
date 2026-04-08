"""
ROM identification and analysis for TriCore ECU firmware dumps.

Auto-detects:
  - ECU variant from embedded ID strings
  - Processor type from file size
  - Software/hardware version strings
  - Bosch part numbers
  - VAG part numbers
  - Checksum block locations
"""

import re
import struct
import zlib
from dataclasses import dataclass, field
from typing import Optional

from .variants import (
    VARIANTS, PROCESSOR_SPECS, Processor, ECUVariant,
    detect_variant_by_filesize, detect_variant_by_string,
)


@dataclass
class ROMInfo:
    """Results of ROM identification analysis."""
    file_size: int
    crc32: int
    variant: Optional[ECUVariant] = None
    processor_candidates: list[Processor] = field(default_factory=list)
    bosch_hw_number: Optional[str] = None
    bosch_sw_number: Optional[str] = None
    vag_part_number: Optional[str] = None
    vag_sw_version: Optional[str] = None
    id_strings: list[tuple[int, str]] = field(default_factory=list)
    is_pflash: bool = False
    is_eeprom: bool = False
    file_type: str = "unknown"


def identify_rom(data: bytes) -> ROMInfo:
    """
    Perform comprehensive identification analysis on a firmware dump.
    """
    info = ROMInfo(
        file_size=len(data),
        crc32=zlib.crc32(data) & 0xFFFFFFFF,
    )

    size_kb = len(data) // 1024

    # Classify file type by size
    info.processor_candidates = detect_variant_by_filesize(data)

    # Check known PFLASH sizes
    pflash_sizes_kb = {spec.pflash_kb for spec in PROCESSOR_SPECS.values()}
    eeprom_sizes_kb = {spec.dflash_kb for spec in PROCESSOR_SPECS.values()}

    if size_kb in pflash_sizes_kb:
        info.is_pflash = True
        info.file_type = "PFLASH"
    elif size_kb in eeprom_sizes_kb:
        info.is_eeprom = True
        info.file_type = "EEPROM"
    else:
        info.file_type = f"unknown ({size_kb}KB)"

    # Scan for ASCII ID strings
    info.id_strings = _scan_id_strings(data)

    # Try to detect variant from strings
    info.variant = detect_variant_by_string(data)

    # Extract Bosch and VAG part numbers
    info.bosch_hw_number = _find_bosch_number(data, "HW")
    info.bosch_sw_number = _find_bosch_number(data, "SW")
    info.vag_part_number = _find_vag_part_number(data)

    return info


def _scan_id_strings(data: bytes, min_length: int = 8) -> list[tuple[int, str]]:
    """
    Scan binary for printable ASCII strings of at least min_length.

    Returns list of (offset, string) tuples, filtered for likely
    identification strings (containing digits and uppercase).
    """
    results = []
    current_run = []
    start = 0

    for i, b in enumerate(data):
        if 32 <= b <= 126:  # Printable ASCII
            if not current_run:
                start = i
            current_run.append(chr(b))
        else:
            if len(current_run) >= min_length:
                s = "".join(current_run)
                # Filter for likely ID strings
                has_digit = any(c.isdigit() for c in s)
                has_upper = any(c.isupper() for c in s)
                if has_digit and has_upper:
                    results.append((start, s))
            current_run = []

    return results


def _find_bosch_number(data: bytes, prefix: str = "") -> Optional[str]:
    """
    Search for Bosch part number patterns like 0261Sxxxxx or 0261xxxxxx.
    """
    text = data.decode("latin-1", errors="replace")
    # Bosch part numbers: 10 digits starting with 026
    pattern = re.compile(r'(026[0-9][A-Z]?[0-9]{5,6})')
    matches = pattern.findall(text)
    return matches[0] if matches else None


def _find_vag_part_number(data: bytes) -> Optional[str]:
    """
    Search for VAG part number patterns like 06J906026FL or 06J 906 026 FL.
    """
    text = data.decode("latin-1", errors="replace")
    # VAG part number: 3 chars + 906/907 + 3 digits + optional suffix
    patterns = [
        re.compile(r'([0-9A-Z]{3}\s*906\s*\d{3}\s*[A-Z]{1,3})'),
        re.compile(r'([0-9A-Z]{3}\s*907\s*\d{3}\s*[A-Z]{1,3})'),
    ]
    for pat in patterns:
        matches = pat.findall(text)
        if matches:
            return matches[0].replace(" ", "")
    return None


def print_rom_info(info: ROMInfo) -> str:
    """Format ROM info as a human-readable report."""
    lines = [
        "=" * 60,
        "TriCoreTool ROM Identification",
        "=" * 60,
        f"  File size:    {info.file_size:,} bytes ({info.file_size // 1024} KB)",
        f"  File type:    {info.file_type}",
        f"  CRC32:        0x{info.crc32:08X}",
    ]

    if info.variant:
        v = info.variant
        lines.append(f"  ECU variant:  {v.name}")
        lines.append(f"  Processor:    {v.processor.value}")
        lines.append(f"  Fuel type:    {v.fuel_type.value}")
        lines.append(f"  PFLASH:       {v.spec.pflash_kb} KB")
        lines.append(f"  EEPROM:       {v.spec.dflash_kb} KB")
        if v.applications:
            lines.append(f"  Applications: {', '.join(v.applications)}")
    elif info.processor_candidates:
        procs = ", ".join(p.value for p in info.processor_candidates)
        lines.append(f"  Possible CPUs: {procs}")

    if info.bosch_hw_number:
        lines.append(f"  Bosch HW#:    {info.bosch_hw_number}")
    if info.bosch_sw_number:
        lines.append(f"  Bosch SW#:    {info.bosch_sw_number}")
    if info.vag_part_number:
        lines.append(f"  VAG Part#:    {info.vag_part_number}")

    if info.id_strings:
        lines.append(f"\n  ID Strings ({len(info.id_strings)} found):")
        for offset, s in info.id_strings[:20]:  # Limit output
            lines.append(f"    0x{offset:06X}: {s[:80]}")

    lines.append("=" * 60)
    return "\n".join(lines)
