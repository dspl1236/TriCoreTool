"""
Engine/chassis swap profiles for Bosch MED17/ME17 ECUs.

Each swap profile defines:
  - Source ECU (what's going into the car)
  - Target chassis (what car it's going into)
  - Required patches (IMMO, DTC, VIN, transmission, speed limiter)
  - Known CAN bus issues and wiring notes

Profiles are built from real swap projects and FlashDaten analysis.
"""

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class TransmissionType(Enum):
    MANUAL = "MT"
    AUTO_TIPTRONIC = "AT"
    DSG = "DSG"
    CVT = "CVT"


class SwapDifficulty(Enum):
    SIMPLE = "simple"       # Same platform, same trans type
    MODERATE = "moderate"   # Cross-platform or trans conversion
    COMPLEX = "complex"     # Different engine family + platform


@dataclass
class SwapPatch:
    """A specific modification needed for a swap."""
    name: str
    category: str           # "IMMO", "DTC", "VIN", "TRANS", "SPEED", "CAN"
    description: str
    tricoretool_command: str = ""   # CLI command to apply this patch
    manual_steps: str = ""         # Steps that can't be automated
    verified: bool = False


@dataclass
class SwapProfile:
    """Complete swap recipe for a specific engine/chassis combination."""
    name: str
    description: str
    difficulty: SwapDifficulty
    
    # Source (ECU going into the car)
    source_ecu_variant: str         # e.g. "ME17.5.6"
    source_ecu_pn_pattern: str      # e.g. "07K906055"
    source_engine: str              # e.g. "EA390 2.5L 5-cyl CBTA"
    source_trans: TransmissionType
    
    # Target (the car receiving the engine)
    target_chassis: str             # e.g. "B6 Passat"
    target_trans: TransmissionType
    target_original_ecu: str        # e.g. "MED17.5 06J906026"
    
    # Patches
    patches: list[SwapPatch] = field(default_factory=list)
    
    # Notes
    can_bus_notes: str = ""
    wiring_notes: str = ""
    known_issues: str = ""


# =============================================================================
# IMMO patch definitions
# =============================================================================

IMMO_OFF_07K_M = SwapPatch(
    name="IMMO Off (07K906055M)",
    category="IMMO",
    description="Disable immobilizer — allows engine start without matched key/cluster",
    tricoretool_command="",  # Currently done externally
    manual_steps=(
        "Patch 2 regions in PFLASH:\n"
        "  0x005630: 8B022022 → 00008212\n"
        "  0x00FEF8: 2EFBA02B → 570F4CE9\n"
        "Or use weboctopus.nl IMMO-off service with full bench read"
    ),
    verified=True,
)

# =============================================================================
# DTC swap kit patch
# =============================================================================

DTC_SWAP_KIT_07K = SwapPatch(
    name="DTC Swap Kit (full diagnostic disable)",
    category="DTC",
    description=(
        "Disable all 1703 diagnostic functions in the 07K ECU.\n"
        "Prevents CEL for missing/different sensors, CAN mismatches,\n"
        "and transmission-related faults from auto→manual conversion."
    ),
    tricoretool_command="tricoretool dtc INPUT.bin --preset SWAP_KIT --fix-checksums -o OUTPUT.bin",
    verified=True,
)

DTC_SWAP_KIT_CCTA = SwapPatch(
    name="DTC Swap Kit (CCTA diagnostic disable)",
    category="DTC",
    description=(
        "Disable all 773-2830 diagnostic functions in CCTA ECU.\n"
        "For engine-out swaps or emission equipment removal."
    ),
    tricoretool_command="tricoretool dtc INPUT.bin --preset SWAP_KIT --fix-checksums -o OUTPUT.bin",
    verified=True,
)

# =============================================================================
# VIN change patch
# =============================================================================

VIN_CHANGE = SwapPatch(
    name="VIN Change",
    category="VIN",
    description=(
        "Update VIN in ECU to match target chassis.\n"
        "Required for registration and OBD inspection.\n"
        "VIN is stored in customer block (0x4000+) and EEPROM."
    ),
    manual_steps=(
        "1. Read full ECU (PFLASH + EEPROM) via bench mode\n"
        "2. Locate VIN string in customer block (0x4000-0x5000)\n"
        "   Search for 17-char ASCII string matching old VIN\n"
        "3. Replace with new chassis VIN (same length, ASCII)\n"
        "4. VIN also stored in EEPROM — update there too\n"
        "5. Fix checksums after modification"
    ),
    verified=True,
)

# =============================================================================
# Speed limiter patch
# =============================================================================

SPEED_LIMIT_SET = SwapPatch(
    name="Speed Limiter Verification",
    category="SPEED",
    description=(
        "Verify speed limiter is set appropriately for the swap.\n"
        "07K stock: 201.2 or 250.0 km/h depending on market.\n"
        "Can be raised/lowered as needed."
    ),
    tricoretool_command="tricoretool scan INPUT.bin  # Shows current speed limiter",
    verified=True,
)

# =============================================================================
# Checksum correction
# =============================================================================

CHECKSUM_FIX = SwapPatch(
    name="Checksum Correction",
    category="CHECKSUM",
    description=(
        "Fix CRC32+RSA checksums after all modifications.\n"
        "Required for OBD flash. Not needed for bench flash (KTag/Kess)."
    ),
    tricoretool_command="tricoretool checksum INPUT.bin --fix -o OUTPUT.bin",
    verified=True,
)

# =============================================================================
# Swap profiles
# =============================================================================

SWAP_PROFILES = {
    "B6_TSI_TO_B7_25L": SwapProfile(
        name="B6 Passat TSI → B7 2.5L Swap",
        description=(
            "Andrew's project: 2009 VW Passat B6 (originally CCTA 2.0TSI auto)\n"
            "converted to manual, now receiving 2013 B7 Passat 2.5L engine + ECU.\n"
            "CC ECU was previously used; now switching to 07K906055 ME17.5.6."
        ),
        difficulty=SwapDifficulty.COMPLEX,
        source_ecu_variant="ME17.5.6",
        source_ecu_pn_pattern="07K906055",
        source_engine="EA390 2.5L 5-cyl CBTA (170HP, port injection, NA)",
        source_trans=TransmissionType.AUTO_TIPTRONIC,
        target_chassis="B6 Passat (2009)",
        target_trans=TransmissionType.MANUAL,
        target_original_ecu="MED17.5 06J906026 (CCTA 2.0TSI)",
        patches=[
            IMMO_OFF_07K_M,
            VIN_CHANGE,
            DTC_SWAP_KIT_07K,
            SPEED_LIMIT_SET,
            CHECKSUM_FIX,
        ],
        can_bus_notes=(
            "B6 gateway may not recognize B7 ECU CAN messages.\n"
            "Instrument cluster expects specific RPM/coolant/fuel signals.\n"
            "ABS/ESP module expects engine torque messages from ECU.\n"
            "Gateway coding update may be needed via VCDS/ODIS."
        ),
        wiring_notes=(
            "Auto→Manual: reverse light switch needs manual wiring.\n"
            "Clutch switch (cruise control interlock) needs connection.\n"
            "Neutral safety switch → clutch pedal switch adaptation.\n"
            "B7 2.5L uses different injector connector (port vs DI).\n"
            "5-cyl coil pack wiring different from 4-cyl."
        ),
        known_issues=(
            "B6 cluster may not display RPM correctly with B7 ECU.\n"
            "AC compressor clutch signal may need rewiring.\n"
            "Power steering may throw CAN faults (different torque model).\n"
            "EPC light may illuminate due to throttle body differences."
        ),
    ),
    
    "CCTA_CAT_DELETE": SwapProfile(
        name="CCTA Cat Delete / O2 Sensor Delete",
        description=(
            "Remove catalytic converter and/or post-cat O2 sensor.\n"
            "Common for turbo-back exhaust on Stage 2+ tunes."
        ),
        difficulty=SwapDifficulty.SIMPLE,
        source_ecu_variant="MED17.5",
        source_ecu_pn_pattern="06J906026",
        source_engine="EA888 2.0L TSI CCTA",
        source_trans=TransmissionType.MANUAL,  
        target_chassis="Any B6/B7/CC with CCTA",
        target_trans=TransmissionType.MANUAL,
        target_original_ecu="MED17.5 06J906026",
        patches=[
            DTC_SWAP_KIT_CCTA,
            CHECKSUM_FIX,
        ],
        known_issues=(
            "Post-cat lambda heater circuit will throw P0141 without DTC disable.\n"
            "Catalyst efficiency P0420 will illuminate without DTC disable.\n"
            "Some states require cat for emissions inspection."
        ),
    ),
    
    "07K_AUTO_TO_MANUAL": SwapProfile(
        name="07K 2.5L Auto → Manual Conversion",
        description=(
            "Convert 07K ECU from automatic transmission mode to manual.\n"
            "Requires IMMO adaptation + DTC disable for missing TCU."
        ),
        difficulty=SwapDifficulty.MODERATE,
        source_ecu_variant="ME17.5.6",
        source_ecu_pn_pattern="07K906055",
        source_engine="EA390 2.5L 5-cyl",
        source_trans=TransmissionType.AUTO_TIPTRONIC,
        target_chassis="Any B6/B7 Passat or Jetta/Golf with 07K",
        target_trans=TransmissionType.MANUAL,
        target_original_ecu="ME17.5.6 07K906055",
        patches=[
            IMMO_OFF_07K_M,
            SwapPatch(
                name="Transmission Type Flag",
                category="TRANS",
                description=(
                    "The ME17.5.6 auto variant expects TCU CAN messages.\n"
                    "Without DTC disable, missing TCU triggers multiple DTCs.\n"
                    "Transmission type may be encoded in long coding or\n"
                    "codeword CW_GETRIEBE in the customer variant dataset."
                ),
                manual_steps=(
                    "Option A: DTC swap kit (disables all trans-related DTCs)\n"
                    "Option B: Find CW_GETRIEBE codeword and set to 0 (MT)\n"
                    "  — Requires A2L/DAMOS map of customer block layout"
                ),
            ),
            DTC_SWAP_KIT_07K,
            CHECKSUM_FIX,
        ],
        wiring_notes=(
            "Clutch pedal position switch → connect to ECU cruise control input.\n"
            "Remove/bypass neutral safety switch circuit.\n"
            "Reverse light switch needs manual activation wiring."
        ),
    ),
}


def get_swap_profile(name: str) -> Optional[SwapProfile]:
    """Look up a swap profile by name."""
    return SWAP_PROFILES.get(name)


def list_swap_profiles() -> dict[str, str]:
    """Return all available swap profiles with descriptions."""
    return {name: p.description.split("\n")[0] for name, p in SWAP_PROFILES.items()}
