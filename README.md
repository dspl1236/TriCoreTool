# TriCoreTool

**Bosch MED17 / ME17 / EDC17 TriCore ECU swiss army knife.**

[![CI](https://github.com/dspl1236/TriCoreTool/actions/workflows/ci.yml/badge.svg)](https://github.com/dspl1236/TriCoreTool/actions)

Open-source toolkit for reverse engineering, patching, and checksum correction of Bosch TriCore-based engine control units. Handles raw BIN/MPC dumps and VW FlashDaten SGO containers natively. Built around real binary analysis of owner-vehicle KTag bench reads and batch analysis of 80+ firmware versions from VW dealer FlashDaten.

## Features

- **Identify** — Auto-detect ECU variant, VAG/Bosch part numbers, processor type. Works on raw BIN, MPC, and SGO files
- **SGO Extract** — Decode VW FlashDaten SGO containers (BCB Type1 compression with auto XOR key cracking). Batch mode for entire FlashDaten folders
- **Scan** — Context-fingerprint pattern matching finds speed limiters, torque pairs, and DTC blocks across any firmware version — no hard-coded addresses
- **DTC Swap Kit** — Disable all diagnostic trouble codes for engine swaps. Presets: `ALL_OFF`, `EMISSIONS_OFF`, `SWAP_KIT`
- **Patch** — Apply confirmed calibration patches (speed limiter, torque limiter, IMMO bypass)
- **Checksum** — Verify and correct all CRC32 + RSA checksums (ConnorHowell algorithm). Output is OBD-flash ready
- **Compare** — Diff stock vs tuned binaries, auto-classify changes, generate JSON patch definitions
- **Export** — Save patched binary, JSON patch, TunerPro XDF, diff report
- **GUI** — PyQt5 desktop app with 6 tabs and Bosch-inspired dark theme
- **EXE** — Single-file Windows executable via PyInstaller

## Quick Start

```bash
# Launch GUI
python -m tricoretool

# Identify a binary (BIN, MPC, or SGO)
python -m tricoretool identify firmware.sgo

# Extract SGO to raw BIN
python -m tricoretool sgo-extract firmware.sgo
python -m tricoretool sgo-extract FlashDaten_folder/ --identify   # batch mode

# Scan for speed limiters + DTC blocks
python -m tricoretool scan firmware.bin

# DTC swap kit (disable all diagnostics for engine swap)
python -m tricoretool dtc firmware.bin --preset SWAP_KIT --fix-checksums -o patched.bin

# DTC diff between stock and tuned
python -m tricoretool dtc stock.bin --diff tuned.bin

# Patch + fix checksums (OBD-flash ready)
python -m tricoretool patch dump.MPC VMAX_275 --fix-checksums -o patched.bin

# Verify/fix checksums
python -m tricoretool checksum dump.MPC
python -m tricoretool checksum tuned.MPC --fix -o corrected.bin

# Diff two binaries
python -m tricoretool diff stock.MPC tuned.MPC --json patch.json

# Export TunerPro XDF
python -m tricoretool export-xdf dump.MPC -o maps.xdf
```

## SGO Container Support

TriCoreTool natively reads VW FlashDaten SGO files — the dealer firmware update format used by ODIS/VAS for KWP2000-era ECUs. Every command accepts SGO input transparently.

**BCB Type1 decompression:**
- XOR 0xFF header decode with `[TAG]` metadata extraction
- Auto XOR key cracking via byte frequency analysis (no map file needed)
- All 4 BCB block types: literal, RLE, LZ77 back-reference, end+checksum
- 24-bit additive checksum verification per flash segment
- Known keys: `BiWbBuD101` (MED17/EDC17), `CodeRobert` (1K0907115 Audi)

**Batch extraction results:** 32/32 files from FlashDaten extracted successfully (100%).

## Speed Limiter Detection

The scanner uses **context-fingerprint matching** instead of hard-coded addresses. Speed limiter addresses shift between firmware versions (18 unique addresses found across 32 files), but the byte pattern following the speed value is stable:

| Context Tail | Variants | Detection |
|---|---|---|
| `06 00 06 00 B8 0B` | CCTA/07K 201.2 km/h market | confirmed |
| `00 00 00 00 C1 07` | 07K 250 km/h market | confirmed |

**32/32 detection rate** across 16 CCTA + 14 07K + 2 1K0 firmware versions.

## DTC Swap Kit

For engine swaps where sensors, wiring, and emissions equipment don't match the ECU's expectations:

```bash
# Nuclear option — disable ALL diagnostic monitoring
python -m tricoretool dtc firmware.bin --preset ALL_OFF --fix-checksums -o swap_ready.bin

# Engine swap package (DFC tables + category enable blocks)
python -m tricoretool dtc firmware.bin --preset SWAP_KIT --fix-checksums -o swap_ready.bin

# Show individual DFC switch states
python -m tricoretool dtc firmware.bin --show-switches

# Compare DFC tables between two files
python -m tricoretool dtc stock.bin --diff tuned.bin
```

Tested across 3 firmware families: 773-2,830 DTCs disabled per file, checksums repaired automatically.

## Confirmed Profiles

| VAG PN | Variant | Engine | Patches | Status |
|--------|---------|--------|---------|--------|
| 06J906026AF | MED17.5 | 2.0TSI CCTA | VMAX, TORQUE, DTC | Byte-verified vs WinOLS Stage 1 |
| 07K906055M | ME17.5.6 | 2.5L CBTA | VMAX, IMMO, DTC | Byte-verified vs known-good |

### FlashDaten-Scanned Profiles (32 files)

| Family | Files | Variant | Speed Range | DTC Range |
|--------|-------|---------|-------------|-----------|
| 06J906026 (CCTA 2.0TSI) | 16 | MED17.5 | 190-250 km/h | 759-2,830 |
| 07K906055 (2.5L 5-cyl) | 14 | ME17.5.6 | 200-250 km/h | 1,250-2,202 |
| 1K0907115 (Audi TT/A3) | 2 | MED17 | 250 km/h | 713-766 |

## Checksum Correction

Powered by [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) (MIT).

Two-pass algorithm:
1. **CRC32** — RIPEMD-160 hash, Bleichenbacher RSA signature, GF(2) matrix solve
2. **ADD32/ADD16** — Arithmetic correction of adjustment dword

Bench flash (KTag/Kess) bypasses checksum verification. Correction is required for OBD flash.

## Architecture

```
tricoretool/                          # 20 modules, ~8,200 LOC
  gui.py               # PyQt5 desktop GUI (6 tabs, Bosch dark theme)
  cli.py               # 8-command CLI
  patch_engine.py      # Core: load > identify > patch > checksum > export
  sgo_unpack.py        # VW FlashDaten SGO/BCB Type1 decompression
  scanner.py           # Context-fingerprint pattern scanner
  dtc_patches.py       # DTC swap kit (DFC classification + bulk disable)
  checksum.py          # CRC32/ADD32/ADD16 + Bosch block parser
  checksum_correction.py  # ConnorHowell integration
  confirmed_profiles.py   # Verified firmware profiles + patch definitions
  identify.py          # Variant detection from binary content
  variants.py          # ECU variant database (MED17/ME17/EDC17)
  codewords.py         # Bosch Funktionsrahmen diagnostic switch DB
  a2l_parser.py        # DAMOS/A2L calibration definition parser
  xdf_parser.py        # TunerPro XDF parser + exporter
  tricore_decoder.py   # TriCore instruction decoder
  cal_patches.py       # Calibration patch framework
  immo_patches.py      # Immobilizer bypass profiles
  swap_patches.py      # Engine swap patch profiles
```

## Building

### From source
```bash
pip install PyQt5
python -m tricoretool           # GUI
python -m tricoretool --help    # CLI
```

### Windows EXE
```bash
git clone https://github.com/dspl1236/TriCoreTool.git
cd TriCoreTool
build_exe.bat
# Output: dist/TriCoreTool.exe
```

### Tests
```bash
python -m pytest tests/ -q
# 219 passed
```

## Credits

- [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) — CRC32/RSA checksum correction (MIT)
- [prj/unpacksgo](https://github.com/prj/unpacksgo) — BCB Type1 decompression algorithm reference (AGPL-3.0)
- [fknbrkn/IDA-PRO---MED17-python-script](https://github.com/fknbrkn/IDA-PRO---MED17-python-script) — Global register resolution
- [NefMoto](http://nefariousmotorsports.com/) — Community research, XDF definitions, SGO format documentation
- [TunerPro XDF community](https://tunerpro.net/downloadBinDefs.htm#VW) — Map definitions
