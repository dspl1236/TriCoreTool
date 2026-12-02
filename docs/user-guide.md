# TriCoreTool User Guide

TriCoreTool reads firmware from Bosch **MED17 / ME17 / EDC17** TriCore engine ECUs (VW, Audi, Seat, Skoda). It identifies the ECU, finds the main calibration values and maps, and writes a modified flash image that you then program with your own flash tool.

This guide covers v0.8.6 and later. It walks through installing, every screen of the desktop app, common jobs, checksums, and the command line.

> [!WARNING]
> **Read this before flashing anything.**
> - TriCoreTool's patch code is tested, but **no patched file has been tested on a car**. Treat every output as untested until you've checked it on a bench ECU.
> - **Always keep the original, unmodified read** of your ECU, and make sure you can flash it back before you write anything new.
> - Torque limits exist as a **primary map plus a backup ("MoF shadow") copy**. If the two don't match, the ECU can go into limp mode. The Tune screen changes both when it finds the pair, and says so in the log when it can't. Check both before flashing.
> - Emissions and DTC (fault-code) changes are illegal on road vehicles in most places. They're meant for off-road and race use only.
> - **Up to v0.8.4, the emissions presets and codeword buttons wrote into map data** on many MED17.5 files: they zeroed bytes of a calibration table that a byte pattern had mistaken for the diagnostic switch block. Also, *VVT Disable*, *Boost Unlimit*, *Boost Plausibility* and the EGR presets wrote codewords at Golf 6 GTI addresses into other files. **Don't flash a file made with Emissions Off, any emissions preset, VVT Disable, Boost Unlimit, Boost Plausibility or a codeword button in v0.8.4 or earlier.** Redo it from the original read.

---

## Contents

1. [Installing](#1-installing)
2. [Files it reads and writes](#2-files-it-reads-and-writes)
3. [The desktop app, screen by screen](#3-the-desktop-app-screen-by-screen)
4. [Common jobs](#4-common-jobs)
5. [Checksums and flashing](#5-checksums-and-flashing)
6. [Command line](#6-command-line)
7. [Troubleshooting and known issues](#7-troubleshooting-and-known-issues)

---

## 1. Installing

### Windows app (easiest)

From the [latest release](https://github.com/dspl1236/TriCoreTool/releases/latest), download:

- `TriCoreTool.exe`: the desktop app. Double-click to run it; nothing else is needed.
- `TriCoreTool-cli.exe` (optional): the command line, for use in PowerShell or Command Prompt, e.g. `.\TriCoreTool-cli.exe identify firmware.sgo`. It takes the same commands as `python -m tricoretool` ([section 6](#6-command-line)).

Both include checksum correction ([section 5](#5-checksums-and-flashing)). Up to v0.8.3, the `.exe` had neither the command line nor checksum correction.

### From source (desktop app + command line)

Needs Python 3.10 or newer.

```bash
git clone https://github.com/dspl1236/TriCoreTool.git
cd TriCoreTool
pip install -e ".[gui]"            # PyQt5 for the desktop app
pip install pycryptodome           # only needed to open .frf files

python -m tricoretool              # starts the desktop app
python -m tricoretool --help       # command line
```

There's no `tricoretool` shortcut command; always start it with `python -m tricoretool`.

### Checksum correction

Checksum correction is built in, based on [medc17-checksum-tool](https://github.com/ConnorHowell/medc17-checksum-tool). If you have that tool cloned **into the same parent folder as TriCoreTool**, it's used instead of the built-in code; `checksum` on the command line says which one ran (`checker: built-in` or `checker: medc17-checksum-tool`).

---

## 2. Files it reads and writes

| You open | What it is | Notes |
|---|---|---|
| `.bin`, `.MPC`, `.Original` | A full flash read from a bench or OBD tool (KTag, Kess, MPPS, ...) | Used as-is |
| `.sgo` | A VW/Audi FlashDaten update file | Unpacked automatically to a full flash image. See below for which kinds work |
| `.frf` | An encrypted VW/Audi dealer flash file | Decrypted automatically. Needs `pycryptodome` |

**What it writes:** always a **raw flash image** (`.bin`), the same layout as a bench read. TriCoreTool does not rebuild `.sgo` or `.frf` files.

**Which SGO files open:** engine SGOs whose flash blocks use Bosch's "BCB Type1" compression. That covers MED17 and EDC17 petrol and diesel files (06J, 07K, 03L, 8J0, 1K0, 8P0, ...) and some MED9 ones. Gearbox, ABS and other modules, and old-format (version 1) SGO files, don't open. You get a short error saying so, not a crash.

**Which ECUs work best:** the scanner was developed on 06J (EA888 2.0 TSI), 07K (2.5 5-cylinder), 1K0 and 8J0 files; see the [README](../README.md#supported-ecu-variants) for the full list. Other TriCore files usually load and scan, but expect fewer results.

---

## 3. The desktop app, screen by screen

The window has two **modes**, switched with the button at the top right:

- **Patch Mode** has the tabs along the top and does nearly everything.
- **Map Editor** lets you edit individual map values in a table.

The **sidebar** on the right always shows the loaded file's part number, ECU variant, processor and size, plus what the scanner found.

### Identify: load a file

![Identify tab after loading a 06J SGO](images/guide/02-identify.png)

Click **Load Binary File** and pick a `.bin`, `.MPC`, `.Original`, `.sgo` or `.frf`. Loading runs in the background and takes a few seconds on a large file. The window stays usable, and the progress bar shows that it's working.

When it finishes you'll see:

- **ECU Identification:** the Bosch variant (e.g. MED17.5), the VW/Audi part number, the processor and the file size.
- **Security & Profile:** how many of each item the scanner found (speed limiters, torque maps, ignition maps, VVT maps, boost targets, lambda tables, oil-pressure blocks, DTC switches), and the flash block layout. The calibration block is marked ★.
- **The console at the bottom:** a full text report. It includes any **confirmed profile** for your exact software version and the ready-made patch sets that go with it (e.g. `VMAX_275`, `TORQUE_STAGE1`).

The app then switches to the Maps tab automatically.

### Maps: everything the scanner found

![Maps tab](images/guide/03-maps.png)

One row per item found, showing its type, address, size, current value, a confidence rating and details. Where the item matches a known Bosch map name (e.g. `KFZWOP`, `KFMIOP`), the name is shown in brackets.

- **Confidence:** `confirmed`/`high` means the item matched a known pattern closely. `medium`/`low` means it's a plausible guess, so check it before changing it.
- **Read-only:** this tab doesn't change anything. Use Tune, DTC or the Map Editor to make changes.

### Tune: change limiters, torque and boost

![Tune tab with new speed and rev limits entered](images/guide/04-tune.png)

**Top section.** Each row shows the value found in your file (left) and a box for a new value (right):

| Row | Unit | What changes |
|---|---|---|
| Speed Limiter | km/h | The speed limiter (VMAX) |
| Rev Limiter | RPM | The rev limit. Needs a `confirmed` match, otherwise it shows "not found" |
| Torque Request (WOT) | Nm | The full-throttle column of the torque request map (MDFUE), **and its MoF backup copy** when the file has one, so the two stay equal. If no backup copy is found, the log says so: check the backup limit yourself. Other torque limits (e.g. KFMIOP) aren't changed. Up to v0.8.3, this changed only one map, and on some files (e.g. 06J906026AF) not the stock one |
| Boost Target (peak) | mbar | Scales the boost target map so its peak equals this value |

1. Fill in only the rows you want to change and leave the others blank.
2. Leave **Fix checksums after patching** ticked if you'll flash over OBD (see [section 5](#5-checksums-and-flashing)).
3. Click **Apply Calibration Patches** and choose where to save. The log underneath lists each change (✓ or ✗) and the checksum result.

You can click Apply again with different values. Each value is always located in the original file, so even a speed limit set outside the range the scanner looks for still works on the next Apply.

**Standalone ECU Presets.** These are named groups of changes for motorsport builds, e.g. *VVT Disable (Fixed Cam Gears)*, *Torque Model Unlimit*, *Boost Limit Raise*, *Force High Oil Pressure*, the emissions deletes, and diesel DPF/AdBlue deletes for EDC17. Hover over a preset for its description and warnings.

1. Tick the presets you want and click **Apply Selected Presets**. A confirmation lists what will change; anything a preset depends on (e.g. Boost Limit Raise needs Torque Model Unlimit) is added automatically.
2. The changes go into the **working image**, which every screen edits (see [Export](#export-save-everything)).
3. To save, click **Apply Calibration Patches** (with or without values in the top section) or **Save Patched Binary** on the Export tab. Either way the presets' changes are included.

Each preset is located in your original file, so applying one twice doesn't raise a map twice.

### DTC: fault codes

![DTC tab](images/guide/05-dtc.png)

The top cards count the fault-code blocks found and how many switches are on or off. Each switch turns one fault check on (`01`) or off (`00`).

**DTC Presets** (each one asks for confirmation first):

| Preset | What it actually changes in this version |
|---|---|
| **Emissions Off** | Turns off only the named emissions monitors: catalyst, O2 sensors and heaters, EGR, secondary air, EVAP and exhaust temperature, in the CD (diagnostic enable) block. Only switches whose address is certain in the loaded file are changed; the others are listed in the log and left on (see [the CD block](#the-cd-block-which-switches-can-be-changed)). **On a file where the block isn't found, nothing is changed** and the log says so. The per-fault table and other diagnostics are left alone |
| **All DTCs Off** | Turns off every switch in the per-fault tables (DFC tables). Category enable blocks are left alone |
| **Engine Swap Kit** | All DTCs Off, plus every category enable block. On a file without enable blocks (e.g. 06J906026AF) that's the same as All DTCs Off, and the log says so |

Blocks of 0/1 bytes that aren't classified as either kind, such as alternating `0,1,0,1` runs, which are other data, are never changed. Up to v0.8.3, All DTCs Off and Swap Kit also zeroed those blocks (1,352 bytes on 06J906026AF).

Up to v0.8.2, Emissions Off turned off every switch in the category enable blocks, not just emissions ones. If you need only particular checks off, use the **DFC Switch Table** and check the result in **Compare**.

The presets are alternatives: each one first undoes this tab's earlier changes, so clicking a second preset replaces the first rather than adding to it. Changes made on other screens are kept.

**Other controls:**
- **DFC Switch Table:** the individual switches in the main block, with the Bosch name where it's known. Click **Disable** or **Enable** on a row to flip that one switch. **Disable All Shown** turns off every switch in the table, and **Restore All** puts back every byte this tab changed. Changes made on other screens are kept.
- **Bosch Codewords:** a reference list of named diagnostic functions. Each button underneath (O2 Delete, SAI, EGR, EVAP, Full Decat) turns off its own codewords (hover to see them), adding to the tab's earlier changes. A button is greyed out when none of its codewords has a certain address in the loaded file. The log lists any codewords it couldn't place. (Up to v0.8.2, every one of these buttons applied Emissions Off.)

#### The CD block: which switches can be changed

The emissions switches (CDKAT for the catalyst, CDLSH for the rear O2 sensor, CDTANKL and CDTES for EVAP, ...) are single bytes in one block, in alphabetical order, with the first CW codewords right after it. TriCoreTool finds the end of the block by values that are the same in every software version checked (CDLBK = 7, CDLLR = 3, CDNWS = 2, and the codewords after the block), using the WinOLS DAMOS for the Golf 6 GTI (1K0907115AK, MED17 CB.02.04.04) as the reference.

Not every software version has all 77 switches of the Golf: some leave out one or two (CDKATF, CDDCV or CDDMTL so far), which moves every switch before the gap by one byte. TriCoreTool works out the exact layout from the engine code in the file:

- The block's start, and so its length, comes from the table of calibration pointers the software uses to reach its data.
- One function in the software reads every switch of the block, always in the same order. Comparing the offsets it reads with the Golf's order shows which switches this software lacks. The layout is used only if exactly one set of missing switches explains every read.

| Switches | Missing | CDKAT | Examples |
|---|---|---|---|
| 77 | none | start + 40 | 06J906021, 1K0907115AQ/AT, 8P0907115BC |
| 76 | CDKATF | start + 40 | 06J906026DA/DN/EH, 1K0907115AP/AS, 8J0907115AE/BC, 8P0907115BA/BB |
| 76 | CDDCV | start + 39 | 8P0907115M |
| 76 | CDDMTL | start + 39 | 06J906027AA/AC |
| 75 | CDDCV, CDKATF | start + 39 | 06J906026AF family, 8P0907115Q |
| 75 | CDDMTL, CDKATF | start + 39 | 06J906027AB/Q/R/T |

- In all 177 FlashDaten files where the block was found (59 distinct software versions), the full layout was worked out this way. The WinOLS map pack for 8P0907115BA, which lists every switch address, agrees with it.
- If the code can't be matched (an unusual software version, or a file that only holds the calibration), only **the last 28 switches (CDLBK to CDWVERAD)** are placed, since their layout is the same everywhere. These include the O2 sensor monitors (CDLSF, CDLSH, CDLSV, CDLSVE), secondary air (CDSLS, CDSLSE) and EVAP (CDTANKL, CDTES). The others are listed in the log and left alone.
- A switch the software doesn't have is reported as such in the log.
- In the other 580 readable archive files the block isn't found, and no emissions switch is changed.
- CW codewords other than CWADRES/CWAGR/CWAGREO have no verified address outside the Golf software, so presets that need them (VVT Disable, Boost Unlimit, Boost Plausibility) skip them and say so.
- **Save Patched Binary** saves the result. Leave **Fix checksums after patching** ticked if you'll flash over OBD.

### IMMO: immobiliser (EEPROM files)

![IMMO tab](images/guide/06-immo.png)

This tab works on a separate file: a **128 KB EEPROM read**, not the flash file loaded in the other tabs.

1. **Load EEPROM Dump.** It shows the 12 immobiliser key blocks, whether they all match, the VIN if found, and whether the immobiliser is active or off.
2. **Load IMMO-OFF Reference.** This is a known-good immobiliser-off EEPROM **from the same ECU type**, and it must be the same size. The tab lists every byte that differs and which part of which key block it's in.
3. **Apply IMMO-OFF & Save.** This copies every differing byte from the reference onto your dump and saves it as a new file. The result is only as good as the reference, so use one from an identical ECU and keep your original.

**Save Current EEPROM** writes out the loaded dump unchanged.

### Scanner: summary table

![Scanner tab](images/guide/07-scanner.png)

The same items as the Maps tab, laid out as a summary: type, current value, address, confidence and details.

### Compare: stock vs tuned

![Compare tab showing a raised speed limit and torque map](images/guide/08-compare.png)

Use this to see what a tune changed, or to turn a tune into a reusable patch file.

1. **Browse** for a stock file and a tuned file. They must be the same size; you'll get a warning if they aren't.
2. Click **Generate Diff**. Each changed region is listed with its original and new bytes and a guessed type: speed limiter, torque value, diagnostic switch, or a map size matched to known Bosch map sizes.
3. **Export as JSON Patch** saves the changes as a patch file.

### Export: save everything

![Export tab](images/guide/09-export.png)

These buttons work on the **working image**: the loaded file plus every change made on the Tune, DTC and Map Editor screens and in Patch Mode. The line under **Flash Package** shows how many bytes are currently changed. Each screen's own Save button saves the same image. (Up to v0.8.2, each screen kept its own copy and Export saw none of their changes.)

| Button | What it does |
|---|---|
| Save Patched Binary | Saves the working image as `.bin`. For an `.sgo`/`.frf`, that's the unpacked image with your changes |
| Export JSON Patch / Diff Report | Lists every difference between the working image and the original as loaded |
| Verify Checksums | Reports how many checksum blocks are valid |
| Fix & Save Corrected | Corrects checksums, then saves |
| Export Flash-Ready Binary | Corrects checksums, saves, and writes a `.report.txt` next to the file |
| Load Alternative Binary | Shows another file's size; for use with the Compare tab |

### Log

![Log tab](images/guide/10-log.png)

A running log of what happened. **Run Scanner** prints the full scanner report for the loaded file.

### Map Editor mode

![Map Editor with an ignition map open](images/guide/11-map-editor.png)

Click **Switch to Map Editor** at the top right.

1. **Choose a map.** The left list has every map the scanner found. **Deep Scan (Layer 3)** adds more candidates by decoding the program code; these show as `L3 ref`.
2. **Read the table.** Selecting a map shows its values in the grid, with a hex view of the same bytes below. Where the map is a known Bosch map, its name, size, unit and axes are shown, and the column count is set for you. Otherwise set **Cols** yourself and press Enter.
3. **Edit a value.** Double-click a cell and type a whole number in the raw units shown. Values are capped to what fits (0–65535 for 16-bit). Anything that isn't a number is ignored.
4. **Save.** **Save Changes** writes the whole flash image, including your edits, to a new file.

The Map Editor edits the same working image as the other screens, so its changes are included when you save from Export or any other screen, and changes made elsewhere show up here.

---

## 4. Common jobs

### Raise the speed limit, rev limit or torque request

1. Load your file (Identify).
2. On **Tune**, check the values found, enter the new ones and click **Apply Calibration Patches**.
3. Look for a ✓ next to every change in the log. Save, then compare the result against your original in **Compare** to confirm only what you expected changed.

If the file matches a confirmed profile, the Identify report also lists ready-made patch sets. Those can be applied from the command line with `patch` (see [section 6](#6-command-line)).

### Turn off fault codes (off-road / race)

1. Load the file and open **DTC**.
2. Pick a preset; read [what each one really changes](#dtc-fault-codes) first. To change only particular checks, flip individual switches in the table instead.
3. Click **Save Patched Binary**.

### Combine changes from different screens

All screens edit the same working image, so make your changes in any order:

1. Make the changes on each screen (e.g. Tune values, a DTC preset, a map edit). You don't need to save in between.
2. Open **Export** and click **Save Patched Binary**, or **Export Flash-Ready Binary** if you'll flash over OBD.
3. **Compare** the saved file against your original to review everything that changed.

### Work out what a tune changed

1. Open **Compare**, pick the stock and tuned files, and click **Generate Diff**.
2. To see a changed map in context, load the tuned file and find that address in the Map Editor.

### Get a flash image out of an SGO or FRF update file

Load it on the Identify tab and click **Save Patched Binary** on the Export tab. From the command line, `sgo-extract` and `frf-extract` do the same, including whole folders (see [section 6](#6-command-line)).

---

## 5. Checksums and flashing

ECU firmware contains checksums. If you change calibration data without updating them, the ECU rejects the file.

- **Bench flashing** (KTag, Kess and similar on the bench): these tools normally correct checksums themselves. Check your tool's documentation.
- **OBD flashing:** the file must already have correct checksums. Use **Fix checksums** (Tune or DTC screen), **Fix & Save Corrected** or **Export Flash-Ready Binary** (Export screen), or `--fix-checksums` on the command line.

Checksum correction is built in ([section 1](#checksum-correction)). Every result says how many checksum blocks are valid, e.g. `✓ Checksums: 8/8 valid`. If the file has no Bosch checksum blocks that TriCoreTool recognises, you get **`⚠ Checksums NOT checked`** instead. Nothing was corrected then, so let your flash tool handle the checksums. (Up to v0.8.3, that case showed `0/0 valid`, which looked like success.)

---

## 6. Command line

Use `TriCoreTool-cli.exe` from the release in place of `python -m tricoretool` below, or install from source ([section 1](#1-installing)).

- **Input files:** every command takes a `.bin`/`.MPC`. All of them except `diff` also take `.sgo`/`.frf` directly and unpack them like the desktop app. `diff` always compares the files exactly as they are on disk, so give it `.bin` files.
- **Output files:** every command writes a raw `.bin`. Add `-f` before the command to overwrite existing output files without being asked.

```bash
python -m tricoretool identify FILE                    # ECU, part number, profile, scanner summary
python -m tricoretool scan FILE                        # full scanner report
```

**Calibration** (any values):

```bash
python -m tricoretool cal --list
python -m tricoretool cal FILE --speed 250 --rev 6800 --torque 420 --boost 2400 \
    --fix-checksums -o tuned.bin
```

**Ready-made patch sets** (only for files with a confirmed profile):

```bash
python -m tricoretool patch FILE --list                # e.g. VMAX_275, VMAX_OFF, TORQUE_STAGE1
python -m tricoretool patch FILE VMAX_275 --fix-checksums -o tuned.bin
```

**Fault codes:**

```bash
python -m tricoretool dtc FILE                         # summary of fault-code blocks
python -m tricoretool dtc FILE --show-switches --max-show 50
python -m tricoretool dtc FILE --preset ALL_OFF --fix-checksums -o out.bin
#   writes nothing if the preset finds nothing to change (e.g. EMISSIONS_OFF on a
#   file where the CD block isn't found)
#   presets: EMISSIONS_OFF, ALL_OFF, SWAP_KIT (see section 3, DTC, for what each really changes)
python -m tricoretool dtc FILE --diff OTHER.bin        # compare fault-code blocks with another file
```

**Standalone presets:**

```bash
python -m tricoretool preset --list
python -m tricoretool preset FILE --apply torque_unlimit boost_unlimit --factor 1.2 \
    --fix-checksums -o out.bin
```

**Swap profiles** (guided recipes for engine and gearbox swaps):

```bash
python -m tricoretool swap --list
python -m tricoretool swap --profile 07K_AUTO_TO_MANUAL
python -m tricoretool swap FILE --apply 07K_AUTO_TO_MANUAL -o out.bin
```

**Compare two files:**

```bash
python -m tricoretool diff stock.bin tuned.bin --analyze           # changes grouped by type
python -m tricoretool diff stock.bin tuned.bin --json tune.json    # save as a JSON patch
```

**Checksums:**

```bash
python -m tricoretool checksum FILE
python -m tricoretool checksum FILE --fix -o corrected.bin
```

If the file has no recognised checksum blocks, this prints `⚠ Checksums NOT checked`, and `--fix` writes nothing and exits with an error (see [section 5](#5-checksums-and-flashing)).

**Unpack update files:**

```bash
python -m tricoretool sgo-extract FILE.sgo
python -m tricoretool sgo-extract FlashDaten_folder/ -o out/ --identify   # a whole folder
python -m tricoretool frf-extract FILE.frf -o out/ --scan
```

Run `python -m tricoretool COMMAND --help` for every option.

---

## 7. Troubleshooting and known issues

**"Checksums NOT checked"**

TriCoreTool didn't find any Bosch checksum blocks it recognises in this file, so nothing was checked or corrected. Let your flash tool correct the checksums. See [section 5](#5-checksums-and-flashing).

**An `.sgo` won't open ("Failed to find the BCB XOR mask", "unsupported SGO compatibility 1")**

It isn't a supported engine SGO (e.g. a gearbox or ABS module), or it's the old version-1 format. Use a bench read, or the `.frf` for that ECU if there is one.

**A row on Tune says "not found"**

The scanner couldn't confidently find that value in this software version. Check the Maps tab for lower-confidence candidates, or edit it in the Map Editor if you know the address.

**Opening `.frf` files fails with "pycryptodome required"**

Run `pip install pycryptodome`.

**Command-line mode prints nothing from `TriCoreTool.exe`**

That's the desktop app, which has no console. Use `TriCoreTool-cli.exe` from the same release.

**Emissions Off or an emissions preset changes nothing, or leaves the catalyst monitor on**

Either the CD block wasn't found in this file, the switch doesn't exist in this software version, or the software's code couldn't be matched, so only the last 28 switches could be placed (see [the CD block](#the-cd-block-which-switches-can-be-changed)). Switches without a certain address are left alone rather than guessed. The log lists them. Use the Map Editor only if you know the address for your exact software version.

Report problems at [github.com/dspl1236/TriCoreTool/issues](https://github.com/dspl1236/TriCoreTool/issues). Include the part number and software version from the Identify tab, but **don't attach firmware files** to a public issue.
