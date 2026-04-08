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
