# TriCoreTool Knowledge Base

## Owner Vehicles (Primary Test Platforms)

### 1. 2009 VW Passat 2.0 TSI — CCTA / MED17.5

| Field | Value |
|-------|-------|
| Year | 2009 |
| Model | VW Passat B6 |
| Engine | EA888 Gen1 2.0L TSI (CCTA) |
| Power | 200 HP / 207 lb-ft |
| ECU | Bosch MED17.5 |
| Processor | TC1766 |
| PFLASH | 1504 KB |
| EEPROM | 32 KB |
| Fuel System | Gasoline Direct Injection (GDI) |
| Turbo | BorgWarner K03 |
| VAG PN pattern | 06J 906 026 xx |
| Bosch HW pattern | 0261S04xxx / 0261S06xxx |
| IMMO Generation | WFS4 (VIN, CS, MAC, PIN) |
| Tuning support | Excellent — APR, Unitronic, Eurodyne, Revo all support |

**Tuning notes:** The CCTA on MED17.5 responds very well to Stage 1 (typically +60-80HP
from boost/timing/fueling changes alone). Stage 2 with downpipe adds another 20-30HP.
K04 turbo swap gets to ~300HP range. Launch control and no-lift-shift available through
aftermarket tunes.

### 2. 2013 VW Passat 2.5 — CBTA / ME17.5.6

| Field | Value |
|-------|-------|
| Year | 2013 |
| Model | VW Passat B7 NMS (North American) |
| Engine | 2.5L inline-5 (CBTA) |
| Power | 170 HP / 177 lb-ft |
| ECU | Bosch ME17.5.6 |
| Processor | TC1766 |
| PFLASH | 1504 KB |
| EEPROM | 32 KB |
| Fuel System | Port Fuel Injection (PFI) — no DI |
| Turbo | N/A — naturally aspirated |
| VAG PN pattern | 07K 906 055 xx |
| Bosch HW pattern | 0261S06690 / 0261S07862 / 0261S08021 |
| IMMO Generation | WFS4 or WFS5 (TBD from dump) |
| Tuning support | Very limited — no major aftermarket support |

**Tuning notes:** The 2.5L 5-cyl is a port-injected NA engine, so tuning gains are
modest compared to the turbocharged variants. The ME17.5.6 is under-explored by the
aftermarket community. IMMO delete is the primary use case for this ECU (engine swap
donor situations). The "ME" prefix (vs "MED") confirms no direct injection hardware.

### 3. 2016 Porsche Cayenne S E-Hybrid 3.0T — CGFA / MED17.1.6

| Field | Value |
|-------|-------|
| Year | 2016 |
| Model | Porsche Cayenne 958.2 S E-Hybrid |
| Engine | EA837 3.0L Supercharged V6 (CGFA) |
| Power | 333 HP (ICE) / 416 HP combined with electric |
| ECU | Bosch MED17.1.6 |
| Processor | TC1797 |
| PFLASH | 4096 KB |
| EEPROM | 64 KB |
| Fuel System | Gasoline Direct Injection (GDI) |
| Forced Induction | Eaton TVS supercharger |
| VAG PN pattern | 06E 906 023 xx |
| IMMO Generation | WFS5 or WFS6 (TBD — Porsche may differ from VAG) |
| Tuning support | Limited — APR doesn't support, some boutique tuners do |

**Tuning notes:** The CGFA is essentially the same EA837 3.0T SC V6 from the Audi S4/S5
B8/B8.5, but running in a Porsche ECU calibration with hybrid integration. Supercharger
pulley swap is a common hardware mod. The MED17.1.6 on TC1797 has 4MB of flash — the
largest in our fleet. Porsche IMMO may use a different scheme than standard VAG WFS.
This is the least-documented of the three ECUs and the most interesting RE target.

---

## Architecture Overview

### Bosch Naming Convention

| Prefix | Meaning | Example |
|--------|---------|---------|
| M | Motronic (gasoline) | M1.x |
| ME | Motronic + Electronic throttle | ME7.x |
| MED | ME + Direct injection (GDI) | MED17.x |
| MEV | ME + Valvetronic (BMW VVT) | MEV17.x |
| MEVD | MEV + Direct injection | MEVD17.x |
| MEG | ME + Gearbox management | MEG1.x |
| EDC | Electronic Diesel Control | EDC17.x |

The "17" generation number designates the **Infineon TriCore** architecture, succeeding:
- ME7.x / MED9.x → Infineon C167CR (16-bit)
- EDC16.x / MED9.x → Motorola MPC5xx (PowerPC 32-bit)

### Infineon TriCore Architecture

TriCore is a **32-bit hybrid** microcontroller architecture designed specifically for automotive
powertrain applications. The "Tri" in TriCore refers to three execution units:

1. **RISC core** — general-purpose computation
2. **DSP pipeline** — signal processing (crank angle calculations, filter math)
3. **MCU peripheral bus** — real-time I/O management

Key characteristics:
- 32-bit unified address space
- Hardware-assisted context switching (for fast interrupt response)
- Integrated program flash (PFLASH) and data flash (DFLASH)
- On-Chip Debug Support (OCDS) via JTAG
- Bootstrap Loader (BSL) via UART for flash programming

### Processor Variants & Memory Maps

| Processor | PFLASH | DFLASH (EEPROM) | PFLASH Base (cached) | Known ECU Families |
|-----------|--------|-----------------|---------------------|--------------------|
| TC1766 | 1504 KB | 32 KB | 0x80000000 | MED17.5, MED17.5.5 |
| TC1767 | 2048 KB | 64 KB | 0x80000000 | MED17.2 (Ford) |
| TC1796 | 2048 KB | 128 KB | 0x80000000 | MED17.1, MED17.1.1 |
| TC1797 | 4096 KB | 64 KB | 0x80000000–0x80400000 | MED17.1.6, MED17.8.31, MEVD17.2.x |
| TC1782 | 2560 KB | 128 KB | 0x80000000 | (various) |
| TC1784 | 2560 KB | 128 KB | 0x80000000 | (various) |
| TC1793 | 4096 KB | 192 KB | 0x80000000 | (various) |

**Memory regions:**
- `0x80000000` (cached) / `0xA0000000` (non-cached) — Program Flash (firmware + calibration)
- DFLASH — adaptive learning, IMMO data, counters
- RAM — volatile runtime data

### ECU Subvariant Matrix (VAG-focused)

| Subvariant | Processor | Typical Application |
|-----------|-----------|---------------------|
| MED17.1 | TC1796 | VAG EA113/EA888 Gen1 2.0 TFSI |
| MED17.1.1 | TC1796 | VAG 2.0 TFSI (updated TPROT) |
| MED17.1.6 | TC1797 | Audi/Porsche 4.2 FSI, Lamborghini |
| MED17.1.10 | TC1796 | VAG various |
| MED17.1.21 | TC1797 | VW GTE plug-in hybrids |
| MED17.1.27 | TC1797 | VAG various |
| MED17.1.61 | TC1797 | Audi performance variants |
| MED17.1.62 | TC1797 | Audi RS3/TT-RS 2.5L TFSI 5-cyl |
| MED17.5 | TC1766 | VAG EA888 Gen2 2.0T (most common) |
| MED17.5.1 | TC1766 | VAG EA888 Gen2 variants |
| MED17.5.2 | TC1766 | VAG EA888 Gen2 variants |
| MED17.5.5 | TC1766 | VAG EA211 1.4 TSI (high TPROT) |
| MED17.5.20 | TC1766 | VAG Gen3 variants |
| MED17.5.21 | TC1766 | VAG Gen3 variants |
| MED17.5.24 | TC1766 | VAG variants |
| MED17.5.25 | TC1766 | VAG variants |
| MED17.5.26 | TC1766 | VAG variants |
| ME17.5.20 | TC1766 | VAG port-injection |
| ME17.5.22 | TC1766 | VAG port-injection |
| ME17.5.24 | TC1766 | VAG port-injection |
| ME17.5.25 | TC1766 | VAG port-injection |
| MED17.2 | TC1767 | Ford EcoBoost |
| MED17.7.2 | TC1797 | Mercedes applications |
| MED17.8.31 | TC1797 | Aston Martin, Jaguar |

---

## Checksum Architecture

### Overview

MED17/EDC17 firmware employs **multiple layers of integrity checking**:

1. **Block checksums** — CRC32, ADD32, ADD16 protecting specific memory regions
2. **RSA signatures** — TPROT blocks using RSA with e=3 (Bleichenbacher-vulnerable on older variants)
3. **CVN** — Calibration Verification Number (CRC32 over ASW + calibration regions)
4. **Monitoring checksums** — internal torque monitoring cross-checks
5. **EEPROM checksums** — separate CRC scheme for DFLASH/EEPROM data

### Block Structure

Firmware is divided into logical **Bosch blocks**, each with a checksum descriptor:

| Block ID | Name | Typical Content |
|----------|------|-----------------|
| 0x10 | Startup Block | Boot code |
| 0x30 | Customer Block | Vehicle-specific config |
| 0x40 | Application Software (ASW) | Main firmware code |
| 0x60 | Dataset / Calibration | Tuning maps & parameters |
| 0x80 | Variant Dataset | Multi-variant calibration |
| 0xC0 | Absolute Constants | Fixed reference values |

The **checksum descriptor table** is typically located at a fixed offset within the calibration
zone or at the end of the ASW. Each entry contains: start address, length, expected CRC.

### Checksum Algorithms

**CRC32:**
- Polynomial: 0xEDB88320 (IEEE 802.3, bit-reversed)
- Initial value: 0xFADECAFE
- Expected result: 0x35015001
- Correction method: GF(2) matrix algebra (Gaussian elimination) — NOT brute-force

**ADD32:**
- 32-bit dword summation, overflow ignored
- Initial value: 0xFADECAFE
- Expected result: 0xCAFEAFFE
- Correction: modify last 4 bytes of checksummed region

**ADD16:**
- Sum of 16-bit words extracted from 32-bit dwords
- Initial/expected values same as ADD32
- Correction: modify last 4 bytes

### Two-Pass Correction Strategy

1. **Pass 1** — Fix ADD32/ADD16 blocks (simple arithmetic, modify trailing bytes)
2. **Pass 2** — Fix CRC32 blocks using GF(2) matrix solving for exact patch value

### CVN (Calibration Verification Number)

The CVN is a CRC32 checksum over specific memory regions (typically ASW + Dataset) that
OBD-II diagnostic tools report. After calibration changes, the CVN must be restored to
match the original to avoid detection.

**Dynamic discovery approach** (from ConnorHowell/medc17-checksum-tool):
1. Scan binary for CVN config structure (DS0 marker pattern)
2. Extract actual memory regions from structure
3. Calculate optimal patch point within CVN range but outside checksum-critical areas
4. Use GF(2) solving to find 4-byte patch value producing the target CVN

### EEPROM Checksum

Two distinct CRC generation schemes exist:
- **TC1766 generation** — for MED17.5.x family
- **TC1793 generation** — for newer/larger processor variants

The EEPROM CRC uses the TriCore's internal CRC32 hardware:

```
CS1 Algorithm:
  data from: 0x04
  length: 0x7C
  CS calculated with TriCore internal CRC32, low half word
  Initial value = block ID
```

### RSA / TPROT

TPROT (Tuning Protection) is Bosch's anti-tamper system:
- Many older variants use RSA with public exponent e=3 **without proper PKCS#1 v1.5 padding verification**
- This is vulnerable to the **Bleichenbacher attack** — computing the cube root of the hash to forge a signature
- **Newer variants** have fixed bootloaders and reject forged signatures
- ECUs with high TPROT versions (e.g., MED17.5.5, MED17.1.1) may resist bench access

---

## Immobilizer (IMMO) System

### VAG Immobilizer Generations

| Generation | Also Known As | Data Stored in ECU | Key Fields |
|-----------|---------------|-------------------|------------|
| WFS4 | Immo4 | VIN, CS, MAC, PIN | 4th gen, PIN-based |
| WFS5 | Immo5 | VIN, CS, MAC, Power Class | 5th gen, no PIN |
| WFS6 | Immo6 | VIN, Encrypted VIN, MAC, Power Class, FAZIT | 6th gen, FAZIT-based |

**Terminology:**
- **CS** = Component Security (cryptographic binding between ECU and cluster/key)
- **MAC** = Message Authentication Code
- **Power Class** = engine power rating code (must match between donor/original for cloning)
- **FAZIT** = authorization identification (WFS6 only)

### IMMO Data Location

IMMO data lives in **both** EEPROM (DFLASH) and flash (PFLASH):

| Approach | Modifies | Pros | Cons |
|----------|----------|------|------|
| IMMO-OFF in EEPROM | DFLASH dump | Simpler, well-documented | Needs EEPROM read capability |
| IMMO-OFF in FLASH | PFLASH dump | Works with OBD-read files | More complex, variant-specific |

**Supported EEPROM file sizes:** 32KB, 64KB, 128KB
**Supported FLASH file sizes:** 1028KB, 1504KB, 2048KB, 4096KB

### IMMO Delete Methods

**EEPROM method:**
- Read EEPROM via bench/boot tools
- Locate IMMO status bytes and zero/modify them
- Correct EEPROM checksum
- Write back modified EEPROM

**Flash method:**
- Read full flash via bench/boot
- Modify IMMO validation routine or status flags in calibration area
- Correct all affected checksums (block CRC + EEPROM CRC)
- Write back

### Critical Constraints

- **Cannot clone between different IMMO generations** (WFS4 ↔ WFS5 = incompatible)
- **Power Class must match** for ECU cloning (WFS5/WFS6)
- **SHE (Secure Hardware Extension)** on some newer ECUs stores CS in hardware — extraction impossible
- After IMMO delete, the immobilizer dashboard light may still flash but the ECU will start regardless

---

## Lambda / O2 Sensor & Catalyst Patches

### What Gets Patched

For post-catalyst O2 deactivation (decat/sports cat installs), multiple calibration
items must be modified:

1. **Lambda sensor enable flags** — per-bank on/off switches for post-cat sensors
2. **Catalyst monitor enable** — disables the cat efficiency diagnostic routine
3. **DTC mask** — prevents P0420/P0430 codes from being stored
4. **Heater circuit monitor** — prevents P0141 (heater circuit fault) on disconnected sensor

### Known Address Examples (variant-specific!)

From ecuedit.com community data (specific to one MED17 variant):
```
Lambda Sensor Deactivation #1:  0x55960  (1×1, 1=on 0=off)
Lambda Sensor Deactivation #2:  0x55961  (1×1, 1=on 0=off)
Catalytic Converter Diagnosis:  0x55965  (1×1, 1=on 0=off)
Lambda Sensor Deactivation #1:  0x55972  (1×1, 1=on 0=off)
```

**WARNING:** These addresses are specific to ONE software version. Every different
SW version has different addresses. The tool must either:
- Use DAMOS/A2L definitions to locate parameters by name
- Use pattern matching to find the enable/disable codewords
- Maintain a database of known SW version → address mappings

### Related DTCs

| DTC | Description | What Triggers It |
|-----|-------------|-----------------|
| P0420 | Catalyst Efficiency Below Threshold (Bank 1) | Cat removed or failed |
| P0430 | Catalyst Efficiency Below Threshold (Bank 2) | Bank 2 cat issue |
| P0140 | O2 Sensor No Activity (B1S2) | Post-cat sensor disconnected |
| P0160 | O2 Sensor No Activity (B2S2) | Post-cat sensor disconnected |
| P0141 | O2 Sensor Heater Circuit (B1S2) | Heater circuit open/failed |
| P0138 | O2 Sensor Circuit High Voltage (B1S2) | Sensor fault |
| P0139 | O2 Sensor Circuit Slow Response (B1S2) | Sensor degraded |

### Approach for TriCoreTool

Two-tier strategy:
1. **DTC masking** — locate the DTC configuration table and disable specific entries
2. **Functional disable** — locate and flip the codeword/enable bytes for lambda monitoring

Both require checksum correction after modification.

---

## Tunable Map Categories

The MED17 calibration area contains maps for:

### Fueling
- Injection angle / timing
- High-pressure fuel pump targets
- Low-pressure fuel pump control
- Fuel corrections (enrichment, decel cutoff)
- Lambda control targets (pre-cat)

### Ignition
- Ignition advance timing (base maps)
- Ignition advance corrections (temperature, altitude, knock)
- Dwell time
- Knock control thresholds and retard

### Boost / Airflow
- Boost pressure targets
- Wastegate duty cycle / position
- Wastegate PID controller gains
- Maximum air charge (load limit)
- MAF sensor corrections
- MAP sensor calibrations
- Throttle control

### Limiters
- Maximum RPM (rev limiter)
- Vehicle speed limiter (Vmax)
- Engine torque limiters
- Torque request curves
- Torque monitoring thresholds
- Gearbox protection torque limits

### Cam / VVT
- Variable intake camshaft timing
- Variable exhaust camshaft timing

---

## DTC (Diagnostic Trouble Code) Management

### Internal DTC Architecture

MED17 ECUs separate DTC logic across multiple internal layers, making it more complex
but also more flexible than older Bosch ECUs:

1. **DTC Table** — master list of all fault codes the ECU knows about
2. **DFC (Diagnostic Fault Check)** — individual monitoring routines that detect faults
3. **DFC Mask / DFC OFF Mask** — bitmask controlling how each DFC behaves:
   - Store DTC + illuminate MIL
   - Store DTC but MIL OFF
   - Do NOT store DTC, MIL OFF (fully disabled)
4. **DFC Behavior Mask** — additional behavior flags per DFC
5. **DFES (Diagnostic Fault Event Storage)** — class assignment linking each DFC
   to a fault event management strategy
6. **DFES_Cls.DFC_xxx** — calibration labels assigning fault class to each DFC

### DTC Removal Approach

**CRITICAL:** There is no universal standard for DTC mask values across MED17 variants.
Each software version uses different offsets and potentially different mask encodings.

The correct approach requires:
1. Locate the DTC table in the calibration area (use DAMOS/A2L if available)
2. Find the corresponding DFC Mask table (often nearby in flash)
3. Find the DFES class assignment table
4. Modify only the specific DFC Mask entries for target DTCs
5. Do NOT zero entire DTC tables — this can cause P0601 (internal memory error)

**Finding DTC tables without DAMOS:**
- DTC tables have a recognizable shape in 2D view (WinOLS) — stepped patterns
- The P-code values (e.g., 0x0420 for P0420) appear in the table in encoded form
- Starting point of the table is critical — wrong alignment breaks everything

### Common DTC Groups for Patching

| Group | DTCs | Use Case |
|-------|------|----------|
| Post-cat lambda | P0140, P0160, P0141, P0161 | O2 sensor delete |
| Catalyst monitor | P0420, P0430 | Decat / sports cat |
| SAI (secondary air) | P0410, P0411, P0412 | SAI delete |
| EGR | P0401, P0402 | EGR delete |
| EVAP | P0441, P0455, P0456 | EVAP delete |
| GPF/OPF | P2463 | Gasoline particulate filter |

---

## Torque Monitoring System

### Overview

MED17/EDC17 ECUs implement a **torque monitoring function (MoF)** that cross-checks
the requested engine torque against what's actually being produced. If values deviate
beyond calibrated thresholds, the ECU enters limp/safe mode.

This is the #1 issue tuners encounter: maps look correct, checksums pass, but the
car enters safe mode under load because the torque monitoring detects inconsistency.

### Architecture

The monitoring area occupies a **small section near the beginning of the calibration area**.
It contains duplicate/shadow versions of critical maps:
- Torque limit maps (MoF copies)
- Air charge limit maps (MoF copies)
- These must match or exceed the main tuning maps

### MoF Checksum

The torque monitoring area has its own **separate checksum** distinct from the main block
checksums. This is important:
- WinOLS and many flashers do NOT calculate the MoF checksum
- If the MoF checksum is wrong, the ECU may reboot or enter safe mode
- The MoF checksum must be corrected after any modification to monitoring maps

### Handling Torque Monitoring When Tuning

Two approaches:
1. **Match MoF maps** — increase the MoF shadow maps to match or exceed tuned values
2. **Disable MoF** — modify the monitoring threshold/enable flag to prevent limp mode

Approach 1 is safer and preserves the safety function. Approach 2 is simpler but
removes a layer of engine protection.

---

## TPROT (Tuning Protection) & RSA Signatures

### Overview

TPROT is Bosch's anti-tamper system that prevents unauthorized firmware modification
via OBD. It consists of:

1. **TPROT status bytes** — flag in flash indicating protection level
2. **RSA signature blocks** — cryptographic signatures over firmware blocks
3. **OTP (One-Time Programmable) sectors** — hardware fuses for permanent lockdown

### RSA Implementation Details

Many older MED17/EDC17 ECUs use RSA with public exponent **e=3** and verify signatures
using a PKCS#1 v1.5 implementation that **does not properly check right-justification
of the hash within the padding**. This makes them vulnerable to the **Bleichenbacher '06
signature forgery attack**:

- The forger constructs a value that is a perfect cube
- The cube root of this value produces valid-looking PKCS#1 padding
- The bootloader accepts this as a valid signature
- No private key or modulus is needed — only the hash algorithm and key size

**Practical impact:** On vulnerable ECUs, the RSA signature can be forged after
modifying firmware, allowing OBD flashing of modified calibrations.

### TPROT Bypass (Bench Method)

For ECUs where OBD is locked by TPROT:
1. Read full flash in boot mode
2. Locate TPROT status bytes (often near the beginning of flash)
3. A common pattern: find hex `3C2B` near the start, replace with `0000`
4. Flash modified file back in boot mode
5. OBD flashing of calibrations is now possible

**WARNING:** This is variant-specific. Not all ECUs use the same TPROT byte pattern.
Newer ECUs with updated bootloaders or high TPROT versions may not be bypassable.

### TPROT Version Impact

| TPROT Version | Access Level | Notes |
|--------------|--------------|-------|
| Low (1-3) | OBD read/write possible | Older ECUs |
| Medium (4-6) | OBD read only, bench write | Common on 2009-2014 |
| High (7+) | Bench/boot only | MED17.5.5, MED17.1.1 etc. |

---

## VAG Firmware File Formats

### SGO / FRF / ODX

VAG factory firmware uses containerized formats:

| Format | Description |
|--------|-------------|
| **SGO** | Factory flash container used by VAS/ODIS (older format) |
| **FRF** | Factory flash container (newer VAG standard) |
| **ODX** | ASAM ODX diagnostic container |
| **SOX** | Compressed/signed variant |

These containers wrap the raw binary firmware plus metadata (SW version, HW compatibility,
checksum info). Tools like AARK Kommander can convert between container and raw binary formats.

**Key point:** The RSA signature is embedded by Bosch during manufacturing — it's baked
into the SGO/FRF container. ODIS doesn't verify RSA during flash; it trusts the container.
So the TPROT/RSA issue only affects third-party OBD flashers.

---

## Binary Analysis & RE Tooling

### Ghidra

Ghidra has a **native TriCore processor module** — this is the primary disassembly tool.

**Setup:**
1. Import binary with base address `0x80000000` (PFLASH cached)
2. Select "Tricore" processor family
3. Run auto-analysis
4. Start from interrupt vector table and string references

### Map Recognition Patterns

A typical 2D map lookup in TriCore follows:
1. Load X-axis breakpoint array
2. Binary search for input value position
3. Calculate fractional position between breakpoints
4. Repeat for Y-axis
5. Bilinear interpolation across four nearest cells

### Community Resources

- **WinOLS** — commercial map editor, industry standard (with Bosch plugins)
- **TunerPro** — free map editor, supports XDF definitions
- **DAMOS / A2L files** — Bosch calibration definition files (map names, addresses, scaling)
- **nefariousmotorsports.com** — community forum with TriCore RE discussions
- **ecuedit.com** — tuning community with variant-specific patch info
- **MHH Auto** — large ECU tuning forum

---

## Firmware Access Methods

### OBD (least invasive)
- Read calibration data through diagnostic port
- Limited to calibration area on most variants
- Increments ECU reprogramming counter
- Blocked by TPROT on many 2009+ ECUs

### Bench Mode (via CAN)
- Direct CAN connection to ECU on bench
- 12V + GND + IGN + CAN-H + CAN-L
- Requires bench cable and J2534 interface
- Does NOT increment reprogramming counter

### Boot Mode (BSL)
- Physical access to PCB required
- Solder to BSL test points on board
- UART-based serial protocol
- Full flash + EEPROM access
- BSL password protection on newer variants (8-byte password)
- Does NOT increment reprogramming counter

### JTAG (debug interface)
- OCDS (On-Chip Debug Support) standard
- Requires debug probe (Lauterbach TRACE32, PLS UDE, etc.)
- Full memory access if interface not locked
- Most expensive tooling option

---

## File Format Notes

### Flash Dump Sizes (expected)

| Processor | Expected PFLASH Size | Expected EEPROM Size |
|-----------|---------------------|---------------------|
| TC1766 | 1,504 KB (1,540,096 bytes) | 32 KB (32,768 bytes) |
| TC1767 | 2,048 KB (2,097,152 bytes) | 64 KB (65,536 bytes) |
| TC1796 | 2,048 KB (2,097,152 bytes) | 128 KB (131,072 bytes) |
| TC1796+EXT | 4,096–6,144 KB | 128 KB |
| TC1797 | 4,096 KB (4,194,304 bytes) | 64 KB (65,536 bytes) |
| TC1782/84 | 2,560 KB (2,621,440 bytes) | 128 KB (131,072 bytes) |
| TC1793/98 | 4,096 KB (4,194,304 bytes) | 192 KB (196,608 bytes) |

### Identification Strings

ECU firmware contains ASCII strings for identification, typically including:
- Bosch hardware number (e.g., `0261201378`)
- Bosch software number
- VAG part number (e.g., `06J 906 026 FL`)
- VAG software version

These can be found by scanning for printable ASCII runs in the binary.

---

## Successor Platform: Bosch MG1 / MD1

The generation after x17 uses:
- **Motorola/NXP MPC5777** or **Infineon Aurix TC2xx** (second-gen TriCore)
- Designation: MD1 (diesel), MG1 (gasoline)
- Different memory maps and access methods
- More complex security (HSM, secure boot)
- TriCoreTool may expand to cover these in the future

---

## Community Open-Source Tools Reference

### EliasTuning (github.com/orgs/EliasTuning)

| Repo | Purpose | Key Insight for TriCoreTool |
|------|---------|---------------------------|
| **GlobalsFinder** | Ghidra headless automation for MED9/MED17. Imports at 0x80000000 with `tricore:LE:32:tc179x`, disassembles, finds A0/A1/A8 global regs via decompiler. | Algorithm for automatic calibration base address discovery. |
| **A2L-Transfer** | 8-step pipeline: Ghidra import → BinDiff → transfer A2L definitions between SW versions. | DAMOS portability across firmware revisions. |
| **A2L-Convert** | A2L parser → JSON → C headers. Maps Bosch internal types (KwUb, KwSw, KwWU16) to C types. | A2L ingestion for map address extraction. |
| **MED9-Patches** | JSON patch format: `{addr, value_old, value_new, comment}` with base address 0x00400000 subtraction. | Clean interoperable patch format. Codeword names in comments (e.g. `CWLDANZ`). |
| **PQ35-ClusterSimulator** | CAN message generator for PQ35 clusters: Motor_1/2/5, Bremse1/2, Getriebe2, BSG_Kombi. | Directly useful for swap bench testing — feed fake CAN to keep MED17 happy. |
| **KWP2000-CAN** | KWP2000 diagnostic protocol over CAN with J2534 support. | Complementary to KWPBridge (K-line KWP1281). |

### fknbrkn (github.com/fknbrkn)

| Repo | Purpose | Key Insight |
|------|---------|-------------|
| **IDA-PRO---MED17-python-script** | Most complete MED17 IDA automation. Versions for IDA 7.4+, 8, 9. Full global register resolution chain: `fillGlobalRegs()` → `directLinks()` → `indirect()` → `find_a9()` → `secondLayerLinks()` → `load_a2l()`. | The algorithm for Layer 3 automatic map discovery. A0/A1/A8/A9 resolution via `movh.a` (opcode 0x91) + HIS/LOS pair scanning. A9 special methods for pointer-table base. |
| **med17-CALLA-instrtuction-calculator** | TriCore `CALLA` instruction encoder for code injection patches. | Needed when writing custom code into 0xFF free space (like MED9 boost gauge patch). |

### TracqiTechnology/MxT (ME7Tuner)

Most complete open-source ME7/MED17 calibration tool. Kotlin/Compose Desktop.

**Key technical details:**
- ME7→MED17 map name mapping: KFMIOP→KFLMIOP, KFMIRL→KFLMIRL (confirmed in code)
- DS1 tunes reduce KFLMIOP/KFLMIRL to scalar — auto-detected, switches UI mode
- MED17 dual injection: KRKTE_PFI + KRKTE_GDI, TVUB_PFI + TVUB_GDI
- Adaptive VE model replaces static KFURL/KFPBRK (fupsrls_w ≈ 0.091 for 2.5T)
- Bundled XDF + stock BIN for 6 MED17.1.62 (RS3/TT-RS) SW versions
- ScorpionEFI log parser for MED17 (vs ME7Logger for ME7)
- Optimizer: 3-phase boost control → VE model → intervention check

### ConnorHowell/medc17-checksum-tool (now private/deleted)

Referenced in community discussions. Key algorithms preserved in TriCoreTool:
- CRC32 with GF(2) Gaussian elimination (not brute-force)
- RSA Bleichenbacher e=3 signature forging for TPROT blocks
- CVN dynamic discovery via DS0 marker pattern
- Known gaps: sync blocks, variant datasets (0x80), MoF checksum

---

## TriCore Global Register Architecture

From fknbrkn's IDA script and EliasTuning's Ghidra scripts, the MED17 firmware
uses four global address registers as base pointers:

| Register | Typical Use | How to Find |
|----------|------------|-------------|
| **A0** | Calibration data base | `movh.a a0, #HIS` + `lea a0, [a0]LOS` near boot |
| **A1** | Pointer table base (map index) | Same pattern as A0 |
| **A8** | RAM / runtime data base | Same pattern, address in 0xC0/0xD0 range |
| **A9** | Secondary pointer table | Hardest to find — fknbrkn uses 4 fallback methods |

**Finding global registers in raw binary (no disassembler needed):**
1. Scan for byte `0x91` (TriCore `movh.a` opcode)
2. Extract the register field and 16-bit immediate (HIS value)
3. Check the next instruction for `lea` combining with LOS value
4. `base_address = (HIS << 16) + LOS`
5. All `[reg]offset` accesses in the firmware are `base_address + offset`

This is the key to Layer 3 automatic map discovery — once you know A0 and A1,
every calibration reference in the entire ROM can be resolved to an absolute address.

---

## Confirmed Binary Analysis Results

### 06J906026AF (MED17.5, CCTA 2.0TSI, SW CB.02.04.03)

**Source files analyzed:**
- KTag bench reads: owner car + eBay donor (identical firmware, 77-byte IMMO diff)
- WinOLS Stage 1 tune (397321)
- WinOLS Stage 1 + Vmax tune (397321)

**Confirmed map addresses (3-point validated):**

| Map | Address | Format | Stock → Tuned |
|-----|---------|--------|--------------|
| Speed limiter (Vmax) | 0x06318A | uint16 LE, km/h×100 | 20120→27500 (Stage1), 32000 (Vmax) |
| Torque limiter primary | 0x04056C | 17×uint16, stride 16 | 3300→4200 Nm×10 |
| Torque limiter MoF shadow | 0x05AB40 | 17×uint16, stride 16 | MUST match primary |

**High-confidence candidates:**
- KFMIRL/KFMIOP: 0x04D49C (68 bytes)
- KFZW ignition: 0x050E79 (120 bytes)
- Boost/fill target: 0x05A2A6 (16pt, stride 24)
- Ignition temp-comp: 0x05A51E (13×6 2D)
- Knock correction: 0x05D4E1 (173 bytes)
- Wastegate duty (×8 temp groups): 0x05F768–0x06040F

**EEPROM IMMO analysis:**
- 32KB WFS4: 189 bytes changed in IMMO OFF, at 0x80-byte repeating intervals
- 128KB WFS5 (1K0907115AL): 147 bytes, all 0xB2→0xBF at offset 0x__8A per block
- VIN locations: 0x0000A0/0x000120/0x0001A0 (3 copies, eBay unit)
- VAG PN in EEPROM: 0x000315/0x000328


---

## Large Binary Collection Analysis (1798 Original VW Files)

Scanned 772 TriCore-sized files from a bulk VW original firmware collection:
- 157 gasoline (TSI/TFSI/FSI) — our primary targets
- 597 diesel (TDI) — EDC17 variants, future expansion
- 18 other/unclassified

### Cross-Variant Scanner Validation

Tested Layer 2 pattern scanner against 12 unknown gasoline binaries:

| ECU | Model | Size | Torque Pairs Found | Speed Limiter Candidates |
|-----|-------|------|--------------------|------------------------|
| MED17.5 | Golf GTI 2.0 TSI (×3) | 1504KB | 2 (high conf) | 10-14 |
| MED17.5 | Passat 1.8 TFSI | 1504KB | 2 (high conf) | 10 |
| MED17.5.5 | Golf 1.4 TSI | 1504KB | 0 | 12 |
| MED9/ME7 | Golf5 2.0 TFSI (×4) | 2048KB | 0 | 0-1 |
| TC1797 | Golf 1.4 TSI | 4096KB | 0 | 0 |

**Key findings:**
1. Torque limiter pair detection generalizes across MED17.5 SW versions
2. 2048KB "TFSI" files from 2005-2007 are MED9.1 (MPC5xx), not MED17 — scanner
   correctly produces no TriCore matches for non-TriCore firmware
3. MED17.5.5 (1.4 TSI) has different torque limiter structure — may not use
   17-point stride, needs separate fingerprint
4. 4096KB TC1797 files need different search ranges (larger calibration area)

### File Size → ECU Platform Disambiguation

WARNING: 2048KB can be either TC1796 (MED17.1) or MPC5554 (MED9.1).
Must check for "MEDC17" string to distinguish. Files without this string
at expected offsets are likely MED9/ME7 era despite matching flash size.


---

## 1798-File VW Firmware Collection Analysis

Extracted from `Original_VW.zip` — 1798 firmware dumps across all VW/Audi platforms.

### TriCore-sized files: 772 total
- **157 gasoline** (TSI, TFSI, FSI)
- **597 diesel** (TDI, BiTDI)
- **18 unclassified** (missing engine type in filename)

### File size → processor mapping:
| File Size | Processor | PFLASH | Count | Notes |
|-----------|-----------|--------|-------|-------|
| 1,540,096 | TC1766 | 1504KB | ~50 | MED17.5, MED17.5.5, ME17.5.6 |
| 2,097,152 | TC1796 OR MPC5xx | 2048KB | ~600 | MED17.1 OR MED9.1 — must check for "MEDC17" string |
| 2,621,440 | TC1782? | 2560KB | ~5 | Rare variant |
| 4,194,304 | TC1797/TC1793 | 4096KB | ~20 | MED17.1.6, MED17.1.62 etc. |

### Critical disambiguation: 2048KB files
2048KB files can be either:
- **MED17.1** (TC1796, TriCore) — contains "MEDC17" string
- **MED9.1** (MPC5554, PowerPC) — does NOT contain "MEDC17"
Must check binary content, not just file size, to determine architecture.

### Scanner validation across collection (12-file gasoline sample):
- MED17.5 files (TC1766, 1504KB): torque pairs found in 4/5 files, correct
  variant ID, 10-14 speed limiter candidates
- MED9.1 files (MPC5xx, 2048KB): correctly produced no TriCore matches —
  `identify_rom` returned "?" confirming non-MED17
- TC1797 4096KB files: scanner search ranges need expansion (currently
  limited to 0x30000-0x70000 for torque, 0x50000-0x80000 for speed)

### Cross-VAG-PN Address Shift Analysis (MED17.5 Gasoline)

Torque limiter addresses across 5 MED17.5 files with different VAG PNs:

| VAG PN | SW Version | Torque Primary | Torque Shadow | Vmax |
|--------|-----------|----------------|---------------|------|
| 06J906026AF | CB.02.04.03 | 0x04056C | 0x05AB40 | 0x06318A |
| 06J906026B | CB.02.04.03 | 0x040518 | 0x050FB8 | — |
| 06J906026ER | CB.02.08.01 | 0x0404D0 | 0x05C9F0 | — |
| 1K0907115AA | unknown | 0x0404D6 | 0x05D43E | 0x072F80 |
| 1K0907115AA | CB.02.04.03 | 0x04043E | 0x05EBF8 | — |

**Critical insight: addresses shift between VAG PNs even on the same SW version.**
- Primary torque: 0x04043E–0x04056C (~300 byte spread)
- Shadow torque: 0x050FB8–0x05EBF8 (~56KB spread!)
- Speed limiter: 0x06318A vs 0x072F80 (64KB apart)

**But the structural pattern is invariant:**
- ALL files have 17-point, 16-byte stride torque limiter
- ALL files have a matching MoF shadow copy
- Primary is always in 0x040xxx range
- Shadow is always in 0x05xxxx range

This confirms that **Layer 2 pattern matching (structural fingerprints) is the
correct approach for unknown binaries**, not absolute address lookup. Layer 1
(known profiles) works only for exact VAG PN + SW version matches.


---

## 1798-File VW Collection Analysis

### Collection Inventory

| Flash Size | CPU | File Count | Notes |
|-----------|-----|-----------|-------|
| 1504KB | TC1766 | 13 | 5 MED17.5, 4 MED17.5.5, 4 unknown/diesel |
| 2048KB | TC1796/MPC5xx | 742 | Mix of MED17.5(.5), MED9.5, EDC17, and unknown |
| 4096KB | TC1797 | 15 | Crafter/Golf/Touareg, mostly diesel |
| 512KB | ME7/older | 487 | Pre-TriCore files, not in scope |
| Other | Various | 541 | Various sizes, includes DSG, older ECUs |

### Gasoline MED17 Files (37 confirmed)

**MED17.5 (2.0TSI EA888 / 1.8TSI):** 06J906026xx — Golf GTI, Passat, Scirocco R, Tiguan
**MED17.5.5 (1.4TSI EA111):** 03C906016xx / 03C906027xx — Golf, Scirocco, Tiguan
**MED17.5.1 (1.8TSI):** 03C906032C — Touran

### Scanner False Positive Analysis (Speed Limiter)

Mass scanning of 37 MED17 gasoline files revealed ~15x false positive rate.
Key false positive patterns:

- Values at 0x067740 (214.8), 0x0678D0 (156.4), 0x067B14 (248.7),
  0x067B54 (169.0) appear at the SAME address across 5+ files with SAME value.
  These are firmware structural constants, not calibration data.
- The confirmed speed limiter (201.2 km/h at 0x06318A in 06J906026AF)
  does NOT appear in any other file — confirms addresses shift between SW versions.
- Torque limiter addresses (0x04056C, 0x05AB40) also do NOT match across
  different SW versions — values at those addresses in other files are random.

**Conclusion:** Fixed addresses are useless across SW versions. Pattern matching
must rely on structural fingerprints (surrounding context), not absolute offsets.
Cross-file frequency filtering can eliminate false positives: if the same (addr, value)
pair appears in many unrelated SW versions, it's structural code, not calibration.

### VAG Part Number Families in Collection

| PN Family | ECU Variant | Engine | Count |
|-----------|-------------|--------|-------|
| 06J906026xx | MED17.5 | 2.0TSI/1.8TSI EA888 | ~11 |
| 03C906016xx | MED17.5.5 | 1.4TSI EA111 | ~14 |
| 03C906027xx | MED17.5.5 | 1.4TSI EA111 (newer) | ~8 |
| 03C906056xx | MED9.5 | 1.6FSI/2.0FSI | ~21 |
| 06F906056xx | MED9.5 | 2.0FSI | ~2 |
| 04E906016xx | MED17.1.1? | 1.4TSI EA211 (TC1797) | ~2 |


---

## Layer 3 Findings — MED17.5 Calibration Access Pattern

**Key discovery:** MED17.5 firmware does NOT use direct PFLASH addressing for
calibration data. Scanning the entire ASW code area finds ZERO movh.a instructions
with HIS values pointing to the calibration area (0x8004xxxx-0x8008xxxx).

**Implication:** Calibration data is accessed through RAM-based pointers:
1. At boot, cal data is copied from PFLASH (0x80040000+) to RAM (0xD0xxxxxx)
2. Global registers (A0 at ~0xCCFFFFA0) point to RAM, not PFLASH
3. All runtime cal access is `ld [A0 + offset]` where A0 → RAM

This means Layer 3 in pure Python WITHOUT a disassembler cannot directly find
calibration addresses. The RAM→PFLASH mapping is needed, which requires tracing
the boot copy routine.

**Practical consequence:** Layer 2 (structural fingerprinting) is the primary
automatic detection method for raw binaries. Layer 3 requires Ghidra or IDA
as a prerequisite — the TriCore decoder module can be used WITH Ghidra scripts
(EliasTuning/GlobalsFinder or fknbrkn/IDA-PRO) to enhance the disassembly, but
cannot replace them for cold-start map discovery.

**The fknbrkn approach works because:** IDA has already distinguished code from
data. When fknbrkn scans for `idc.get_wide_byte(line) == 0x91`, it only fires
on bytes that IDA knows are the first byte of an instruction. Our raw scanner
sees 8310 "movh.a a0" candidates in the binary — almost all are data bytes that
happen to equal 0x91.

---

## EDC17 Diesel Analysis (from Andrew's Bins collection)

9 EDC17 diesel binaries scanned (VW Passat, Tiguan, Golf, Jetta, T5, Crafter,
Touareg, Audi A4). All are 2048KB (TC1796).

**Key findings:**

1. **Variant identification**: 7/9 identify as "MED17.1" — the EDC17CP14 shares
   the same TriCore variant string detection. T5 and Crafter (EDC17C46/CP20)
   have unknown variant strings not in our database.

2. **Checksum structure**: All files have 2-3 checksum blocks. Mostly 3/3 valid.
   Same ConnorHowell algorithm works for verification. Diesel uses the same
   Bosch block structure as gasoline.

3. **Speed limiters**: Only found in commercial vehicles (T5 and Crafter):
   - 0x04013C = 163.8 km/h — commercial vehicle EU speed limiter
   - 0x040154 = 245.8 km/h — secondary/unrestricted limiter
   Passenger car diesels (Passat, Golf, Jetta, Touareg) have ZERO speed limiter
   hits — diesel car limiters likely use injection quantity cutoff, not a
   simple km/h threshold value.

4. **Torque limiters**: ZERO high-confidence torque pairs across all files.
   Diesel engines don't use the 17-point stride-16 pattern. Torque limiting
   in diesel ECUs is done via injection quantity maps (KFMIRE/KFMIOP),
   rail pressure limiters, and boost pressure caps — completely different
   from the gasoline turbo torque limiter structure.

5. **Practical implication**: TriCoreTool's scanner fingerprints are
   gasoline-specific. EDC17 diesel tuning would require different fingerprints
   for injection quantity maps, rail pressure limiters, EGR maps, and DPF
   regeneration parameters. The checksum correction works unchanged.

**EDC17 sub-variants seen:**

| VAG PN | Vehicle | Engine | EDC17 Variant |
|--------|---------|--------|---------------|
| 03L906022G | Tiguan/Golf6 2.0 TDI | CBAB/CBDB | EDC17CP14 |
| 03L906022BL | Passat 2.0 CR 140HP | CBAB | EDC17CP14 |
| 03L906022BM | Passat 2.0 TDI 170HP | CBBB | EDC17CP14 |
| 03L906022J | Jetta 2.0 TDI CBEA | CBEA | EDC17CP14 |
| 070906016EB | T5 2.5 TDI 174HP | BPC | EDC17CP20? |
| 074906032AT | Crafter 2.5 TDI | CECA | EDC17C46? |
| 7L0907401H | Touareg 3.0 TDI V6 | CASA | EDC17CB02 |
| 8K0907401EV | Audi A4 3.0 TDI 233HP | ASB | EDC17CP04 |

---

## EDC17 Diesel Support — Findings from 11-File Batch Scan

**Tested files:** VW Passat/Tiguan/Golf6/Jetta 2.0 TDI (EDC17CP14), Audi A4
2.0/3.0 TDI, VW Touareg 3.0 V6, Audi Q7, VW Crafter/T5 2.5 TDI.

### Block Structure Differences (Gasoline vs Diesel)

| Feature | MED17.5 (Gasoline) | EDC17CP14 (Diesel) |
|---------|--------------------|--------------------|
| Cal area | 0x040000-0x07FFFF | 0x1A0000-0x1FFFFF |
| ASW size | ~256KB | ~1.4MB |
| Variant DS | None | 0x180000-0x19FFFF |
| Bosch blocks | 8 (full dump) | 7 (full dump) |
| Checksum structures | 13 | 12 |
| Speed limiter | 0x06xxxx (Pattern A) | 0x1Dxxxx-0x1Exxxx (Pattern B) |
| Torque control | 17-pt stride-16 table | Injection quantity maps |

### Diesel Speed Limiter Findings

All 5 tested 2.0 TDI EDC17CP14 binaries have Pattern B (doubled-value)
speed limiters at 200.0 km/h. Addresses vary per SW version:

| VAG PN | Address | Value |
|--------|---------|-------|
| 03L906022BL | 0x1E60FC | 200.0 km/h |
| 03L906022BM | 0x1E4FD8 | 200.0 km/h |
| 03L906022G (Tiguan) | 0x1E36C4 | 200.0 km/h |
| 03L906022G (Golf6) | 0x1E5674 | 200.0 km/h |
| 03L906022J (Jetta) | 0x1DCF40 | 200.0 km/h |

Same PN (03L906022G) can have different addresses if SW version differs.

### Crafter/T5 2.5 TDI
These are NOT TriCore/EDC17 — they're older EDC16 (no Bosch blocks found,
zero checksums). Speed limiter candidates are false positives in non-TriCore data.

### Checksum Correction
ConnorHowell's tool works correctly on diesel EDC17 — verified 12/12 valid
on the Audi A4 full dump (2176KB = PFLASH + EEPROM).

---

## SGO Container Format — Fully Decoded

### Structure
```
SGML Object File    (17 bytes, plaintext magic)
Header fields       (LE uint32 at fixed offsets: 0x29=metastart, 0x2D=sgolen)
XOR 0xFF metadata   ([SOURCE], [CHECKSUM], [FORMAT], [START_ADDRESS], [END_ADDRESS])
Flash segments      (N sections, each with descriptor + BCB-compressed blob)
```

### Flash Segment Descriptor (25 bytes)
```
Offset  Size  Field
0x00    3B    Flash address (BE uint24)
0x03    1B    Crypt flag (1=BCB+XOR, 0x11=BCB+XOR with flag 2)
0x04    3B    Decompressed length (BE uint24)
0x07    3B    Erase start (BE uint24)
0x0A    3B    Erase end (BE uint24)
0x0D    3B    Prog start (BE uint24)
0x10    3B    Prog end (BE uint24)
0x15    4B    Compressed blob length (LE uint32)
0x19    ...   BCB-compressed data
```

### BCB Type1 Compression Algorithm
1. Strip to `\x1A\x01` marker
2. XOR-decode with key (auto-cracked via byte frequency analysis)
3. Parse 2-byte big-endian block headers: `bits[15:14]=flag, bits[13:0]=length`
   - Flag 0: literal — copy next N bytes verbatim
   - Flag 1: RLE — repeat next byte N times
   - Flag 2: back-reference — copy N bytes from output[-offset] (2-byte BE offset follows)
   - Flag 3: end marker — next 3 bytes are 24-bit additive checksum
4. Back-reference copies byte-by-byte (allows overlapping, like LZ77)

### Known BCB XOR Keys
| Key | ECU Types | Source |
|-----|-----------|--------|
| `BiWbBuD101` | MED17.5, ME17.5.6, EDC17CP14 | Auto-cracked, universal |
| `CodeRobert` | 1K0907115 (Audi TT/A3) | Auto-cracked from section 4 |

### FlashDaten Extraction Results
- **32/32 SGO files extracted** (16 CCTA + 14 07K + 2 1K0)
- All checksums valid after extraction
- Two flash sizes: 1,540,096B (TC1766) and 2,097,152B (TC1796)
- SGO files from FlashDaten DVD: `Flashdaten_Volkswagen_20201020_op5fy`
- 82 CCTA SGOs and 74 07K SGOs available in full FlashDaten set

---

## Context-Fingerprint Speed Limiter — Cross-Version Analysis

### The Problem
Speed limiter addresses shift between firmware SW versions. Across 32 files,
we found **18 unique addresses**. Hard-coding addresses is impossible for a
tool that handles arbitrary firmware.

### The Solution
The byte pattern *following* the speed limiter value is stable across versions.
We call this "context fingerprint" matching (Pattern C).

### Confirmed Context Tails
| Tail Bytes | Description | Files Matched |
|---|---|---|
| `06 00 06 00 B8 0B` | Standard limiter (6, 6, 3000 RPM) | 22/32 |
| `00 00 00 00 C1 07` | 07K variant (0, 0, 1985 RPM) | 10/32 |
| **Total** | | **32/32** |

### Speed Limiter Values by Market
| Value | Market | Example PNs |
|---|---|---|
| 190.0 km/h | EU restricted | DN, EF, GD |
| 200.0 km/h | Some EU | EH |
| 201.2 km/h | Your car (AF, CT, H) | AF, CT, H, M, AA, DC, DT |
| 210.0 km/h | Some markets | AA, FM |
| 250.0 km/h | Unrestricted | A, BM, ER, most 07K |

---

## DTC Swap Kit — Technical Details

### DFC Block Types
| Type | Size Range | ON Ratio | Pattern | Purpose |
|---|---|---|---|---|
| Primary DFC table | 200-2000B | 20-80% | Mixed runs | Per-fault enable/disable |
| Secondary DFC | 200-400B | 20-50% | Mixed runs | Additional fault table |
| Enable blocks (CD_) | 50-500B | 90-100% | Mostly ON | Category enable switches |
| False positive | any | ~50% | Alternating 0,1,0,1 | Interleaved data — not DFC |

### Alternating Pattern Filter
A block with > 90% alternating bytes (0,1,0,1...) is interleaved data,
not a real DFC table. The `_is_alternating()` filter prevents false
classification. This was discovered when early AF firmware showed a 939B
"DFC block" that was actually two interleaved arrays.

### DTC Counts Across Firmware Families
| PN Base | Active DTCs | Enable Blocks | Notes |
|---|---|---|---|
| 06J906026AF (~2008) | 773 | 0 | Early CCTA, simple DFC |
| 06J906026DN (~2012+) | 2,646 | 17 | Newer CCTA, complex DFC |
| 06J906026FM (~2013) | 2,830 | 17 | Latest CCTA, most DTCs |
| 07K906055M | 1,703 | 13 | 07K 2.5L |
| 1K0907115AB | 766 | 0 | Audi TT/A3 |

### Swap Kit Results
After applying `dtc_swap_kit()` + `correct_checksums()`:
- All active DFC bytes zeroed
- All enable block bytes zeroed
- Checksums repaired (CRC32 + RSA correction)
- Output is OBD-flash ready
