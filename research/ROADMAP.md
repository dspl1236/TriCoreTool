# TriCoreTool — Universal MED/EDC17 Roadmap

## Current State (v0.6.2)
- 530 FR params (286 KF + 103 KL + 75 CW + 57 CD + 9 FW)
- 844 DAMOS map definitions extracted with addresses (MED17.5 CCZB)
- 13 scanners — 100% on MED17.5 + MED17.1
- 6 engine families: 06J, 07K, 8J0, 1K0, 06E, 03H
- Working patches: speed limiter, oil pressure, VVT disable, torque raise
- FRF decryption (AES+LZSS for Simos; XOR for older)
- Full PyQt5 GUI with 9 tabs, CI builds Windows EXE
- 429 tests, ~20K LOC

## Tier 1 — Biggest Impact

### 1. DFC Position Mapper → Emissions Delete
**Problem:** We have 57 CD code names (CDKAT, CDLSH, CDAGR, CDSAI, CDTANK...)
but don't know which byte in the DTC switch block corresponds to which code.

**Solution path:**
- Best: Binary diff between stock and a tuned file where specific DTCs were disabled
- Alt: Ghidra trace of the diagnostic task's CD lookup table
- Alt: A2L file with exact CD addresses

**Unlocks:** One-click presets for:
- Decat (CDKAT, CDKAT2)
- O2 sensor delete (CDLSH, CDLSV)
- EGR delete (CDAGR)
- SAI delete (CDSAI)
- EVAP delete (CDTANK)
- Full emissions delete (all of the above)

### 2. CW Address Scanner → Feature Switches
**Problem:** CW codewords are single bytes/words in cal area. No scanner finds them.

**Key codewords:**
- CWPSLDE — boost plausibility enable (disable for bigger turbo)
- CWNWEVDA — VVT enable codeword
- CWKSAK — knock sensor active
- CWEHKA — electric water pump enable
- CWLDRAPP — boost request application codeword

**Solution path:**
- Cross-binary diff (2+ files, same SW, different CW states)
- A2L file
- DAMOS scalar parsing (not in map format, need different parser)

### 3. Binary Diff Tool (stock vs tuned)
**Purpose:** Load two files, diff, classify every changed byte using FR database.
This is the fastest path to unlocking #1 and #2.

**How it works:**
1. Load stock.bin + tuned.bin
2. Find all diff regions
3. Cross-reference with scanner results and FR database
4. Classify: "this region is the CDKAT byte" or "this is CWPSLDE"
5. Learn and store the mapping for this SW version

## Tier 2 — New Platforms

### 4. EDC17 Diesel
Same TriCore hardware, different calibration:
- Rail pressure maps → replaces boost
- Injection quantity → replaces ignition timing
- DPF + EGR + AdBlue/SCR → replaces cat/O2/SAI
- Speed limiter → same pattern (confirmed universal)
- AOUV → probably same (needs validation)
- DTC switch blocks → same structure

**Needed:** EDC17 bench dump from any VAG TDI

**Unlocks:** DPF delete, EGR delete, AdBlue delete, speed remove

### 5. Non-VAG MED17 (BMW, Mercedes, Hyundai, etc.)
Same Bosch platform, different cal layout. Same FR naming convention.
Risk: map addresses shift, scanner patterns may differ.
**Needed:** Bench dumps from non-VAG MED17 ECUs.

### 6. MG1 / MD1 (Aurix TC2xx, 2018+)
Different processor generation. RSA signature enforcement.
Out of scope until MED/EDC17 is complete.

## Tier 3 — Polish

### 7. DAMOS Integration Engine
Cross-reference 844 DAMOS addresses against scanner results.
Auto-label maps. "DAMOS mode" in Map Editor.

### 8. A2L Parser
Parse ASAM MCD-2MC A2L files → instant full parameter mapping.
tewslo/mcp-tricore-tool has A2L parsing code.

### 9. Checksum Universality
Verify CRC32+ADD32 works on EDC17, non-VAG MED17.
Add any variant-specific polynomials.

### 10. MED17.5.2 Speed Limiter
2MB variant misses 17%. Need context fingerprint for this sub-variant.

## Files That Would Accelerate Everything
| File | What it unlocks |
|------|----------------|
| Tuned 06J + stock pair (with cat/O2 disabled) | DFC position mapping |
| A2L file for any MED17 | Nuclear option — every param mapped |
| EDC17 bench dump (VAG TDI) | Diesel platform validation |
| MED17.5.2 with known speed limit | Speed limiter pattern fix |
| DAMOS for EDC17 (WinOLS) | Diesel map definitions |
| Non-VAG MED17 bench dump | BMW/Hyundai/Merc validation |
| BCB Type1 decompressor source | Unlocks 06E/03H FRF support |
