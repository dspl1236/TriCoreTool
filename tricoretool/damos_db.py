"""
DAMOS address database for MED17 calibration parameters.

Ground-truth addresses extracted from WinOLS DAMOS export:
  Source: English DAMOS MED17.5 CCZB 211HP (VW Golf 6 GTI)
  SW version: CCZB (06J engine code, 211HP EA888 Gen2/3)

These addresses are specific to ONE software version. Other SW versions
use the same FR parameter names but at different addresses. The primary
value here is:
  1. Confirming parameter dimensions (rows × cols) from Bosch docs
  2. Providing a reference profile for cross-binary address discovery
  3. Enabling DAMOS-mode map labeling in the GUI

Usage:
  from tricoretool.damos_db import DAMOS_CCZB, lookup_cd_address
  addr = DAMOS_CCZB.cd_codes["CDKAT"]  # → 0x0591CE for this SW version
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DAMOSProfile:
    """Complete DAMOS address set for one firmware version."""
    name: str
    sw_version: str
    engine_code: str
    ecu_variant: str

    # CD diagnostic codes: name → address (1 byte each, 0x00=disabled, 0x01=enabled)
    cd_codes: dict[str, int] = field(default_factory=dict)

    # CW codewords: name → address (1 byte each, feature on/off)
    cw_codes: dict[str, int] = field(default_factory=dict)

    # KF/KL maps: name → (address, rows, cols)
    maps: dict[str, tuple[int, int, int]] = field(default_factory=dict)

    def cd_emissions_addrs(self) -> dict[str, int]:
        """Return only the emissions-related CD codes."""
        emissions_prefixes = (
            "CDKAT", "CDLSH", "CDLSV", "CDLSF", "CDAGR", "CDSAI",
            "CDTANK", "CDNOX", "CDDPF", "CDADS", "CDEGF",
        )
        return {n: a for n, a in self.cd_codes.items()
                if any(n.startswith(p) for p in emissions_prefixes)}

    def cd_block_range(self) -> tuple[int, int] | None:
        """Return (start, end) of the contiguous CD code block."""
        addrs = sorted(self.cd_codes.values())
        if not addrs:
            return None
        # Find largest contiguous run
        best_start = addrs[0]
        best_len = 1
        cur_start = addrs[0]
        cur_len = 1
        for i in range(1, len(addrs)):
            if addrs[i] == addrs[i - 1] + 1:
                cur_len += 1
            else:
                if cur_len > best_len:
                    best_start = cur_start
                    best_len = cur_len
                cur_start = addrs[i]
                cur_len = 1
        if cur_len > best_len:
            best_start = cur_start
            best_len = cur_len
        return (best_start, best_start + best_len)


# ═══════════════════════════════════════════════════════════════════════════════
# CCZB — VW Golf 6 GTI 211HP, MED17.5, EA888 Gen2/3
# Source: English DAMOS MED17.5 CCZB 211HP WinOLS
# ═══════════════════════════════════════════════════════════════════════════════

DAMOS_CCZB = DAMOSProfile(
    name="MED17.5 CCZB 211HP Golf GTI",
    sw_version="CCZB",
    engine_code="06J",
    ecu_variant="MED17.5",

    # ── CD diagnostic codes (80 total) ────────────────────────────────────
    # Contiguous block: 0x0591A6 – 0x0591F2 (77 bytes sequential)
    # Plus 3 outliers: CDFO, CDNWCS, CDSLVE
    cd_codes={
        "CDAAV":    0x0591A6,
        "CDAGR":    0x0591A7,  # EGR recirculation
        "CDAGRE":   0x0591A8,  # EGR electric
        "CDAGRL":   0x0591A9,  # EGR leak
        "CDAGRS":   0x0591AA,  # EGR system
        "CDAGRV":   0x0591AB,  # EGR valve
        "CDALLR":   0x0591AC,
        "CDATNV":   0x0591AD,
        "CDATR":    0x0591AE,
        "CDATS":    0x0591AF,
        "CDATVH":   0x0591B0,
        "CDATVV":   0x0591B1,
        "CDDCV":    0x0591B2,
        "CDDMTL":   0x0591B3,
        "CDDPL":    0x0591B4,
        "CDDSBKV":  0x0591B5,
        "CDDST":    0x0591B6,
        "CDDTESK":  0x0591B7,
        "CDDTKA":   0x0591B8,
        "CDDYLSF":  0x0591B9,  # Lambda sensor plausibility front
        "CDDYLSH":  0x0591BA,  # Lambda sensor plausibility rear
        "CDDYLSU":  0x0591BB,  # Lambda sensor plausibility universal
        "CDEDSS":   0x0591BC,
        "CDEGFE":   0x0591BD,  # EGR function error
        "CDEHFM":   0x0591BE,
        "CDEONV":   0x0591BF,
        "CDFO":     0x05364E,  # (outlier)
        "CDFTDLA":  0x0591C0,
        "CDGGGTS":  0x0591C1,
        "CDHELSU":  0x0591C2,  # Lambda sensor heater
        "CDHNOHK":  0x0591C3,
        "CDHNOHKE": 0x0591C4,
        "CDHRLSU":  0x0591C5,  # Lambda sensor heater resistance
        "CDHRLSUE": 0x0591C6,
        "CDHSF":    0x0591C7,  # Lambda sensor front heater
        "CDHSFE":   0x0591C8,
        "CDHSH":    0x0591C9,  # Lambda sensor rear heater
        "CDHSHE":   0x0591CA,
        "CDHSV":    0x0591CB,  # Lambda sensor heater voltage
        "CDHSVSA":  0x0591CC,
        "CDICLSU":  0x0591CD,
        "CDKAT":    0x0591CE,  # ★ Catalyst efficiency
        "CDKATF":   0x0591CF,  # ★ Catalyst efficiency (fast)
        "CDKATSP":  0x0591D0,  # ★ Catalyst space velocity
        "CDKVS":    0x0591D1,
        "CDKVSCMB": 0x0591D2,
        "CDLASF":   0x0591D3,
        "CDLASH":   0x0591D4,
        "CDLATP":   0x0591D5,
        "CDLATV":   0x0591D6,
        "CDLBK":    0x0591D7,  # Boost control diagnostic
        "CDLDP":    0x0591D8,
        "CDLLR":    0x0591D9,
        "CDLSF":    0x0591DA,  # ★ Lambda sensor front
        "CDLSH":    0x0591DB,  # ★ Lambda sensor rear (post-cat)
        "CDLSV":    0x0591DC,  # ★ Lambda sensor upstream (pre-cat)
        "CDLSVE":   0x0591DD,  # ★ Lambda sensor voltage error
        "CDLSVST":  0x0591DE,  # ★ Lambda sensor startup test
        "CDLSVV":   0x0591DF,  # ★ Lambda sensor voltage variance
        "CDMD":     0x0591E0,
        "CDMKATS":  0x0591E1,  # Catalyst monitoring system
        "CDNOHK":   0x0591E2,
        "CDNOHKP":  0x0591E3,
        "CDNOLSU":  0x0591E4,
        "CDNWCS":   0x054144,  # (outlier) VVT camshaft
        "CDNWS":    0x0591E5,  # VVT system
        "CDPLLSU":  0x0591E6,
        "CDRHLSH":  0x0591E7,
        "CDSALSU":  0x0591E8,
        "CDSKNO":   0x0591E9,
        "CDSLS":    0x0591EA,
        "CDSLSE":   0x0591EB,
        "CDSLVE":   0x052470,  # (outlier)
        "CDSWE":    0x0591EC,
        "CDTABKOM": 0x0591ED,
        "CDTANKL":  0x0591EE,  # ★ Tank leak / EVAP system
        "CDTES":    0x0591EF,
        "CDULSU":   0x0591F0,
        "CDVKT":    0x0591F1,
        "CDWVERAD": 0x0591F2,
    },

    # ── CW codewords (key subset — 343 total in DAMOS) ────────────────────
    cw_codes={
        # Emissions / diagnostics control
        "CWAGR":      0x0591F4,  # EGR enable
        "CWAGREO":    0x0591F5,  # EGR electric enable
        "CWAGREO2":   0x0591F6,  # EGR electric enable 2
        "CWAGRVBP":   0x0591F7,  # EGR valve bypass
        "CWDKATNO":   0x0591FF,  # Catalyst monitoring disable
        "CWDLSU":     0x059200,  # Lambda sensor universal
        "CWDSLS":     0x059228,  # Secondary lambda disable
        "CWBBDSLS":   0x059222,  # Background diag secondary lambda
        "CWBGDSLS":   0x059224,  # Background diag SLS

        # Boost control
        "CWPSLDE":    0x052E5A,  # ★ Boost plausibility enable
        "CWPSLDPE":   0x052E60,  # Boost plausibility (extended)
        "CWLBK":      0x05A24C,  # Boost control enable
        "CWLBKABG":   0x05A24D,  # Boost control adaptation
        "CWLBKFGS":   0x05A212,  # Boost control fresh gas

        # Lambda / fueling
        "CWLAMKO":    0x059FF0,  # Lambda correction enable
        "CWLAMKOAP":  0x059FF1,  # Lambda correction application
        "CWLAMBTS":   0x059A3E,  # Lambda broadband test
        "CWLAMBTS2":  0x059A3F,  # Lambda broadband test 2
        "CWLAMABM":   0x04F6D6,  # Lambda adaptation base map

        # VVT / cam timing
        "CWNWEVDA":   0x05EA8A,  # ★ VVT enable codeword
        "CWNWEVO":    0x05EA8C,  # VVT output enable
        "CWNWREFADA": 0x05EA98,  # VVT reference adaptation
        "CWNWRE":     0x060CD4,  # VVT position control
        "CWNWSE":     0x04E816,  # VVT set enable

        # Ignition / knock
        "CWKHZW":     0x06171E,  # Knock ignition mapping
        "CWKHMR":     0x058D9E,  # Knock measurement range

        # Speed / RPM limiters
        "CWSPDGOV":   0x060398,  # Speed governor enable
        "CWNMAXOH":   0x05E906,  # Max RPM overheat

        # Rail pressure
        "CWHDR":      0x0584D6,  # High pressure regulation
        "CWHDRPSOL":  0x058118,  # HP regulation solenoid
        "CWPRSOLAP":  0x058119,  # Pressure solenoid application
        "CWPRSOLBG":  0x05811A,  # Pressure solenoid background

        # System / misc
        "CWME7":      0x0580EE,  # ME7 compatibility mode
        "CWFPC":      0x0605C2,  # Fuel pressure control
        "CWFPCES":    0x0605C3,  # FPC emergency stop
        "CWDPREM":    0x05FF68,  # Pressure regulation
        "CWERFIL":    0x059201,  # Error filter
        "CWFRST":     0x059202,  # Frost protection
        "CWKLIMA":    0x059204,  # AC request enable
        "CWOBD":      0x059211,  # OBD system enable
        "CWSLS":      0x059215,  # Secondary lambda system
        "CWEVAPDEN":  0x056F76,  # EVAP purge density
    },

    # ── KF/KL maps (critical subset with exact addresses) ─────────────────
    maps={
        # Ignition timing (34 variants in DAMOS)
        "KFZW":       (0x061050, 12, 16),  # Base ignition map
        "KFZW2":      (0x061110, 12, 16),  # Ignition map 2
        "KFZWOP":     (0x062312, 12, 16),  # Optimum ignition
        "KFZWOP2":    (0x0623D2, 12, 16),  # Optimum ignition 2
        "KFZWMN":     (0x061BD0, 12, 16),  # Minimum ignition
        "KFZWMS":     (0x0620D2, 12, 16),  # Max spark advance
        "KFZWLATE":   (0x0617AE, 12, 16),  # Late ignition
        "KFZWLB1":    (0x06193E, 12, 16),  # Boost ignition 1
        "KFZWLB2":    (0x061A0E, 12, 16),  # Boost ignition 2

        # Torque model
        "KFMIOP":     (0x05D91E, 12, 16),  # ★ Max indicated torque
        "KFMIRL":     (0x05DBA2, 12, 16),  # ★ Torque limit (engine)

        # Lambda / AFR
        "KFLAMKR":    (0x04F341, 6, 6),    # Lambda correction
        "KFLAMKRL":   (0x04F365, 6, 6),    # Lambda correction lean

        # Knock detection
        "KFKE0":      (0x05931C, 4, 13),   # Knock threshold cyl 0
        "KFKE1":      (0x059350, 4, 13),   # Knock threshold cyl 1
        "KFKE2":      (0x059384, 4, 13),   # Knock threshold cyl 2
        "KFKE3":      (0x0593B8, 4, 13),   # Knock threshold cyl 3

        # Boost control
        "KFLBKAPP":   (0x05A272, 8, 8),    # Boost application
        "KFLBKHKSS":  (0x05A35E, 8, 8),    # Boost short-term correction
        "KFLBKHOMS":  (0x05A452, 12, 10),  # Boost output map

        # VVT / cam timing
        "KFNWKHE1":   (0x05EAB6, 12, 16),  # VVT intake exhaust 1
        "KFNWKHKE1":  (0x05EB76, 12, 16),  # VVT intake knock enable 1
        "KFNWKRE1":   (0x05EC56, 12, 16),  # VVT intake retard 1
        "KFNWSE1":    (0x05ED26, 12, 16),  # VVT setpoint 1
        "KFNWWLE1":   (0x05EE0A, 12, 16),  # VVT warmup lean 1
        "KFNWLLE":    (0x05EDF6, 4, 4),    # VVT low load exhaust
        "KFNWKHLLE":  (0x05EDE6, 4, 4),    # VVT knock low load exhaust
        "KFNWTME":    (0x05EDF2, 4, 6),    # VVT temp map exhaust
    },
)


# ═══════════════════════════════════════════════════════════════════════════════
# Emissions delete presets using DAMOS addresses
# ═══════════════════════════════════════════════════════════════════════════════

# Pre-built emissions delete groups
EMISSIONS_DECAT = [
    "CDKAT", "CDKATF", "CDKATSP", "CDMKATS",
]

EMISSIONS_O2 = [
    "CDLSF", "CDLSH", "CDLSV", "CDLSVE", "CDLSVST", "CDLSVV",
    "CDHSF", "CDHSFE", "CDHSH", "CDHSHE", "CDHSV", "CDHSVSA",
    "CDHELSU", "CDHRLSU", "CDHRLSUE", "CDICLSU", "CDNOLSU",
    "CDPLLSU", "CDRHLSH", "CDSALSU", "CDULSU",
    "CDDYLSF", "CDDYLSH", "CDDYLSU",
]

EMISSIONS_EGR = [
    "CDAGR", "CDAGRE", "CDAGRL", "CDAGRS", "CDAGRV",
]

EMISSIONS_EVAP = [
    "CDTANKL",
]

EMISSIONS_ALL = EMISSIONS_DECAT + EMISSIONS_O2 + EMISSIONS_EGR + EMISSIONS_EVAP


def apply_emissions_delete(data: bytearray, profile: DAMOSProfile,
                           groups: list[str] | None = None) -> dict[str, int]:
    """
    Apply emissions delete by zeroing CD code bytes.

    Args:
        data: Mutable binary data
        profile: DAMOS profile with CD addresses
        groups: List of CD code names to disable, or None for all emissions

    Returns:
        Dict of {name: address} for each code that was patched.
    """
    codes_to_disable = groups if groups else EMISSIONS_ALL
    patched = {}

    for name in codes_to_disable:
        if name in profile.cd_codes:
            addr = profile.cd_codes[name]
            if addr < len(data):
                old = data[addr]
                if old != 0x00:
                    data[addr] = 0x00
                    patched[name] = addr

    return patched


def apply_cw_disable(data: bytearray, profile: DAMOSProfile,
                     cw_names: list[str]) -> dict[str, int]:
    """
    Disable codewords by zeroing their bytes.

    Args:
        data: Mutable binary data
        profile: DAMOS profile with CW addresses
        cw_names: List of CW names to disable

    Returns:
        Dict of {name: address} for each codeword that was patched.
    """
    patched = {}

    for name in cw_names:
        if name in profile.cw_codes:
            addr = profile.cw_codes[name]
            if addr < len(data):
                old = data[addr]
                if old != 0x00:
                    data[addr] = 0x00
                    patched[name] = addr

    return patched


# ═══════════════════════════════════════════════════════════════════════════════
# Registry — future profiles for other SW versions go here
# ═══════════════════════════════════════════════════════════════════════════════

DAMOS_PROFILES: dict[str, DAMOSProfile] = {
    "CCZB": DAMOS_CCZB,
}


def get_profile(sw_version: str) -> DAMOSProfile | None:
    """Look up a DAMOS profile by software version string."""
    return DAMOS_PROFILES.get(sw_version.upper())
