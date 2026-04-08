# TriCoreTool

Open-source tuning suite for Bosch MED17 / ME17 / EDC17 / MEVD17 ECUs built on the Infineon TriCore platform.

[![CI](https://github.com/dspl1236/TriCoreTool/actions/workflows/ci.yml/badge.svg)](https://github.com/dspl1236/TriCoreTool/actions)
[![Downloads](https://img.shields.io/github/downloads/dspl1236/TriCoreTool/total)](https://github.com/dspl1236/TriCoreTool/releases)

## Features

- **ROM Identification** — auto-detect ECU variant, processor, flash size, and software version from binary dumps
- **Checksum Correction** — CRC32, ADD32, ADD16 block checksums with GF(2) matrix solving
- **CVN Correction** — Calibration Verification Number fix to match original OBD-II records
- **IMMO Delete** — immobilizer removal for WFS4/WFS5/WFS6 (EEPROM and flash-based)
- **Lambda/O2 Delete** — post-catalyst oxygen sensor and catalyst monitor deactivation (P0420 off)
- **DTC Management** — selective diagnostic trouble code disable
- **Patch Framework** — extensible patch definitions for limiter changes, boost maps, and more
- **PyQt GUI** — visual hex/map editor (planned)

## Supported ECU Families

| Family | Fuel Type | Processor Variants | Flash Sizes |
|--------|-----------|-------------------|-------------|
| MED17.x | Gasoline DI | TC1766, TC1796, TC1797 | 1504KB–4096KB |
| ME17.x | Gasoline Port | TC1766, TC1767, TC1797 | 1504KB–4096KB |
| MEVD17.x | Gasoline + Valvetronic | TC1797 | 4096KB |
| EDC17.x | Diesel CR | TC1766–TC1797 | 1504KB–4096KB |

## Installation

```bash
pip install -e .
```

## Usage

```bash
# Identify a ROM dump
tricoretool identify firmware.bin

# Check and correct checksums
tricoretool checksum firmware.bin --correct -o firmware_fixed.bin

# IMMO delete (EEPROM)
tricoretool immo-off eeprom.bin --generation wfs5 -o eeprom_immo_off.bin
```

## Project Status

**v0.1.0** — initial scaffolding, variant database, checksum framework.

## Related Projects

- [MESevenTool](https://github.com/dspl1236/MESevenTool) — Bosch ME7.x (C167CR predecessor)
- [HachiROM](https://github.com/dspl1236/HachiROM) — Hitachi 7A 20v ECU
- [DigiTool](https://github.com/dspl1236/DigiTool) — Digifant 1/2/3 (HD6303)
- [M35Tool](https://github.com/dspl1236/M35Tool) — Bosch Motronic M3/MP9.0 VR6
- [UrROM](https://github.com/dspl1236/UrROM) — Bosch M2.3/M2.3.2 (5-cyl 20vT / V8)

## License

MIT
