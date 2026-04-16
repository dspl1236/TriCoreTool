"""
VAG Part Number → Engine/ECU family database.

Maps the first 9 characters of a VAG part number to the engine family,
ECU platform, fuel type, and FRF container format. This is the core
knowledge that lets TriCoreTool universally identify any ECU file.

Sources:
  - 400+ profiled SGO/FRF/bench files
  - Audi 2020 flashdaten inventory
  - APR ECU upgrade application guides
  - nefariousmotorsports.com forum research
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PNFamily:
    """Metadata for a VAG part number family."""

    prefix: str  # First 9 chars, e.g. "06J906026"
    engine: str  # Engine description
    displacement: str  # e.g. "2.0T", "3.0 TDI"
    ecu_platform: str  # e.g. "MED17.5", "EDC17C46"
    fuel: str  # "gasoline" or "diesel"
    processor: str  # TriCore variant, e.g. "TC1766"
    frf_format: str  # "SGO", "BCB", "AES_LZSS", "unknown"
    notes: str = ""


# =========================================================================
# Gasoline — MED17 / ME17 (confirmed working in TriCoreTool)
# =========================================================================

_GASOLINE_FAMILIES = [
    # 06J — EA888 2.0T TSI (most common, 227 SGOs profiled)
    PNFamily("06J906021", "EA888 Gen1 2.0T TSI", "2.0T", "MED17.1", "gasoline", "TC1766", "SGO"),
    PNFamily("06J906026", "EA888 Gen1/2 2.0T TSI", "2.0T", "MED17.5", "gasoline", "TC1766", "SGO"),
    PNFamily("06J906027", "EA888 Gen1/2 2.0T TSI", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    PNFamily("06J997026", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5", "gasoline", "TC1766", "SGO"),
    PNFamily("06J997027", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    PNFamily("06J997028", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    PNFamily("06J997029", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    PNFamily("06J997030", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    PNFamily("06J997031", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    PNFamily("06J907309", "EA888 2.0T TSI (reman)", "2.0T", "MED17.5.2", "gasoline", "TC1766", "SGO"),
    # 07K — 2.5L 5-cylinder NA (45 SGOs profiled)
    PNFamily("07K906055", "EA390 2.5L 5-cyl NA", "2.5", "ME17.5.6", "gasoline", "TC1766", "SGO"),
    # 06E — 3.0T Supercharged (17 FRFs + bench)
    PNFamily("06E906023", "EA837 3.0T TFSI SC", "3.0T SC", "MED17.1", "gasoline", "TC1797", "BCB"),
    # 03H — Porsche Cayenne / VW Touareg V6
    PNFamily("03H906023", "EA390 3.6L VR6 FSI", "3.6 FSI", "MED17.1", "gasoline", "TC1797", "BCB",
             notes="Cayenne/Touareg 2011+ MED17 variant"),
    PNFamily("03H906032", "EA390 3.6L VR6 FSI", "3.6 FSI", "MED9.1", "gasoline", "MPC5xx", "SGO",
             notes="Cayenne/Touareg 2008-2010 MED9 — NOT TriCore"),
    PNFamily("03H997033", "EA390 3.6L VR6 FSI (reman)", "3.6 FSI", "MED9.1", "gasoline", "MPC5xx", "SGO"),
    PNFamily("03H997034", "EA390 3.6L VR6 FSI (reman)", "3.6 FSI", "MED9.1", "gasoline", "MPC5xx", "SGO"),
    PNFamily("03H906026", "EA390 3.6L VR6 FSI", "3.6 FSI", "MED9.1", "gasoline", "MPC5xx", "AES_LZSS",
             notes="Cayenne/Touareg MED9 variant — AES encrypted, NOT TriCore"),
    # 8J0 — Audi TT 2.0T (8 SGOs profiled)
    PNFamily("8J0907115", "EA888 2.0T TFSI", "2.0T", "MED17.5", "gasoline", "TC1766", "SGO"),
    # 1K0 — Golf V / Jetta (2 SGOs profiled)
    PNFamily("1K0907115", "EA888/EA113 2.0T FSI", "2.0T", "MED17.5", "gasoline", "TC1766", "SGO",
             notes="Some units are MED9.1 (MPC5xx)"),
    # 07P — Audi 4.2 V8 FSI (NEW from flashdaten)
    PNFamily("07P906023", "4.2L V8 FSI", "4.2 V8", "MED17.1", "gasoline", "TC1797", "BCB"),
    PNFamily("07P906027", "4.2L V8 FSI", "4.2 V8", "MED17.1", "gasoline", "TC1797", "BCB"),
    # 06K — EA888 Gen3 2.0 TSI (MQB platform, ~2012–present)
    # FRF format: AES-encrypted ZIP → ODX XML multi-block delivery.
    # Flash is programmed block-by-block via UDS — no single PFLASH image.
    # frf_to_pflash() concatenates raw compressed blocks; scanner finds no calibration data.
    # Platform: TC1793 (higher-end Gen3) or TC1766, ~8MB flash total.
    # Engine codes: CZDA (Golf 7 GTI), CHZB (Golf 7 R), CJXB (Passat), CZEA (A3/TT)
    PNFamily("06K906016", "EA888 Gen3 2.0 TSI", "2.0T", "MED17.5.2", "gasoline", "TC1793", "ODX",
             notes="MQB platform Gen3. FRF=AES ZIP→ODX. Multi-block flash, no PFLASH image. "
                   "Confirmed B=9610/195km/h, C=9609/210km/h, G=2439/195km/h from FRF scan. "
                   "Speed scanner finds hits but binary structure differs from BCB SGO."),
    PNFamily("06K906056", "EA888 Gen3 2.0 TSI (variant)", "2.0T", "MED17.5.2", "gasoline", "TC1793", "ODX"),
    # 04E — EA211 1.4 TSI (flashdaten, encrypt 0xA1 — not yet decoded)
    PNFamily("04E906016", "EA211 1.4 TSI", "1.4T", "MED17.5.25", "gasoline", "TC1766", "unknown",
             notes="FRF encrypt 0xA1 — needs reverse engineering"),
    PNFamily("04E906023", "EA211 1.4 TSI", "1.4T", "MED17.5.25", "gasoline", "TC1766", "unknown"),
    PNFamily("04E906027", "EA211 1.4 TSI", "1.4T", "MED17.5.25", "gasoline", "TC1766", "unknown"),
    # 04C — EA211 1.0/1.2 TSI 3-cylinder (Polo, Up, Fabia gen2)
    # Engine codes: DADA (1.0 TSI), CHZC, CZCA. ODX-only, AES encrypted FRF.
    PNFamily("04C906020", "EA211 1.0 TSI 3-cyl", "1.0T", "MED17.5.25", "gasoline", "TC1766", "ODX",
             notes="3-cylinder EA211. FRF=AES ZIP→ODX (confirmed). Engine DADA. "
                   "04C906020AF_3005 confirmed as EA211. Not BCB-decodable."),
    PNFamily("04C906027", "EA211 1.0/1.2 TSI 3-cyl (variant)", "1.0T", "MED17.5.25", "gasoline", "TC1766", "ODX"),
    # 05E — EA211 Evo 1.5 TSI ACT (Golf 8, Octavia IV, ~2019+)
    # Engine codes: DADA (1.5 TSI ACT). ODX-only, AES encrypted FRF.
    PNFamily("05E906012", "EA211 Evo 1.5 TSI ACT", "1.5T", "MED17.5.25", "gasoline", "TC1793", "ODX",
             notes="EA211 Evo 1.5 ACT with cylinder deactivation. FRF=AES ZIP→ODX (confirmed). "
                   "Engine DADA. 05E906012AJ_1418 confirmed as EA211 Evo. 6MB ODX."),
    PNFamily("05E906013", "EA211 Evo 1.5 TSI ACT (variant)", "1.5T", "MED17.5.25", "gasoline", "TC1793", "ODX"),
    # 06F — EA113 2.0T FSI (direct injection, pre-turbo era, ~2004-2008)
    # BCB key: CodeRobert. MED17.5 on TC1766, 2MB flash. Audi A3/TT, Golf V 2.0 FSI.
    PNFamily("06F906056", "EA113 2.0T FSI", "2.0 FSI", "MED17.5", "gasoline", "TC1766", "BCB",
             notes="Naturally-aspirated 2.0 FSI direct injection. BCB key CodeRobert. "
                   "Same CodeRobert lineage as 8P0907115/8J0907115/1K0907115 FSI variants."),
    PNFamily("06F997019", "EA113 2.0T FSI (reman)", "2.0 FSI", "MED17.5", "gasoline", "TC1766", "BCB"),
    PNFamily("06F997057", "EA113 2.0T FSI (reman)", "2.0 FSI", "MED17.5", "gasoline", "TC1766", "BCB"),
    # 1K0 / 1K8 — Golf V / Jetta / Variant platform FSI
    PNFamily("1K0907115", "EA113/EA888 2.0T FSI Golf V", "2.0T", "MED17.5", "gasoline", "TC1766", "BCB",
             notes="BiWbBuD101 (CB.02.03.00) and CodeRobert variants. "
                   "6 BiWbBuD101 suf (AB/AH/AP/AQ/AS/AT) share CB.02.03.00 addr layout. "
                   "14 CodeRobert suf (A/B/D/E/H/J/K/L/M/N/Q/R/S/T) are EA113 FSI lineage."),
    PNFamily("1K8907115", "EA113 FSI (Polo/Golf V Variant)", "2.0 FSI", "MED17.5", "gasoline", "TC1766", "BCB",
             notes="BCB key CodeRobert. Cluster I: spd=0x1DE2C6, rev=0x1C5500. 2MB flash."),
    # 03C — EA111 1.4 TSI (older, flashdaten)
    PNFamily("03C906016", "EA111 1.4 TSI", "1.4T", "MED17.5.5", "gasoline", "TC1766", "BCB"),
    PNFamily("03C906027", "EA111 1.4 TSI", "1.4T", "MED17.5.5", "gasoline", "TC1766", "BCB"),
    # 03F — 3.6 VR6 FSI (flashdaten)
    PNFamily("03F906070", "EA390 3.6L VR6 FSI", "3.6 FSI", "MED17.1", "gasoline", "TC1797", "BCB"),
    # 05E — 2.0 FSI (flashdaten)
    PNFamily("05E906018", "2.0L FSI", "2.0 FSI", "MED17.1", "gasoline", "TC1797", "BCB"),
]

# =========================================================================
# Diesel — EDC17 (confirmed working in TriCoreTool)
# =========================================================================

_DIESEL_FAMILIES = [
    # 03L — 2.0 TDI (BCB blocks inside ODX container — frf_to_pflash extracts 4MB binary)
    PNFamily("03L906018", "EA189 2.0 TDI CR", "2.0 TDI", "EDC17C46", "diesel", "TC1793", "BCB",
             notes="FRF=AES ZIP→ODX with BCB-compressed blocks. frf_to_pflash OK → 4MB. "
                   "03L906018AB_9041 confirmed extractable."),
    PNFamily("03L906019", "EA189 2.0 TDI CR", "2.0 TDI", "EDC17C46", "diesel", "TC1793", "BCB"),
    PNFamily("03L906022", "EA189 2.0 TDI CR", "2.0 TDI", "EDC17CP14", "diesel", "TC1796", "BCB"),
    PNFamily("03L906023", "EA189 2.0 TDI CR", "2.0 TDI", "EDC17CP20", "diesel", "TC1797", "BCB"),
    PNFamily("03L906027", "EA189 2.0 TDI CR", "2.0 TDI", "EDC17C46", "diesel", "TC1793", "BCB"),
    # 04L — EA288 2.0 TDI (AES-XOR encrypted blocks — frf_to_pflash returns None)
    PNFamily("04L906016", "EA288 2.0 TDI", "2.0 TDI", "EDC17C74", "diesel", "TC1793", "AES_XOR",
             notes="FRF block encryption 0xA1 (AES-XOR). frf_to_pflash returns None. "
                   "04L906016A_9252 and 04L906016AD_1939 confirmed not extractable."),
    PNFamily("04L906021", "EA288 2.0 TDI", "2.0 TDI", "EDC17C74", "diesel", "TC1793", "AES_XOR",
             notes="04L906021AD_8135 confirmed not extractable."),
    PNFamily("04L906026", "EA288 2.0 TDI", "2.0 TDI", "EDC17C74", "diesel", "TC1793", "AES_XOR",
             notes="04L906026AA_3927 confirmed not extractable."),
    PNFamily("04L906027", "EA288 2.0 TDI", "2.0 TDI", "EDC17C74", "diesel", "TC1793", "AES_XOR"),
    PNFamily("04L906056", "EA288 2.0 TDI (exhaust)", "2.0 TDI", "EDC17C74", "diesel", "TC1793", "AES_XOR"),
    # 05L — EA897 3.0 V6 TDI (AES ZIP→ODX, not BCB)
    # Confirmed: FRF decrypt→ZIP→ODX for AB_0977 and AA_1111.
    # frf_to_pflash() returns None — NOT BCB. Previous notes were incorrect.
    PNFamily("05L906022", "EA897 3.0 V6 TDI", "3.0 TDI", "EDC17CP44", "diesel", "TC1797", "ODX",
             notes="FRF=AES ZIP→ODX confirmed (A_0827, AB_0977). EA288+EA897 keywords in ODX. "
                   "TC1797 processor. frf_to_pflash()=None. Block-by-block UDS delivery."),
    PNFamily("05L906027", "EA897 3.0 V6 TDI", "3.0 TDI", "EDC17CP44", "diesel", "TC1797", "ODX",
             notes="FRF=AES ZIP→ODX confirmed (AA_1111). 6.3MB ODX XML. "
                   "Corrected from BCB — frf_to_pflash() returns None for this family."),
    # 04E — EA211 1.4 TSI (AES-XOR encrypted — frf_to_pflash returns None)
    PNFamily("04E906014", "EA211 1.4 TSI (Audi variant)", "1.4T", "MED17.5.25", "gasoline", "TC1766", "AES_XOR",
             notes="04E906014AB_1211 confirmed ODX container. Block encryption unknown."),
    PNFamily("04E906016", "EA211 1.4 TSI", "1.4T", "MED17.5.25", "gasoline", "TC1766", "AES_XOR",
             notes="04E906016A_9021 confirmed ODX. Previously 'unknown'."),
    PNFamily("04E906023", "EA211 1.4 TSI", "1.4T", "MED17.5.25", "gasoline", "TC1766", "AES_XOR"),
    PNFamily("04E906027", "EA211 1.4 TSI", "1.4T", "MED17.5.25", "gasoline", "TC1766", "AES_XOR"),
    # 4G0 — Audi A6/A7 C7 TDI (NEW — BCB confirmed working)
    PNFamily("4G0906014", "Audi C7 A6/A7 3.0 TDI", "3.0 TDI", "EDC17CP44", "diesel", "TC1797", "BCB"),
    PNFamily("4G0906560", "Audi C7 A6/A7 hybrid", "3.0 TDI", "EDC17CP44", "diesel", "TC1797", "BCB"),
    # 4H0 — Audi A8 D4 TDI
    PNFamily("4H0906014", "Audi D4 A8 3.0/4.0 TDI", "3.0/4.0 TDI", "EDC17CP44", "diesel", "TC1797", "BCB"),
]

# =========================================================================
# Simos / Continental (NOT TriCoreTool — goes to Simos-Suite)
# =========================================================================

_SIMOS_FAMILIES = [
    PNFamily("8S0906259", "TTRS/TT 2.5T EA855", "2.5T", "Simos18.1", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("8V0906259", "A3/S3 EA888 Gen3", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("8W0906259", "A4/A5 B9 EA888", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("4K0906259", "A6 C8 EA888", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("4M0906259", "Q7 EA888", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("80A906259", "Q5 EA888", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("83A906259", "Q3 EA888", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
    PNFamily("5G0906259", "Golf VII EA888", "2.0T", "Simos18", "gasoline", "TC1798", "AES_LZSS"),
]

# Build lookup dict
PN_FAMILIES: dict[str, PNFamily] = {}
for _fam in _GASOLINE_FAMILIES + _DIESEL_FAMILIES + _SIMOS_FAMILIES:
    PN_FAMILIES[_fam.prefix] = _fam


def lookup_pn_family(vag_pn: str) -> PNFamily | None:
    """Look up a VAG part number's family metadata.

    Tries exact 9-char prefix, then progressively shorter.
    """
    pn = vag_pn.replace(" ", "").upper()
    for length in (9, 8, 7, 6, 5, 3):
        prefix = pn[:length]
        if prefix in PN_FAMILIES:
            return PN_FAMILIES[prefix]
    return None


def is_tricore(vag_pn: str) -> bool:
    """Check if a VAG part number is a TriCore ECU (patchable by TriCoreTool)."""
    fam = lookup_pn_family(vag_pn)
    if fam is None:
        return False
    return fam.processor.startswith("TC")


def is_simos(vag_pn: str) -> bool:
    """Check if a VAG part number is a Simos/Continental ECU."""
    fam = lookup_pn_family(vag_pn)
    return fam is not None and "Simos" in fam.ecu_platform
