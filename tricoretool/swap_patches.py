"""
Engine swap / standalone operation patch framework for MED17/ME17.

When swapping a modern EA888/EA113/EA837/07K engine + ECU into an older
chassis (e.g. MK2 Jetta, Corrado, race car), the ECU expects dozens of
CAN bus signals and modules that don't exist. This module defines the
patches needed to make the ECU run standalone or in a minimal-wiring
configuration.

Swap scenarios this covers:
  - EA888 2.0TSI (MED17.5) into MK2/MK3 VW chassis
  - 07K 2.5L 5-cyl (ME17.5.6) into MK2/MK3 VW chassis
  - EA837 3.0T SC (MED17.1.6) into race/custom chassis
  - Any MED17/ME17 running on bench or in dyno cell
  - ECU replacement with used/donor unit (IMMO mismatch)

Reference: 06aTechnik IMMO defeat services, Abrites VN004,
community swap threads on vwvortex.com, nefmoto, MHH Auto.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SwapCategory(Enum):
    """Category of swap-related patch."""
    IMMO = "immo"                       # Immobilizer delete
    CAN_TIMEOUT = "can_timeout"         # CAN bus module timeout suppression
    SPEED_SOURCE = "speed_source"       # Vehicle speed signal source
    FAN_CONTROL = "fan_control"         # Cooling fan control method
    AC_COMPRESSOR = "ac_compressor"     # AC compressor control
    THROTTLE = "throttle"              # EPC / pedal plausibility
    TRACTION = "traction"              # ESP / ASR / traction control
    EMISSIONS = "emissions"            # SAI / EVAP / EGR / cat
    TRANSMISSION = "transmission"      # TCU / gearbox communication
    CLUSTER = "cluster"                # Instrument cluster communication
    START_SYSTEM = "start_system"      # Start/stop, KESSY, starter relay
    LIMP_MODE = "limp_mode"            # Limp mode trigger suppression
    MISC = "misc"                      # Other swap-related items


class SwapDifficulty(Enum):
    """How hard the patch is to implement."""
    EASY = "easy"           # Known codeword flip (0x01 → 0x00)
    MODERATE = "moderate"   # Requires DTC table work or map editing
    HARD = "hard"           # Requires code-level patching or CAN emulation
    UNKNOWN = "unknown"     # Research needed


@dataclass
class SwapPatchItem:
    """A single item in the swap checklist."""
    name: str
    category: SwapCategory
    difficulty: SwapDifficulty
    description: str
    # Bosch codeword name if applicable (from Funktionsrahmen)
    codeword: Optional[str] = None
    # Hardware wiring notes
    wiring_notes: str = ""
    # Which ECU families this applies to
    applies_to: list[str] = field(default_factory=lambda: ["MED17", "ME17"])
    # DTC codes this prevents
    prevents_dtcs: list[str] = field(default_factory=list)
    # Whether a CAN emulator can solve this instead of a patch
    can_emulator_alternative: bool = False
    # Confirmed working?
    confirmed: bool = False
    notes: str = ""


# =============================================================================
# SWAP PATCH DATABASE
# =============================================================================
# Organized by category. Each item describes WHAT needs to be done,
# WHY, and the known approaches (firmware patch vs. hardware solution).
# =============================================================================

SWAP_PATCHES: dict[str, list[SwapPatchItem]] = {

    # ----- IMMOBILIZER -----
    "immo": [
        SwapPatchItem(
            "IMMO Delete (EEPROM method)",
            SwapCategory.IMMO, SwapDifficulty.MODERATE,
            "Disable the immobilizer so the ECU starts without a matched "
            "cluster/BCM/key. Required for ANY swap into a non-original chassis. "
            "EEPROM method: read DFLASH, modify IMMO status bytes, correct "
            "EEPROM checksum, write back.",
            wiring_notes="After IMMO-OFF, any 12V switched ignition signal "
                         "on the starter input will crank. No key transponder needed.",
            prevents_dtcs=["P1570", "P0513"],
            notes="The dashboard IMMO light may still flash, but the ECU "
                  "will run regardless. WFS4/5/6 generation determines "
                  "the specific EEPROM layout.",
        ),
        SwapPatchItem(
            "IMMO Delete (Flash method)",
            SwapCategory.IMMO, SwapDifficulty.MODERATE,
            "Alternative IMMO-OFF via PFLASH modification. Modifies the "
            "IMMO validation routine or status flags in the calibration area. "
            "Requires full flash read (bench/boot mode).",
            prevents_dtcs=["P1570", "P0513"],
            notes="Flash method works when EEPROM access is difficult. "
                  "weboctopus.nl offers free flash-based IMMO-OFF for "
                  "EDC17/MED17/ME17/MEV17.",
        ),
    ],

    # ----- CAN BUS TIMEOUTS -----
    "can_timeout": [
        SwapPatchItem(
            "Instrument Cluster CAN Timeout",
            SwapCategory.CAN_TIMEOUT, SwapDifficulty.HARD,
            "ECU expects periodic CAN messages from the instrument cluster. "
            "Without them, ECU may enter limited operation mode after timeout. "
            "Patch: suppress the cluster timeout DTC and limp-mode trigger.",
            can_emulator_alternative=True,
            prevents_dtcs=["U0155", "U0100"],
            wiring_notes="Alternative: CAN bus emulator module (e.g. from "
                         "ecumaster.com) that sends dummy cluster heartbeats.",
            notes="Some MED17 variants tolerate missing cluster better than "
                  "others. MED17.5 is generally more forgiving than MED17.1.x.",
        ),
        SwapPatchItem(
            "ABS/ESP Module CAN Timeout",
            SwapCategory.CAN_TIMEOUT, SwapDifficulty.HARD,
            "ECU expects wheel speed data from ABS/ESP module via CAN. "
            "Without this, traction control and speed-dependent functions fail. "
            "Can cause limp mode on some variants.",
            can_emulator_alternative=True,
            prevents_dtcs=["U0121", "U0122", "C0035", "C0040"],
            wiring_notes="Hardware alternative: CAN emulator sending dummy "
                         "wheel speed frames. Or: wire a hall-effect VSS sensor "
                         "to the ECU's hardwired speed input (if pin exists).",
            notes="Speed-dependent torque limiters will use 0 km/h if no "
                  "speed signal → may over-limit torque. Patching the "
                  "speed-dependent limiter maps is often needed.",
        ),
        SwapPatchItem(
            "Steering Angle Sensor CAN Timeout",
            SwapCategory.CAN_TIMEOUT, SwapDifficulty.MODERATE,
            "ECU monitors steering angle for ESP calculations. "
            "Missing signal causes ESP-related DTCs but usually does not "
            "cause limp mode on the engine side.",
            can_emulator_alternative=True,
            prevents_dtcs=["U0126"],
        ),
        SwapPatchItem(
            "Transmission CAN Timeout (Auto/DSG)",
            SwapCategory.TRANSMISSION, SwapDifficulty.HARD,
            "If the donor ECU was from an automatic/DSG car, it expects "
            "CAN messages from the TCU. Running with a manual trans "
            "requires suppressing TCU timeout and possibly changing the "
            "transmission configuration coding.",
            prevents_dtcs=["U0101", "P0700", "P0715"],
            notes="Best approach: use an ECU from a manual-trans donor car "
                  "whenever possible. Auto→manual conversion in the ECU "
                  "requires changing the dataset variant coding.",
        ),
        SwapPatchItem(
            "Brake Switch / Brake Booster CAN",
            SwapCategory.CAN_TIMEOUT, SwapDifficulty.MODERATE,
            "Electronic throttle (EPC) plausibility may require brake "
            "switch status via CAN for safety checks. Without it, the "
            "ECU may limit throttle opening.",
            wiring_notes="MED17.5 has a hardwired brake switch input on the "
                         "connector — wire a physical brake switch to this pin "
                         "to satisfy the plausibility check without CAN.",
        ),
    ],

    # ----- VEHICLE SPEED SOURCE -----
    "speed_source": [
        SwapPatchItem(
            "VSS Source: CAN → Hardwired",
            SwapCategory.SPEED_SOURCE, SwapDifficulty.HARD,
            "Change the vehicle speed source from CAN-based (ABS module) "
            "to a hardwired hall-effect speed sensor. Some MED17/ME17 ECU "
            "connectors have a dedicated VSS input pin. If the pin exists, "
            "this may be achievable via coding/codeword change.",
            wiring_notes="Check ECU pinout for a dedicated VSS input. "
                         "MED17.5 (94-pin connector): check pin assignments "
                         "for speed sensor input. Wire a 3-wire hall-effect "
                         "sensor from the transmission or wheel to this pin.",
            notes="If no hardwired VSS pin exists, a CAN emulator is needed "
                  "to convert the physical sensor signal to CAN frames.",
        ),
        SwapPatchItem(
            "Speed-Dependent Torque Limiter Disable",
            SwapCategory.SPEED_SOURCE, SwapDifficulty.MODERATE,
            "If no speed signal is available, the ECU's speed-dependent "
            "torque limiters may cap power. These maps limit torque at "
            "low vehicle speeds (anti-wheelslip). Setting them to maximum "
            "values removes the speed-dependent power reduction.",
            codeword="MDMAXNMOT",
            notes="Related Funktionsrahmen maps: MDMAXNMOT, "
                  "vehicle-speed-dependent limiter tables. "
                  "Also check gearbox protection torque limits.",
        ),
        SwapPatchItem(
            "Speed Limiter (Vmax) Removal",
            SwapCategory.SPEED_SOURCE, SwapDifficulty.EASY,
            "Remove the factory vehicle speed limiter. Usually a simple "
            "scalar value change.",
            codeword="VMAX",
            notes="Set VMAX to 255 or 0 to effectively remove. "
                  "Some variants use a 2D map instead of a scalar.",
        ),
    ],

    # ----- COOLING / FAN CONTROL -----
    "fan_control": [
        SwapPatchItem(
            "Fan Control: CAN → Direct Relay",
            SwapCategory.FAN_CONTROL, SwapDifficulty.MODERATE,
            "The ECU may command cooling fans via CAN messages to the "
            "body controller. In a swap, wire the fan relay directly to "
            "the ECU's fan output pins (if available) or use an "
            "aftermarket fan controller triggered by the ECU coolant "
            "temp sensor.",
            wiring_notes="MED17.5 has direct fan control outputs on the "
                         "connector. Check pinout for FC1/FC2 (fan control "
                         "stage 1/stage 2) pins. Wire relay(s) to these pins. "
                         "Fan PWM vs. staged relay depends on the variant.",
            notes="Some ECUs control fans entirely via CAN to the body "
                  "module. In that case, a standalone fan controller "
                  "(thermostatic switch or aftermarket ECU fan module) "
                  "is needed.",
        ),
    ],

    # ----- AC COMPRESSOR -----
    "ac_compressor": [
        SwapPatchItem(
            "AC Compressor: CAN Request → Direct",
            SwapCategory.AC_COMPRESSOR, SwapDifficulty.MODERATE,
            "AC compressor engagement may be requested via CAN from the "
            "climate control module. In a swap, wire the AC compressor "
            "clutch relay to the ECU's AC output pin with a dashboard "
            "switch. Suppress the AC-related DTCs.",
            wiring_notes="Check pinout for AC compressor clutch relay output. "
                         "Wire: 12V → dashboard switch → AC clutch relay coil "
                         "→ ground. The ECU still needs to see the AC request "
                         "to adjust idle speed — some variants have a hardwired "
                         "AC request input pin.",
            notes="If AC is not being used in the swap car, simply suppress "
                  "AC-related DTCs and ignore.",
        ),
    ],

    # ----- THROTTLE / EPC -----
    "throttle": [
        SwapPatchItem(
            "Electronic Pedal Wiring",
            SwapCategory.THROTTLE, SwapDifficulty.EASY,
            "The ECU requires a 6-wire electronic throttle pedal "
            "(dual-track APP sensor). The OEM pedal from the donor car "
            "works, or use a compatible VW/Audi DBW pedal assembly.",
            wiring_notes="6 wires: 5V ref #1, signal #1, ground #1, "
                         "5V ref #2, signal #2, ground #2. Pedal must match "
                         "the ECU's expected voltage curves (dual redundant). "
                         "Use the pedal from the same donor car as the ECU.",
            notes="Pedal plausibility errors (P2122-P2128) will occur "
                  "if the pedal doesn't match expected curves.",
        ),
        SwapPatchItem(
            "EPC Limp Mode Relaxation",
            SwapCategory.THROTTLE, SwapDifficulty.MODERATE,
            "The electronic throttle control (EPC) has aggressive "
            "plausibility checks comparing pedal sensor tracks, throttle "
            "position, and brake switch. In a swap, some of these inputs "
            "may be missing or noisy. Relaxing the EPC thresholds prevents "
            "false EPC faults.",
            prevents_dtcs=["P2101", "P2110", "P2122", "P2127", "P2128"],
            notes="Do NOT fully disable EPC safety — just relax thresholds "
                  "to accommodate wiring differences. Full EPC disable "
                  "is dangerous (uncontrolled throttle).",
        ),
    ],

    # ----- TRACTION / ESP / ASR -----
    "traction": [
        SwapPatchItem(
            "ESP/ASR Torque Intervention Disable",
            SwapCategory.TRACTION, SwapDifficulty.MODERATE,
            "Disable the ECU's torque reduction in response to ESP/ASR "
            "requests via CAN. Without an ABS/ESP module, these CAN "
            "messages are missing and may cause erratic behavior.",
            notes="Funktionsrahmen: look for ASR/ESP torque intervention "
                  "enable codewords. On ME7 these were K_MD_ASC_CONTROL "
                  "and K_MD_STAT_ASC — MED17 equivalents need identification.",
        ),
    ],

    # ----- EMISSIONS (re-exports from codewords.py for convenience) -----
    "emissions": [
        SwapPatchItem(
            "Full Emissions Delete Package",
            SwapCategory.EMISSIONS, SwapDifficulty.EASY,
            "For a swap car, typically ALL emissions equipment is removed. "
            "This is the combined O2 + SAI + EGR + EVAP delete from the "
            "codeword database.",
            codeword="FULL_DECAT",  # References cross-patch template
            notes="See codewords.py CROSS_PATCHES['FULL_DECAT'] for the "
                  "complete list of codewords to flip. Adds: CDKAT, CDLSH, "
                  "CDHSH, CDHSHE, CDLASH, CDLSHV, CDSAI.",
        ),
    ],

    # ----- START SYSTEM -----
    "start_system": [
        SwapPatchItem(
            "Start/Stop System Delete",
            SwapCategory.START_SYSTEM, SwapDifficulty.EASY,
            "Disable auto start/stop if the donor ECU had it. "
            "The swap car won't have the required battery sensor, "
            "brake vacuum sensor, or starter motor feedback.",
            notes="Usually a coding change or codeword flip.",
        ),
        SwapPatchItem(
            "Starter Relay Control",
            SwapCategory.START_SYSTEM, SwapDifficulty.EASY,
            "Wire the ECU's starter relay output to a standard "
            "starter solenoid circuit with an ignition key/button.",
            wiring_notes="ECU has a starter relay control pin. Wire: "
                         "key switch (START position) → ECU starter input. "
                         "ECU activates starter relay output → solenoid.",
        ),
    ],

    # ----- CLUSTER / GAUGES -----
    "cluster": [
        SwapPatchItem(
            "Cluster-less Operation",
            SwapCategory.CLUSTER, SwapDifficulty.HARD,
            "Running without any instrument cluster. The ECU sends "
            "tachometer, temp, fuel level data via CAN to the cluster. "
            "Without a cluster, these CAN messages go unanswered. "
            "An aftermarket gauge setup (AIM, Holley, Stack) can read "
            "sensor signals directly.",
            can_emulator_alternative=True,
            wiring_notes="For tachometer: tap the coil driver signal or "
                         "crank trigger signal directly. "
                         "For coolant temp: tee into the CTS sensor circuit. "
                         "For oil pressure: add a standalone sender + gauge.",
            notes="A CAN display (e.g. AiM MXS, RacePak, or even a "
                  "Raspberry Pi CAN reader) can decode the ECU's "
                  "CAN broadcast and display all data without needing "
                  "the OEM cluster.",
        ),
    ],

    # ----- LIMP MODE TRIGGERS -----
    "limp_mode": [
        SwapPatchItem(
            "Torque Monitoring (MoF) Threshold Increase",
            SwapCategory.LIMP_MODE, SwapDifficulty.MODERATE,
            "If tuning maps are modified but MoF shadow maps are not "
            "updated to match, the ECU enters limp mode. For a swap "
            "with custom tuning, the MoF maps must either match the "
            "tuned values or be disabled.",
            notes="MoF lives in a separately-checksummed area near the "
                  "start of the calibration zone. Modifying it requires "
                  "MoF checksum correction (not handled by most flashers). "
                  "See KNOWLEDGE_BASE.md 'Torque Monitoring System' section.",
        ),
        SwapPatchItem(
            "Dyno Mode / Missing-CAN Limp Suppression",
            SwapCategory.LIMP_MODE, SwapDifficulty.HARD,
            "Some MED17 variants have a 'dyno mode' that raises the "
            "rev limiter but may still limit torque. This is NOT the "
            "same as full standalone operation. True standalone requires "
            "suppressing all CAN-timeout-triggered limp paths.",
            notes="On BMW MSS54, there's a distinct 'dyno mode rev limit' "
                  "vs normal operation. MED17 likely has similar internal "
                  "logic. Research needed to identify the specific codewords.",
        ),
    ],
}


# =============================================================================
# Pre-built swap profiles (complete checklists for common scenarios)
# =============================================================================

@dataclass
class SwapProfile:
    """A complete swap checklist for a specific scenario."""
    name: str
    description: str
    donor_ecu: str          # ECU variant being swapped
    donor_engine: str       # Engine code
    target_chassis: str     # What it's going into
    categories: list[str]   # Keys into SWAP_PATCHES to include
    notes: str = ""


SWAP_PROFILES: dict[str, SwapProfile] = {
    "EA888_MK2": SwapProfile(
        name="EA888 2.0TSI into MK2 Jetta/Golf",
        description="Swap a 2009+ EA888 Gen1 2.0TSI (CCTA/CBFA) with MED17.5 "
                    "into a 1985-1992 MK2 VW Jetta or Golf.",
        donor_ecu="MED17.5",
        donor_engine="CCTA",
        target_chassis="MK2 VW Jetta/Golf (A2)",
        categories=[
            "immo", "can_timeout", "speed_source", "fan_control",
            "ac_compressor", "throttle", "traction", "emissions",
            "start_system", "cluster", "limp_mode",
        ],
        notes="The MK2 has zero CAN bus — everything is analog/hardwired. "
              "This is the maximum-difficulty swap scenario. Every CAN-dependent "
              "function must be either patched out or emulated. "
              "Use the DBW pedal from the donor car (mount custom bracket). "
              "The EA888 physically fits the MK2 bay with custom mounts. "
              "06aTechnik and similar services do the IMMO delete for ~$200.",
    ),
    "07K_MK2": SwapProfile(
        name="07K 2.5L 5-cyl into MK2 Jetta/Golf",
        description="Swap a 2009-2014 2.5L 5-cyl (CBTA/CBUA) with ME17.5.6 "
                    "into a 1985-1992 MK2 VW Jetta or Golf.",
        donor_ecu="ME17.5.6",
        donor_engine="CBTA",
        target_chassis="MK2 VW Jetta/Golf (A2)",
        categories=[
            "immo", "can_timeout", "speed_source", "fan_control",
            "throttle", "emissions", "start_system", "cluster",
            "limp_mode",
        ],
        notes="The 07K is port injection (no DI fuel system complexity). "
              "Simpler swap than EA888 — no high-pressure fuel pump, "
              "no DI injector wiring. Still needs full CAN timeout "
              "suppression and IMMO delete. "
              "NA engine — no boost control patches needed.",
    ),
    "EA888_MK3_RACE": SwapProfile(
        name="EA888 2.0TSI Race Car / Track Build",
        description="MED17.5 on a dedicated race car / track-only chassis "
                    "with minimal electrical systems.",
        donor_ecu="MED17.5",
        donor_engine="CCTA",
        target_chassis="Race car / tube frame / custom",
        categories=[
            "immo", "can_timeout", "speed_source", "fan_control",
            "throttle", "traction", "emissions", "cluster",
            "limp_mode",
        ],
        notes="Race car build: strip all emissions, run standalone fan "
              "controller, aftermarket gauges. CAN emulator recommended "
              "for clean operation. AiM or RacePak CAN display can decode "
              "the ECU's CAN broadcast for data display.",
    ),
    "EA837_CUSTOM": SwapProfile(
        name="EA837 3.0T SC Custom Swap",
        description="Swap a 3.0T supercharged EA837 V6 (CGFA) with MED17.1.6 "
                    "into a custom or non-original chassis.",
        donor_ecu="MED17.1.6",
        donor_engine="CGFA",
        target_chassis="Custom / race / non-OEM chassis",
        categories=[
            "immo", "can_timeout", "speed_source", "fan_control",
            "ac_compressor", "throttle", "traction", "emissions",
            "start_system", "cluster", "limp_mode",
        ],
        notes="The MED17.1.6 (TC1797, 4MB flash) is the most complex of "
              "the three owner ECUs. Porsche Cayenne wiring is extensive. "
              "The hybrid system integration adds another layer — the "
              "electric motor controller may need to be either present or "
              "its absence patched out. Very limited community RE data "
              "for this specific variant. This is exploration territory.",
    ),
}


# =============================================================================
# Swap wiring reference — minimum wire count per ECU variant
# =============================================================================

@dataclass
class MinimumWiring:
    """Minimum wiring needed to make an ECU run on a bench or in a swap."""
    variant: str
    power_pins: dict[str, str]      # pin → description
    can_pins: dict[str, str]        # CAN-H/CAN-L pins
    sensor_pins: dict[str, str]     # Critical sensor connections
    output_pins: dict[str, str]     # Critical outputs
    notes: str = ""


# Minimum bench wiring from community sources (obdii365, transpondery.com)
BENCH_WIRING: dict[str, MinimumWiring] = {
    "MED17.5": MinimumWiring(
        variant="MED17.5",
        power_pins={
            "Pin 1": "Ground (GND)",
            "Pin 5": "+12V battery (B+)",
            "Pin 87": "+12V ignition (KL15)",
            "Pin 92": "+12V ignition (KL15 secondary)",
        },
        can_pins={
            "Pin 67": "CAN-High",
            "Pin 68": "CAN-Low",
        },
        sensor_pins={},     # TBD from full pinout analysis
        output_pins={},     # TBD
        notes="Bench wiring from obdii365.com. For boot mode, additionally "
              "connect boot pin on PCB (grey wire or 1K resistor to GND).",
    ),
}


def get_swap_checklist(profile_key: str) -> list[SwapPatchItem]:
    """
    Get the complete swap checklist for a profile.

    Returns a flat list of all SwapPatchItems for the specified
    swap profile, in category order.
    """
    if profile_key not in SWAP_PROFILES:
        raise ValueError(f"Unknown swap profile: {profile_key}")

    profile = SWAP_PROFILES[profile_key]
    items = []
    for cat_key in profile.categories:
        if cat_key in SWAP_PATCHES:
            items.extend(SWAP_PATCHES[cat_key])
    return items


def print_swap_checklist(profile_key: str) -> str:
    """Format a swap profile checklist as a human-readable report."""
    profile = SWAP_PROFILES[profile_key]
    items = get_swap_checklist(profile_key)

    lines = [
        "=" * 70,
        f"SWAP PROFILE: {profile.name}",
        "=" * 70,
        f"  Donor ECU:     {profile.donor_ecu}",
        f"  Donor Engine:  {profile.donor_engine}",
        f"  Target:        {profile.target_chassis}",
        f"  Description:   {profile.description}",
        "",
    ]

    if profile.notes:
        lines.append(f"  NOTES: {profile.notes}")
        lines.append("")

    current_cat = None
    for i, item in enumerate(items, 1):
        if item.category != current_cat:
            current_cat = item.category
            lines.append(f"--- {current_cat.value.upper().replace('_', ' ')} ---")

        status = "CONFIRMED" if item.confirmed else "UNCONFIRMED"
        diff = item.difficulty.value.upper()
        lines.append(f"  [{i:2d}] [{diff:8s}] [{status}] {item.name}")
        lines.append(f"       {item.description[:120]}")
        if item.codeword:
            lines.append(f"       Codeword: {item.codeword}")
        if item.prevents_dtcs:
            lines.append(f"       Prevents: {', '.join(item.prevents_dtcs)}")
        if item.wiring_notes:
            lines.append(f"       Wiring: {item.wiring_notes[:120]}")
        lines.append("")

    lines.append("=" * 70)
    lines.append(f"  Total items: {len(items)}")
    lines.append("=" * 70)
    return "\n".join(lines)
