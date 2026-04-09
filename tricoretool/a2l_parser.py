"""
A2L (ASAM MCD-2MC) parser for Bosch ECU calibration definitions.

Parses DAMOS/A2L files to extract:
  - CHARACTERISTIC: calibration maps (KFZW, KFMIRL, etc.)
  - MEASUREMENT: live data channels (nmot, rl, etc.)
  - AXIS_PTS: map axis definitions

Based on:
  - EliasTuning/A2L-Convert (a2ltools.py)
  - EliasTuning/A2L-Transfer (a2ltools.py)
  - fknbrkn/IDA-PRO (parse_characteristic_block, parse_measurement_block)

A2L files are essentially structured text with /begin.../end blocks.
"""

import re
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path


# =============================================================================
# Data types
# =============================================================================

# Bosch internal type → standard C type mapping
# From EliasTuning's a2ltools.py
BOSCH_TYPES = {
    "UBYTE": ("uint8", 1),
    "SBYTE": ("int8", 1),
    "UWORD": ("uint16", 2),
    "SWORD": ("int16", 2),
    "ULONG": ("uint32", 4),
    "SLONG": ("int32", 4),
    "UFLOAT": ("float32", 4),
    "FLOAT32_IEEE": ("float32", 4),
    # MED9-specific Bosch internal types
    "KwUb": ("uint8", 1),
    "KwSb": ("int8", 1),
    "KwUw": ("uint16", 2),
    "KwSw": ("int16", 2),
    "KwUl": ("uint32", 4),
    "KwWU8": ("uint8", 1),
    "KwWS8": ("int8", 1),
    "KwWU16": ("uint16", 2),
    "KwWS16": ("int16", 2),
    "KwWU32": ("uint32", 4),
    "KwWS32": ("int32", 4),
    "KwWR32": ("uint32", 4),
    "KwbUb": ("uint8", 1),
    "KwbUw": ("uint16", 2),
    "KwbUl": ("uint32", 4),
    "KwbWU8": ("uint8", 1),
    "KwbWU16": ("uint16", 2),
    "KwbWU32": ("uint32", 4),
    "KwbWS8": ("int8", 1),
    "KwbWR32": ("uint32", 4),
}


def type_size(type_name: str) -> int:
    """Get the byte size of a Bosch/A2L data type."""
    if type_name in BOSCH_TYPES:
        return BOSCH_TYPES[type_name][1]
    return 0


@dataclass
class A2LCharacteristic:
    """A calibration map or scalar from an A2L file."""
    name: str                    # Funktionsrahmen name (e.g. KFZW, CDKAT)
    description: str = ""
    address: int = 0             # ECU address (0x80xxxxxx for TriCore)
    data_type: str = ""          # UBYTE, UWORD, etc.
    size_bytes: int = 0
    rows: int = 1
    cols: int = 1
    display_id: str = ""         # DISPLAY_IDENTIFIER
    unit: str = ""
    char_type: str = ""          # VALUE, CURVE, MAP, VAL_BLK, ASCII
    lower_limit: float = 0
    upper_limit: float = 0
    # Computed properties
    file_offset: int = 0         # address - PFLASH_BASE


@dataclass
class A2LMeasurement:
    """A live measurement channel from an A2L file."""
    name: str
    description: str = ""
    address: int = 0
    data_type: str = ""
    size_bytes: int = 0
    display_id: str = ""
    unit: str = ""
    bitmask: int = 0             # For bitfield measurements
    bit_position: int = -1
    lower_limit: float = 0
    upper_limit: float = 0


@dataclass
class A2LFile:
    """Parsed contents of an A2L file."""
    filename: str = ""
    characteristics: dict[str, A2LCharacteristic] = field(default_factory=dict)
    measurements: dict[str, A2LMeasurement] = field(default_factory=dict)

    @property
    def map_count(self) -> int:
        return len(self.characteristics)

    @property
    def measurement_count(self) -> int:
        return len(self.measurements)


# =============================================================================
# Parser
# =============================================================================

def _bitmask_to_bit(mask_str: str) -> int:
    """Convert a bitmask string to bit position."""
    try:
        mask = int(mask_str, 0)  # Handles 0x prefix
    except ValueError:
        return -1
    if mask == 0:
        return -1
    bit = 0
    while mask and not (mask & 1):
        mask >>= 1
        bit += 1
    return bit


def _parse_characteristic_block(block: str) -> Optional[A2LCharacteristic]:
    """Parse a /begin CHARACTERISTIC ... /end CHARACTERISTIC block."""
    lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
    if not lines:
        return None

    char = A2LCharacteristic(name="")

    # First non-empty line is the name
    name_found = False
    for line in lines:
        if not name_found and line and not line.startswith('"'):
            char.name = line.split()[0] if line.split() else ""
            # Check for type on same line
            for ctype in ("VALUE", "CURVE", "MAP", "VAL_BLK", "ASCII"):
                if ctype in line.split():
                    char.char_type = ctype
                    break
            name_found = True
            continue

        # Check for type on its own line
        stripped = line.strip()
        if stripped in ("VALUE", "CURVE", "MAP", "VAL_BLK", "ASCII") and not char.char_type:
            char.char_type = stripped
            continue

        if '"' in line and not char.description:
            match = re.search(r'"([^"]*)"', line)
            if match:
                char.description = match.group(1)

        if '0x' in line and char.address == 0:
            match = re.search(r'0x[0-9A-Fa-f]+', line)
            if match:
                char.address = int(match.group(0), 16)

        if 'DISPLAY_IDENTIFIER' in line:
            parts = line.replace('DISPLAY_IDENTIFIER', '').strip().split()
            if parts:
                char.display_id = parts[0]

        # Detect data type
        for dtype in BOSCH_TYPES:
            if dtype in line:
                char.data_type = dtype
                char.size_bytes = BOSCH_TYPES[dtype][1]
                break

    if char.name and char.address:
        # Convert TriCore address to file offset
        if char.address >= 0x80000000:
            char.file_offset = char.address - 0x80000000
        return char
    return None


def _parse_measurement_block(block: str) -> Optional[A2LMeasurement]:
    """Parse a /begin MEASUREMENT ... /end MEASUREMENT block."""
    lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
    if not lines:
        return None

    meas = A2LMeasurement(name="")

    for line in lines:
        if line and not line.startswith('"') and not meas.name:
            meas.name = line.split()[0] if line.split() else ""
            continue

        if '"' in line and not meas.description:
            match = re.search(r'"([^"]*)"', line)
            if match:
                meas.description = match.group(1)

        if 'ECU_ADDRESS' in line:
            match = re.search(r'0x[0-9A-Fa-f]+', line)
            if match:
                meas.address = int(match.group(0), 16)

        if 'DISPLAY_IDENTIFIER' in line:
            parts = line.replace('DISPLAY_IDENTIFIER', '').strip().split()
            if parts:
                meas.display_id = parts[0]

        if 'BIT_MASK' in line:
            mask_str = line.replace('BIT_MASK', '').strip()
            meas.bitmask = int(mask_str, 0) if mask_str else 0
            meas.bit_position = _bitmask_to_bit(mask_str)

        # Detect data type
        for dtype in BOSCH_TYPES:
            if dtype in line and not meas.data_type:
                meas.data_type = dtype
                meas.size_bytes = BOSCH_TYPES[dtype][1]
                break

    if meas.name:
        return meas
    return None


def parse_a2l(filepath: str) -> A2LFile:
    """
    Parse a Bosch A2L file and extract all characteristics and measurements.

    Args:
        filepath: Path to .a2l file

    Returns:
        A2LFile with parsed maps and measurements
    """
    result = A2LFile(filename=Path(filepath).name)

    with open(filepath, 'r', encoding='latin-1') as f:
        content = f.read()

    # Parse CHARACTERISTIC blocks
    char_blocks = content.split('/begin CHARACTERISTIC')
    char_blocks.pop(0)  # Remove preamble
    for block_raw in char_blocks:
        end_idx = block_raw.find('/end CHARACTERISTIC')
        if end_idx < 0:
            continue
        block = block_raw[:end_idx]
        char = _parse_characteristic_block(block)
        if char:
            result.characteristics[char.name] = char

    # Parse MEASUREMENT blocks
    meas_blocks = content.split('/begin MEASUREMENT')
    meas_blocks.pop(0)
    for block_raw in meas_blocks:
        end_idx = block_raw.find('/end MEASUREMENT')
        if end_idx < 0:
            continue
        block = block_raw[:end_idx]
        meas = _parse_measurement_block(block)
        if meas:
            result.measurements[meas.name] = meas

    return result


def find_codeword_addresses(a2l: A2LFile) -> dict[str, int]:
    """
    Extract addresses for known Funktionsrahmen codewords from parsed A2L.

    Returns dict of codeword_name → file_offset for diagnostic switches
    like CDKAT, CDLSH, CDHSH, etc.
    """
    from .codewords import CODEWORD_DB

    found = {}
    for cw_name in CODEWORD_DB:
        # Check characteristics
        if cw_name in a2l.characteristics:
            char = a2l.characteristics[cw_name]
            found[cw_name] = char.file_offset
        # Check measurements (some codewords are measurements)
        elif cw_name in a2l.measurements:
            meas = a2l.measurements[cw_name]
            if meas.address >= 0x80000000:
                found[cw_name] = meas.address - 0x80000000
            elif meas.address > 0:
                found[cw_name] = meas.address

    return found
