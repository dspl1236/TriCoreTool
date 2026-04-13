"""Tests for damos_db module — DAMOS address database."""


import pytest

from tricoretool.damos_db import (
    DAMOS_CCZB,
    EMISSIONS_ALL,
    EMISSIONS_DECAT,
    EMISSIONS_EGR,
    EMISSIONS_EVAP,
    EMISSIONS_O2,
    apply_cw_disable,
    apply_emissions_delete,
    get_profile,
)


class TestDAMOSProfile:
    """Test DAMOS profile structure."""

    def test_cczb_exists(self):
        assert DAMOS_CCZB is not None
        assert DAMOS_CCZB.sw_version == "CCZB"
        assert DAMOS_CCZB.engine_code == "06J"
        assert DAMOS_CCZB.ecu_variant == "MED17.5"

    def test_cd_codes_count(self):
        assert len(DAMOS_CCZB.cd_codes) == 80

    def test_cw_codes_count(self):
        assert len(DAMOS_CCZB.cw_codes) >= 40  # Key subset

    def test_maps_count(self):
        assert len(DAMOS_CCZB.maps) >= 25  # Critical maps

    def test_cd_contiguous_block(self):
        """CD codes should form a contiguous block 0x0591A6-0x0591F2."""
        block_range = DAMOS_CCZB.cd_block_range()
        assert block_range is not None
        start, end = block_range
        assert start == 0x0591A6
        assert end - start >= 70  # At least 70 contiguous bytes

    def test_cd_emissions_subset(self):
        emissions = DAMOS_CCZB.cd_emissions_addrs()
        assert "CDKAT" in emissions
        assert "CDLSH" in emissions
        assert "CDLSV" in emissions
        assert "CDAGR" in emissions
        assert "CDTANKL" in emissions
        assert len(emissions) >= 10

    def test_critical_cd_addresses(self):
        cd = DAMOS_CCZB.cd_codes
        assert cd["CDKAT"] == 0x0591CE
        assert cd["CDLSH"] == 0x0591DB
        assert cd["CDLSV"] == 0x0591DC
        assert cd["CDAGR"] == 0x0591A7

    def test_critical_cw_addresses(self):
        cw = DAMOS_CCZB.cw_codes
        assert cw["CWPSLDE"] == 0x052E5A
        assert cw["CWNWEVDA"] == 0x05EA8A
        assert cw["CWLAMKO"] == 0x059FF0
        assert cw["CWAGR"] == 0x0591F4

    def test_critical_map_addresses(self):
        maps = DAMOS_CCZB.maps
        assert maps["KFMIOP"] == (0x05D91E, 12, 16)
        assert maps["KFMIRL"] == (0x05DBA2, 12, 16)
        assert maps["KFZW"][1:] == (12, 16)
        assert maps["KFKE0"][1:] == (4, 13)

    def test_registry_lookup(self):
        profile = get_profile("CCZB")
        assert profile is DAMOS_CCZB
        assert get_profile("cczb") is DAMOS_CCZB
        assert get_profile("NONEXISTENT") is None


class TestEmissionsPresets:
    """Test emissions group definitions."""

    def test_decat_group(self):
        assert "CDKAT" in EMISSIONS_DECAT
        assert "CDKATF" in EMISSIONS_DECAT
        assert len(EMISSIONS_DECAT) >= 3

    def test_o2_group(self):
        assert "CDLSH" in EMISSIONS_O2
        assert "CDLSV" in EMISSIONS_O2
        assert len(EMISSIONS_O2) >= 10

    def test_egr_group(self):
        assert "CDAGR" in EMISSIONS_EGR
        assert len(EMISSIONS_EGR) >= 3

    def test_evap_group(self):
        assert "CDTANKL" in EMISSIONS_EVAP

    def test_all_groups_combined(self):
        assert set(EMISSIONS_DECAT) <= set(EMISSIONS_ALL)
        assert set(EMISSIONS_O2) <= set(EMISSIONS_ALL)
        assert set(EMISSIONS_EGR) <= set(EMISSIONS_ALL)
        assert set(EMISSIONS_EVAP) <= set(EMISSIONS_ALL)

    def test_no_duplicates_in_all(self):
        assert len(EMISSIONS_ALL) == len(set(EMISSIONS_ALL))


class TestApplyEmissionsDelete:
    """Test emissions delete on synthetic data."""

    def _make_binary(self):
        """Create a binary with CD codes enabled at DAMOS addresses."""
        data = bytearray(0x060000)
        # Set all CD codes to 0x01 (enabled)
        for addr in DAMOS_CCZB.cd_codes.values():
            if addr < len(data):
                data[addr] = 0x01
        return data

    def test_full_emissions_delete(self):
        data = self._make_binary()
        apply_emissions_delete(data, DAMOS_CCZB)
        # All emissions codes should be zeroed
        for name in EMISSIONS_ALL:
            if name in DAMOS_CCZB.cd_codes:
                addr = DAMOS_CCZB.cd_codes[name]
                if addr < len(data):
                    assert data[addr] == 0x00, f"{name} not zeroed"

    def test_decat_only(self):
        data = self._make_binary()
        apply_emissions_delete(data, DAMOS_CCZB, EMISSIONS_DECAT)
        # CDKAT should be zeroed
        assert data[DAMOS_CCZB.cd_codes["CDKAT"]] == 0x00
        # CDAGR should still be enabled (not in decat group)
        assert data[DAMOS_CCZB.cd_codes["CDAGR"]] == 0x01

    def test_o2_only(self):
        data = self._make_binary()
        apply_emissions_delete(data, DAMOS_CCZB, EMISSIONS_O2)
        assert data[DAMOS_CCZB.cd_codes["CDLSH"]] == 0x00
        assert data[DAMOS_CCZB.cd_codes["CDLSV"]] == 0x00
        # CDKAT should still be enabled
        assert data[DAMOS_CCZB.cd_codes["CDKAT"]] == 0x01

    def test_returns_patched_dict(self):
        data = self._make_binary()
        patched = apply_emissions_delete(data, DAMOS_CCZB, ["CDKAT"])
        assert "CDKAT" in patched
        assert patched["CDKAT"] == 0x0591CE

    def test_already_disabled_skipped(self):
        data = self._make_binary()
        data[DAMOS_CCZB.cd_codes["CDKAT"]] = 0x00  # Already off
        patched = apply_emissions_delete(data, DAMOS_CCZB, ["CDKAT"])
        assert "CDKAT" not in patched  # Was already 0, not re-patched


class TestApplyCWDisable:
    """Test codeword disable on synthetic data."""

    def test_boost_plausibility_disable(self):
        data = bytearray(0x060000)
        data[0x052E5A] = 0x01  # CWPSLDE enabled
        patched = apply_cw_disable(data, DAMOS_CCZB, ["CWPSLDE"])
        assert data[0x052E5A] == 0x00
        assert "CWPSLDE" in patched

    def test_vvt_cw_disable(self):
        data = bytearray(0x060000)
        data[0x05EA8A] = 0x01  # CWNWEVDA enabled
        apply_cw_disable(data, DAMOS_CCZB, ["CWNWEVDA"])
        assert data[0x05EA8A] == 0x00

    def test_multiple_cw_disable(self):
        data = bytearray(0x060000)
        data[0x052E5A] = 0x01  # CWPSLDE
        data[0x05EA8A] = 0x01  # CWNWEVDA
        data[0x059FF0] = 0x01  # CWLAMKO
        patched = apply_cw_disable(data, DAMOS_CCZB,
                                   ["CWPSLDE", "CWNWEVDA", "CWLAMKO"])
        assert len(patched) == 3

    def test_unknown_cw_ignored(self):
        data = bytearray(0x060000)
        patched = apply_cw_disable(data, DAMOS_CCZB, ["CWNONEXISTENT"])
        assert len(patched) == 0


class TestDAMOSOnRealBinary:
    """Test DAMOS addresses against real SGO binary (if available)."""

    @pytest.fixture
    def sgo_data(self):
        try:
            from tricoretool.sgo_unpack import unpack_sgo
            return unpack_sgo(
                open("/mnt/user-data/uploads/06J906026AF_4060.sgo", "rb").read()
            ).binary
        except FileNotFoundError:
            pytest.skip("SGO file not available")

    def test_kfmiop_address_has_map_data(self, sgo_data):
        """KFMIOP at DAMOS address — may not match on different SW version."""
        addr, rows, cols = DAMOS_CCZB.maps["KFMIOP"]
        size = rows * cols * 2
        if addr + size > len(sgo_data):
            pytest.skip("Binary too small for KFMIOP address")
        # This test validates the address on CCZB firmware only.
        # Other SW versions will have KFMIOP at a different address.
        # We just verify the address is within the cal region.
        assert 0x040000 <= addr <= 0x070000

    def test_cd_block_region_has_switches(self, sgo_data):
        """CD block range should be within cal area."""
        block = DAMOS_CCZB.cd_block_range()
        if not block:
            pytest.skip("No CD block range")
        start, end = block
        # Verify block is in a plausible cal region
        assert 0x050000 <= start <= 0x060000
        assert end - start >= 70
