"""Tests for preset_engine — applies standalone presets to real binaries."""
import struct
import pytest
from tricoretool.standalone_presets import PRESETS
from tricoretool.preset_engine import (
    apply_preset, format_apply_result, PatchResult, PresetApplyResult,
)


@pytest.fixture
def sgo_binary():
    """Load a real SGO binary for testing."""
    import os
    sgo_path = '/mnt/user-data/uploads/06J906026AF_4060.sgo'
    if not os.path.exists(sgo_path):
        pytest.skip("SGO test file not available")
    from tricoretool.sgo_unpack import unpack_sgo
    return bytearray(unpack_sgo(open(sgo_path, 'rb').read()).binary)


class TestOilPressurePreset:
    """Test AOUV force-high-pressure preset."""

    def test_oil_pressure_applies(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["oil_pressure_high"])
        assert result.applied == 2
        assert result.failed == 0

    def test_oil_pressure_poelnmot_zeroed(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["oil_pressure_high"])
        # Find POELNMOT patch
        p = next(r for r in result.patches if r.param_name == "POELNMOT")
        assert p.success
        assert "0 RPM" in p.new_value

    def test_oil_pressure_poelmilsol_zeroed(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["oil_pressure_high"])
        p = next(r for r in result.patches if r.param_name == "POELMILSOL")
        assert p.success
        assert "0.0 Nm" in p.new_value

    def test_oil_pressure_actually_writes(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["oil_pressure_high"])
        p = next(r for r in result.patches if r.param_name == "POELNMOT")
        val = struct.unpack_from("<H", sgo_binary, p.address)[0]
        assert val == 0


class TestSpeedLimiterPreset:
    """Test speed limiter removal."""

    def test_speed_applies(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["speed_remove"])
        assert result.applied == 1
        assert result.failed == 0

    def test_speed_value(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["speed_remove"])
        p = result.patches[0]
        assert p.success
        assert "655" in p.new_value  # 65535 / 100 = 655.35

    def test_speed_actually_writes(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["speed_remove"])
        p = result.patches[0]
        val = struct.unpack_from("<H", sgo_binary, p.address)[0]
        assert val == 65535


class TestVVTDisablePreset:
    """Test VVT disable (fixed cam gears)."""

    def test_vvt_applies_maps(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["vvt_disable"])
        # Should zero multiple VVT maps
        zeroed = [p for p in result.patches if p.success and p.action.value == "zero"]
        assert len(zeroed) >= 7  # At least 7 main VVT maps

    def test_vvt_maps_actually_zeroed(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["vvt_disable"])
        # Check that a zeroed map is actually all zeros
        for p in result.patches:
            if p.success and p.address and p.size_bytes and p.action.value == "zero":
                block = sgo_binary[p.address:p.address + p.size_bytes]
                assert all(b == 0 for b in block), \
                    f"Map at 0x{p.address:06X} not fully zeroed"
                break

    def test_vvt_cd_needs_manual(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["vvt_disable"])
        cd_patches = [p for p in result.patches if p.param_name.startswith("CD")]
        assert len(cd_patches) >= 3
        # CD codes can't be auto-resolved yet
        assert all(not p.success for p in cd_patches)


class TestTorqueUnlimitPreset:
    """Test torque model unlimit with map copy."""

    def test_torque_all_applied(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["torque_unlimit"])
        assert result.applied == 3
        assert result.failed == 0
        assert result.skipped == 0

    def test_torque_miop_raised(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["torque_unlimit"])
        p = next(r for r in result.patches if r.param_name == "KFMIOP")
        assert p.success
        assert "×1.20" in p.new_value

    def test_torque_mirls_copied(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["torque_unlimit"])
        p = next(r for r in result.patches if r.param_name == "KFMIRLS")
        assert p.success
        assert "copied from KFMIOP" in p.new_value

    def test_torque_mirls_matches_miop(self, sgo_binary):
        """After preset, KFMIRLS should match KFMIOP."""
        apply_preset(sgo_binary, PRESETS["torque_unlimit"])
        # KFMIOP at 0x040570, KFMIRLS at 0x0405F0 (128B offset)
        miop_addr = 0x040570
        mirl_addr = 0x0405F0
        for i in range(112):  # 8×7×2 = 112B
            assert sgo_binary[miop_addr + i] == sgo_binary[mirl_addr + i], \
                f"Byte {i} differs: MIOP=0x{sgo_binary[miop_addr+i]:02X} " \
                f"MIRLS=0x{sgo_binary[mirl_addr+i]:02X}"


class TestEmissionsPreset:
    """Test emissions delete (currently needs manual resolution)."""

    def test_emissions_reports_pending(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["emissions_race"])
        # All CD codes should report as needing manual resolution
        assert result.total_params == 27
        assert result.applied == 0  # None can be auto-applied yet


class TestPresetCombinations:
    """Test applying multiple presets together."""

    def test_oil_then_speed(self, sgo_binary):
        r1 = apply_preset(sgo_binary, PRESETS["oil_pressure_high"])
        r2 = apply_preset(sgo_binary, PRESETS["speed_remove"])
        assert r1.applied == 2
        assert r2.applied == 1

    def test_full_race_build(self, sgo_binary):
        """Apply VVT disable + torque unlimit + oil pressure + speed remove."""
        results = []
        for key in ["oil_pressure_high", "speed_remove", "vvt_disable", "torque_unlimit"]:
            r = apply_preset(sgo_binary, PRESETS[key])
            results.append(r)

        total_applied = sum(r.applied for r in results)
        assert total_applied >= 20  # Oil(2) + Speed(1) + VVT(~17) + Torque(3)


class TestFormatResult:
    """Test result formatting."""

    def test_format_success(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["speed_remove"])
        text = format_apply_result(result)
        assert "Speed Limiter Remove" in text
        assert "1/1 applied" in text
        assert "✓" in text

    def test_format_partial(self, sgo_binary):
        result = apply_preset(sgo_binary, PRESETS["vvt_disable"])
        text = format_apply_result(result)
        assert "VVT Disable" in text
        assert "✓" in text  # Some applied
        assert "○" in text  # Some pending
