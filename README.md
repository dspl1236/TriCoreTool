# TriCoreTool

**Bosch MED17 / ME17 / EDC17 TriCore ECU swiss army knife.**

[![CI](https://github.com/dspl1236/TriCoreTool/actions/workflows/ci.yml/badge.svg)](https://github.com/dspl1236/TriCoreTool/actions)
[![Download](https://img.shields.io/badge/Download-Windows%20EXE-blue)](https://github.com/dspl1236/TriCoreTool/releases/latest)

Open-source toolkit for reverse engineering, patching, and checksum correction of Bosch TriCore-based engine control units. Handles raw BIN/MPC dumps and VW FlashDaten SGO containers natively. Built around real binary analysis of 191 firmware versions across 6 ECU variants.

## Download

**Windows:** Download `TriCoreTool.exe` from the [latest release](https://github.com/dspl1236/TriCoreTool/releases/latest).

**From source:**
```bash
git clone https://github.com/dspl1236/TriCoreTool.git
cd TriCoreTool
pip install PyQt5
python -m tricoretool           # GUI
python -m tricoretool --help    # CLI
```

## What It Does

### Patches (9 — modify files, output flashable binary)

| # | Patch | Command | What It Does |
|---|-------|---------|--------------|
| 1 | DTC ALL_OFF | `dtc --preset ALL_OFF` | Zero all DTC enable flags |
| 2 | DTC SWAP_KIT | `dtc --preset SWAP_KIT` | Disable all DTCs for engine/chassis swaps |
| 3 | DTC EMISSIONS_OFF | `dtc --preset EMISSIONS_OFF` | Disable category-level DTC switches only |
| 4 | DTC ENABLE_OFF | `dtc --preset ENABLE_OFF` | Disable enable blocks only |
| 5 | Speed Limiter | `patch VMAX_280` | Set VMAX via context fingerprint (any km/h) |
| 6 | Rev Limiter | `patch REV_7500` | Set rev limit via context fingerprint (any RPM) |
| 7 | Torque Request | `patch TRQ_420` | Set WOT torque limit — MDFUE map (Stage 1 tune) |
| 8 | Boost Target | `patch BOOST_2800` | Scale boost request map (KF_LDRSOLL) |
| 9 | Checksum Fix | `checksum --fix` | Repair CRC32 + RSA checksums for OBD flash |

### Scans (6 — read-only detection)

| # | Scan | Command | Detection Rate |
|---|------|---------|----------------|
| 10 | Speed limiter | `scan` | 98/104 (94%) — 3 context fingerprints |
| 11 | Rev limiter | `scan` | 104/104 (100%) — 2 context patterns |
| 12 | Torque request | `scan` | 104/104 (100%) — quality-filtered |
| 13 | Boost targets | `scan` | 98/104 (94%) |
| 14 | DTC blocks | `dtc --show-switches` | 104/104 (100%) |
| 15 | ECU identify | `identify` | Auto-detect variant + VAG/Bosch PNs |

### Tools (3)

| # | Tool | Command | Description |
|---|------|---------|-------------|
| 12 | SGO extract | `sgo-extract` | Decrypt VW FlashDaten SGO containers (104/104) |
| 13 | FRF extract | `frf-extract` | Decrypt VW dealer FRF flash containers (38/38) |
| 14 | Swap profiles | `swap --list` | Guided engine swap recipes |

## Quick Start

```bash
# Identify a binary (BIN, MPC, or SGO)
tricoretool identify firmware.sgo

# Extract SGO to raw BIN
tricoretool sgo-extract firmware.sgo
tricoretool sgo-extract FlashDaten_folder/ --identify   # batch mode

# Scan for speed/rev/torque limiters + DTC blocks
tricoretool scan firmware.bin

# Calibration patches — Stage 1 tune in one command
tricoretool cal firmware.bin --speed 280 --rev 7500 --torque 420 \
    --boost 2800 --fix-checksums -o patched.bin

# DTC swap kit (disable all diagnostics for engine swap)
tricoretool dtc firmware.bin --preset SWAP_KIT --fix-checksums -o patched.bin

# Verify/fix checksums (required for OBD flash)
tricoretool checksum dump.MPC --fix -o corrected.bin

# Swap profile — see what's needed for a specific swap
tricoretool swap --profile B6_TSI_TO_B7_25L
tricoretool swap --apply B6_TSI_TO_B7_25L firmware.bin -o swap_ready.bin

# Decrypt FRF files (VW dealer flash containers)
tricoretool frf-extract firmware.frf -o output_dir/
tricoretool frf-extract FlashDaten_8S0/ -o ttrs_extracted/   # batch mode

# Diff two binaries
tricoretool diff stock.MPC tuned.MPC
```

## Supported ECU Variants

| Variant | Processor | Applications | Files Tested |
|---------|-----------|-------------|--------------|
| MED17.5 | TC1766 | EA888 2.0TSI CCTA (Passat/CC/Golf/Tiguan) | 82 |
| ME17.5.6 | TC1766/TC1796 | EA390 2.5L 5-cyl CBTA/CBUA (Passat/Jetta/Rabbit/Beetle) | 75 |
| MED17.1 | TC1797 | Audi TT/A3 2.0TFSI/3.2 VR6, Golf GTI/R32 | 26 |
| MED17.1.62 | TC1797 | RS3 8V / TT-RS 8S 2.5 TFSI DAZA/DNWA 400HP | 13 (FRF) |
| 8J0907115 | TC1766/TC1797 | Audi TT/TT-S variants | 8 |

## Swap Profiles

Built-in guided recipes for common engine/chassis swaps:

| Profile | Description |
|---------|-------------|
| `B6_TSI_TO_B7_25L` | B6 Passat 2.0TSI → B7 2.5L engine swap |
| `CCTA_CAT_DELETE` | Cat/O2 delete for Stage 2+ tunes |
| `07K_AUTO_TO_MANUAL` | 07K auto → manual transmission conversion |

## Detection Rates (191 firmware files)

| Family | Files | Speed | Rev | Torque | Boost |
|--------|-------|-------|-----|--------|-------|
| 06J906026 (CCTA 2.0TSI) | 82 | 82/82 | 82/82 | 82/82 | 82/82 |
| 07K906055 (2.5L 5-cyl) | 75 | 75/75 | 75/75 | 75/75 | 75/75 |
| 1K0907115 (GTI/R32/A3) | 26 | 8/26 | 26/26 | 26/26 | 8/26 |
| 8J0907115 (Audi TT) | 8 | 3/8 | 8/8 | 8/8 | 3/8 |
| **Total** | **191** | **168 (88%)** | **191 (100%)** | **191 (100%)** | **168 (88%)** |

*Speed/boost gaps are in older 2MB TC1797 files (MED17.1) — different code generation.*

## Checksum Correction

Powered by [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) (MIT). CRC32 + RSA two-pass correction. Required for OBD flash; bench flash (KTag/Kess) bypasses verification.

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
- [prj/unpacksgo](https://github.com/prj/unpacksgo) — BCB Type1 decompression reference (AGPL-3.0)
- [bri3d/VW_Flash](https://github.com/bri3d/VW_Flash) — FRF decryption key
- [NefMoto](http://nefariousmotorsports.com/) — Community research, checksum algorithms
- [TunerPro XDF community](https://tunerpro.net/downloadBinDefs.htm#VW) — Map definitions
