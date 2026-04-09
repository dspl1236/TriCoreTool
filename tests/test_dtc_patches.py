"""Tests for DTC patching module."""

import pytest
from tricoretool.dtc_patches import (
    classify_dtc_blocks,
    dtc_all_off,
    dtc_enable_blocks_off,
    dtc_swap_kit,
    dtc_selective_off,
    diff_dtc_blocks,
    _is_alternating,
    DFCAnalysis,
)


class TestIsAlternating:
    def test_perfect_alternating(self):
        data = bytes([0, 1] * 50)
        assert _is_alternating(data) is True

    def test_not_alternating(self):
        data = bytes([0, 0, 1, 1, 1, 0, 0, 1, 1, 1, 0, 0])
        assert _is_alternating(data) is False

    def test_all_ones(self):
        data = bytes([1] * 50)
        assert _is_alternating(data) is False

    def test_too_short(self):
        data = bytes([0, 1, 0])
        assert _is_alternating(data) is False


class TestClassifyDTCBlocks:
    def _make_firmware_with_dfc(self, dfc_data, dfc_offset=0x42000,
                                 enable_data=None, enable_offset=0x41000):
        """Build a minimal firmware image with a DFC block."""
        data = bytearray(b'\xFF' * 0x80000)
        data[dfc_offset:dfc_offset + len(dfc_data)] = dfc_data
        if enable_data:
            data[enable_offset:enable_offset + len(enable_data)] = enable_data
        return bytes(data)

    def test_finds_primary_block(self):
        # Non-alternating DFC block
        dfc = bytes([0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1, 1] * 20)
        fw = self._make_firmware_with_dfc(dfc)
        analysis = classify_dtc_blocks(fw)
        assert analysis.primary_block is not None
        assert analysis.primary_block.length == len(dfc)

    def test_skips_alternating_block(self):
        # Alternating pattern should NOT be classified as primary
        alt = bytes([0, 1] * 200)
        fw = self._make_firmware_with_dfc(alt)
        analysis = classify_dtc_blocks(fw)
        assert analysis.primary_block is None

    def test_finds_enable_blocks(self):
        dfc = bytes([0, 0, 1, 1, 1, 0, 1] * 30)
        enable = bytes([1] * 120)
        fw = self._make_firmware_with_dfc(dfc, enable_data=enable)
        analysis = classify_dtc_blocks(fw)
        assert len(analysis.enable_blocks) >= 1
        assert analysis.enable_blocks[0].enabled_count == 120


class TestDTCAllOff:
    def test_zeros_all_enabled(self):
        data = bytearray(b'\xFF' * 0x80000)
        dfc = bytes([0, 0, 1, 1, 1, 0, 1, 1, 0, 1] * 20)
        offset = 0x42000
        data[offset:offset + len(dfc)] = dfc
        
        result = dtc_all_off(data)
        assert result.success
        assert result.bytes_changed > 0
        # All bytes in the DFC region should now be 0
        for i in range(len(dfc)):
            assert data[offset + i] == 0

    def test_returns_failure_on_empty(self):
        data = bytearray(b'\xFF' * 0x80000)
        result = dtc_all_off(data)
        assert not result.success


class TestDTCSwapKit:
    def test_disables_everything(self):
        data = bytearray(b'\xFF' * 0x80000)
        # DFC block
        dfc = bytes([0, 0, 1, 1, 1, 0, 1, 1, 0, 1] * 25)
        data[0x42000:0x42000 + len(dfc)] = dfc
        # Enable block
        enable = bytes([1] * 80)
        data[0x41000:0x41000 + len(enable)] = enable
        
        result = dtc_swap_kit(data)
        assert result.success
        assert result.blocks_modified >= 2
        assert "swap kit" in result.description.lower() or "disabled" in result.description.lower()

    def test_swap_kit_has_warnings(self):
        data = bytearray(b'\xFF' * 0x80000)
        dfc = bytes([0, 1] * 10 + [0, 0, 1, 1, 0] * 30)
        data[0x42000:0x42000 + len(dfc)] = dfc
        
        result = dtc_swap_kit(data)
        assert len(result.warnings) > 0


class TestDTCSelectiveOff:
    def test_disables_specific_indices(self):
        data = bytearray(b'\xFF' * 0x80000)
        # Build a realistic DFC block — ~50% ON ratio, non-alternating
        dfc = bytes([1, 1, 0, 0, 1, 0, 1, 1, 0, 0] * 20)
        data[0x42000:0x42000 + len(dfc)] = dfc
        
        result = dtc_selective_off(data, [0, 1, 4, 6, 7])
        assert result.success
        assert result.dtcs_disabled == 5
        # Verify specific bytes
        assert data[0x42000] == 0  # index 0 (was 1)
        assert data[0x42001] == 0  # index 1 (was 1)
        assert data[0x42004] == 0  # index 4 (was 1)


class TestDiffDTCBlocks:
    def test_detects_differences(self):
        stock = bytearray(b'\xFF' * 0x80000)
        mod = bytearray(b'\xFF' * 0x80000)
        
        dfc = bytes([1, 1, 1, 0, 0, 1, 1, 0] * 30)
        stock[0x42000:0x42000 + len(dfc)] = dfc
        
        # Modify: turn off index 0 and 1, turn on index 3
        mod_dfc = bytearray(dfc)
        mod_dfc[0] = 0
        mod_dfc[1] = 0
        mod_dfc[3] = 1
        mod[0x42000:0x42000 + len(mod_dfc)] = mod_dfc
        
        diffs = diff_dtc_blocks(bytes(stock), bytes(mod))
        assert len(diffs) == 3
        
        newly_off = [d for d in diffs if d.now_disabled]
        newly_on = [d for d in diffs if d.now_enabled]
        assert len(newly_off) == 2
        assert len(newly_on) == 1
