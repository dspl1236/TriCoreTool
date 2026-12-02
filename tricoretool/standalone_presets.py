"""
Standalone ECU patch presets for Bosch MED17/ME17 TriCore ECUs.

These presets transform a factory ECU into a user-controllable standalone
by providing named patch groups for common motorsport modifications:
  - VVT disable (fixed cam gears)
  - Torque model unlimit (remove power caps)
  - Boost control unlimit (big turbo builds)
  - Full emissions delete (race builds)
  - Speed limiter removal
  - Oil pressure force-high (turbo bearing protection)

Each preset references parameters from fr_database.py by their Bosch
Funktionsrahmen names, ensuring correct identification across ECU variants.

WARNING: These modifications are intended for motorsport and off-road
use only. Modifying emissions equipment is illegal for road use in most
jurisdictions. Know your local laws.
"""

from dataclasses import dataclass, field
from enum import Enum


class PresetAction(Enum):
    """What the preset does to the referenced parameters."""
    ZERO = "zero"              # Set all map values to 0
    RAISE = "raise"            # Raise map values (user specifies target)
    DISABLE_CW = "disable_cw"  # Set codeword to 0 (feature off)
    DISABLE_CD = "disable_cd"  # Set diagnostic code to 0 (DTC off)
    SET_SCALAR = "set_scalar"  # Set a scalar to a specific value
    COPY = "copy"              # Copy one map's values to another


@dataclass
class PresetParam:
    """A single parameter reference within a preset."""
    name: str           # FR parameter name (e.g. "KFNWKHE")
    action: PresetAction
    target_value: int | float | None = None  # For SET_SCALAR
    source_name: str = ""   # For COPY action — copy from this param
    notes: str = ""


@dataclass
class StandalonePreset:
    """A named group of patches for a specific modification."""
    key: str            # Internal key (e.g. "vvt_disable")
    name: str           # Display name
    description: str    # What it does and when to use it
    category: str       # "cam", "torque", "boost", "emissions", "speed", "oil"
    params: list[PresetParam] = field(default_factory=list)
    warning: str = ""   # Safety/legal warning
    requires: list[str] = field(default_factory=list)  # Prerequisite presets


# =============================================================================
# Preset definitions
# =============================================================================

PRESETS: dict[str, StandalonePreset] = {}


def _register(preset: StandalonePreset):
    PRESETS[preset.key] = preset
    return preset


# --- VVT Disable ---
_register(StandalonePreset(
    key="vvt_disable",
    name="VVT Disable (Fixed Cam Gears)",
    description=(
        "Zero all VVT target maps and disable VVT control and diagnostics. "
        "Use when running solid cam gears, deleting the VVT system, "
        "or locking cam timing for high-RPM builds. "
        "The ECU will command 0° cam advance at all operating points."
    ),
    category="cam",
    warning=(
        "Disabling VVT removes the ECU's ability to control cam timing. "
        "Engine may idle rough and have reduced low-RPM torque. "
        "Ensure mechanical cam timing is set correctly before flashing."
    ),
    params=[
        # Zero all VVT target maps (main + variants)
        PresetParam("KFNWKHE", PresetAction.ZERO,
                    notes="Intake cam — catalyst heating (main)"),
        PresetParam("KFNWKHKE", PresetAction.ZERO,
                    notes="Intake cam — cold cat heating"),
        PresetParam("KFNWKRE", PresetAction.ZERO,
                    notes="Intake cam — knock regulation"),
        PresetParam("KFNWSE", PresetAction.ZERO,
                    notes="Intake cam — main operating map"),
        PresetParam("KFNWWLE", PresetAction.ZERO,
                    notes="Intake cam — warmup"),
        PresetParam("KFNWKHLLE", PresetAction.ZERO,
                    notes="Intake cam — cat heating at idle"),
        PresetParam("KFNWLLE", PresetAction.ZERO,
                    notes="Intake cam — idle"),
        # Bank-specific variants
        PresetParam("KFNWKHE1", PresetAction.ZERO, notes="Cat heating variant 1"),
        PresetParam("KFNWKHE2", PresetAction.ZERO, notes="Cat heating variant 2"),
        PresetParam("KFNWKHKE1", PresetAction.ZERO, notes="Cold cat heating variant 1"),
        PresetParam("KFNWKHKE2", PresetAction.ZERO, notes="Cold cat heating variant 2"),
        PresetParam("KFNWKRE1", PresetAction.ZERO, notes="Knock regulation variant 1"),
        PresetParam("KFNWKRE2", PresetAction.ZERO, notes="Knock regulation variant 2"),
        PresetParam("KFNWSE1", PresetAction.ZERO, notes="Main cam spread variant 1"),
        PresetParam("KFNWSE2", PresetAction.ZERO, notes="Main cam spread variant 2"),
        PresetParam("KFNWWLE1", PresetAction.ZERO, notes="Warmup variant 1"),
        PresetParam("KFNWWLE2", PresetAction.ZERO, notes="Warmup variant 2"),
        # Disable VVT control codewords
        PresetParam("CWNWEVDA", PresetAction.DISABLE_CW,
                    notes="Disable variable valve timing control"),
        PresetParam("CWNWEVO", PresetAction.DISABLE_CW,
                    notes="Disable fully variable cam mode"),
        # Disable VVT diagnostics
        PresetParam("CDNWS", PresetAction.DISABLE_CD,
                    notes="Cam position sensor diagnosis"),
        PresetParam("CDCNWSE", PresetAction.DISABLE_CD,
                    notes="Cam actuator electrical diagnosis"),
        PresetParam("CDCANWSE", PresetAction.DISABLE_CD,
                    notes="Cam timing response diagnosis"),
    ],
))


# --- Torque Model Unlimit ---
_register(StandalonePreset(
    key="torque_unlimit",
    name="Torque Model Unlimit",
    description=(
        "Raise torque request and safety monitoring limits. Required for any "
        "significant power increase — without this, the ECU will intervene "
        "and cut power when actual torque exceeds the model's expectations. "
        "KFMIRLS (safety copy) must always match or exceed KFMIOP."
    ),
    category="torque",
    warning=(
        "Raising torque limits removes a layer of powertrain protection. "
        "Ensure drivetrain components can handle the increased torque."
    ),
    params=[
        PresetParam("KFMIOP", PresetAction.RAISE,
                    notes="Torque at optimal ignition — THE power map"),
        PresetParam("KFMIRL", PresetAction.RAISE,
                    notes="Torque model — load-based limit"),
        PresetParam("KFMIRLS", PresetAction.COPY, source_name="KFMIOP",
                    notes="Safety copy — MUST match KFMIOP to prevent intervention"),
    ],
))


# --- Boost Control Unlimit ---
_register(StandalonePreset(
    key="boost_unlimit",
    name="Boost Limit Raise",
    description=(
        "Raise boost request and limit maps for upgraded turbo or higher boost. "
        "Adjusts the PID-controlled boost target, raises all boost ceiling maps, "
        "and disables boost plausibility checking that would trigger limp mode."
    ),
    category="boost",
    warning=(
        "Running higher boost requires supporting modifications: "
        "upgraded fuel system, intercooler, and engine internals. "
        "Monitor knock closely when raising boost."
    ),
    requires=["torque_unlimit"],
    params=[
        PresetParam("KFLDRAPP", PresetAction.RAISE,
                    notes="Boost request map — primary boost target"),
        PresetParam("KFPSMXHOS", PresetAction.RAISE,
                    notes="Max manifold pressure — homogeneous"),
        PresetParam("KFPSMXSCH", PresetAction.RAISE,
                    notes="Max manifold pressure — stratified"),
        PresetParam("KFPSMXRKAP", PresetAction.RAISE,
                    notes="Max manifold pressure — fuel quality dependent"),
        # Boost limit maps (KFLBK family)
        PresetParam("KFLBKHKSS", PresetAction.RAISE,
                    notes="Boost limit — knock protection stratified"),
        PresetParam("KFLBKHMMS", PresetAction.RAISE,
                    notes="Boost limit — lean homogeneous"),
        PresetParam("KFLBKHOKHS", PresetAction.RAISE,
                    notes="Boost limit — homogeneous knock protection"),
        PresetParam("KFLBKHOMS", PresetAction.RAISE,
                    notes="Boost limit — homogeneous lean operation"),
        # Boost plausibility
        PresetParam("CWPSLDE", PresetAction.DISABLE_CW,
                    notes="Boost plausibility check — prevents limp mode"),
        PresetParam("CWPSLDE2", PresetAction.DISABLE_CW,
                    notes="Boost plausibility check — variant 2"),
        # Boost deviation diagnostic
        PresetParam("CDCLDR", PresetAction.DISABLE_CD,
                    notes="Over/underboost detection — prevents DTC"),
    ],
))


# --- Full Emissions Delete ---
_register(StandalonePreset(
    key="emissions_race",
    name="Race Build — Full Emissions Delete",
    description=(
        "Disable all emissions-related diagnostic monitoring. "
        "For dedicated race vehicles with decat exhaust, deleted SAI/EGR, "
        "and removed O2 sensors. No emissions DTCs will be stored."
    ),
    category="emissions",
    warning=(
        "ILLEGAL FOR ROAD USE in most jurisdictions. "
        "Removing emissions equipment violates EPA/CARB/EU regulations. "
        "For off-road and competition use only."
    ),
    params=[
        # Catalyst monitoring
        PresetParam("CDKAT", PresetAction.DISABLE_CD, notes="Catalyst efficiency"),
        PresetParam("CDKATF", PresetAction.DISABLE_CD, notes="Catalyst fine monitoring"),
        PresetParam("CDKATSP", PresetAction.DISABLE_CD, notes="Catalyst storage capacity"),
        # Lambda / O2 sensors
        PresetParam("CDLSH", PresetAction.DISABLE_CD, notes="Post-cat O2 sensor"),
        PresetParam("CDLSV", PresetAction.DISABLE_CD, notes="Pre-cat O2 sensor"),
        PresetParam("CDLSVE", PresetAction.DISABLE_CD, notes="Pre-cat O2 electrical"),
        PresetParam("CDLSHV", PresetAction.DISABLE_CD, notes="Post-cat O2 pre-check"),
        PresetParam("CDDYLSH", PresetAction.DISABLE_CD, notes="Post-cat O2 dynamic response"),
        # O2 heaters
        PresetParam("CDHSH", PresetAction.DISABLE_CD, notes="Post-cat O2 heater"),
        PresetParam("CDHSHE", PresetAction.DISABLE_CD, notes="Post-cat O2 heater electrical"),
        PresetParam("CDHSV", PresetAction.DISABLE_CD, notes="Pre-cat O2 heater"),
        # EGR
        PresetParam("CDAGR", PresetAction.DISABLE_CD, notes="EGR valve flow"),
        PresetParam("CDAGRE", PresetAction.DISABLE_CD, notes="EGR valve electrical"),
        PresetParam("CDAGRS", PresetAction.DISABLE_CD, notes="EGR actuator"),
        PresetParam("CDAGRL", PresetAction.DISABLE_CD, notes="EGR leak check"),
        PresetParam("CDAGRV", PresetAction.DISABLE_CD, notes="EGR pre-check"),
        # Secondary air
        PresetParam("CDSAI", PresetAction.DISABLE_CD, notes="SAI system"),
        PresetParam("CDSLS", PresetAction.DISABLE_CD, notes="SAI flow"),
        PresetParam("CDSLSE", PresetAction.DISABLE_CD, notes="SAI electrical"),
        # EVAP
        PresetParam("CDTANKL", PresetAction.DISABLE_CD, notes="EVAP tank leak"),
        PresetParam("CDTES", PresetAction.DISABLE_CD, notes="EVAP purge system"),
        PresetParam("CDDMTL", PresetAction.DISABLE_CD, notes="EVAP leak-detection pump"),
        # Exhaust temp
        PresetParam("CDATR", PresetAction.DISABLE_CD, notes="Exhaust temp rationality"),
        PresetParam("CDATS", PresetAction.DISABLE_CD, notes="Exhaust temp sensor"),
        # Boost
        PresetParam("CDCLDR", PresetAction.DISABLE_CD, notes="Boost deviation"),
        PresetParam("CDLBK", PresetAction.DISABLE_CD, notes="Boost pressure sensor"),
    ],
))


# --- Speed Limiter Remove ---
_register(StandalonePreset(
    key="speed_remove",
    name="Speed Limiter Remove",
    description=(
        "Remove electronic speed limitation by setting the speed limiter "
        "scalar to maximum (655.35 km/h). The ECU will no longer cut "
        "fuel or spark at the stock speed limit."
    ),
    category="speed",
    warning="Ensure tires, brakes, and suspension are rated for intended speeds.",
    params=[
        PresetParam("speed_limiter", PresetAction.SET_SCALAR,
                    target_value=65535,
                    notes="uint16 at 0.01 km/h scale → 655.35 km/h"),
    ],
))


# --- Oil Pressure Force High ---
_register(StandalonePreset(
    key="oil_pressure_high",
    name="Force High Oil Pressure (AOUV)",
    description=(
        "Force the variable oil pump to always run in high-pressure mode. "
        "Provides ~3.5 bar oil pressure at all times instead of switching "
        "between 1.8 bar (low) and 3.5 bar (high) based on RPM/torque. "
        "Recommended for turbo builds with increased bearing loads."
    ),
    category="oil",
    params=[
        PresetParam("POELNMOT", PresetAction.SET_SCALAR,
                    target_value=0,
                    notes="RPM threshold → 0 = always high pressure"),
        PresetParam("POELMILSOL", PresetAction.SET_SCALAR,
                    target_value=0,
                    notes="Torque threshold → 0 = always high pressure"),
    ],
))


# --- Lambda Safety Setup ---
_register(StandalonePreset(
    key="lambda_wot",
    name="WOT Lambda Target (Fuel Safety)",
    description=(
        "Configure wide-open-throttle lambda enrichment target. "
        "The KFLAMKR map controls how rich the engine runs at WOT. "
        "Stock is typically λ 0.82-0.85 (AFR 12.0-12.5). "
        "E85 builds can run leaner WOT (λ 0.85-0.90)."
    ),
    category="fuel",
    warning=(
        "Running too lean at WOT will cause detonation and engine damage. "
        "Always verify AFR with a wideband O2 sensor after changes."
    ),
    params=[
        PresetParam("KFLAMKR", PresetAction.RAISE,
                    notes="WOT enrichment map — 128=stoich, <128=rich"),
        PresetParam("KFLSLIM", PresetAction.RAISE,
                    notes="Lambda safety limit — hard lean limit"),
    ],
))


# --- Knock Sensitivity Adjust ---
_register(StandalonePreset(
    key="knock_sensitivity",
    name="Knock Sensitivity Adjust",
    description=(
        "Adjust knock detection thresholds for different fuel grades. "
        "Higher-octane or E85 fuel allows less aggressive knock detection. "
        "KFKE0-KFKE3 set the per-cylinder evaluation thresholds."
    ),
    category="knock",
    warning=(
        "Reducing knock sensitivity on pump gas WILL cause engine damage. "
        "Only adjust for verified high-octane or ethanol fuel."
    ),
    params=[
        PresetParam("KFKE0", PresetAction.RAISE,
                    notes="Knock evaluation threshold — level 0"),
        PresetParam("KFKE1", PresetAction.RAISE,
                    notes="Knock evaluation threshold — level 1"),
        PresetParam("KFKE2", PresetAction.RAISE,
                    notes="Knock evaluation threshold — level 2"),
        PresetParam("KFKE3", PresetAction.RAISE,
                    notes="Knock evaluation threshold — level 3"),
        PresetParam("KFTKRVFN", PresetAction.RAISE,
                    notes="Knock retard recovery time — how fast timing returns"),
    ],
))


# =============================================================================
# Emissions delete presets (DAMOS-based)
# =============================================================================

_register(StandalonePreset(
    key="emissions_decat",
    name="Catalyst Delete (Decat)",
    description=(
        "Disable catalyst efficiency monitoring. For decat exhaust, "
        "headers, test pipes. Prevents P0420/P0430 catalyst codes."
    ),
    category="emissions",
    warning="Illegal for road use. Motorsport / off-road only.",
    params=[
        PresetParam("CDKAT", PresetAction.DISABLE_CD,
                    notes="Catalyst monitoring — main"),
        PresetParam("CDKATF", PresetAction.DISABLE_CD,
                    notes="Catalyst efficiency — fine"),
        PresetParam("CDKATSP", PresetAction.DISABLE_CD,
                    notes="Catalyst space velocity"),
        PresetParam("CDMKATS", PresetAction.DISABLE_CD,
                    notes="Catalyst monitoring system"),
    ],
))

_register(StandalonePreset(
    key="emissions_o2",
    name="O2 Sensor Delete",
    description=(
        "Disable all lambda/O2 sensor diagnostic monitoring. "
        "For deleted secondary O2 sensors, wideband conversions, "
        "or removed catalytic converters."
    ),
    category="emissions",
    warning="Illegal for road use. Motorsport / off-road only.",
    params=[
        PresetParam("CDLSF", PresetAction.DISABLE_CD,
                    notes="Lambda sensor — front"),
        PresetParam("CDLSH", PresetAction.DISABLE_CD,
                    notes="Lambda sensor — heating"),
        PresetParam("CDLSV", PresetAction.DISABLE_CD,
                    notes="Lambda sensor — upstream"),
        PresetParam("CDLSVE", PresetAction.DISABLE_CD,
                    notes="Lambda sensor — voltage error"),
        PresetParam("CDLSVST", PresetAction.DISABLE_CD,
                    notes="Lambda sensor — status"),
        PresetParam("CDLSVV", PresetAction.DISABLE_CD,
                    notes="Lambda sensor — voltage variance"),
        PresetParam("CDHSF", PresetAction.DISABLE_CD,
                    notes="Heated sensor — front"),
        PresetParam("CDHSFE", PresetAction.DISABLE_CD,
                    notes="Heated sensor — front error"),
        PresetParam("CDHSH", PresetAction.DISABLE_CD,
                    notes="Heated sensor — heating"),
        PresetParam("CDHSHE", PresetAction.DISABLE_CD,
                    notes="Heated sensor — heating error"),
        PresetParam("CDHSV", PresetAction.DISABLE_CD,
                    notes="Heated sensor — voltage"),
        PresetParam("CDHSVSA", PresetAction.DISABLE_CD,
                    notes="Heated sensor — voltage SA"),
        PresetParam("CDHELSU", PresetAction.DISABLE_CD,
                    notes="Heater element — LSU"),
        PresetParam("CDHRLSU", PresetAction.DISABLE_CD,
                    notes="Heater relay — LSU"),
        PresetParam("CDHRLSUE", PresetAction.DISABLE_CD,
                    notes="Heater relay — LSU error"),
        PresetParam("CDICLSU", PresetAction.DISABLE_CD,
                    notes="Internal calibration — LSU"),
        PresetParam("CDNOLSU", PresetAction.DISABLE_CD,
                    notes="Nominal — LSU"),
        PresetParam("CDPLLSU", PresetAction.DISABLE_CD,
                    notes="Plausibility — LSU"),
        PresetParam("CDRHLSH", PresetAction.DISABLE_CD,
                    notes="Relay heater — LSH"),
        PresetParam("CDSALSU", PresetAction.DISABLE_CD,
                    notes="Signal adaptation — LSU"),
        PresetParam("CDULSU", PresetAction.DISABLE_CD,
                    notes="Universal — LSU"),
        PresetParam("CDDYLSF", PresetAction.DISABLE_CD,
                    notes="Dynamic — LSF"),
        PresetParam("CDDYLSH", PresetAction.DISABLE_CD,
                    notes="Dynamic — LSH"),
        PresetParam("CDDYLSU", PresetAction.DISABLE_CD,
                    notes="Dynamic — LSU"),
    ],
))

_register(StandalonePreset(
    key="emissions_egr",
    name="EGR Delete",
    description=(
        "Disable EGR valve monitoring and adaptation. "
        "For deleted or blocked EGR systems."
    ),
    category="emissions",
    warning="Illegal for road use. Motorsport / off-road only.",
    params=[
        PresetParam("CDAGR", PresetAction.DISABLE_CD,
                    notes="EGR — main diagnostic"),
        PresetParam("CDAGRE", PresetAction.DISABLE_CD,
                    notes="EGR — electric valve"),
        PresetParam("CDAGRL", PresetAction.DISABLE_CD,
                    notes="EGR — leak detection"),
        PresetParam("CDAGRS", PresetAction.DISABLE_CD,
                    notes="EGR — stuck valve"),
        PresetParam("CDAGRV", PresetAction.DISABLE_CD,
                    notes="EGR — valve position"),
        PresetParam("CWAGR", PresetAction.DISABLE_CW,
                    notes="EGR — enable codeword"),
        PresetParam("CWAGREO", PresetAction.DISABLE_CW,
                    notes="EGR — electric enable"),
    ],
))

_register(StandalonePreset(
    key="emissions_evap",
    name="EVAP Delete",
    description=(
        "Disable evaporative emissions / tank leak monitoring. "
        "For deleted charcoal canister or non-stock fuel system."
    ),
    category="emissions",
    warning="Illegal for road use. Motorsport / off-road only.",
    params=[
        PresetParam("CDTANKL", PresetAction.DISABLE_CD,
                    notes="Tank leak detection"),
        PresetParam("CDTES", PresetAction.DISABLE_CD,
                    notes="Purge system diagnosis"),
        PresetParam("CDDMTL", PresetAction.DISABLE_CD,
                    notes="Leak-detection pump diagnosis"),
    ],
))

_register(StandalonePreset(
    key="emissions_full",
    name="Full Emissions Delete",
    description=(
        "Disable ALL emissions monitoring: catalyst, O2/lambda, EGR, "
        "EVAP. For race builds, engine swaps, standalone conversions. "
        "Suppresses all emissions-related CEL codes."
    ),
    category="emissions",
    warning="Illegal for road use. Motorsport / off-road only.",
    params=[
        # Catalyst
        PresetParam("CDKAT", PresetAction.DISABLE_CD, notes="Catalyst"),
        PresetParam("CDKATF", PresetAction.DISABLE_CD, notes="Cat efficiency"),
        PresetParam("CDKATSP", PresetAction.DISABLE_CD, notes="Cat space velocity"),
        PresetParam("CDMKATS", PresetAction.DISABLE_CD, notes="Cat monitor system"),
        # O2 sensors
        PresetParam("CDLSF", PresetAction.DISABLE_CD, notes="Lambda front"),
        PresetParam("CDLSH", PresetAction.DISABLE_CD, notes="Lambda heating"),
        PresetParam("CDLSV", PresetAction.DISABLE_CD, notes="Lambda upstream"),
        PresetParam("CDLSVE", PresetAction.DISABLE_CD, notes="Lambda voltage"),
        PresetParam("CDLSVST", PresetAction.DISABLE_CD, notes="Lambda status"),
        PresetParam("CDLSVV", PresetAction.DISABLE_CD, notes="Lambda variance"),
        PresetParam("CDHSF", PresetAction.DISABLE_CD, notes="Heated sensor front"),
        PresetParam("CDHSH", PresetAction.DISABLE_CD, notes="Heated sensor heat"),
        PresetParam("CDHSV", PresetAction.DISABLE_CD, notes="Heated sensor voltage"),
        PresetParam("CDHELSU", PresetAction.DISABLE_CD, notes="Heater element"),
        PresetParam("CDHRLSU", PresetAction.DISABLE_CD, notes="Heater relay"),
        PresetParam("CDICLSU", PresetAction.DISABLE_CD, notes="Internal cal LSU"),
        PresetParam("CDNOLSU", PresetAction.DISABLE_CD, notes="Nominal LSU"),
        PresetParam("CDULSU", PresetAction.DISABLE_CD, notes="Universal LSU"),
        # EGR
        PresetParam("CDAGR", PresetAction.DISABLE_CD, notes="EGR main"),
        PresetParam("CDAGRE", PresetAction.DISABLE_CD, notes="EGR electric"),
        PresetParam("CDAGRV", PresetAction.DISABLE_CD, notes="EGR valve"),
        PresetParam("CWAGR", PresetAction.DISABLE_CW, notes="EGR codeword"),
        # EVAP
        PresetParam("CDTANKL", PresetAction.DISABLE_CD, notes="Tank leak"),
    ],
))

_register(StandalonePreset(
    key="boost_plausibility",
    name="Boost Plausibility Disable",
    description=(
        "Disable boost pressure plausibility checking. Required for "
        "big turbo builds where actual boost exceeds the ECU's expected "
        "range. Without this, ECU cuts power on overboost."
    ),
    category="boost",
    warning="Only for builds with verified fuel system support for higher boost.",
    params=[
        PresetParam("CWPSLDE", PresetAction.DISABLE_CW,
                    notes="Boost plausibility enable — main switch"),
        PresetParam("CWPSLDPE", PresetAction.DISABLE_CW,
                    notes="Boost plausibility enable — extended"),
        PresetParam("CWPSLBKE", PresetAction.DISABLE_CW,
                    notes="Boost plausibility — boost control enable"),
    ],
))


# =============================================================================
# EDC17 Diesel (TDI) presets — DPF / SCR / AdBlue delete
# Target families: 03L (EA189 EDC17C46/C54), 04L (EA288 EDC17C64)
# =============================================================================

_register(StandalonePreset(
    key="tdi_dpf_delete",
    name="TDI DPF Delete (EDC17)",
    description=(
        "Disable Diesel Particulate Filter monitoring, regeneration requests "
        "and differential-pressure diagnostics. For physically removed or "
        "bypassed DPF systems. Suppresses P242F, P2002, P2003, P2453, "
        "P2458, P2459 and related limp-mode triggers."
    ),
    category="emissions",
    warning="Illegal for road use. Off-road / motorsport / stationary only. "
            "EDC17 families: 03L (EA189), 04L (EA288).",
    params=[
        # Master switches
        PresetParam("CWRZF", PresetAction.DISABLE_CW,
                    notes="DPF system master — disables all regen scheduling"),
        PresetParam("CWRZFRE", PresetAction.DISABLE_CW,
                    notes="DPF regen enable — stops post-injection for regen"),
        PresetParam("CWRZFDS", PresetAction.DISABLE_CW,
                    notes="Diff-pressure sensor monitoring enable"),
        # Diagnostics
        PresetParam("CDRZF", PresetAction.DISABLE_CD,
                    notes="DPF diagnostic master — P242F / P2002 / P2003"),
        PresetParam("CDRZFD", PresetAction.DISABLE_CD,
                    notes="Diff-pressure sensor diag — P2453 / P2454"),
        PresetParam("CDRZFRE", PresetAction.DISABLE_CD,
                    notes="Regen diagnostic — P2458 / P2459"),
        PresetParam("CDRZFTS", PresetAction.DISABLE_CD,
                    notes="DPF temp sensor diag — remove if sensors unplugged"),
    ],
))

_register(StandalonePreset(
    key="tdi_adblue_delete",
    name="TDI AdBlue / SCR Delete (EDC17)",
    description=(
        "Disable SCR (Selective Catalytic Reduction) system, AdBlue dosing "
        "control and NOx sensor monitoring. For physically removed SCR "
        "catalyst and AdBlue systems. Suppresses P20EE, P20E8, P2201, "
        "P2200, P11A3, P204F and torque-reduction counter-measures."
    ),
    category="emissions",
    warning="Illegal for road use. Off-road / motorsport / stationary only. "
            "Primarily targets EA288 (04L EDC17C64) which has full SCR. "
            "EA189 (03L EDC17C46) has LNT only — use tdi_nox_cat_delete instead.",
    params=[
        # SCR system master
        PresetParam("CWSCR", PresetAction.DISABLE_CW,
                    notes="SCR system master — disables urea injection control"),
        PresetParam("CWSCRDS", PresetAction.DISABLE_CW,
                    notes="SCR dosing enable"),
        PresetParam("CWSCRNOX", PresetAction.DISABLE_CW,
                    notes="SCR NOx sensor enable"),
        # Diagnostics
        PresetParam("CDSCR", PresetAction.DISABLE_CD,
                    notes="SCR diagnostic master — P20EE / P20E8"),
        PresetParam("CDSCRDS", PresetAction.DISABLE_CD,
                    notes="Dosing system diag — injector / pump faults"),
        PresetParam("CDSCRNOX", PresetAction.DISABLE_CD,
                    notes="Downstream NOx sensor — P2201"),
        PresetParam("CDSCRNS", PresetAction.DISABLE_CD,
                    notes="AdBlue tank level sensor — P204F"),
        PresetParam("CDSCRTQ", PresetAction.DISABLE_CD,
                    notes="Urea quality diag — P11A3"),
        # Standalone NOx sensor (present on both LNT and SCR systems)
        PresetParam("CDNOX", PresetAction.DISABLE_CD,
                    notes="Upstream NOx sensor diag — P2200"),
        PresetParam("CDNOXH", PresetAction.DISABLE_CD,
                    notes="NOx sensor heater diag"),
    ],
))

_register(StandalonePreset(
    key="tdi_emissions_full",
    name="Full TDI Emissions Delete (EDC17)",
    description=(
        "Complete diesel emissions delete: EGR (high + low pressure) + "
        "DPF + SCR/AdBlue + NOx sensors. For race / off-road / dyno builds "
        "with fully stripped emissions hardware. Equivalent to combining "
        "emissions_egr + tdi_dpf_delete + tdi_adblue_delete."
    ),
    category="emissions",
    warning="Illegal for road use. Off-road / motorsport / stationary only. "
            "EDC17 families: 03L (EA189), 04L (EA288).",
    requires=["tdi_dpf_delete", "tdi_adblue_delete"],
    params=[
        # EGR — high pressure (shared names with MED17 gasoline)
        PresetParam("CDAGR", PresetAction.DISABLE_CD,
                    notes="EGR main diagnostic"),
        PresetParam("CDAGRE", PresetAction.DISABLE_CD,
                    notes="EGR electric valve"),
        PresetParam("CDAGRL", PresetAction.DISABLE_CD,
                    notes="EGR leak detection"),
        PresetParam("CDAGRS", PresetAction.DISABLE_CD,
                    notes="EGR stuck valve"),
        PresetParam("CDAGRV", PresetAction.DISABLE_CD,
                    notes="EGR valve position"),
        PresetParam("CWAGR", PresetAction.DISABLE_CW,
                    notes="EGR enable codeword"),
        PresetParam("CWAGREO", PresetAction.DISABLE_CW,
                    notes="EGR electric enable"),
        # EGR — low pressure (EA288 only)
        PresetParam("CWAGRLP", PresetAction.DISABLE_CW,
                    notes="LP-EGR enable (EA288 twin-EGR)"),
        PresetParam("CDAGRLP", PresetAction.DISABLE_CD,
                    notes="LP-EGR diagnostic (EA288)"),
        PresetParam("CWAGRD", PresetAction.DISABLE_CW,
                    notes="EGR diesel variant codeword"),
        PresetParam("CDAGRD", PresetAction.DISABLE_CD,
                    notes="EGR diesel diagnostic path"),
        # DPF
        PresetParam("CWRZF", PresetAction.DISABLE_CW,
                    notes="DPF system master"),
        PresetParam("CWRZFRE", PresetAction.DISABLE_CW,
                    notes="DPF regen enable"),
        PresetParam("CWRZFDS", PresetAction.DISABLE_CW,
                    notes="DPF diff-pressure monitoring"),
        PresetParam("CDRZF", PresetAction.DISABLE_CD,
                    notes="DPF diagnostic master"),
        PresetParam("CDRZFD", PresetAction.DISABLE_CD,
                    notes="DPF pressure sensor diag"),
        PresetParam("CDRZFRE", PresetAction.DISABLE_CD,
                    notes="DPF regen diagnostic"),
        PresetParam("CDRZFTS", PresetAction.DISABLE_CD,
                    notes="DPF temp sensor diag"),
        # SCR / AdBlue
        PresetParam("CWSCR", PresetAction.DISABLE_CW,
                    notes="SCR master"),
        PresetParam("CWSCRDS", PresetAction.DISABLE_CW,
                    notes="SCR dosing"),
        PresetParam("CWSCRNOX", PresetAction.DISABLE_CW,
                    notes="SCR NOx sensor"),
        PresetParam("CDSCR", PresetAction.DISABLE_CD,
                    notes="SCR diagnostic master"),
        PresetParam("CDSCRDS", PresetAction.DISABLE_CD,
                    notes="SCR dosing diag"),
        PresetParam("CDSCRNOX", PresetAction.DISABLE_CD,
                    notes="SCR NOx sensor diag"),
        PresetParam("CDSCRNS", PresetAction.DISABLE_CD,
                    notes="AdBlue level sensor"),
        PresetParam("CDSCRTQ", PresetAction.DISABLE_CD,
                    notes="Urea quality diag"),
        PresetParam("CDNOX", PresetAction.DISABLE_CD,
                    notes="Upstream NOx sensor"),
        PresetParam("CDNOXH", PresetAction.DISABLE_CD,
                    notes="NOx sensor heater"),
    ],
))


# =============================================================================
# Lookup functions
# =============================================================================

def get_preset(key: str) -> StandalonePreset | None:
    """Get a preset by its key."""
    return PRESETS.get(key)


def get_presets_by_category(category: str) -> list[StandalonePreset]:
    """Get all presets in a category."""
    return [p for p in PRESETS.values() if p.category == category]


def list_presets() -> list[tuple[str, str, str]]:
    """Return (key, name, category) for all presets."""
    return [(p.key, p.name, p.category) for p in PRESETS.values()]


def validate_preset(preset: StandalonePreset) -> list[str]:
    """Check that all params in a preset exist in the FR database."""
    from tricoretool.fr_database import _ALL_PARAMS

    missing = []
    for pp in preset.params:
        if pp.name not in _ALL_PARAMS and pp.name != "speed_limiter":
            missing.append(pp.name)
        if pp.source_name and pp.source_name not in _ALL_PARAMS:
            missing.append(f"{pp.source_name} (source for {pp.name})")
    return missing
