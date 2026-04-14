"""
ECU variant database for TriCore-based Bosch ECUs.

Maps ECU subvariant designations to processor types, flash sizes,
and vehicle application metadata.
"""

from dataclasses import dataclass, field
from enum import Enum


class Processor(Enum):
    """Infineon TriCore processor variants used in x17 ECUs."""
    TC1766 = "TC1766"
    TC1767 = "TC1767"
    TC1782 = "TC1782"
    TC1784 = "TC1784"
    TC1793 = "TC1793"
    TC1796 = "TC1796"
    TC1797 = "TC1797"
    TC1798 = "TC1798"
    UNKNOWN = "UNKNOWN"
    # Non-TriCore (identification only — not patchable by TriCoreTool)
    MPC5xx = "MPC5xx"    # Freescale PowerPC — MED9.1, ME7.x


class FuelType(Enum):
    """Fuel system type indicated by ECU family prefix."""
    GASOLINE_DI = "GDI"        # MED17 — Motronic Electronic Direct
    GASOLINE_PORT = "PFI"      # ME17 — Motronic Electronic (port injection)
    GASOLINE_VALVETRONIC = "VVT"  # MEV17 / MEVD17 — BMW Valvetronic
    DIESEL_CR = "Diesel CR"    # EDC17 — Electronic Diesel Control


class ImmoGeneration(Enum):
    """VAG immobilizer generation."""
    WFS4 = "WFS4"   # Immo4: VIN, CS, MAC, PIN
    WFS5 = "WFS5"   # Immo5: VIN, CS, MAC, Power Class
    WFS6 = "WFS6"   # Immo6: VIN, Encrypted VIN, MAC, Power Class, FAZIT
    UNKNOWN = "UNKNOWN"


@dataclass
class ProcessorSpec:
    """Hardware specifications for a TriCore processor variant."""
    name: str
    pflash_kb: int          # Program flash size in KB
    dflash_kb: int          # Data flash (EEPROM) size in KB
    pflash_base: int = 0x80000000  # Cached PFLASH base address
    pflash_base_nc: int = 0xA0000000  # Non-cached PFLASH base address

    @property
    def pflash_bytes(self) -> int:
        return self.pflash_kb * 1024

    @property
    def dflash_bytes(self) -> int:
        return self.dflash_kb * 1024

    @property
    def pflash_end(self) -> int:
        return self.pflash_base + self.pflash_bytes


PROCESSOR_SPECS = {
    Processor.TC1766: ProcessorSpec("TC1766", pflash_kb=1504, dflash_kb=32),
    Processor.TC1767: ProcessorSpec("TC1767", pflash_kb=2048, dflash_kb=64),
    Processor.TC1782: ProcessorSpec("TC1782", pflash_kb=2560, dflash_kb=128),
    Processor.TC1784: ProcessorSpec("TC1784", pflash_kb=2560, dflash_kb=128),
    Processor.TC1793: ProcessorSpec("TC1793", pflash_kb=4096, dflash_kb=192),
    Processor.TC1796: ProcessorSpec("TC1796", pflash_kb=2048, dflash_kb=128),
    Processor.TC1797: ProcessorSpec("TC1797", pflash_kb=4096, dflash_kb=64),
    Processor.TC1798: ProcessorSpec("TC1798", pflash_kb=4096, dflash_kb=192),
    Processor.MPC5xx: ProcessorSpec("MPC5xx", pflash_kb=4096, dflash_kb=0),
    Processor.UNKNOWN: ProcessorSpec("UNKNOWN", pflash_kb=0, dflash_kb=0),
}


@dataclass
class ECUVariant:
    """Definition of a specific ECU subvariant."""
    name: str                       # e.g. "MED17.5.2"
    processor: Processor
    fuel_type: FuelType
    immo_gen: ImmoGeneration = ImmoGeneration.UNKNOWN
    has_external_flash: bool = False
    external_flash_kb: int = 0
    notes: str = ""
    applications: list[str] = field(default_factory=list)

    @property
    def spec(self) -> ProcessorSpec:
        return PROCESSOR_SPECS[self.processor]

    @property
    def is_tricore(self) -> bool:
        """True if this variant uses an Infineon TriCore processor."""
        return self.processor not in (Processor.UNKNOWN, Processor.MPC5xx)

    @property
    def total_flash_kb(self) -> int:
        return self.spec.pflash_kb + self.external_flash_kb


# =============================================================================
# Variant Database
# =============================================================================
# Sources: PCMFlash module lists, Alientech driver lists, AutoTuner support
# lists, community XDF repositories, ecuedit.com, MHH Auto forums.
#
# NOTE: Processor assignments are from confirmed community sources.
# Entries marked UNKNOWN need verification from actual hardware.
# =============================================================================

VARIANTS: dict[str, ECUVariant] = {
    # ---- MED17.1.x family (TC1796 / TC1797) ----
    "MED17.1": ECUVariant(
        "MED17.1", Processor.TC1796, FuelType.GASOLINE_DI,
        immo_gen=ImmoGeneration.WFS4,
        applications=["VW/Audi EA113 2.0 TFSI", "VW/Audi EA888 Gen1"],
    ),
    "MED17.1.1": ECUVariant(
        "MED17.1.1", Processor.TC1796, FuelType.GASOLINE_DI,
        immo_gen=ImmoGeneration.WFS5,
        notes="High TPROT version, bench access may be restricted",
        applications=["VW/Audi 2.0 TFSI updated"],
    ),
    "MED17.1.6": ECUVariant(
        "MED17.1.6", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=[
            "Audi/Porsche 4.2 FSI V8", "Lamborghini",
            "Porsche Cayenne 958 S E-Hybrid 3.0T SC (CGFA) 2015-2018",
            "Audi S4/S5 B8 3.0T SC (CGFA-family)",
        ],
        notes="OWNER VEHICLE: 2016 Porsche Cayenne S E-Hybrid 3.0T CGFA. "
              "TC1797: 4096KB PFLASH + 64KB EEPROM. "
              "Cayenne S E-Hybrid VAG PN 06E906023AG. "
              "Supercharged 3.0L V6 EA837 platform. "
              "416HP combined (333HP ICE + 95HP electric). "
              "Same base engine as Audi S4/S5 B8 3.0T. "
              "Very limited aftermarket ECU tuning (APR declined support).",
    ),
    "MED17.1.10": ECUVariant(
        "MED17.1.10", Processor.TC1796, FuelType.GASOLINE_DI,
        applications=["VAG various"],
    ),
    "MED17.1.21": ECUVariant(
        "MED17.1.21", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=["VW GTE plug-in hybrid"],
    ),
    "MED17.1.27": ECUVariant(
        "MED17.1.27", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=["VAG various"],
    ),
    "MED17.1.61": ECUVariant(
        "MED17.1.61", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=["Audi performance variants"],
    ),
    "MED17.1.62": ECUVariant(
        "MED17.1.62", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=[
            "Audi RS3 8V 2.5L TFSI 5-cyl (DAZA) 400HP 2017-2020",
            "Audi RS3 8V 2.5L TFSI 5-cyl (DNWA) 400HP 2019+",
            "Audi TT-RS 8S 2.5L TFSI (DAZA/DNWA) 400HP 2017+",
            "Audi RSQ3 F3/83 2.5L TFSI (DAZA/DNWA) 400HP 2020+",
        ],
        notes="TC1797: 4096KB PFLASH + 64KB EEPROM. "
              "Cal area at 0x180000-0x200000 (512KB). "
              "VAG HW PNs: 07K907309E/F. "
              "VAG SW PNs: 8V0907404x (RS3), 8S0907404x (TT-RS), 83A907404x (RSQ3). "
              "FRF containers use ECM=0xAA (AES-128-CBC + LZSS). "
              "Older SGO format also available for some variants. "
              "Speed limiter context tail: [05 00 80 0C 60 0E]. "
              "DFC primary block: ~1231B with 852 active DTCs. "
              "60 enable blocks. DTC swap kit disables ~12,484 functions. "
              "Funktionsrahmen: D17162A01C000 MY17C2 (EA855 EVO Sport).",
    ),

    # ---- MED17.5.x family (TC1766) ----
    "MED17.5": ECUVariant(
        "MED17.5", Processor.TC1766, FuelType.GASOLINE_DI,
        immo_gen=ImmoGeneration.WFS4,
        applications=[
            "VW/Audi EA888 Gen1/Gen2 2.0T",
            "VW Passat B6/B7 2.0 TSI (CCTA) 200HP 2008-2012",
            "VW CC 2.0 TSI (CCTA/CBFA)",
            "VW GTI MK5/MK6 2.0 TSI",
            "Audi A3/TT 2.0 TFSI",
            "Seat", "Skoda",
        ],
        notes="OWNER VEHICLE: 2009 VW Passat 2.0TSI CCTA. "
              "TC1766: 1504KB PFLASH + 32KB EEPROM. "
              "VAG PNs: 06J906026xx series. "
              "Bosch HW: 0261S04xxx / 0261S06xxx. "
              "EA888 Gen1 — K03 turbo, chain-driven. "
              "BCB key: BiWbBuD101 (confirmed across all 21 flashdaten variants). "
              "All SW versions: CB.02.03.00 (Bosch internal). "
              "DAMOS profile: MED17.5 CCZB 211HP — 80 CD + 343 CW params. "
              "CD block: dynamic via map_cd_names_to_binary() — base varies "
              "0x416CB–0x48FF8 across 21 variants (not fixed per SW revision). "
              "CDHSH=0x00 in ALL 21 variants (downstream O2 heater diag always disabled). "
              "CDKAT=0x01 in 10 variants (OBD active); =0x00 in 11 (market/non-OBD). "
              "Speed limits: 200/204/201/210/250 km/h across market variants. "
              "Rev limits: 5734/5988/6400/6682/7196 RPM across variants. "
              "Confirmed PNs (2024 flashdaten): AB/BT/CA/CB/CM/CS/CT/DA/DN/DP/"
              "EF/EG/EH/EL/EQ/FF/FK/FM/FT/GA/GD (21 total).",
    ),
    "MED17.5.1": ECUVariant(
        "MED17.5.1", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VAG EA888 Gen2 variants"],
    ),
    "MED17.5.2": ECUVariant(
        "MED17.5.2", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VW/Audi EA888 Gen2 2.0T variants"],
    ),
    "MED17.5.5": ECUVariant(
        "MED17.5.5", Processor.TC1766, FuelType.GASOLINE_DI,
        immo_gen=ImmoGeneration.WFS5,
        notes="High TPROT version, bench access may be restricted",
        applications=["VW EA211 1.4 TSI", "Audi 1.4 TFSI"],
    ),
    "MED17.5.20": ECUVariant(
        "MED17.5.20", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VAG Gen3 variants"],
    ),
    "MED17.5.21": ECUVariant(
        "MED17.5.21", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VAG Gen3 variants"],
    ),
    "MED17.5.24": ECUVariant(
        "MED17.5.24", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VAG variants"],
    ),
    "MED17.5.25": ECUVariant(
        "MED17.5.25", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VAG variants"],
    ),
    "MED17.5.26": ECUVariant(
        "MED17.5.26", Processor.TC1766, FuelType.GASOLINE_DI,
        applications=["VAG variants"],
    ),

    # ---- MED17.2.x (Ford / BMW / Mini) ----
    "MED17.2": ECUVariant(
        "MED17.2", Processor.TC1767, FuelType.GASOLINE_DI,
        applications=["Ford EcoBoost"],
    ),

    # ---- MED17.7.x (Mercedes) ----
    "MED17.7.2": ECUVariant(
        "MED17.7.2", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=["Mercedes various"],
    ),

    # ---- MED17.8.x (Aston Martin, Jaguar, etc.) ----
    "MED17.8.3": ECUVariant(
        "MED17.8.3", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=["Aston Martin", "McLaren"],
    ),
    "MED17.8.31": ECUVariant(
        "MED17.8.31", Processor.TC1797, FuelType.GASOLINE_DI,
        applications=["Aston Martin", "Jaguar"],
    ),

    # ---- ME17.x (port injection, no DI) ----
    "ME17.5.6": ECUVariant(
        "ME17.5.6", Processor.TC1766, FuelType.GASOLINE_PORT,
        applications=[
            "VW 2.5L 5-cyl (07K) — Jetta, Passat, Golf, Beetle",
            "VW Passat B7 NMS 2.5L (CBTA/CBUA) 2012-2014",
            "VW Jetta MK6 2.5L (CBTA/CBUA)",
        ],
        notes="OWNER VEHICLE: 2013 VW Passat 2.5L CBTA. "
              "TC1766: 1504KB PFLASH + 32KB EEPROM. "
              "Port injection (no DI). NA 5-cylinder. "
              "VAG PNs: 07K906055xx series. "
              "Bosch HW: 0261S06690 / 0261S07862 / 0261S08021. "
              "Limited aftermarket tuning support (APR does not cover).",
    ),
    "ME17.5.20": ECUVariant(
        "ME17.5.20", Processor.TC1766, FuelType.GASOLINE_PORT,
        applications=["VAG port injection variants"],
    ),
    "ME17.5.22": ECUVariant(
        "ME17.5.22", Processor.TC1766, FuelType.GASOLINE_PORT,
        applications=["VAG port injection variants"],
    ),
    "ME17.5.24": ECUVariant(
        "ME17.5.24", Processor.TC1766, FuelType.GASOLINE_PORT,
        applications=["VAG port injection variants"],
    ),
    "ME17.5.25": ECUVariant(
        "ME17.5.25", Processor.TC1766, FuelType.GASOLINE_PORT,
        applications=["VAG port injection variants"],
    ),

    # ---- MEVD17.x (BMW Valvetronic + DI) ----
    "MEVD17.2.4": ECUVariant(
        "MEVD17.2.4", Processor.TC1797, FuelType.GASOLINE_VALVETRONIC,
        applications=["BMW N55"],
    ),
    "MEVD17.2.9": ECUVariant(
        "MEVD17.2.9", Processor.TC1797, FuelType.GASOLINE_VALVETRONIC,
        applications=["BMW N20/N26"],
    ),

    # ---- EDC17 (Diesel Common Rail) ----
    "EDC17CP14": ECUVariant(
        "EDC17CP14", Processor.TC1796, FuelType.DIESEL_CR,
        applications=["VAG 2.0 TDI CR (CBAB/CBBB/CAGA/CAHA/CFGB/CBEA)"],
        notes="Most common VAG diesel. Cal area 0x1A0000-0x1FFFFF. "
              "PNs: 03L906022xx. Injection quantity-based torque control.",
    ),
    "EDC17CP04": ECUVariant(
        "EDC17CP04", Processor.TC1796, FuelType.DIESEL_CR,
        applications=["VAG 3.0 V6 TDI CR (CASA/CATA/BKS/BMK)"],
        notes="Audi A4/A6/Q7 V6 diesel. PNs: 8K0907401, 4L0907401.",
    ),
    "EDC17CP20": ECUVariant(
        "EDC17CP20", Processor.TC1797, FuelType.DIESEL_CR,
        applications=["VAG 2.0 TDI CR Gen3 (CJAA/CKRA)"],
    ),
    "EDC17CP44": ECUVariant(
        "EDC17CP44", Processor.TC1797, FuelType.DIESEL_CR,
        applications=["VAG 3.0 V6 TDI Gen2"],
    ),
    "EDC17C46": ECUVariant(
        "EDC17C46", Processor.TC1793, FuelType.DIESEL_CR,
        applications=["VAG 2.0 TDI CR (CFFB/CFHC)"],
    ),
    "EDC17C54": ECUVariant(
        "EDC17C54", Processor.TC1793, FuelType.DIESEL_CR,
        applications=["VAG 2.0 TDI CR Gen2 (CRBC/CRFC)"],
    ),
    "EDC17CB02": ECUVariant(
        "EDC17CB02", Processor.TC1796, FuelType.DIESEL_CR,
        applications=["VW Touareg 3.0 V6 TDI (BKS)"],
        notes="PN: 7L0907401. Confirmed from Bins collection.",
    ),

    # ---- MED9.1 family (MPC5xx — NOT TriCore) ----
    "MED9.1": ECUVariant(
        "MED9.1", Processor.MPC5xx, FuelType.GASOLINE_DI,
        applications=[
            "VW Golf R32 MK5 (BUB)", "Audi TT 3.2 (BUB)", "VW Passat 3.6 (BLV)",
            "Audi A3 2.0TFSI early (BWA)", "VW/Audi 3.0T supercharged (CGXA/CGXB)",
            "Porsche Cayenne S E-Hybrid 3.0T (06E906023AG)",
        ],
        notes="NOT TriCore — MPC5xx PowerPC. TriCoreTool can identify but cannot "
              "patch these files. SGO extraction works. Sizes: 2048K (1K0/8J0 early) "
              "or 4608K (03H 3.0T).",
    ),
}


def detect_variant_by_filesize(data: bytes) -> list[Processor]:
    """Return possible processor types based on flash dump file size."""
    size_kb = len(data) // 1024
    matches = []
    for proc, spec in PROCESSOR_SPECS.items():
        if spec.pflash_kb == size_kb:
            matches.append(proc)
        if spec.dflash_kb == size_kb:
            matches.append(proc)
    return list(set(matches))


def detect_variant_by_string(data: bytes) -> ECUVariant | None:
    """
    Scan binary for ECU variant identification strings.

    Searches for variant names using multiple patterns found in real firmware:
    1. Direct match: "MED17.5" as substring anywhere in binary
    2. Slash-separated descriptor: "MED17/5/MED17.5//D175X5CH" (end of flash)
    3. Bosch SW block with spaces: "MED17 CB.02.04.03" → infer from file size
    4. CTPROT block: "MED17.5 L CTPROT_V01"
    """
    text = data.decode("latin-1", errors="replace")

    # Pass 0: Detect MED9.1 (MPC5xx — NOT TriCore)
    # MED9.1 files contain "MED91/" in a Bosch internal descriptor string
    if "MED91/" in text or "MED91\x00" in text:
        return VARIANTS.get("MED9.1")

    # Pass 1: Direct match (longest first to prefer "MED17.5.5" over "MED17.5")
    for variant_name in sorted(VARIANTS.keys(), key=len, reverse=True):
        if variant_name in text:
            return VARIANTS[variant_name]

    # Pass 1b: Match with spaces (Bosch often stores as "MED 17.1.62")
    for variant_name in sorted(VARIANTS.keys(), key=len, reverse=True):
        spaced = variant_name[:3] + " " + variant_name[3:]  # "MED 17.1.62"
        if spaced in text:
            return VARIANTS[variant_name]

    # Pass 2: Look for slash-separated variant descriptor
    # Pattern: "MED17/5/MED17.5//" or "ME17/5/ME17.5.6//"
    import re
    slash_pattern = re.compile(
        r'((?:MED|ME|MEVD|EDC)17[\./]\d[\./]'
        r'(?:MED|ME|MEVD|EDC)17\.\d+(?:\.\d+)*)'
    )
    match = slash_pattern.search(text)
    if match:
        # Extract the full variant name from the second occurrence
        inner = match.group(0)
        # Find "MED17.x.x" or "ME17.x.x" pattern within
        name_match = re.search(
            r'((?:MED|ME|MEVD|EDC)17\.\d+(?:\.\d+)*)', inner
        )
        if name_match:
            name = name_match.group(1)
            if name in VARIANTS:
                return VARIANTS[name]

    # Pass 3: Infer subvariant from file size when we find "MED17" or "ME17"
    # but not the full subvariant string
    has_med17 = "MED17" in text and "EDC17" not in text.split("MED17")[0][-5:]
    has_me17 = "ME17" in text and "MED17" not in text
    has_edc17 = "EDC17" in text or "MEDC17" in text

    # Special case: "ME(D)/EDC17" is a combined gasoline/diesel platform string
    # found in ME17.5.6 (07K 2.5L) and similar. It does NOT mean the ECU is diesel.
    # Check for this pattern and treat as gasoline if "MED17" also appears nearby.
    has_med_edc_combo = "ME(D)/EDC17" in text or "MEDC17" in text
    if has_med_edc_combo and has_med17:
        # This is a gasoline ECU with combined platform ID
        has_edc17 = False
        has_me17 = True

    # 07K-specific: VW 2.5L 5-cyl (07K906055xx) uses ME17.5.6 platform
    # but ROM strings say "MED17" (Bosch used same platform code for DI and PI).
    # Detect by VAG part number prefix in the binary.
    file_size = len(data)

    if "07K906055" in text or "07K 906 055" in text:
        if file_size == 1540096:
            return VARIANTS.get("ME17.5.6")  # TC1766 (07K 1504KB)
        elif file_size == 2097152:
            return VARIANTS.get("ME17.5.6")  # TC1796 (07K 2048KB variant)

    if has_med17 and not has_edc17:
        # MED17 gasoline direct injection
        if file_size == 1540096:
            return VARIANTS.get("MED17.5")  # TC1766
        elif file_size == 2097152:
            return VARIANTS.get("MED17.1")  # TC1796
        elif file_size == 4194304:
            return VARIANTS.get("MED17.1.6")  # TC1797

    if has_me17:
        if file_size == 1540096:
            return VARIANTS.get("ME17.5.6")  # TC1766 (07K 1504KB)
        elif file_size == 2097152:
            return VARIANTS.get("ME17.5.6")  # TC1796 (07K 2048KB variant)

    if has_edc17:
        # Try to find specific EDC17 sub-variant (e.g., EDC17CP14, EDC17C46)
        import re as _re
        for m in _re.finditer(r'EDC17[A-Z]*\d+', text):
            edc_name = m.group(0)
            if edc_name in VARIANTS:
                return VARIANTS[edc_name]
        # Fallback by file size
        if file_size == 1540096:
            return VARIANTS.get("EDC17CP14")  # TC1766 diesel
        elif file_size in (2097152, 2228224):
            return VARIANTS.get("EDC17CP14")  # TC1796 diesel (most common)
        elif file_size == 4194304:
            return VARIANTS.get("EDC17CP44")  # TC1797 diesel

    return None


def get_variant(name: str) -> ECUVariant | None:
    """Look up a variant by name (case-insensitive)."""
    return VARIANTS.get(name) or VARIANTS.get(name.upper())


# =========================================================================
# VAG Part Number → ECU Variant mapping
# =========================================================================
# BCB-decompressed FRF binaries lack ASCII variant strings, so we use
# the part number (from filename or ODX metadata) to identify the variant.

PN_TO_VARIANT: dict[str, str] = {
    # MED17.5 — EA888 2.0T TSI (TC1766, 1.5MB)
    "06J906026": "MED17.5",
    "06J906027": "MED17.5.2",
    "06J906021": "MED17.1",
    "06J997026": "MED17.5",
    "06J997027": "MED17.5.2",
    "06J997028": "MED17.5.2",
    "06J997029": "MED17.5.2",
    "06J997030": "MED17.5.2",
    "06J997031": "MED17.5.2",
    # ME17.5.6 — 2.5L 5-cyl NA (TC1766, 1.5MB)
    "07K906055": "ME17.5.6",
    # MED17.1 — 3.0T SC (TC1797, 4MB)
    "06E906023": "MED17.1",
    # MED17.1 — Cayenne V6 (TC1797, 4MB)
    "03H906023": "MED17.1",
    # MED17.1 — 4.2 V8 FSI (TC1797, 4MB)
    "07P906023": "MED17.1",
    "07P906027": "MED17.1",
    # MED17.5 — Golf V / Jetta (TC1766, 1.5MB)
    "1K0907115": "MED17.5",
    # MED17.5 — Audi TT 8J (TC1766, 1.5MB)
    "8J0907115": "MED17.5",
    # EDC17 — 2.0 TDI Diesel
    "03L906018": "EDC17C46",
    "03L906019": "EDC17C46",
    "03L906022": "EDC17C46",
    "03L906023": "EDC17C46",
    "03L906027": "EDC17C46",
    # EDC17 — A6/A7/A8 3.0 TDI
    "4G0906014": "EDC17CP44",
    "4H0906014": "EDC17CP44",
    # EDC17 — 2.0 TDI EA288 (MQB)
    "04L906016": "EDC17C74",
    "04L906021": "EDC17C74",
    "04L906026": "EDC17C74",
    "04L906027": "EDC17C74",
    "04L906056": "EDC17C74",
    # MED17 — 1.4 TFSI EA211
    "04E906016": "MED17.5.25",
    "04E906023": "MED17.5.25",
    "04E906027": "MED17.5.25",
    # MED9.1 — older Cayenne/Touareg (NOT TriCore)
    "03H906032": "MED9.1",
    "03H906026": "MED9.1",
    "03H997033": "MED9.1",
    "03H997034": "MED9.1",
}


def detect_variant_by_pn(vag_pn: str) -> ECUVariant | None:
    """Look up ECU variant from a VAG part number prefix."""
    pn = vag_pn.replace(" ", "").upper()
    # Try exact 9-char prefix first, then 7-char
    for length in (9, 7):
        prefix = pn[:length]
        variant_name = PN_TO_VARIANT.get(prefix)
        if variant_name:
            return VARIANTS.get(variant_name)
    return None
