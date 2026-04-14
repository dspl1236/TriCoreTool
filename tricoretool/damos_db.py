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

    # ── CW codewords (343 from DAMOS — complete set) ────────────────────
    cw_codes={
        "CWADAPAPPL": 0x0533CA,
        "CWADRES": 0x0591F3,
        "CWAEVABU": 0x04C500,
        "CWAFR": 0x05D2D2,
        "CWAGR": 0x0591F4,
        "CWAGREO": 0x0591F5,
        "CWAGREO2": 0x0591F6,
        "CWAGRVBP": 0x0591F7,
        "CWALE": 0x0591F8,
        "CWALSU": 0x04C520,
        "CWAMSV": 0x04C52A,
        "CWAMSV2": 0x04C52B,
        "CWAMTR": 0x04C664,
        "CWAPP2SV": 0x04C666,
        "CWASTKO": 0x0545B4,
        "CWATMINT": 0x04D6E2,
        "CWATMSTAR": 0x04D6E3,
        "CWATR": 0x04DC84,
        "CWAWEA": 0x04DD56,
        "CWAWGTV": 0x04E354,
        "CWBAESEL[0]": 0x052E83,
        "CWBAESEL[1]": 0x052E84,
        "CWBBBO": 0x04E505,
        "CWBBDNWS": 0x04E530,
        "CWBBDSLS": 0x059222,
        "CWBBKHAKT": 0x04E5DC,
        "CWBBKHAKW": 0x04E650,
        "CWBBSTNSAD": 0x04EB26,
        "CWBBSTT": 0x04EB42,
        "CWBDE1": 0x0591FA,
        "CWBDEMD": 0x0591FC,
        "CWBDEMST": 0x04EBBA,
        "CWBDEMUM": 0x04EBEE,
        "CWBGDINO": 0x04EC30,
        "CWBGDSLS": 0x059224,
        "CWBGDVENL": 0x04ED46,
        "CWBGELSV": 0x04EDEE,
        "CWBGFAWU": 0x04F2F8,
        "CWBGFKMS": 0x04F582,
        "CWBGFMSHFS": 0x04F5E8,
        "CWBGKSE[0]": 0x04F5F0,
        "CWBGKSE[1]": 0x04F5F1,
        "CWBGLASO": 0x04F716,
        "CWBGOSC": 0x05032C,
        "CWBGRLFGZS": 0x0508C8,
        "CWBGRLMXS": 0x050A86,
        "CWBGRLP": 0x051E96,
        "CWBGTABKOM": 0x050B48,
        "CWBGVERD": 0x051A1C,
        "CWBGWDKBA": 0x051E32,
        "CWBGWNWVF": 0x051E8A,
        "CWBKS": 0x051EAB,
        "CWBKS2": 0x051EAC,
        "CWBKS3": 0x051EAD,
        "CWBKSPRDRV": 0x051EAE,
        "CWBOADAP": 0x052357,
        "CWBRCFG": 0x0591FE,
        "CWCOMCILME": 0x05240C,
        "CWDALA": 0x053F54,
        "CWDBKS": 0x05243C,
        "CWDBKSE": 0x05240F,
        "CWDBKSPL": 0x052426,
        "CWDCFFLR": 0x0524E4,
        "CWDCV": 0x0524EC,
        "CWDCV2": 0x0524EE,
        "CWDDKV": 0x0525C8,
        "CWDDSKV": 0x0525E8,
        "CWDDYLSU": 0x0526C6,
        "CWDESOK": 0x0527A8,
        "CWDETAKH": 0x05280A,
        "CWDHDRPP": 0x052852,
        "CWDHDRPP2": 0x052853,
        "CWDHLSF": 0x05295A,
        "CWDHLSH": 0x0529D8,
        "CWDHRLSU": 0x052A5C,
        "CWDICLSU": 0x052A9C,
        "CWDINOAP": 0x04EC31,
        "CWDINOFE": 0x04EC32,
        "CWDINOKS": 0x04EC33,
        "CWDINOLD": 0x04EC34,
        "CWDINONW": 0x04EC35,
        "CWDINOTE": 0x04EC36,
        "CWDKATEBAP": 0x052B1E,
        "CWDKATNO": 0x0591FF,
        "CWDKATSPEB": 0x052B1F,
        "CWDKNOLU": 0x04C3D8,
        "CWDKRSA": 0x052D46,
        "CWDKS": 0x052D4C,
        "CWDKVBDEPL": 0x052D86,
        "CWDLDP": 0x052E85,
        "CWDLDR": 0x053140,
        "CWDLLR": 0x053236,
        "CWDLRIKL": 0x04C3D9,
        "CWDLSAFK": 0x053272,
        "CWDLSAHK": 0x0532B2,
        "CWDLSSA": 0x05334E,
        "CWDLSU": 0x059200,
        "CWDMDE": 0x053F55,
        "CWDMDFCER": 0x053F56,
        "CWDMDPAT": 0x05367F,
        "CWDMDPATACT": 0x053680,
        "CWDMDZAG": 0x0540B0,
        "CWDNMAX": 0x05413E,
        "CWDPCS": 0x0523F4,
        "CWDPREM": 0x05FF68,
        "CWDPREMEO": 0x054236,
        "CWDPSLS": 0x059226,
        "CWDSKVADP": 0x058100,
        "CWDSLS": 0x059228,
        "CWDSTHDR": 0x054458,
        "CWDSUVR": 0x05445E,
        "CWDTABKOM": 0x0544B6,
        "CWDTCC": 0x04F5FA,
        "CWDTDW": 0x0544C0,
        "CWDTEAPP": 0x054508,
        "CWDTEFA": 0x054509,
        "CWDTEMSFR": 0x0544C8,
        "CWDTERL": 0x05450A,
        "CWDTHM": 0x05FF69,
        "CWDVEFO": 0x04ED47,
        "CWDYEXSC": 0x0526C7,
        "CWDYEXSCB": 0x0526C8,
        "CWDYLSF": 0x052608,
        "CWDYLSH": 0x052668,
        "CWERFIL": 0x059201,
        "CWERRLDP": 0x052E86,
        "CWEVAB": 0x04C51E,
        "CWEVAPDEN": 0x056F76,
        "CWEVEKOMNH": 0x058D70,
        "CWEVEKOMNL": 0x058D74,
        "CWEVEKOMXH": 0x058D78,
        "CWEVEKOMXL": 0x058D7C,
        "CWEVEKONPH": 0x058D80,
        "CWEVEKONPL": 0x058D84,
        "CWEVEKOSIL": 0x058D88,
        "CWFAENSWO": 0x051E3C,
        "CWFAGALS": 0x056FA8,
        "CWFAPAFG": 0x056FC4,
        "CWFKPLSINI": 0x05B9D2,
        "CWFLSUBB": 0x056FEE,
        "CWFPC": 0x0605C2,
        "CWFPCES": 0x0605C3,
        "CWFPCMKSBG": 0x0605DA,
        "CWFPCTVTEV": 0x060474,
        "CWFRST": 0x059202,
        "CWFSSZPA": 0x060924,
        "CWFUEDK": 0x057012,
        "CWFVSTPLDP": 0x052E88,
        "CWGGATS": 0x0571A6,
        "CWGGEGAS": 0x05FF6A,
        "CWGGLBK": 0x057992,
        "CWGGLS": 0x0579AC,
        "CWGGLSU": 0x0577C2,
        "CWGGTFM2": 0x057AE0,
        "CWGGTUMG": 0x05808A,
        "CWGRABH": 0x059203,
        "CWHDR": 0x0584D6,
        "CWHDRKH": 0x052D87,
        "CWHDRPSOL": 0x058118,
        "CWHFMKB": 0x05722C,
        "CWHFMRSE": 0x05722D,
        "CWHRLSU": 0x0586F0,
        "CWIGC": 0x060FD6,
        "CWINJPRCRS": 0x058D0C,
        "CWKAMFZKH": 0x05409A,
        "CWKHATRIP": 0x04E6D4,
        "CWKHMR": 0x058D9E,
        "CWKHZW": 0x06171E,
        "CWKLIMA": 0x059204,
        "CWKMMILSCT": 0x059205,
        "CWKON3TCC": 0x052478,
        "CWKONABG": 0x059206,
        "CWKONCCTKA": 0x052479,
        "CWKONDTFA": 0x057A92,
        "CWKONDTFM": 0x057AE1,
        "CWKONFGR": 0x059207,
        "CWKONFLS": 0x059208,
        "CWKONFZ1[0]": 0x059209,
        "CWKONFZ1[1]": 0x05920A,
        "CWKONGTM": 0x057AE2,
        "CWKONLS": 0x05920B,
        "CWKOSLKH": 0x05922A,
        "CWKRFTPFMC": 0x0592F0,
        "CWKRINT": 0x0592F1,
        "CWKRLZFK": 0x0594EA,
        "CWKRNLR": 0x0594D2,
        "CWKROFFGZ": 0x0594EB,
        "CWKRREF": 0x0592F2,
        "CWKRSHIFT": 0x0576D4,
        "CWKRVKR": 0x0592F3,
        "CWKSEAG[0]": 0x04F5F2,
        "CWKSEAG[1]": 0x04F5F4,
        "CWKTAGRA": 0x05920C,
        "CWKVHR": 0x05FF6C,
        "CWLAKH": 0x0597F8,
        "CWLAMABM": 0x04F6D6,
        "CWLAMBTS": 0x059A3E,
        "CWLAMBTS2": 0x059A3F,
        "CWLAMKO": 0x059FF0,
        "CWLAMKOAP": 0x059FF1,
        "CWLBK": 0x05A24C,
        "CWLBKABG": 0x05A24D,
        "CWLBKFGS": 0x05A212,
        "CWLDRADAPQ": 0x05A8BB,
        "CWLDRDAEAD": 0x05AA36,
        "CWLDREG": 0x05AB86,
        "CWLDRPLS": 0x05B9D3,
        "CWLDUVST": 0x05BC30,
        "CWLLRMR": 0x05C6BC,
        "CWLLRNFA": 0x05C814,
        "CWLLRNS": 0x05C8B6,
        "CWLRAEBORA": 0x05C946,
        "CWLRAT": 0x05C9DE,
        "CWLRFKEB": 0x05CA44,
        "CWLRFKEF": 0x05CA98,
        "CWLRFZA": 0x04F6F0,
        "CWLRHKC": 0x05CB90,
        "CWLRHKEB": 0x05CD9A,
        "CWLRKA": 0x05CDF8,
        "CWLRMS": 0x05CEE9,
        "CWLRSMOD": 0x05CE78,
        "CWLSFA": 0x05920D,
        "CWLSHA": 0x05920E,
        "CWLSUFTDL": 0x0577C3,
        "CWLSUOFFS": 0x04F724,
        "CWLURKH": 0x05393A,
        "CWMDAPP": 0x05920F,
        "CWMDARE[0]": 0x05D43A,
        "CWMDARE[1]": 0x05D43B,
        "CWMDIST": 0x05DD22,
        "CWMDRLMN": 0x05DDA8,
        "CWME7": 0x0580EE,
        "CWMIDMD[0]": 0x05F9C2,
        "CWMIDMD[1]": 0x05F9C3,
        "CWMODAP": 0x04EBB3,
        "CWMSUDKSOM": 0x05E464,
        "CWMSVRECUR": 0x05E128,
        "CWNGFILNP": 0x050316,
        "CWNLKO": 0x05E77C,
        "CWNMAXOH": 0x05E906,
        "CWNMXMD": 0x05E786,
        "CWNSABG": 0x059210,
        "CWNSKH": 0x05E990,
        "CWNSTAT": 0x05C8B7,
        "CWNSWLMOD": 0x054A48,
        "CWNWEGTR[0]": 0x04E854,
        "CWNWEGTR[1]": 0x04E855,
        "CWNWEGTR[2]": 0x04E856,
        "CWNWEVDA": 0x05EA8A,
        "CWNWEVO": 0x05EA8C,
        "CWNWFE": 0x051E3D,
        "CWNWRE": 0x060CD4,
        "CWNWREFADA": 0x05EA98,
        "CWNWSE": 0x04E816,
        "CWNWSG": 0x04E818,
        "CWNWTVSFVE": 0x050319,
        "CWOBD": 0x059211,
        "CWODSLSLL": 0x054448,
        "CWORING": 0x04E84E,
        "CWOSCME": 0x05032D,
        "CWPACALVAL": 0x05EFE0,
        "CWPIRGKL1": 0x04F750,
        "CWPLGU": 0x050598,
        "CWPLLSU": 0x0541CE,
        "CWPRSOLAP": 0x058119,
        "CWPRSOLBG": 0x05811A,
        "CWPSF": 0x04F524,
        "CWPSHSFE": 0x052958,
        "CWPSHSHE": 0x0529D6,
        "CWPSHSVE": 0x052A54,
        "CWPSLBKE": 0x052E3C,
        "CWPSLDE": 0x052E5A,
        "CWPSLDPE": 0x052E60,
        "CWPSMTRE": 0x054138,
        "CWPSNWSE": 0x0541BA,
        "CWPSSLPE": 0x054328,
        "CWPSTEVE": 0x054504,
        "CWPSUVSE": 0x053230,
        "CWPULLUPTM": 0x057AE3,
        "CWPWF": 0x059212,
        "CWRBS": 0x0508C2,
        "CWRBSTPLDP": 0x052E8A,
        "CWREFI": 0x0592F4,
        "CWRKSPLIT": 0x05F006,
        "CWRKTIFK": 0x05F180,
        "CWRLAPPL": 0x050AE6,
        "CWRLMX": 0x05B20E,
        "CWRPSLSU": 0x05F7A6,
        "CWRR": 0x059213,
        "CWRTPE": 0x0510AE,
        "CWSACAST": 0x05872A,
        "CWSACEWSOF": 0x05872C,
        "CWSACEWSON": 0x05872E,
        "CWSAFG": 0x04E857,
        "CWSAWE": 0x04E858,
        "CWSCTMDE": 0x059214,
        "CWSLS": 0x059215,
        "CWSPDGOV": 0x060398,
        "CWSTADAP": 0x05FA1F,
        "CWSTATFNCP": 0x05FB58,
        "CWSTDMD": 0x053F98,
        "CWSTPCNF[0]": 0x053F99,
        "CWSTPCNF[1]": 0x053F9A,
        "CWSTPNOT": 0x053F9B,
        "CWSTPNOT2": 0x053F9C,
        "CWSUBPCHK": 0x052E8C,
        "CWSYN2APM": 0x059216,
        "CWTF": 0x059217,
        "CWTFUELM": 0x050BA8,
        "CWTFUELSQ": 0x050C7C,
        "CWTIPIN": 0x04E766,
        "CWTKAA": 0x058730,
        "CWTKAAAND": 0x058734,
        "CWTKAAAND2": 0x058774,
        "CWTKAACOD": 0x0587B4,
        "CWTKAAMWB": 0x0587C4,
        "CWTKAAOR": 0x0587D4,
        "CWTKAAOR2": 0x058814,
        "CWTKST": 0x058954,
        "CWTMSV": 0x050FDE,
        "CWTOCOND": 0x0607C6,
        "CWTOSPM": 0x05101A,
        "CWTPE": 0x0510AF,
        "CWTPEBAST": 0x0510B0,
        "CWTUMINI": 0x05808B,
        "CWUHR": 0x059218,
        "CWVFN": 0x0594EC,
        "CWVSTMSV": 0x060925,
        "CWWAKSH": 0x059219,
        "CWWDKSOM": 0x060CCA,
        "CWWFS": 0x062936,
        "CWWL": 0x05A02A,
        "CWZGST": 0x05921A,
        "CWZUEAB": 0x058CDB,
        "CWZWOPT": 0x0622E4,
        "CWZWWLE": 0x06275C,
        "CW_BDE_UC": 0x041C1E,
        "CW_BDE_UM": 0x0414E8,
        "CW_DTKAC": 0x058058,
        "CW_HWVAR": 0x05921B,
        "CW_MDE8E": 0x062932,
        "CW_TABST": 0x057AE4,
        "CW_ZBNK_UM": 0x0414F0,
    },

    # ── KF/KL/FW/PO maps (817 from DAMOS — complete set) ─────────────
    maps={
        "FWEHT": (0x056F44, 9, 1),
        "FWEMRFA": (0x056F5C, 6, 1),
        "FWET": (0x056F6C, 9, 1),
        "FWFLBHSP": (0x06175A, 1, 1),
        "FWFLBZWMN": (0x06175B, 1, 1),
        "FWIHDR": (0x0584E0, 8, 1),
        "FWMABGW": (0x0510B4, 1, 1),
        "FWMFKW": (0x0510B5, 1, 1),
        "FWMKATW": (0x0510B6, 1, 1),
        "FWMWHSPF": (0x04EBEF, 1, 1),
        "FWMZAPWF": (0x0510B7, 1, 1),
        "FWMZFPWF": (0x0510B8, 1, 1),
        "FWMZKPWF": (0x0510B9, 1, 1),
        "FWPHDR": (0x0584F1, 8, 1),
        "FWRLDKNM": (0x0508E0, 6, 1),
        "FWSFMWHSPF": (0x05F007, 1, 1),
        "FWSFRKS": (0x05F008, 1, 1),
        "FWSTAB": (0x054AE5, 6, 1),
        "FWTIHO1PH": (0x0546FA, 1, 1),
        "FWWBHO1PH": (0x0546FC, 1, 1),
        "KFADASTEP": (0x05FA33, 3, 6),
        "KFAMAL1": (0x0539BE, 8, 8),
        "KFAMAL2": (0x0539FE, 8, 8),
        "KFAMAL[0]": (0x05393E, 8, 8),
        "KFAMAL[1]": (0x05397E, 8, 8),
        "KFATAPIXA": (0x04D728, 7, 9),
        "KFATLAMS": (0x04D86E, 6, 10),
        "KFATVBRXA": (0x04D9A4, 4, 7),
        "KFATVPIXA": (0x04D9FC, 7, 7),
        "KFATZWHS": (0x04DA72, 6, 6),
        "KFATZWMS": (0x04DACE, 6, 6),
        "KFBADE": (0x056DD6, 7, 9),
        "KFBS_UC": (0x041B13, 1, 1),
        "KFBS_UM": (0x0413F3, 1, 1),
        "KFCOMSV": (0x04C54E, 6, 8),
        "KFDLAQHOM": (0x057836, 10, 10),
        "KFDLASO": (0x05CF0E, 10, 10),
        "KFDLATRNL": (0x04DCA2, 5, 5),
        "KFDLAZGST": (0x0578A8, 6, 6),
        "KFDLUR1": (0x05354A, 8, 8),
        "KFDLUR2": (0x0535CA, 8, 8),
        "KFDLUR[0]": (0x05344A, 8, 8),
        "KFDLUR[1]": (0x0534CA, 8, 8),
        "KFDMSTES": (0x0605F8, 6, 5),
        "KFDMTE": (0x06068E, 5, 3),
        "KFDNBNSKH": (0x05FA6E, 3, 6),
        "KFDNBURNS": (0x05FAA8, 3, 6),
        "KFDPBSLSMF": (0x054346, 6, 6),
        "KFDPLGU": (0x0505C0, 8, 8),
        "KFDPSLFHMN": (0x05439E, 3, 3),
        "KFDPSLFHMX": (0x0543C0, 3, 3),
        "KFDPSLIHMX": (0x0543E2, 3, 3),
        "KFDTGW": (0x04E355, 8, 8),
        "KFDTMBH1": (0x057B20, 12, 12),
        "KFDTMBH2": (0x057BCA, 12, 12),
        "KFDTMBH3": (0x057C74, 12, 12),
        "KFDTMBH4": (0x057D1E, 12, 12),
        "KFDTMRS[0]": (0x057DB9, 4, 5),
        "KFDTMRS[1]": (0x057DD9, 4, 5),
        "KFDTMTE[0]": (0x057DF9, 4, 5),
        "KFDTMTE[1]": (0x057E19, 4, 5),
        "KFDTMTR4AC": (0x057E79, 4, 5),
        "KFDTMTR[0]": (0x057E39, 4, 5),
        "KFDTMTR[1]": (0x057E59, 4, 5),
        "KFDTMTU[0]": (0x057E99, 4, 5),
        "KFDTMTU[1]": (0x057EB9, 4, 5),
        "KFDWBH1SKO": (0x04DD60, 8, 10),
        "KFDWBHK2S1": (0x04DDB0, 8, 10),
        "KFDWBHO1SK": (0x04DE00, 8, 10),
        "KFDWGSQ": (0x05ABCE, 7, 10),
        "KFDWNWCSE": (0x054153, 4, 4),
        "KFDWNWDMXE": (0x054177, 5, 6),
        "KFDYESPF": (0x04E76B, 4, 13),
        "KFDYMNTVS": (0x0592CF, 5, 6),
        "KFDZK": (0x0614DC, 12, 16),
        "KFDZMNST": (0x061768, 6, 4),
        "KFDZWHKS": (0x06138E, 8, 8),
        "KFDZWHSP": (0x0613CE, 8, 8),
        "KFDZWKG": (0x060FF0, 12, 8),
        "KFDZWOHKS": (0x050C9E, 12, 16),
        "KFDZWOHSP": (0x050D7C, 12, 16),
        "KFDZWOM": (0x0622FD, 4, 5),
        "KFDZWSPM": (0x06178E, 4, 8),
        "KFEAKHKS": (0x04DB3A, 8, 8),
        "KFEHBRXA": (0x04DBD6, 4, 8),
        "KFETAKHKTL": (0x058DA6, 8, 8),
        "KFETAKHKTT": (0x058E26, 8, 8),
        "KFETAKHKW": (0x058EA6, 8, 8),
        "KFETAKHLMN": (0x05E1C4, 4, 4),
        "KFETAKHTMN": (0x05E1F8, 4, 4),
        "KFETASLAD": (0x058F26, 8, 8),
        "KFETASLFA": (0x058FA6, 8, 8),
        "KFETAST": (0x0515D4, 16, 16),
        "KFETASVM": (0x051A1D, 16, 16),
        "KFETAVFZG": (0x05DDB3, 4, 4),
        "KFETAWSSLP": (0x050268, 4, 4),
        "KFEXLACTX": (0x04DC29, 3, 7),
        "KFFAZBKS": (0x051EE0, 5, 7),
        "KFFDLBTS": (0x059A94, 12, 16),
        "KFFHOTMHDR": (0x05287C, 4, 4),
        "KFFHOTMKO": (0x05251C, 4, 4),
        "KFFKASX": (0x06070A, 4, 5),
        "KFFKPBRRES": (0x04F86E, 18, 8),
        "KFFKRXTM": (0x05B241, 4, 4),
        "KFFKTMRFS": (0x05C6CC, 3, 3),
        "KFFKUPRLLB": (0x04F9C8, 18, 10),
        "KFFKUPRLMX": (0x04FB6A, 18, 10),
        "KFFLAF": (0x051F48, 7, 8),
        "KFFLAFSSP": (0x051FB8, 1, 1),
        "KFFLDEO": (0x05B252, 8, 8),
        "KFFLLDE": (0x05B2D2, 8, 8),
        "KFFLTA": (0x052EEE, 4, 4),
        "KFFMSML": (0x05028A, 8, 8),
        "KFFNSAMX": (0x054852, 3, 6),
        "KFFNSHO": (0x054C17, 4, 6),
        "KFFPBR": (0x04FD0C, 18, 10),
        "KFFPBRKL1": (0x04FEAE, 18, 10),
        "KFFPDSLS": (0x05075C, 8, 8),
        "KFFRKHK2K1": (0x05F009, 8, 8),
        "KFFRKHP2K1": (0x05F066, 4, 8),
        "KFFRKHP2MX": (0x05F0CA, 8, 8),
        "KFFRMIN": (0x05CF82, 4, 5),
        "KFFRTMKI": (0x05DACE, 9, 6),
        "KFFSLDE": (0x05B352, 8, 8),
        "KFFTEVFX": (0x060728, 4, 4),
        "KFFTPKR": (0x059304, 4, 6),
        "KFFTSRRX": (0x050AA6, 6, 6),
        "KFFWLHDE[0]": (0x054F8F, 12, 12),
        "KFFWLHDE[1]": (0x05501F, 12, 12),
        "KFFWLHDE[2]": (0x0550AF, 12, 12),
        "KFFWLHDE[3]": (0x05513F, 12, 12),
        "KFFWLHDE[4]": (0x0551CF, 12, 12),
        "KFFWLHDE[5]": (0x05525F, 12, 12),
        "KFFWLKFTBR": (0x050F03, 5, 8),
        "KFFWLLDE": (0x05B3D2, 8, 8),
        "KFFWLN": (0x0552FE, 3, 6),
        "KFFWLNDE": (0x055324, 6, 12),
        "KFFWLNEE": (0x055380, 6, 12),
        "KFFWLRLHDE[0]": (0x0554E8, 6, 8),
        "KFFWLRLHDE[1]": (0x055518, 6, 8),
        "KFFWLRLHDE[2]": (0x055548, 6, 8),
        "KFFWLRLHDE[3]": (0x055578, 6, 8),
        "KFFWLRLHDE[4]": (0x0555A8, 6, 8),
        "KFFWLRLHDE[5]": (0x0555D8, 6, 8),
        "KFFWLRL[0]": (0x0553C8, 6, 8),
        "KFFWLRL[1]": (0x0553F8, 6, 8),
        "KFFWLRL[2]": (0x055428, 6, 8),
        "KFFWLRL[3]": (0x055458, 6, 8),
        "KFFWLRL[4]": (0x055488, 6, 8),
        "KFFWLRL[5]": (0x0554B8, 6, 8),
        "KFFWL[0]": (0x054C2F, 12, 12),
        "KFFWL[1]": (0x054CBF, 12, 12),
        "KFFWL[2]": (0x054D4F, 12, 12),
        "KFFWL[3]": (0x054DDF, 12, 12),
        "KFFWL[4]": (0x054E6F, 12, 12),
        "KFFWL[5]": (0x054EFF, 12, 12),
        "KFGLTA": (0x052F0C, 4, 4),
        "KFGRPWBHDY": (0x04DE50, 8, 10),
        "KFHKPB": (0x05CC42, 7, 7),
        "KFHSSLDSUP": (0x05BC66, 16, 16),
        "KFIWG": (0x05AC5A, 13, 8),
        "KFKAPAKR": (0x06097C, 10, 10),
        "KFKASNH": (0x060738, 4, 4),
        "KFKATI": (0x0548DE, 12, 12),
        "KFKDBGKV": (0x04F68A, 6, 6),
        "KFKE0": (0x05931C, 4, 13),
        "KFKE1": (0x059350, 4, 13),
        "KFKE2": (0x059384, 4, 13),
        "KFKE3": (0x0593B8, 4, 13),
        "KFKHFM": (0x05726E, 14, 14),
        "KFKHFMUG": (0x057432, 14, 14),
        "KFKHOATI": (0x05498C, 12, 4),
        "KFKNKSSK": (0x051FD0, 7, 5),
        "KFKORMTMOD": (0x06042A, 8, 4),
        "KFKRFKN": (0x05950C, 4, 8),
        "KFKRINT1G": (0x0593FB, 5, 8),
        "KFKRINT2G": (0x059433, 5, 8),
        "KFKRINT3G": (0x05946B, 5, 8),
        "KFKSTTHP2[0]": (0x055D60, 2, 12),
        "KFKSTTHP2[1]": (0x055D8A, 2, 12),
        "KFKSTTHP2[2]": (0x055DB4, 2, 12),
        "KFKSTTHP2[3]": (0x055DDE, 2, 12),
        "KFKSTTHP2[4]": (0x055E08, 2, 12),
        "KFKSTTHP2[5]": (0x055E32, 2, 12),
        "KFKSTTSHX[0]": (0x055E5C, 2, 12),
        "KFKSTTSHX[1]": (0x055E86, 2, 12),
        "KFKSTTSHX[2]": (0x055EB0, 2, 12),
        "KFKSTTSHX[3]": (0x055EDA, 2, 12),
        "KFKSTTSHX[4]": (0x055F04, 2, 12),
        "KFKSTTSHX[5]": (0x055F2E, 2, 12),
        "KFKSTT[0]": (0x055BD4, 2, 12),
        "KFKSTT[1]": (0x055C16, 2, 12),
        "KFKSTT[2]": (0x055C58, 2, 12),
        "KFKSTT[3]": (0x055C9A, 2, 12),
        "KFKSTT[4]": (0x055CDC, 2, 12),
        "KFKSTT[5]": (0x055D1E, 2, 12),
        "KFKSWF": (0x053F6A, 6, 6),
        "KFLADSLS": (0x05980A, 3, 3),
        "KFLAFWL": (0x04F311, 6, 8),
        "KFLAMKR": (0x04F341, 6, 6),
        "KFLAMKRL": (0x04F365, 6, 6),
        "KFLANS": (0x05A052, 12, 12),
        "KFLANSKH": (0x05983C, 12, 6),
        "KFLASWLR": (0x05A172, 12, 12),
        "KFLBKAPP": (0x05A272, 8, 8),
        "KFLBKAPPRN": (0x05A2CC, 8, 8),
        "KFLBKHKHS2": (0x05A320, 6, 6),
        "KFLBKHKSS": (0x05A35E, 8, 8),
        "KFLBKHKSS2": (0x05A3B8, 8, 8),
        "KFLBKHOKHS": (0x05A40C, 6, 6),
        "KFLBKHOMS": (0x05A452, 12, 10),
        "KFLBKHOMS2": (0x05A4EC, 12, 10),
        "KFLBKHOMTA": (0x05A586, 12, 10),
        "KFLBKHOMTM": (0x05A618, 8, 8),
        "KFLBKHOTA2": (0x05A67A, 12, 10),
        "KFLBKHOTM2": (0x05A70C, 8, 8),
        "KFLBKHTAK2": (0x05A76E, 12, 10),
        "KFLBKHTAKZ": (0x05A808, 12, 10),
        "KFLBTS": (0x059B54, 12, 16),
        "KFLBTSLBKO": (0x059C14, 12, 16),
        "KFLBTSLG": (0x059CDE, 4, 4),
        "KFLDHBN": (0x05B464, 8, 8),
        "KFLKOXML": (0x05CE12, 4, 5),
        "KFLMSKH": (0x0598F0, 8, 8),
        "KFLMSLS": (0x059994, 8, 8),
        "KFLRSG1": (0x05CFAA, 8, 7),
        "KFLRSG2": (0x05D01A, 8, 7),
        "KFLRSG4": (0x05D08A, 8, 7),
        "KFLRSP1": (0x05D0FA, 8, 7),
        "KFLRSP2": (0x05D16A, 8, 7),
        "KFLRSP3": (0x05D1DA, 8, 7),
        "KFLRSP4": (0x05D24A, 8, 7),
        "KFLUAR1": (0x053796, 8, 8),
        "KFLUAR2": (0x053816, 8, 8),
        "KFLUARMN": (0x053896, 8, 8),
        "KFLUAR[0]": (0x053696, 8, 8),
        "KFLUAR[1]": (0x053716, 8, 8),
        "KFLURB1": (0x053B3E, 8, 8),
        "KFLURB2": (0x053BBE, 8, 8),
        "KFLURB[0]": (0x053A3E, 8, 8),
        "KFLURB[1]": (0x053ABE, 8, 8),
        "KFLURM1": (0x053D3E, 8, 8),
        "KFLURM[0]": (0x053C3E, 8, 8),
        "KFLURM[1]": (0x053CBE, 8, 8),
        "KFMAKRMNSP": (0x057751, 4, 13),
        "KFMAKRMXSP": (0x057785, 4, 13),
        "KFMDSM": (0x05DE96, 10, 3),
        "KFMDSRL": (0x05DED2, 11, 16),
        "KFMIOP": (0x05D91E, 12, 16),
        "KFMIRL": (0x05DBA2, 12, 16),
        "KFMISALFHO": (0x053FB9, 2, 5),
        "KFMISALTMT": (0x053FD0, 4, 6),
        "KFMI_UC": (0x041B40, 8, 8),
        "KFMI_UM": (0x041424, 8, 8),
        "KFMODI": (0x0540D2, 8, 6),
        "KFMRESFS": (0x05C705, 4, 6),
        "KFMRESI": (0x05C71D, 4, 6),
        "KFMRESKH": (0x05C765, 4, 6),
        "KFMRESK[0]": (0x05C735, 4, 6),
        "KFMRESK[1]": (0x05C74D, 4, 6),
        "KFMRESNL": (0x05C77D, 4, 6),
        "KFMRESTA": (0x05C795, 4, 4),
        "KFMRES[0]": (0x05C6D5, 4, 6),
        "KFMRES[1]": (0x05C6ED, 4, 6),
        "KFMSNWDKVP": (0x05012C, 8, 16),
        "KFMSUDKN": (0x05E47C, 4, 12),
        "KFMWG": (0x051804, 11, 11),
        "KFNATLW": (0x051B1E, 16, 16),
        "KFNLLNST": (0x05EA44, 6, 6),
        "KFNMAXKI[0]": (0x05E7B1, 9, 4),
        "KFNMAXKI[1]": (0x05E7D5, 9, 4),
        "KFNMAXKI[2]": (0x05E7F9, 9, 4),
        "KFNMAXKI[3]": (0x05E81D, 9, 4),
        "KFNMAXKP[0]": (0x05E841, 9, 4),
        "KFNMAXKP[1]": (0x05E865, 9, 4),
        "KFNMAXKP[2]": (0x05E889, 9, 4),
        "KFNMAXKP[3]": (0x05E8AD, 9, 4),
        "KFNSA": (0x055613, 3, 6),
        "KFNSKHLL": (0x05E9AE, 4, 8),
        "KFNSOLHT": (0x05E942, 4, 4),
        "KFNSRLHO": (0x0549BC, 6, 8),
        "KFNSTAMX": (0x05FAE0, 4, 4),
        "KFNSWRL": (0x055625, 6, 8),
        "KFNTBKS": (0x052010, 8, 10),
        "KFNWEGM[0]": (0x04E86B, 8, 5),
        "KFNWEGM[1]": (0x04E893, 8, 5),
        "KFNWEGM[2]": (0x04E8BB, 8, 5),
        "KFNWKHE1": (0x05EAB6, 12, 16),
        "KFNWKHKE1": (0x05EB76, 12, 16),
        "KFNWKHLLE": (0x05EC36, 4, 4),
        "KFNWKHLLKE": (0x05EC46, 4, 4),
        "KFNWKRE1": (0x05EC56, 12, 16),
        "KFNWLLE": (0x05ED16, 4, 4),
        "KFNWRDE": (0x060CF2, 5, 5),
        "KFNWRPE": (0x060D0B, 5, 5),
        "KFNWRSIE": (0x060D24, 5, 5),
        "KFNWSE1": (0x05ED26, 12, 16),
        "KFNWTME": (0x05EDF2, 4, 6),
        "KFNWWLE1": (0x05EE0A, 12, 16),
        "KFNWWLLE": (0x05EECA, 4, 4),
        "KFOSCFN": (0x05035E, 8, 8),
        "KFOSCHN": (0x050402, 8, 8),
        "KFPLGUB": (0x050664, 8, 8),
        "KFPOASR": (0x05BA2C, 12, 10),
        "KFPRNL": (0x052DC6, 3, 4),
        "KFPRSOLHKS": (0x058120, 8, 8),
        "KFPRSOLHMM": (0x0581A0, 8, 8),
        "KFPRSOLHOM": (0x058220, 8, 8),
        "KFPRSOLKH": (0x0582A0, 8, 8),
        "KFPRSOLOFF": (0x058320, 8, 8),
        "KFPRSOLSCH": (0x0583A0, 8, 8),
        "KFPSF": (0x04F542, 4, 8),
        "KFPSLTMTA": (0x0507E6, 4, 4),
        "KFPSNS": (0x0520C2, 5, 5),
        "KFPVTMSV": (0x05052E, 8, 6),
        "KFPWG": (0x05AD2A, 13, 8),
        "KFRAMNLIM": (0x0523A0, 1, 1),
        "KFRIN": (0x0579F0, 1, 1),
        "KFRINF": (0x052984, 3, 5),
        "KFRINH": (0x052A02, 3, 5),
        "KFRINSTART": (0x0579F2, 1, 1),
        "KFRKUMTOH2": (0x056E2A, 4, 4),
        "KFRKUMTOHO": (0x056E5E, 4, 4),
        "KFRLATR": (0x04DCE0, 5, 5),
        "KFRLMN": (0x0509AA, 5, 12),
        "KFSDLDSUA": (0x05BE8E, 16, 6),
        "KFSDLUSDMR": (0x05470E, 4, 6),
        "KFSDLUSLBK": (0x054746, 12, 6),
        "KFSDLUSOL": (0x0547AE, 12, 6),
        "KFSDLUSRRI": (0x054806, 4, 6),
        "KFSGANG": (0x05A8E2, 6, 8),
        "KFSTHO": (0x055F52, 4, 6),
        "KFSVDLDUVP": (0x05BF80, 16, 16),
        "KFSWALUMV": (0x05449E, 4, 2),
        "KFSWALUMV1": (0x0544AE, 4, 2),
        "KFSWKFZK": (0x06159C, 12, 16),
        "KFSWKFZKR": (0x06165C, 12, 16),
        "KFSZFNM": (0x060E38, 8, 8),
        "KFSZFRL": (0x060E8A, 8, 8),
        "KFSZKLAMFA": (0x04F38A, 8, 6),
        "KFSZMN": (0x060ECA, 8, 8),
        "KFSZMX": (0x060F4A, 8, 8),
        "KFTARX": (0x05B4A4, 10, 12),
        "KFTARXB": (0x05B594, 10, 12),
        "KFTARXZK": (0x05B684, 10, 12),
        "KFTCONSTTP": (0x050906, 3, 8),
        "KFTDDNWNPE": (0x0541A0, 5, 4),
        "KFTDLDTVM": (0x05AE14, 8, 8),
        "KFTEKAH": (0x060748, 4, 4),
        "KFTETK": (0x05210C, 5, 5),
        "KFTEVP": (0x06048E, 9, 5),
        "KFTFUELAB": (0x050BC0, 4, 8),
        "KFTKRVFN": (0x059548, 4, 8),
        "KFTLAFA": (0x04F3EA, 8, 6),
        "KFTNSEADMX": (0x04EB32, 2, 4),
        "KFTNVNWFAE": (0x051E51, 4, 5),
        "KFTOCHLW": (0x05100F, 3, 3),
        "KFTONVGW": (0x04E395, 8, 8),
        "KFTOSPMVRL": (0x05102D, 5, 5),
        "KFTOSPMWC": (0x05104E, 2, 4),
        "KFTPRAEDQ": (0x05AE72, 5, 8),
        "KFTSAVGRL": (0x04E8FE, 8, 8),
        "KFTVFRRMB": (0x05452D, 3, 4),
        "KFTVLAMBTS": (0x059D04, 8, 6),
        "KFTVLBTS": (0x059D82, 8, 12),
        "KFTVLDST": (0x04DD2E, 4, 6),
        "KFTVPHTEV": (0x0604D4, 6, 4),
        "KFTVPWG1Q": (0x05AEE6, 6, 10),
        "KFTVSA": (0x04E93E, 8, 5),
        "KFTVSAGNG": (0x04E97B, 3, 8),
        "KFTVSAGNG2": (0x04E9C1, 3, 8),
        "KFTVSAKAT": (0x04E9F2, 4, 8),
        "KFTVWG": (0x04E3D5, 8, 8),
        "KFTXFTA": (0x052F2E, 5, 5),
        "KFUSFKW": (0x05CAF0, 6, 6),
        "KFUSHKW": (0x05CCB2, 6, 6),
        "KFVADE": (0x056E7E, 7, 9),
        "KFVPDKLD": (0x05316A, 12, 10),
        "KFVPDKSE": (0x05BB3A, 8, 12),
        "KFVSTVG": (0x060AD0, 6, 8),
        "KFVSTVO": (0x060B30, 6, 8),
        "KFVTFUEL": (0x050BF0, 6, 8),
        "KFVZMSVDW": (0x05E136, 4, 4),
        "KFWBHK2S1": (0x04DF90, 8, 8),
        "KFWBHP2S1": (0x04E194, 8, 8),
        "KFWDKMSNVP": (0x057070, 8, 16),
        "KFWEHK2K1": (0x04E1D4, 8, 8),
        "KFWEHP2K1": (0x04E214, 8, 8),
        "KFWESABRGM": (0x04E26A, 8, 6),
        "KFWG1": (0x05AF86, 8, 10),
        "KFWGS1": (0x05B046, 8, 6),
        "KFWGV": (0x04E43A, 8, 8),
        "KFWHZMSV": (0x05E150, 3, 5),
        "KFWKSTAB": (0x055F78, 4, 4),
        "KFWKSTN": (0x055F92, 4, 4),
        "KFWKSTTHP2[0]": (0x056456, 14, 12),
        "KFWKSTTHP2[1]": (0x05651A, 14, 12),
        "KFWKSTTHP2[2]": (0x0565DE, 14, 12),
        "KFWKSTTHP2[3]": (0x0566A2, 14, 12),
        "KFWKSTTHP2[4]": (0x056766, 14, 12),
        "KFWKSTTHP2[5]": (0x05682A, 14, 12),
        "KFWKSTTSHX[0]": (0x0568EE, 14, 12),
        "KFWKSTTSHX[1]": (0x0569B2, 14, 12),
        "KFWKSTTSHX[2]": (0x056A76, 14, 12),
        "KFWKSTTSHX[3]": (0x056B3A, 14, 12),
        "KFWKSTTSHX[4]": (0x056BFE, 14, 12),
        "KFWKSTTSHX[5]": (0x056CC2, 14, 12),
        "KFWKSTT[0]": (0x055FBE, 14, 12),
        "KFWKSTT[1]": (0x056082, 14, 12),
        "KFWKSTT[2]": (0x056146, 14, 12),
        "KFWKSTT[3]": (0x05620A, 14, 12),
        "KFWKSTT[4]": (0x0562CE, 14, 12),
        "KFWKSTT[5]": (0x056392, 14, 12),
        "KFWLBTSGAI": (0x059DE2, 12, 16),
        "KFWLFHO": (0x0549EC, 6, 4),
        "KFWMABG": (0x0510BA, 10, 10),
        "KFWMFK": (0x051182, 10, 10),
        "KFWMKAT[0]": (0x05124A, 10, 10),
        "KFWMKAT[1]": (0x051312, 10, 10),
        "KFWNSNW": (0x05566A, 5, 3),
        "KFWNWSAPE": (0x05EEF0, 8, 12),
        "KFWNWWKE": (0x04E6E8, 8, 8),
        "KFWPLGTA": (0x0506E4, 8, 8),
        "KFWSTAABRG": (0x055698, 6, 8),
        "KFWSTAARL": (0x0556C8, 6, 6),
        "KFWTBR": (0x050F43, 12, 10),
        "KFWTVTEV": (0x06051E, 5, 6),
        "KFWWLMLHDE[0]": (0x05580C, 8, 6),
        "KFWWLMLHDE[1]": (0x05583C, 8, 6),
        "KFWWLMLHDE[2]": (0x05586C, 8, 6),
        "KFWWLMLHDE[3]": (0x05589C, 8, 6),
        "KFWWLMLHDE[4]": (0x0558CC, 8, 6),
        "KFWWLMLHDE[5]": (0x0558FC, 8, 6),
        "KFWWLML[0]": (0x0556EC, 8, 6),
        "KFWWLML[1]": (0x05571C, 8, 6),
        "KFWWLML[2]": (0x05574C, 8, 6),
        "KFWWLML[3]": (0x05577C, 8, 6),
        "KFWWLML[4]": (0x0557AC, 8, 6),
        "KFWWLML[5]": (0x0557DC, 8, 6),
        "KFWWLNW": (0x055936, 5, 3),
        "KFWWNS": (0x055960, 8, 8),
        "KFWWSTAARL": (0x0559A0, 6, 6),
        "KFXFTA": (0x052F56, 4, 4),
        "KFZGVG": (0x060D92, 2, 2),
        "KFZW": (0x061050, 12, 16),
        "KFZW2": (0x061110, 12, 16),
        "KFZWKEVABO": (0x06141A, 12, 16),
        "KFZWKHKTL": (0x059026, 8, 8),
        "KFZWKHKTT": (0x059066, 8, 8),
        "KFZWKHKW": (0x0590A6, 8, 8),
        "KFZWLATE": (0x0617AE, 12, 16),
        "KFZWLATELB": (0x06186E, 12, 16),
        "KFZWLB1": (0x0611D0, 12, 16),
        "KFZWLB2": (0x061290, 12, 16),
        "KFZWMN": (0x06192E, 12, 16),
        "KFZWMNGS[0]": (0x0619EE, 12, 16),
        "KFZWMNGS[1]": (0x061AAE, 12, 16),
        "KFZWMNHKS": (0x061B6E, 12, 16),
        "KFZWMNHSP": (0x061C2E, 12, 16),
        "KFZWMNKH": (0x061CEE, 12, 16),
        "KFZWMNLB": (0x061DAE, 12, 16),
        "KFZWMNSLS": (0x061E6E, 12, 16),
        "KFZWMNST": (0x061F2E, 12, 16),
        "KFZWMS": (0x061FEE, 12, 16),
        "KFZWMSHKS": (0x0620AE, 12, 16),
        "KFZWMSLB": (0x06216E, 12, 16),
        "KFZWOP": (0x062312, 12, 16),
        "KFZWOP2": (0x0623D2, 12, 16),
        "KFZWOPL": (0x062492, 12, 16),
        "KFZWOPL2": (0x062552, 12, 16),
        "KFZWSTTHP2": (0x06264C, 8, 8),
        "KFZWSTTM": (0x062699, 6, 5),
        "KFZWSTTSHX": (0x0626CA, 8, 8),
        "KFZWSTZT": (0x06271C, 8, 8),
        "KFZWWLNM": (0x0627EE, 10, 10),
        "KFZWWLRL": (0x062868, 10, 10),
        "KFZW_UC": (0x041B80, 8, 8),
        "KFZW_UM": (0x041464, 8, 8),
        "KLADDBKS": (0x052454, 6, 1),
        "KLAF": (0x05FF72, 2, 2),
        "KLAFEMS": (0x05CB22, 6, 1),
        "KLAFTE": (0x0605A6, 14, 1),
        "KLALAHKAB": (0x05CCFE, 2, 1),
        "KLANFD": (0x05D2F4, 6, 1),
        "KLANFIN": (0x05D30E, 6, 1),
        "KLANFIP": (0x05D328, 6, 1),
        "KLANFN": (0x05D33C, 3, 1),
        "KLANFP": (0x05D350, 6, 1),
        "KLANFV": (0x05D362, 2, 1),
        "KLANLN": (0x05D36C, 3, 1),
        "KLANLT": (0x05D37A, 4, 1),
        "KLANLV": (0x05D386, 3, 1),
        "KLATMABKHK": (0x0513DA, 6, 1),
        "KLATMABKVK": (0x0513E0, 6, 1),
        "KLBAITR": (0x060BFA, 6, 1),
        "KLBIHDR": (0x05850E, 7, 1),
        "KLBOLIM": (0x05236C, 8, 1),
        "KLDADAPDAE": (0x05AA5E, 9, 1),
        "KLDCTAUTAB": (0x052492, 5, 1),
        "KLDCTMATAB": (0x0524A8, 5, 1),
        "KLDCTUMTAB": (0x0524BE, 5, 1),
        "KLDETAKH": (0x0590F4, 6, 1),
        "KLDFRHK2K1": (0x05F14A, 12, 1),
        "KLDFRKFRAK": (0x05CA14, 6, 1),
        "KLDFRKORAK": (0x05CA2E, 6, 1),
        "KLDIAGID": (0x04EC68, 1, 1),
        "KLDIDX": (0x04ECB6, 1, 1),
        "KLDLAQ": (0x0578D8, 5, 1),
        "KLDLSHKFO": (0x05CD08, 2, 1),
        "KLDLUL": (0x0531F4, 8, 1),
        "KLDLUWSKH": (0x05910A, 4, 1),
        "KLDMDSTPADP": (0x0533E3, 4, 1),
        "KLDMFKTLIM": (0x052AF8, 5, 1),
        "KLDMHKTLIM": (0x052B0E, 5, 1),
        "KLDML": (0x05D398, 6, 1),
        "KLDMWDK": (0x053FF9, 6, 1),
        "KLDMXRLU": (0x053DBE, 8, 1),
        "KLDNFHO": (0x05FB05, 4, 1),
        "KLDNLLDE": (0x05C7AC, 6, 1),
        "KLDNOFF": (0x05D3B2, 6, 1),
        "KLDNVSA[0]": (0x04EA17, 4, 1),
        "KLDNVSA[1]": (0x04EA20, 4, 1),
        "KLDPLLKMQ": (0x051D48, 10, 1),
        "KLDPSIWML": (0x0543FE, 4, 1),
        "KLDPSLSUB": (0x050808, 8, 1),
        "KLDPSLSVUB": (0x05082A, 8, 1),
        "KLDPSLWML": (0x054410, 4, 1),
        "KLDPULUFIQ": (0x051D68, 10, 1),
        "KLDPVDNMOT": (0x05B0B4, 6, 1),
        "KLDPVDPWGQ": (0x05A962, 15, 1),
        "KLDTAHFKST": (0x04F608, 12, 1),
        "KLDTANSKST": (0x04F621, 12, 1),
        "KLDTDWGS": (0x05AA7E, 6, 1),
        "KLDTEMSFAB": (0x0544DD, 4, 1),
        "KLDTETMST": (0x0544EB, 4, 1),
        "KLDTMFXTM": (0x057ED7, 8, 1),
        "KLDTPLDP": (0x052F74, 6, 1),
        "KLDTPREM1U": (0x054256, 4, 1),
        "KLDTPREM2U": (0x054268, 4, 1),
        "KLDTPREM3U": (0x05427A, 4, 1),
        "KLDTPRMNEG": (0x05428C, 4, 1),
        "KLDTPRQ": (0x05AA9A, 7, 1),
        "KLDTPRTMPQ": (0x05AAB8, 7, 1),
        "KLDTPXF": (0x052F8E, 6, 1),
        "KLDTWGSP": (0x05B0CA, 4, 1),
        "KLDTWGSS": (0x05AAD4, 6, 1),
        "KLDVRHDRF": (0x052242, 6, 1),
        "KLDWBHDY": (0x04E29A, 10, 1),
        "KLDWGSPUQ": (0x05B0DA, 5, 1),
        "KLDWNWFE": (0x051E6E, 3, 1),
        "KLDYCOR": (0x052BCE, 4, 1),
        "KLDZWLA_UC": (0x041BC9, 8, 1),
        "KLDZWLA_UM": (0x0414AD, 8, 1),
        "KLDZWOM_UC": (0x041BD1, 8, 1),
        "KLDZWOM_UM": (0x0414B5, 8, 1),
        "KLDZWTMHKS": (0x06140E, 12, 1),
        "KLETALA_UC": (0x041BE2, 8, 1),
        "KLETALA_UM": (0x0414C6, 8, 1),
        "KLETAMN": (0x05DDD2, 6, 1),
        "KLETAMNLL": (0x05DDEC, 6, 1),
        "KLETAVGMN": (0x05DD46, 16, 1),
        "KLETAZW_UC": (0x041BF3, 8, 1),
        "KLETAZW_UM": (0x0414D7, 8, 1),
        "KLFAFEO": (0x05CB2B, 2, 1),
        "KLFAKSP": (0x050E42, 5, 1),
        "KLFAKSP_UC": (0x041BFB, 8, 1),
        "KLFAKSP_UM": (0x0414DF, 8, 1),
        "KLFAKWQ": (0x05B0EA, 5, 1),
        "KLFDBKS": (0x052254, 5, 1),
        "KLFDRLASR": (0x05BC08, 6, 1),
        "KLFDYNPLS": (0x05B0FA, 8, 1),
        "KLFEXPSL": (0x050FCA, 6, 1),
        "KLFIFEO": (0x05CB30, 2, 1),
        "KLFKVNWNM": (0x051E8C, 5, 1),
        "KLFLAKH": (0x04E728, 8, 1),
        "KLFLBKKH": (0x04E742, 8, 1),
        "KLFMRMNWI": (0x05E22A, 8, 1),
        "KLFNSHO": (0x054A09, 4, 1),
        "KLFPDAEQ": (0x05B108, 3, 1),
        "KLFRAGMN": (0x0523AA, 7, 1),
        "KLFRAMIH": (0x05C94A, 6, 1),
        "KLFRAMIL": (0x05C956, 6, 1),
        "KLFRAMN": (0x0523B8, 8, 1),
        "KLFRKHP2ST": (0x05F15B, 4, 1),
        "KLFRKSTMST": (0x05F16B, 10, 1),
        "KLFRMULTOE": (0x052536, 4, 1),
        "KLFRTMKI": (0x05DB41, 4, 1),
        "KLFSTIMLPR": (0x059124, 8, 1),
        "KLFSTKTAGE": (0x059136, 4, 1),
        "KLFSTKTFHO": (0x059144, 4, 1),
        "KLFSTKTMST": (0x059151, 8, 1),
        "KLFSTKTTNS": (0x059174, 8, 1),
        "KLFTEAD": (0x06046A, 5, 1),
        "KLFTTANKST": (0x052268, 6, 1),
        "KLFTVLUEM1": (0x057EE8, 8, 1),
        "KLFWMBEA": (0x0513F8, 8, 1),
        "KLFWMBEF": (0x051412, 8, 1),
        "KLFWMBEK": (0x05142C, 8, 1),
        "KLFZDYNLR": (0x05271A, 4, 1),
        "KLFZDYNRL": (0x05272C, 4, 1),
        "KLFZLBTS": (0x059F68, 5, 1),
        "KLGDDMKR": (0x052280, 8, 1),
        "KLGPHDR": (0x05852C, 7, 1),
        "KLHDEV": (0x05F6FC, 10, 1),
        "KLHDEV_UM": (0x0414FC, 8, 1),
        "KLHDHSPANZ": (0x04EBCD, 6, 1),
        "KLHFEOV": (0x05CB35, 2, 1),
        "KLILFEMS": (0x05CB48, 6, 1),
        "KLIMFKGIB": (0x05CA4A, 2, 1),
        "KLIMFKIB": (0x05CA4E, 2, 1),
        "KLIMFKPB": (0x05CA52, 2, 1),
        "KLIMHKGIB": (0x05CDA6, 2, 1),
        "KLIMHKIB": (0x05CDAA, 2, 1),
        "KLIMHKPB": (0x05CDAE, 2, 1),
        "KLIMLSPRMT": (0x054299, 4, 1),
        "KLIMLSPRTA": (0x0542A7, 4, 1),
        "KLIMLVFZ": (0x0580C4, 6, 1),
        "KLIMSTEFV": (0x0606B0, 8, 1),
        "KLINDNDAE": (0x05AAF6, 10, 1),
        "KLINDNMT": (0x05A980, 8, 1),
        "KLINDRLS": (0x05A990, 6, 1),
        "KLISENT": (0x05B124, 10, 1),
        "KLISENTA": (0x05190C, 10, 1),
        "KLITHMS": (0x057EF5, 4, 1),
        "KLKDSBKS": (0x06037E, 4, 1),
        "KLKFPSS": (0x052296, 5, 1),
        "KLKIPLSUT": (0x0578F6, 11, 1),
        "KLKIWMA": (0x051446, 8, 1),
        "KLKIWMFK": (0x051460, 8, 1),
        "KLKIWMK": (0x05147A, 8, 1),
        "KLKSTAAINI": (0x05FB0E, 4, 1),
        "KLKSTAMN": (0x05FB18, 5, 1),
        "KLKSTAMX": (0x05FB23, 5, 1),
        "KLKTKVK": (0x057A0C, 11, 1),
        "KLLAKHFH": (0x059A1E, 4, 1),
        "KLLAMKORR": (0x052550, 8, 1),
        "KLLAMUK": (0x0607D3, 4, 1),
        "KLLFPRSG": (0x058462, 6, 1),
        "KLLFVGAA": (0x060C0E, 6, 1),
        "KLLUTS": (0x054828, 4, 1),
        "KLMISAFON1": (0x053FFF, 9, 1),
        "KLMISAFON2": (0x054008, 9, 1),
        "KLMISALULL[0]": (0x054011, 8, 1),
        "KLMISALULL[1]": (0x054019, 8, 1),
        "KLMLDSLKMX": (0x04E568, 5, 1),
        "KLMLDSLMX": (0x04E572, 5, 1),
        "KLMLDSODMX": (0x04E57C, 5, 1),
        "KLMLDSOFMX": (0x04E586, 5, 1),
        "KLMLSKHAGE": (0x04E5F4, 4, 1),
        "KLMRESLT": (0x05C7B7, 4, 1),
        "KLMRESTM": (0x05C7BF, 3, 1),
        "KLMRHO": (0x05C7CD, 10, 1),
        "KLMRHOFS": (0x05C7E2, 10, 1),
        "KLMRKFHO": (0x05DE4A, 3, 1),
        "KLMSABPNTQ": (0x05192C, 5, 1),
        "KLMSUDKFHO": (0x05E4E6, 4, 1),
        "KLMSUDKKH[0]": (0x05E4F7, 12, 1),
        "KLMSUDKKH[1]": (0x05E51D, 12, 1),
        "KLMSUDKKH[2]": (0x05E543, 12, 1),
        "KLMSUDKPED": (0x05E560, 3, 1),
        "KLMSUDKSH": (0x05E570, 4, 1),
        "KLMSUDKTM[0]": (0x05E585, 12, 1),
        "KLMSUDKTM[1]": (0x05E5AB, 12, 1),
        "KLMSUDKTM[2]": (0x05E5D1, 12, 1),
        "KLMXETKHLL": (0x052810, 8, 1),
        "KLMXETKHTL": (0x052820, 8, 1),
        "KLNDNWEMN": (0x04E538, 6, 1),
        "KLNEHDP": (0x04C5F6, 3, 2),
        "KLNFSKHM": (0x05E9F7, 8, 1),
        "KLNINDDAE": (0x05AB0A, 10, 1),
        "KLNLLKHAGE": (0x05EA0A, 4, 1),
        "KLNLLKHM": (0x05EA1B, 8, 1),
        "KLNLLV[0]": (0x05EA7A, 5, 1),
        "KLNLLV[1]": (0x05EA85, 5, 1),
        "KLNMTIND": (0x05A9AE, 8, 1),
        "KLNMXDO": (0x053207, 2, 1),
        "KLNOGAPT": (0x058955, 10, 1),
        "KLNPR1INTU": (0x0542B0, 4, 1),
        "KLNPR2INTU": (0x0542B8, 4, 1),
        "KLNSADI": (0x05487C, 2, 1),
        "KLNSADP": (0x05488E, 6, 1),
        "KLNSOMXHS": (0x05E915, 4, 1),
        "KLNSWLHDR": (0x0528A8, 5, 1),
        "KLNSWLKORR": (0x05256C, 5, 1),
        "KLNSWSTAMX": (0x0559CE, 4, 1),
        "KLNUPDSI": (0x05273C, 4, 1),
        "KLOBK": (0x05D3BE, 9, 1),
        "KLOBP": (0x05D3D0, 9, 1),
        "KLOFSLSUOK": (0x0527D2, 7, 1),
        "KLORAMIH": (0x05C962, 6, 1),
        "KLORAMIL": (0x05C96E, 6, 1),
        "KLORAMN": (0x0523C8, 8, 1),
        "KLPBR": (0x05F72A, 12, 1),
        "KLPDAEQ": (0x05B140, 3, 1),
        "KLPITURBI": (0x051952, 13, 1),
        "KLPLK": (0x05D3E2, 9, 1),
        "KLPRAIL": (0x0571FE, 3, 1),
        "KLPRHLSU": (0x058706, 4, 1),
        "KLPRMAX": (0x058475, 6, 1),
        "KLPRMAXTF": (0x052DE2, 3, 1),
        "KLPROSTHD": (0x04EADB, 6, 1),
        "KLPROSTHD2": (0x04EAEF, 6, 1),
        "KLPRSOLFAK": (0x058489, 6, 1),
        "KLPRSST": (0x058497, 6, 1),
        "KLPSOLNGRD": (0x05C1A2, 16, 1),
        "KLREDNMX": (0x05DD6B, 9, 1),
        "KLRKAKORR": (0x052588, 8, 1),
        "KLRKMXHDP": (0x052DF2, 4, 1),
        "KLRLSIND": (0x05A9CC, 6, 1),
        "KLRLSTEND": (0x054A0D, 8, 1),
        "KLRMT": (0x05D40D, 6, 1),
        "KLRPSLBLK": (0x054422, 4, 1),
        "KLRPSLTIG": (0x054430, 4, 1),
        "KLRSTHDR": (0x04EB03, 6, 1),
        "KLSDKSUA": (0x05C1C9, 6, 1),
        "KLSIMLKHKT": (0x04E60E, 8, 1),
        "KLSMLMIN": (0x04F634, 5, 1),
        "KLSQRFT": (0x051D8C, 12, 1),
        "KLSTKHP2": (0x05F749, 6, 1),
        "KLSWGSQ": (0x05B154, 6, 1),
        "KLTABPNT": (0x05197A, 6, 1),
        "KLTABTUM": (0x057F01, 6, 1),
        "KLTALUST": (0x054027, 4, 1),
        "KLTANSKQ": (0x05B16C, 11, 1),
        "KLTDAE": (0x05AB2C, 6, 1),
        "KLTDAUFTA": (0x052F9F, 4, 1),
        "KLTDAUXFTA": (0x052FAD, 4, 1),
        "KLTDDAE": (0x05AB46, 6, 1),
        "KLTDGRDPS": (0x04E2B8, 10, 1),
        "KLTDHPSTTA": (0x057F13, 4, 1),
        "KLTDWGSQ": (0x05B186, 6, 1),
        "KLTFLPR": (0x050C43, 8, 1),
        "KLTFLTANS": (0x050C55, 8, 1),
        "KLTFRGAD": (0x05A9E6, 6, 1),
        "KLTHMDTMS": (0x057F1D, 5, 1),
        "KLTIKRPR": (0x05F750, 12, 1),
        "KLTKAATOZ": (0x0588B8, 1, 1),
        "KLTKHMXHAG": (0x04E628, 4, 1),
        "KLTKKTA": (0x05891C, 1, 1),
        "KLTLAFAKR": (0x04F47A, 6, 1),
        "KLTLAFAMN": (0x04F485, 4, 1),
        "KLTLD1SDTA": (0x052FBD, 6, 1),
        "KLTLD2SDTA": (0x052FD1, 6, 1),
        "KLTLDUMSDK": (0x05C1F2, 16, 1),
        "KLTMF1PR": (0x0542CA, 4, 1),
        "KLTMF2PR": (0x0542D2, 4, 1),
        "KLTMOTDIFF": (0x056D71, 6, 1),
        "KLTMOTKQ": (0x05B19C, 9, 1),
        "KLTMTAMSV": (0x050FFA, 4, 1),
        "KLTMVST": (0x060C28, 6, 1),
        "KLTNMXPR[0]": (0x05E8DC, 9, 1),
        "KLTNMXPR[1]": (0x05E8E5, 9, 1),
        "KLTNMXPR[2]": (0x05E8EE, 9, 1),
        "KLTNMXPR[3]": (0x05E8F7, 9, 1),
        "KLTNWEDSTE": (0x04E545, 6, 1),
        "KLTNWIFE": (0x051E7E, 5, 1),
        "KLTOICRSH": (0x058D1C, 4, 1),
        "KLTOSPM_N": (0x05105E, 7, 1),
        "KLTOSPM_TU": (0x05106B, 5, 1),
        "KLTPLHKAB": (0x05CD16, 4, 1),
        "KLTPLSOL": (0x05B1B2, 5, 1),
        "KLTRQINRS": (0x04EA2E, 4, 1),
        "KLTRQOFS": (0x04EA40, 4, 1),
        "KLTSFPABTA": (0x052FE5, 6, 1),
        "KLTSTCONMV": (0x04C64A, 6, 1),
        "KLTSWITCH": (0x051074, 3, 1),
        "KLTTKBKS": (0x0522A6, 5, 1),
        "KLTTOSPM1": (0x05107C, 3, 1),
        "KLTTOSPM2": (0x051086, 3, 1),
        "KLTUMTFUEL": (0x050C66, 8, 1),
        "KLTVDTPR": (0x05AB5A, 6, 1),
        "KLTVGWWPED": (0x04E4C1, 6, 1),
        "KLTVRSTHDR": (0x04EB11, 6, 1),
        "KLTVTSV": (0x05F768, 12, 1),
        "KLTWEHK2K1": (0x04E2CC, 12, 1),
        "KLTWSKWTMS": (0x04E68F, 6, 1),
        "KLTZMSST": (0x04EB63, 6, 1),
        "KLUBLEMX": (0x0522B1, 4, 1),
        "KLUBSTBKS": (0x0522C0, 5, 1),
        "KLVANF": (0x05C7F1, 4, 1),
        "KLVDKPMQ": (0x05AB6E, 6, 1),
        "KLVZATSMSV": (0x05E098, 5, 1),
        "KLVZMSVDCL": (0x05E16A, 4, 1),
        "KLVZMSVT6": (0x05E175, 6, 1),
        "KLVZMSVUB": (0x05E188, 5, 1),
        "KLWBHP2S1": (0x04E2DF, 6, 1),
        "KLWEHP2K1": (0x04E2EC, 6, 1),
        "KLWESABR": (0x04E300, 6, 1),
        "KLWESHXK1": (0x04E30D, 6, 1),
        "KLWFWHK2XS": (0x04E31A, 6, 1),
        "KLWFWHXXS": (0x04E327, 6, 1),
        "KLWFWHXXSO": (0x04E334, 6, 1),
        "KLWGMX": (0x04E4D6, 6, 1),
        "KLWLAFWL": (0x04F489, 6, 1),
        "KLWLLBKHKS": (0x0559E0, 6, 1),
        "KLWMKKHFSO": (0x051482, 10, 1),
        "KLWMKKHHSO": (0x05148C, 10, 1),
        "KLWMKKHVSO": (0x051496, 10, 1),
        "KLWMSABST[0]": (0x05E5F4, 4, 1),
        "KLWMSABST[1]": (0x05E602, 4, 1),
        "KLWNSLBK": (0x054A22, 5, 1),
        "KLWNWSLRE": (0x060D4C, 6, 1),
        "KLWSATAVS": (0x04E6AA, 6, 1),
        "KLWSATWVSO": (0x04E6C4, 6, 1),
        "KLWSTADAP": (0x05FB3A, 5, 1),
        "KLWTDY": (0x04E343, 8, 1),
        "KLWWLFHO": (0x054A2C, 8, 1),
        "KLWWLLBK": (0x054A40, 5, 1),
        "KLZANSFHO": (0x0559EF, 8, 1),
        "KLZGAPS0": (0x060DA2, 4, 1),
        "KLZGAPS1": (0x060DAA, 4, 1),
        "KLZGAPS2": (0x060DB2, 4, 1),
        "KLZGAPS3": (0x060DBA, 4, 1),
        "KLZGLMN": (0x060DCC, 4, 1),
        "KLZKNSADI": (0x0548A8, 6, 1),
        "KLZLBTS": (0x059F87, 4, 1),
        "POABW": (0x052417, 1, 1),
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


def find_cd_block_in_binary(data: bytes, profile: DAMOSProfile) -> int | None:
    """
    Find the CD diagnostic code block in a binary by fingerprinting.

    The CD codes form a contiguous run of single bytes (0x00/0x01) in the
    calibration area. On stock firmware, most are 0x01 (diagnostics enabled).
    The block is typically 60-100 bytes with a healthy mix of both values.

    Returns the start address of the CD block, or None if not found.
    """
    block = profile.cd_block_range()
    if not block:
        return None

    block_len = block[1] - block[0]

    # Scan for candidate regions in cal area
    # Look for runs of 0/1 bytes with good mix (not all-zero padding)
    best_addr = None
    best_score = 0

    i = 0x040000
    while i < min(len(data) - block_len, 0x065000):
        # Quick check: is this byte 0 or 1?
        if data[i] not in (0, 1):
            i += 1
            continue

        # Count run from here
        j = i
        while j < min(len(data), i + 2000) and data[j] in (0, 1):
            j += 1
        run_len = j - i

        if run_len < block_len:
            i = j + 1
            continue

        # This run is large enough to contain the CD block
        # Slide a window of block_len across the run, scoring each position
        for offset in range(0, run_len - block_len + 1, 1):
            window = data[i + offset:i + offset + block_len]
            ones = sum(window)
            zeros = block_len - ones

            # Stock firmware has most CD codes ON (enabled)
            # Score: prefer windows with 30-70 codes enabled
            if ones < 10:
                continue

            score = min(ones, zeros) * 10 + ones
            if score > best_score:
                best_addr = i + offset
                best_score = score

        i = j + 1

    return best_addr


def map_cd_names_to_binary(data: bytes, profile: DAMOSProfile) -> dict[str, int]:
    """
    Map CD diagnostic code names to addresses in any MED17 binary.

    Uses the DAMOS profile's CD block structure as a template and
    finds the equivalent region in the target binary.

    Returns dict of {CD_name: address_in_binary}.
    """
    block_addr = find_cd_block_in_binary(data, profile)
    if block_addr is None:
        return {}

    # The CD codes are at fixed offsets within the block
    block = profile.cd_block_range()
    if not block:
        return {}

    ref_start = block[0]
    result = {}

    for name, ref_addr in profile.cd_codes.items():
        # Only map codes within the main contiguous block
        if ref_start <= ref_addr < block[1]:
            offset = ref_addr - ref_start
            binary_addr = block_addr + offset
            if binary_addr < len(data):
                result[name] = binary_addr

    return result


# =============================================================================
# EDC17 diesel CD/CW offset tables
# Source: Bosch EDC17C46 Funktionsrahmen (03L EA189) — relative offsets within
#         the contiguous CD/CW block found by signature in the calibration area.
#
# These offsets are RELATIVE to the block start, not absolute addresses.
# The block start is found at runtime by find_dtc_blocks() / _find_cd_block().
#
# Confirmed against: 03L906022 (EDC17C46), cross-checked pcmhacking.net TDI threads.
# =============================================================================

# EDC17 CD code relative offsets within the DFC block
# Ordering matches Bosch FR sequential layout for EDC17C46/C54/C64
EDC17_CD_OFFSETS: dict[str, int] = {
    # --- EGR (high-pressure, shared with MED17 names) ---
    "CDAGR":    0x00,   # EGR main diagnostic
    "CDAGRE":   0x01,   # EGR electric valve
    "CDAGRS":   0x02,   # EGR actuator/stuck
    "CDAGRV":   0x03,   # EGR valve position
    "CDAGRL":   0x04,   # EGR leak detection
    # --- EGR low-pressure (EA288 twin-EGR) ---
    "CDAGRD":   0x05,   # EGR diesel-specific path
    "CDAGRLP":  0x06,   # LP-EGR (EA288 04L only)
    # --- DPF ---
    "CDRZF":    0x0A,   # DPF master
    "CDRZFD":   0x0B,   # DPF diff-pressure sensor
    "CDRZFRE":  0x0C,   # DPF regen diagnostic
    "CDRZFTS":  0x0D,   # DPF temp sensor
    # --- NOx / SCR ---
    "CDNOX":    0x10,   # Upstream NOx sensor
    "CDNOXH":   0x11,   # NOx sensor heater
    "CDSCR":    0x14,   # SCR master
    "CDSCRDS":  0x15,   # SCR dosing
    "CDSCRNOX": 0x16,   # SCR NOx sensor (downstream)
    "CDSCRNS":  0x17,   # AdBlue level sensor
    "CDSCRTQ":  0x18,   # Urea quality
}

# EDC17 CW relative offsets — appended immediately after the CD block
# The CW region follows the CD block contiguously in EDC17 calibration
EDC17_CW_OFFSETS: dict[str, int] = {
    # --- EGR ---
    "CWAGR":    0x00,
    "CWAGREO":  0x01,
    "CWAGRD":   0x02,
    "CWAGRLP":  0x03,
    # --- DPF ---
    "CWRZF":    0x08,
    "CWRZFRE":  0x09,
    "CWRZFDS":  0x0A,
    # --- SCR ---
    "CWSCR":    0x10,
    "CWSCRDS":  0x11,
    "CWSCRNOX": 0x12,
}

# Structural offset: where the EDC17 CW region starts relative to CD block start
# CW codes follow immediately after the last CD code entry (offset 0x18 + 1 = 0x19).
# On real 03L/04L firmware this is a single contiguous 0x00/0x01 block ~150 bytes.
EDC17_CW_REGION_OFFSET = 0x19
