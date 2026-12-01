# Changelog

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
