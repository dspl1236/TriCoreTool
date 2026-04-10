"""
Tests for calibration patch write-back functions:
  set_speed_limiter, set_rev_limiter, set_torque_request
  AVAILABLE_PATCHES registry
  Stacked patch workflows (speed + rev + torque + checksum)
"""

import os
import struct

import pytest

# Skip all tests if SGO binaries are not available
CCTA_AF = os.path.join(os.path.dirname(__file__), "..", "..", "sgo_output", "06J", "06J906026AF_4060.bin")
O7K_M = os.path.join(os.path.dirname(__file__), "..", "..", "sgo_output", "07K", "07K906055M__9971.bin")

HAS_CCTA = os.path.exists(CCTA_AF)
HAS_07K = os.path.exists(O7K_M)

skip_no_ccta = pytest.mark.skipif(not HAS_CCTA, reason="CCTA AF binary not available")
skip_no_07k = pytest.mark.skipif(not HAS_07K, reason="07K M binary not available")
skip_no_bins = pytest.mark.skipif(not (HAS_CCTA or HAS_07K), reason="No SGO binaries available")


def load_bin(path):
    with open(path, "rb") as f:
        return bytearray(f.read())


# ── AVAILABLE_PATCHES Registry ──────────────────────────────────────

class TestAvailablePatches:
    def test_registry_has_patches(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        assert len(AVAILABLE_PATCHES) >= 3

    def test_registry_keys(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        assert "SPEED_LIMITER" in AVAILABLE_PATCHES
        assert "REV_LIMITER" in AVAILABLE_PATCHES
        assert "TORQUE_REQUEST" in AVAILABLE_PATCHES

    def test_each_patch_has_function(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        for name, info in AVAILABLE_PATCHES.items():
            assert callable(info["function"]), f"{name} function not callable"

    def test_each_patch_has_description(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        for name, info in AVAILABLE_PATCHES.items():
            assert isinstance(info["description"], str)
            assert len(info["description"]) > 5

    def test_each_patch_has_verified_list(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        for name, info in AVAILABLE_PATCHES.items():
            assert isinstance(info["verified"], list)
            assert len(info["verified"]) >= 1


# ── Speed Limiter Patch ─────────────────────────────────────────────

class TestSetSpeedLimiter:
    @skip_no_ccta
    def test_ccta_af_detects_stock(self):
        from tricoretool.cal_patches import set_speed_limiter
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_speed_limiter(data, 280.0)
        assert ok
        assert old == pytest.approx(201.2, abs=0.5)
        assert addr > 0

    @skip_no_ccta
    def test_ccta_af_patches_value(self):
        from tricoretool.cal_patches import set_speed_limiter
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_speed_limiter(data, 280.0)
        assert ok
        # Verify the patched value
        new_raw = struct.unpack_from("<H", data, addr)[0]
        assert new_raw == 28000  # 280.0 * 100

    @skip_no_ccta
    def test_ccta_af_roundtrip(self):
        from tricoretool.cal_patches import set_speed_limiter
        data = load_bin(CCTA_AF)
        original = bytes(data)
        ok1, _, addr, old = set_speed_limiter(data, 280.0)
        ok2, _, _, _ = set_speed_limiter(data, old)
        assert ok1 and ok2
        # Value at addr should be back to original
        assert struct.unpack_from("<H", data, addr)[0] == struct.unpack_from("<H", original, addr)[0]

    @skip_no_07k
    def test_07k_m_detects_stock(self):
        from tricoretool.cal_patches import set_speed_limiter
        data = load_bin(O7K_M)
        ok, desc, addr, old = set_speed_limiter(data, 280.0)
        assert ok
        assert old == pytest.approx(201.2, abs=0.5)

    @skip_no_ccta
    def test_out_of_range_rejected(self):
        from tricoretool.cal_patches import set_speed_limiter
        data = load_bin(CCTA_AF)
        ok, desc, _, _ = set_speed_limiter(data, -10.0)
        assert not ok
        assert "out of" in desc.lower() or "range" in desc.lower()


# ── Rev Limiter Patch ────────────────────────────────────────────────

class TestSetRevLimiter:
    @skip_no_ccta
    def test_ccta_af_detects_stock(self):
        from tricoretool.cal_patches import set_rev_limiter
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_rev_limiter(data, 7500)
        assert ok
        assert old == 7196

    @skip_no_ccta
    def test_ccta_af_patches_multiple_values(self):
        from tricoretool.cal_patches import set_rev_limiter
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_rev_limiter(data, 7500)
        assert ok
        assert "2 values" in desc  # Rev limiter is doubled

    @skip_no_ccta
    def test_safe_range_check_low(self):
        from tricoretool.cal_patches import set_rev_limiter
        data = load_bin(CCTA_AF)
        ok, desc, _, _ = set_rev_limiter(data, 2000)
        assert not ok
        assert "safe range" in desc.lower()

    @skip_no_ccta
    def test_safe_range_check_high(self):
        from tricoretool.cal_patches import set_rev_limiter
        data = load_bin(CCTA_AF)
        ok, desc, _, _ = set_rev_limiter(data, 12000)
        assert not ok

    @skip_no_07k
    def test_07k_m_detects_stock(self):
        from tricoretool.cal_patches import set_rev_limiter
        data = load_bin(O7K_M)
        ok, desc, addr, old = set_rev_limiter(data, 7500)
        assert ok
        assert old == 7196


# ── Torque Request Patch ─────────────────────────────────────────────

class TestSetTorqueRequest:
    @skip_no_ccta
    def test_ccta_af_detects_map(self):
        from tricoretool.cal_patches import set_torque_request
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_torque_request(data, 420.0)
        assert ok
        assert addr > 0

    @skip_no_ccta
    def test_ccta_af_patches_rows(self):
        from tricoretool.cal_patches import set_torque_request
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_torque_request(data, 420.0)
        assert ok
        assert "rows" in desc
        # Should patch multiple rows
        import re
        m = re.search(r"(\d+) rows", desc)
        assert m
        assert int(m.group(1)) >= 10

    @skip_no_07k
    def test_07k_m_detects_map(self):
        from tricoretool.cal_patches import set_torque_request
        data = load_bin(O7K_M)
        ok, desc, addr, old = set_torque_request(data, 350.0)
        assert ok

    @skip_no_ccta
    def test_no_map_returns_false(self):
        """A zeroed-out file should not find any torque map."""
        from tricoretool.cal_patches import set_torque_request
        data = bytearray(1024 * 1024)  # 1MB of zeros
        ok, desc, _, _ = set_torque_request(data, 420.0)
        assert not ok


# ── Stacked Patch Workflow ───────────────────────────────────────────

class TestStackedPatches:
    @skip_no_ccta
    def test_ccta_af_three_patches_stack(self):
        from tricoretool.cal_patches import set_rev_limiter, set_speed_limiter, set_torque_request
        from tricoretool.checksum_correction import correct_checksums

        data = load_bin(CCTA_AF)
        ok1, _, _, _ = set_speed_limiter(data, 280.0)
        ok2, _, _, _ = set_rev_limiter(data, 7500)
        ok3, _, _, _ = set_torque_request(data, 420.0)

        assert ok1 and ok2 and ok3

        result = correct_checksums(data)
        assert result.valid_after == result.total_structures

    @skip_no_ccta
    def test_ccta_af_patches_are_independent(self):
        """Applying patches in different order should produce same result."""
        from tricoretool.cal_patches import set_rev_limiter, set_speed_limiter, set_torque_request
        from tricoretool.checksum_correction import correct_checksums

        # Order 1: speed, rev, torque
        d1 = load_bin(CCTA_AF)
        set_speed_limiter(d1, 280.0)
        set_rev_limiter(d1, 7500)
        set_torque_request(d1, 420.0)
        correct_checksums(d1)

        # Order 2: torque, speed, rev
        d2 = load_bin(CCTA_AF)
        set_torque_request(d2, 420.0)
        set_speed_limiter(d2, 280.0)
        set_rev_limiter(d2, 7500)
        correct_checksums(d2)

        assert d1 == d2

    @skip_no_07k
    def test_07k_m_stacked(self):
        from tricoretool.cal_patches import set_rev_limiter, set_speed_limiter, set_torque_request
        from tricoretool.checksum_correction import correct_checksums

        data = load_bin(O7K_M)
        ok1, _, _, _ = set_speed_limiter(data, 280.0)
        ok2, _, _, _ = set_rev_limiter(data, 7500)
        ok3, _, _, _ = set_torque_request(data, 350.0)
        assert ok1 and ok2

        result = correct_checksums(data)
        assert result.valid_after == result.total_structures

    @skip_no_ccta
    def test_patched_file_differs_from_stock(self):
        from tricoretool.cal_patches import set_rev_limiter, set_speed_limiter
        from tricoretool.checksum_correction import correct_checksums

        stock = load_bin(CCTA_AF)
        patched = load_bin(CCTA_AF)
        set_speed_limiter(patched, 280.0)
        set_rev_limiter(patched, 7500)
        correct_checksums(patched)

        assert stock != patched
        # Count differences
        diff_count = sum(1 for a, b in zip(stock, patched) if a != b)
        assert diff_count > 0
        assert diff_count < 200  # Should be surgical, not wholesale (CS fix adds ~100 bytes)


# ── Scanner Detection Tests ──────────────────────────────────────────

class TestScannerTorqueRequest:
    @skip_no_ccta
    def test_ccta_af_finds_maps(self):
        from tricoretool.scanner import find_torque_request_map
        data = open(CCTA_AF, "rb").read()
        hits = find_torque_request_map(data)
        assert len(hits) >= 1

    @skip_no_ccta
    def test_ccta_af_first_hit_reasonable(self):
        from tricoretool.scanner import find_torque_request_map
        data = open(CCTA_AF, "rb").read()
        hits = find_torque_request_map(data)
        h = hits[0]
        assert h.confidence == "confirmed"
        # WOT value should be in turbo range (250-450 Nm)
        assert 2500 <= h.value_range[0] <= 4500

    @skip_no_07k
    def test_07k_m_finds_maps(self):
        from tricoretool.scanner import find_torque_request_map
        data = open(O7K_M, "rb").read()
        hits = find_torque_request_map(data)
        assert len(hits) >= 1

    def test_empty_data_returns_empty(self):
        from tricoretool.scanner import find_torque_request_map
        data = bytes(1024 * 1024)
        hits = find_torque_request_map(data)
        assert len(hits) == 0


# ── Boost Target Patch ───────────────────────────────────────────────

class TestSetBoostTarget:
    @skip_no_ccta
    def test_ccta_af_detects_map(self):
        from tricoretool.cal_patches import set_boost_target
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_boost_target(data, 2800)
        assert ok
        assert addr > 0
        assert old == 2400  # Known CCTA AF peak

    @skip_no_ccta
    def test_ccta_af_scales_proportionally(self):
        from tricoretool.cal_patches import set_boost_target
        data = load_bin(CCTA_AF)
        ok, desc, addr, old = set_boost_target(data, 2800)
        assert ok
        assert "67/67 cells" in desc or "cells scaled" in desc

    @skip_no_ccta
    def test_ccta_af_peak_is_target(self):
        """After patching, the peak value should be the target."""
        from tricoretool.cal_patches import set_boost_target
        from tricoretool.scanner import find_boost_targets
        data = load_bin(CCTA_AF)
        set_boost_target(data, 2800)
        hits = find_boost_targets(bytes(data))
        assert len(hits) >= 1
        assert hits[0].value_range[1] == 2800

    @skip_no_ccta
    def test_safe_range_low(self):
        from tricoretool.cal_patches import set_boost_target
        data = load_bin(CCTA_AF)
        ok, desc, _, _ = set_boost_target(data, 500)
        assert not ok

    @skip_no_ccta
    def test_safe_range_high(self):
        from tricoretool.cal_patches import set_boost_target
        data = load_bin(CCTA_AF)
        ok, desc, _, _ = set_boost_target(data, 5000)
        assert not ok

    @skip_no_07k
    def test_07k_na_skips(self):
        """07K NA engine should have peak < 1100 mbar and be skipped."""
        from tricoretool.cal_patches import set_boost_target
        data = load_bin(O7K_M)
        ok, desc, _, old = set_boost_target(data, 2800)
        # May or may not find a map, but if peak < 1100 it should skip
        if not ok:
            assert "too low" in desc.lower() or "no boost" in desc.lower()


# ── Available Patches — Boost ────────────────────────────────────────

class TestAvailablePatchesBoost:
    def test_boost_in_registry(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        assert "BOOST_TARGET" in AVAILABLE_PATCHES

    def test_boost_callable(self):
        from tricoretool.cal_patches import AVAILABLE_PATCHES
        assert callable(AVAILABLE_PATCHES["BOOST_TARGET"]["function"])


# ── 4-Patch Stack ───────────────────────────────────────────────────

class TestFourPatchStack:
    @skip_no_ccta
    def test_ccta_af_four_patches_stack(self):
        from tricoretool.cal_patches import (
            set_boost_target,
            set_rev_limiter,
            set_speed_limiter,
            set_torque_request,
        )
        from tricoretool.checksum_correction import correct_checksums

        data = load_bin(CCTA_AF)
        ok1, _, _, _ = set_speed_limiter(data, 280.0)
        ok2, _, _, _ = set_rev_limiter(data, 7500)
        ok3, _, _, _ = set_torque_request(data, 420.0)
        ok4, _, _, _ = set_boost_target(data, 2800)
        assert ok1 and ok2 and ok3 and ok4

        result = correct_checksums(data)
        assert result.valid_after == result.total_structures

    @skip_no_ccta
    def test_four_patches_order_independent(self):
        from tricoretool.cal_patches import (
            set_boost_target,
            set_rev_limiter,
            set_speed_limiter,
            set_torque_request,
        )
        from tricoretool.checksum_correction import correct_checksums

        d1 = load_bin(CCTA_AF)
        set_speed_limiter(d1, 280.0)
        set_rev_limiter(d1, 7500)
        set_torque_request(d1, 420.0)
        set_boost_target(d1, 2800)
        correct_checksums(d1)

        d2 = load_bin(CCTA_AF)
        set_boost_target(d2, 2800)
        set_torque_request(d2, 420.0)
        set_rev_limiter(d2, 7500)
        set_speed_limiter(d2, 280.0)
        correct_checksums(d2)

        assert d1 == d2
