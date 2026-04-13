# Dieselgate / EA189 TDI Software Versions

## Background
In September 2015, VW admitted to installing "defeat device" software in
~11 million EA189 2.0 TDI diesel vehicles worldwide. The affected ECU is
the EDC17C46 (TriCore TC1793) running 03L906018xx firmware.

VW was required to update all affected vehicles with new software that
removed the defeat device but also changed emissions calibration,
injection timing, EGR behavior, and DPF regeneration strategy.

## Software Version Timeline (03L906018xx)

### Pre-Dieselgate (original factory calibration)
- SW versions: original production numbers (e.g., 2903, 4010, 7890)
- These files were available in flashdaten prior to the recall
- VW purged pre-dieselgate versions from official flashdaten after the recall
- Pre-dieselgate FRFs/SGOs are NOT in the 2020 or 2024 flashdaten

### Dieselgate Update (recall software)
- SW 9977: First dieselgate update
- SW 9978: Second dieselgate update (most common current version)
- SW 9979/9980: Subsequent revisions of the dieselgate fix
- These are the ONLY versions in the 2020/2024 flashdaten

### Owner-reported effects of the dieselgate update
- Increased fuel consumption
- Reduced power/torque
- EGR valve failures (reported within months of update)
- Rougher idle
- DPF regeneration frequency changes

## Implications for TriCoreTool
1. The flashdaten only contains POST-dieselgate files (99xx versions)
2. Pre-dieselgate originals exist only as bench reads shared on forums
3. Our CD block finder works on BOTH pre and post-dieselgate files
4. emissions_full preset (23/23 CD codes) can disable the added
   emissions monitoring that the dieselgate update introduced
5. EGR/DPF/SCR-specific presets would be valuable for this platform

## Forum Sources
- mhhauto.com: "03l906018bg File before diesel gate" (565 pages!)
- mhhauto.com: "Dieselgate EDC17C46 downgrade" (5467 pages!)
- mhhauto.com: "EDC17C46 Dieselgate downgrade via KTAG" (600 pages!)
- ecuedit.com: "Audi A4 EDC17C46 dieselgate update reverse"
- digital-kaos.co.uk: Similar threads

## 03L Sub-families Affected
- 03L906018: VW Golf/Passat/Tiguan 2.0 TDI
- 03L906019: Audi A4/A5 2.0 TDI (alternate)
- 03L906022: Audi A4/A5/Q5 B8 2.0 TDI
- 03L906023: Audi A6/A7 C7 2.0 TDI
- All use EDC17C46 (TC1793) — all supported by TriCoreTool
