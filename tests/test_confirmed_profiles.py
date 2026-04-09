"""Tests for confirmed firmware profiles from real binary analysis."""

import struct
import pytest

from tricoretool.confirmed_profiles import (
    FIRMWARE_PROFILES, EEPROM_IMMO_MAPS,
    PROFILE_06J906026AF,
    get_profile, get_profile_by_bosch, list_confirmed_patches,
    FirmwareProfile, MapAddress, EEPROMImmoMap,
)
from tricoretool.cal_patches import PatchSet, CalPatch


class TestProfile06J906026AF:
    """Tests for the CCTA MED17.5 profile — first confirmed profile."""

    def test_profile_exists(self):
        p = get_profile("06J906026AF")
        assert p is not None
        assert p.ecu_variant == "MED17.5"
        assert p.processor == "TC1766"

    def test_profile_lookup_by_bosch(self):
        p = get_profile_by_bosch("0261201954")
        assert p is not None
        assert p.vag_pn == "06J906026AF"

    def test_flash_size(self):
        assert PROFILE_06J906026AF.flash_size == 1540096  # 1504 KB

    def test_maps_populated(self):
        assert len(PROFILE_06J906026AF.maps) >= 9

    def test_speed_limiter_address(self):
        vmax = next(m for m in PROFILE_06J906026AF.maps
                    if m.name == "VMAX_SPEED_LIMITER")
        assert vmax.offset == 0x06318A
        assert vmax.element_size == 2

    def test_torque_limiter_pair_exists(self):
        names = [m.name for m in PROFILE_06J906026AF.maps]
        assert "TORQUE_LIMITER_PRIMARY" in names
        assert "TORQUE_LIMITER_MOF_SHADOW" in names

    def test_torque_limiter_same_stride(self):
        primary = next(m for m in PROFILE_06J906026AF.maps
                       if m.name == "TORQUE_LIMITER_PRIMARY")
        shadow = next(m for m in PROFILE_06J906026AF.maps
                      if m.name == "TORQUE_LIMITER_MOF_SHADOW")
        assert primary.stride == shadow.stride == 16
        assert primary.cols == shadow.cols == 17


class TestConfirmedPatches:
    """Tests for the confirmed patch definitions."""

    def test_vmax_275_patch_confirmed(self):
        ps = PROFILE_06J906026AF.patches["VMAX_275"]
        assert ps.confirmed is True
        assert len(ps.patches) == 1
        p = ps.patches[0]
        assert p.offset == 0x06318A
        assert p.original_value == 0x4E98   # 20120
        assert p.patched_value == 0x6B6C    # 27500
        assert p.confirmed is True

    def test_vmax_off_patch_confirmed(self):
        ps = PROFILE_06J906026AF.patches["VMAX_OFF"]
        assert ps.confirmed is True
        p = ps.patches[0]
        assert p.patched_value == 0x7D00    # 32000

    def test_vmax_encoding_sanity(self):
        """Verify the km/h * 100 encoding makes sense."""
        p = PROFILE_06J906026AF.patches["VMAX_275"].patches[0]
        stock_kmh = p.original_value / 100.0
        tuned_kmh = p.patched_value / 100.0
        assert 195 < stock_kmh < 210   # ~201 km/h stock
        assert 270 < tuned_kmh < 280   # ~275 km/h tuned

    def test_torque_stage1_patch_confirmed(self):
        ps = PROFILE_06J906026AF.patches["TORQUE_STAGE1"]
        assert ps.confirmed is True
        # Should have 17 primary + 17 shadow = 34 patches
        assert len(ps.patches) == 34

    def test_torque_stage1_primary_shadow_paired(self):
        """Every primary torque patch should have a matching shadow patch."""
        ps = PROFILE_06J906026AF.patches["TORQUE_STAGE1"]
        primary = [p for p in ps.patches if "Primary" in p.name]
        shadow = [p for p in ps.patches if "Shadow" in p.name]
        assert len(primary) == 17
        assert len(shadow) == 17
        # All should have same patched value
        for p in primary + shadow:
            assert p.patched_value == 0x1068  # 4200

    def test_torque_primary_addresses_stride(self):
        """Primary torque limiter should have 16-byte stride."""
        ps = PROFILE_06J906026AF.patches["TORQUE_STAGE1"]
        primary = sorted(
            [p for p in ps.patches if "Primary" in p.name],
            key=lambda x: x.offset
        )
        # Check stride between consecutive non-first entries
        for i in range(1, len(primary) - 1):
            stride = primary[i + 1].offset - primary[i].offset
            assert stride == 16, (
                f"Stride between primary[{i}] and [{i+1}] is {stride}, expected 16"
            )

    def test_list_confirmed_patches(self):
        patches = list_confirmed_patches("06J906026AF")
        assert "VMAX_275" in patches
        assert "VMAX_OFF" in patches
        assert "TORQUE_STAGE1" in patches

    def test_list_confirmed_unknown_pn(self):
        assert list_confirmed_patches("NONEXISTENT") == []

    def test_all_confirmed_patches_have_confirmed_children(self):
        """Every patch in a confirmed PatchSet should itself be confirmed."""
        for key, ps in PROFILE_06J906026AF.patches.items():
            if ps.confirmed:
                for p in ps.patches:
                    assert p.confirmed, (
                        f"Patch '{p.name}' in confirmed set '{key}' is not confirmed"
                    )


class TestConfirmedPatchesAgainstBinary:
    """
    Tests that apply patches to real binary data and verify correctness.
    Uses the stock binary values encoded in the patch definitions.
    """

    def test_vmax_patch_applies_to_mock_binary(self):
        """Build a minimal binary with stock value, apply patch, verify."""
        ps = PROFILE_06J906026AF.patches["VMAX_275"]
        p = ps.patches[0]

        # Build minimal binary with stock value at the right offset
        data = bytearray(p.offset + 4)
        struct.pack_into("<H", data, p.offset, p.original_value)

        # Verify original matches
        assert p.validate_original(bytes(data))

        # Apply
        assert p.apply(data)

        # Verify result
        result = struct.unpack_from("<H", data, p.offset)[0]
        assert result == p.patched_value


class TestEEPROMImmoMaps:
    """Tests for the confirmed EEPROM IMMO data maps."""

    def test_32kb_wfs4_profile_exists(self):
        m = EEPROM_IMMO_MAPS["06J906026AF_32KB_WFS4"]
        assert m.eeprom_size == 32768
        assert m.immo_gen == "WFS4"
        assert m.immo_diff_byte_count == 189

    def test_128kb_wfs5_profile_exists(self):
        m = EEPROM_IMMO_MAPS["1K0907115AL_128KB_WFS5"]
        assert m.eeprom_size == 131072
        assert m.immo_gen == "WFS5"
        assert m.immo_diff_byte_count == 147

    def test_vin_offsets_are_plausible(self):
        for key, m in EEPROM_IMMO_MAPS.items():
            for off in m.vin_offsets:
                assert 0 <= off < m.eeprom_size, (
                    f"{key}: VIN offset 0x{off:X} out of range"
                )

    def test_vag_pn_offsets_are_plausible(self):
        for key, m in EEPROM_IMMO_MAPS.items():
            for off in m.vag_pn_offsets:
                assert 0 <= off < m.eeprom_size, (
                    f"{key}: VAG PN offset 0x{off:X} out of range"
                )


class TestProfile07K906055M:
    """Tests for the 07K 2.5L ME17.5.5 profile."""

    def test_profile_exists(self):
        p = get_profile("07K906055M")
        assert p is not None
        assert p.ecu_variant == "ME17.5.5"
        assert p.processor == "TC1766"

    def test_vmax_patch(self):
        ps = FIRMWARE_PROFILES["07K906055M"].patches["VMAX_250"]
        assert ps.confirmed
        assert len(ps.patches) == 1
        p = ps.patches[0]
        assert p.offset == 0x056F62
        assert p.original_value == 0x4E98  # 20120
        assert p.patched_value == 0x61A8   # 25000

    def test_immo_off_patch(self):
        ps = FIRMWARE_PROFILES["07K906055M"].patches["IMMO_OFF"]
        assert ps.confirmed
        assert len(ps.patches) == 2
        # Flag + correction
        flag = ps.patches[0]
        assert flag.offset == 0x005630
        corr = ps.patches[1]
        assert corr.offset == 0x00FEF8

    def test_maps_exist(self):
        p = FIRMWARE_PROFILES["07K906055M"]
        assert len(p.maps) >= 1
        vmax = next(m for m in p.maps if "VMAX" in m.name)
        assert vmax.offset == 0x056F62
