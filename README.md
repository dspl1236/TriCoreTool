# TriCoreTool

**Bosch MED17 / ME17 / EDC17 TriCore ECU tuning suite.**

[![CI](https://github.com/dspl1236/TriCoreTool/actions/workflows/ci.yml/badge.svg)](https://github.com/dspl1236/TriCoreTool/actions)

Private tool for reverse engineering, patching, and checksum correction of Bosch TriCore-based engine control units. Built around real binary analysis of owner-vehicle KTag bench reads.

## Features

- **Identify** — Auto-detect ECU variant, VAG part number, and match against confirmed firmware profiles
- **Scan** — Layer 2 structural fingerprinting finds speed limiters and torque pairs in unknown binaries
- **Patch** — Apply confirmed calibration patches (speed limiter, torque limiter, IMMO bypass)
- **Checksum** — Verify and correct all CRC32/ADD32/ADD16 checksums (OBD flash ready)
- **Compare** — Diff stock vs tuned binaries, auto-classify changes, generate patch definitions
- **Export** — Save patched binary, JSON patch (EliasTuning format), TunerPro XDF, diff report

## Quick Start

```bash
# Launch GUI
python -m tricoretool

# CLI: identify a binary
python -m tricoretool identify dump.MPC

# CLI: patch + fix checksums (OBD-flash ready output)
python -m tricoretool patch dump.MPC VMAX_275 --fix-checksums -o patched.bin

# CLI: verify checksums
python -m tricoretool checksum dump.MPC

# CLI: fix broken checksums
python -m tricoretool checksum tuned.MPC --fix -o corrected.bin

# CLI: diff two binaries
python -m tricoretool diff stock.MPC tuned.MPC --json patch.json

# CLI: export TunerPro XDF
python -m tricoretool export-xdf dump.MPC -o maps.xdf
```

## Confirmed Profiles

| VAG PN | Variant | Engine | Patches | Verification |
|--------|---------|--------|---------|-------------|
| 06J906026AF | MED17.5 | 2.0TSI CCTA | VMAX_275, VMAX_OFF, TORQUE_STAGE1 | Byte-for-byte vs WinOLS Stage 1 |
| 07K906055M | ME17.5.5 | 2.5L CBTA | VMAX_250, IMMO_OFF | Byte-for-byte vs known-good IMMO file |

### Scanner-Discovered Profiles

| VAG PN | Torque Primary | Shadow | Files |
|--------|---------------|--------|-------|
| 06J906026B | 0x040518 | 0x050FB8 | 4 consistent |
| 06J906026D | 0x040524 | 0x058D30 | 3 consistent |
| 06J906026ER | 0x0404D0 | 0x05C9F0 | 1 file |
| 1K0907115AA | 0x04043E | 0x05E30A | 5+ consistent |

## Checksum Correction

Powered by [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) (MIT license).

Two-pass algorithm:
1. **ADD32/ADD16** — Arithmetic correction of adjustment dword
2. **CRC32** — RIPEMD-160 hash → Bleichenbacher RSA signature forging → GF(2) matrix solve for dCSAdjust

Bench flash (KTag/Kess) bypasses checksum verification — correction is only needed for OBD flash.

## Architecture

```
tricoretool/
  gui.py               # PyQt5 desktop GUI (6 tabs, Bosch dark theme)
  cli.py               # 7-command CLI (identify, scan, patch, diff, checksum, export-xdf, version)
  patch_engine.py      # Core: load → identify → patch → checksum → export
  scanner.py           # Layer 2 structural map fingerprinting
  checksum.py          # CRC32/ADD32/ADD16 + Bosch block parser
  checksum_correction.py  # ConnorHowell integration for full correction
  confirmed_profiles.py   # Verified firmware profiles + patch definitions
  identify.py          # Variant detection from binary content
  variants.py          # ECU variant database
  codewords.py         # Bosch Funktionsrahmen diagnostic switch DB
  a2l_parser.py        # DAMOS/A2L calibration definition parser
  xdf_parser.py        # TunerPro XDF parser + exporter
  tricore_decoder.py   # Layer 3 TriCore instruction decoder
  cal_patches.py       # Calibration patch framework
  immo_patches.py      # Immobilizer bypass profiles
  swap_patches.py      # Engine swap patch profiles
```

## Requirements

```
Python 3.10+
PyQt5        # GUI
rich         # Checksum tool display
```

## Testing

```bash
python -m pytest tests/ -q
# 182 passed
```
