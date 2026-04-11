"""
Immobilizer (IMMO) delete framework for VAG Bosch MED17/ME17/EDC17.

Supports WFS4 (Immo4), WFS5 (Immo5), and WFS6 (Immo6) generations.

IMMO data lives in both EEPROM (DFLASH) and flash (PFLASH). This module
provides EEPROM-based IMMO-OFF as the primary approach, with flash-based
as a secondary option.

WARNING: All patches in this module are UNCONFIRMED placeholders until
validated against real hardware. Do not use on a vehicle without a
known-good backup.
"""

from dataclasses import dataclass, field
from enum import Enum

from .variants import ImmoGeneration


class ImmoMethod(Enum):
    """Approach for disabling the immobilizer."""
    EEPROM = "eeprom"   # Modify DFLASH/EEPROM dump
    FLASH = "flash"     # Modify PFLASH dump


@dataclass
class ImmoField:
    """A single data field within the IMMO data block."""
    name: str
    offset: int         # Offset within the EEPROM/flash file
    length: int         # Length in bytes
    description: str = ""


@dataclass
class ImmoProfile:
    """IMMO data layout for a specific ECU variant or family."""
    variant: str
    generation: ImmoGeneration
    method: ImmoMethod
    eeprom_size: int        # Expected EEPROM file size in bytes
    fields: list[ImmoField]
    status_offset: int      # Offset of IMMO enable/disable status byte
    status_on: int          # Value meaning "IMMO active"
    status_off: int         # Value meaning "IMMO disabled"
    notes: str = ""
    confirmed: bool = False  # Has this been validated on real hardware?


# =============================================================================
# Known IMMO field structures
# =============================================================================
# Sources: weboctopus.nl VAG IMMO editor, CarLabImmo, AARK Kommander,
# community RE from ecuedit.com, MHH Auto, nefmoto.
#
# NOTE: All offsets are PLACEHOLDER/UNCONFIRMED until validated with
# real EEPROM dumps from known-working vehicles.
# =============================================================================

# WFS4 fields (generic structure — offsets vary by variant!)
WFS4_FIELDS = [
    ImmoField("VIN", offset=-1, length=17, description="Vehicle Identification Number"),
    ImmoField("CS", offset=-1, length=16, description="Component Security (12 or 16 bytes)"),
    ImmoField("MAC", offset=-1, length=16, description="Message Authentication Code"),
    ImmoField("PIN", offset=-1, length=4, description="4-digit PIN code"),
]

# WFS5 fields
WFS5_FIELDS = [
    ImmoField("VIN", offset=-1, length=17, description="Vehicle Identification Number"),
    ImmoField("CS", offset=-1, length=16, description="Component Security"),
    ImmoField("MAC", offset=-1, length=16, description="Message Authentication Code"),
    ImmoField("PowerClass", offset=-1, length=2, description="Engine power class code"),
]

# WFS6 fields
WFS6_FIELDS = [
    ImmoField("VIN", offset=-1, length=17, description="Vehicle Identification Number"),
    ImmoField("VIN_Encrypted", offset=-1, length=17, description="Encrypted VIN"),
    ImmoField("MAC", offset=-1, length=16, description="Message Authentication Code"),
    ImmoField("PowerClass", offset=-1, length=2, description="Engine power class code"),
    ImmoField("FAZIT", offset=-1, length=8, description="FAZIT Identification"),
]


# =============================================================================
# IMMO profile database (placeholder entries — need real offset confirmation)
# =============================================================================

IMMO_PROFILES: dict[str, ImmoProfile] = {
    # Example placeholder — real offsets TBD from EEPROM analysis
    "MED17.5_WFS4_EEPROM": ImmoProfile(
        variant="MED17.5",
        generation=ImmoGeneration.WFS4,
        method=ImmoMethod.EEPROM,
        eeprom_size=32768,  # 32KB
        fields=WFS4_FIELDS,
        status_offset=-1,   # TBD
        status_on=0x01,
        status_off=0x00,
        notes="PLACEHOLDER — offsets unconfirmed. Need real 32KB EEPROM dump to map.",
        confirmed=False,
    ),
    "MED17.1_WFS5_EEPROM": ImmoProfile(
        variant="MED17.1",
        generation=ImmoGeneration.WFS5,
        method=ImmoMethod.EEPROM,
        eeprom_size=131072,  # 128KB
        fields=WFS5_FIELDS,
        status_offset=-1,   # TBD
        status_on=0x01,
        status_off=0x00,
        notes="PLACEHOLDER — offsets unconfirmed.",
        confirmed=False,
    ),
}


# =============================================================================
# IMMO analysis functions
# =============================================================================

def detect_immo_generation(eeprom: bytes) -> ImmoGeneration | None:
    """
    Attempt to detect the IMMO generation from an EEPROM dump.

    Heuristics:
    - Search for VIN pattern (17 ASCII characters matching VIN format)
    - Check surrounding structure for WFS4/5/6 signatures
    """
    # VIN pattern: 17 uppercase alphanumeric chars (no I, O, Q)
    import re
    text = eeprom.decode("latin-1", errors="replace")
    vin_pattern = re.compile(r'[A-HJ-NPR-Z0-9]{17}')
    matches = list(vin_pattern.finditer(text))

    if not matches:
        return None

    # If we find a VIN, check the EEPROM size as a rough gen indicator
    size = len(eeprom)
    if size == 32768:
        return ImmoGeneration.WFS4  # Most 32KB EEPROMs are WFS4
    elif size == 65536:
        return ImmoGeneration.WFS5  # 64KB often WFS5
    elif size == 131072:
        return ImmoGeneration.WFS5  # 128KB can be WFS5 or WFS6
    else:
        return ImmoGeneration.UNKNOWN


def find_vin_in_eeprom(eeprom: bytes) -> list[tuple[int, str]]:
    """
    Scan EEPROM for VIN strings.

    Returns list of (offset, vin_string) tuples.
    """
    import re
    text = eeprom.decode("latin-1", errors="replace")
    vin_pattern = re.compile(r'[A-HJ-NPR-Z0-9]{17}')
    results = []
    for m in vin_pattern.finditer(text):
        results.append((m.start(), m.group()))
    return results


def apply_immo_off_eeprom(eeprom: bytearray, profile: ImmoProfile) -> bool:
    """
    Apply IMMO-OFF to an EEPROM dump using the given profile.

    Returns True if the patch was applied successfully.

    WARNING: This modifies the data in-place. The EEPROM checksum
    must be recorrected after this operation.
    """
    if not profile.confirmed:
        raise ValueError(
            f"IMMO profile '{profile.variant}' has UNCONFIRMED offsets. "
            "Do not use on real hardware without manual verification."
        )

    if len(eeprom) != profile.eeprom_size:
        raise ValueError(
            f"EEPROM size mismatch: expected {profile.eeprom_size}, "
            f"got {len(eeprom)}"
        )

    if profile.status_offset < 0:
        raise ValueError("Status offset not defined for this profile")

    eeprom[profile.status_offset] = profile.status_off
    return True


# =============================================================================
# Flash-based IMMO defeat — byte pattern scan-and-replace in PFLASH
# =============================================================================
# Unlike the EEPROM approach above, these work directly on the firmware
# binary (the same file the scanner/patcher operates on). The ECU's IMMO
# check routine contains a recognizable byte sequence; replacing specific
# bytes within that sequence disables the check.
#
# This approach is cross-variant: the same pattern appears across EDC17
# binaries regardless of software version, because the IMMO check is
# part of the Bosch base software (ASW), not the calibration.
# =============================================================================


@dataclass
class FlashImmoPattern:
    """A byte-pattern IMMO defeat that works on PFLASH firmware binaries."""
    name: str
    description: str
    search: bytes
    replace: bytes
    ecu_family: str
    confirmed: bool = False
    notes: str = ""

    def __post_init__(self):
        if len(self.search) != len(self.replace):
            raise ValueError(
                f"Pattern length mismatch: search={len(self.search)}B, "
                f"replace={len(self.replace)}B"
            )


FLASH_IMMO_PATTERNS = [
    FlashImmoPattern(
        name="EDC17 IMMO-OFF (MPC5xx)",
        description=(
            "EDC17 immobilizer defeat for MPC5xx (PowerPC) based ECUs. "
            "Tested across VAG and non-VAG EDC17 diesel variants "
            "(VW, Audi, Seat, Skoda, Citroen, Ford, Opel, Renault, "
            "Fiat, Peugeot). Does NOT apply to TriCore-based ECUs "
            "(MED17, ME17) — the byte pattern is MPC5xx PowerPC "
            "instruction encoding."
        ),
        search=bytes.fromhex("F00FF480208B022022"),
        replace=bytes.fromhex("F00FF4802000008212"),
        ecu_family="EDC17",
        confirmed=True,
        notes=(
            "9-byte MPC5xx pattern: first 5 bytes are anchor "
            "(F0 0F F4 80 20), last 4 bytes are modified. "
            "Community-tested across multiple OEMs. Pattern lives "
            "in ASW area, not calibration. Not present in TriCore "
            "binaries (MED17/ME17) — verified against 77+ files."
        ),
    ),
]


@dataclass
class FlashImmoResult:
    """Result of a flash-based IMMO operation."""
    success: bool
    pattern_name: str
    address: int
    description: str
    warnings: list = field(default_factory=list)


def scan_flash_immo(data: bytes) -> list[tuple[FlashImmoPattern, int]]:
    """
    Scan a firmware binary for known IMMO byte patterns.

    Returns list of (pattern, offset) tuples for all matches found.
    """
    results = []
    for pattern in FLASH_IMMO_PATTERNS:
        offset = data.find(pattern.search)
        if offset >= 0:
            results.append((pattern, offset))
    return results


def apply_flash_immo_off(data: bytearray,
                         pattern: FlashImmoPattern | None = None
                         ) -> FlashImmoResult:
    """
    Apply a flash-based IMMO defeat to a firmware binary.

    If no pattern is specified, scans for all known patterns and applies
    the first confirmed match.
    """
    warnings = []

    if pattern is None:
        matches = scan_flash_immo(bytes(data))
        confirmed = [(p, off) for p, off in matches if p.confirmed]

        if not confirmed:
            if matches:
                return FlashImmoResult(
                    success=False, pattern_name="", address=-1,
                    description=(
                        f"Found {len(matches)} pattern(s) but none are confirmed."
                    ),
                    warnings=[f"Unconfirmed: {p.name} at 0x{off:06X}"
                              for p, off in matches],
                )
            return FlashImmoResult(
                success=False, pattern_name="", address=-1,
                description="No known IMMO patterns found in this binary.",
                warnings=[],
            )

        pattern, offset = confirmed[0]
    else:
        offset = data.find(pattern.search)
        if offset < 0:
            return FlashImmoResult(
                success=False, pattern_name=pattern.name, address=-1,
                description=f"Pattern '{pattern.name}' not found in binary.",
                warnings=[],
            )

    end = offset + len(pattern.search)
    if data[offset:end] != pattern.search:
        return FlashImmoResult(
            success=False, pattern_name=pattern.name, address=offset,
            description="Pattern bytes changed since scan — aborting.",
            warnings=["Possible data corruption"],
        )

    data[offset:end] = pattern.replace
    warnings.append(
        "IMMO-OFF applied. Checksum correction required before flashing."
    )

    return FlashImmoResult(
        success=True,
        pattern_name=pattern.name,
        address=offset,
        description=(
            f"IMMO-OFF: {pattern.name} at 0x{offset:06X}. "
            f"{len(pattern.search)} bytes modified."
        ),
        warnings=warnings,
    )
