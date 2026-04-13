"""
Auto-profiler for MED17/EDC17/ME17 TriCore ECU binaries.

Scans any binary (SGO, bench dump, FRF-extracted) and builds a profile.
Fast mode uses targeted byte searches instead of full scanner — handles
hundreds of files in seconds.

Usage:
    from tricoretool.auto_profiler import profile_binary, ProfileDB

    profile = profile_binary(data)
    print(profile.summary())

    db = ProfileDB()
    db.scan_sgo_directory("/path/to/sgo/files")
    print(db.summary())
    db.save("profiles.json")
"""

from __future__ import annotations

import json
import struct
from dataclasses import asdict, dataclass, field
from pathlib import Path

from tricoretool.identify import identify_rom
from tricoretool.preset_engine import _find_cd_block


@dataclass
class ECUProfile:
    """Auto-generated profile for one ECU binary."""
    filename: str = ""
    vag_pn: str = ""
    variant: str = ""
    processor: str = ""
    size: int = 0

    # CD diagnostic block
    cd_block_addr: int = 0
    cd_block_found: bool = False

    # Key addresses
    speed_addr: int = 0
    speed_value: float = 0.0
    aouv_addr: int = 0
    aouv_found: bool = False

    # Preset compatibility
    can_speed_remove: bool = False
    can_oil_pressure: bool = False
    can_emissions_delete: bool = False
    can_vvt_disable: bool = False
    can_torque_raise: bool = False

    def summary(self) -> str:
        patches = []
        if self.can_speed_remove:
            patches.append(f"spd({self.speed_value:.0f})")
        if self.can_oil_pressure:
            patches.append("aouv")
        if self.can_emissions_delete:
            patches.append("emis")
        if self.can_vvt_disable:
            patches.append("vvt")
        if self.can_torque_raise:
            patches.append("trq")
        patch_str = " ".join(patches) if patches else "none"
        return (f"{self.vag_pn or self.filename:>15s} "
                f"{self.variant:>10s} {self.size/1024:6.0f}K  "
                f"CD:{'✓' if self.cd_block_found else '✗'}  {patch_str}")


def profile_binary(data: bytes, filename: str = "") -> ECUProfile:
    """Build a fast profile using targeted byte searches."""
    p = ECUProfile(filename=filename, size=len(data))

    # Identity (fast)
    try:
        info = identify_rom(data)
        p.vag_pn = info.vag_part_number or ""
        p.variant = info.variant.name if info.variant else ""
        if info.variant:
            p.processor = info.variant.processor.value
    except Exception:
        pass

    # Fallback: extract PN from filename (FRF filenames contain the PN)
    if not p.vag_pn and filename:
        import re
        fn = filename.replace("FL_", "")
        m = re.match(r'([0-9A-Z]{3,4}\d{6}[A-Z]{0,3})', fn)
        if m:
            p.vag_pn = m.group(1)

    # Fallback: derive variant from PN if binary scan didn't find it
    if not p.variant and p.vag_pn:
        from tricoretool.variants import detect_variant_by_pn
        v = detect_variant_by_pn(p.vag_pn)
        if v:
            p.variant = v.name
            p.processor = v.processor.value

    # CD block (signature — very fast)
    cd = _find_cd_block(data)
    if cd is not None:
        p.cd_block_addr = cd
        p.cd_block_found = True
        p.can_emissions_delete = True

    # AOUV fingerprint (fast scan of cal area)
    for off in range(0x020000, min(len(data), 0x060000), 2):
        if off + 4 > len(data):
            break
        if struct.unpack_from("<H", data, off)[0] == 14482:
            if struct.unpack_from("<H", data, off + 2)[0] == 609:
                p.aouv_addr = off
                p.aouv_found = True
                p.can_oil_pressure = True
                break

    # Speed limiter (fast — look for isolated plausible values)
    search_end = min(len(data), len(data) - 0x1000)
    for off in range(0x040000, search_end, 2):
        if off + 20 > len(data):
            break
        v = struct.unpack_from("<H", data, off)[0]
        if 15000 <= v <= 26000:
            # Check: preceded by small/zero values
            if off >= 6:
                prev = struct.unpack_from("<H", data, off - 2)[0]
                prev2 = struct.unpack_from("<H", data, off - 4)[0]
                if prev < 50 and prev2 < 50:
                    p.speed_addr = off
                    p.speed_value = v / 100.0
                    p.can_speed_remove = True
                    break

    # VVT + torque — if we found AOUV and CD block, the cal area
    # is valid and these scanners will work
    if p.aouv_found or p.cd_block_found:
        p.can_vvt_disable = True
        p.can_torque_raise = True

    return p


@dataclass
class ProfileDB:
    """Batch profile database with persistence."""
    profiles: list[ECUProfile] = field(default_factory=list)

    def add(self, profile: ECUProfile):
        self.profiles.append(profile)

    def scan_sgo_directory(self, directory: str, max_files: int = 0):
        """Scan all SGO files in a directory."""
        from tricoretool.sgo_unpack import unpack_sgo
        files = sorted(Path(directory).glob("*.sgo"))
        if max_files:
            files = files[:max_files]
        for f in files:
            try:
                result = unpack_sgo(f.read_bytes())
                if len(result.binary) >= 0x50000:
                    self.add(profile_binary(result.binary, filename=f.name))
            except Exception:
                pass

    def scan_bin_files(self, paths: list[str]):
        """Scan raw binary files (bench dumps)."""
        for path in paths:
            try:
                data = open(path, 'rb').read()
                if len(data) >= 0x50000:
                    self.add(profile_binary(data, filename=Path(path).name))
            except Exception:
                pass

    def scan_frf_directory(self, directory: str, max_files: int = 0):
        """Scan FRF files, decompressing BCB Type1 blocks into binaries."""
        import binascii
        import xml.etree.ElementTree as ET

        from tricoretool.frf_extract import (
            _bcb_decompress,
            extract_odx_from_frf,
        )

        files = sorted(Path(directory).glob("*.frf"))
        if max_files:
            files = files[:max_files]

        for f in files:
            try:
                frf_data = f.read_bytes()
                odx = extract_odx_from_frf(frf_data)
                root = ET.fromstring(odx)

                binary = bytearray(b'\xFF' * 4194304)
                placed = False

                for fd in root.findall(".//FLASHDATA"):
                    dt = fd.findall("./DATA")[0].text or ""
                    if len(dt) < 100:
                        continue
                    raw = binascii.unhexlify(dt)
                    header = raw.decode('latin-1', errors='replace')
                    if '[START_ADDRESS]' not in header:
                        continue
                    start = int(
                        header.split('[START_ADDRESS]\n')[1].split('\n')[0], 16
                    )
                    end = int(
                        header.split('[END_ADDRESS]\n')[1].split('\n')[0], 16
                    )
                    expected = end - start + 1
                    end_marker = f'{end:08X}\n'.encode()
                    mpos = raw.find(end_marker)
                    if mpos < 0:
                        continue
                    bcb = raw[mpos + len(end_marker):]
                    dec = _bcb_decompress(bcb, expected)
                    fo = start - 0x80000000
                    if 0 <= fo < len(binary):
                        ep = min(fo + len(dec), len(binary))
                        binary[fo:ep] = dec[:ep - fo]
                        placed = True

                if placed:
                    self.add(profile_binary(
                        bytes(binary), filename=f.name,
                    ))
            except Exception:
                pass

    def summary(self) -> str:
        n = len(self.profiles)
        if n == 0:
            return "ProfileDB: empty"
        cd = sum(1 for p in self.profiles if p.cd_block_found)
        spd = sum(1 for p in self.profiles if p.can_speed_remove)
        aouv = sum(1 for p in self.profiles if p.aouv_found)
        emis = sum(1 for p in self.profiles if p.can_emissions_delete)

        variants = {}
        for p in self.profiles:
            v = p.variant or "unknown"
            variants[v] = variants.get(v, 0) + 1

        speeds = {}
        for p in self.profiles:
            if p.speed_value:
                s = f"{p.speed_value:.0f}"
                speeds[s] = speeds.get(s, 0) + 1

        return (
            f"ProfileDB: {n} ECUs profiled\n"
            f"  Variants:  {variants}\n"
            f"  CD block:  {cd}/{n} ({100*cd//n}%)\n"
            f"  Speed:     {spd}/{n} ({100*spd//n}%)\n"
            f"  AOUV:      {aouv}/{n} ({100*aouv//n}%)\n"
            f"  Emissions: {emis}/{n} ({100*emis//n}%)\n"
            f"  Speeds:    {speeds}"
        )

    def save(self, path: str):
        with open(path, 'w') as f:
            json.dump([asdict(p) for p in self.profiles], f, indent=2)

    def load(self, path: str):
        with open(path) as f:
            self.profiles = [ECUProfile(**d) for d in json.load(f)]
