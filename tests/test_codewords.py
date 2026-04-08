"""Tests for the Bosch Funktionsrahmen codeword database."""

import pytest

from tricoretool.codewords import (
    BoschCodeword, CodewordCategory, CodewordType,
    LAMBDA_O2_CODEWORDS, LAMBDA_O2_ERROR_CLASSES,
    TUNING_MAP_CODEWORDS, EMISSIONS_CODEWORDS,
    CROSS_PATCHES,
    COMMUNITY_ADDRESS_EXAMPLES,
    get_all_codewords, get_codewords_by_category, get_switch_codewords,
    find_codeword_by_name, find_switch_clusters,
)


class TestCodewordDatabase:
    """Tests for codeword definitions."""

    def test_all_codewords_have_names(self):
        for cw in get_all_codewords():
            assert cw.name, f"Codeword missing name: {cw}"
            assert cw.english, f"Codeword {cw.name} missing English description"

    def test_all_codewords_have_category(self):
        for cw in get_all_codewords():
            assert isinstance(cw.category, CodewordCategory)

    def test_all_switch_codewords_have_stock_and_patch(self):
        for cw in get_switch_codewords():
            assert cw.stock_value is not None, f"{cw.name} missing stock_value"
            assert cw.patch_value is not None, f"{cw.name} missing patch_value"
            assert cw.stock_value != cw.patch_value, (
                f"{cw.name} stock == patch (no-op)"
            )

    def test_lambda_o2_codewords_count(self):
        assert len(LAMBDA_O2_CODEWORDS) >= 6

    def test_emissions_codewords_count(self):
        assert len(EMISSIONS_CODEWORDS) >= 3

    def test_tuning_map_codewords_count(self):
        assert len(TUNING_MAP_CODEWORDS) >= 10

    def test_cdkat_is_switch(self):
        cdkat = next(cw for cw in get_all_codewords() if cw.name == "CDKAT")
        assert cdkat.cw_type == CodewordType.SWITCH
        assert cdkat.stock_value == 1
        assert cdkat.patch_value == 0
        assert cdkat.category == CodewordCategory.CAT_DIAG

    def test_kfzw_is_map(self):
        kfzw = next(cw for cw in get_all_codewords() if cw.name == "KFZW")
        assert kfzw.cw_type == CodewordType.MAP_2D
        assert kfzw.category == CodewordCategory.IGNITION

    def test_kfmirl_kfmiop_both_exist(self):
        names = [cw.name for cw in get_all_codewords()]
        assert "KFMIRL" in names
        assert "KFMIOP" in names

    def test_no_duplicate_codeword_names(self):
        names = [cw.name for cw in get_all_codewords()]
        assert len(names) == len(set(names)), (
            f"Duplicate codeword names: "
            f"{[n for n in names if names.count(n) > 1]}"
        )

    def test_get_by_category_lambda(self):
        results = get_codewords_by_category(CodewordCategory.LAMBDA_DIAG)
        assert len(results) >= 3
        assert all(cw.category == CodewordCategory.LAMBDA_DIAG for cw in results)

    def test_get_switch_codewords(self):
        switches = get_switch_codewords()
        assert len(switches) >= 8
        assert all(cw.cw_type == CodewordType.SWITCH for cw in switches)


class TestCrossPatches:
    """Tests for cross-ECU patch templates."""

    def test_o2_delete_patch_exists(self):
        assert "O2_DELETE" in CROSS_PATCHES

    def test_full_decat_patch_exists(self):
        assert "FULL_DECAT" in CROSS_PATCHES

    def test_o2_delete_references_valid_codewords(self):
        all_names = {cw.name for cw in get_all_codewords()}
        patch = CROSS_PATCHES["O2_DELETE"]
        for cw_name in patch.codewords:
            assert cw_name in all_names, (
                f"O2_DELETE references unknown codeword: {cw_name}"
            )

    def test_full_decat_references_valid_codewords(self):
        all_names = {cw.name for cw in get_all_codewords()}
        patch = CROSS_PATCHES["FULL_DECAT"]
        for cw_name in patch.codewords:
            assert cw_name in all_names, (
                f"FULL_DECAT references unknown codeword: {cw_name}"
            )

    def test_all_patches_have_descriptions(self):
        for key, patch in CROSS_PATCHES.items():
            assert patch.description, f"Patch {key} missing description"

    def test_sai_delete_exists(self):
        assert "SAI_DELETE" in CROSS_PATCHES
        assert "CDSAI" in CROSS_PATCHES["SAI_DELETE"].codewords

    def test_egr_delete_exists(self):
        assert "EGR_DELETE" in CROSS_PATCHES
        assert "CDAGR" in CROSS_PATCHES["EGR_DELETE"].codewords

    def test_evap_delete_exists(self):
        assert "EVAP_DELETE" in CROSS_PATCHES
        assert "CDTKS" in CROSS_PATCHES["EVAP_DELETE"].codewords


class TestCommunityAddresses:
    """Tests for community-sourced address examples."""

    def test_examples_exist(self):
        assert len(COMMUNITY_ADDRESS_EXAMPLES) >= 3

    def test_addresses_are_plausible(self):
        for variant, addrs in COMMUNITY_ADDRESS_EXAMPLES.items():
            for name, addr in addrs.items():
                assert addr > 0, f"{variant}.{name} has zero address"
                assert addr < 0x200000, (
                    f"{variant}.{name} address 0x{addr:X} seems too high"
                )


class TestCodewordScanner:
    """Tests for binary scanning functions."""

    def test_find_codeword_by_name(self):
        data = b'\x00' * 100 + b'CDKAT' + b'\x00' * 100
        results = find_codeword_by_name(data, "CDKAT")
        assert len(results) == 1
        assert results[0] == 100

    def test_find_codeword_multiple(self):
        data = b'CDKAT' + b'\x00' * 50 + b'CDKAT'
        results = find_codeword_by_name(data, "CDKAT")
        assert len(results) == 2

    def test_find_codeword_not_found(self):
        data = b'\xFF' * 200
        results = find_codeword_by_name(data, "CDKAT")
        assert len(results) == 0

    def test_find_switch_clusters(self):
        data = bytearray([0x55] * 200)
        # Insert a cluster of switches
        data[80:96] = bytes([1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0])
        clusters = find_switch_clusters(bytes(data), min_cluster=8)
        assert len(clusters) >= 1
        start, length = clusters[0]
        assert 78 <= start <= 82
        assert length >= 8

    def test_find_switch_clusters_empty(self):
        data = bytes([0x55] * 200)
        clusters = find_switch_clusters(data, min_cluster=8)
        assert len(clusters) == 0

    def test_find_switch_clusters_with_region(self):
        data = bytearray(500)
        # Cluster in region
        data[100:120] = bytes([1, 0] * 10)
        # Cluster outside region
        data[300:320] = bytes([1, 0] * 10)
        clusters = find_switch_clusters(bytes(data),
                                        region_start=50, region_end=200,
                                        min_cluster=8)
        assert len(clusters) >= 1
        assert all(50 <= s < 200 for s, _ in clusters)
