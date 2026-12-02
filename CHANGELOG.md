# Changelog

## v0.8.6 (2026-12-02)

### CD block: full layout on every software version found
- The CD block's start and length now come from the calibration pointer
  table, and its names from the order in which the codeword evaluator reads
  the bytes, matched against the Golf 6 GTI (CB.02.04.04). Software versions
  leave out CDKATF, CDDCV and/or CDDMTL (75-77 switches), so CDKAT is at
  start+40 or start+39 depending on the version.
- All 177 archive files where the block is found (59 software versions) now
  get the full layout, including CDKAT, the O2 heaters, EGR and CDDMTL.
  Before, 159 of them got only the last 28 switches. The 8P0907115BA map
  pack (all 76 addresses) agrees.
- 06J906026AF has 75 switches (no CDDCV, no CDKATF), not the Golf's 77.
- Without matching code, the old rules still apply: the `1a 1a` marker for
  the Golf layout, otherwise only the last 28 switches.
- Switches the software doesn't have are reported as such.

## v0.8.5 (2026-12-02)

### Fixed: emissions switches and codewords were written into map data
- The CD (diagnostic enable) block was located by a 16-byte "signature" that
  is really part of a calibration table (map axes). On files containing it
  (about a third of 06J906026), Emissions Off, every emissions preset and the
  codeword buttons zeroed bytes of that table: on 06J906026AF, 16 bytes at
  0x0591A7-0x0591EB, including breakpoints of a map axis.
- Codewords outside the CD block (CWNWEVDA/CWNWEVO, CWPSLDE, CWPSLDPE,
  CWPSLBKE) were written at Golf 6 GTI DAMOS addresses shifted into other
  files, which lands in map data (e.g. 07K906055M: CWPSLDE in a table of
  16-bit values). VVT Disable, Boost Unlimit and Boost Plausibility no
  longer write them.
- New `tricoretool/cd_block.py` finds the real block by landmark values,
  using the WinOLS DAMOS for 1K0907115AK (MED17 CB.02.04.04) as reference.
  On 06J906026AF the block ends at 0x0562A9. The last 28 switches
  (CDLBK..CDWVERAD: O2 sensors, secondary air, EVAP) are always placed;
  the 49 before them (CDKAT, CDHSH, CDAGR, ...) only when the file has the
  reference layout, since other versions drop one name at an unknown place.
  Across 757 readable archive files: found in 177 (18 full, 159 tail only);
  nothing is written in the rest.

### Fixed: EVAP switches
- The EVAP names CDTKS1-4 don't exist in Bosch MED17.5; the real switches
  are CDTANKL (tank leak), CDTES (purge system) and CDDMTL (leak-detection
  pump). Emissions Off, Emissions Race, EVAP Delete and the EVAP codeword
  button now use them.

## v0.8.4 (2026-12-01)

### Fixed: torque setter changed the wrong map and skipped the MoF copy
- `cal --torque` / Tune's Torque Request now picks the torque request map
  whose WOT column holds the limiter that has a MoF shadow copy, and writes
  both copies. Before, it took the largest candidate: on 06J906026AF a
  410 Nm map at 0x05879E instead of the stock 330 Nm limiter at
  0x04056C/0x05AB40, and the MoF copy was never changed. Without a shadow
  pair it keeps the old choice and says so in the log.

### Fixed: All DTCs Off / Swap Kit zeroed non-DFC data
- All DTCs Off now zeroes only the classified per-fault DFC tables; Swap Kit
  adds the category enable blocks (before, both were identical). Neither
  touches blocks the classifier rejects (alternating 0/1 runs: 1,352 bytes
  on 06J906026AF were being zeroed).

### Checksums built in; never report "0/0 valid" as success
- Without the external medc17-checksum-tool, checksum verify/correct now use
  the built-in port (`tricoretool/checksum.py`), so the .exe and pip installs
  correct checksums. Stock 06J/07K validate 8/8 and 9/9; patched files
  correct back to all valid.
- When no checksum blocks are found, every screen and command says
  "⚠ Checksums NOT checked" instead of "0/0 valid"; `checksum --fix` exits 1.

### Command-line exe
- Releases add `TriCoreTool-cli.exe`, a console build of the command line
  (without PyQt). CI smoke-tests it on the 06J dump.

### Desktop app
- Tune's Apply Calibration Patches saves the working image even with no new
  values (e.g. standalone presets only).
- The DTC tab scrolls instead of squashing its tables; table rows and
  buttons are no longer clipped. The Identify cards keep compact rows.
- The flash-package report is written as UTF-8.

## v0.8.3 (2026-12-01)

### Fixed: Emissions Off turned off unrelated diagnostics
- DTC **Emissions Off** (GUI and `dtc --preset EMISSIONS_OFF`) zeroed every
  category enable block. It now disables only the named emissions monitors
  (catalyst, O2 sensors/heaters, EGR, secondary air, EVAP, exhaust temp) via
  the CD block, and changes nothing on files where that block can't be found.
- The five Bosch Codeword buttons each disable their own codewords instead of
  all applying Emissions Off; a button is disabled when none of its codewords
  has a known address in the loaded file (EVAP, so far).

### Fixed: Emissions Race / CD presets wrote outside the CD block
- Disabling CDKAT zeroed a byte inside the signature that locates the CD
  block, so every later code in the preset was written at a wrong address
  (on 06J906026AF: 20 calibration bytes around 0x50000). The block is now
  located once in the unmodified image.
- The structural fallback used when the signature is missing is removed: across
  the FlashDaten archive it returned the start of its search window (0x50000)
  on nearly every file without the signature.
- The diesel (EDC17) CD lookup is no longer used on files identified as petrol
  (on 07K906055M it matched an unrelated run of 0x01 bytes).

### Fixed: Export ignored other screens' edits
- Tune, DTC and the Map Editor now edit the engine's shared working image
  instead of private copies, so Export (and every screen's Save) includes all
  changes. DTC presets and Restore All undo only the DTC tab's own edits.
- Tune's standalone presets run on the stock image and transplant their
  changes, like the calibration setters, so re-applying doesn't compound.

## v0.8.2 (2026-12-01)

### Docs: user guide
- New [`docs/user-guide.md`](docs/user-guide.md): installing, file formats, every
  desktop-app screen with screenshots, common jobs, checksums and flashing, CLI
  reference, troubleshooting and known issues. Linked from the README.
- README command examples corrected (`python -m tricoretool`; `cal --speed/--rev/
  --torque/--boost` instead of patch sets that don't exist; no `ENABLE_OFF` preset).

### CLI fixes
- `cal` and `checksum` now accept `.sgo`/`.frf` input (they analysed the container
  bytes; `cal` printed "No patches applied" and exited 0).
- `dtc --fix-checksums` no longer crashes (it imported a function that doesn't exist).
- Piped/redirected output on Windows no longer raises `UnicodeEncodeError` before
  the output file is saved.
- `sgo-extract -o DIR` creates `DIR` if it doesn't exist.

## v0.8.1 (2026-11-30)

### Licensing: clean-room SGO unpacker, MIT LICENSE
- `sgo_unpack` rebuilt on MIT components: LamboTool's clean-room BCB Type1
  decoder/encoder (`tricoretool/bcb_type1.py`, `tricoretool/bcb.py`) and the SGO
  container parser (`tricoretool/sgo_container.py`; MIT lineage MESevenTool →
  lsdlsd88). The prj/unpacksgo (AGPL-3.0) port added in v0.3.0 is gone; versions
  up to v0.8.0 keep that file under AGPL-3.0 (see `THIRD_PARTY_NOTICES.md`).
- Same public API. On a 6,653-file FlashDaten sample (every part-number prefix):
  all 362 SGOs the old unpacker extracted are byte-identical (image, sections,
  header, key); 11 more 03L/8E0/09L files now extract; the 2,113 files the old
  code crashed on now return a clean failure instead. ~300× faster.
- Added `LICENSE` (MIT) and `THIRD_PARTY_NOTICES.md`.

## v0.3.0 (2026-04-09)

### New: SGO Container Support
- Full BCB Type1 decompression ported from [prj/unpacksgo](https://github.com/prj/unpacksgo) (AGPL-3.0)
- All 4 BCB block flags implemented: literal, RLE, LZ77 back-reference, end+checksum
- Auto XOR key cracking via byte frequency analysis — no map file needed
- Known keys: `BiWbBuD101` (MED17/EDC17), `CodeRobert` (1K0907115 Audi)
- `PatchEngine.load()` transparently accepts SGO files — all CLI commands work on SGO input
- CLI: `tricoretool sgo-extract FILE|DIR` with batch mode and `--identify` flag
- 32/32 FlashDaten SGO files extract successfully (100%)

### New: DTC Swap Kit
- `dtc_patches.py` module for engine swap DTC suppression
- `classify_dtc_blocks()`: smart DFC table classification with alternating-pattern false positive filter
- `dtc_swap_kit()`: combined DFC + enable block zeroing — tested on 773-2,830 DTCs across 3 firmware families
- `dtc_selective_off()`: disable specific DFC indices
- `diff_dtc_blocks()`: compare DFC tables between stock and tuned binaries
- CLI presets: `--preset ALL_OFF`, `--preset EMISSIONS_OFF`, `--preset SWAP_KIT`
- CLI flags: `--diff OTHER.bin`, `--show-switches`, `--max-show N`, `--fix-checksums`

### New: Context-Fingerprint Speed Limiter Scanner
- Pattern C: scans for uint16 speed value followed by known context tail bytes
- Two confirmed context tails from batch analysis of 32 FlashDaten files:
  - `[06 00 06 00 B8 0B]` — CCTA/07K 201.2 km/h variants
  - `[00 00 00 00 C1 07]` — 07K 250 km/h variants (1985 RPM context)
- 32/32 detection rate across 18 unique addresses

### Fixed
- 07K files no longer misdetect as EDC17CP14 (diesel) — `ME(D)/EDC17` combined platform string handling
- 2MB ME17.5.6 file size detection for TC1796 07K variants
- BCB decoder bounds checking (struct.unpack crash at buffer end)

### Improved
- 37 commits, 219 tests, ~8,200 LOC across 20 modules
- Windows EXE build script (`build_exe.bat`) + PyInstaller spec file

## v0.2.0 (2026-04-09)

### Core
- PatchEngine: load, identify, patch, checksum, export workflow
- ConnorHowell checksum correction (CRC32 + RSA + GF(2))
- Scanner: global register resolution, structural pattern matching
- PyQt5 GUI with 6 tabs (Identify, Maps, Patch, Compare, Export, Log)
- CLI with 7 commands (identify, scan, patch, diff, checksum, export-xdf, version)
- 2 confirmed firmware profiles (06J906026AF CCTA, 07K906055M CBTA)
- 4 scanner-discovered profiles

### Architecture
- Variant database covering MED17.x, ME17.x, EDC17.x families
- A2L parser for DAMOS/calibration definitions
- XDF parser for TunerPro integration
- TriCore instruction decoder (minimal subset for global reg resolution)
