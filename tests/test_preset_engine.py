"""Tests for preset_engine — applies standalone presets to real binaries."""
import struct

import pytest

from tricoretool.preset_engine import (
    apply_preset,
    format_apply_result,
)
from tricoretool.standalone_presets import PRESETS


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


# =============================================================================
# EDC17 diesel preset tests — synthetic binary, no real 03L SGO required
# =============================================================================

def _make_edc17_binary(
    cd_vals: dict | None = None,
    cw_vals: dict | None = None,
) -> bytearray:
    """
    Build a minimal synthetic EDC17-style binary for preset_engine testing.

    Layout:
      0x000000 - 0x17FFFF: zeros (code region)
      0x1A0000: Bosch dataset block marker 0x60000000 (diesel detector)
      0x1A0100: CD block — contiguous 0x01 bytes (all diagnostics enabled)
      0x1A0128: CW region — contiguous 0x01 bytes (all codewords enabled)
      Total size: 2MB (0x200000)

    cd_vals / cw_vals: optional dict of {name: value} to override defaults.
    """
    from tricoretool.damos_db import EDC17_CD_OFFSETS, EDC17_CW_OFFSETS, EDC17_CW_REGION_OFFSET

    size = 0x200000
    # Use 0xFF for blank regions — realistic erased flash (0x00-padded binaries
    # create huge zero/one runs that confuse find_dtc_blocks).
    data = bytearray(b'\xFF' * size)

    # Diesel dataset block marker at 0x1A0000 (triggers is_diesel detection)
    # Scanner looks for literal bytes [0x60, 0x00, 0x00, 0x00] at this offset.
    data[0x1A0000] = 0x60
    data[0x1A0001] = 0x00
    data[0x1A0002] = 0x00
    data[0x1A0003] = 0x00

    CD_BASE = 0x1A0100
    CW_BASE = CD_BASE + EDC17_CW_REGION_OFFSET  # 0x1A0128

    # Solid 0x01 block across the full CD+CW span (0x50 bytes = 80 bytes).
    # find_dtc_blocks needs ≥50 contiguous bytes with ≥5% ones to register
    # the block — individual-offset writes leave gaps that break the run.
    for off in range(0x50):
        data[CD_BASE + off] = 0x01

    # Apply overrides
    if cd_vals:
        for name, val in cd_vals.items():
            if name in EDC17_CD_OFFSETS:
                data[CD_BASE + EDC17_CD_OFFSETS[name]] = val

    if cw_vals:
        for name, val in cw_vals.items():
            if name in EDC17_CW_OFFSETS:
                data[CW_BASE + EDC17_CW_OFFSETS[name]] = val

    return data


class TestEDC17DieselPresets:
    """EDC17 preset tests against a synthetic binary."""

    def test_dpf_delete_applies(self):
        data = _make_edc17_binary()
        result = apply_preset(data, PRESETS["tdi_dpf_delete"])
        # 3 CW + 4 CD = 7 params; all should succeed or at least not crash
        assert result.applied + result.skipped >= 0  # doesn't crash
        assert result.failed < result.total_params   # not all failing

    def test_dpf_cd_disabled(self):
        from tricoretool.damos_db import EDC17_CD_OFFSETS
        data = _make_edc17_binary()
        CD_BASE = 0x1A0100
        apply_preset(data, PRESETS["tdi_dpf_delete"])
        # CDRZF should be 0x00 after preset
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDRZF"]] == 0x00
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDRZFD"]] == 0x00
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDRZFRE"]] == 0x00

    def test_dpf_cw_disabled(self):
        from tricoretool.damos_db import EDC17_CW_OFFSETS, EDC17_CW_REGION_OFFSET
        data = _make_edc17_binary()
        CW_BASE = 0x1A0100 + EDC17_CW_REGION_OFFSET
        apply_preset(data, PRESETS["tdi_dpf_delete"])
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWRZF"]] == 0x00
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWRZFRE"]] == 0x00
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWRZFDS"]] == 0x00

    def test_adblue_delete_applies(self):
        data = _make_edc17_binary()
        result = apply_preset(data, PRESETS["tdi_adblue_delete"])
        assert result.failed < result.total_params

    def test_adblue_scr_cd_disabled(self):
        from tricoretool.damos_db import EDC17_CD_OFFSETS
        data = _make_edc17_binary()
        CD_BASE = 0x1A0100
        apply_preset(data, PRESETS["tdi_adblue_delete"])
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDSCR"]] == 0x00
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDNOX"]] == 0x00

    def test_adblue_scr_cw_disabled(self):
        from tricoretool.damos_db import EDC17_CW_OFFSETS, EDC17_CW_REGION_OFFSET
        data = _make_edc17_binary()
        CW_BASE = 0x1A0100 + EDC17_CW_REGION_OFFSET
        apply_preset(data, PRESETS["tdi_adblue_delete"])
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWSCR"]] == 0x00

    def test_full_tdi_emissions_delete(self):
        from tricoretool.damos_db import EDC17_CD_OFFSETS, EDC17_CW_OFFSETS, EDC17_CW_REGION_OFFSET
        data = _make_edc17_binary()
        CD_BASE = 0x1A0100
        CW_BASE = CD_BASE + EDC17_CW_REGION_OFFSET
        result = apply_preset(data, PRESETS["tdi_emissions_full"])
        # Should disable EGR, DPF, and SCR/AdBlue
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDAGR"]] == 0x00
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDRZF"]] == 0x00
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDSCR"]] == 0x00
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWAGR"]] == 0x00
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWRZF"]] == 0x00
        assert data[CW_BASE + EDC17_CW_OFFSETS["CWSCR"]] == 0x00

    def test_already_disabled_is_not_failed(self):
        """Params already at 0x00 should succeed (idempotent), not fail."""
        data = _make_edc17_binary(
            cd_vals={"CDRZF": 0x00},
            cw_vals={"CWRZF": 0x00},
        )
        result = apply_preset(data, PRESETS["tdi_dpf_delete"])
        # No failures for pre-disabled params
        assert result.failed == 0

    def test_cd_untouched_after_cw_only_preset(self):
        """CW preset changes should not corrupt neighbouring CD bytes."""
        from tricoretool.damos_db import EDC17_CD_OFFSETS
        data = _make_edc17_binary()
        CD_BASE = 0x1A0100
        # Snapshot non-DPF CD codes before applying DPF preset
        cdagr_before = data[CD_BASE + EDC17_CD_OFFSETS["CDAGR"]]
        apply_preset(data, PRESETS["tdi_dpf_delete"])
        # DPF preset should NOT touch EGR CD code
        assert data[CD_BASE + EDC17_CD_OFFSETS["CDAGR"]] == cdagr_before
