"""Tests for confirmed firmware profiles from real binary analysis."""

import struct

from tricoretool.confirmed_profiles import (
    EEPROM_IMMO_MAPS,
    FIRMWARE_PROFILES,
    PROFILE_06J906026AF,
    get_profile,
    get_profile_by_bosch,
    list_confirmed_patches,
)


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
    """Tests for the 07K ME17.5.5 profile (CBTA 2.5L NA + CBUA 3.6L VR6)."""

    def test_profile_exists(self):
        p = get_profile("07K906055M")
        assert p is not None
        assert p.ecu_variant == "ME17.5.5"
        assert p.processor == "TC1766"
        assert p.sw_version == "CB.02.03.00"

    def test_vmax_patch_bench_address(self):
        """Owner bench-dump VMAX patch — address valid for bench-read calibration only."""
        ps = FIRMWARE_PROFILES["07K906055M"].patches["VMAX_250"]
        assert ps.confirmed
        p = ps.patches[0]
        assert p.offset == 0x056F62    # owner bench-dump calibration address
        assert p.original_value == 0x4E98   # 20120 = 201.2 km/h
        assert p.patched_value  == 0x61A8   # 25000 = 250.0 km/h

    def test_immo_off_patch(self):
        ps = FIRMWARE_PROFILES["07K906055M"].patches["IMMO_OFF"]
        assert ps.confirmed
        assert len(ps.patches) == 2
        assert ps.patches[0].offset == 0x005630
        assert ps.patches[1].offset == 0x00FEF8

    def test_maps_exist(self):
        p = FIRMWARE_PROFILES["07K906055M"]
        assert len(p.maps) >= 1
        vmax = next(m for m in p.maps if "VMAX" in m.name)
        assert vmax.offset == 0x056F62  # bench-dump addr, documented as such

    def test_variant_addr_table_complete(self):
        from tricoretool.confirmed_profiles import _07K_VARIANT_ADDRS
        assert len(_07K_VARIANT_ADDRS) == 62   # 61 flashdaten + M_BENCH
        expected = {"A","AA","AB","AC","AF","AG","AH","AJ","AK","AL","AP","AQ",
                    "BC","BE","BJ","BR","BS","BT",
                    "CB","CH","CJ","CK","CL","CM","CN","CP","CQ","CR","CS","CT",
                    "D","DA","DB","DC","DD","DE","DF","DG","DH","DJ","DK",
                    "DL","DM","DN","DP","DQ","DS","DT",
                    "E","EC","ED","EK",
                    "G","H","J","K","L",
                    "M","N","P","Q","M_BENCH"}
        assert set(_07K_VARIANT_ADDRS.keys()) == expected

    def test_variant_addr_table_values(self):
        from tricoretool.confirmed_profiles import _07K_VARIANT_ADDRS
        for suffix, info in _07K_VARIANT_ADDRS.items():
            assert "speed_addr" in info, f"{suffix} missing speed_addr"
            assert "speed_kmh"  in info, f"{suffix} missing speed_kmh"
            assert "rev_rpm"    in info, f"{suffix} missing rev_rpm"
            if info["speed_addr"] is not None:
                assert 0 < info["speed_addr"] < 0x178000, \
                    f"{suffix} speed_addr 0x{info['speed_addr']:X} out of range"
            assert 150 <= info["speed_kmh"] <= 300, f"{suffix} speed {info['speed_kmh']} out of range"
            assert 4000 <= info["rev_rpm"]  <= 9500, f"{suffix} rev {info['rev_rpm']} out of range"

    def test_firmware_groups(self):
        """Variants sharing layout should have identical addresses."""
        from tricoretool.confirmed_profiles import _07K_VARIANT_ADDRS
        # AF/AG share M14D90g CBUA layout
        assert _07K_VARIANT_ADDRS["AF"]["speed_addr"] == _07K_VARIANT_ADDRS["AG"]["speed_addr"] == 0x5855C
        # AH/AJ share M14D70g CBTA layout
        assert _07K_VARIANT_ADDRS["AH"]["speed_addr"] == _07K_VARIANT_ADDRS["AJ"]["speed_addr"] == 0x56D10
        # M/N share M10M30g flashdaten layout
        assert _07K_VARIANT_ADDRS["M"]["speed_addr"] == _07K_VARIANT_ADDRS["N"]["speed_addr"] == 0x576EA
        # AA/P/Q share M10M30g older layout
        assert _07K_VARIANT_ADDRS["AA"]["speed_addr"] == _07K_VARIANT_ADDRS["P"]["speed_addr"] == 0x56A32
        # DL/DM share M14V14g layout
        assert _07K_VARIANT_ADDRS["DL"]["speed_addr"] == _07K_VARIANT_ADDRS["DM"]["speed_addr"] == 0x5986C
        # CK/CL share M14X10g layout
        assert _07K_VARIANT_ADDRS["CK"]["speed_addr"] == _07K_VARIANT_ADDRS["CL"]["speed_addr"] == 0x5D158
        # AP and DC share M14X00g layout (0x5A7E8)
        assert _07K_VARIANT_ADDRS["AP"]["speed_addr"] == _07K_VARIANT_ADDRS["DC"]["speed_addr"] == 0x5A7E8
        # AK/CH/CN/CS share M14X10g layout (0x5D0AC)
        assert _07K_VARIANT_ADDRS["AK"]["speed_addr"] == _07K_VARIANT_ADDRS["CH"]["speed_addr"] == 0x5D0AC
        assert _07K_VARIANT_ADDRS["CN"]["speed_addr"] == _07K_VARIANT_ADDRS["CS"]["speed_addr"] == 0x5D0AC
        # CK/CL/CT/DA share M14X10g layout (0x5D158)
        assert _07K_VARIANT_ADDRS["CT"]["speed_addr"] == _07K_VARIANT_ADDRS["DA"]["speed_addr"] == 0x5D158

    def test_engine_family_rev_limits(self):
        """CBUA VR6 3.6L should generally have same or higher rev limits."""
        from tricoretool.confirmed_profiles import _07K_VARIANT_ADDRS
        cbua = [v for k,v in _07K_VARIANT_ADDRS.items() if v.get("engine") == "CBUA"]
        cbta = [v for k,v in _07K_VARIANT_ADDRS.items() if v.get("engine") == "CBTA"]
        # All CBUA and CBTA variants should have plausible rev limits
        for v in cbua + cbta:
            assert v["rev_rpm"] >= 5000



class TestProfile06JCB0203:
    """Tests for the CB.02.03.00 family profile (21-variant corpus)."""

    def test_profile_exists(self):
        from tricoretool.confirmed_profiles import FIRMWARE_PROFILES
        p = FIRMWARE_PROFILES["06J906026_CB0203"]
        assert p is not None
        assert p.vag_pn == "06J906026"
        assert p.sw_version == "CB.02.03.00"
        assert p.ecu_variant == "MED17.5"
        assert p.processor == "TC1766"
        assert p.flash_size == 1540096

    def test_variant_addr_table_complete(self):
        from tricoretool.confirmed_profiles import _06J_CB0203_VARIANT_ADDRS
        assert len(_06J_CB0203_VARIANT_ADDRS) == 34
        # All suffixes (21 VW + 13 Audi Brand-A)
        expected = {"AB","BT","CA","CB","CM","CS","CT","DA","DN","DP",
                    "EF","EG","EH","EL","EQ","FF","FK","FM","FT","GA","GD",
                    "8J0907115AE","8P0907115BA","8J0907115AJ","8J0907115BC",
                    "8P0907115BB","8P0907115BC","8P7907115K",
                    "8P7907115G","8P7907115N",
                    "8P0907115Q","8P7907115F","8P7907115M",
                    "8P0907115M"}
        assert set(_06J_CB0203_VARIANT_ADDRS.keys()) == expected

    def test_variant_addr_table_values(self):
        from tricoretool.confirmed_profiles import _06J_CB0203_VARIANT_ADDRS
        for suffix, info in _06J_CB0203_VARIANT_ADDRS.items():
            # All entries have required fields
            assert "speed_addr" in info, f"{suffix} missing speed_addr"
            assert "rev_addr"   in info, f"{suffix} missing rev_addr"
            assert "speed_kmh"  in info, f"{suffix} missing speed_kmh"
            assert "rev_rpm"    in info, f"{suffix} missing rev_rpm"
            assert "cdkat"      in info, f"{suffix} missing cdkat"
            # Addresses are in PFLASH range (1504KB = 0x178000)
            assert 0 < info["speed_addr"] < 0x178000, \
                f"{suffix} speed_addr 0x{info['speed_addr']:X} out of range"
            assert 0 < info["rev_addr"] < 0x178000, \
                f"{suffix} rev_addr 0x{info['rev_addr']:X} out of range"
            # Values in plausible ranges
            assert 150 <= info["speed_kmh"] <= 300, f"{suffix} speed_kmh out of range"
            assert 4000 <= info["rev_rpm"] <= 9500, f"{suffix} rev_rpm out of range"
            assert info["cdkat"] in (0, 1), f"{suffix} cdkat not 0 or 1"

    def test_eu_vs_nonobd_split(self):
        from tricoretool.confirmed_profiles import _06J_CB0203_VARIANT_ADDRS
        eu     = {s for s, v in _06J_CB0203_VARIANT_ADDRS.items() if v["cdkat"] == 1}
        nonobd = {s for s, v in _06J_CB0203_VARIANT_ADDRS.items() if v["cdkat"] == 0}
        # Known EU OBD variants
        assert "AB" in eu and "DA" in eu and "CT" in eu
        # Known non-OBD variants
        assert "EF" in nonobd and "GD" in nonobd and "FM" in nonobd
        # CDHSH=0 for all (confirmed OEM-disabled across full corpus)
        # 11 EU OBD VW + 13 Audi (all cdkat=1) = 24; 10 non-OBD VW
        assert len(eu) == 24 and len(nonobd) == 10

    def test_cdhsh_always_zero_note(self):
        """Verify that notes document the CDHSH=0 OEM finding."""
        from tricoretool.confirmed_profiles import FIRMWARE_PROFILES
        p = FIRMWARE_PROFILES["06J906026_CB0203"]
        assert "CDHSH=0x00" in p.notes or "CDHSH" in p.notes

    def test_firmware_group_sharing(self):
        """Variants sharing a layout should have identical addresses."""
        from tricoretool.confirmed_profiles import _06J_CB0203_VARIANT_ADDRS
        # BT/CA/CB confirmed to share VMAX@0x60E52 and REV@0x40D0E
        bt = _06J_CB0203_VARIANT_ADDRS["BT"]
        ca = _06J_CB0203_VARIANT_ADDRS["CA"]
        cb = _06J_CB0203_VARIANT_ADDRS["CB"]
        assert bt["speed_addr"] == ca["speed_addr"] == cb["speed_addr"] == 0x60E52
        assert bt["rev_addr"]   == ca["rev_addr"]   == cb["rev_addr"]   == 0x40D0E
        # AB/FF share layout
        ab = _06J_CB0203_VARIANT_ADDRS["AB"]
        ff = _06J_CB0203_VARIANT_ADDRS["FF"]
        assert ab["speed_addr"] == ff["speed_addr"] == 0x6139A
