# Bosch MED17 Funktionsrahmen Research Database

Extracted from two Bosch factory calibration documents (21,060 pages total):
- **EA888 2.0L ULEV MED17.5** — D175X56H_M08C0, 5,864 pages (complete)
- **TTRS/RS3 2.5 TFSI MED17.1.62** — D17162A01C000, 15,196 pages (complete)

## fr_database.py — Named Parameter Database

**530 named parameters** with full metadata:

| Type | Count | Description |
|------|-------|-------------|
| KF (2D maps) | 286 | Ignition, torque, boost, VVT, rail pressure, lambda, fuel |
| KL (1D curves) | 103 | Temperature, altitude, knock, wastegate corrections |
| CW (codewords) | 75 | MAF model, boost PID, torque config, VVT, throttle |
| CD (diagnostics) | 57 | Catalyst, O2, EGR, SAI, EVAP, boost, VVT, fuel DTCs |
| FW (scalars) | 9 | AOUV oil pressure control thresholds |

**197 maps with confirmed dimensions** from FR Stützstellen.

### Coverage by Tuning Category

| Category | Params | Key Parameters |
|----------|--------|----------------|
| emissions | 29 | KLATMABKHK, KLATMABKVK, CWSAWE, CWATM |
| torque_model | 20 | KFMIOP, KFMIRL, KFMIRLS, KFLUAR |
| boost_control | 16 | KFLDRAPP, KFDLUR, KFPSMXHOS, KFPSMXSCH |
| ignition | 15 | KFZWOP, KFZWOP2, KFZWMN, KFZWSCH |
| fueling | 14 | KFTVSA, KFETAST, KFTVSAKAT, KFTVSAVG |
| misc | 14 | CWSTOPENA, CWENGSPENA, POELNMOT, POELMILSOL |
| variable_valve_timing | 13 | KFNWKHE, KFNWKRE, KFNWSE, KFNWKHKE |
| rail_pressure | 9 | KFPRSOL, KFPRSOLHOM, KFPRSOLHKS, KFPRSOLHMM |
| throttle | 7 | KFWDKMSNVP, CWBGWDKBA, CWBGDVENL, CWBKDVENL |
| rev_limiter | 4 | KFNMAXKP, KFNMAXKI, KLNMXDO, KLREDNMX |
| wastegate | 4 | KFWG1, KFMWG, KLWGMX, KLWGS |
| lambda_afr | 3 | KFLAMKR, KLLAMKORR, KLFLAKH |
| knock_control | 2 | KFKRFKN, CDSKNO |
| speed_limiter | 1 | CWVPSKO |
| idle_control | 1 | CWNLKO |

## Research Files

| File | Description |
|------|-------------|
| `FR_MASTER_DATABASE.txt` | All 4,242 params tagged [BOTH]/[EA888]/[TTRS] |
| `FR_MAP_DIMENSIONS.txt` | 197 maps with confirmed rows×cols |
| `FR_TUNING_REFERENCE.txt` | 487 maps organized by tuning category |
| `FR_DIAGNOSTIC_CODES.txt` | 93 CD codes with descriptions by subsystem |
| `FR_CODEWORD_REFERENCE.txt` | 338 CW configuration switches |
| `FR_CONFIRMED_ADDRESSES.txt` | Scanner-verified addresses for 7 VAG PNs |
| `FR_AOUV_OIL_PRESSURE.txt` | Complete AOUV reverse engineering + patch strategy |
| `FR_EA888_MED17_5_COMPLETE.txt` | Full EA888 extraction (692 KF, 352 KL, 338 CW) |
| `FR_MED17_1_62_COMPLETE.txt` | Full TTRS extraction (662 KF, 463 KL, 329 CW) |
| `FR_cross_variant_common.txt` | Parameters common to both variants |

## Key Confirmed Map Structures

From binary analysis of 74 SGO files across 45 VAG part numbers:

| Map | FR Name | Structure | Scale | Notes |
|-----|---------|-----------|-------|-------|
| Torque request | KFMIOP | 8×7 + shadow | 0.1 Nm | Paired with KFMIRLS |
| Torque safety | KFMIRLS | 8×7 | 0.1 Nm | Must match KFMIOP |
| Boost target | KFLDRAPP | 5×13 | 1 mbar | 850-3307 mbar range |
| Lambda WOT | KFLAMKR | 6×6 | 1/128 λ | uint8, 128=stoich |
| Ignition base | KFZWOP | 12×16 | 0.0075° | All KFZW* are 384B |
| Rail pressure | KFPRSOL | 8×16 | 0.1 bar | All KFPRSOL* are 256B |
| VVT intake | KFNWKHE | 12×12 | 0.1 °CA | Main cam timing |
| Speed limiter | scalar | 1×1 | 0.01 km/h | uint16 |

## AOUV Oil Pressure Control

Variable oil pump solenoid found in **100% of MED17/ME17 TriCore binaries**:
- 06J (EA888 2.0T): 1 copy per binary
- 07K (2.5L 5-cyl): 2 copies per binary
- Also in 1K0, 8J0, 8P0

Stock calibration (universal): POELNMOT=1954 RPM, POELMILSOL=60.9 Nm

**Force high pressure patch:** Set POELNMOT=0 and POELMILSOL=0
→ ECU always commands high oil pressure, no EPC/limp

## Dimension Distribution

| Size | Bytes | Count | Example Maps |
|------|-------|-------|--------------|
| 12×16 | 384 | 31 | KFZW, KFZW2, KFZW2OUT |
| 8×8 | 128 | 30 | KFDLUR, KFDLUR1, KFDLUR2 |
| 8×16 | 256 | 27 | KFDZWHKS, KFDZWHMML, KFDZWHSP |
| 12×10 | 240 | 10 | KFZWSCH, KFDZWSCH, KFWDZWSCH |
| 8×12 | 192 | 9 | KFTARX, KFTARXB, KFTARXZK |
| 8×10 | 160 | 9 | KFWBHO1SLE, KFWBHO1SMX, KFWBHO1SS |
| 4×4 | 32 | 7 | KFNWLLVE, KFNWWLLVE, KFTEKAH |
| 8×7 | 112 | 7 | KFMIOP, KFMIRL, KFMIRLS |
| 4×6 | 48 | 7 | KFMRES, KFMRESFS, KFMRESK |
| 6×8 | 96 | 7 | KFTEMOTR, KFTEULR, KFKAPAKR |
| 6×6 | 72 | 6 | KFNWRDE, KFLAMKR, KFBDEMFA |
| 4×16 | 128 | 6 | KFKE0, KFKE1, KFKE2 |
| 12×12 | 288 | 5 | KFNWKHE, KFNWKHKE, KFNWKRE |
| 5×8 | 80 | 5 | KFNWEGLOWR, KFNWEGM, KFTVSA |
| 10×16 | 320 | 5 | KFLDRQ0, KFLDRQ0H, KFLDRQ1 |


## FRF Decryption (AES + LZSS)

TriCoreTool can fully decrypt VW/Audi FRF firmware update files:

**Pipeline:** FRF → XOR decrypt → ZIP → ODX → AES-128-CBC decrypt → LZSS decompress

| Step | Method | Source |
|------|--------|--------|
| FRF outer layer | Recursive XOR cipher | bri3d/VW_Flash frf.key (4095 bytes) |
| Flash block encryption | AES-128-CBC | Simos18 key (covers MED17.x) |
| Flash block compression | LZSS | Bosch variant with flag bytes |

**Supported ECU families:**
- 8S0906259 (TTRS/RS3 MED17.1.62) — verified on 8 FRFs
- 06J906026 (EA888 MED17.5) — via SGO (unencrypted)
- 07K906055 (2.5L 5-cyl) — via SGO (unencrypted)

**Usage:**
```python
from tricoretool.frf_extract import frf_to_binary
binary = frf_to_binary("FL_8S0906259B__0002.frf")
# binary is now a scannable PFLASH image
```

**Acknowledgment:** FRF decryption key and algorithm from
[bri3d/VW_Flash](https://github.com/bri3d/VW_Flash).


## File Format Support

| Format | Extension | Encryption | Status |
|--------|-----------|------------|--------|
| Raw PFLASH dump | .bin, .MPC | None | ✓ Direct load |
| VW FlashDaten SGO | .sgo | None | ✓ Auto-unpack |
| VW FRF firmware | .frf | XOR + AES-128-CBC + LZSS | ✓ Auto-decrypt |

All formats auto-detected on load — just drag-drop any file.


## Scanner Coverage by Engine Family

| Family | Part Numbers | Speed | Ign | VVT | AOUV | Boost | DTC |
|--------|-------------|-------|-----|-----|------|-------|-----|
| EA888 2.0T (MED17.5) | 06J906026* | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 2.5L 5-cyl (MED17.1) | 07K906055* | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Audi TT (ME17.5) | 8J0907115* | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Golf V (MED17.1) | 1K0907115* | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TTRS/RS3 (MED17.1.62) | 8S0906259* | ✓ | ○ | ○ | ○ | ○ | ✓ |

✓ = working, ○ = needs EA855-specific tuning (different map structure)

TTRS FRFs are AES encrypted but fully decryptable with Simos18 key.
EA855 (2.5T) uses different map scaling/structure than EA888 (2.0T).

## TTRS 8S0906259 — Simos18.1 Block Layout

Confirmed from bri3d/VW_Flash `simos18.py`:

| Block | Name | PFLASH Base | Binfile Offset | Size | Content |
|-------|------|------------|----------------|------|---------|
| 1 | CBOOT | 0x8001C000 | 0x01C000 | 0x23E00 (143 KB) | Calibration bootloader |
| 2 | ASW1 | 0x80040000 | 0x040000 | 0xFFC00 (1023 KB) | Application software 1 |
| 3 | ASW2 | 0x80140000 | 0x140000 | 0xBFC00 (767 KB) | Application software 2 |
| 4 | ASW3 | 0x80880000 | 0x280000 | 0x7FC00 (511 KB) | Application software 3 |
| 5 | CAL | 0xA0800000 | 0x200000 | 0x7FC00 (511 KB) | Calibration data |

**AES key:** Simos18.1 — `98D31202E48E3854F2CA561545BA6F2F` (confirmed, not 18.10)

**CAL block analysis:**
- 654,336 bytes, 96% non-zero
- Value distribution: 40.8% values >30000 — does NOT look like typical MED17 calibration tables
- No AOUV fingerprint [14482, 609, 69, 130] found (EA855 uses different oil pressure values)
- No 12×16 ignition map signature found
- Needs Ghidra disassembly of ASW blocks to understand CAL data referencing

## Related Open-Source Projects (April 2026 survey)

### Directly useful for TriCoreTool / Simos-Suite

| Repo | What it has | Status |
|------|-------------|--------|
| [bri3d/VW_Flash](https://github.com/bri3d/VW_Flash) | FRF decryption, AES keys, LZSS, SA2, block layouts for Simos12/18/18.10, DQ250/381 | **Integrated** — FRF decrypt + Simos18 keys in both tools |
| [ConnorHowell/medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool) | CRC32/ADD32/ADD16 checksum correction for MED17/EDC17 | **Integrated** — used by TriCoreTool checksum module |
| [fanyi3315/bosch-med17-block-reader](https://github.com/fanyi3315/bosch-med17-block-reader) | MED17 block header structure (identifiers, sizes, linked-list, checksum pointers) | **Integrated** — `find_med17_blocks()` in scanner.py |
| [fanyi3315/tricore-emulator](https://github.com/fanyi3315/tricore-emulator) | TriCore instruction emulator (~30 opcodes) | Reference only — limited coverage |
| [KalebKE/ME7Tuner](https://github.com/KalebKE/ME7Tuner) | MED17 RS3/TTRS 2.5T calibration tools, dual injection, XDF support | Reference — EA855 map definitions |

### Worth investigating

| Repo | What it has | Notes |
|------|-------------|-------|
| [tewslo/mcp-tricore-tool](https://lobehub.com/mcp/tewslo-mcp-tricore-tool) | MCP server for TriCore disassembly — ECU detection, A2L support, full TC1.6 instruction set | Could be an MCP connector for our tools — Python-based |
| [bri3d/qemu (tricore-simos18 branch)](https://github.com/bri3d/qemu/tree/tricore-simos18) | QEMU TriCore emulation with Simos18 machine definition | Full emulation path — debug with GDB |
| [Gigallith/gdb-tricore](https://github.com/Gigallith/gdb-tricore) | GDB with TriCore target support | Pairs with QEMU for debugging |
| [markusheitz/ghidra_tc1797](https://github.com/markusheitz/ghidra_tc1797) | TC1797 processor spec for Ghidra | Needed for Ghidra disassembly sessions |
| [TriDis/ditricore](https://github.com/TriDis/ditricore) | TriCore disassembler using Capstone fork | Alternative to Ghidra for batch disasm |
| [Blackfrosch/VAGEDCSuite](https://github.com/Blackfrosch/VAGEDCSuite) | .NET map editor for VAG EDC15P/EDC16P | Reference for map editing UI patterns |

### Key community knowledge sources

- [nefariousmotorsports.com/forum](http://nefariousmotorsports.com/forum/) — MED17 disassembly discussions (prj, d3irb, jcsbanks)
- [reverseengineer.net MED17 guide](https://reverseengineer.net/bosch-med17-edc17-ecu-reverse-engineering/) — comprehensive TriCore RE guide
- [rusefi/Vault-Of-Bosch](https://github.com/rusefi/rusefi/wiki/Vault-Of-Bosch) — MED17-2.0TSI.pdf reference doc
- [bri3d's QEMU+GDB gist](https://gist.github.com/bri3d/5429c0b25346a0830c01042e77d6914c) — TriCore QEMU setup guide

## 06E906023 — MED17.1.6 3.0T Supercharged (April 2026)

### FRF Archive
17 FRF files for 06E906023 (3.0T SC, CGWA/CGWB/CGWC/CTUA):
- Part numbers: 06E906023AA through 06E906023S
- All 17 files decrypt successfully (FRF XOR → ZIP → ODX)
- **No AES encryption** — blocks are cleartext in the ODX

### Block Layout (BCB compressed)

| Block | PFLASH Range | Compressed | Content |
|-------|-------------|-----------|---------|
| FD_01 | 0x80004000-0x8000FEFF | 40KB | CBOOT area |
| FD_02 | 0x80020000-0x8037FFFF | 2.1MB | ASW (main firmware, 3.4MB uncompressed) |
| FD_03 | 0x80000000-0x80003FFF | 434B | Boot header |
| FD_04 | 0x803FC000-0x803FFEFF | 434B | End marker |
| FD_05 | 0x80380000-0x803FBFFF | 210KB | **Calibration (496KB uncompressed)** |

### Key Finding: BCB Type1 Compression
All blocks use "BCB Type1 (C) R. Bosch GmbH 2000 K3/EMW3-Ws" compression.
This is NOT the same as LZSS (used by Simos18) or XOR counter (used by Simos8).

BCB Type1 is a proprietary Bosch dictionary-based compression format.
The legacy Simos decompressor (bri3d/VW_Flash `lib/legacysimos.py`) does NOT work.

**Status: BLOCKED — need BCB Type1 decompressor**

The CAL data at 0x80380000-0x803FBFFF would contain ignition, boost, torque,
lambda, and VVT maps once decompressed. This is a different PFLASH layout from
MED17.5 — cal lives at 0x80380000 instead of 0xA0040000 (no separate data flash).

### Simos8.5 Connection
The 06E906023 ECU is closely related to the Simos8.5 (4G0907551D) in your C7 A6.
Both are Continental (not Siemens) TriCore ECUs for VAG 3.0T platforms.
Block layout confirmed from VW_Flash: CBOOT=0x80020000, ASW=0x80080000, CAL=0xA0040000.
The 06E variant uses different addresses (CAL at 0x80380000) and BCB compression.

### Bench Dump Results (Pflash_ori.bin + D-Flash_ori.bin)

Raw bench dump bypasses BCB compression — fully scannable!

**Pflash_ori.bin:** 4,194,304 bytes (4MB), **D-Flash_ori.bin:** 65,536 bytes (64KB)

Identified as: **MED17.1**, VAG PN: **06E906023A**

MED17 block headers (different from MED17.5!):
- 0x000000: Absolute Constants (16KB)
- 0x004000: Customer Block (48KB)
- 0x018000: Startup (32KB)
- 0x020000: ASW #0 (3456KB)
- **No Dataset(0x60) block** — cal data is embedded inside the ASW region

Scanner results:
- Speed: 1 — **257 km/h** at 0x39DF82 (stock 3.0T SC limit)
- Ignition: 3 × 12×16 maps (0x0408CC, 0x040A4C, 0x042CD8)
- VVT: 12 total, 4 high-confidence (12×12 cam timing)
- Boost: 2 — 1145-1495 mbar target maps
- AOUV: 2 — **universal fingerprint confirmed** (14482/609/69/130)
- DTC: 5 blocks (1770 + 439 + 128 switches)

Preset results on bench dump:
- Oil pressure: **2/2 ✓** — POELNMOT/POELMILSOL at 0x0282EA
- VVT disable: **17/22 ✓** — 4 cam maps zeroed
- Speed remove: 0/1 — found but context fingerprint pattern doesn't match MED17.1
- Torque raise: pending (scanner finds maps but preset matching needs tuning)

**AOUV universal calibration now confirmed across 5 engine families:**
06J (EA888 2.0T), 07K (2.5L 5-cyl), 8J0 (TT), 1K0 (Golf V), **06E (3.0T SC)**
All use identical values: POELNMOT=1954 RPM, POELMILSOL=609 (60.9 Nm)

### Porsche Cayenne MED17.1 (03H906023) — 6th Engine Family

Four bench dumps analyzed (2011 + 2013 Cayenne V6, original + donor each):

| Dump | Part Number | Speed Limit | AOUV |
|------|------------|-------------|------|
| 2013 V6 Original | 03H906023A | 180 km/h | ✓ 1954/609 |
| 2013 V6 Donor | 03H906023AG | 206 km/h | ✓ 1954/609 |
| 2011 Original | 03H906023A | 180 km/h | ✓ 1954/609 |
| 2011 Donor | 03H906023A | — | ✓ 1954/609 |

All TC1797, MED17.1 variant. Same block layout as 06E (no Dataset 0x60 block).
Oil pressure preset: **2/2 applied** on all dumps.

**AOUV universal calibration now confirmed across 6 engine families:**
06J (EA888 2.0T), 07K (2.5L 5-cyl), 8J0 (TT), 1K0 (Golf V),
06E (Audi 3.0T SC), **03H (Porsche Cayenne V6)**

## BCB Type1 = LZSS (confirmed April 2026)

### Source
d3irb on nefariousmotorsports.com (topic 6583, "FRF and SGO - Differences?"):
> "BCB Type1" is basically "LZSS" compression. I adapted an LZSS library
> from elsewhere and the code is much cleaner than what has been posted
> in this thread. My script contains the LZSS decompression routine which
> should work for your other ECUs.

Reference implementation: https://github.com/magical/nlzss

### BCB Container Format
```
[SOURCE]\n
<source_filename>\n
[CHECKSUM]\n
<hex_checksum>\n
[FORMAT]\n
BCB Type1 (C) R. Bosch GmbH 2000 K3/EMW3-Ws\n
[START_ADDRESS]\n
<8-char hex PFLASH start>\n
[END_ADDRESS]\n
<8-char hex PFLASH end>\n
<LZSS compressed binary data>
```

### LZSS Encoding (BCB variant)
- Flag byte: 8 bits, MSB first
  - 0 = literal byte (copy next byte to output)
  - 1 = back-reference (read 2-byte big-endian short)
    - Upper 6 bits = count
    - Lower 10 bits = displacement (distance back in output buffer)
- When displacement = 0, end of block

### 06E FRF Block Layout (all BCB compressed)
| Block | PFLASH Range | Compressed | Uncompressed |
|-------|-------------|-----------|--------------|
| FD_01 | 0x80004000-0x8000FEFF | 40KB | 48KB (CBOOT) |
| FD_02 | 0x80020000-0x8037FFFF | 2.1MB | 3.4MB (ASW) |
| FD_03 | 0x80000000-0x80003FFF | 434B | 16KB (boot header) |
| FD_04 | 0x803FC000-0x803FFEFF | 434B | 16KB (end marker) |
| FD_05 | 0x80380000-0x803FBFFF | 210KB | 496KB (CAL) ★ |

### Decompression Status
- FD_05 (CAL): ✓ decompresses to correct 507,904 bytes
  - Speed limiter 257 km/h found at output offset 0x00D1A8
- FD_01-04: Decompress but output size is truncated
  - The count/displacement bit field encoding may vary between
    small blocks and large blocks
  - Needs further investigation of the exact BCB variant

### Key Insight
The encrypt-compress-method field (0x11) in the ODX means:
- 0x11 = XOR counter encryption + LZSS compression
- But the XOR is applied during FRF→ODX extraction (already done)
- So the ODX DATA fields contain clear BCB/LZSS containers
- No AES keys needed — BCB Type1 is NOT encrypted

## BCB Type1 = LZSS (confirmed by d3irb, nefariousmotorsports.com)

### Source
d3irb on nefariousmotorsports.com, topic 6583 (FRF and SGO - Differences):
> "BCB Type1" is basically "LZSS" compression. I adapted an LZSS library
> from elsewhere and the code is much cleaner than what has been posted
> in this thread. My script contains the LZSS decompression routine which
> should work for your other ECUs.

Reference implementation adapted from: https://github.com/magical/nlzss

### Algorithm
```
Flags byte: 8 bits, MSB first
  0 = literal byte (copy next byte)
  1 = back-reference (read 2 bytes as big-endian uint16)
      count = sh >> 10       (6 bits, 0-63)
      displacement = sh & 0x3FF  (10 bits, 0-1023)
      copy `count` bytes from `output[-displacement]`
      disp=0 signals end of stream
```

### FRF Block Structure (06E MED17.1)
Each flash block in the ODX contains:
```
[SOURCE]
<filename>
[CHECKSUM]
<hex checksum>
[FORMAT]
BCB Type1 (C) R. Bosch GmbH 2000 K3/EMW3-Ws
[START_ADDRESS]
<hex pflash start>
[END_ADDRESS]
<hex pflash end>
<LZSS compressed binary data>
```

No encryption — the FRF XOR + ZIP layer is already handled by frf_extract.py.
The only processing needed after ODX extraction is LZSS decompression.

### Tested Results
- 06E FD_05 (CAL block): 214,658 → 507,904 bytes ✓ (speed 257 km/h found)
- 06E FD_02 (ASW block): decompresses but truncated — needs bit field tuning
- Same LZSS algorithm used by Simos18 (different AES key wrapping)

### Key Insight (d3irb)
"ODX is simply an XML file which contains the payload for ODIS to send
to the ECU. Each ECU has its own system for decrypting, decompressing,
and flashing, which differs from ECU to ECU. While some things are shared
(like this compression type), other things (like the AES keys for Simos18)
are different from ECU to ECU."
