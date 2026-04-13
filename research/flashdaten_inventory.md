# Flashdaten Inventory — 2020 Audi + 2024 VW/Audi

## Source Files
- Audi 2020: `Flashdaten_Audi_20201020_6ZtF7/` (extracted, available)
- VW 2024: `D:\ECU FLASH` (extracting, pending)
- VW 2020: `Flashdaten_Volkswagen_20201020_op5fy/` (available)

## Confirmed TriCoreTool Families (BCB Type1, encrypt 0x11)

| PN Family | Engine | ECU Variant | Processor | FRFs | CD Block | Status |
|-----------|--------|-------------|-----------|------|----------|--------|
| 03L906018/019/022/023 | 2.0 TDI | EDC17C46/CP04 | TC1766/TC1797 | ~300+ | ✓ | **NEW — Diesel!** |
| 07P906023/027 | 4.2 V8 FSI | MED17.1 | TC1797 | ~26 | ✓ | **NEW** |
| 4G0906014 | A6/A7 3.0 TDI | EDC17CP44 | TC1797 | ~20 | ✓ | **NEW — Diesel!** |
| 4H0906014 | A8 3.0/4.0 TDI | EDC17CP44 | TC1797 | ~20 | ✓ | Likely works |
| 06E906023 | 3.0T SC | MED17.1 | TC1797 | 17 | ✓ | Already supported |
| 03H906023 | Cayenne V6 | MED17.1 | TC1797 | 28 | 75% | Already supported |

## Blocked Families (unknown encryption/compression)

| PN Family | Engine | Encrypt Method | Notes |
|-----------|--------|---------------|-------|
| 04E906016/023/027 | 1.4 TFSI EA211 | 0xA1 | MQB platform, new encryption |
| 04L906016/021/026/027/056 | 2.0 TDI EA288 | 0xA1 | MQB platform, new encryption |
| 05L906027 | 3.0 TDI V6 (MLB) | 0x2A | MLB platform, new encryption |
| 03H906026 | 3.6 FSI V6 | 0xAA (AES) | MED9 platform, unknown key |
| 03C906016/027 | 1.4 TSI EA111 | TBD | Needs investigation |

## Simos Families (→ Simos-Suite)

| PN Family | Engine | Variant | Notes |
|-----------|--------|---------|-------|
| 8S0906259 | TTRS 2.5T | Simos18.1 | AES key known |
| 8V0906259/264 | A3/S3 | Simos18 | |
| 8W0906259 | A4/A5 B9 | Simos18 | |
| 4K0906259 | A6 C8 | Simos18 | |
| 4M0906259 | Q7 | Simos18 | |
| 80A906259 | Q5 | Simos18 | |
| 83A906259 | Q3 | Simos18 | |

## Encryption Method Reference

| Method | Algorithm | Used By |
|--------|----------|---------|
| 0x11 | BCB Type1 (LZSS) | Older MED17/EDC17 — **cracked** |
| 0xAA | AES-128-CBC + LZSS | Simos18/12, some MED9 |
| 0xA1 | Unknown | MQB-era EA211/EA288 |
| 0x2A | Unknown | MLB-era 3.0 TDI |
