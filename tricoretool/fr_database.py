"""
Bosch Funktionsrahmen parameter database for MED17/ME17/EDC17.

Maps canonical Bosch parameter names to their characteristics (data type,
value ranges, axis types, dimensions) for scanner-based identification.

Sources:
  - Funktionsrahmen EA888 2.0L ULEV MED17.5 (D175X56H_M08C0, 5864 pages)
  - Funktionsrahmen MED17.1.62 Audi R5 TFSI EA855 EVO (D17162A01C000, 15196 pages)

The FR names are CONSISTENT across MED17 subvariants — KFZWOP is the optimal
ignition map whether it's in a MED17.5 CCTA or a MED17.1.62 CEPA. Addresses
change per SW version, but names and semantics are stable.
"""

from dataclasses import dataclass
from enum import Enum


class ParamType(Enum):
    """Bosch calibration parameter type."""
    KF = "Kennfeld"       # 2D map (RPM × load, RPM × temp, etc.)
    KL = "Kennlinie"      # 1D curve
    FW = "Festwert"       # Fixed value / scalar
    CW = "Codewort"       # Configuration codeword (switch/selector)
    CD = "Codewort Diagnose"  # Diagnostic enable/disable switch
    SV = "Systemvariable"  # System variable


class TuningCategory(Enum):
    """Functional category for tuning relevance."""
    IGNITION = "ignition"
    TORQUE = "torque_model"
    BOOST = "boost_control"
    FUEL = "fueling"
    LAMBDA = "lambda_afr"
    REV_LIMIT = "rev_limiter"
    SPEED_LIMIT = "speed_limiter"
    KNOCK = "knock_control"
    VVT = "variable_valve_timing"
    RAIL_PRESSURE = "rail_pressure"
    THROTTLE = "throttle"
    WASTEGATE = "wastegate"
    IDLE = "idle_control"
    DIAGNOSTICS = "diagnostics"
    EMISSIONS = "emissions"
    START = "cold_start"
    MISC = "misc"


@dataclass
class FRParam:
    """A Bosch Funktionsrahmen calibration parameter."""
    name: str                    # e.g. "KFZWOP"
    param_type: ParamType
    category: TuningCategory
    german: str                  # Full German name
    english: str                 # English translation
    unit: str = ""               # e.g. "°KW", "mbar", "Nm", "ms"
    elem_size: int = 2           # Bytes per element (1=uint8, 2=uint16)
    signed: bool = False
    value_min: float = 0
    value_max: float = 0
    scale: float = 1.0           # raw_value * scale = physical_value
    offset: float = 0.0          # physical = raw * scale + offset
    universal: bool = False      # True if found in both MED17.5 + MED17.1.62
    notes: str = ""
    rows: int = 0              # Confirmed row count (0 = unknown)
    cols: int = 0              # Confirmed column count (0 = unknown)
    x_axis: str = ""           # X-axis variable (e.g. "nmot_w")
    y_axis: str = ""           # Y-axis variable (e.g. "rl_w")


# Confirmed map dimensions from Funktionsrahmen Stützstellen definitions
# These are the EXACT sizes from Bosch's own documentation
# 197 maps with confirmed rows×cols from EA888 MED17.5 + TTRS MED17.1.62
CONFIRMED_DIMENSIONS = {
    # === Ignition timing (12×16 = 384B unless noted) ===
    'KFZW': (12, 16), 'KFZW2': (12, 16), 'KFZW2OUT': (12, 16),
    'KFZWLB1': (12, 16), 'KFZWLB1OUT': (12, 16),
    'KFZWLB2': (12, 16), 'KFZWLB2OUT': (12, 16),
    'KFZWMN': (12, 16), 'KFZWMNGS': (12, 16), 'KFZWMNHKS': (12, 16),
    'KFZWMNLB': (12, 16), 'KFZWMS': (12, 16), 'KFZWMSHKS': (12, 16),
    'KFZWMSLB': (12, 16), 'KFZWOP': (12, 16), 'KFZWOP2': (12, 16),
    'KFZWOPA': (12, 16), 'KFZWOPA2': (12, 16), 'KFZWOPL': (12, 16),
    'KFZWOPL2': (12, 16), 'KFZWOPLA': (12, 16), 'KFZWOUT': (12, 16),
    'KFZWSCH': (12, 10), 'KFDZWSCH': (12, 10), 'KFWDZWSCH': (12, 10),
    'KFDZK': (12, 16), 'KFDZMNST': (12, 16), 'KFDZWHMM': (12, 16),
    'KFDZWHKS': (8, 16), 'KFDZWHMML': (8, 16), 'KFDZWHSP': (8, 16),
    'KFDZWKGAGL': (12, 16), 'KFDZWKGAGR': (12, 16), 'KFDZWSPM': (12, 16),
    'KFDZWAGRS': (12, 10), 'KFDZWBS': (12, 10),
    'KFSWKFZK': (12, 16), 'KFSWKFZKR': (12, 16),
    # === VVT / Cam timing ===
    'KFNWKHE': (12, 12), 'KFNWKHE1': (12, 16), 'KFNWKHE2': (8, 16),
    'KFNWKHKE': (12, 12), 'KFNWKHKE1': (8, 16), 'KFNWKHKE2': (8, 16),
    'KFNWKRE': (12, 12), 'KFNWKRE1': (8, 16), 'KFNWKRE2': (8, 16),
    'KFNWSE': (12, 12), 'KFNWSE1': (8, 16), 'KFNWSE2': (8, 16),
    'KFNWWLE': (12, 5), 'KFNWWLE1': (8, 16), 'KFNWWLE2': (8, 16),
    'KFNWSVE': (4, 12), 'KFNWSVE1': (8, 16), 'KFNWSVE2': (8, 16),
    'KFNWWLVE': (4, 5), 'KFNWWLVE1': (8, 16), 'KFNWWLVE2': (8, 16),
    'KFNWKHLLE': (5, 12), 'KFNWKHLLKE': (5, 16), 'KFNWLLE': (5, 12),
    'KFNWWLLE': (5, 16), 'KFNWLLVE': (4, 4), 'KFNWWLLVE': (4, 4),
    'KFNWRDE': (6, 6), 'KFNWRPE': (6, 5), 'KFNWRSIE': (6, 5),
    'KFNWRDGE': (5, 5), 'KFNWRPGE': (5, 5), 'KFNWRSIGE': (5, 5),
    'KFNWEGLOWR': (5, 8), 'KFNWEGM': (5, 8),
    # === Rail pressure (8×16 = 256B) ===
    'KFPRSOL': (8, 16), 'KFPRSOLHKS': (8, 16), 'KFPRSOLHMM': (8, 16),
    'KFPRSOLHOM': (8, 16), 'KFPRSOLKH': (8, 16), 'KFPRSOLOFF': (8, 16),
    'KFPRSOLSCH': (8, 16),
    # === Boost control ===
    'KFLDRAPP': (5, 13),
    'KFDLUR': (8, 8), 'KFDLUR1': (8, 8), 'KFDLUR2': (8, 8),
    'KFDLURS': (8, 8), 'KFDLURV': (8, 8), 'KFDPLGU': (8, 8),
    'KFLDIBS': (8, 8), 'KFLDIMX': (8, 8), 'KFLDIOPU': (8, 16),
    'KFLDIWL': (8, 8),
    'KFLDRQ0': (10, 16), 'KFLDRQ0H': (10, 16),
    'KFLDRQ1': (10, 16), 'KFLDRQ1H': (10, 16),
    'KFLDRQ2': (10, 16), 'KFLDRQ2H': (6, 16),
    # === Air charge / fill ===
    'KFLUAR': (8, 8), 'KFLUAR1': (8, 8), 'KFLUAR2': (8, 8),
    'KFLUARS': (8, 8), 'KFLUARV': (8, 8),
    'KFLURB': (8, 8), 'KFLURB1': (8, 8), 'KFLURB2': (8, 8),
    'KFLURM1': (8, 8),
    # === Lambda / AFR ===
    'KFLAMKR': (6, 6), 'KFLAMKRL': (12, 6), 'KFSZKLAMFA': (12, 6),
    'KFBDEMFA': (6, 6), 'KFLAFWL': (6, 6), 'KFTLAFA': (6, 6),
    'KFZKLAMFAW': (6, 6),
    # === Torque model ===
    'KFMIOP': (8, 7), 'KFMIRL': (8, 7), 'KFMIRLS': (8, 7),
    'KFLRST': (8, 7), 'KFLRST2': (8, 7), 'KFLRSZ': (8, 7), 'KFLRSZ2': (8, 7),
    'KFMRES': (4, 6), 'KFMRESFS': (4, 6), 'KFMRESK': (4, 6),
    'KFMRESKLW': (4, 6), 'KFMRESNL': (4, 6), 'KFMRESPS': (4, 6),
    'KFMRESTA': (4, 6),
    # === Knock evaluation ===
    'KFKE0': (4, 16), 'KFKE1': (4, 16), 'KFKE2': (4, 16),
    'KFKE3': (4, 16), 'KFMAKR': (4, 16), 'KFMAKRUK': (4, 16),
    # === Timing corrections ===
    'KFTVSA': (5, 8), 'KFTVSAKAT': (10, 8), 'KFTVSAVG': (5, 8),
    'KFTVSAGI': (5, 8), 'KFTSAVGRL': (4, 8),
    # === Exhaust temp ===
    'KFTARX': (8, 12), 'KFTARXB': (8, 12), 'KFTARXZK': (8, 12),
    # === Wideband lambda control ===
    'KFWBHO1SLE': (8, 10), 'KFWBHO1SMX': (8, 10), 'KFWBHO1SS': (8, 10),
    'KFWBHO1SWE': (12, 10), 'KFWBHO1SWL': (8, 12), 'KFWBHO1SWS': (8, 12),
    'KFWBHK2S1': (8, 10), 'KFWBHP2S1': (8, 12), 'KFWBSKXA1Q': (6, 10),
    'KFWEHK2K1': (8, 10), 'KFDWBHK2S1': (8, 10), 'KFDWBH1SKO': (12, 10),
    'KFDWBHO1SK': (8, 10), 'KFDWESC1K1': (12, 10), 'KFDWESC1KB': (12, 10),
    'KFFDWESC1K': (12, 10),
    # === Injection timing ===
    'KFTEMOTR': (6, 8), 'KFTEULR': (6, 8), 'KFKAPAKR': (6, 8),
    'KFTEKAH': (4, 4), 'KFTEKAHM': (4, 4),
    # === Fuel / mixture maps ===
    'KFAMAL': (8, 8), 'KFAMAL1': (8, 8), 'KFAMAL2': (8, 8),
    'KFFLDEO': (8, 8), 'KFFLLDE': (8, 8), 'KFFSLDE': (8, 8),
    'KFFWLLDE': (8, 8), 'KFANFHOMKH': (8, 8), 'KFPLGUB': (8, 8),
    'KFWPLGTA': (8, 8),
    # === NW dwell / timing ===
    'KFDWNWSUE': (8, 12), 'KFDWNWSUE1': (8, 16), 'KFDWNWSUE2': (8, 16),
    'KFDWSZ': (8, 16), 'KFWNWEHMM': (8, 12), 'KFWNWESCH': (8, 12),
    # === Misc ===
    'KFKHSWS': (8, 8), 'KFKHSWSLL': (6, 8), 'KFKHWSSLL': (8, 8),
    'KFVSTVG': (9, 8), 'KFVSTVO': (6, 8), 'KFGTSMU': (6, 8),
    'KFBADE': (9, 7), 'KFVADE': (9, 7),
    'KFGRPWBHDY': (8, 10), 'KFTWBHDY': (8, 10),
    'KFFKRXTM': (10, 12), 'KFKASNH': (4, 4), 'KFKASNS': (4, 4),
    'KFZTTR': (6, 8), 'KFXYZ_1': (4, 7), 'KFFPSTEB': (4, 4),
    'KFDYESPF': (11, 16), 'KFDYESPFOF': (5, 16),
    'KFFDLBTS': (12, 12),
}


# =============================================================================
# Core tuning maps — the ones tuners actually modify
# =============================================================================
# These are ordered by tuning importance. Each entry documents the map's
# physical meaning, expected value ranges, and scaling — enabling the scanner
# to identify them by byte pattern characteristics.
# =============================================================================

CORE_MAPS = [
    # --- Ignition timing ---
    FRParam("KFZWOP", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel optimal",
            "Optimal ignition angle — base timing map",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w",
            notes="Primary ignition map. 12×16 confirmed from FR. "
                  "Axes: RPM × relative air fill. "
                  "Values are crank degrees BTDC. Most important map for power."),
    FRParam("KFZWOP2", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel optimal 2",
            "Optimal ignition angle — secondary map (multi-map switching)",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZWMN", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum",
            "Minimum ignition angle — knock retard limit",
            unit="°KW", value_min=-15, value_max=40, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w",
            notes="Floor for ignition advance after knock retard. "
                  "Safety-critical — do not raise without knock sensor data."),
    FRParam("KFZWSCH", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Schub",
            "Ignition angle during overrun/decel (fuel cut)",
            unit="°KW", value_min=-10, value_max=30, scale=0.75),

    # --- Torque model ---
    FRParam("KFMIOP", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Optimaler Punkt",
            "Torque at optimal ignition — WOT torque request map",
            unit="Nm", value_min=0, value_max=600, scale=0.1,
            universal=True,
            notes="THE map for Stage 1/2 power. Defines max torque the ECU "
                  "will request at each RPM×load point. Confirmed structure: "
                  "8×7 on CCTA (330 Nm peak), stored as paired map with KFMIRLS "
                  "safety copy immediately after. Raw value 3300 = 330.0 Nm."),
    FRParam("KFMIRL", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Relative Luftfüllung",
            "Torque vs relative air fill — torque model base",
            unit="Nm", value_min=0, value_max=600, scale=0.1,
            notes="Maps air fill to expected torque. Used for torque monitoring. "
                  "Must match KFMIOP or monitoring will intervene."),
    FRParam("KFMIRLS", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Relative Luftfüllung Sicherheit",
            "Torque model safety map (monitoring shadow copy)",
            unit="Nm", value_min=0, value_max=600, scale=0.1,
            notes="Shadow copy for torque monitoring. Stored immediately after "
                  "KFMIOP as identical copy. Must be raised alongside KFMIOP "
                  "or ECU will detect torque deviation and limit power."),

    # --- Boost control ---
    FRParam("KFLDRAPP", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Applikation",
            "Boost pressure request map — target boost vs RPM×load",
            unit="mbar", value_min=800, value_max=3500, scale=1.0,
            notes="Primary boost target map. Confirmed on CCTA at 0x0509C0: "
                  "5×13, values 850-2400 mbar absolute (1013=atm). "
                  "Peak varies by tune: 2040 (stock), 2400 (Stage 1), "
                  "3307 (Stage 2+). NA engines show ~1092 mbar (sub-atm)."),
    FRParam("KFDLUR", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Unterdruck Regelung",
            "Boost duty cycle base map",
            unit="%", value_min=0, value_max=100, scale=0.1),
    FRParam("KFPSMXHOS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Saugrohr Maximum HOS",
            "Maximum manifold pressure — high octane (RON 98)",
            unit="mbar", value_min=800, value_max=3500, scale=1.0,
            universal=True,
            notes="Hard boost limit for high octane fuel. Safety map."),
    FRParam("KFPSMXSCH", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Saugrohr Maximum Schlechtkraftstoff",
            "Maximum manifold pressure — low octane / bad fuel",
            unit="mbar", value_min=800, value_max=3000, scale=1.0,
            universal=True),

    # --- Rev limiter ---
    FRParam("KFNMAXKP", ParamType.KF, TuningCategory.REV_LIMIT,
            "Kennfeld Drehzahl Maximum Klopfen Punkte",
            "Rev limiter — knock-point-based RPM limit",
            unit="RPM", value_min=2000, value_max=8000, scale=1.0,
            notes="Dynamic rev limit based on knock activity."),
    FRParam("KFNMAXKI", ParamType.KF, TuningCategory.REV_LIMIT,
            "Kennfeld Drehzahl Maximum Klopfen Intensität",
            "Rev limiter — knock-intensity-based RPM limit",
            unit="RPM", value_min=2000, value_max=8000, scale=1.0),

    # --- Lambda / AFR ---
    FRParam("KFLAMKR", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Kraftstoff",
            "Lambda target map — fuel enrichment at WOT",
            unit="λ", value_min=0.7, value_max=1.1, scale=1/128,
            elem_size=1,
            notes="WOT enrichment. Values: 128=stoich (λ1.0), "
                  "<128=rich, >128=lean. Critical for turbo safety."),

    # --- Knock control ---
    FRParam("KFKRFKN", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfregelung Fenster Klopfniveau",
            "Knock window / threshold map",
            unit="", value_min=0, value_max=255, scale=1.0),

    # --- VVT / Cam timing ---
    FRParam("KFNWKHE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Kammer Einlass",
            "Intake cam phase target — main operating map",
            unit="°CA", value_min=-50, value_max=50, scale=0.1,
            notes="Intake cam advance/retard target. Big effect on "
                  "torque curve shape and spool."),
    FRParam("KFNWKRE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Kammer Rückstellung Einlass",
            "Intake cam return / default position",
            unit="°CA", value_min=-50, value_max=50, scale=0.1),

    # --- Wastegate ---
    FRParam("KFWG1", ParamType.KF, TuningCategory.WASTEGATE,
            "Kennfeld Wastegate 1",
            "Wastegate duty cycle base map",
            unit="%", value_min=0, value_max=100, scale=0.1,
            notes="Primary wastegate control map. Higher = more closed = more boost."),
    FRParam("KFMWG", ParamType.KF, TuningCategory.WASTEGATE,
            "Kennfeld Moment Wastegate",
            "Wastegate torque request map",
            unit="Nm", value_min=0, value_max=500, scale=0.1,
            universal=True),

    # --- Rail pressure ---
    FRParam("KFPRSOL", ParamType.KF, TuningCategory.RAIL_PRESSURE,
            "Kennfeld Raildruck Soll",
            "Target fuel rail pressure map",
            unit="bar", value_min=30, value_max=200, scale=0.1,
            notes="DI fuel pressure target. Higher = better atomization "
                  "but more pump load. Key for high-power tunes."),

    # --- Injection timing ---
    FRParam("KFETAST", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Einspritztiming Start",
            "Injection timing at engine start",
            unit="°KW", value_min=-400, value_max=400, scale=0.1,
            universal=True),

    # --- Throttle ---
    FRParam("KFWDKMSNVP", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Drosselklappe Massenstrom VP",
            "Throttle mass flow characterization",
            unit="kg/h", value_min=0, value_max=1000, scale=0.1,
            universal=True),

    # --- Additional ignition maps (all 12×16 = 384B) ---
    FRParam("KFZW", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel",
            "Ignition angle — main operating map",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZW2", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Variante 2",
            "Ignition angle — variant 2 (multi-map switching)",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZWLB1", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Ladungsbewegungsklappe geschlossen",
            "Ignition angle — charge motion flap closed",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w",
            notes="Active when charge motion (tumble) flap is closed."),
    FRParam("KFZWLB2", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Ladungsbewegungsklappe Variante 2",
            "Ignition angle — charge motion flap closed, variant 2",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZWOPL", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel optimal Ladungsbewegungsklappe Schicht",
            "Optimal ignition — charge flap in stratified position",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZWOPL2", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel optimal Ladungsbewegungsklappe Schicht V2",
            "Optimal ignition — charge flap stratified, variant 2",
            unit="°KW", value_min=-10, value_max=55, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZWMNGS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Getriebeeingriff",
            "Min ignition angle during gear shift intervention",
            unit="°KW", value_min=-15, value_max=40, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFZWMNHKS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum HKS",
            "Min ignition angle — knock protection active",
            unit="°KW", value_min=-15, value_max=40, scale=0.75,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),

    # --- VVT / Cam timing maps (12×16 = 384B and 5×5 = 50B) ---
    FRParam("KFNWSE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Einlaß",
            "Intake cam phase — main operating map",
            unit="°CA", value_min=-50, value_max=50, scale=0.1,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w",
            notes="Primary VVT map. Advance = more overlap = better spool. "
                  "Retard = less overlap = better idle stability."),
    FRParam("KFNWKHKE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Katheizen kalter Motor Einlaß",
            "Intake cam phase — catalyst heating, cold engine",
            unit="°CA", value_min=-50, value_max=50, scale=0.1,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFNWWLE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Warmlauf Einlaß",
            "Intake cam phase — warmup",
            unit="°CA", value_min=-50, value_max=50, scale=0.1,
            rows=12, cols=16, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFNWKHLLE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Katheizen Leerlauf Einlaß",
            "Intake cam phase — catalyst heating at idle",
            unit="°CA", value_min=-50, value_max=50, scale=0.1,
            rows=5, cols=5, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFNWLLE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Leerlauf Einlaß",
            "Intake cam phase — idle",
            unit="°CA", value_min=-50, value_max=50, scale=0.1,
            rows=5, cols=5, x_axis="nmot_w", y_axis="rl_w"),

    # --- Rail pressure maps (8×16 = 256B) ---
    FRParam("KFPRSOLHOM", ParamType.KF, TuningCategory.RAIL_PRESSURE,
            "Kennfeld Raildruck Soll Homogenbetrieb",
            "Rail pressure target — homogeneous combustion mode",
            unit="bar", value_min=30, value_max=200, scale=0.1,
            rows=8, cols=16, x_axis="nmot_w", y_axis="misol_w",
            notes="Main rail pressure map for normal stoichiometric operation."),
    FRParam("KFPRSOLHKS", ParamType.KF, TuningCategory.RAIL_PRESSURE,
            "Kennfeld Raildruck Soll Homogen-Klopfschutz",
            "Rail pressure target — knock protection mode",
            unit="bar", value_min=30, value_max=200, scale=0.1,
            rows=8, cols=16, x_axis="nmot_w", y_axis="misol_w"),
    FRParam("KFPRSOLHMM", ParamType.KF, TuningCategory.RAIL_PRESSURE,
            "Kennfeld Raildruck Soll Homogenmagerbetrieb",
            "Rail pressure target — lean homogeneous mode",
            unit="bar", value_min=30, value_max=200, scale=0.1,
            rows=8, cols=16, x_axis="nmot_w", y_axis="misol_w"),
    FRParam("KFPRSOLKH", ParamType.KF, TuningCategory.RAIL_PRESSURE,
            "Kennfeld Raildruck Soll Katheizen",
            "Rail pressure target — catalyst heating mode",
            unit="bar", value_min=30, value_max=200, scale=0.1,
            rows=8, cols=16, x_axis="nmot_w", y_axis="misol_w"),
    FRParam("KFPRSOLOFF", ParamType.KF, TuningCategory.RAIL_PRESSURE,
            "Kennfeld Raildruck Soll Offset",
            "Rail pressure offset for stratified and homogeneous modes",
            unit="bar", value_min=-50, value_max=50, scale=0.1,
            rows=8, cols=16, x_axis="nmot_w", y_axis="misol_w"),

    # --- Boost duty cycle maps (8×8 = 128B) ---
    FRParam("KFDLUR1", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Unterdruck Regelung 1",
            "Boost duty cycle — variant 1",
            unit="%", value_min=0, value_max=100, scale=0.1,
            rows=8, cols=8, x_axis="nmot_w", y_axis="misol_w"),
    FRParam("KFDLUR2", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Unterdruck Regelung 2",
            "Boost duty cycle — variant 2",
            unit="%", value_min=0, value_max=100, scale=0.1,
            rows=8, cols=8, x_axis="nmot_w", y_axis="misol_w"),

    # --- Air charge correction maps (8×8 = 128B) ---
    FRParam("KFLUAR", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Unterdruck Applikation Regelung",
            "Air charge correction — base map",
            unit="%", value_min=0, value_max=200, scale=0.1,
            rows=8, cols=8, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFLUAR1", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Unterdruck Applikation Regelung 1",
            "Air charge correction — variant 1",
            unit="%", value_min=0, value_max=200, scale=0.1,
            rows=8, cols=8, x_axis="nmot_w", y_axis="rl_w"),
    FRParam("KFLUAR2", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Unterdruck Applikation Regelung 2",
            "Air charge correction — variant 2",
            unit="%", value_min=0, value_max=200, scale=0.1,
            rows=8, cols=8, x_axis="nmot_w", y_axis="rl_w"),

    # --- Overrun fuel cut timing ---
    FRParam("KFTVSA", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Verzögerungszeit Schubabschalten",
            "Delay time for overrun fuel cut",
            unit="s", value_min=0, value_max=10, scale=0.01,
            rows=5, cols=8, x_axis="nmot_w", y_axis="tmot",
            notes="Time before fuel cut activates on decel. "
                  "Shorter = more fuel saving. Longer = smoother decel."),
    FRParam("KFTVSAKAT", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Verzögerungszeit Schubabschalten Katheizen",
            "Delay for fuel cut — catalyst heating active",
            unit="s", value_min=0, value_max=10, scale=0.01,
            rows=4, cols=8, x_axis="nmot_w", y_axis="tahsost_w"),
    FRParam("KFTVSAVG", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Verzögerungszeit Schubabschalten Gangwechsel",
            "Delay for fuel cut during gear changes",
            unit="s", value_min=0, value_max=10, scale=0.01,
            rows=5, cols=8, x_axis="nmot_w", y_axis="tmot"),

    # --- Start / warmup ignition ---
    FRParam("KFZWSTTM", ParamType.KF, TuningCategory.START,
            "Kennfeld Zündwinkel Starttemperatur",
            "Ignition timing — cranking/warmup temperature correction",
            unit="°KW", value_min=-20, value_max=55, scale=0.75),
    FRParam("KFZWSTTMHD", ParamType.KF, TuningCategory.START,
            "Kennfeld Zündwinkel Starttemperatur Hochdrall",
            "Ignition timing — start warmup, high tumble",
            unit="°KW", value_min=-20, value_max=55, scale=0.75),
    FRParam("KFZWSTZT", ParamType.KF, TuningCategory.START,
            "Kennfeld Zündwinkel Start Zusatz Temperatur",
            "Ignition timing — additional start correction",
            unit="°KW", value_min=-20, value_max=30, scale=0.75),

    # --- Knock detection & regulation ---
    FRParam("KFKRINT1G", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfintegration Schwelle Zylindergruppe 1",
            "Knock integration threshold — cylinder group 1",
            unit="", rows=4, cols=16,
            notes="Threshold for knock detection. Lower = more sensitive."),
    FRParam("KFKRINT2G", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfintegration Schwelle Zylindergruppe 2",
            "Knock integration threshold — cylinder group 2",
            unit="", rows=4, cols=16),
    FRParam("KFKRINT3G", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfintegration Schwelle Zylindergruppe 3",
            "Knock integration threshold — cylinder group 3",
            unit="", rows=4, cols=16),
    FRParam("KFFTPKR", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Filterzeit Parameter Klopfregelung",
            "Knock detection filter time constant map",
            unit="ms"),
    FRParam("KFTKRVFN", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Zeitkonstante Klopfregelung VFN",
            "Knock regulation — retard recovery time constant",
            unit="ms",
            notes="Controls how fast ignition advance recovers after knock."),

    # --- Lambda coordination ---
    FRParam("KFDLIMSC", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Delta Lambda Limit Schicht",
            "Lambda limit — stratified/homogeneous mode transition",
            unit="λ"),
    FRParam("KFDLIMTS", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Delta Lambda Limit Temperatur Schutz",
            "Lambda limit — temperature protection",
            unit="λ",
            notes="Enrichment limit for component protection."),
    FRParam("KFLSLIM", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Sicherheit Limit",
            "Lambda safety limit map",
            unit="λ",
            notes="Hard lambda limit for safety. Do not lean beyond."),

    # --- Boost / throttle coupling ---
    FRParam("KFVPDKSE", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Verhältnis Druck Drosselklappe Soll/Ist",
            "Throttle-boost pressure coupling map",
            unit="ratio"),
    FRParam("KFVPDKLD", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Verhältnis Druck Drosselklappe Ladedruck",
            "Throttle position vs boost deviation",
            unit="ratio"),
    FRParam("KFLDHBN", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Homogen Basis Natürlich",
            "Boost base map — naturally aspirated mode",
            unit="mbar"),

    # --- Max pressure coordination ---
    FRParam("KFPSMXRKAP", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Saugrohr Maximum Kraftstoff Applikation",
            "Max manifold pressure — fuel quality dependent",
            unit="mbar", value_min=800, value_max=3500,
            universal=True),

    # --- RPM gradient (shared with AOUV) ---

    # --- Cold start fuel (KFKSTT family) ---
    FRParam("KFKSTT", ParamType.KF, TuningCategory.START,
            "Kennfeld Kaltstarttemp",
            "Cold start fuel enrichment vs temperature",
            unit="factor", value_min=1.0, value_max=3.0,
            notes="Extra fuel during cold cranking. Higher = richer start."),

    # --- Exhaust temp model (KFAT family) ---
    FRParam("KFATKRARH", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur Klopfregelung Retard Homogen",
            "Exhaust temp model — knock retard correction, homogeneous",
            unit="°C"),
    FRParam("KFATMKRH", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur Modell Korrekt Homogen",
            "Exhaust temp model correction — homogeneous mode",
            unit="°C"),
    FRParam("KFATZWHS", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur Zündwinkel Homogen Schicht",
            "Exhaust temp correction — ignition timing effect",
            unit="°C"),

    # --- O2 sensor oscillation (KFOSC family) ---
    FRParam("KFOSCFN", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld O2 Sensor Oszillation Frequenz Normiert",
            "O2 sensor oscillation frequency — normalized",
            unit="Hz",
            notes="O2 sensor frequency characterization for cat monitoring."),
    FRParam("KFOSCHN", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld O2 Sensor Oszillation Hintere Normiert",
            "Post-cat O2 sensor oscillation — normalized",
            unit="Hz"),

    # --- Wideband lambda sensor (KFWBHO family, remaining) ---
    FRParam("KFWBHO1SW", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Lambda Sonde 1 Sollwert",
            "Wideband O2 sensor 1 target setpoint",
            unit="λ"),
    FRParam("KFWBHO1SWE", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Lambda Sonde 1 Sollwert Erweitert",
            "Wideband O2 sensor 1 extended target",
            unit="λ", rows=12, cols=10),

    # --- Fuel WOT enrichment (KFFWL family) ---
    FRParam("KFFWL", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Faktor Warmlauf Lambda",
            "Warmup lambda correction factor map",
            unit="factor",
            notes="Base warmup enrichment factor. Modifies lambda target."),
    FRParam("KFFWLRL", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Faktor Warmlauf Lambda Relative Luftfüllung",
            "Warmup lambda correction — load dependent",
            unit="factor",
            notes="Load-dependent warmup enrichment. Higher load = more enrichment."),
    FRParam("KFFWLHKHS", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Faktor Warmlauf Lambda Klopfschutz Homogen Schicht",
            "Warmup lambda — knock protection mode",
            unit="factor"),
    FRParam("KFFWLN", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Faktor Warmlauf Lambda Nachstart",
            "Post-start warmup lambda correction",
            unit="factor"),
    FRParam("KFFWLW", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Faktor Warmlauf Lambda Warmlauf",
            "Warmup phase lambda correction",
            unit="factor"),

    # --- Idle speed (KFNSOL/KFNLL family) ---
    FRParam("KFNSOLHT", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Soll Hochtemperatur",
            "Target idle speed — high temperature",
            unit="RPM",
            notes="Idle RPM raised when engine is hot (thermal protection)."),
    FRParam("KFNLLNST", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Leerlauf Nachstart",
            "Target idle speed — post-start",
            unit="RPM"),
    FRParam("KFNSA", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Schubabschaltung",
            "RPM threshold for overrun fuel cut activation",
            unit="RPM"),

    # --- Speed limiter (KFSELECT) ---
    FRParam("KFSELECT", ParamType.KF, TuningCategory.SPEED_LIMIT,
            "Kennfeld Selektion",
            "Speed limiter selection map",
            unit="km/h",
            notes="Multi-mode speed limiter map. May have valet/sport modes."),

    # --- Throttle characterization ---
    FRParam("KFKHSWS", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Kennliniencharakteristik Homogen Schicht Winkel",
            "Throttle response characteristic — angle mapping",
            unit="°", rows=8, cols=8),
    FRParam("KFKHWSW", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Kennliniencharakteristik Winkel Sollwert",
            "Throttle response — desired angle mapping",
            unit="°"),

    # --- Injection pulse width ---
    FRParam("KFTFUELAB", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Zeitkonstante Kraftstoff Labwerte",
            "Injector characterization — pulse width calibration",
            unit="ms",
            notes="Injector dead time / offset correction."),

    # --- Boost pressure request (KFDLAQ family) ---
    FRParam("KFDLAQHOM", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Anforderung Homogen",
            "Boost request — homogeneous combustion mode",
            unit="mbar"),
    FRParam("KFDLAQSCH", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Anforderung Schicht",
            "Boost request — stratified combustion mode",
            unit="mbar"),
    FRParam("KFDLSO", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Soll",
            "Boost pressure setpoint — base map",
            unit="mbar",
            notes="Base boost setpoint map. Foundation for boost control."),

    # --- Torque monitoring (KFMIRLS shadow copies and variants) ---
    FRParam("KFMIOPS", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Optimaler Punkt Schicht",
            "Torque at optimal ignition — stratified mode",
            unit="Nm", value_min=0, value_max=600, scale=0.1),
    FRParam("KFMIRL_CL", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Relative Luftfüllung Closed Loop",
            "Torque model — closed loop correction",
            unit="Nm", value_min=0, value_max=600, scale=0.1),
    FRParam("KFMISALFHO", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Sicherheit Abgleich Luftfüllung Homogen",
            "Torque safety — air fill correction factor homogeneous",
            unit="factor"),
    FRParam("KFMISALTMT", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Moment Istwert Sicherheit Abgleich Lambda Temperatur",
            "Torque safety — lambda/temp correction",
            unit="factor"),

    # --- Torque reserve (KFMRES family) ---
    FRParam("KFMRES", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve",
            "Torque reserve map — base",
            unit="Nm", rows=4, cols=6),
    FRParam("KFMRESK", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve Kaltstart",
            "Torque reserve — cold start",
            unit="Nm", rows=4, cols=6),
    FRParam("KFMRESKH", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve Kaltstart Heizung",
            "Torque reserve — cold start with heater",
            unit="Nm", rows=4, cols=6),

    # --- Ignition retard delta maps (KFDZ family) ---
    FRParam("KFDZWAGR", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel AGR Rechts",
            "Ignition retard for EGR — right bank",
            unit="°KW", rows=12, cols=16),
    FRParam("KFDZWOM", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Optimal Mager",
            "Ignition retard — optimal lean offset",
            unit="°KW"),
    FRParam("KFDZWKG", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Klopfgrenze",
            "Ignition retard — knock limit delta",
            unit="°KW"),
    FRParam("KFDZWOPHS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Optimal Homogen Schicht",
            "Ignition retard — optimal homogeneous/stratified",
            unit="°KW"),

    # --- Exhaust cam (KFES/KFEH intake/exhaust braking) ---
    FRParam("KFESBRXA", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Einlass Spreizung Bremse X A",
            "Intake cam spread — engine braking mode A",
            unit="°CA"),
    FRParam("KFEHBRXA", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Auslass Spreizung Bremse X A",
            "Exhaust cam spread — engine braking mode A",
            unit="°CA"),

    # --- Fuel pressure control detail ---
    FRParam("KFFPBR", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Kraftstoff Druckbegrenzung",
            "Fuel pressure limitation map",
            unit="bar",
            notes="Hard limit on fuel system pressure. Safety-critical."),
    FRParam("KFFPBRKL1", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Kraftstoff Druckbegrenzung Klasse 1",
            "Fuel pressure limit — class 1",
            unit="bar"),

    # --- Charge motion flap (KFLBKAPP) ---
    FRParam("KFLBKAPP", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Ladungsbewegungsklappe Applikation",
            "Charge motion (tumble) flap application map",
            unit="°", universal=True,
            notes="Controls the charge motion flap position. "
                  "Affects combustion stability and emissions at part load."),

    # --- Air fill limits ---
    FRParam("KFRLMN", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Relative Luftfüllung Minimum",
            "Minimum relative air fill map",
            unit="%", rows=8, cols=16, universal=True,
            notes="Floor for air fill. Below this, engine can't run stable."),
    FRParam("KFRLMNSCH", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Relative Luftfüllung Minimum Schicht",
            "Min air fill — stratified mode",
            unit="%", rows=8, cols=16, universal=True),

    # --- Wastegate detail ---
    FRParam("KFWGV", ParamType.KF, TuningCategory.WASTEGATE,
            "Kennfeld Wastegate Vorsteuerwert",
            "Wastegate feedforward duty map",
            unit="%",
            notes="Feedforward WG duty based on operating point. "
                  "Combined with PID feedback for final duty."),

    # --- Lambda control variants ---
    FRParam("KFLAMBTS", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda BTS",
            "Lambda target — BTS (type-specific enrichment)",
            unit="λ"),
    FRParam("KFLAMKRL", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Kraftstoff Relative Luftfüllung",
            "Lambda enrichment — load-dependent variant",
            unit="λ", rows=12, cols=6),

    # --- Knock control detail ---
    FRParam("KFKRINTG1", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfintegration Getriebe Gang 1",
            "Knock integration threshold — gear 1",
            unit=""),
    FRParam("KFKRINTG2", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfintegration Getriebe Gang 2",
            "Knock integration threshold — gear 2",
            unit=""),
    FRParam("KFKRINTG3", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfintegration Getriebe Gang 3",
            "Knock integration threshold — gear 3",
            unit=""),

    # --- Injection timing (KFTE remaining) ---
    FRParam("KFTEKAS", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Einspritztiming Kaltstart",
            "Injection timing — cold start",
            unit="°KW"),
    FRParam("KFTETK", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Einspritztiming Teilkalt",
            "Injection timing — partially warm",
            unit="°KW"),
    FRParam("KFTEVP", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Einspritztiming Voreinspritzung",
            "Injection timing — pilot injection",
            unit="°KW"),

    # --- Catalyst heating ---
    FRParam("KFSTHO", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Strategie Heizung Optimiert",
            "Catalyst heating strategy — optimized mode",
            unit=""),
    FRParam("KFCOMSV", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Komponentenschutz SV",
            "Component protection — safety valve coordination",
            unit=""),

    # --- Boost pressure adaptation ---
    FRParam("KFSDLDSUA", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Soll Druck Ladedruck Unterdruck Adaption",
            "Boost pressure adaptation map",
            unit="mbar", universal=True,
            notes="Boost self-learning correction. ECU adapts this over time."),
    FRParam("KFSVDLDUVP", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Soll Vorgabe Druck Ladedruck UV Pumpe",
            "Boost target — diverter valve / recirculation",
            unit="mbar", universal=True),

    # === BATCH: VVT detail (cam timing variants) ===
    FRParam("KFNWKHE1", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Einlass Katheizen 1",
            "Intake cam — catalyst heating variant 1",
            unit="°CA", rows=12, cols=16),
    FRParam("KFNWKHE2", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Einlass Katheizen 2",
            "Intake cam — catalyst heating variant 2",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWKHKE1", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Katheizen Kalt Einlass 1",
            "Intake cam — cold cat heating variant 1",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWKHKE2", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Katheizen Kalt Einlass 2",
            "Intake cam — cold cat heating variant 2",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWKRE1", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Klopfregelung Einlass 1",
            "Intake cam — knock regulation variant 1",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWKRE2", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Klopfregelung Einlass 2",
            "Intake cam — knock regulation variant 2",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWSE1", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Einlass 1",
            "Intake cam spread — variant 1",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWSE2", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwellenspreizung Einlass 2",
            "Intake cam spread — variant 2",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWWLE1", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Warmlauf Einlass 1",
            "Intake cam — warmup variant 1",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWWLE2", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Warmlauf Einlass 2",
            "Intake cam — warmup variant 2",
            unit="°CA", rows=8, cols=16),
    FRParam("KFNWWLLE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Warmlauf Leerlauf Einlass",
            "Intake cam — warmup at idle",
            unit="°CA", rows=5, cols=16),
    FRParam("KFNWSAPE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Sollwinkel Applikation Einlass",
            "Intake cam — application target angle",
            unit="°CA"),
    FRParam("KFNWRDE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Rückdrehung Einlass",
            "Intake cam — return rotation characterization",
            unit="°CA", rows=6, cols=6),
    FRParam("KFNWRPE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Rückdrehung Phase Einlass",
            "Intake cam — return phase characterization",
            unit="°CA", rows=6, cols=5),
    FRParam("KFNWRSIE", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Nockenwelle Rückdrehung Sicherheit Einlass",
            "Intake cam — return safety characterization",
            unit="°CA", rows=6, cols=5),
    FRParam("KFWNWEHMM", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Drosselklappe Nockenwelle Einlass Homogen Mager",
            "Throttle/cam coupling — lean homogeneous mode",
            unit="°", rows=8, cols=12),
    FRParam("KFWNWESCH", ParamType.KF, TuningCategory.VVT,
            "Kennfeld Drosselklappe Nockenwelle Einlass Schicht",
            "Throttle/cam coupling — stratified mode",
            unit="°", rows=8, cols=12),

    # === BATCH: Air charge detail (KFLUR family) ===
    FRParam("KFLURB", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Basis",
            "Air fill reserve — base map",
            unit="%", rows=8, cols=8),
    FRParam("KFLURB1", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Basis 1",
            "Air fill reserve — base variant 1",
            unit="%", rows=8, cols=8),
    FRParam("KFLURB2", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Basis 2",
            "Air fill reserve — base variant 2",
            unit="%", rows=8, cols=8),
    FRParam("KFLURM", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Minimum",
            "Air fill reserve — minimum",
            unit="%"),
    FRParam("KFLURM1", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Minimum 1",
            "Air fill reserve — minimum variant 1",
            unit="%"),

    # === BATCH: Boost request variants ===
    FRParam("KFDLAQHMM", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Anforderung Homogen Mager",
            "Boost request — lean homogeneous mode",
            unit="mbar"),
    FRParam("KFDLASO", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Soll Offset",
            "Boost setpoint offset map",
            unit="mbar"),
    FRParam("KFDLULS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Untere Lastgrenze Sicherheit",
            "Boost lower load limit — safety map",
            unit="mbar"),
    FRParam("KFDLURS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Unterdruck Regelung Sicherheit",
            "Boost duty cycle — safety variant",
            unit="%", rows=8, cols=8),
    FRParam("KFDLURV", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Unterdruck Regelung Vorsteuerwert",
            "Boost duty cycle — feedforward value",
            unit="%", rows=8, cols=8),
    FRParam("KFDLUESIC", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Druck Ladedruck Untere Einstellung Sicherheit",
            "Boost lower setting — safety characterization",
            unit="mbar"),

    # === BATCH: Mixture preparation (KFAMAL) ===
    FRParam("KFAMAL", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Anfettung Mager Abgas Lambda",
            "Mixture enrichment — lean exhaust correction",
            unit="factor", rows=8, cols=8),
    FRParam("KFAMAL1", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Anfettung Mager Abgas Lambda 1",
            "Mixture enrichment — lean exhaust variant 1",
            unit="factor", rows=8, cols=8),
    FRParam("KFAMAL2", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Anfettung Mager Abgas Lambda 2",
            "Mixture enrichment — lean exhaust variant 2",
            unit="factor", rows=8, cols=8),

    # === BATCH: Torque reserve detail ===
    FRParam("KFMRESFS", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve Freigabe Schicht",
            "Torque reserve — stratified release",
            unit="Nm", rows=4, cols=6),
    FRParam("KFMRESNL", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve Nachladung",
            "Torque reserve — post-charge",
            unit="Nm", rows=4, cols=6),
    FRParam("KFMRESPS", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve PS",
            "Torque reserve — PS coordination",
            unit="Nm", rows=4, cols=6),
    FRParam("KFMRESTA", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve Start",
            "Torque reserve — engine start",
            unit="Nm", rows=4, cols=6),
    FRParam("KFMRESKLW", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Momentenreserve Kaltstart Warmlauf",
            "Torque reserve — cold start warmup",
            unit="Nm", rows=4, cols=6),

    # === BATCH: Wideband O2 remaining ===
    FRParam("KFWBHO1SWL", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Lambda 1 Sollwert Leerlauf",
            "Wideband O2 target — idle",
            unit="λ", rows=8, cols=12),
    FRParam("KFWBHO1SWS", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Lambda 1 Sollwert Schicht",
            "Wideband O2 target — stratified mode",
            unit="λ", rows=8, cols=12),
    FRParam("KFWBHP2S1", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Lambda 2 Phase S1",
            "Wideband O2 sensor 2 — phase correction S1",
            unit="λ", rows=8, cols=12),

    # === BATCH: Lambda detail ===
    FRParam("KFFLAF", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Faktor Lambda Anfettung",
            "Lambda enrichment factor — base",
            unit="factor"),
    FRParam("KFFLAFSSP", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Faktor Lambda Anfettung Schichtstart Punkt",
            "Lambda enrichment — stratified start point",
            unit="factor"),
    FRParam("KFLAFWL", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Anfettung Faktor Warmlauf",
            "Lambda enrichment factor — warmup phase",
            unit="factor", rows=6, cols=6),
    FRParam("KFLAKH", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Anfettung Katheizen Homogen",
            "Lambda enrichment — catalyst heating, homogeneous",
            unit="λ"),
    FRParam("KFLANS", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Anfettung Nachstart",
            "Lambda enrichment — post-start",
            unit="λ"),
    FRParam("KFLANSKH", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Anfettung Nachstart Katheizen",
            "Lambda enrichment — post-start catalyst heating",
            unit="λ"),
    FRParam("KFLASLS", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Lambda Anfettung Schicht Leerlauf",
            "Lambda enrichment — stratified idle",
            unit="λ"),

    # === BATCH: Exhaust temp model ===
    FRParam("KFATAPIXA", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur API Pixel A",
            "Exhaust temp model — sensor A characterization",
            unit="°C"),
    FRParam("KFATAPIXB", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur API Pixel B",
            "Exhaust temp model — sensor B characterization",
            unit="°C"),
    FRParam("KFATAPIXC", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur API Pixel C",
            "Exhaust temp model — sensor C characterization",
            unit="°C"),
    FRParam("KFATVBRXA", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur Ventilbrücke X A",
            "Exhaust temp — valve bridge correction A",
            unit="°C"),
    FRParam("KFATVPIXA", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur Ventil Pixel A",
            "Exhaust temp — valve pixel model A",
            unit="°C"),
    FRParam("KFATLAMS", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Abgastemperatur Lambda Schicht",
            "Exhaust temp correction — lambda, stratified mode",
            unit="°C"),

    # === BATCH: Wideband O2 detail ===
    FRParam("KFWBSKXA1", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Sensor Korrektur X A1",
            "Wideband O2 sensor correction — signal A1",
            unit="factor", rows=6, cols=10),
    FRParam("KFWBSKXA1Q", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Sensor Korrektur X A1 Q",
            "Wideband O2 sensor correction — quality weighted",
            unit="factor", rows=6, cols=10),
    FRParam("KFWESC1K1", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Elektrisch Sensor C1 K1",
            "Wideband O2 electrical characterization — C1/K1",
            unit="V", rows=12, cols=10),
    FRParam("KFWESHXK1", ParamType.KF, TuningCategory.LAMBDA,
            "Kennfeld Wideband Elektrisch Sensor HX K1",
            "Wideband O2 electrical characterization — heater",
            unit="V"),

    # === BATCH: Catalyst warmup strategy ===
    FRParam("KFWLFHO", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Warmlauf Faktor Lambda Homogen",
            "Catalyst warmup — lambda factor, homogeneous",
            unit="factor"),
    FRParam("KFWMABG", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Warmlauf Momentenabgleich",
            "Catalyst warmup — torque offset during heating",
            unit="Nm"),
    FRParam("KFWMFK", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Warmlauf Momentenfaktor Kraftstoff",
            "Catalyst warmup — fuel torque correction factor",
            unit="factor"),
    FRParam("KFWMKAT", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Warmlauf Momentenkorrektur Katalysator",
            "Catalyst warmup — torque correction for cat temp",
            unit="Nm"),
    FRParam("KFWEKOTANS", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Warmlauf Einspritzkorrektur Temperatur Ansaugung",
            "Warmup injection correction — intake temp",
            unit="factor"),
    FRParam("KFWOLMSV", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Warmlauf Optimiert Lambda MSV",
            "Optimized warmup lambda — torque coordination",
            unit="λ"),

    # === BATCH: Fuel pressure detail ===
    FRParam("KFFPBRKSH", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Kraftstoff Druckbegrenzung KSH",
            "Fuel pressure limit — knock protection mode",
            unit="bar"),
    FRParam("KFFPBRKSVN", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Kraftstoff Druckbegrenzung KSVN",
            "Fuel pressure limit — knock protection variant N",
            unit="bar"),
    FRParam("KFFPSTEB", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Kraftstoff Druck Steuerung Einspritzung Basis",
            "Fuel pressure control — injection base",
            unit="bar", rows=4, cols=4),
    FRParam("KFFPSTED", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Kraftstoff Druck Steuerung Einspritzung Diagnose",
            "Fuel pressure control — injection diagnostic",
            unit="bar"),
    FRParam("KFFRAT", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Faktor Ratio",
            "Fuel ratio correction factor map",
            unit="factor"),

    # === BATCH: Air charge model detail ===
    FRParam("KFLRSZ", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Schicht Zündung",
            "Air fill reserve — stratified ignition",
            unit="%", rows=8, cols=7),
    FRParam("KFLRSZ2", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Luftfüllung Reserve Schicht Zündung 2",
            "Air fill reserve — stratified ignition variant 2",
            unit="%", rows=8, cols=7),
    FRParam("KFRLXPTN", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Relative Luftfüllung Maximum Punkt N",
            "Max air fill — operating point N",
            unit="%", universal=True),
    FRParam("KFRLXTSRN", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Relative Luftfüllung Maximum TSR N",
            "Max air fill — TSR operating point N",
            unit="%"),
    FRParam("KFRLXV2N", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Relative Luftfüllung Maximum V2 N",
            "Max air fill — V2 operating point N",
            unit="%"),

    # === BATCH: Throttle / actuator detail ===
    FRParam("KFWDKOFST", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Drosselklappe Offset",
            "Throttle position offset map",
            unit="°"),
    FRParam("KFWDKSCOM", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Drosselklappe Schließen Kommando",
            "Throttle closing command map",
            unit="°"),
    FRParam("KFWDKSST", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Drosselklappe Sollstellung",
            "Throttle target position map",
            unit="°"),
    FRParam("KFWDKTHO", ParamType.KF, TuningCategory.THROTTLE,
            "Kennfeld Drosselklappe Temperatur Homogen",
            "Throttle temp correction — homogeneous",
            unit="°"),

    # === BATCH: Purge / EVAP ===
    FRParam("KFPUKL1", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Purge Kennlinie 1",
            "EVAP purge characterization — mode 1",
            unit="%", rows=4, cols=16),
    FRParam("KFPUKL2", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Purge Kennlinie 2",
            "EVAP purge characterization — mode 2",
            unit="%"),
    FRParam("KFPUKL3", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Purge Kennlinie 3",
            "EVAP purge characterization — mode 3",
            unit="%"),
    FRParam("KFQPVOL", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Qualität Purge Volumen",
            "EVAP purge quality — volume characterization",
            unit="ml"),
    FRParam("KFPVTMSV", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld Purge Ventil Timing MSV",
            "Purge valve timing — torque coordination",
            unit="ms", universal=True),

    # === BATCH: Boost adaptation detail ===
    FRParam("KFSDLUSDMR", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Soll Druck Ladedruck USD Moment Regelung",
            "Boost adaptation — torque regulation correction",
            unit="mbar", universal=True),
    FRParam("KFSDLUSLBK", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Soll Druck Ladedruck USD LBK",
            "Boost adaptation — charge flap correction",
            unit="mbar", universal=True),
    FRParam("KFSDLUSOL", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Soll Druck Ladedruck USD Soll",
            "Boost adaptation — target correction",
            unit="mbar", universal=True),
    FRParam("KFSDLUSRRI", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Soll Druck Ladedruck USD RRI",
            "Boost adaptation — recirculation correction",
            unit="mbar", universal=True),

    # === BATCH: Thermal management ===
    FRParam("KFHSHUSOL", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Heizstrategie Soll",
            "Thermal management — heating strategy target",
            unit="°C"),
    FRParam("KFUSHK", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Umschaltung Heizung Kühlung",
            "Heating/cooling switchover characterization",
            unit="°C"),
    FRParam("KFUSHKW", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Umschaltung Heizung Kühlung Warmlauf",
            "Heating/cooling switchover — warmup",
            unit="°C"),

    # === BATCH: Efficiency model ===
    FRParam("KFETASV", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld ETA Saugrohr Verlust",
            "Intake manifold efficiency loss map",
            unit="factor"),
    FRParam("KFETASVM", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld ETA Saugrohr Verlust Modell",
            "Intake efficiency loss — model-based",
            unit="factor", universal=True),
    FRParam("KFNATL", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Natürliche Luftfüllung",
            "Natural aspiration air fill characterization",
            unit="%"),

    # === BATCH: Component protection ===
    FRParam("KFTASRNHOT", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Temperatur Ansaugrohr Normal HOT",
            "Intake manifold temp limit — hot protection",
            unit="°C", universal=True),
    FRParam("KFTAVVMAPP", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Temperatur Ansaugventil Vollvariabel Applikation",
            "Intake valve temp — variable valve application",
            unit="°C", universal=True),
    FRParam("KFVVTVATU", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Variable Ventilsteuerung Temperatur Untergrenze",
            "Variable valve timing — min temperature limit",
            unit="°C"),

    # === BATCH: Injection timing detail ===
    FRParam("KFTEMOTR", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Einspritztiming Motortemperatur",
            "Injection timing — engine temperature correction",
            unit="°KW", rows=6, cols=8),
    FRParam("KFTEULR", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Einspritztiming Untere Lastgrenze Regelung",
            "Injection timing — lower load limit regulation",
            unit="°KW", rows=6, cols=8),

    # === BATCH: O2 sensor oscillation detail ===
    FRParam("KFOSCKTD", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld O2 Sensor Oszillation KTD",
            "O2 sensor oscillation — catalyst thermal delay",
            unit="s"),
    FRParam("KFOSCUN", ParamType.KF, TuningCategory.EMISSIONS,
            "Kennfeld O2 Sensor Oszillation Untere Normiert",
            "O2 sensor oscillation — lower threshold normalized",
            unit="Hz"),

    # === BATCH: Ignition timing variants ===
    FRParam("KFZWOPA", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Optimal Anlasser",
            "Optimal ignition — cranking/starter active",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWOPA2", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Optimal Anlasser 2",
            "Optimal ignition — cranking variant 2",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWOPLA", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Optimal Ladungsbewegung Anlasser",
            "Optimal ignition — charge flap + cranking",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWMNKH", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Katheizen",
            "Min ignition — catalyst heating mode",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWMNHSP", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Homogen Schicht Punkt",
            "Min ignition — homogeneous/stratified operating point",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWMNLB", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Ladungsbewegung",
            "Min ignition — charge motion flap active",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWMNST", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Start",
            "Min ignition — engine start",
            unit="°KW"),
    FRParam("KFZWMS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Schicht",
            "Min ignition — stratified combustion",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWMSHKS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Schicht HKS",
            "Min ignition — stratified knock protection",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWMSLB", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Minimum Schicht Ladungsbewegung",
            "Min ignition — stratified with charge flap",
            unit="°KW", rows=12, cols=16),
    FRParam("KFZWOPHS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Optimal Homogen Schicht",
            "Optimal ignition — homogeneous/stratified transition",
            unit="°KW"),
    FRParam("KFZWWLNM", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Warmlauf Nachstart Modifikation",
            "Ignition — warmup post-start modification",
            unit="°KW"),
    FRParam("KFZWWLRL", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Zündwinkel Warmlauf Relative Luftfüllung",
            "Ignition — warmup load-dependent correction",
            unit="°KW"),
    FRParam("KFDZWAGL", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel AGR Links",
            "Ignition retard delta for EGR — left bank",
            unit="°KW"),
    FRParam("KFDZWAGN", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel AGR Nachkat",
            "Ignition retard delta for EGR — post-cat",
            unit="°KW"),
    FRParam("KFDZWBS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Betriebsstart",
            "Ignition retard — operating start",
            unit="°KW", rows=12, cols=10),
    FRParam("KFDZWHKS", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel HKS",
            "Ignition retard — knock protection active",
            unit="°KW", rows=8, cols=16),
    FRParam("KFDZWHMM", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Homogen Mager",
            "Ignition retard — lean homogeneous mode",
            unit="°KW", rows=12, cols=16),
    FRParam("KFDZWHSP", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Homogen Schicht Punkt",
            "Ignition retard — hom/strat transition point",
            unit="°KW", rows=8, cols=16),
    FRParam("KFDZWSPM", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Delta Zündwinkel Spätverstellung Maximum",
            "Max ignition retard — absolute retard limit",
            unit="°KW", rows=12, cols=16,
            notes="Hard limit on how far ignition can be retarded."),
    FRParam("KFSWKFZK", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Schwelle Kennfeld Zündwinkel Kennfeld",
            "Threshold for ignition map switching",
            unit="°KW", rows=12, cols=16),

    # === BATCH: Torque delta / dynamic ===
    FRParam("KFDTBH", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque Beschleunigung Homogen",
            "Torque delta — acceleration homogeneous",
            unit="Nm"),
    FRParam("KFDTEAZWK", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque ETA Zündwinkel Korrektur",
            "Torque delta — ignition efficiency correction",
            unit="Nm"),
    FRParam("KFDTMBH1", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque Moment Beschleunigung Homogen 1",
            "Torque delta — accel, homogeneous mode 1",
            unit="Nm"),
    FRParam("KFDTMBH2", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque Moment Beschleunigung Homogen 2",
            "Torque delta — accel, homogeneous mode 2",
            unit="Nm"),
    FRParam("KFDTMRS", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque Moment Reserve Schicht",
            "Torque delta — reserve for stratified mode",
            unit="Nm"),
    FRParam("KFDTMTE", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque Moment Temperatur",
            "Torque delta — temperature-dependent correction",
            unit="Nm"),
    FRParam("KFDTMTR", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Delta Torque Moment Temperatur Regelung",
            "Torque delta — temperature regulation",
            unit="Nm"),
    FRParam("KFDYMNTVS", ParamType.KF, TuningCategory.TORQUE,
            "Kennfeld Dynamik Moment TVS",
            "Dynamic torque — fuel cut coordination",
            unit="Nm"),

    # === BATCH: Cold start detail ===
    FRParam("KFKSTTHDR", ParamType.KF, TuningCategory.START,
            "Kennfeld Kaltstart Temperatur HDR",
            "Cold start — high pressure fuel enrichment",
            unit="factor"),
    FRParam("KFWKSTT", ParamType.KF, TuningCategory.START,
            "Kennfeld Warmstart Kaltstart Temperatur",
            "Warm/cold start — temperature characterization",
            unit="factor"),
    FRParam("KFWKSTTHDR", ParamType.KF, TuningCategory.START,
            "Kennfeld Warmstart Kaltstart Temperatur HDR",
            "Warm/cold start — high pressure variant",
            unit="factor"),
    FRParam("KFWKSTN", ParamType.KF, TuningCategory.START,
            "Kennfeld Warmstart Kaltstart Nachstart",
            "Warm/cold start — post-start phase",
            unit="factor"),
    FRParam("KFWKSTAB", ParamType.KF, TuningCategory.START,
            "Kennfeld Warmstart Kaltstart Abschaltung",
            "Warm/cold start — enrichment cutoff",
            unit="factor"),

    # === BATCH: Knock detail ===
    FRParam("KFKE0", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopferkennungsschwelle 0",
            "Knock evaluation threshold — level 0 (base)",
            unit="", rows=4, cols=16),
    FRParam("KFKE1", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopferkennungsschwelle 1",
            "Knock evaluation threshold — level 1",
            unit="", rows=4, cols=16),
    FRParam("KFKE2", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopferkennungsschwelle 2",
            "Knock evaluation threshold — level 2",
            unit="", rows=4, cols=16),
    FRParam("KFKE3", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopferkennungsschwelle 3",
            "Knock evaluation threshold — level 3",
            unit="", rows=4, cols=16),
    FRParam("KFKE4", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopferkennungsschwelle 4",
            "Knock evaluation threshold — level 4",
            unit="", rows=4, cols=16),
    FRParam("KFKE5", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopferkennungsschwelle 5",
            "Knock evaluation threshold — level 5",
            unit="", rows=4, cols=16),
    FRParam("KFKNKS", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfniveau Korrektur Schicht",
            "Knock level correction — stratified mode",
            unit=""),
    FRParam("KFKNKSSK", ParamType.KF, TuningCategory.KNOCK,
            "Kennfeld Klopfniveau Korrektur Schicht Schutz",
            "Knock level correction — stratified protection",
            unit=""),

    # === BATCH: Idle / RPM control ===
    FRParam("KFNSKHLL", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Soll Katheizen Leerlauf",
            "Target idle RPM — catalyst heating phase",
            unit="RPM"),
    FRParam("KFNSRLHO", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Soll Relative Luftfüllung Homogen",
            "Target idle RPM — homogeneous mode correction",
            unit="RPM"),
    FRParam("KFNSTAMX", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Start Maximum",
            "Max RPM during start phase",
            unit="RPM"),
    FRParam("KFNSWRL", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Schub Wiedereinsetzen Relative Luftfüllung",
            "RPM for fuel cut re-engagement — load-dependent",
            unit="RPM"),
    FRParam("KFNTBKS", ParamType.KF, TuningCategory.IDLE,
            "Kennfeld Drehzahl Temperatur BKS",
            "RPM vs temperature — knock sensor correction",
            unit="RPM"),

    # === BATCH: Fuel cut / overrun detail ===
    FRParam("KFTVL", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Leerlauf",
            "Fuel cut delay — at idle",
            unit="s"),
    FRParam("KFTVFRR", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Freigabe Regelung",
            "Fuel cut delay — controller release",
            unit="s"),
    FRParam("KFTVLDST", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Ladedruck Start",
            "Fuel cut delay — boost pressure during start",
            unit="s"),
    FRParam("KFTVLAMBTS", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Lambda BTS",
            "Fuel cut delay — lambda type-specific",
            unit="s"),
    FRParam("KFTVLBTS", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Ladedruck BTS",
            "Fuel cut delay — boost type-specific",
            unit="s"),
    FRParam("KFTVSAGI", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Schubabschalten Gang Intervention",
            "Fuel cut delay — gear intervention",
            unit="s"),
    FRParam("KFTVSGANG", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung Schubabschalten Gang",
            "Fuel cut delay — per-gear",
            unit="s"),
    FRParam("KFTVPWG1", ParamType.KF, TuningCategory.FUEL,
            "Kennfeld Timing Verzögerung PWG 1",
            "Fuel cut delay — throttle pedal module",
            unit="s"),

    # --- TTRS boost limit maps (KFLBK family) ---
    FRParam("KFLBKHKSS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Klopfschutz Schicht",
            "Boost limit — knock protection, stratified mode",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHKSS2", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Klopfschutz Schicht 2",
            "Boost limit — knock protection, stratified 2",
            unit="mbar", value_min=800, value_max=3500),
    FRParam("KFLBKHMMS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen Mager Schicht",
            "Boost limit — lean homogeneous",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHOKHS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen Klopfschutz",
            "Boost limit — homogeneous knock protection",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHOMS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen Mager",
            "Boost limit — homogeneous lean operation",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHOMTA", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen Mager Temperatur A",
            "Boost limit — lean, temperature correction A",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHOMTM", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen Mager Temperatur M",
            "Boost limit — lean, temperature correction M",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHOSS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen Schicht",
            "Boost limit — homogeneous stratified",
            unit="mbar", value_min=800, value_max=3500),
    FRParam("KFLBKSCHS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Schicht",
            "Boost limit — stratified mode",
            unit="mbar", value_min=800, value_max=3500),
    FRParam("KFLBKSKHS", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Schicht Klopfschutz",
            "Boost limit — stratified knock protection",
            unit="mbar", value_min=800, value_max=3500, universal=True),
    FRParam("KFLBKHTAKZ", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Begrenzung Homogen TAK Zone",
            "Boost limit — catalyst protection zone",
            unit="mbar", value_min=800, value_max=3500, universal=True),

    # --- TTRS boost regulation (KFLDR family) ---
    FRParam("KFLDRL", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Regelung Lernwert",
            "Boost regulation — learned correction",
            unit="%"),
    FRParam("KFLDRSNST", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Ladedruck Regelung Sensor Steigung",
            "Boost regulation — sensor characteristic",
            unit="mbar"),

    # --- Boost diagnostic ---
    FRParam("KFNLDIAPU", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Drehzahl Ladedruck Diagnose APU",
            "Boost diagnostic — RPM/pressure threshold",
            unit="RPM"),
    FRParam("KFHLDSNMRL", ParamType.KF, TuningCategory.BOOST,
            "Kennfeld Hysterese Ladedruck Drehzahl Minimum RL",
            "Boost hysteresis — min RPM/load",
            unit="RPM"),
    FRParam("KFNMOTGR", ParamType.KF, TuningCategory.MISC,
            "Kennfeld Motordrehzahl Gradient",
            "RPM gradient map — used by AOUV and torque monitoring",
            unit="RPM/s",
            notes="Maps RPM acceleration rate. Used by oil pressure "
                  "switching and torque gradient monitoring."),
]

# =============================================================================
# KL Curves — 1D correction/characterization curves
# =============================================================================

CORE_CURVES = [
    # --- Ignition corrections ---
    FRParam("KLDZWTMHKS", ParamType.KL, TuningCategory.IGNITION,
            "Kennlinie Delta Zündwinkel Temperatur HKS",
            "Ignition retard vs coolant temp — knock protection",
            unit="°KW", value_min=-20, value_max=10,
            notes="Temperature-dependent ignition retard. Cold engine = more retard."),
    FRParam("KLDZWOM_UC", ParamType.KL, TuningCategory.IGNITION,
            "Kennlinie Delta Zündwinkel optimal Motor UC",
            "Optimal ignition temperature offset — undercooling",
            unit="°KW"),
    FRParam("KLDZWOM_UM", ParamType.KL, TuningCategory.IGNITION,
            "Kennlinie Delta Zündwinkel optimal Motor UM",
            "Optimal ignition temperature offset — overheating",
            unit="°KW"),

    # --- Lambda / AFR corrections ---
    FRParam("KLLAMKORR", ParamType.KL, TuningCategory.LAMBDA,
            "Kennlinie Lambda Korrektur",
            "Lambda correction curve — altitude/pressure compensation",
            unit="λ"),
    FRParam("KLFLAKH", ParamType.KL, TuningCategory.LAMBDA,
            "Kennlinie Faktor Lambda Korrekt HKS",
            "Lambda correction factor — knock protection mode",
            unit="factor"),

    # --- Rail pressure ---
    FRParam("KLPRMAX", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck Maximum",
            "Maximum rail pressure vs RPM",
            unit="bar",
            notes="Hard limit on fuel rail pressure. Raise for high-power tunes."),
    FRParam("KLPRSOLFAK", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck Soll Faktor",
            "Rail pressure correction factor",
            unit="factor"),
    FRParam("KLPRSST", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck Soll Start",
            "Rail pressure target during cranking/start",
            unit="bar"),

    # --- Torque corrections ---
    FRParam("KLMISALUHM", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Moment Istwert Sicherheit Abgleich Luft HM",
            "Torque model safety correction — air fill homogeneous",
            unit="Nm"),
    FRParam("KLMISALULL", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Moment Istwert Sicherheit Abgleich Last Leerlauf",
            "Torque monitoring threshold for overrun detection",
            unit="Nm"),
    FRParam("KLMRESLT", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Momentenreserve Leistung Temperatur",
            "Torque reserve vs temperature",
            unit="Nm"),

    # --- Wastegate ---
    FRParam("KLWGMX", ParamType.KL, TuningCategory.WASTEGATE,
            "Kennlinie Wastegate Maximum",
            "Maximum wastegate duty cycle vs RPM",
            unit="%",
            notes="Limits WG duty. Raise for faster spool / higher boost."),
    FRParam("KLWGS", ParamType.KL, TuningCategory.WASTEGATE,
            "Kennlinie Wastegate Soll",
            "Wastegate duty target curve",
            unit="%"),

    # --- Rev limiter ---
    FRParam("KLNMXDO", ParamType.KL, TuningCategory.REV_LIMIT,
            "Kennlinie Drehzahl Maximum Drehmoment Override",
            "Rev limiter torque reduction curve",
            unit="RPM",
            notes="Torque reduction profile as RPM approaches limit."),
    FRParam("KLREDNMX", ParamType.KL, TuningCategory.REV_LIMIT,
            "Kennlinie Reduktion Drehzahl Maximum",
            "Rev limiter reduction curve",
            unit="%"),

    # --- Timing / fuel cut ---
    FRParam("KLTVNW", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Timing Verzögerung Nockenwelle",
            "Fuel cut delay vs cam position",
            unit="s"),
    FRParam("KLTVTSV", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Timing Verzögerung Temperatur Sicherheitsventil",
            "Pressure-dependent fuel cut delay",
            unit="s"),

    # --- Exhaust temp ---
    FRParam("KLATMABKHK", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Abgastemperatur Abnahme Hauptkatalysator",
            "Exhaust temp decay factor — main cat (during key-off)",
            unit="factor"),
    FRParam("KLATMABKVK", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Abgastemperatur Abnahme Vorkatalysator",
            "Exhaust temp decay factor — pre-cat (during key-off)",
            unit="factor"),

    # --- Mass flow / fuel ---
    FRParam("KLMSABPNT", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Massenstrom Abgas Punkt",
            "Exhaust mass flow correction point",
            unit="kg/h"),

    # --- Warmup ---
    FRParam("KLWLAFWL", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Warmlauf Offset Lambda",
            "Warmup lambda offset — enrichment during warmup",
            unit="λ",
            notes="Extra fuel enrichment during warmup. Higher = richer."),

    # --- TTRS boost per-gear curves ---
    FRParam("KLLDRQ0GANG", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Ladedruck Regelung Q0 Gang",
            "Boost regulation Q0 — per-gear correction",
            unit="%",
            notes="Gear-dependent boost correction for Q0 path. "
                  "Allows different boost targets per gear."),
    FRParam("KLLDRQ1GANG", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Ladedruck Regelung Q1 Gang",
            "Boost regulation Q1 — per-gear correction",
            unit="%"),
    FRParam("KLLDRQ2GANG", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Ladedruck Regelung Q2 Gang",
            "Boost regulation Q2 — per-gear correction",
            unit="%"),
    FRParam("KLVPDKSE", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Verhältnis Druck Drosselklappe Soll/Ist",
            "Throttle-pressure coupling curve",
            unit="ratio"),

    # --- RPM thresholds ---
    FRParam("KLDNOFF", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Delta Drehzahl Offset",
            "RPM offset for fuel cut reactivation",
            unit="RPM"),
    FRParam("KLDNVSA", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Delta Drehzahl Schubabschalten",
            "RPM delta for overrun fuel cut threshold",
            unit="RPM"),
    FRParam("KLDNFHO", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Delta Drehzahl Freigabe Homogen",
            "RPM delta for homogeneous mode release",
            unit="RPM"),

    # --- Boost curves ---
    FRParam("KLDLUL", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Druck Ladedruck Untere Lastgrenze",
            "Boost lower load limit curve",
            unit="mbar"),
    FRParam("KLDLULS", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Druck Ladedruck Untere Lastgrenze Sicherheit",
            "Boost lower load limit — safety",
            unit="mbar"),
    FRParam("KLDLATRNL", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Delta Ladedruck Transition",
            "Boost pressure delta during mode transition",
            unit="mbar"),

    # --- Mass flow / air model ---
    FRParam("KLMSUDKH", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Massenstrom Unterdruck DK Homogen",
            "Mass flow through throttle — homogeneous mode",
            unit="kg/h"),
    FRParam("KLMSUDKKH", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Massenstrom Unterdruck DK Klopfschutz Homogen",
            "Mass flow through throttle — knock protection",
            unit="kg/h"),
    FRParam("KLMSUDKTM", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Massenstrom Unterdruck DK Temperatur Modell",
            "Mass flow through throttle — temperature model base",
            unit="kg/h"),

    # --- Cold start ---
    FRParam("KLKSTAMN", ParamType.KL, TuningCategory.START,
            "Kennlinie Kaltstart Adaption Minimum",
            "Cold start adaptation — minimum factor",
            unit="factor"),
    FRParam("KLKSTAMX", ParamType.KL, TuningCategory.START,
            "Kennlinie Kaltstart Adaption Maximum",
            "Cold start adaptation — maximum factor",
            unit="factor"),

    # --- Idle speed curves ---
    FRParam("KLNLOEL", ParamType.KL, TuningCategory.IDLE,
            "Kennlinie Leerlaufdrehzahl Öltemperatur",
            "Idle speed vs oil temperature",
            unit="RPM",
            notes="Raises idle when oil is cold for faster warmup."),
    FRParam("KLNLTABG", ParamType.KL, TuningCategory.IDLE,
            "Kennlinie Leerlaufdrehzahl Temperatur Abgas",
            "Idle speed vs exhaust temperature",
            unit="RPM"),

    # --- Knock related curves ---
    FRParam("KLFZWMNKH", ParamType.KL, TuningCategory.KNOCK,
            "Kennlinie Faktor Zündwinkel Minimum Klopfen Homogen",
            "Min ignition angle factor — knock, homogeneous",
            unit="factor"),

    # --- Injection characterization ---
    FRParam("KLANFN", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Anfettung Nachstart",
            "Post-start enrichment curve",
            unit="factor",
            notes="Extra fuel after cranking completes. Tapers off with time."),
    FRParam("KLANFV", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Anfettung Vorstart",
            "Pre-start enrichment curve",
            unit="factor"),
    FRParam("KLANFD", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Anfettung Dauer",
            "Enrichment duration curve",
            unit="s"),

    # --- Air fill curves ---
    FRParam("KLRLNMXN", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Relative Luftfüllung Maximum Drehzahl",
            "Max air fill vs RPM",
            unit="%",
            notes="Upper air fill limit per RPM. Affects max power."),
    FRParam("KLRLVMX", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Relative Luftfüllung Maximum Geschwindigkeit",
            "Max air fill vs vehicle speed",
            unit="%"),

    # --- Timing curves ---
    FRParam("KLTVDHDP", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Timing Verzögerung Hochdruck Pumpe",
            "Fuel cut delay — high pressure pump active",
            unit="s"),
    FRParam("KLTVTEV", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Timing Verzögerung TEV",
            "Fuel cut delay — purge valve",
            unit="s"),

    # --- Compressor / turbo ---
    FRParam("KLPITURBI", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Pi Turbine Isentrop",
            "Turbine pressure ratio — isentropic",
            unit="ratio",
            notes="Turbine efficiency characterization curve."),
    FRParam("KLSQRFT", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Quadratwurzel Turbinendruckverhältnis",
            "Square root of turbine pressure ratio",
            unit="ratio"),
    FRParam("KLCPL", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie CP Luft",
            "Specific heat capacity of air vs temperature",
            unit="J/kgK"),

    # --- Exhaust temp model curves ---
    FRParam("KLTABPNT", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Temperatur Abgas Betriebspunkt",
            "Exhaust temp at operating point",
            unit="°C"),
    FRParam("KLTAIKRMN", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Temperatur Abgas Integrator Klopfregelung Minimum",
            "Exhaust temp — knock regulation minimum integrator",
            unit="°C"),

    # --- Cam timing curves ---
    FRParam("KLNDNWE", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Nachdrehzahl Nockenwelle Einlass",
            "Cam timing adjustment rate — intake",
            unit="°CA/s"),

    # --- Sensor characterization ---
    FRParam("KLTNM", ParamType.KL, TuningCategory.MISC,
            "Kennlinie Temperatur Drehzahl Modell",
            "Temperature-RPM model characterization",
            unit="°C"),

    # === BATCH: Torque model curves ===
    FRParam("KLMISAFON1", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Moment Istwert Sicherheit Abgleich Faktor ON 1",
            "Torque safety correction factor — variant 1",
            unit="factor"),
    FRParam("KLMISAFON2", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Moment Istwert Sicherheit Abgleich Faktor ON 2",
            "Torque safety correction factor — variant 2",
            unit="factor"),
    FRParam("KLMISAFON3", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Moment Istwert Sicherheit Abgleich Faktor ON 3",
            "Torque safety correction factor — variant 3",
            unit="factor"),
    FRParam("KLMRESTM", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Momentenreserve Temperatur Motor",
            "Torque reserve vs engine temperature",
            unit="Nm"),
    FRParam("KLMRESTO", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Momentenreserve Temperatur Öl",
            "Torque reserve vs oil temperature",
            unit="Nm"),
    FRParam("KLMRHO", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Momentenreserve Homogen",
            "Torque reserve — homogeneous mode",
            unit="Nm"),
    FRParam("KLMRHOFS", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Momentenreserve Homogen Freigabe Schicht",
            "Torque reserve — homogeneous/stratified release",
            unit="Nm"),
    FRParam("KLMRKFHO", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Momentenreserve Kraftstoff Homogen",
            "Torque reserve — fuel, homogeneous mode",
            unit="Nm"),

    # === BATCH: Idle / RPM curves ===
    FRParam("KLNLSTP", ParamType.KL, TuningCategory.IDLE,
            "Kennlinie Leerlaufdrehzahl Stop",
            "Idle speed — engine stop threshold",
            unit="RPM"),
    FRParam("KLNLTUM", ParamType.KL, TuningCategory.IDLE,
            "Kennlinie Leerlaufdrehzahl Temperatur Umgebung",
            "Idle speed vs ambient temperature",
            unit="RPM"),
    FRParam("KLNSADI", ParamType.KL, TuningCategory.IDLE,
            "Kennlinie Drehzahl Soll Adaption Integrator",
            "Target RPM — integrator adaptation",
            unit="RPM"),
    FRParam("KLNSADP", ParamType.KL, TuningCategory.IDLE,
            "Kennlinie Drehzahl Soll Adaption Proportional",
            "Target RPM — proportional adaptation",
            unit="RPM"),
    FRParam("KLNSWLHDR", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Nockenwelle Warmlauf HDR",
            "Cam timing — warmup HDR correction",
            unit="°CA"),
    FRParam("KLNSWLKORR", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Nockenwelle Warmlauf Korrektur",
            "Cam timing — warmup correction",
            unit="°CA"),
    FRParam("KLNSWSTAMX", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Nockenwelle Start Maximum",
            "Cam timing — start phase maximum",
            unit="°CA"),

    # === BATCH: Rail pressure curves ===
    FRParam("KLPRAIL", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck",
            "Rail pressure characterization",
            unit="bar"),
    FRParam("KLPRHLSU", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck Hochlauf Soll",
            "Rail pressure ramp-up target",
            unit="bar"),
    FRParam("KLPRMAXTF", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck Maximum Temperatur Faktor",
            "Max rail pressure — temp correction",
            unit="factor"),
    FRParam("KLPROSTHD", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Raildruck Offset Hochdruck",
            "Rail pressure offset — high pressure",
            unit="bar"),
    FRParam("KLHDEV", ParamType.KL, TuningCategory.RAIL_PRESSURE,
            "Kennlinie Hochdruck Einspritzventil",
            "High pressure injector characterization",
            unit="bar"),

    # === BATCH: Fuel / enrichment curves ===
    FRParam("KLANFIN", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Anfettung Injektor",
            "Enrichment — injector correction",
            unit="factor"),
    FRParam("KLANFP", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Anfettung Proportional",
            "Enrichment — proportional correction",
            unit="factor"),
    FRParam("KLANLT", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Anfettung Nachstart Lambda Temperatur",
            "Post-start enrichment — lambda vs temp",
            unit="factor"),
    FRParam("KLFLBKH", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Faktor Lambda BKS Homogen",
            "Lambda factor — knock sensor, homogeneous",
            unit="factor"),
    FRParam("KLFLBKKH", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Faktor Lambda BKS Kaltstart Homogen",
            "Lambda factor — knock sensor, cold start",
            unit="factor"),
    FRParam("KLWLLBKHKS", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Warmlauf Lambda BKS HKS",
            "Warmup lambda — knock protection",
            unit="factor"),

    # === BATCH: Exhaust temp / emissions curves ===
    FRParam("KLATMEOH", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Abgastemperatur Modell EOH",
            "Exhaust temp model — engine-off heat soak",
            unit="°C"),
    FRParam("KLATRP", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Abgastemperatur Regelung Punkt",
            "Exhaust temp — regulation point",
            unit="°C"),
    FRParam("KLSWBHTKR", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Schwelle Wideband Heizung Temperatur KR",
            "Wideband O2 heater threshold — knock regulation",
            unit="°C"),
    FRParam("KLSWKH", ParamType.KL, TuningCategory.EMISSIONS,
            "Kennlinie Schwelle Warmlauf Katheizen",
            "Cat heating warmup threshold",
            unit="°C"),

    # === BATCH: Cold start curves ===
    FRParam("KLKIWMA", ParamType.KL, TuningCategory.START,
            "Kennlinie Kaltstart Integration Warmlauf A",
            "Cold start integration — warmup A",
            unit="factor"),
    FRParam("KLKIWMFK", ParamType.KL, TuningCategory.START,
            "Kennlinie Kaltstart Integration Warmlauf FK",
            "Cold start integration — fuel correction",
            unit="factor"),

    # === BATCH: Pressure model curves ===
    FRParam("KLCPABEA", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie CP Abgas EA",
            "Exhaust gas specific heat",
            unit="J/kgK"),
    FRParam("KLDPLLK", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Druck Verlust Ladeluftkühler",
            "Intercooler pressure drop characterization",
            unit="mbar",
            notes="Intercooler restriction vs flow rate."),
    FRParam("KLDPULUFI", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Druck Unterdruck Lufi",
            "Air filter pressure drop",
            unit="mbar"),

    # === BATCH: Ignition correction curves ===
    FRParam("KLDZWETAKH", ParamType.KL, TuningCategory.IGNITION,
            "Kennlinie Delta Zündwinkel ETA Katheizen",
            "Ignition retard — efficiency cat heating",
            unit="°KW"),

    # === BATCH: Lambda timing / O2 curves ===
    FRParam("KLZKLAMFMN", ParamType.KL, TuningCategory.LAMBDA,
            "Kennlinie ZK Lambda Faktor Minimum",
            "Lambda timing — minimum factor",
            unit="factor"),
    FRParam("KLFRKHK2K1", ParamType.KL, TuningCategory.LAMBDA,
            "Kennlinie Filter Ratio KHK2 K1",
            "Wideband filter ratio — K2/K1",
            unit="factor"),

    # === BATCH: Wastegate curve ===
    FRParam("KLSWGS", ParamType.KL, TuningCategory.WASTEGATE,
            "Kennlinie Schwelle Wastegate Steuerung",
            "Wastegate control switching threshold",
            unit="%"),

    # === BATCH: VVT curves ===
    FRParam("KLNDNWAMN", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Nachdrehzahl Nockenwelle Auslass Minimum",
            "Exhaust cam — minimum adjustment rate",
            unit="°CA/s"),
    FRParam("KLNDNWEMN", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Nachdrehzahl Nockenwelle Einlass Minimum",
            "Intake cam — minimum adjustment rate",
            unit="°CA/s"),
    FRParam("KLTNWE", ParamType.KL, TuningCategory.VVT,
            "Kennlinie Temperatur Nockenwelle Einlass",
            "Cam timing — temperature characterization",
            unit="°CA"),

    # === BATCH: Boost remaining ===
    FRParam("KLDLSHKFO", ParamType.KL, TuningCategory.BOOST,
            "Kennlinie Druck Ladedruck Schaltung HKF Offset",
            "Boost switching offset — HKF mode",
            unit="mbar"),

    # === BATCH: Mixture / air model ===
    FRParam("KLIMA", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Innere Motorarbeit",
            "Internal engine work characterization",
            unit="J"),
    FRParam("KLMSUDKPED", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Massenstrom Unterdruck DK Pedal",
            "Mass flow — throttle pedal characterization",
            unit="kg/h"),
    FRParam("KLRLSTEND", ParamType.KL, TuningCategory.TORQUE,
            "Kennlinie Relative Luftfüllung Start Ende",
            "Air fill — start phase end",
            unit="%"),

    # === BATCH: Timing / fuel cut ===
    FRParam("KLTVDTPR", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Timing Verzögerung DT Prüfung",
            "Fuel cut delay — DT check",
            unit="s"),
    FRParam("KLTVRSTHDR", ParamType.KL, TuningCategory.FUEL,
            "Kennlinie Timing Verzögerung Reset HDR",
            "Fuel cut delay — HDR reset",
            unit="s"),

    # === BATCH: Temp model ===
    FRParam("KLTMDMNKS", ParamType.KL, TuningCategory.MISC,
            "Kennlinie Temperatur Modell Delta Minimum KS",
            "Temp model — min delta, knock sensor",
            unit="°C"),
    FRParam("KLTMOTDIFF", ParamType.KL, TuningCategory.MISC,
            "Kennlinie Temperatur Motor Differenz",
            "Engine temp differential model",
            unit="°C"),
]

# =============================================================================
# Codewords — configuration switches for feature enable/disable
# =============================================================================

CORE_CODEWORDS = [
    # --- Air model / MAF ---
    FRParam("CWBGRLP", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Relative Luftfüllung Priorisierung",
            "Air fill calculation priority selector",
            universal=True,
            notes="Selects which air fill model to prioritize. "
                  "Relevant for MAF-delete / speed-density conversion."),
    FRParam("CWBGMSHMDK", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Massenstrom HFM/DK",
            "Mass flow calculation method (MAF vs throttle model)",
            universal=True,
            notes="Key for MAF-delete: switches mass flow calc from "
                  "HFM (hot film MAF) to DK (throttle model)."),
    FRParam("CWBGLWM", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Ladungswechselmodell",
            "Charge cycle model selector",
            universal=True,
            notes="Selects the gas exchange model variant."),
    FRParam("CWBGADAP", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Abgleich Druck Ansaugung Patm",
            "Pressure adaptation model selector",
            notes="Adaption between measured and modeled intake pressure."),
    FRParam("CWBGFKMS", ParamType.CW, TuningCategory.FUEL,
            "Codewort Berechnete Größe Kraftstoff Massenstrom",
            "Fuel mass flow calculation method",
            universal=True),
    FRParam("CWBGRLMXS", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Relative Luftfüllung Maximum Sicherheit",
            "Max air fill safety model selector",
            universal=True),
    FRParam("CWBGWDKBA", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort Berechnete Größe Drosselklappe Basis",
            "Throttle base calculation selector",
            universal=True),
    FRParam("CWBGDVENL", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort Berechnete Größe DVE Nichtlinearität",
            "Throttle nonlinearity compensation",
            universal=True),
    FRParam("CWBKDVENL", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort BK DVE Nichtlinearität",
            "Throttle characteristic compensation",
            universal=True),
    FRParam("CWAFR", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Abgleich Füllung Regelung",
            "Air fill correction enable",
            notes="Enables/disables air fill adaption."),
    FRParam("CWRLAPPL", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Relative Luftfüllung Applikation",
            "Air fill application mode",
            universal=True),

    # --- Boost control ---
    FRParam("CWLDRPLS", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck PLS",
            "Boost control PID enable/config",
            notes="Configures the boost control PID loop behavior."),
    FRParam("CWLDRPID", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck PID",
            "Boost PID controller tuning selector",
            notes="Selects PID gains for boost control."),
    FRParam("CWLDRADAP", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck Adaption",
            "Boost pressure adaptation enable",
            notes="Enables boost pressure self-learning."),
    FRParam("CWLDREG", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck Regelung",
            "Boost regulation strategy selector"),
    FRParam("CWLBK", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedrucksensor Konfiguration",
            "Boost pressure sensor configuration",
            universal=True),
    FRParam("CWDLDP", ParamType.CW, TuningCategory.BOOST,
            "Codewort Druck Ladedruck Pumpe",
            "Boost pressure pump control",
            universal=True),
    FRParam("CWPSLDE", ParamType.CW, TuningCategory.BOOST,
            "Codewort Plausibilisierung Ladedruck",
            "Boost pressure plausibility check config",
            universal=True,
            notes="Configures boost plausibility limits. "
                  "May need adjustment for big turbo builds."),
    FRParam("CWPSLDE2", ParamType.CW, TuningCategory.BOOST,
            "Codewort Plausibilisierung Ladedruck 2",
            "Boost pressure plausibility 2",
            universal=True),

    # --- Torque model ---
    FRParam("CWMDAPP", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Momentenstruktur Applikation",
            "Torque model application mode",
            universal=True,
            notes="Configures the torque model behavior. "
                  "Affects how requested torque is interpreted."),
    FRParam("CWMDARE", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Momentenstruktur Darstellung",
            "Torque model representation",
            notes="Selects torque calculation/display mode."),
    FRParam("CWMODAP", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Modell Applikation",
            "Model application mode",
            universal=True),

    # --- VVT / Cam timing ---
    FRParam("CWPIRGKL1", ParamType.CW, TuningCategory.VVT,
            "Codewort PI-Regler Klappensteuerung 1",
            "VVT PI controller config — intake",
            universal=True,
            notes="PI controller gains for intake cam phasing."),
    FRParam("CWPIRGKL2", ParamType.CW, TuningCategory.VVT,
            "Codewort PI-Regler Klappensteuerung 2",
            "VVT PI controller config — exhaust",
            universal=True),
    FRParam("CWNWEGTR", ParamType.CW, TuningCategory.VVT,
            "Codewort Nockenwelle Einsetzgetriebe",
            "Cam timing gear engagement config",
            universal=True),

    # --- Fuel / injection ---
    FRParam("CWFUEDK", ParamType.CW, TuningCategory.FUEL,
            "Codewort Kraftstoff Drosselklappe",
            "Fuel enrichment via throttle model",
            universal=True),
    FRParam("CWFKPLSINI", ParamType.CW, TuningCategory.FUEL,
            "Codewort Kraftstoff Plausibilisierung Injektor",
            "Injector plausibility check config",
            universal=True),

    # --- Speed / idle ---
    FRParam("CWVPSKO", ParamType.CW, TuningCategory.SPEED_LIMIT,
            "Codewort Geschwindigkeitsbegrenzung Koordination",
            "Speed limiter coordination codeword",
            universal=True,
            notes="Configures speed limiter behavior. "
                  "Relevant for speed limiter removal."),
    FRParam("CWNLKO", ParamType.CW, TuningCategory.IDLE,
            "Codewort Leerlaufregler Koordination",
            "Idle speed controller coordination",
            universal=True),

    # --- Throttle ---
    FRParam("CWWDKSOM", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort Drosselklappe Sondermaßnahmen",
            "Throttle special measures codeword",
            universal=True),
    FRParam("CWDDKV", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort Drosselklappe Kennlinie Virtuell",
            "Virtual throttle characteristic config",
            universal=True),
    FRParam("CWDVEFO", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort DVE Feedforward Optimierung",
            "Throttle feedforward optimization",
            universal=True),

    # --- Emissions / exhaust ---
    FRParam("CWSAWE", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Sekundärluft Weiterleitung",
            "Secondary air system forwarding config",
            universal=True,
            notes="SAI system operation mode."),
    FRParam("CWATM", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Abgastemperatur Modell",
            "Exhaust temperature model config"),
    FRParam("CWDLSH", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda Sonde Hinten",
            "Post-cat O2 sensor diagnostic mode",
            notes="Controls how post-cat O2 is diagnosed."),

    # --- Engine stop/start ---
    FRParam("CWSTOPENA", ParamType.CW, TuningCategory.MISC,
            "Codewort Stop Enable",
            "Start/stop system enable",
            notes="Enables/disables auto start-stop."),
    FRParam("CWENGSPENA", ParamType.CW, TuningCategory.MISC,
            "Codewort Engine Speed Enable",
            "Engine speed monitoring enable"),

    # --- Additional boost CW ---
    FRParam("CWLDUVST", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck UV Steuerung",
            "Diverter valve control codeword",
            universal=True,
            notes="Controls diverter/recirculation valve behavior."),
    FRParam("CWLBKABG", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck Begrenzung Abgas",
            "Boost limit — exhaust-side configuration"),
    FRParam("CWLDRSTKO", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck Stationär Koordination",
            "Boost steady-state coordination"),
    FRParam("CWLDIMX", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck Integrator Maximum",
            "Boost integrator maximum config"),

    # --- Torque / moment ---
    FRParam("CWMDBGFZ", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Momentenstruktur BG Fahrzeug",
            "Torque model — vehicle-side configuration"),
    FRParam("CWMDBGMT", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Momentenstruktur BG Motor Temperatur",
            "Torque model — engine temperature config"),
    FRParam("CWMDASG", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Momentenstruktur Darstellung ASG",
            "Torque model — automated manual gearbox config"),
    FRParam("CWMDIST", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Momentenstruktur Istwert",
            "Torque model — actual value configuration"),

    # --- Air model ---
    FRParam("CWBGFAWU", ParamType.CW, TuningCategory.TORQUE,
            "Codewort BG Füllung Adaption Warmlauf",
            "Air fill adaptation — warmup config"),
    FRParam("CWBGELSV", ParamType.CW, TuningCategory.TORQUE,
            "Codewort BG Einlass SV",
            "Intake valve model config"),
    FRParam("CWBGNLLKH", ParamType.CW, TuningCategory.IDLE,
            "Codewort BG Leerlauf Kaltstart Heizung",
            "Idle — cold start heating config"),

    # --- VVT ---
    FRParam("CWNWEVDA", ParamType.CW, TuningCategory.VVT,
            "Codewort Nockenwelle Einlass VDA",
            "Intake cam — variable valve timing enable"),
    FRParam("CWNWEVO", ParamType.CW, TuningCategory.VVT,
            "Codewort Nockenwelle Einlass Vollvariabel",
            "Intake cam — fully variable mode enable"),

    # --- Diagnostics ---
    FRParam("CWPSUVSE", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Plausibilisierung UV Steuerung Elektrisch",
            "Diverter valve electrical plausibility config",
            universal=True),
    FRParam("CWDLDUV", ParamType.CW, TuningCategory.BOOST,
            "Codewort Diagnose Ladedruck UV",
            "Diverter valve diagnostic config",
            universal=True),
    FRParam("CWDLRIKL", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort Diagnose Ladedruckregelung IKL",
            "Boost regulation — intercooler diagnostic config",
            universal=True),

    # --- Knock control ---
    FRParam("CWKRINT", ParamType.CW, TuningCategory.KNOCK,
            "Codewort Klopfintegration Methode",
            "Knock integration method selector"),
    FRParam("CWKRREF", ParamType.CW, TuningCategory.KNOCK,
            "Codewort Klopfreferenz Methode",
            "Knock reference signal method"),
    FRParam("CWKRVKR", ParamType.CW, TuningCategory.KNOCK,
            "Codewort Klopfregelung Variante",
            "Knock control strategy variant"),
    FRParam("CWREFI", ParamType.CW, TuningCategory.KNOCK,
            "Codewort Referenzintensität",
            "Knock reference intensity selector"),
    FRParam("CWVFN", ParamType.CW, TuningCategory.KNOCK,
            "Codewort VFN Filter",
            "Knock filter variant selector"),

    # --- Lambda ---
    FRParam("CWLAMKO", ParamType.CW, TuningCategory.LAMBDA,
            "Codewort Lambda Koordination",
            "Lambda coordination mode selector"),

    # --- Rev limiter ---
    FRParam("CWNMAXS", ParamType.CW, TuningCategory.REV_LIMIT,
            "Codewort Drehzahl Maximum Soll",
            "Rev limiter configuration",
            notes="Configures rev limiter behavior and type."),

    # --- Rail pressure ---
    FRParam("CWHDRPSOL", ParamType.CW, TuningCategory.RAIL_PRESSURE,
            "Codewort Hochdruck Raildruck Sollwert",
            "Rail pressure control configuration"),
    FRParam("CWPRSOLAP", ParamType.CW, TuningCategory.RAIL_PRESSURE,
            "Codewort Raildruck Soll Applikation",
            "Rail pressure application mode"),

    # --- Boost diagnosis ---
    FRParam("CWDLDR", ParamType.CW, TuningCategory.BOOST,
            "Codewort Diagnose Ladedruck Regelung",
            "Boost deviation diagnosis config",
            notes="Controls boost over/underboost detection sensitivity."),

    # --- Additional CW from function block analysis ---
    FRParam("CWAGR", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Abgasrückführung",
            "EGR system configuration"),
    FRParam("CWEVAB", ParamType.CW, TuningCategory.FUEL,
            "Codewort Einspritzung EV Abschaltung",
            "Injector cutoff configuration"),
    FRParam("CWDKATSP", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Diagnose Katalysator Speicher",
            "Catalyst storage diagnosis config"),
    FRParam("CWGGEGAS", ParamType.CW, TuningCategory.MISC,
            "Codewort EGAS Gesamtüberwachung",
            "EGAS (electronic throttle) overall monitoring"),
    FRParam("CWKRAPP", ParamType.CW, TuningCategory.KNOCK,
            "Codewort Klopfregelung Applikation",
            "Knock control application mode"),
    FRParam("CWLLDE", ParamType.CW, TuningCategory.IDLE,
            "Codewort Leerlauf Ladungsbewegung",
            "Idle charge motion flap config"),
    FRParam("CWLRA", ParamType.CW, TuningCategory.LAMBDA,
            "Codewort Lambda Regelung Adaption",
            "Lambda control adaptation enable"),
    FRParam("CWSTADAP", ParamType.CW, TuningCategory.START,
            "Codewort Start Adaption",
            "Start adaptation enable/config"),
    FRParam("CWBDE", ParamType.CW, TuningCategory.FUEL,
            "Codewort BDE",
            "Direct injection system configuration"),
    FRParam("CWHFM", ParamType.CW, TuningCategory.TORQUE,
            "Codewort HFM",
            "Hot-film MAF sensor configuration"),
    FRParam("CWAMSV", ParamType.CW, TuningCategory.MISC,
            "Codewort Arbeitsspiel Motorsteuerung SV",
            "Engine cycle control safety config"),
    FRParam("CWDSS", ParamType.CW, TuningCategory.MISC,
            "Codewort Drucksensor Saugrohr",
            "MAP sensor configuration"),

    FRParam("CWPSLBKE", ParamType.CW, TuningCategory.BOOST,
            "Codewort Plausibilität Ladedruck Kontrolle",
            "Boost plausibility boost control — boost-dependent check",
            rows=1, cols=1),
    FRParam("CWPSLDPE", ParamType.CW, TuningCategory.BOOST,
            "Codewort Plausibilität Ladedruck erweitert",
            "Boost plausibility enable extended — secondary check",
            rows=1, cols=1),
    FRParam("CWAGREO", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort AGR elektrisch Aktivierung",
            "EGR electric enable — electric EGR valve activation",
            rows=1, cols=1),
]

# =============================================================================
# Oil pressure control (AOUV) — scalars for force-high-pressure patch
# =============================================================================

AOUV_PARAMS = [
    FRParam("POELNMOT", ParamType.FW, TuningCategory.MISC,
            "Schaltschwelle Regelölpumpe über Motordrehzahl",
            "RPM threshold for switching to high oil pressure",
            unit="RPM", value_min=0, value_max=8000,
            notes="When RPM > POELNMOT → high oil pressure mode. "
                  "Set to 0 to force high pressure always."),
    FRParam("POELMILSOL", ParamType.FW, TuningCategory.MISC,
            "Schaltschwelle Regelölpumpe über Motormoment",
            "Torque threshold for switching to high oil pressure",
            unit="Nm", value_min=0, value_max=500, scale=0.1,
            notes="When torque > POELMILSOL → high oil pressure mode. "
                  "Set to 0 to force high pressure always."),
    FRParam("DMILSOLHDR", ParamType.FW, TuningCategory.MISC,
            "Deltamoment für Hysterese Schaltung Regelölpumpe",
            "Torque hysteresis for oil pressure switching",
            unit="Nm", scale=0.1,
            notes="Hysteresis band for torque-based switching. "
                  "Set to 0 when forcing high pressure."),
    FRParam("DNMOTHDR", ParamType.FW, TuningCategory.MISC,
            "Deltadrehzahl für Hysterese Schaltung Regelölpumpe",
            "RPM hysteresis for oil pressure switching",
            unit="RPM",
            notes="Hysteresis band for RPM-based switching. "
                  "Set to 0 when forcing high pressure."),
    FRParam("TMOTMNAOUV", ParamType.FW, TuningCategory.MISC,
            "Untere Motortemperaturschwelle",
            "Min coolant temp for oil valve enable",
            unit="°C",
            notes="Oil valve only operates above this temp."),
    FRParam("TMOTMXAOUV", ParamType.FW, TuningCategory.MISC,
            "Obere Motortemperaturschwelle",
            "Max coolant temp for oil valve enable",
            unit="°C"),
    FRParam("TOELMNAOUV", ParamType.FW, TuningCategory.MISC,
            "Untere Motoröltemperaturschwelle",
            "Min oil temp for oil valve enable",
            unit="°C"),
    FRParam("TOELMXAOUV", ParamType.FW, TuningCategory.MISC,
            "Obere Motoröltemperaturschwelle",
            "Max oil temp for oil valve enable",
            unit="°C"),
    FRParam("TNSEMNAOUV", ParamType.FW, TuningCategory.MISC,
            "Zeitschwelle nach Start",
            "Min time after engine start for oil valve enable",
            unit="s"),
]

# =============================================================================
# Diagnostic codes — map to DFC switches for named DTC patching
# =============================================================================

CORE_DIAGNOSTICS = [
    FRParam("CDKAT", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Katalysator",
            "Catalyst efficiency monitoring enable",
            notes="Master switch for cat monitoring. Disable for decat. "
                  "Prevents P0420/P0430."),
    FRParam("CDLSH", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda Sonde Hinten",
            "Post-cat lambda sensor diagnosis enable",
            notes="Post-cat O2 sensor monitoring. Disable for decat."),
    FRParam("CDHSH", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Heizung Sonde Hinten",
            "Post-cat O2 heater diagnosis enable"),
    FRParam("CDSAI", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Sekundärluft Injection",
            "Secondary air injection diagnosis enable",
            notes="SAI system monitoring. Disable for SAI delete."),
    FRParam("CDAGR", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Abgasrückführung",
            "EGR valve diagnosis enable",
            notes="EGR monitoring. Disable for EGR delete."),
    FRParam("CDTKS1", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Tankentlüftung Kleinstleck",
            "EVAP system — small leak detection"),
    FRParam("CDTKS2", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Tankentlüftung Großleck",
            "EVAP system — large leak detection"),
    FRParam("CDTKS3", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Tankentlüftung Kleinstleck 2",
            "EVAP system — very small leak detection"),
    FRParam("CDTKS4", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Tankentlüftung Spüldurchfluss",
            "EVAP system — purge flow check"),
    FRParam("CDAGRE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Elektrisch",
            "EGR electrical diagnosis enable"),
    FRParam("CDAGRS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Stellglied",
            "EGR actuator diagnosis enable"),
    FRParam("CDAGRL", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Leckage",
            "EGR leak detection enable"),
    FRParam("CDAGRV", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Vorprüfung",
            "EGR pre-check enable"),
    FRParam("CDALLR", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Alle Regler",
            "All controller diagnostics master enable"),

    # --- Lambda / O2 sensors ---
    FRParam("CDLSV", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda Sonde Vorne",
            "Pre-cat O2 sensor diagnosis enable"),
    FRParam("CDLSVE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda Sonde Vorne Elektrisch",
            "Pre-cat O2 sensor electrical diagnosis"),
    FRParam("CDLSHV", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda Sonde Hinten Vorprüfung",
            "Post-cat O2 sensor pre-check"),
    FRParam("CDDYLSH", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Dynamik Lambda Sonde Hinten",
            "Post-cat O2 dynamic response check"),
    FRParam("CDHSV", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Heizung Sonde Vorne",
            "Pre-cat O2 heater diagnosis enable"),
    FRParam("CDHSHE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Heizung Sonde Hinten Elektrisch",
            "Post-cat O2 heater electrical diagnosis"),

    # --- Boost / Turbo ---
    FRParam("CDCLDR", ParamType.CD, TuningCategory.BOOST,
            "Codewort Diagnose Ladedruck",
            "Boost pressure deviation diagnosis",
            notes="Detects over/underboost. Disable for big turbo builds."),
    FRParam("CDLBK", ParamType.CD, TuningCategory.BOOST,
            "Codewort Diagnose Ladedrucksensor",
            "Boost pressure sensor diagnosis"),

    # --- Cam / VVT ---
    FRParam("CDNWS", ParamType.CD, TuningCategory.VVT,
            "Codewort Diagnose Nockenwellensteuerung",
            "Cam timing system diagnosis — intake"),
    FRParam("CDCNWSE", ParamType.CD, TuningCategory.VVT,
            "Codewort Diagnose Nockenwellenverstellung Elektrisch",
            "Cam timing actuator electrical diagnosis"),
    FRParam("CDCANWSE", ParamType.CD, TuningCategory.VVT,
            "Codewort Diagnose Ansteuerung Nockenwellenverstellung",
            "Cam timing response diagnosis"),

    # --- Fuel system ---
    FRParam("CDHELSU", ParamType.CD, TuningCategory.FUEL,
            "Codewort Diagnose Hochdruckpumpe",
            "High pressure fuel pump diagnosis"),
    FRParam("CDHRLSU", ParamType.CD, TuningCategory.FUEL,
            "Codewort Diagnose Hochdruck Rail Regelung",
            "Fuel rail pressure regulation diagnosis"),
    FRParam("CDICLSU", ParamType.CD, TuningCategory.FUEL,
            "Codewort Diagnose Injektor Circuit",
            "Injector circuit diagnosis"),
    FRParam("CDPLLSU", ParamType.CD, TuningCategory.FUEL,
            "Codewort Diagnose Plausibilität",
            "Fuel pressure plausibility check"),

    # --- Engine sensors ---
    FRParam("CDEDSS", ParamType.CD, TuningCategory.MISC,
            "Codewort Diagnose Saugrohrdrucksensor",
            "Intake manifold pressure sensor diagnosis"),
    FRParam("CDEHFM", ParamType.CD, TuningCategory.MISC,
            "Codewort Diagnose Heißfilmluftmassenmesser",
            "MAF sensor diagnosis"),
    FRParam("CDEGFE", ParamType.CD, TuningCategory.MISC,
            "Codewort Diagnose Geberfehler",
            "Crankshaft position sensor diagnosis"),
    FRParam("CDSKNO", ParamType.CD, TuningCategory.KNOCK,
            "Codewort Diagnose Klopfsensorik",
            "Knock sensor system diagnosis"),

    # --- Exhaust temp ---
    FRParam("CDATR", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Abgastemperatur Rationalität",
            "Exhaust temp sensor rationality check"),
    FRParam("CDATS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Abgastemperatur Sensor",
            "Exhaust temp sensor diagnosis"),

    # --- Secondary air ---
    FRParam("CDSLS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Sekundärluftsystem",
            "Secondary air system flow diagnosis",
            notes="SAI flow monitoring. Disable for SAI delete."),
    FRParam("CDSLSE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Sekundärluftsystem Elektrisch",
            "Secondary air system electrical diagnosis"),

    # === BATCH: Remaining CD diagnostic codes ===
    # Component monitoring (CDC* prefix)
    FRParam("CDCMD", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component Misfire Detection",
            "Misfire detection — master enable"),
    FRParam("CDCTA", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component Temperatur Ansaugung",
            "Intake temperature sensor diagnosis"),
    FRParam("CDCTM", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component Temperatur Motor",
            "Coolant temperature sensor diagnosis"),
    FRParam("CDCTES", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component Temperatur Einspritzung",
            "Fuel temperature sensor diagnosis"),
    FRParam("CDCTANKL", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component Tankfüllstandsgeber",
            "Fuel level sensor diagnosis"),
    FRParam("CDCUVSE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component UV Steuerung Elektrisch",
            "Diverter valve electrical diagnosis"),
    FRParam("CDCWFS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Component WFS",
            "Immobilizer communication diagnosis"),

    # Knock sensors (CDK* prefix)
    FRParam("CDKKS1", ParamType.CD, TuningCategory.KNOCK,
            "Codewort Diagnose Klopfsensor 1",
            "Knock sensor 1 diagnosis"),
    FRParam("CDKKS2", ParamType.CD, TuningCategory.KNOCK,
            "Codewort Diagnose Klopfsensor 2",
            "Knock sensor 2 diagnosis"),
    FRParam("CDKKS3", ParamType.CD, TuningCategory.KNOCK,
            "Codewort Diagnose Klopfsensor 3",
            "Knock sensor 3 diagnosis"),
    FRParam("CDKKS4", ParamType.CD, TuningCategory.KNOCK,
            "Codewort Diagnose Klopfsensor 4",
            "Knock sensor 4 diagnosis"),
    FRParam("CDKATF", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Katalysator Fein",
            "Catalyst fine monitoring enable"),
    FRParam("CDKATSP", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Katalysator Speicherfähigkeit",
            "Catalyst storage capacity monitoring"),

    # Fuel system
    FRParam("CDLDP", ParamType.CD, TuningCategory.FUEL,
            "Codewort Diagnose Niederdruck Pumpe",
            "Low pressure fuel pump diagnosis"),
    FRParam("CDFRST", ParamType.CD, TuningCategory.MISC,
            "Codewort Diagnose Freeze Frame Speicherung",
            "Freeze frame storage diagnosis"),
    FRParam("CDPCV", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose PCV Ventil",
            "PCV valve diagnosis"),
    FRParam("CDVKT", ParamType.CD, TuningCategory.MISC,
            "Codewort Diagnose Kurbelwelle Korrelation",
            "Crankshaft correlation check"),
    FRParam("CDZGST", ParamType.CD, TuningCategory.IGNITION,
            "Codewort Diagnose Zündung Gesteuert",
            "Ignition system diagnosis"),
    FRParam("CDLBKO", ParamType.CD, TuningCategory.BOOST,
            "Codewort Diagnose Ladedrucksensor Offset",
            "Boost pressure sensor offset diagnosis"),
    FRParam("CDLBKF", ParamType.CD, TuningCategory.BOOST,
            "Codewort Diagnose Ladedrucksensor Fein",
            "Boost pressure sensor fine diagnosis"),

    # ── Additional CD from DAMOS (needed by emissions presets) ─────────
    FRParam("CDDYLSF", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose dynamisch Lambda-Sonde front",
            "Dynamic lambda sensor front — response time check"),
    FRParam("CDDYLSU", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose dynamisch Lambda-Sonde universal",
            "Dynamic lambda sensor universal — response time check"),
    FRParam("CDHRLSUE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Heizungsrelais LSU Fehler",
            "Heater relay LSU error — relay fault diagnostics"),
    FRParam("CDHSF", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose beheizte Sonde front",
            "Heated O2 sensor front — heater circuit diagnostics"),
    FRParam("CDHSFE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose beheizte Sonde front Fehler",
            "Heated O2 sensor front error — heater fault monitoring"),
    FRParam("CDHSVSA", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose beheizte Sonde Spannung Sekundärluft",
            "Heated O2 sensor voltage SA — secondary air interaction"),
    FRParam("CDLSF", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda-Sonde front",
            "Lambda sensor front — pre-catalyst sensor diagnostics"),
    FRParam("CDLSVST", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda-Sonde Spannung Status",
            "Lambda sensor status — readiness monitoring"),
    FRParam("CDLSVV", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Lambda-Sonde Spannung Varianz",
            "Lambda sensor voltage variance — signal quality check"),
    FRParam("CDMKATS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Mehrsensor-Katalysator-System",
            "Catalyst monitoring system — multi-sensor evaluation"),
    FRParam("CDNOLSU", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Nominalwert LSU",
            "Nominal value LSU — lambda sensor nominal comparison"),
    FRParam("CDRHLSH", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Relais Heizung LSH",
            "Relay heater LSH — downstream heater relay"),
    FRParam("CDSALSU", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Signaladaption LSU",
            "Signal adaptation LSU — lambda adaptation monitoring"),
    FRParam("CDTANKL", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Tankleckdiagnose",
            "Tank leak detection — evaporative emissions leak test"),
    FRParam("CDULSU", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Universal LSU",
            "Universal LSU — universal lambda sensor diagnostics"),
]


# =============================================================================
# EDC17 diesel-specific parameters (DPF / SCR / AdBlue / NOx)
# Source: Bosch EDC17 Funktionsrahmen, pcmhacking.net TDI forums,
#         tunerpro.net VW TDI XDFs (03L/04L families).
# These names are confirmed across EDC17C46 (03L) and EDC17C64 (04L).
# =============================================================================

DIESEL_CODEWORDS: list[FRParam] = [
    # --- DPF (Diesel Particulate Filter) ---
    FRParam("CWRZF", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Rußfilter",
            "DPF system enable codeword. Disable to suppress all soot filter "
            "monitoring, regeneration requests and DPF-related limp mode.",
            universal=False,
            notes="Master switch for DPF. Set 0x0000 to disable."),
    FRParam("CWRZFRE", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Rußfilter Regeneration",
            "DPF forced regeneration enable. Disable suppresses active regen "
            "requests from ECU to prevent injector post-injection for regen.",
            universal=False,
            notes="Prevents active regen post-injection cycles."),
    FRParam("CWRZFDS", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort Rußfilter Differenzdruck Sensor",
            "DPF differential pressure sensor monitoring enable.",
            universal=False,
            notes="Disable if DPF removed and pressure sensor unplugged."),

    # --- SCR / AdBlue (Selective Catalytic Reduction) ---
    FRParam("CWSCR", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort SCR",
            "SCR (AdBlue/urea injection) system enable. Disable suppresses "
            "NOx catalyst monitoring and urea injection control.",
            universal=False,
            notes="Master switch for SCR/AdBlue system (EA288 / EDC17C64)."),
    FRParam("CWSCRDS", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort SCR Dosierung",
            "SCR dosing (urea injection quantity) enable codeword.",
            universal=False),
    FRParam("CWSCRNOX", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort SCR NOx Sensor",
            "NOx sensor monitoring enable for SCR downstream sensor.",
            universal=False),

    # --- EGR (diesel-specific additions beyond existing CWAGR) ---
    FRParam("CWAGRD", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort AGR Diesel",
            "EGR enable codeword for diesel variants. EDC17 uses separate "
            "CW from gasoline MED17 CWAGR in some firmware families.",
            universal=False,
            notes="Some EDC17 variants use CWAGRD alongside or instead of CWAGR."),
    FRParam("CWAGRLP", ParamType.CW, TuningCategory.EMISSIONS,
            "Codewort AGR Low Pressure",
            "Low-pressure EGR loop enable (EA288 twin-EGR system).",
            universal=False,
            notes="EA288 has two EGR loops: HP (CWAGR) and LP (CWAGRLP)."),
]

DIESEL_DIAGNOSTICS: list[FRParam] = [
    # --- DPF diagnostics ---
    FRParam("CDRZF", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Rußfilter",
            "DPF diagnostic master enable. Disable suppresses P242F, P2002, "
            "P2003 (DPF efficiency/pressure differential faults).",
            universal=False,
            notes="Primary DPF fault gate. P242F = DPF restriction detected."),
    FRParam("CDRZFD", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Rußfilter Differenzdruck",
            "DPF differential pressure sensor diagnostic. Disable if sensor "
            "removed (P2453, P2454).",
            universal=False),
    FRParam("CDRZFRE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Rußfilter Regeneration",
            "DPF regeneration diagnostic — monitors regen success/failure. "
            "Faults: P2458 (regen duration), P2459 (regen frequency).",
            universal=False),
    FRParam("CDRZFTS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Rußfilter Temperatursensor",
            "DPF temperature sensor diagnostic. Disable if pre/post-DPF "
            "temp sensors removed with filter.",
            universal=False),

    # --- SCR / AdBlue diagnostics ---
    FRParam("CDSCR", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose SCR",
            "SCR system diagnostic master enable. Disable suppresses all "
            "AdBlue/urea faults: P20EE, P20E8, P2201 (NOx sensor), "
            "P11A3 (urea quality).",
            universal=False,
            notes="Master SCR fault gate. Required for AdBlue delete."),
    FRParam("CDSCRDS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose SCR Dosierung",
            "SCR dosing system diagnostic — urea injector and pump faults.",
            universal=False),
    FRParam("CDSCRNOX", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose SCR NOx Sensor",
            "Downstream NOx sensor diagnostic (P2201, P2200). Disable if "
            "sensor unplugged after SCR removal.",
            universal=False),
    FRParam("CDSCRNS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose SCR Niveau Sensor",
            "AdBlue tank level sensor diagnostic (P204F — tank level low).",
            universal=False),
    FRParam("CDSCRTQ", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose SCR Tanqualität",
            "AdBlue fluid quality diagnostic (P11A3 — urea concentration).",
            universal=False),

    # --- NOx sensor (standalone, pre-SCR) ---
    FRParam("CDNOX", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose NOx Sensor",
            "Upstream NOx sensor diagnostic. Used on EDC17 without full SCR "
            "for NOx monitoring only (P2200 — NOx sensor circuit).",
            universal=False),
    FRParam("CDNOXH", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose NOx Sensor Heizung",
            "NOx sensor heater diagnostic. Disable with CDNOX if sensor removed.",
            universal=False),

    # --- EGR diesel-specific ---
    FRParam("CDAGRD", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Diesel",
            "EGR diagnostic for diesel-specific monitor paths.",
            universal=False),
    FRParam("CDAGRLP", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Low Pressure",
            "Low-pressure EGR diagnostic (EA288 twin-EGR, P0401 LP circuit).",
            universal=False),
]

# =============================================================================
# Lookup functions
# =============================================================================

_ALL_PARAMS = {p.name: p for p in
               CORE_MAPS + CORE_CURVES + CORE_CODEWORDS + AOUV_PARAMS
               + CORE_DIAGNOSTICS + DIESEL_CODEWORDS + DIESEL_DIAGNOSTICS}


def get_param(name: str) -> FRParam | None:
    """Look up a Funktionsrahmen parameter by name."""
    return _ALL_PARAMS.get(name)


def get_params_by_category(cat: TuningCategory) -> list[FRParam]:
    """Get all parameters in a tuning category."""
    return [p for p in _ALL_PARAMS.values() if p.category == cat]


def get_all_maps() -> list[FRParam]:
    """Get all KF (2D map) parameters."""
    return [p for p in _ALL_PARAMS.values() if p.param_type == ParamType.KF]


def get_all_codewords() -> list[FRParam]:
    """Get all CW + CD parameters."""
    return [p for p in _ALL_PARAMS.values()
            if p.param_type in (ParamType.CW, ParamType.CD)]


def get_universal_params() -> list[FRParam]:
    """Get parameters confirmed across multiple MED17 variants."""
    return [p for p in _ALL_PARAMS.values() if p.universal]


def identify_map_candidate(name: str, value_min: float, value_max: float,
                           size_bytes: int) -> FRParam | None:
    """
    Try to identify a scanner-discovered map by matching its characteristics
    against the FR database.

    Uses value range, scanner type, AND confirmed map dimensions to narrow
    the match. A map of exactly 384B matching the ignition value range will
    be identified as KFZW/KFZWOP (12×16), not mismatched to a torque map.
    """
    candidates = []

    for param in CORE_MAPS:
        if param.value_max == 0:
            continue

        score = 0.0

        # Dimension match (strongest signal)
        if param.rows > 0 and param.cols > 0:
            expected_bytes = param.rows * param.cols * param.elem_size
            if size_bytes == expected_bytes:
                score += 1.0  # Exact dimension match
            elif abs(size_bytes - expected_bytes) <= 4:
                score += 0.5  # Close (padding)
        
        # Check from CONFIRMED_DIMENSIONS too
        if param.name in CONFIRMED_DIMENSIONS:
            r, c = CONFIRMED_DIMENSIONS[param.name]
            expected = r * c * param.elem_size
            if size_bytes == expected:
                score += 1.0

        # Value range match
        phys_min = value_min * param.scale + param.offset
        phys_max = value_max * param.scale + param.offset
        if phys_max < param.value_min * 0.3 or phys_min > param.value_max * 3:
            continue
        range_span = param.value_max - param.value_min
        if range_span > 0:
            overlap = min(phys_max, param.value_max) - max(phys_min, param.value_min)
            score += max(0, overlap / range_span) * 0.5

        # Scanner type bonus — strong signal, should dominate over weak dim matches
        type_bonus = 0
        if name == "SPEED_LIMITER" and param.category == TuningCategory.SPEED_LIMIT:
            type_bonus = 2.0
        elif name == "TORQUE_MAP" and param.category == TuningCategory.TORQUE:
            type_bonus = 1.5
        elif name == "BOOST_MAP" and param.category == TuningCategory.BOOST:
            type_bonus = 1.5
        elif name == "LAMBDA_TABLE" and param.category == TuningCategory.LAMBDA:
            type_bonus = 1.5
        elif name == "REV_LIMITER" and param.category == TuningCategory.REV_LIMIT:
            type_bonus = 2.0
        elif name == "IGNITION_MAP" and param.category == TuningCategory.IGNITION:
            type_bonus = 1.5
            type_bonus = 0.5
        score += type_bonus

        if score > 0.3:
            candidates.append((score, param))

    candidates.sort(key=lambda x: -x[0])
    return candidates[0][1] if candidates else None


def describe_param(name: str) -> str:
    """Get a human-readable description of a parameter."""
    param = get_param(name)
    if not param:
        return f"Unknown parameter: {name}"

    parts = [f"{param.name} — {param.english}"]
    if param.german != param.english:
        parts.append(f"  DE: {param.german}")
    if param.unit:
        parts.append(f"  Unit: {param.unit}")
    if param.value_max > 0:
        parts.append(f"  Range: {param.value_min}–{param.value_max} {param.unit}")
    if param.notes:
        parts.append(f"  Note: {param.notes}")
    if param.universal:
        parts.append("  [UNIVERSAL — confirmed across MED17 variants]")
    return "\n".join(parts)
