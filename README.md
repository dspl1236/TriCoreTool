<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img alt="TriCoreTool" src="assets/logo-light.svg" width="520">
  </picture>
</h1>

**Bosch MED17 / ME17 / EDC17 TriCore ECU swiss army knife.**

📖 **New here? Start with the [User Guide](docs/user-guide.md)**: installing, every screen of the desktop app, common jobs, checksums and the command line.

[![CI](https://github.com/dspl1236/TriCoreTool/actions/workflows/ci.yml/badge.svg)](https://github.com/dspl1236/TriCoreTool/actions)
[![Download](https://img.shields.io/badge/Download-Windows%20EXE-blue)](https://github.com/dspl1236/TriCoreTool/releases/latest)

Open-source toolkit for reverse engineering, patching, and standalone ECU conversion of Bosch TriCore-based engine control units. Handles raw BIN/MPC dumps, VW FlashDaten SGO containers, and **encrypted FRF dealer flash files** (AES-128-CBC + LZSS decryption). Built around 530 named Bosch Funktionsrahmen parameters and real binary analysis across 4 engine families.

## Supported Platforms

| Format | Status | Engine Families |
|--------|--------|----------------|
| Raw .bin / .MPC (bench dump) | ✓ Full | Any MED17/ME17 TriCore |
| SGO (FlashDaten archive) | ✓ Full | 06J (EA888 2.0T), 07K (2.5L 5-cyl), 8J0 (TT), 1K0 (Golf) |
| FRF (encrypted dealer flash) | ✓ Full | 8S0 (TTRS/RS3 MED17.1.62) — AES+LZSS decrypted |

## Download

**Windows:** Download `TriCoreTool.exe` (desktop app) and, for the command line, `TriCoreTool-cli.exe` from the [latest release](https://github.com/dspl1236/TriCoreTool/releases/latest).

**From source:**
```bash
git clone https://github.com/dspl1236/TriCoreTool.git
cd TriCoreTool
pip install PyQt5 pycryptodome
python -m tricoretool           # GUI
python -m tricoretool --help    # CLI
```

## What It Does

### Patches (9 — modify files, output flashable binary)

| # | Patch | Command | What It Does |
|---|-------|---------|--------------|
| 1 | DTC ALL_OFF | `dtc --preset ALL_OFF` | Zero every switch in the per-fault DFC tables |
| 2 | DTC SWAP_KIT | `dtc --preset SWAP_KIT` | ALL_OFF + category enable blocks — for engine/chassis swaps |
| 3 | DTC EMISSIONS_OFF | `dtc --preset EMISSIONS_OFF` | Disable the cat/O2/EGR/SAI/EVAP/exhaust-temp monitors only (only switches whose address is certain in the file — see the [User Guide](docs/user-guide.md#the-cd-block-which-switches-can-be-changed)) |
| 4 | Speed Limiter | `cal --speed 280` | Set VMAX via context fingerprint (any km/h) |
| 5 | Rev Limiter | `cal --rev 7500` | Set rev limit via context fingerprint (any RPM) |
| 6 | Torque Request | `cal --torque 420` | Set the WOT column of the MDFUE torque request map and its MoF shadow copy |
| 7 | Boost Target | `cal --boost 2800` | Scale boost request map (KF_LDRSOLL) to a new peak |
| 8 | Profile patch sets | `patch FILE --list` | Named sets for confirmed SW versions (e.g. `VMAX_275`) |
| 9 | Checksum Fix | `checksum --fix` | Repair CRC32 + RSA checksums for OBD flash (built in; see [checksum correction](docs/user-guide.md#checksum-correction)) |

### Standalone ECU Presets (8 — factory-to-standalone conversion)

| # | Preset | What It Does |
|---|--------|-------------|
| 1 | VVT Disable | Zero 17 cam maps + disable CW/CD — for fixed cam gears |
| 2 | Torque Unlimit | Raise KFMIOP/MIRL + safety copy sync — for power builds |
| 3 | Boost Unlimit | Raise boost request + 4 limit maps — for big turbo |
| 4 | Emissions Race | Disable 27 diagnostic codes — for decat race builds |
| 5 | Speed Remove | Set limiter to 655 km/h — effectively unlimited |
| 6 | Oil Pressure High | Force AOUV high pressure — for turbo bearing protection |
| 7 | Lambda WOT | Configure WOT enrichment target — fuel safety |
| 8 | Knock Sensitivity | Adjust KFKE0-3 thresholds — for E85/race fuel |

### Scans (13 — read-only detection)

| # | Scan | Command | Detection Rate |
|---|------|---------|----------------|
| 10 | Speed limiter | `scan` | 100% across 06J/07K/8J0/1K0 |
| 11 | Rev limiter | `scan` | 100% — doubled value fingerprint |
| 12 | Torque request | `scan` | 100% — stride-16 WOT column |
| 13 | Boost targets | `scan` | 100% — 5×8 mbar maps |
| 14 | Ignition maps | `scan` | 100% — 12×16=384B KFZW/KFZWOP |
| 15 | VVT maps | `scan` | 100% — 12×12=288B KFNW family |
| 16 | Lambda tables | `scan` | 100% — enrichment maps |
| 17 | AOUV oil pressure | `scan` | 100% — universal fingerprint |
| 18 | DTC blocks | `scan` | 100% — DFC switch arrays |
| 19 | Rail pressure | `scan` | Experimental — 0% on EA888 |
| 20 | ECU identify | `identify` | Auto-detect variant + VAG/Bosch PNs |
| 21 | FRF decrypt | `frf-extract` | Full AES-128-CBC + LZSS pipeline |
| 22 | SGO extract | `sgo-extract` | FlashDaten archive extraction |

### Bosch Funktionsrahmen Database (530 parameters)

The FR database is TriCoreTool's core knowledge — 530 named Bosch parameters extracted from 21,000 pages of MED17/ME17 engineering documentation:

| Category | Count | Examples |
|----------|-------|---------|
| KF (2D maps) | 286 | KFZWOP (ignition), KFLDRAPP (boost), KFMIOP (torque) |
| KL (1D curves) | 103 | KLSOL (lambda), KLPSKR (rail pressure) |
| CW (codewords) | 75 | CWPSLDE (boost plausibility), CWNWEVDA (VVT enable) |
| CD (diagnostics) | 57 | CDKAT (catalyst), CDAGR (EGR), CDSAI (secondary air) |
| FW (scalars) | 9 | POELNMOT (oil pressure RPM threshold) |
| **Confirmed dimensions** | **197** | Exact rows×cols from Bosch Stützstellen |

### FRF Decryption

TriCoreTool fully decrypts VW/Audi dealer FRF firmware files:

```
FRF → XOR(frf.key) → ZIP → ODX(XML) → AES-128-CBC → LZSS → binary
```

Covers Simos18 / MED17.1.62 / MED17.5 ECUs. Key and algorithm from [bri3d/VW_Flash](https://github.com/bri3d/VW_Flash).

## Quick Start

```bash
# Identify a binary (BIN, MPC, or SGO)
python -m tricoretool identify firmware.sgo

# Extract SGO to raw BIN (most commands also accept .sgo/.frf directly)
python -m tricoretool sgo-extract firmware.sgo
python -m tricoretool sgo-extract FlashDaten_folder/ --identify   # batch mode

# Scan for speed/rev/torque limiters + DTC blocks
python -m tricoretool scan firmware.bin

# Calibration patches — Stage 1 tune in one command
python -m tricoretool cal firmware.bin --speed 280 --rev 7500 --torque 420 \
    --boost 2800 --fix-checksums -o patched.bin

# DTC swap kit (disable all diagnostics for engine swap)
python -m tricoretool dtc firmware.bin --preset SWAP_KIT --fix-checksums -o patched.bin

# Verify/fix checksums (required for OBD flash)
python -m tricoretool checksum dump.MPC --fix -o corrected.bin

# Swap profile — see what's needed for a specific swap
python -m tricoretool swap --profile B6_TSI_TO_B7_25L
python -m tricoretool swap --apply B6_TSI_TO_B7_25L firmware.bin -o swap_ready.bin

# Decrypt FRF files (VW dealer flash containers)
python -m tricoretool frf-extract firmware.frf -o output_dir/
python -m tricoretool frf-extract FlashDaten_8S0/ -o ttrs_extracted/   # batch mode

# Diff two binaries
python -m tricoretool diff stock.MPC tuned.MPC
```

## Supported ECU Variants

| Variant | Processor | Applications | Files Tested |
|---------|-----------|-------------|--------------|
| MED17.5 | TC1766 | EA888 2.0TSI CCTA (Passat/CC/Golf/Tiguan) | 82 |
| ME17.5.6 | TC1766/TC1796 | EA390 2.5L 5-cyl CBTA/CBUA (Passat/Jetta/Rabbit/Beetle) | 75 |
| MED17.1 | TC1797 | Audi TT/A3 2.0TFSI, Golf GTI | 5 |
| MED17.1.62 | TC1797 | RS3 8V / TT-RS 8S 2.5 TFSI DAZA/DNWA 400HP | 13 (FRF) |
| 8J0907115 | TC1766/TC1797 | Audi TT/TT-S variants | 8 |

## Swap Profiles

Built-in guided recipes for common engine/chassis swaps:

| Profile | Description |
|---------|-------------|
| `B6_TSI_TO_B7_25L` | B6 Passat 2.0TSI → B7 2.5L engine swap |
| `CCTA_CAT_DELETE` | Cat/O2 delete for Stage 2+ tunes |
| `07K_AUTO_TO_MANUAL` | 07K auto → manual transmission conversion |

## Detection Rates (168 TriCore firmware files)

| Family | Files | Speed | Rev | Torque | Boost |
|--------|-------|-------|-----|--------|-------|
| 06J906026 (CCTA 2.0TSI) | 82 | 82/82 | 82/82 | 82/82 | 82/82 |
| 07K906055 (2.5L 5-cyl) | 75 | 75/75 | 75/75 | 75/75 | 75/75 |
| 1K0907115 (GTI/R32/A3) | 5 | 5/5 | 5/5 | 5/5 | 5/5 |
| 8J0907115 (Audi TT) | 6 | 6/6 | 6/6 | 6/6 | 6/6 |
| **Total** | **168** | **168 (100%)** | **168 (100%)** | **168 (100%)** | **168 (100%)** |

*23 additional MED9.1 (MPC5xx) files are identified but not patchable by TriCoreTool.*

## Checksum Correction

Built in, ported from [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) (MIT); a clone of that tool next to TriCoreTool is used instead if present. CRC32 + RSA two-pass correction. Required for OBD flash; bench flash (KTag/Kess) bypasses verification.

## Building Windows EXE

```bash
git clone https://github.com/dspl1236/TriCoreTool.git
cd TriCoreTool
pip install -r requirements.txt
build_exe.bat
# Output: dist/TriCoreTool.exe
```

## Credits

- [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) — CRC32/RSA checksum correction (MIT)
- LamboTool (same author) — clean-room BCB Type1 decoder/encoder and SGO container parser (MIT); container layout via [MESevenTool](https://github.com/dspl1236/MESevenTool) and [lsdlsd88/TCU-FRF-SGO-UNPACKER](https://github.com/lsdlsd88/TCU-FRF-SGO-UNPACKER) (MIT)
- [bri3d/VW_Flash](https://github.com/bri3d/VW_Flash) — FRF decryption key, AES key, LZSS reference (BSD-2-Clause)
- [magical/nlzss](https://github.com/magical/nlzss) — LZSS algorithm (MIT)
- [NefMoto](http://nefariousmotorsports.com/) — Community research, checksum algorithms
- [TunerPro XDF community](https://tunerpro.net/downloadBinDefs.htm#VW) — Map definitions

## License

MIT — see [LICENSE](LICENSE). Bundled third-party code and data, and their licences, are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
