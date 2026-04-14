"""Tests for fr_database module — Bosch Funktionsrahmen parameter database."""
from tricoretool.fr_database import (
    _ALL_PARAMS,
    AOUV_PARAMS,
    CONFIRMED_DIMENSIONS,
    CORE_CODEWORDS,
    CORE_CURVES,
    CORE_DIAGNOSTICS,
    CORE_MAPS,
    ParamType,
    TuningCategory,
    describe_param,
    get_params_by_category,
    identify_map_candidate,
)


class TestFRDatabaseIntegrity:
    """Verify the database is consistent and well-formed."""

    def test_all_params_have_unique_names(self):
        names = [p.name for p in CORE_MAPS + CORE_CURVES + CORE_CODEWORDS
                 + CORE_DIAGNOSTICS + AOUV_PARAMS]
        assert len(names) == len(set(names)), \
            f"Duplicate names: {[n for n in names if names.count(n) > 1]}"

    def test_all_params_in_lookup(self):
        from tricoretool.fr_database import DIESEL_CODEWORDS, DIESEL_DIAGNOSTICS
        all_lists = (CORE_MAPS + CORE_CURVES + CORE_CODEWORDS + CORE_DIAGNOSTICS
                     + AOUV_PARAMS + DIESEL_CODEWORDS + DIESEL_DIAGNOSTICS)
        assert len(_ALL_PARAMS) == len(all_lists)
        for p in all_lists:
            assert p.name in _ALL_PARAMS

    def test_param_types_correct(self):
        for p in CORE_MAPS:
            assert p.param_type == ParamType.KF
        for p in CORE_CURVES:
            assert p.param_type == ParamType.KL
        for p in CORE_CODEWORDS:
            assert p.param_type == ParamType.CW
        for p in CORE_DIAGNOSTICS:
            assert p.param_type == ParamType.CD
        for p in AOUV_PARAMS:
            assert p.param_type == ParamType.FW

    def test_all_params_have_english(self):
        for name, p in _ALL_PARAMS.items():
            assert p.english, f"{name} missing English description"
            assert len(p.english) > 5, f"{name} English too short: {p.english}"

    def test_all_params_have_german(self):
        for name, p in _ALL_PARAMS.items():
            assert p.german, f"{name} missing German name"

    def test_all_params_have_category(self):
        for name, p in _ALL_PARAMS.items():
            assert isinstance(p.category, TuningCategory), \
                f"{name} has invalid category: {p.category}"

    def test_database_size(self):
        assert len(CORE_MAPS) >= 280
        assert len(CORE_CURVES) >= 100
        assert len(CORE_CODEWORDS) >= 70
        assert len(CORE_DIAGNOSTICS) >= 55
        assert len(AOUV_PARAMS) >= 9
        assert len(_ALL_PARAMS) >= 520

    def test_confirmed_dimensions_size(self):
        assert len(CONFIRMED_DIMENSIONS) >= 197


class TestConfirmedDimensions:
    """Verify dimension data is sane."""

    def test_all_dimensions_positive(self):
        for name, (r, c) in CONFIRMED_DIMENSIONS.items():
            assert r > 0, f"{name} has 0 rows"
            assert c > 0, f"{name} has 0 cols"
            assert r <= 16, f"{name} has {r} rows (>16)"
            assert c <= 16, f"{name} has {c} cols (>16)"

    def test_ignition_maps_are_12x16(self):
        ign_maps = ['KFZWOP', 'KFZWOP2', 'KFZWMN', 'KFZW', 'KFZW2',
                     'KFZWLB1', 'KFZWLB2']
        for name in ign_maps:
            if name in CONFIRMED_DIMENSIONS:
                r, c = CONFIRMED_DIMENSIONS[name]
                assert (r, c) == (12, 16), f"{name} should be 12×16, got {r}×{c}"

    def test_torque_maps_are_8x7(self):
        for name in ['KFMIOP', 'KFMIRL', 'KFMIRLS']:
            r, c = CONFIRMED_DIMENSIONS[name]
            assert (r, c) == (8, 7), f"{name} should be 8×7, got {r}×{c}"

    def test_rail_pressure_maps_are_8x16(self):
        rp_maps = ['KFPRSOL', 'KFPRSOLHOM', 'KFPRSOLHKS', 'KFPRSOLKH']
        for name in rp_maps:
            r, c = CONFIRMED_DIMENSIONS[name]
            assert (r, c) == (8, 16), f"{name} should be 8×16, got {r}×{c}"

    def test_lambda_map_is_6x6(self):
        r, c = CONFIRMED_DIMENSIONS['KFLAMKR']
        assert (r, c) == (6, 6)

    def test_boost_request_is_5x13(self):
        r, c = CONFIRMED_DIMENSIONS['KFLDRAPP']
        assert (r, c) == (5, 13)


class TestIdentifyMapCandidate:
    """Test FR identification of scanner-discovered maps."""

    def test_identify_torque_map(self):
        # 8×7 = 112B, values 0-5000 (0-500 Nm at 0.1 scale)
        fr = identify_map_candidate("TORQUE_MAP", 0, 5000, 112)
        assert fr is not None
        assert fr.category == TuningCategory.TORQUE

    def test_identify_ignition_map(self):
        # 12×16 = 384B, values typical for ignition
        fr = identify_map_candidate("IGNITION_MAP", 0, 50, 384)
        assert fr is not None
        assert fr.category == TuningCategory.IGNITION

    def test_identify_boost_map(self):
        # Boost map with typical mbar values
        fr = identify_map_candidate("BOOST_MAP", 800, 2500, 130)
        assert fr is not None
        assert fr.category == TuningCategory.BOOST

    def test_identify_lambda_table(self):
        # Lambda table 6×6=72B, uint8 values
        fr = identify_map_candidate("LAMBDA_TABLE", 90, 160, 72)
        assert fr is not None

    def test_returns_none_for_unknown(self):
        # Garbage values
        fr = identify_map_candidate("UNKNOWN_TYPE", 0, 0, 7)
        assert fr is None


class TestDescribeParam:
    """Test parameter description function."""

    def test_describe_known_param(self):
        desc = describe_param("KFZWOP")
        assert desc is not None
        assert "ignition" in desc.lower() or "zündwinkel" in desc.lower()

    def test_describe_unknown_param(self):
        desc = describe_param("KFNOTREAL")
        # Returns a fallback string, not None
        assert desc is not None

    def test_describe_cd_param(self):
        desc = describe_param("CDAGR")
        assert desc is not None
        assert "EGR" in desc.upper() or "agr" in desc.lower()


class TestGetParamsByCategory:
    """Test category filtering."""

    def test_get_boost_params(self):
        boost = get_params_by_category(TuningCategory.BOOST)
        assert len(boost) >= 40
        assert all(p.category == TuningCategory.BOOST for p in boost)

    def test_get_ignition_params(self):
        ign = get_params_by_category(TuningCategory.IGNITION)
        assert len(ign) >= 15
        kf_names = [p.name for p in ign if p.param_type == ParamType.KF]
        assert "KFZWOP" in kf_names or "KFZW" in kf_names

    def test_most_categories_have_params(self):
        # Some categories defined in enum may not have params yet
        populated = 0
        for cat in TuningCategory:
            params = get_params_by_category(cat)
            if len(params) >= 1:
                populated += 1
        assert populated >= 14, f"Only {populated} categories have params"


class TestAOUVParams:
    """Test AOUV oil pressure parameters."""

    def test_aouv_has_key_params(self):
        names = {p.name for p in AOUV_PARAMS}
        assert "POELNMOT" in names
        assert "POELMILSOL" in names

    def test_aouv_rpm_threshold(self):
        p = _ALL_PARAMS["POELNMOT"]
        assert p.unit == "RPM"
        assert p.value_max >= 8000

    def test_aouv_torque_threshold(self):
        p = _ALL_PARAMS["POELMILSOL"]
        assert p.unit == "Nm"
        assert p.scale == 0.1
