"""Tests for standalone_presets module."""
import pytest
from tricoretool.standalone_presets import (
    PRESETS, get_preset, get_presets_by_category, list_presets,
    validate_preset, PresetAction, StandalonePreset,
)


class TestPresetRegistry:
    """Verify all presets are properly registered."""

    def test_presets_exist(self):
        assert len(PRESETS) >= 8

    def test_all_presets_have_names(self):
        for key, preset in PRESETS.items():
            assert preset.name, f"{key} missing name"
            assert preset.description, f"{key} missing description"
            assert preset.category, f"{key} missing category"

    def test_all_presets_have_params(self):
        for key, preset in PRESETS.items():
            assert len(preset.params) >= 1, f"{key} has no params"

    def test_get_preset(self):
        p = get_preset("vvt_disable")
        assert p is not None
        assert p.name == "VVT Disable (Fixed Cam Gears)"

    def test_get_nonexistent_preset(self):
        assert get_preset("nonexistent") is None

    def test_list_presets(self):
        items = list_presets()
        assert len(items) >= 8
        keys = [k for k, _, _ in items]
        assert "vvt_disable" in keys
        assert "torque_unlimit" in keys
        assert "emissions_race" in keys


class TestPresetValidation:
    """Verify all preset params exist in FR database."""

    def test_vvt_disable_valid(self):
        missing = validate_preset(PRESETS["vvt_disable"])
        assert missing == [], f"Missing: {missing}"

    def test_torque_unlimit_valid(self):
        missing = validate_preset(PRESETS["torque_unlimit"])
        assert missing == [], f"Missing: {missing}"

    def test_boost_unlimit_valid(self):
        missing = validate_preset(PRESETS["boost_unlimit"])
        assert missing == [], f"Missing: {missing}"

    def test_emissions_race_valid(self):
        missing = validate_preset(PRESETS["emissions_race"])
        assert missing == [], f"Missing: {missing}"

    def test_oil_pressure_valid(self):
        missing = validate_preset(PRESETS["oil_pressure_high"])
        assert missing == [], f"Missing: {missing}"

    def test_lambda_wot_valid(self):
        missing = validate_preset(PRESETS["lambda_wot"])
        assert missing == [], f"Missing: {missing}"

    def test_knock_sensitivity_valid(self):
        missing = validate_preset(PRESETS["knock_sensitivity"])
        assert missing == [], f"Missing: {missing}"

    def test_all_presets_valid(self):
        """Every preset's params must exist in FR database."""
        for key, preset in PRESETS.items():
            missing = validate_preset(preset)
            assert missing == [], f"Preset '{key}' has missing params: {missing}"


class TestPresetContent:
    """Verify preset content makes sense."""

    def test_vvt_zeros_all_cam_maps(self):
        p = PRESETS["vvt_disable"]
        zero_maps = [pp.name for pp in p.params if pp.action == PresetAction.ZERO]
        assert "KFNWKHE" in zero_maps
        assert "KFNWSE" in zero_maps
        assert len(zero_maps) >= 7  # At least 7 cam maps

    def test_vvt_disables_diagnostics(self):
        p = PRESETS["vvt_disable"]
        cd_disables = [pp.name for pp in p.params if pp.action == PresetAction.DISABLE_CD]
        assert "CDNWS" in cd_disables
        assert len(cd_disables) >= 3

    def test_torque_copies_safety(self):
        p = PRESETS["torque_unlimit"]
        copies = [pp for pp in p.params if pp.action == PresetAction.COPY]
        assert len(copies) >= 1
        assert copies[0].name == "KFMIRLS"
        assert copies[0].source_name == "KFMIOP"

    def test_emissions_covers_all_subsystems(self):
        p = PRESETS["emissions_race"]
        cd_names = [pp.name for pp in p.params]
        # Must cover all major subsystems
        assert any("KAT" in n for n in cd_names), "Missing catalyst"
        assert any("LSH" in n or "LSV" in n for n in cd_names), "Missing O2"
        assert any("AGR" in n for n in cd_names), "Missing EGR"
        assert any("SAI" in n or "SLS" in n for n in cd_names), "Missing SAI"
        assert any("TKS" in n for n in cd_names), "Missing EVAP"

    def test_oil_pressure_sets_zero(self):
        p = PRESETS["oil_pressure_high"]
        for pp in p.params:
            assert pp.action == PresetAction.SET_SCALAR
            assert pp.target_value == 0

    def test_boost_requires_torque(self):
        p = PRESETS["boost_unlimit"]
        assert "torque_unlimit" in p.requires

    def test_all_presets_have_warnings_where_needed(self):
        # Safety-critical presets must have warnings
        for key in ["emissions_race", "torque_unlimit", "boost_unlimit", "lambda_wot", "knock_sensitivity"]:
            p = PRESETS[key]
            assert p.warning, f"{key} missing safety warning"


class TestPresetCategories:
    """Verify category organization."""

    def test_get_by_category(self):
        cam = get_presets_by_category("cam")
        assert len(cam) >= 1
        assert cam[0].key == "vvt_disable"

    def test_emissions_category(self):
        emissions = get_presets_by_category("emissions")
        assert len(emissions) >= 1

    def test_boost_category(self):
        boost = get_presets_by_category("boost")
        assert len(boost) >= 1
