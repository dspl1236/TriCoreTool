# TriCoreTool

**Bosch MED17 / ME17 / EDC17 TriCore ECU swiss army knife.**

[![CI](https://github.com/dspl1236/TriCoreTool/actions/workflows/ci.yml/badge.svg)](https://github.com/dspl1236/TriCoreTool/actions)
[![Download](https://img.shields.io/badge/Download-Windows%20EXE-blue)](https://github.com/dspl1236/TriCoreTool/releases/latest)

Open-source toolkit for reverse engineering, patching, and checksum correction of Bosch TriCore-based engine control units. Handles raw BIN/MPC dumps and VW FlashDaten SGO containers natively. Built from real binary analysis of owner-vehicle bench reads and batch analysis of 48+ firmware versions from VW dealer FlashDaten.

## Download

**Windows:** Download the latest `TriCoreTool.exe` from [**Releases**](https://github.com/dspl1236/TriCoreTool/releases/latest).

**From source:**
```bash
git clone https://github.com/dspl1236/TriCoreTool.git
cd TriCoreTool
pip install PyQt5
python -m tricoretool           # GUI
python -m tricoretool --help    # CLI
```

## Working Patches (End-to-End Verified)

Every patch loads a real file, applies the modification, fixes checksums, and outputs a flashable binary.

| Patch | Description | Verified On |
|-------|-------------|-------------|
| **DTC Swap Kit** | Disable all diagnostic trouble codes for engine swaps | MED17.5, ME17.5.6, MED17.1, MED17.1.62 |
| **DTC All Off** | Disable every DTC in the primary DFC table | MED17.5, ME17.5.6, MED17.1, MED17.1.62 |
| **DTC Emissions Off** | Disable category-level DTC enable blocks only | ME17.5.6 (13 enable blocks) |
| **Speed Limiter** | Set VMAX to any value (context-fingerprint targeted) | MED17.5, ME17.5.6, MED17.1, MED17.1.62 |
| **Checksum Fix** | CRC32 + RSA correction for OBD flash | All variants, all files |

## Quick Start

```bash
# Identify a binary (BIN, MPC, or SGO)
tricoretool identify firmware.sgo

# Extract SGO to raw BIN
tricoretool sgo-extract firmware.sgo

# Scan for speed/rev limiters + DTC blocks + boost maps
tricoretool scan firmware.bin

# DTC swap kit (disable all diagnostics for engine swap)
tricoretool dtc firmware.bin --preset SWAP_KIT --fix-checksums -o swap_ready.bin

# Speed limiter patch
tricoretool patch dump.MPC VMAX_275 --fix-checksums -o patched.bin

# Engine swap profile
tricoretool swap --list
tricoretool swap --apply B6_TSI_TO_B7_25L firmware.bin -o swap_ready.bin

# Verify/fix checksums
tricoretool checksum dump.MPC --fix -o corrected.bin
```

## Scanner Coverage (48 firmware files)

| Map | Detection Method | Rate | Unique Addresses |
|-----|-----------------|------|-----------------|
| Speed limiter | Context fingerprint (3 tails) | 96% (46/48) | 30 |
| Rev limiter | Doubled-value + context pattern | 100% (48/48) | ~25 |
| Torque limiter | 17-point stride-16 table | 100% (48/48) | 27 |
| DTC blocks | Contiguous 0/1 enable arrays | 100% (48/48) | varies |
| Boost targets | uint16 array 900-3200 mbar | 85% (41/48) | ~30 |

### Speed Limiter Context Fingerprints

| Context Tail | Variants | Markets |
|---|---|---|
| `06 00 06 00 B8 0B` | MED17.5 CCTA, ME17.5.6 07K | 190-275 km/h |
| `00 00 00 00 C1 07` | ME17.5.6 07K | 250 km/h |
| `05 00 80 0C 60 0E` | MED17.1.62 TT-RS/RS3 | 200-254 km/h |

## Confirmed ECU Profiles

| VAG PN | Variant | Engine | Applications |
|--------|---------|--------|-------------|
| 06J906026xx | MED17.5 | 2.0TSI CCTA (EA888) | Passat B6/CC, Golf/GTI, A3/TT |
| 07K906055xx | ME17.5.6 | 2.5L CBTA (EA390) | Passat B7, Jetta, Golf, Rabbit |
| 8J0907115AJ | MED17.1 | 2.5 TFSI | TT-RS MK2, RS3 8P |
| 1K0907115xx | MED17.5 | Various | Audi A3, TT |
| 07K907309x | MED17.1.62 | 2.5 TFSI DAZA/DNWA (EA855 EVO) | TT-RS MK3, RS3 8V, RSQ3 F3 |

### FlashDaten Scan Results

| Family | Files | Speed | Rev | DTCs | Boost Map |
|--------|-------|-------|-----|------|-----------|
| 06J906026 (CCTA 2.0TSI) | 19 | 190-275 km/h | 5734-7196 RPM | 759-2,830 | 60-129 pts |
| 07K906055 (2.5L 5-cyl) | 15 | 201-250 km/h | 5911-7196 RPM | 1,250-2,202 | 40-196 pts |
| 8J0907115 (TT/TT-S/TT-RS) | 8 | 202-300 km/h | 6400-6480 RPM | 713-2,943 | 107-483 pts |
| 1K0907115 (Audi A3/TT) | 2 | 165-250 km/h | 5988-6064 RPM | 713-766 | 126 pts |
| 07K907309 (TT-RS/RS3 MK3) | 1 | 200 km/h | — | 12,484 | — |

## Swap Profiles

Pre-built engine swap recipes with step-by-step patching:

| Profile | Swap | Difficulty | Patches |
|---------|------|-----------|---------|
| `B6_TSI_TO_B7_25L` | B6 Passat 2.0TSI → B7 2.5L engine | Complex | IMMO, VIN, DTC, CS |
| `CCTA_CAT_DELETE` | Cat/O2 delete for Stage 2+ | Simple | DTC, CS |
| `07K_AUTO_TO_MANUAL` | 07K auto → manual conversion | Moderate | IMMO, DTC, CS |

```bash
tricoretool swap --list
tricoretool swap --profile B6_TSI_TO_B7_25L
```

## SGO Container Support

Natively reads VW FlashDaten SGO files. Auto XOR key cracking, BCB Type1 decompression (literal, RLE, LZ77, end+checksum). Batch extraction: 32/32 files (100%).

## Checksum Correction

Powered by [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) (MIT). CRC32 (RIPEMD-160 + RSA + GF(2) matrix) + ADD32/ADD16 arithmetic correction.

## Credits

- [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) — CRC32/RSA checksum correction (MIT)
- [prj/unpacksgo](https://github.com/prj/unpacksgo) — BCB Type1 decompression reference (AGPL-3.0)
- [bri3d/VW_Flash](https://github.com/bri3d/VW_Flash) — FRF decryption, ODX parsing
- [NefMoto](http://nefariousmotorsports.com/) — Community research, SGO format documentation
- [TunerPro XDF community](https://tunerpro.net/downloadBinDefs.htm#VW) — Map definitions
