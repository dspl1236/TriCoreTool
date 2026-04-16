"""
Confirmed calibration patch profiles — real addresses from binary analysis.

Each profile is locked to a specific VAG part number + software version.
Addresses were derived by diffing stock vs tuned binaries (WinOLS Stage1,
Stage1+Vmax) and cross-referencing with community DAMOS data.

Verification method:
  - 3-point validation: stock value, Stage1 value, Stage1+Vmax value
  - Torque limiter pair confirmed by matching MoF shadow changes
  - Speed limiter encoding confirmed by 3 distinct target values

DO NOT apply patches from one SW version to another without verifying
addresses first. Even minor SW revisions can shift map locations.
"""

from dataclasses import dataclass, field

from .cal_patches import CalPatch, PatchSet, PatchType

# =============================================================================
# Confirmed map address structure
# =============================================================================

@dataclass
class MapAddress:
    """A confirmed map location within a specific firmware."""
    name: str               # Bosch Funktionsrahmen name or descriptive name
    offset: int             # Byte offset in PFLASH dump
    size_bytes: int         # Total map size in bytes
    element_size: int = 2   # Size of each element (1, 2, or 4 bytes)
    rows: int = 1           # Number of rows (Y axis points)
    cols: int = 1           # Number of columns (X axis points)
    stride: int = 0         # Byte stride between elements (0 = packed)
    encoding: str = ""      # Human-readable encoding note
    unit: str = ""          # Engineering unit
    notes: str = ""


@dataclass
class FirmwareProfile:
    """
    Complete calibration profile for a specific firmware version.

    Locked to VAG PN + SW version. Contains confirmed map addresses,
    patch definitions, and metadata.
    """
    vag_pn: str             # e.g. "06J906026AF"
    bosch_hw: str           # e.g. "0261201954"
    sw_version: str         # e.g. "CB.02.04.03"
    ecu_variant: str        # e.g. "MED17.5"
    processor: str          # e.g. "TC1766"
    flash_size: int         # PFLASH size in bytes
    description: str = ""
    maps: list[MapAddress] = field(default_factory=list)
    patches: dict[str, PatchSet] = field(default_factory=dict)
    notes: str = ""


# =============================================================================
# 06J906026AF — MED17.5, CCTA 2.0TSI, SW CB.02.04.03
# =============================================================================
# Source: KTag bench reads of owner vehicle + eBay donor unit
# Verification: stock vs WinOLS Stage1 vs WinOLS Stage1+Vmax diff
# VINs: WVWNL93C49E537185 (owner), WVWNL73C99E548140 (eBay)
# Both units have identical firmware — only IMMO mirror at 0x017F01 differs
# =============================================================================

_06J906026AF_MAPS = [
    # ---- Confirmed by 3-point diff (stock / Stage1 / Vmax) ----

    MapAddress(
        "VMAX_SPEED_LIMITER",
        offset=0x06318A,
        size_bytes=2,
        element_size=2, rows=1, cols=1,
        encoding="uint16 LE, value = km/h × 100",
        unit="km/h × 100",
        notes="CONFIRMED: stock=20120 (201.2 km/h), "
              "Stage1=27500 (275 km/h), Vmax=32000 (320 km/h). "
              "3-point validation from 3 independent files.",
    ),
    MapAddress(
        "TORQUE_LIMITER_PRIMARY",
        offset=0x04056C,
        size_bytes=17 * 2,  # 17 RPM breakpoints
        element_size=2, rows=1, cols=17,
        stride=16,  # 16-byte stride between elements
        encoding="uint16 LE, 16-byte stride (14 bytes padding between values)",
        unit="Nm × 10 (est.)",
        notes="CONFIRMED: 17 RPM breakpoints. Stock: first=4000, rest=3300. "
              "Stage1: all set to 4200. Must be modified together with MoF shadow.",
    ),
    MapAddress(
        "TORQUE_LIMITER_MOF_SHADOW",
        offset=0x05AB40,
        size_bytes=17 * 2,
        element_size=2, rows=1, cols=17,
        stride=16,
        encoding="uint16 LE, 16-byte stride (matches primary)",
        unit="Nm × 10 (est.)",
        notes="CONFIRMED: MoF torque monitoring shadow copy. Stage1 file "
              "modified this IDENTICALLY to primary — confirms pairing. "
              "MUST match primary or ECU enters limp mode.",
    ),

    # ---- High confidence from Stage1 diff pattern analysis ----

    MapAddress(
        "KFMIRL_CANDIDATE",
        offset=0x04D49C,
        size_bytes=68,
        encoding="uint8 values",
        unit="load %",
        notes="68-byte change region. Pattern consistent with KFMIRL/KFMIOP "
              "(torque↔load inverse). Small value adjustments.",
    ),
    MapAddress(
        "KFZW_CANDIDATE",
        offset=0x050E79,
        size_bytes=120,
        encoding="uint8 values (likely offset binary, 0x80 = 0°)",
        unit="degrees",
        notes="120-byte change region. Large map, consistent with KFZW "
              "base ignition timing. Values increased = more advance.",
    ),
    MapAddress(
        "BOOST_FILL_TARGET",
        offset=0x05A2A6,
        size_bytes=16 * 2,
        element_size=2, rows=1, cols=16,
        stride=24,  # 24-byte stride between 2-byte values
        encoding="uint16 LE, 24-byte stride",
        unit="mbar or % fill",
        notes="16-point map with increasing target values. Stock→Stage1 "
              "shows ~5-8% increase per breakpoint. Boost or cylinder fill target.",
    ),
    MapAddress(
        "IGNITION_TEMP_COMP",
        offset=0x05A51E,
        size_bytes=13 * 12,
        element_size=2, rows=13, cols=6,
        encoding="uint16 LE",
        unit="degrees",
        notes="13-row × 6-col 2D map. Temperature-compensated ignition timing. "
              "Stage1 shows 1-3° advance increase across most cells.",
    ),
    MapAddress(
        "KNOCK_CORRECTION",
        offset=0x05D4E1,
        size_bytes=173,
        encoding="int8 (signed)",
        unit="degrees (retard)",
        notes="173-byte region. Correction values shifted slightly in Stage1. "
              "Consistent with knock retard limit relaxation.",
    ),
    MapAddress(
        "WASTEGATE_DUTY_MAPS",
        offset=0x05F768,
        size_bytes=0x06040F - 0x05F768 + 1,  # ~3240 bytes
        encoding="Mixed: scalars + 2D maps",
        unit="% duty",
        notes="8 repeating map groups indexed by intake temperature. "
              "Each group contains wastegate duty cycle target and limit values. "
              "Stage1 raised all groups ~10-15% for higher boost.",
    ),
]

_06J906026AF_PATCHES = {
    "VMAX_275": PatchSet(
        name="Speed Limiter → 275 km/h",
        description="Raise speed limiter from stock 201 km/h to 275 km/h.",
        variant="MED17.5",
        sw_version="06J906026AF_CB.02.04.03",
        patches=[
            CalPatch(
                "Vmax Speed Limiter",
                PatchType.SPEED_LIMIT_OFF,
                offset=0x06318A,
                size=2,
                original_value=0x4E98,  # 20120 = 201.2 km/h
                patched_value=0x6B6C,   # 27500 = 275.0 km/h
                description="Speed limiter raised to 275 km/h (Stage1 value)",
                confirmed=True,
            ),
        ],
        confirmed=True,
    ),
    "VMAX_OFF": PatchSet(
        name="Speed Limiter Remove (320 km/h)",
        description="Effectively remove speed limiter (set to 320 km/h).",
        variant="MED17.5",
        sw_version="06J906026AF_CB.02.04.03",
        patches=[
            CalPatch(
                "Vmax Speed Limiter Remove",
                PatchType.SPEED_LIMIT_OFF,
                offset=0x06318A,
                size=2,
                original_value=0x4E98,  # 20120
                patched_value=0x7D00,   # 32000 = 320.0 km/h
                description="Speed limiter set to 320 km/h (Vmax file value)",
                confirmed=True,
            ),
        ],
        confirmed=True,
    ),
    "TORQUE_STAGE1": PatchSet(
        name="Torque Limiter Stage 1 (~420 Nm)",
        description="Raise torque limiter from ~330 Nm to ~420 Nm across RPM range. "
                    "Modifies BOTH primary and MoF shadow — CRITICAL for avoiding limp mode.",
        variant="MED17.5",
        sw_version="06J906026AF_CB.02.04.03",
        patches=[
            # Primary torque limiter — first breakpoint (different stock value)
            CalPatch(
                "Torque Limiter Primary [0] (idle)",
                PatchType.TORQUE_LIMIT,
                offset=0x04056C,
                size=2,
                original_value=0x0FA0,  # 4000
                patched_value=0x1068,   # 4200
                description="Primary torque limiter RPM point 0",
                confirmed=True,
            ),
            # MoF shadow — first breakpoint
            CalPatch(
                "Torque Limiter MoF Shadow [0] (idle)",
                PatchType.TORQUE_LIMIT,
                offset=0x05AB40,
                size=2,
                original_value=0x0FA0,  # 4000
                patched_value=0x1068,   # 4200
                description="MoF shadow torque limiter RPM point 0 — MUST match primary",
                confirmed=True,
            ),
            # Primary — remaining 16 breakpoints (all 0x0CE4 → 0x1068)
            *[CalPatch(
                f"Torque Limiter Primary [{i+1}]",
                PatchType.TORQUE_LIMIT,
                offset=0x04057C + (i * 16),
                size=2,
                original_value=0x0CE4,  # 3300
                patched_value=0x1068,   # 4200
                description=f"Primary torque limiter RPM point {i+1}",
                confirmed=True,
            ) for i in range(16)],
            # MoF shadow — remaining 16 breakpoints
            *[CalPatch(
                f"Torque Limiter MoF Shadow [{i+1}]",
                PatchType.TORQUE_LIMIT,
                offset=0x05AB50 + (i * 16),
                size=2,
                original_value=0x0CE4,  # 3300
                patched_value=0x1068,   # 4200
                description=f"MoF shadow torque limiter RPM point {i+1} — MUST match primary",
                confirmed=True,
            ) for i in range(16)],
        ],
        confirmed=True,
    ),
}

PROFILE_06J906026AF = FirmwareProfile(
    vag_pn="06J906026AF",
    bosch_hw="0261201954",
    sw_version="CB.02.04.03",
    ecu_variant="MED17.5",
    processor="TC1766",
    flash_size=1540096,
    description="2009 VW Passat/CC 2.0TSI CCTA — owner vehicle + eBay donor. "
                "Both units verified identical firmware (only IMMO mirror differs). "
                "KTag bench reads, WinOLS Stage1 and Stage1+Vmax diffs.",
    maps=_06J906026AF_MAPS,
    patches=_06J906026AF_PATCHES,
    notes="IMMO mirror region at 0x017F01-0x017F74 (77 bytes) — "
          "contains VIN-derived CS/MAC, differs between units but "
          "calibration code is byte-for-byte identical.\n"
          "EEPROM is 32KB, WFS4 immobilizer.\n"
          "VIN locations in EEPROM: 0x0000A0 / 0x000120 / 0x0001A0 (eBay unit), "
          "0x0040A0 / 0x004120 / 0x0041A0 (owner unit — 0x4000 offset from KTag read).\n"
          "VAG PN in EEPROM at: 0x000315 / 0x000328 (eBay), 0x004315 / 0x004328 (owner).",
)


# =============================================================================
# EEPROM IMMO data — confirmed from diff analysis
# =============================================================================

@dataclass
class EEPROMImmoMap:
    """Confirmed IMMO data locations in EEPROM from binary diffing."""
    ecu_variant: str
    eeprom_size: int
    immo_gen: str
    vin_offsets: list[int]          # Where VIN strings appear
    vag_pn_offsets: list[int]       # Where VAG part number appears
    immo_diff_byte_count: int       # How many bytes change in IMMO OFF
    immo_diff_pattern: str          # Description of the change pattern
    notes: str = ""


EEPROM_IMMO_MAPS = {
    "06J906026AF_32KB_WFS4": EEPROMImmoMap(
        ecu_variant="MED17.5",
        eeprom_size=32768,
        immo_gen="WFS4",
        vin_offsets=[0x0000A0, 0x000120, 0x0001A0],
        vag_pn_offsets=[0x000315, 0x000328],
        immo_diff_byte_count=189,
        immo_diff_pattern="Changes at repeating 0x80-byte intervals across EEPROM. "
                          "Modifies CS/MAC data blocks, not a single status byte. "
                          "Pattern: bytes at 0x82-0x83, 0x8A, 0xFC-0xFF, 0x102-0x103, 0x10A "
                          "repeat at +0x80 increments through the file.",
        notes="Diffed from eBay ECU stock (026AF.EPR) vs immo_off.eep. "
              "Owner car EEPROM has +0x4000 offset (KTag read artifact).",
    ),
    "1K0907115AL_128KB_WFS5": EEPROMImmoMap(
        ecu_variant="MED17.1",
        eeprom_size=131072,
        immo_gen="WFS5",
        vin_offsets=[0x0100A0, 0x010120, 0x0101A0],
        vag_pn_offsets=[0x010315, 0x010328],
        immo_diff_byte_count=147,
        immo_diff_pattern="ALL changes are single-byte: 0xB2 → 0xBF at offset 0x__8A "
                          "within each 128-byte EEPROM block. Extremely clean pattern — "
                          "one byte per block at a fixed position.",
        notes="Diffed from 1k0907115al.EPR vs 1k0907115al_immo off.bin. "
              "TC1796 (2048KB PFLASH). This is a Golf/Jetta MED17.1, not owner vehicle.",
    ),
}


# =============================================================================
# 07K906055 — ME17.5.5, CBTA 2.5L 5-cyl NA + CBUA 3.6L VR6, TC1766
# =============================================================================
# Source: KTag bench read of owner vehicle (07K906055M CBTA Passat 2013)
# Verification: IMMO OFF diff (07k.MPC vs 07k_immo_off_CS_ok.bin)
#
# IMPORTANT: VMAX address varies by suffix variant within same CB.02.03.00 SW.
# Owner bench dump (07K906055M CBTA): VMAX @ 0x056F62 (201.2 km/h confirmed).
# Flashdaten M__/N__ (9971 calibration): VMAX @ 0x0576EA (scanner confirmed).
# These are different calibration versions for the same PN — always use scanner.
#
# 13-variant corpus confirmed from 2024 VW flashdaten (SGML v2, key BiWbBuD101):
# Engine families: CBTA (2.5L 5-cyl NA), CBUA (3.6L VR6 FSI)
# Calibration families: M10M30g (CBTA Passat/Jetta NMS), M14D70g (CBTA Jetta),
#   M14D90g (CBUA Golf R/Passat R36), M14P10g, M14V14g, M14X10g
# =============================================================================

# Confirmed per-variant VMAX and REV addresses for 07K906055 CB.02.03.00 family
# Source: 2024 VW flashdaten corpus, scanner confidence=confirmed, all binary-verified
# cdkat: 1=EU OBD active, 0=not checked (NA NA market engines differ from EU)
_07K_VARIANT_ADDRS: dict[str, dict] = {
    # suffix: {speed_addr, speed_kmh, rev_addr, rev_rpm, engine}
    "AA": dict(speed_addr=0x56A32, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="CBTA", cal="M10M30g"),
    "AF": dict(speed_addr=0x5855C, speed_kmh=250, rev_addr=0x40BC0, rev_rpm=7196, engine="CBUA", cal="M14D90g"),
    "AG": dict(speed_addr=0x5855C, speed_kmh=250, rev_addr=0x40BC0, rev_rpm=7196, engine="CBUA", cal="M14D90g"),
    "AH": dict(speed_addr=0x56D10, speed_kmh=250, rev_addr=0x40B70, rev_rpm=7196, engine="CBTA", cal="M14D70g"),
    "AJ": dict(speed_addr=0x56D10, speed_kmh=250, rev_addr=0x40B70, rev_rpm=7196, engine="CBTA", cal="M14D70g"),
    "AK": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x49AFE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "BC": dict(speed_addr=0x59F9C, speed_kmh=250, rev_addr=0x40722, rev_rpm=8995, engine="CBTA", cal="M14P10g"),
    "DL": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x46BC6, rev_rpm=5911, engine="?",    cal="M14V14g"),
    "DM": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x40718, rev_rpm=8995, engine="?",    cal="M14V14g"),
    "M":  dict(speed_addr=0x576EA, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="CBUA", cal="M10M30g"),  # flashdaten
    "N":  dict(speed_addr=0x576EA, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="CBUA", cal="M10M30g"),
    "P":  dict(speed_addr=0x56A32, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="CBTA", cal="M10M30g"),
    "Q":  dict(speed_addr=0x56A32, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="CBTA", cal="M10M30g"),
    # Owner bench-dump (not in flashdaten corpus, different calibration from M__9971):
    "M_BENCH": dict(speed_addr=0x56F62, speed_kmh=201, rev_addr=None, rev_rpm=7196, engine="CBTA", cal="M10M30g"),
    # M14X00g calibration family (AP/AQ) — different VMAXNB table layout:
    # [25000, 0, 0, 1985, 1015, ...] vs standard [VMAX, 6, 6, 3000, ...]
    "AP": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x470F6, rev_rpm=5911, engine="CBTA", cal="M14X00g"),
    "AQ": dict(speed_addr=0x5D084, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X00g"),
    # M14P22g calibration family (BJ/BT) — same alternative VMAXNB table layout
    "BJ": dict(speed_addr=0x5A03C, speed_kmh=250, rev_addr=0x48D9E, rev_rpm=6400, engine="CBTA", cal="M14P22g"),
    "BT": dict(speed_addr=0x5C860, speed_kmh=250, rev_addr=0x49742, rev_rpm=6400, engine="CBUA", cal="M14P22g"),
    # M14X10g calibration family (CK/CL) — share same VMAX address 0x5D158
    "CK": dict(speed_addr=0x5D158, speed_kmh=250, rev_addr=0x49BDE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "CL": dict(speed_addr=0x5D158, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    # M14W01g calibration family (CM) — new family, alt VMAXNB format
    "CM": dict(speed_addr=0x5AE24, speed_kmh=250, rev_addr=0x40720, rev_rpm=7967, engine="CBUA", cal="M14W01g"),
    # M14X00g extended (DC/DD/DG) — all alt format, DC shares 0x5A7E8 with AP
    "DC": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x4910E, rev_rpm=6400, engine="CBTA", cal="M14X00g"),
    "DD": dict(speed_addr=0x5AD6C, speed_kmh=250, rev_addr=0x4075E, rev_rpm=7196, engine="CBTA", cal="M14X00g"),
    "DG": dict(speed_addr=0x5A854, speed_kmh=250, rev_addr=0x491AA, rev_rpm=6400, engine="CBTA", cal="M14X00g"),
    # M14X10g CBUA — DB shares 0x5D0AC with AK/CH/CN/CS group
    "DB": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x49AFE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    # M14X00g CBTA — DE/DJ/DN share 0x5A7E8 with AP/DC; DF/DK same VMAX different rev
    "DE": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x4910E, rev_rpm=6400, engine="CBTA", cal="M14X00g"),
    "DF": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x40756, rev_rpm=7196, engine="CBTA", cal="M14X00g"),
    "DH": dict(speed_addr=0x5A854, speed_kmh=250, rev_addr=0x40756, rev_rpm=7196, engine="CBTA", cal="M14X00g"),
    "DJ": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x4910E, rev_rpm=6400, engine="CBTA", cal="M14X00g"),
    "DK": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x40756, rev_rpm=7196, engine="CBTA", cal="M14X00g"),
    # DN shares 0x5A7E8 with AP/DC/DE/DJ (6400rpm market); DP extends CBUA at 0x5D084 (=AQ)
    "DN": dict(speed_addr=0x5A7E8, speed_kmh=250, rev_addr=0x470F6, rev_rpm=5911, engine="CBTA", cal="M14X00g"),
    "DP": dict(speed_addr=0x5D084, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X00g"),
    # M14V14g — DQ shares DL addr (5911rpm); DS/DT share DM addr (8995rpm)
    "DQ": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x46BC6, rev_rpm=5911, engine="?",    cal="M14V14g"),
    "DS": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x40718, rev_rpm=8995, engine="?",    cal="M14V14g"),
    "DT": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x40718, rev_rpm=8995, engine="?",    cal="M14V14g"),
    # M14X10g extended variants — CH/CN/CS share 0x5D0AC with AK/DB; CT/DA share 0x5D158 with CK/CL
    "CH": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x49AFE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "CN": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x49AFE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "CP": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    "CQ": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    "CR": dict(speed_addr=0x5D630, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    "AL": dict(speed_addr=0x5D630, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    "CS": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x49AFE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "CT": dict(speed_addr=0x5D158, speed_kmh=250, rev_addr=0x49BDE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "DA": dict(speed_addr=0x5D158, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    # M14X10g — CJ shares 0x5D0AC with AK/CH/CN/CS/DB group
    "CJ": dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
    # M14V17g — new family near M14V14g; EC=5911rpm, ED=8995rpm
    "EC": dict(speed_addr=0x598E0, speed_kmh=250, rev_addr=0x46C2C, rev_rpm=5911, engine="?",    cal="M14V17g"),
    "ED": dict(speed_addr=0x598E0, speed_kmh=250, rev_addr=0x40756, rev_rpm=8995, engine="?",    cal="M14V17g"),
    # M20A10gg — latest variant (EK SW 6508), newest cal family in corpus
    "EK": dict(speed_addr=0x5C930, speed_kmh=250, rev_addr=0x40756, rev_rpm=7967, engine="CBUA", cal="M20A10gg"),
    # M10M40g — early SW 1011/1112 (AB/AC): std format 201 km/h at 0x55672 (≠ M10M30g)
    "AB": dict(speed_addr=0x55672, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="?",    cal="M10M40g"),
    "AC": dict(speed_addr=0x55672, speed_kmh=201, rev_addr=0x40B12, rev_rpm=7196, engine="?",    cal="M10M40g"),
    # M14P10g CBUA (G): alt format 0x5C764 (BC=M14P10g CBTA at 0x59F9C — different layout)
    "G":  dict(speed_addr=0x5C764, speed_kmh=250, rev_addr=0x49662, rev_rpm=6400, engine="CBUA", cal="M14P10g"),
    # M14O00g — new family (H)
    "H":  dict(speed_addr=0x59EE8, speed_kmh=250, rev_addr=0x48D0E, rev_rpm=6400, engine="?",    cal="M14O00g"),
    # M14P40g — new family (J), adjacent to BJ M14P22g
    "J":  dict(speed_addr=0x5A034, speed_kmh=250, rev_addr=0x40722, rev_rpm=8995, engine="?",    cal="M14P40g"),
    # M14V14g extensions: K=5911rpm (DL/DQ group), L=8995rpm (DM/DS/DT group)
    "K":  dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x46BC6, rev_rpm=5911, engine="?",    cal="M14V14g"),
    "L":  dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x40718, rev_rpm=8995, engine="?",    cal="M14V14g"),
    # M14P20g — new family (A suffix SW 8755), alt format near P22g
    "A":  dict(speed_addr=0x5A030, speed_kmh=250, rev_addr=0x40722, rev_rpm=8995, engine="CBTA", cal="M14P20g"),
    # M14P10g CBUA — BE at 0x5C7C0 (G_=0x5C764 CBUA; BC=0x59F9C CBTA — three P10g layouts)
    "BE": dict(speed_addr=0x5C7C0, speed_kmh=250, rev_addr=0x49742, rev_rpm=6400, engine="CBUA", cal="M14P10g"),
    # M14V14g — BR=5911rpm (DL/DQ/K group); BS=8995rpm (DM/DS/DT/L group)
    "BR": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x46BC6, rev_rpm=5911, engine="?",    cal="M14V14g"),
    "BS": dict(speed_addr=0x5986C, speed_kmh=250, rev_addr=0x40718, rev_rpm=8995, engine="?",    cal="M14V14g"),
    # M14X00g CBTA — CB shares 0x5AD6C with DD (same layout)
    "CB": dict(speed_addr=0x5AD6C, speed_kmh=250, rev_addr=0x4075E, rev_rpm=7196, engine="CBTA", cal="M14X00g"),
    # M14X10g CBUA — D_/E_ share 0x5D0AC with AK/CH/CN/CS/DB/CJ group
    "D":  dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x49AFE, rev_rpm=6400, engine="CBUA", cal="M14X10g"),
    "E":  dict(speed_addr=0x5D0AC, speed_kmh=250, rev_addr=0x40786, rev_rpm=7967, engine="CBUA", cal="M14X10g"),
}

_07K906055M_MAPS = [
    # VMAX address is calibration-version-specific — see _07K_VARIANT_ADDRS.
    # Owner bench dump (07K906055M CBTA, KTag read): VMAX @ 0x056F62
    MapAddress(
        "VMAX_SPEED_LIMITER_BENCH",
        offset=0x056F62,
        size_bytes=2,
        element_size=2, rows=1, cols=1,
        encoding="uint16 LE, value = km/h × 100",
        unit="km/h × 100",
        notes="Owner bench-read calibration (07K906055M CBTA Passat 2013, KTag). "
              "201.2 km/h stock confirmed. NOT valid for flashdaten M__9971 (different cal). "
              "For flashdaten M__/N__: use 0x0576EA. Use scanner find_speed_limiter() per file.",
    ),
]

_07K906055M_PATCHES = {
    "VMAX_250": PatchSet(
        name="Speed Limiter → 250 km/h",
        description="Raise speed limiter from stock 201 km/h to 250 km/h. "
                    "Address 0x056F62 is for owner bench-dump calibration only — "
                    "use scanner for flashdaten variants.",
        variant="ME17.5.5",
        sw_version="07K906055M",
        patches=[
            CalPatch(
                "Vmax Speed Limiter",
                PatchType.SPEED_LIMIT_OFF,
                offset=0x056F62,
                size=2,
                original_value=0x4E98,  # 20120 = 201.2 km/h
                patched_value=0x61A8,   # 25000 = 250.0 km/h
                description="Speed limiter raised to 250 km/h (owner bench-dump cal)",
                confirmed=True,
            ),
        ],
        confirmed=True,
    ),
    "IMMO_OFF": PatchSet(
        name="Immobilizer Bypass (PFLASH)",
        description="PFLASH-side IMMO disable. 2 changes: flag + checksum correction. "
                    "EEPROM IMMO OFF also required for full bypass.",
        variant="ME17.5.5",
        sw_version="07K906055M",
        patches=[
            CalPatch(
                "IMMO Flag",
                PatchType.DTC_OFF,
                offset=0x005630,
                size=4,
                original_value=0x2220028B,
                patched_value=0x12820000,
                description="IMMO status flag in PFLASH",
                confirmed=True,
            ),
            CalPatch(
                "IMMO Checksum Correction",
                PatchType.DTC_OFF,
                offset=0x00FEF8,
                size=4,
                original_value=0x2BA0FB2E,
                patched_value=0xE94C0F57,
                description="Block checksum correction for IMMO flag change",
                confirmed=True,
            ),
        ],
        confirmed=True,
    ),
}

PROFILE_07K906055M = FirmwareProfile(
    vag_pn="07K906055M",
    bosch_hw="",
    sw_version="CB.02.03.00",
    ecu_variant="ME17.5.5",
    processor="TC1766",
    flash_size=1540096,
    description="2013 VW Passat 2.5L 5-cyl CBTA — naturally aspirated. "
                "Owner vehicle (KTag bench read) + 13-variant flashdaten corpus. "
                "Also covers CBUA 3.6L VR6 FSI variants (AF/AG/AK, Golf R/Passat R36).",
    maps=_07K906055M_MAPS,
    patches=_07K906055M_PATCHES,
    notes=(
        "Naturally aspirated 2.5L (CBTA) — no boost/wastegate maps. "
        "Also includes 3.6L VR6 FSI (CBUA): AF/AG/AK/AQ/BT/CK/CL/CM (multiple cal families). "
        "VMAX address varies by suffix — use scanner find_speed_limiter(conf='confirmed'). "
        "Owner bench dump (M CBTA): VMAX @ 0x056F62 (different cal from flashdaten M__9971). "
        "Flashdaten M__/N__ (M10M30g): VMAX @ 0x0576EA. "
        "Flashdaten AA/P/Q (M10M30g): VMAX @ 0x056A32. "
        "VMAXNB table formats: std [VMAX,6,6,3000,...] for M10M30g/M14D70g/M14D90g/M14P10g; "
        "alt [25000,0,0,1985,...] for M14X00g/M14P22g/M14W01g/M14X10g (all newer families). "
        "Calibration families confirmed: M10M30g, M14D70g, M14D90g, M14P10g, "
        "M14P22g, M14V14g, M14W01g, M14X00g, M14X10g (9 families, 23 variants). "
        "Rev limits (23-variant corpus): 5911 (AP/DC/DG/DL market), 6400 (AK/BJ/BT/CK/DC/DG), "
        "7196 (AA/AF/AG/AH/AJ/DD/M/N/P/Q base), 7967 (AQ/CL/CM CBUA), 8995 (BC/DM). "
        "All 53 flashdaten variants confirmed (54 with bench dump): BCB key BiWbBuD101, CB.02.03.00, 1504KB TC1766. "
        "IMMO OFF requires BOTH PFLASH patch AND EEPROM modification. "
        "Torque limiter structure differs from turbo MED17.5 (no 17-pt stride-16 pattern). "
    ),
)


# =============================================================================
# Profile registry
# =============================================================================

# =============================================================================
# 06J906026xx — CB.02.03.00 family (EA888 Gen1/1.5 CCTA/CCZA, 200HP)
# =============================================================================
# 21 variants confirmed from 2024 VW flashdaten (SGML v2, key BiWbBuD101)
# VMAX and rev addresses vary by suffix — scanner find_speed_limiter() with
# confidence='confirmed' returns the correct address for each variant.
# CD block: dynamic via DAMOS_CCZB map_cd_names_to_binary() — 77 params found.
# CDHSH=0x00 in ALL 21 variants (downstream O2 heater diag disabled at OEM).
# CDKAT=0x01 in AB/BT/CA/CB/CM/CS/CT/DA/DN/DP/FF (EU OBD active).
# CDKAT=0x00 in EF/EG/EH/EL/EQ/FK/FM/FT/GA/GD (non-OBD market variants).
# Speed/rev confirmed addresses (scanner output, confidence=confirmed):
#   AB/FF: VMAX@0x6139A 210km/h, rev@0x40E42 7196RPM
#   BT/CA/CB: VMAX@0x60E52 210km/h, rev@0x40D0E 7196RPM
#   CM: VMAX@0x62B42 210km/h, rev@0x40D5C 7196RPM
#   CS: VMAX@0x624D6 210km/h, rev@0x40D5C 7196RPM
#   CT: VMAX@0x6318A 201km/h, rev@0x40E8A 7196RPM
#   DA: VMAX@0x64A94 201km/h, rev@0x49744 5988RPM
#   DN/DP: VMAX@0x64A94, rev@0x54082 6682RPM
#   EF/EG/FT/GA/GD: VMAX@0x65364, rev@0x498F2 5734RPM
#   EH/EL/EQ/FM: VMAX@0x64CEC, rev@0x497EA/0x49550 5734/6400RPM
#   FK: VMAX@0x64E84, rev@0x49C32 5734RPM

_06J_CB0203_MAPS = [
    # VMAX addresses vary per suffix — no single fixed address.
    # See scanner.find_speed_limiter(binary, confidence='confirmed') for each file.
    # Per-variant confirmed addresses in _06J_CB0203_VARIANT_ADDRS below.
]

# Confirmed per-variant VMAX and REV addresses for CB.02.03.00 family
# Source: 2024 VW flashdaten, scanner confidence=confirmed, binary-read verified
_06J_CB0203_VARIANT_ADDRS: dict[str, dict] = {
    # suffix: {speed_addr, speed_kmh, rev_addr, rev_rpm, cdkat}
    # cdkat=1 → EU OBD (catalyst monitor active); cdkat=0 → non-OBD market
    "AB": dict(speed_addr=0x6139A, speed_kmh=210, rev_addr=0x40E42, rev_rpm=7196, cdkat=1),
    "BT": dict(speed_addr=0x60E52, speed_kmh=210, rev_addr=0x40D0E, rev_rpm=7196, cdkat=1),
    "CA": dict(speed_addr=0x60E52, speed_kmh=210, rev_addr=0x40D0E, rev_rpm=7196, cdkat=1),
    "CB": dict(speed_addr=0x60E52, speed_kmh=210, rev_addr=0x40D0E, rev_rpm=7196, cdkat=1),
    "CM": dict(speed_addr=0x62B42, speed_kmh=210, rev_addr=0x40D5C, rev_rpm=7196, cdkat=1),
    "CS": dict(speed_addr=0x624D6, speed_kmh=210, rev_addr=0x40D5C, rev_rpm=7196, cdkat=1),
    "CT": dict(speed_addr=0x6318A, speed_kmh=201, rev_addr=0x40E8A, rev_rpm=7196, cdkat=1),  # same VMAX as CB.02.04.03 AF
    "DA": dict(speed_addr=0x64A94, speed_kmh=201, rev_addr=0x49744, rev_rpm=5988, cdkat=1),
    "DN": dict(speed_addr=0x64A94, speed_kmh=190, rev_addr=0x54082, rev_rpm=6682, cdkat=1),
    "DP": dict(speed_addr=0x64A94, speed_kmh=201, rev_addr=0x54082, rev_rpm=6682, cdkat=1),
    "EF": dict(speed_addr=0x65364, speed_kmh=190, rev_addr=0x498F2, rev_rpm=5734, cdkat=0),
    "EG": dict(speed_addr=0x65364, speed_kmh=200, rev_addr=0x498F2, rev_rpm=5734, cdkat=0),
    "EH": dict(speed_addr=0x64CEC, speed_kmh=200, rev_addr=0x497EA, rev_rpm=5734, cdkat=0),
    "EL": dict(speed_addr=0x64CEC, speed_kmh=210, rev_addr=0x497EA, rev_rpm=5734, cdkat=0),
    "EQ": dict(speed_addr=0x64CEC, speed_kmh=210, rev_addr=0x49550, rev_rpm=6400, cdkat=0),
    "FF": dict(speed_addr=0x6139A, speed_kmh=210, rev_addr=0x40E42, rev_rpm=7196, cdkat=1),  # shares layout with AB
    "FK": dict(speed_addr=0x64E84, speed_kmh=210, rev_addr=0x49C32, rev_rpm=5734, cdkat=0),
    "FM": dict(speed_addr=0x64CEC, speed_kmh=210, rev_addr=0x497EA, rev_rpm=5734, cdkat=0),  # CCZA engine
    "FT": dict(speed_addr=0x65364, speed_kmh=190, rev_addr=0x498F2, rev_rpm=5734, cdkat=0),
    "GA": dict(speed_addr=0x65364, speed_kmh=200, rev_addr=0x498F2, rev_rpm=5734, cdkat=0),
    "GD": dict(speed_addr=0x65364, speed_kmh=190, rev_addr=0x498F2, rev_rpm=5734, cdkat=0),
    # Audi Brand-A variants — same CB.02.03.00 platform, BCB key BiWbBuD101, 1504KB TC1766
    # 77 DAMOS CCZB params confirmed. VMAXNB std format [VMAX,6,6,3000,...]. cdkat=1 (EU OBD).
    "8J0907115AE": dict(speed_addr=0x0638CA, speed_kmh=202, rev_addr=0x049A44, rev_rpm=5988, cdkat=1),  # TT 2.0T CCTA 200HP
    "8P0907115BA": dict(speed_addr=0x06619C, speed_kmh=253, rev_addr=0x04B6EC, rev_rpm=6400, cdkat=1),  # A3 2.0T BWA/CCTA 200HP
    # Note: AJ is TC1796 (2MB flash) — address space shifts vs 1504KB TC1766 variants
    "8J0907115AJ": dict(speed_addr=0x06EDE2, speed_kmh=254, rev_addr=0x04EA00, rev_rpm=6400, cdkat=1),  # TT 2.0T CCTA, 2048KB TC1796
    "8J0907115BC": dict(speed_addr=0x069A58, speed_kmh=300, rev_addr=0x04C07C, rev_rpm=6400, cdkat=1),  # TT 2.0T uncapped (300km/h), 1504KB
    "8P0907115BB": dict(speed_addr=0x0677C6, speed_kmh=202, rev_addr=0x04A0A4, rev_rpm=6400, cdkat=1),  # A3 2.0T 1504KB
    "8P0907115BC": dict(speed_addr=0x06B2FA, speed_kmh=202, rev_addr=0x04B9F8, rev_rpm=6400, cdkat=1),  # A3 2.0T 2048KB TC1796
    "8P7907115K":  dict(speed_addr=0x0696AC, speed_kmh=300, rev_addr=0x04C07C, rev_rpm=6400, cdkat=1),  # A3 Sportback uncapped, 1504KB
    "8P7907115G":  dict(speed_addr=0x05E1A0, speed_kmh=250, rev_addr=0x040D36, rev_rpm=7196, cdkat=1),  # A3 Sportback 250km/h alt-VMAXNB
    "8P7907115N":  dict(speed_addr=0x0699F0, speed_kmh=300, rev_addr=0x04C080, rev_rpm=6400, cdkat=1),  # A3 Sportback uncapped, 1504KB
    "8P0907115Q":  dict(speed_addr=0x062E2A, speed_kmh=203, rev_addr=0x040E42, rev_rpm=7196, cdkat=1),  # A3 2.0T 203km/h market cal
    "8P7907115F":  dict(speed_addr=0x060C1A, speed_kmh=254, rev_addr=0x040E36, rev_rpm=7196, cdkat=1),  # A3 Sportback 2.0T
    "8P7907115M":  dict(speed_addr=0x0696AC, speed_kmh=300, rev_addr=0x04C07C, rev_rpm=6400, cdkat=1),  # A3 Sportback uncapped (=K layout)
    "8P0907115M":  dict(speed_addr=0x06597E, speed_kmh=203, rev_addr=0x041F1A, rev_rpm=7196, cdkat=1),  # A3 2.0T 2048KB TC1796
    # 1K0907115 BiWbBuD101 variants — Golf V / Jetta 2.0T FSI (same CB.02.03.00 SW lineage)
    # Part number prefix changed (VW Golf vs Audi), identical address structure.
    # AS/AT confirmed exact match to 8P0907115BB/BC respectively.
    "1K0907115AB": dict(speed_addr=0x0615D2, speed_kmh=250, rev_addr=0x0607CE, rev_rpm=5988, cdkat=1),  # Golf V 2.0T 250km/h, 1504KB
    "1K0907115AH": dict(speed_addr=0x0615D2, speed_kmh=250, rev_addr=0x0607CE, rev_rpm=5988, cdkat=1),  # Golf V 2.0T 250km/h, 1504KB
    "1K0907115AP": dict(speed_addr=0x0675C2, speed_kmh=201, rev_addr=0x04A0A0, rev_rpm=6400, cdkat=1),  # Golf V 2.0T 201km/h, 1504KB
    "1K0907115AQ": dict(speed_addr=0x06B052, speed_kmh=201, rev_addr=0x04B9E0, rev_rpm=6400, cdkat=1),  # Golf V 2.0T 201km/h, 2048KB TC1796
    "1K0907115AS": dict(speed_addr=0x0677C6, speed_kmh=201, rev_addr=0x04A0A4, rev_rpm=6400, cdkat=1),  # Golf V 2.0T (≡ 8P0907115BB addr)
    "1K0907115AT": dict(speed_addr=0x06B2FA, speed_kmh=201, rev_addr=0x04B9F8, rev_rpm=6400, cdkat=1),  # Golf V 2.0T (≡ 8P0907115BC addr)
}

_06J_CB0203_PATCHES: dict = {}

# =============================================================================
# CodeRobert EA113/EA888 FSI — MED17.5, 2048KB TC1766, BCB key: CodeRobert
# =============================================================================
# Source: 2024 Audi Brand-A flashdaten, 204-file SGO corpus
# Coverage: 35 variants across 8J0907115, 8P0907115, 8P7907115, 1K0907115, 1K8907115
#
# This is a DISTINCT software lineage from CB.02.03.00 (BiWbBuD101).
# All binaries are 2048KB (TC1766 w/ full 2MB flash).
# BCB key: CodeRobert — different from BiWbBuD101 key used by CB.02.03.00 family.
# Speed values: 165km/h (market governor), 192, 246, 256km/h (uncapped).
# Rev limit: 7168 RPM (typical), 8192 RPM (detected as possible FW constant).
# Applies to: EA113 2.0T FSI (naturally aspirated) and early EA888 2.0 TFSI.
#
# Address clusters (confirmed by scanner, confidence='confirmed' or 'medium'):
#   Cluster A: spd=0x1CA866 / rev=0x1C4F98  — 8 variants  (165km/h, 7168rpm)
#   Cluster B: spd=0x1CAE3E / rev=0x1C51E6  — 5 variants  (165km/h, 7168rpm)
#   Cluster C: spd=0x1CAE42 / rev=0x1C51E6  — 3 variants  (165km/h, 7168rpm)
#   Cluster D: spd=0x0B60C8 / rev=0x1C4C50  — 5 variants  (246km/h, 8192rpm)
#   Cluster E: spd=0x0BACF8/0x0BAD04 / rev=0x1C51E6  — 3 variants (246km/h, 7168rpm)
#   Cluster F: spd=0x1C9EB2 / rev=0x1C4F72  — 2 variants  (165km/h, 7168rpm)
#   Cluster G: spd=0x1D292A / rev=0x1C4F98  — 2 variants  (192km/h, 7168rpm)
#   Cluster H: spd=0x1DDC8E / rev=0x1C54A0  — 2 variants  (256km/h, 7168rpm)
#   Cluster I: spd=0x1DE2C6 / rev=0x1C5500  — 2 variants  (256km/h, 7168rpm) [1K8]
# =============================================================================
_CODEROBERT_EA113_VARIANT_ADDRS: dict[str, dict] = {
    # ── Cluster A: 8 variants, 165km/h, 7168rpm ───────────────────────────────
    "1K0907115J":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "1K0907115K":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "1K0907115M":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "1K0907115N":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "8P0907115G":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "8P0907115K":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "8P0907115L":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "8P0907115N":  dict(speed_addr=0x1CA866, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    # Cluster A sub-variant (4-byte shift in speed addr only)
    "1K0907115L":  dict(speed_addr=0x1CA86A, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "8P0907115H":  dict(speed_addr=0x1CA86A, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    "8P0907115S":  dict(speed_addr=0x1CA86A, speed_kmh=165, rev_addr=0x1C4F98, rev_rpm=7168),
    # ── Cluster B: 5 variants, 165km/h, 7168rpm ───────────────────────────────
    "1K0907115Q":  dict(speed_addr=0x1CAE3E, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    "1K0907115R":  dict(speed_addr=0x1CAE3E, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    "1K0907115T":  dict(speed_addr=0x1CAE3E, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    "8P0907115AA": dict(speed_addr=0x1CAE3E, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    "8P0907115T":  dict(speed_addr=0x1CAE3E, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    # ── Cluster C: 3 variants, 165km/h, 7168rpm ───────────────────────────────
    "1K0907115H":  dict(speed_addr=0x1CAE42, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    "1K0907115S":  dict(speed_addr=0x1CAE42, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    "8P0907115P":  dict(speed_addr=0x1CAE42, speed_kmh=165, rev_addr=0x1C51E6, rev_rpm=7168),
    # ── Cluster D: 5 variants, 246km/h, ~8192rpm ──────────────────────────────
    # Note: 8192rpm from scanner likely a FW structure constant — not actual redline.
    # Rev at 0x1C4C50 may need Ghidra validation; approach with caution when patching.
    "1K0907115A":  dict(speed_addr=0x0B60C8, speed_kmh=246, rev_addr=0x1C4C50, rev_rpm=7168),
    "1K0907115D":  dict(speed_addr=0x0B60C8, speed_kmh=246, rev_addr=0x1C4C50, rev_rpm=7168),
    "1K0907115E":  dict(speed_addr=0x0B60C8, speed_kmh=246, rev_addr=0x1C4C50, rev_rpm=7168),
    "8P0907115A":  dict(speed_addr=0x0B60C8, speed_kmh=246, rev_addr=0x1C4C50, rev_rpm=7168),
    "8P0907115D":  dict(speed_addr=0x0B60C8, speed_kmh=246, rev_addr=0x1C4C50, rev_rpm=7168),
    # ── Cluster E: 3 variants, 246km/h, 7168rpm ───────────────────────────────
    "8J0907115N":  dict(speed_addr=0x0BACF8, speed_kmh=246, rev_addr=0x1C51E6, rev_rpm=7168),
    "8J0907115P":  dict(speed_addr=0x0BACF8, speed_kmh=246, rev_addr=0x1C51E6, rev_rpm=7168),
    "8J0907115B":  dict(speed_addr=0x0BAD04, speed_kmh=246, rev_addr=0x1C51E6, rev_rpm=7168),
    # ── Cluster F: 2 variants, 165km/h, 7168rpm ───────────────────────────────
    "1K0907115B":  dict(speed_addr=0x1C9EB2, speed_kmh=165, rev_addr=0x1C4F72, rev_rpm=7168),
    "8P0907115B":  dict(speed_addr=0x1C9EB2, speed_kmh=165, rev_addr=0x1C4F72, rev_rpm=7168),
    # ── Cluster G: 2 variants, 192km/h, 7168rpm ───────────────────────────────
    "8J0907115":   dict(speed_addr=0x1D292A, speed_kmh=192, rev_addr=0x1C4F98, rev_rpm=7168),
    "8J0907115H":  dict(speed_addr=0x1D292A, speed_kmh=192, rev_addr=0x1C4F98, rev_rpm=7168),
    # ── Cluster H: 2 variants, 256km/h, 7168rpm ───────────────────────────────
    "8P0907115AB": dict(speed_addr=0x1DDC8E, speed_kmh=256, rev_addr=0x1C54A0, rev_rpm=7168),
    "8P0907115AP": dict(speed_addr=0x1DDC8E, speed_kmh=256, rev_addr=0x1C54A0, rev_rpm=7168),
    # ── Cluster I: 2 variants, 256km/h, 7168rpm — 1K8 platform ───────────────
    "1K8907115B":  dict(speed_addr=0x1DE2C6, speed_kmh=256, rev_addr=0x1C5500, rev_rpm=7168),
    "1K8907115F":  dict(speed_addr=0x1DE2C6, speed_kmh=256, rev_addr=0x1C5500, rev_rpm=7168),
}

PROFILE_06J_CB0203 = FirmwareProfile(
    vag_pn="06J906026",
    bosch_hw="0261S04054",
    sw_version="CB.02.03.00",
    ecu_variant="MED17.5",
    processor="TC1766",
    flash_size=1540096,
    description="EA888 Gen1/1.5 CCTA/CCZA 200HP — CB.02.03.00 family. "
                "21 VW + 13 Audi variants confirmed from 2024 flashdaten. "
                "BCB key: BiWbBuD101. DAMOS CCZB profile maps 77 CD params dynamically. "
                "Note: 8J0907115AJ uses TC1796 (2048KB flash) — addresses shift vs 1504KB TC1766.",
    maps=_06J_CB0203_MAPS,
    patches=_06J_CB0203_PATCHES,
    notes=(
        "CB.02.03.00: predecessor to CB.02.04.03 (06J906026AF). "
        "VMAX/rev addresses shift by up to 0x23AE bytes between suffixes — "
        "use scanner find_speed_limiter(conf='confirmed') per file. "
        "CDHSH=0x00 across all 21 variants (OEM-disabled downstream O2 heater diag). "
        "CDKAT=0x01 (EU OBD): AB/BT/CA/CB/CM/CS/CT/DA/DN/DP/FF. "
        "CDKAT=0x00 (non-OBD): EF/EG/EH/EL/EQ/FK/FM/FT/GA/GD. "
        "All variants: 1504KB PFLASH (TC1766), CB.02.03.00 Bosch SW string. "
        "VMAXNB table structure (confirmed by binary read): "
        "[..., 25000(250km/h alt), VMAX_EU, VMAX_EU, 6, 6, 3000, 5000, 8000, 10000, 15000, 20000, 0, 500, ...]. "
        "Scanner hits VMAX_EU (second occurrence of EU speed limit value). "
        "CT/4300 has simpler pre-context [0,0,0,0] before VMAX_EU (no alt-market entries). "
        "DA/DN/DP/EF+ have [30000(300), 25000(250), 25000(250), VMAX_EU, VMAX_EU, ...] structure. "
        "To patch: write target speed × 100 as uint16 LE at scanner-reported address."
    ),
)

FIRMWARE_PROFILES: dict[str, FirmwareProfile] = {
    "06J906026AF": PROFILE_06J906026AF,
    "06J906026_CB0203": PROFILE_06J_CB0203,
    "07K906055M": PROFILE_07K906055M,
    "06E906023A": FirmwareProfile(
        vag_pn="06E906023A",
        bosch_hw="1037517998",
        sw_version="06E906023A",
        ecu_variant="MED17.1",
        processor="TC1797",
        flash_size=4194304,
        description="Audi 3.0T TFSI Supercharged (C7 A6/A7/A8)",
        maps=[],
        patches={},
        notes=(
            "MED17.1 TC1797 4MB PFLASH + 64KB DFLASH. "
            "Speed 257 km/h @ 0x39DF82. AOUV @ 0x0282EA. "
            "No Dataset(0x60) block. 06E FRF: BCB compressed. "
            "Bench dump fully scannable."
        ),
    ),
    "03H906023A": FirmwareProfile(
        vag_pn="03H906023A",
        bosch_hw="1037517998",
        sw_version="03H906023A",
        ecu_variant="MED17.1",
        processor="TC1797",
        flash_size=4194304,
        description="Porsche Cayenne V6 (92A)",
        maps=[],
        patches={},
        notes=(
            "MED17.1 TC1797 4MB. Speed 180 km/h. AOUV @ 0x027402. "
            "Same block layout as 06E. 2011+2013 bench dumps validated."
        ),
    ),
    "03L906018": FirmwareProfile(
        vag_pn="03L906018",
        bosch_hw="",
        sw_version="03L906018",
        ecu_variant="EDC17C46",
        processor="TC1793",
        flash_size=4194304,
        description="Audi 2.0 TDI Diesel (A4/A5/A6/Q5)",
        maps=[],
        patches={},
        notes=(
            "EDC17C46 diesel, BCB Type1 FRF confirmed. "
            "CD block: ✓ (emissions_full 23/23). "
            "No AOUV (diesel — no variable oil pump). "
            "300+ FRFs in Audi flashdaten. "
            "Covers 03L906018/019/022/023 sub-families. "
            "DPF/EGR/AdBlue delete candidate."
        ),
    ),
    "07P906023": FirmwareProfile(
        vag_pn="07P906023",
        bosch_hw="",
        sw_version="07P906023",
        ecu_variant="MED17.1",
        processor="TC1797",
        flash_size=4194304,
        description="Audi/VW 4.2L V8 FSI (S4/S5/A8/Q7/Touareg)",
        maps=[],
        patches={},
        notes=(
            "MED17.1 TC1797 4MB. BCB Type1 FRF confirmed. "
            "CD block: ✓ (emissions_full 23/23). "
            "18 FRFs in Audi flashdaten. "
            "Covers 07P906023 + 07P906027."
        ),
    ),
    "4G0906014": FirmwareProfile(
        vag_pn="4G0906014",
        bosch_hw="",
        sw_version="4G0906014",
        ecu_variant="EDC17CP44",
        processor="TC1797",
        flash_size=4194304,
        description="Audi A6/A7 C7 3.0 TDI V6",
        maps=[],
        patches={},
        notes=(
            "EDC17CP44 TC1797 4MB. BCB Type1 FRF confirmed. "
            "CD block: ✓ (emissions_full 23/23). "
            "Speed limiter: 200 km/h found. "
            "20 FRFs in Audi flashdaten. "
            "DPF/EGR/AdBlue delete candidate."
        ),
    ),
    "4H0906014": FirmwareProfile(
        vag_pn="4H0906014",
        bosch_hw="",
        sw_version="4H0906014",
        ecu_variant="EDC17CP44",
        processor="TC1797",
        flash_size=4194304,
        description="Audi A8 D4 3.0/4.0 TDI V6/V8",
        maps=[],
        patches={},
        notes=(
            "EDC17CP44 TC1797 4MB. BCB Type1 FRF confirmed. "
            "CD block: ✓ (emissions_full 23/23). "
            "Same platform as 4G0 (A6/A7 C7). "
            "20 FRFs in Audi flashdaten."
        ),
    ),
    "03L906019": FirmwareProfile(
        vag_pn="03L906019",
        bosch_hw="",
        sw_version="03L906019",
        ecu_variant="EDC17C46",
        processor="TC1793",
        flash_size=4194304,
        description="Audi 2.0 TDI Diesel (A4/A5/Q5 alternate)",
        maps=[],
        patches={},
        notes=(
            "EDC17C46 diesel. BCB Type1 confirmed. "
            "CD block: ✓ (emissions_full 23/23). "
            "Same ECU platform as 03L906018."
        ),
    ),
    "03L906022": FirmwareProfile(
        vag_pn="03L906022",
        bosch_hw="",
        sw_version="03L906022",
        ecu_variant="EDC17C46",
        processor="TC1793",
        flash_size=4194304,
        description="Audi 2.0 TDI Diesel (A4/A5/Q5 B8)",
        maps=[],
        patches={},
        notes=(
            "EDC17C46 diesel. BCB Type1 confirmed. "
            "CD block: ✓ (emissions_full 23/23). "
            "Same ECU platform as 03L906018."
        ),
    ),
}


_FAMILY_ALIASES: dict[str, str] = {
    # 03L TDI sub-families all share the same ECU platform
    "03L906019": "03L906018",
    "03L906022": "03L906018",
    "03L906023": "03L906018",
    "03L906027": "03L906018",
    # 07P V8 sub-families
    "07P906027": "07P906023",
    # 03H Cayenne sub-families (MED17.1 only)
    "03H997023": "03H906023",
    # 4G0 A6/A7 TDI
    "4H0906014": "4G0906014",
}


def get_profile(vag_pn: str) -> FirmwareProfile | None:
    """
    Look up a firmware profile by VAG part number.

    Tries exact match first, then progressively shorter prefixes to handle
    hardware revision suffixes (e.g. 06J906026AFB → 06J906026AF).
    Falls back to family aliases for sub-families that share a platform
    (e.g. 03L906022 → 03L906018).
    """
    pn = vag_pn.replace(" ", "").upper()
    # Exact match first
    if pn in FIRMWARE_PROFILES:
        return FIRMWARE_PROFILES[pn]
    # Try shorter prefixes (drop 1-3 trailing chars)
    for trim in range(1, 4):
        prefix = pn[:-trim] if len(pn) > trim else ""
        if prefix in FIRMWARE_PROFILES:
            return FIRMWARE_PROFILES[prefix]
    # Try family aliases (e.g. 03L906022BE → 03L906022 → 03L906018)
    base9 = pn[:9] if len(pn) >= 9 else pn
    if base9 in _FAMILY_ALIASES:
        return FIRMWARE_PROFILES.get(_FAMILY_ALIASES[base9])
    return None


def get_profile_by_bosch(bosch_hw: str) -> FirmwareProfile | None:
    """Look up a firmware profile by Bosch hardware number."""
    for profile in FIRMWARE_PROFILES.values():
        if profile.bosch_hw == bosch_hw:
            return profile
    return None


def list_confirmed_patches(vag_pn: str) -> list[str]:
    """Return names of confirmed patch sets for a firmware version."""
    profile = get_profile(vag_pn)
    if not profile:
        return []
    return [k for k, v in profile.patches.items() if v.confirmed]


# =============================================================================
# Scanner-discovered profiles from 1798-file VW collection
# =============================================================================
# These profiles were found via Layer 2 pattern matching on stock binaries.
# Addresses are validated by structural fingerprint (17-pt stride-16 torque
# pair with MoF shadow match), NOT by diff against a known tune.
# Confidence: "scanner" — structural match but no tune diff to confirm.

SCANNER_DISCOVERED_PROFILES = {
    "06J906026B": {
        "description": "Passat/Golf 1.8 TFSI, MED17.5",
        "torque_primary": 0x040518,
        "torque_shadow": 0x050FB8,
        "torque_avg_nm": 305,
        "speed_limiter": 0x060A2C,  # 200.0 km/h, Pattern B, 2 files consistent
        "confidence": "scanner — 4 files torque, 2 files speed",
    },
    "06J906026D": {
        "description": "Scirocco R / Tiguan 2.0 TFSI, MED17.5",
        "torque_primary": 0x040524,
        "torque_shadow": 0x058D30,  # 0x058E50 in some SW versions
        "torque_avg_nm": 334,
        "speed_limiter": None,  # Pattern A found 210.0 km/h — multiple candidates
        "confidence": "scanner — 3 files consistent, vals=[4000,3300×16]",
    },
    "06J906026ER": {
        "description": "Passat 1.8 TFSI 2011, MED17.5",
        "torque_primary": 0x0404D0,
        "torque_shadow": 0x05C9F0,
        "torque_avg_nm": 301,
        "speed_limiter": 0x064B6C,  # 200.0 km/h, Pattern B, 1 file
        "confidence": "scanner — 1 file",
    },
    "1K0907115AA": {
        "description": "Golf 6 GTI 2.0 TFSI, MED17.5",
        "torque_primary": 0x04043E,
        "torque_shadow": 0x05E30A,
        "torque_avg_nm": 330,
        "speed_limiter": 0x065B38,  # 200.0 km/h, Pattern B, 5 files consistent!
        "confidence": "scanner — 5+ files torque+speed consistent",
    },
    "8P0907115Q": {
        "description": "Audi TT 1.8 TFSI 160PS, MED17.5, 2048KB",
        "torque_primary": 0x040564,  # 308 Nm avg — 8 bytes from CCTA's 0x04056C!
        "torque_shadow": 0x05C898,
        "torque_avg_nm": 308,
        "speed_limiter": 0x05A438,  # 250.9 km/h stock (Autobahn car)
        "confidence": "scanner — 1 file, torque pair confirmed",
    },
}

# =============================================================================
# FlashDaten SGO-confirmed profiles (batch-extracted Oct 2020 VW snapshot)
# =============================================================================
# These profiles were discovered by batch-extracting 28 VW FlashDaten SGO files
# using BCB Type1 decompression (key: BiWbBuD101) and scanning with Pattern C
# (context fingerprint: uint16 speed followed by known tail bytes).
#
# Confidence: "flashdaten" — confirmed by multi-version consistency within
# the same PN family. Address is stable across firmware versions for each PN.

FLASHDATEN_PROFILES = {
    # --- CCTA 2.0 TSI family (06J906026xx) ---
    "06J906026AFB": {
        "description": "CCTA 2.0TSI, MED17.5 (same as AF hw rev)",
        "speed_limiter": 0x06318A,
        "speed_value": 201.2,
        "speed_encoding": "uint16_le_x100_ctx_A",
        "firmware_count": 3,
        "confidence": "flashdaten — 3 FW versions, address stable",
    },
    "06J906026B": {
        "description": "CCTA/CAEB 1.8/2.0 TFSI early, MED17.5",
        "speed_limiter": 0x060B86,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_A",
        "firmware_count": 3,
        "confidence": "flashdaten — 3 FW versions, address stable",
    },
    "06J906026D": {
        "description": "Scirocco/Tiguan 2.0 TFSI, MED17.5",
        "speed_limiter": 0x06139A,
        "speed_values": [210.0, 250.0],
        "speed_encoding": "uint16_le_x100_ctx_A",
        "firmware_count": 2,
        "confidence": "flashdaten — 2 FW versions, address stable, values differ by market",
    },
    "06J906026ER": {
        "description": "Passat 1.8 TFSI 2011+, MED17.5",
        "speed_limiter": 0x064CD4,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_A",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version",
    },
    "06J906026FM": {
        "description": "TSI variant (FM suffix), MED17.5",
        "speed_limiter": 0x064CEC,
        "speed_value": 210.0,
        "speed_encoding": "uint16_le_x100_ctx_A",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version",
    },
    # --- 2.5L 5-cyl family (07K906055xx) ---
    "07K906055A": {
        "description": "Rabbit/Golf 2.5L CBTA early, MED17.5",
        "speed_limiter": 0x059F90,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version",
    },
    "07K906055AAB": {
        "description": "2.5L 5-cyl NA (AA hw rev), MED17.5",
        "speed_limiter": 0x056A32,
        "speed_value": 201.2,
        "speed_encoding": "uint16_le_x100_ctx_A",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version",
    },
    "07K906055BJ": {
        "description": "2.5L 5-cyl NA (BJ), MED17.5",
        "speed_limiter": 0x05A03C,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version",
    },
    "07K906055CK": {
        "description": "2.5L 5-cyl NA (CK), MED17.5, 2MB",
        "speed_limiter": 0x05D158,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version, 2MB flash",
    },
    "07K906055CT": {
        "description": "2.5L 5-cyl NA (CT), MED17.5, 2MB",
        "speed_limiter": 0x05D158,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — shares address with CK",
    },
    "07K906055DL": {
        "description": "2.5L 5-cyl NA (DL), MED17.5, 2MB",
        "speed_limiter": 0x05986C,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — shares address with L suffix",
    },
    "07K906055EC": {
        "description": "2.5L 5-cyl NA (EC), MED17.5, 2MB",
        "speed_limiter": 0x0598E0,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version, 2MB flash",
    },
    "07K906055G": {
        "description": "2.5L 5-cyl NA (G), MED17.5, 2MB",
        "speed_limiter": 0x05C764,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version, 2MB flash",
    },
    "07K906055H": {
        "description": "2.5L 5-cyl NA (H), MED17.5, 2MB",
        "speed_limiter": 0x059EE8,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — 1 FW version, 2MB flash",
    },
    "07K906055L": {
        "description": "2.5L 5-cyl NA (L), MED17.5, 2MB",
        "speed_limiter": 0x05986C,
        "speed_value": 250.0,
        "speed_encoding": "uint16_le_x100_ctx_B",
        "firmware_count": 1,
        "confidence": "flashdaten — shares address with DL suffix",
    },
}

# Same VAG PN can exist on different flash sizes (TC1766=1504KB, TC1796=2048KB).
# Calibration addresses SHIFT between flash sizes even when the PN is the same.
# The PatchEngine's validate_original check catches this — patches are rejected
# if the stock value doesn't match at the expected address.
#
# Known examples:
#   07K906055M: 1504KB bench-dump (owner CBTA) VMAX@0x056F62; flashdaten M__/N__@0x0576EA
#   07K906055Q: 2048KB (Rabbit CBTA)     — speed limiter 0x0569D2  (shift: -1424)
#   Context bytes are IDENTICAL — same cal data, different flash layout.
#

# =============================================================================
# Flash size variants — CRITICAL for address safety
# =============================================================================
# Same VAG PN can exist on different flash sizes (TC1766=1504KB, TC1796=2048KB).
# Calibration addresses SHIFT between flash sizes even when the PN is the same.
# The PatchEngine's validate_original check catches this — patches are rejected
# if the stock value doesn't match at the expected address.
#
# Known examples:
#   07K906055M: 1504KB bench-dump (owner CBTA) VMAX@0x056F62; flashdaten M__/N__@0x0576EA
#   07K906055Q: 2048KB (Rabbit CBTA)     — speed limiter 0x0569D2  (shift: -1424)
#   Context bytes are IDENTICAL — same cal data, different flash layout.
#

# =============================================================================
# 06K906016 — EA888 Gen3 2.0 TSI (MQB, TC1793, ODX multi-block)
# =============================================================================
# Source: 3 FRF files from 2024 VW flashdaten + frf_to_pflash() scanner
# NOTE: The 06K FRF is an AES-encrypted ZIP containing ODX XML describing
# multi-block flash delivery. frf_to_pflash() concatenates BCB-decoded blocks
# into a ~7.8MB raw image; scanner finds speed candidates in this image.
# However, the blocks are independently addressed and the concatenated image
# is NOT a standard PFLASH layout — these addresses are informational only.
# Addresses here are offsets into the frf_to_pflash() concatenated output,
# NOT PFLASH load addresses. Do NOT use for direct memory patching without
# understanding the multi-block ODX flash map.
#
# Confirmed variants:
#   B (SW 9610): speed 0x6EC3FA  195km/h  (confidence: high)
#   C (SW 9609): speed 0x3693A2  210km/h  (confidence: high)
#   G (SW 2439): speed 0x36902C  195km/h  (confidence: medium)
# =============================================================================
_06K906016_VARIANT_NOTES: dict[str, dict] = {
    "06K906016B": {
        "sw_version":  "9610",
        "speed_scan_offset": 0x6EC3FA,
        "speed_kmh":   195,
        "frf_binary_size_kb": 7851,
        "confidence":  "scanner/high — frf_to_pflash concat image, not PFLASH map",
        "caution":     "Multi-block ODX — offset is in concat image, not ECU load address",
    },
    "06K906016C": {
        "sw_version":  "9609",
        "speed_scan_offset": 0x3693A2,
        "speed_kmh":   210,
        "frf_binary_size_kb": 7852,
        "confidence":  "scanner/high",
        "caution":     "Multi-block ODX — offset is in concat image, not ECU load address",
    },
    "06K906016G": {
        "sw_version":  "2439",
        "speed_scan_offset": 0x36902C,
        "speed_kmh":   195,
        "frf_binary_size_kb": 7852,
        "confidence":  "scanner/medium",
        "caution":     "Multi-block ODX — offset is in concat image, not ECU load address",
    },
}
