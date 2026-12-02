"""
Bosch Funktionsrahmen codeword database for MED17/ME17/EDC17.

This module defines the Bosch standard map/codeword naming convention
that is CONSISTENT across MED17 subvariants. While absolute addresses
change per software version, the codeword NAMES and their semantics
are stable across the entire x17 family.

This enables cross-ECU patching: find a codeword by name in any binary,
and the patch logic is the same regardless of subvariant.

Naming convention (German abbreviations from Funktionsrahmen):
  KF  = Kennfeld (2D map / characteristic field)
  KL  = Kennlinie (1D curve / characteristic line)
  CD  = Codewort Diagnose (diagnostic codeword — enable/disable switch)
  CW  = Codewort (general codeword)
  CL  = Code Klasse (error class assignment)
  MD  = Maximales Drehmoment (maximum torque)
  LD  = Ladedruck (boost pressure)

Source: ME7 Funktionsrahmen (public), nefmoto.com, s4wiki.com/wiki/Tuning,
ecuedit.com community, ME7Tuner (KalebKE/ME7Tuner), DAMOS file naming.
"""

from dataclasses import dataclass, field
from enum import Enum


class CodewordCategory(Enum):
    """Functional category for codewords."""
    LAMBDA_DIAG = "lambda_diagnostics"
    CAT_DIAG = "catalyst_diagnostics"
    O2_HEATER = "o2_heater_diagnostics"
    SAI_DIAG = "secondary_air_diagnostics"
    EGR_DIAG = "egr_diagnostics"
    EVAP_DIAG = "evap_diagnostics"
    TORQUE_LIMIT = "torque_limiters"
    TORQUE_MONITOR = "torque_monitoring"
    BOOST_CONTROL = "boost_control"
    IGNITION = "ignition"
    FUELING = "fueling"
    REV_LIMIT = "rev_limiters"
    SPEED_LIMIT = "speed_limiters"
    VVT_CAM = "variable_valve_timing"
    MISC_DIAG = "misc_diagnostics"


class CodewordType(Enum):
    """Data type of the codeword."""
    SWITCH = "switch"       # 1-byte on/off (0x00/0x01)
    SCALAR = "scalar"       # Single numeric value (1/2/4 bytes)
    MAP_1D = "map_1d"       # 1D curve (KL)
    MAP_2D = "map_2d"       # 2D map (KF)
    BITMASK = "bitmask"     # Bitmask field


@dataclass
class BoschCodeword:
    """
    A Bosch Funktionsrahmen codeword definition.

    These are consistent across MED17/ME17 variants by NAME —
    the address changes per software version, but the name and
    semantics are stable.
    """
    name: str                       # Bosch codeword name (e.g. "CDKAT")
    full_name: str                  # German full name
    english: str                    # English description
    category: CodewordCategory
    cw_type: CodewordType
    stock_value: int | None = None   # Typical stock value (for switches)
    patch_value: int | None = None   # Value to disable/modify
    size: int = 1                   # Byte size (for switches/scalars)
    notes: str = ""
    # ME7 equivalent name (if different)
    me7_name: str | None = None
    # Whether this codeword exists on MED17, ME17, or both
    applies_to: list[str] = field(default_factory=lambda: ["MED17", "ME17"])


# =============================================================================
# Lambda / O2 sensor diagnostic codewords
# =============================================================================
# These control post-catalyst lambda sensor monitoring and diagnostics.
# Setting to 0 disables the diagnostic check → no DTC stored.
#
# CRITICAL: These are the SAME names on ME7 and MED17. The ME7Tuner project
# confirms: "the map names change (KFMIOP → KFLMIOP), but the physics doesn't"
# For diagnostic codewords, the names are even more stable — CDKAT, CDLSH etc.
# carry over directly.
# =============================================================================

LAMBDA_O2_CODEWORDS = [
    BoschCodeword(
        "CDKAT", "Codewort Diagnose Katalysator",
        "Catalyst diagnosis enable (OBDII mode)",
        CodewordCategory.CAT_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Master switch for cat efficiency monitoring. "
              "Disabling prevents P0420/P0430.",
    ),
    BoschCodeword(
        "CDLSH", "Codewort Diagnose Lambda-Sonde Hinter Kat",
        "Post-cat lambda sensor diagnosis enable",
        CodewordCategory.LAMBDA_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Controls post-cat O2 sensor monitoring. "
              "Disabling prevents P0140/P0160.",
    ),
    BoschCodeword(
        "CDHSH", "Codewort Diagnose Heizung Sonde Hinter Kat",
        "Post-cat O2 heater diagnosis enable",
        CodewordCategory.O2_HEATER, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Controls heater circuit monitoring for post-cat sensor. "
              "Disabling prevents P0141/P0161.",
    ),
    BoschCodeword(
        "CDHSHE", "Codewort Diagnose Heizung Sonde Hinter Kat Endstufe",
        "Post-cat O2 heater amplifier diagnosis enable",
        CodewordCategory.O2_HEATER, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Heater driver stage monitoring. "
              "Disable alongside CDHSH for full heater diag removal.",
    ),
    BoschCodeword(
        "CDLASH", "Codewort Diagnose Lambda-Sonden Alterung SHK",
        "Lambda sensor aging diagnosis (post-cat) enable",
        CodewordCategory.LAMBDA_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Sensor degradation/aging monitoring.",
    ),
    BoschCodeword(
        "CDLSHV", "Codewort Diagnose Lambda-Sonde Hinter Kat Vertauschung",
        "Lambda sensor interchange recognition enable",
        CodewordCategory.LAMBDA_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Detects if bank 1/2 post-cat sensors are swapped.",
    ),
    BoschCodeword(
        "CWDLSAHK", "Codewort Diagnose Lambda-Sonden Alterung Hinter Kat",
        "Code word for probe aging after catalyst",
        CodewordCategory.LAMBDA_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="ME7-specific name, may appear as CDLASH on MED17.",
        me7_name="CWDLSAHK",
    ),
]

# Error class assignments — these set the DTC severity/behavior
LAMBDA_O2_ERROR_CLASSES = [
    BoschCodeword(
        "CLAHSH", "Code Klasse Lambda Heizung Sonde Hinter Kat",
        "Error class: Bank 1 post-cat O2 sensor heater",
        CodewordCategory.O2_HEATER, CodewordType.SCALAR,
        notes="DFC class assignment for post-cat heater fault (Bank 1). "
              "Setting to 0 or specific mask value suppresses DTC storage.",
    ),
    BoschCodeword(
        "CLAHSH2", "Code Klasse Lambda Heizung Sonde Hinter Kat Bank 2",
        "Error class: Bank 2 post-cat O2 sensor heater",
        CodewordCategory.O2_HEATER, CodewordType.SCALAR,
        notes="Bank 2 equivalent of CLAHSH.",
    ),
    BoschCodeword(
        "CLAHSHE", "Code Klasse Lambda Heizung Sonde Hinter Kat Endstufe",
        "Error class: Bank 1 post-cat O2 heater amplifier",
        CodewordCategory.O2_HEATER, CodewordType.SCALAR,
    ),
    BoschCodeword(
        "CLAHSHE2", "Code Klasse Lambda Heizung Sonde Hinter Kat Endstufe 2",
        "Error class: Bank 2 post-cat O2 heater amplifier",
        CodewordCategory.O2_HEATER, CodewordType.SCALAR,
    ),
    BoschCodeword(
        "CLRHK", "Codewort Lambda-Regelung Hinter Kat",
        "Code word for post-cat lambda control on/off",
        CodewordCategory.LAMBDA_DIAG, CodewordType.SCALAR,
        notes="Controls closed-loop lambda regulation using post-cat sensor. "
              "May need to be set to specific value (e.g. 73 on ME7).",
    ),
]


# =============================================================================
# Tuning map codewords (consistent names across ME7 → MED17)
# =============================================================================

TUNING_MAP_CODEWORDS = [
    # Torque / Load
    BoschCodeword(
        "KFMIOP", "Kennfeld Mindest-Optimal Punkt",
        "Optimal engine torque map (torque → load inverse lookup)",
        CodewordCategory.TORQUE_LIMIT, CodewordType.MAP_2D,
        notes="Converts driver torque request to target cylinder filling. "
              "KFMIOP is the inverse of KFMIRL. Both must be edited together. "
              "On MED17 with DS1, may appear as KFLMIOP.",
        me7_name="KFMIOP",
    ),
    BoschCodeword(
        "KFMIRL", "Kennfeld Mindest-Rückwärts Lastpunkt",
        "Requested engine load map (load → torque forward lookup)",
        CodewordCategory.TORQUE_LIMIT, CodewordType.MAP_2D,
        notes="Primary load request table. Defines torque output vs RPM/load. "
              "On MED17 with DS1, may appear as KFLMIRL.",
        me7_name="KFMIRL",
    ),
    BoschCodeword(
        "MDMAXNMOT", "Maximales Drehmoment Nennmotor",
        "Maximum engine torque limiter",
        CodewordCategory.TORQUE_LIMIT, CodewordType.MAP_2D,
        notes="Primary torque ceiling. Must be raised for any power increase.",
    ),
    BoschCodeword(
        "MDMAXNMOB", "Maximales Drehmoment Nennmotor Begrenzung",
        "Maximum engine torque limiter (secondary)",
        CodewordCategory.TORQUE_LIMIT, CodewordType.MAP_2D,
        notes="Secondary torque limiter, often boost-pressure based.",
    ),

    # Ignition
    BoschCodeword(
        "KFZW", "Kennfeld Zündwinkel",
        "Ignition timing base map (spark advance)",
        CodewordCategory.IGNITION, CodewordType.MAP_2D,
        notes="Primary spark advance table. Axes: RPM × load. "
              "This is the most important ignition map.",
    ),
    BoschCodeword(
        "KFZWOP", "Kennfeld Zündwinkel Optimal Punkt",
        "Ignition timing correction f(torque)",
        CodewordCategory.IGNITION, CodewordType.MAP_2D,
        notes="Spark advance correction based on optimal operating point.",
    ),
    BoschCodeword(
        "KFZWMN", "Kennfeld Zündwinkel Minimum",
        "Minimum ignition timing map (knock safety floor)",
        CodewordCategory.IGNITION, CodewordType.MAP_2D,
        notes="Absolute minimum spark advance — knock safety limit. "
              "ECU will never retard below this value.",
    ),

    # Boost
    BoschCodeword(
        "KFLBTS", "Kennfeld Ladedruck Tabelle Soll",
        "Boost pressure target map",
        CodewordCategory.BOOST_CONTROL, CodewordType.MAP_2D,
        notes="On MED17, boost is often controlled via relative cylinder "
              "fill (KFMIRL) rather than direct pressure targets. "
              "Not all MED17 variants have an explicit boost target map.",
        applies_to=["MED17"],
    ),
    BoschCodeword(
        "LDRXN", "Ladedruckregelung Sollwert Normiert",
        "Requested boost pressure (normalized)",
        CodewordCategory.BOOST_CONTROL, CodewordType.MAP_2D,
        notes="ME7 primary boost target. On MED17, boost is typically "
              "managed through torque/fill model instead.",
        applies_to=["ME7"],
    ),
    BoschCodeword(
        "KFLDIMX", "Kennfeld Ladedruck Maximum",
        "Maximum boost pressure (altitude compensation)",
        CodewordCategory.BOOST_CONTROL, CodewordType.MAP_2D,
        notes="Absolute boost ceiling. Must be raised to match any "
              "increase in boost targets.",
    ),
    BoschCodeword(
        "KFATLAMS", "Kennfeld Atmosphärischer Lambda Sollwert",
        "Atmospheric lambda target map",
        CodewordCategory.FUELING, CodewordType.MAP_2D,
    ),
    BoschCodeword(
        "KFATMKRS", "Kennfeld Atmosphärischer Temperatur Korrekturfaktor",
        "Atmospheric temperature correction factor map",
        CodewordCategory.FUELING, CodewordType.MAP_2D,
    ),

    # Fuel
    BoschCodeword(
        "KFTVSA", "Kennfeld Thermische Ventilsteuerzeit Anpassung",
        "Injection timing / valve timing adaptation map",
        CodewordCategory.FUELING, CodewordType.MAP_2D,
        notes="Injection timing map. Address confirmed on MED17.2 (Ford): 0x553AF.",
    ),

    # Limiters
    BoschCodeword(
        "NMAX", "Nenndrehzahl Maximum",
        "Maximum RPM (rev limiter)",
        CodewordCategory.REV_LIMIT, CodewordType.SCALAR,
        size=2,
        notes="Rev limiter setpoint. Typically 16-bit value.",
    ),
    BoschCodeword(
        "VMAX", "Geschwindigkeit Maximum",
        "Maximum vehicle speed (speed limiter)",
        CodewordCategory.SPEED_LIMIT, CodewordType.SCALAR,
        size=2,
        notes="Speed limiter in km/h. Set to 255 or 0 to effectively remove.",
    ),

    # Driver wish / pedal
    BoschCodeword(
        "KFPED", "Kennfeld Pedalwertgeber",
        "Accelerator pedal characteristic map (driver wish)",
        CodewordCategory.TORQUE_LIMIT, CodewordType.MAP_2D,
        notes="Maps pedal position to torque request. "
              "Modifying changes throttle response feel.",
    ),
]


# =============================================================================
# SAI / EGR / EVAP diagnostic codewords
# =============================================================================

EMISSIONS_CODEWORDS = [
    BoschCodeword(
        "CDSAI", "Codewort Diagnose Sekundärluft",
        "Secondary Air Injection diagnosis enable",
        CodewordCategory.SAI_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Disabling prevents P0410/P0411/P0412 DTCs.",
    ),
    BoschCodeword(
        "CDAGR", "Codewort Diagnose Abgasrückführung",
        "EGR diagnosis enable",
        CodewordCategory.EGR_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Disabling prevents P0401/P0402 DTCs.",
    ),
    BoschCodeword(
        "CDTANKL", "Codewort Tankleckdiagnose",
        "EVAP tank leak diagnosis enable",
        CodewordCategory.EVAP_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Disabling prevents P0455/P0456 DTCs.",
    ),
    BoschCodeword(
        "CDTES", "Codewort Diagnose Tankentlüftungssystem",
        "EVAP purge system diagnosis enable",
        CodewordCategory.EVAP_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Disabling prevents P0441 DTCs.",
    ),
    BoschCodeword(
        "CDDMTL", "Codewort Diagnose Diagnosemodul Tank-Leckage",
        "EVAP leak-detection pump (DM-TL) diagnosis enable",
        CodewordCategory.EVAP_DIAG, CodewordType.SWITCH,
        stock_value=1, patch_value=0,
        notes="Often already 0 on stock files.",
    ),
]


# =============================================================================
# Cross-ECU patch templates
# =============================================================================
# These define WHAT to do, not WHERE. The "where" comes from either
# DAMOS/A2L definitions or pattern-matching in the binary.
# =============================================================================

@dataclass
class CrossECUPatch:
    """
    A patch definition that works across MED17/ME17 subvariants.

    Instead of hardcoded addresses, this references codewords by name.
    The tool must locate the codeword address in the specific binary
    (via DAMOS, pattern scan, or known SW→address lookup).
    """
    name: str
    description: str
    codewords: list[str]    # List of codeword names to modify
    category: str
    notes: str = ""


# Pre-built cross-ECU patch templates
CROSS_PATCHES = {
    "O2_DELETE": CrossECUPatch(
        name="Post-Cat O2 / Lambda Delete",
        description="Disable all post-catalyst lambda sensor monitoring and diagnostics. "
                    "Prevents P0420, P0430, P0140, P0160, P0141, P0161.",
        codewords=[
            "CDKAT",    # Cat diagnosis OFF
            "CDLSH",    # Post-cat lambda diagnosis OFF
            "CDHSH",    # Post-cat heater diagnosis OFF
            "CDHSHE",   # Post-cat heater amp diagnosis OFF
            "CDLASH",   # Lambda aging diagnosis OFF
            "CDLSHV",   # Lambda interchange recognition OFF
        ],
        category="emissions",
        notes="This is the minimum set for a decat/sports-cat install. "
              "May also need CLAHSH/CLAHSHE error class changes on some variants. "
              "Same codeword names apply on ME7 and MED17.",
    ),
    "SAI_DELETE": CrossECUPatch(
        name="Secondary Air Injection Delete",
        description="Disable SAI system monitoring. "
                    "Prevents P0410, P0411, P0412.",
        codewords=["CDSAI", "CDSLS", "CDSLSE"],
        category="emissions",
    ),
    "EGR_DELETE": CrossECUPatch(
        name="EGR Valve Delete",
        description="Disable EGR monitoring. "
                    "Prevents P0401, P0402.",
        codewords=["CDAGR"],
        category="emissions",
    ),
    "EVAP_DELETE": CrossECUPatch(
        name="EVAP System Delete",
        description="Disable EVAP system monitoring. "
                    "Prevents P0441, P0455, P0456.",
        codewords=["CDTANKL", "CDTES", "CDDMTL"],
        category="emissions",
    ),
    "FULL_DECAT": CrossECUPatch(
        name="Full Decat Package",
        description="Complete decat: O2 delete + SAI delete + all related error classes.",
        codewords=[
            "CDKAT", "CDLSH", "CDHSH", "CDHSHE", "CDLASH", "CDLSHV",
            "CDSAI",
            "CLAHSH", "CLAHSH2", "CLAHSHE", "CLAHSHE2",
        ],
        category="emissions",
        notes="The nuclear option. Disables all cat/lambda/SAI diagnostics. "
              "For motorsport use only.",
    ),
}


# =============================================================================
# Community-sourced address examples (SW-version specific!)
# =============================================================================
# These are from ecuedit.com, MHH Auto, nefmoto forums.
# They are EXAMPLES from specific SW versions — NOT universal!
# =============================================================================

COMMUNITY_ADDRESS_EXAMPLES: dict[str, dict[str, int]] = {
    # MED17.2 (Ford Fiesta ST EcoBoost) — from MHH Auto
    "MED17.2_FORD_EXAMPLE": {
        "CDKAT": 0x5EEE8,
        "CDLSH": 0x5EEEF,
        "KFZWMN": 0x6667A,  # 16x12 map
        "KFTVSA": 0x553AF,
    },
    # MED17.x (unspecified variant) — from ecuedit.com
    "MED17_ECUEDIT_EXAMPLE": {
        "LAMBDA_DEACT_1": 0x55960,  # 1x1, 1=on 0=off
        "LAMBDA_DEACT_2": 0x55961,
        "CAT_DIAG": 0x55965,
        "LAMBDA_DEACT_3": 0x55972,
    },
    # MED17.5.5 (Golf 6 1.4 TSI) — from ecuedit.com
    "MED17.5.5_GOLF6_EXAMPLE": {
        "KFMIOP": 0x58366,
        "KFMIRL": 0x585EA,
        "REQ_NM": 0x5DFAA,
        "KFZW": 0x5C71A,
        "KFLBTS": 0x5651D,
        "RAIL_PRESSURE": 0x547E8,
    },
}


# =============================================================================
# Codeword scanner — find codewords by pattern in binary
# =============================================================================

def find_codeword_by_name(data: bytes, name: str) -> list[int]:
    """
    Search binary for ASCII occurrence of a codeword name.

    Some DAMOS-instrumented binaries embed codeword names as ASCII strings
    near or within the calibration area. This won't work on all binaries
    but is worth trying.

    Returns list of offsets where the name was found.
    """
    name_bytes = name.encode("ascii")
    results = []
    offset = 0
    while True:
        pos = data.find(name_bytes, offset)
        if pos == -1:
            break
        results.append(pos)
        offset = pos + 1
    return results


def find_switch_clusters(data: bytes, region_start: int = 0,
                         region_end: int = 0, min_cluster: int = 8) -> list[tuple[int, int]]:
    """
    Find clusters of 0x00/0x01 bytes in the calibration area that look
    like diagnostic enable/disable codeword arrays.

    Returns list of (start_offset, length) tuples for candidate clusters.
    """
    if region_end == 0:
        region_end = len(data)

    clusters = []
    in_cluster = False
    cluster_start = 0
    cluster_len = 0

    for i in range(region_start, min(region_end, len(data))):
        if data[i] in (0x00, 0x01):
            if not in_cluster:
                cluster_start = i
                cluster_len = 0
                in_cluster = True
            cluster_len += 1
        else:
            if in_cluster and cluster_len >= min_cluster:
                clusters.append((cluster_start, cluster_len))
            in_cluster = False
            cluster_len = 0

    if in_cluster and cluster_len >= min_cluster:
        clusters.append((cluster_start, cluster_len))

    return clusters


def get_all_codewords() -> list[BoschCodeword]:
    """Return all known codewords as a flat list."""
    return (
        LAMBDA_O2_CODEWORDS
        + LAMBDA_O2_ERROR_CLASSES
        + TUNING_MAP_CODEWORDS
        + EMISSIONS_CODEWORDS
    )


def get_codewords_by_category(cat: CodewordCategory) -> list[BoschCodeword]:
    """Return all codewords matching a specific category."""
    return [cw for cw in get_all_codewords() if cw.category == cat]


def get_switch_codewords() -> list[BoschCodeword]:
    """Return only on/off switch codewords (the patchable ones)."""
    return [cw for cw in get_all_codewords()
            if cw.cw_type == CodewordType.SWITCH]
