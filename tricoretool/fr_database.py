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
CONFIRMED_DIMENSIONS = {
    # Ignition — all 12×16 = 384B
    'KFZW': (12, 16), 'KFZW2': (12, 16), 'KFZWOP': (12, 16),
    'KFZWOP2': (12, 16), 'KFZWMN': (12, 16), 'KFZWMNGS': (12, 16),
    'KFZWLB1': (12, 16), 'KFZWLB2': (12, 16),
    'KFZWOPL': (12, 16), 'KFZWOPL2': (12, 16),
    # Torque — 8×7 = 112B (confirmed from binary)
    'KFMIOP': (8, 7), 'KFMIRL': (8, 7), 'KFMIRLS': (8, 7),
    # Boost — various
    'KFDLUR': (8, 8), 'KFDLUR1': (8, 8), 'KFDLUR2': (8, 8),
    'KFLDRAPP': (5, 13),
    # Lambda
    'KFLAMKR': (6, 6),
    # Rail pressure — 8×16
    'KFPRSOL': (8, 16), 'KFPRSOLHKS': (8, 16), 'KFPRSOLHMM': (8, 16),
    'KFPRSOLHOM': (8, 16), 'KFPRSOLKH': (8, 16), 'KFPRSOLOFF': (8, 16),
    # VVT — 12×16 main, 5×5 small
    'KFNWKHE': (12, 16), 'KFNWKHKE': (12, 16), 'KFNWKRE': (12, 16),
    'KFNWSE': (12, 16), 'KFNWWLE': (12, 16),
    'KFNWKHLLE': (5, 5), 'KFNWLLE': (5, 5),
    # Timing corrections
    'KFTVSA': (5, 8), 'KFTVSAKAT': (4, 8), 'KFTVSAVG': (5, 8),
    # Air charge
    'KFLUAR': (8, 8), 'KFLUAR1': (8, 8), 'KFLUAR2': (8, 8),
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
    FRParam("KFTVSA", ParamType.KF, TuningCategory.IGNITION,
            "Kennfeld Timing Verstellung Saugrohr",
            "Ignition timing correction for intake manifold conditions",
            unit="°KW", value_min=-20, value_max=20, scale=0.75,
            universal=True),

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
]

# =============================================================================
# Codewords — configuration switches for feature enable/disable
# =============================================================================

CORE_CODEWORDS = [
    FRParam("CWBGRLP", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Relative Luftfüllung Priorisierung",
            "Air fill calculation priority selector",
            universal=True,
            notes="Selects which air fill model to prioritize. "
                  "Relevant for MAF-delete / speed-density conversion."),
    FRParam("CWLDRPLS", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck PLS",
            "Boost control PID enable/config",
            notes="Configures the boost control PID loop behavior."),
    FRParam("CWLDRPID", ParamType.CW, TuningCategory.BOOST,
            "Codewort Ladedruck PID",
            "Boost PID controller tuning selector",
            notes="Selects PID gains for boost control."),
    FRParam("CWBGLWM", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Ladungswechselmodell",
            "Charge cycle model selector",
            universal=True,
            notes="Selects the gas exchange model variant."),
    FRParam("CWBGMSHMDK", ParamType.CW, TuningCategory.TORQUE,
            "Codewort Berechnete Größe Massenstrom HFM/DK",
            "Mass flow calculation method (MAF vs throttle model)",
            universal=True,
            notes="Key for MAF-delete: switches mass flow calc from "
                  "HFM (hot film MAF) to DK (throttle model)."),
    FRParam("CWVPSKO", ParamType.CW, TuningCategory.SPEED_LIMIT,
            "Codewort Geschwindigkeitsbegrenzung Koordination",
            "Speed limiter coordination codeword",
            universal=True),
    FRParam("CWWDKSOM", ParamType.CW, TuningCategory.THROTTLE,
            "Codewort Drosselklappe Sondermaßnahmen",
            "Throttle special measures codeword",
            universal=True),
    FRParam("CWNLKO", ParamType.CW, TuningCategory.IDLE,
            "Codewort Leerlaufregler Koordination",
            "Idle speed controller coordination",
            universal=True),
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
    FRParam("CDTKS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Tankentlüftung",
            "EVAP system diagnosis enable"),
    FRParam("CDAGRE", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Elektrisch",
            "EGR electrical diagnosis enable"),
    FRParam("CDAGRS", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose AGR Stellglied",
            "EGR actuator diagnosis enable"),
    FRParam("CDALLR", ParamType.CD, TuningCategory.EMISSIONS,
            "Codewort Diagnose Alle Regler",
            "All controller diagnostics enable"),
]


# =============================================================================
# Lookup functions
# =============================================================================

_ALL_PARAMS = {p.name: p for p in
               CORE_MAPS + CORE_CODEWORDS + AOUV_PARAMS + CORE_DIAGNOSTICS}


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

        # Scanner type bonus
        type_bonus = 0
        if name == "SPEED_LIMITER" and param.category == TuningCategory.SPEED_LIMIT:
            type_bonus = 0.5
        elif name == "TORQUE_MAP" and param.category == TuningCategory.TORQUE:
            type_bonus = 0.5
        elif name == "BOOST_MAP" and param.category == TuningCategory.BOOST:
            type_bonus = 0.5
        elif name == "LAMBDA_TABLE" and param.category == TuningCategory.LAMBDA:
            type_bonus = 0.5
        elif name == "REV_LIMITER" and param.category == TuningCategory.REV_LIMIT:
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
