"""Tests for the engine swap / standalone patch framework."""

import pytest

from tricoretool.swap_patches import (
    SwapCategory, SwapDifficulty, SwapPatchItem, SwapProfile,
    SWAP_PATCHES, SWAP_PROFILES, BENCH_WIRING,
    get_swap_checklist, print_swap_checklist,
)


class TestSwapDatabase:
    """Tests for the swap patch database."""

    def test_all_categories_populated(self):
        assert len(SWAP_PATCHES) >= 8
        expected = ["immo", "can_timeout", "speed_source", "fan_control",
                    "throttle", "emissions", "start_system", "cluster"]
        for cat in expected:
            assert cat in SWAP_PATCHES, f"Missing category: {cat}"

    def test_all_items_have_descriptions(self):
        for cat, items in SWAP_PATCHES.items():
            for item in items:
                assert item.description, f"{cat}/{item.name} missing description"

    def test_all_items_have_category(self):
        for cat, items in SWAP_PATCHES.items():
            for item in items:
                assert isinstance(item.category, SwapCategory)

    def test_all_items_have_difficulty(self):
        for cat, items in SWAP_PATCHES.items():
            for item in items:
                assert isinstance(item.difficulty, SwapDifficulty)

    def test_immo_patches_exist(self):
        assert len(SWAP_PATCHES["immo"]) >= 2

    def test_can_timeout_patches_exist(self):
        assert len(SWAP_PATCHES["can_timeout"]) >= 3

    def test_speed_source_patches_exist(self):
        assert len(SWAP_PATCHES["speed_source"]) >= 2

    def test_total_patch_items(self):
        total = sum(len(items) for items in SWAP_PATCHES.values())
        assert total >= 18, f"Expected 18+ swap items, got {total}"


class TestSwapProfiles:
    """Tests for pre-built swap profiles."""

    def test_ea888_mk2_profile(self):
        assert "EA888_MK2" in SWAP_PROFILES
        p = SWAP_PROFILES["EA888_MK2"]
        assert p.donor_ecu == "MED17.5"
        assert p.donor_engine == "CCTA"
        assert "MK2" in p.target_chassis

    def test_07k_mk2_profile(self):
        assert "07K_MK2" in SWAP_PROFILES
        p = SWAP_PROFILES["07K_MK2"]
        assert p.donor_ecu == "ME17.5.6"
        assert p.donor_engine == "CBTA"

    def test_ea837_custom_profile(self):
        assert "EA837_CUSTOM" in SWAP_PROFILES
        p = SWAP_PROFILES["EA837_CUSTOM"]
        assert p.donor_ecu == "MED17.1.6"
        assert p.donor_engine == "CGFA"

    def test_race_car_profile(self):
        assert "EA888_MK3_RACE" in SWAP_PROFILES

    def test_all_profiles_reference_valid_categories(self):
        for key, profile in SWAP_PROFILES.items():
            for cat in profile.categories:
                assert cat in SWAP_PATCHES, (
                    f"Profile {key} references unknown category: {cat}"
                )


class TestSwapChecklist:
    """Tests for checklist generation."""

    def test_get_checklist_ea888_mk2(self):
        items = get_swap_checklist("EA888_MK2")
        assert len(items) >= 15
        categories = {item.category for item in items}
        assert SwapCategory.IMMO in categories
        assert SwapCategory.CAN_TIMEOUT in categories
        assert SwapCategory.EMISSIONS in categories

    def test_get_checklist_07k_mk2(self):
        items = get_swap_checklist("07K_MK2")
        assert len(items) >= 12

    def test_get_checklist_invalid(self):
        with pytest.raises(ValueError, match="Unknown swap profile"):
            get_swap_checklist("NONEXISTENT")

    def test_print_checklist_runs(self):
        output = print_swap_checklist("EA888_MK2")
        assert "SWAP PROFILE" in output
        assert "MED17.5" in output
        assert "CCTA" in output
        assert "MK2" in output

    def test_print_checklist_includes_items(self):
        output = print_swap_checklist("EA888_MK2")
        assert "IMMO Delete" in output
        assert "CAN Timeout" in output

    def test_all_profiles_generate_checklists(self):
        for key in SWAP_PROFILES:
            items = get_swap_checklist(key)
            assert len(items) > 0, f"Profile {key} generated empty checklist"


class TestBenchWiring:
    """Tests for bench wiring reference."""

    def test_med17_5_wiring_exists(self):
        assert "MED17.5" in BENCH_WIRING
        w = BENCH_WIRING["MED17.5"]
        assert len(w.power_pins) >= 3
        assert len(w.can_pins) >= 2

    def test_bench_wiring_has_ground(self):
        w = BENCH_WIRING["MED17.5"]
        has_ground = any("GND" in v or "Ground" in v
                         for v in w.power_pins.values())
        assert has_ground

    def test_bench_wiring_has_12v(self):
        w = BENCH_WIRING["MED17.5"]
        has_12v = any("12V" in v for v in w.power_pins.values())
        assert has_12v
