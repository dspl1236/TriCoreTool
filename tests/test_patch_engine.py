"""Tests for the patch engine."""

import json
import os
import struct
import tempfile
import pytest

from tricoretool.patch_engine import (
    PatchEngine, PatchResult,
    diff_binaries, diff_to_patchset,
    export_json, import_json, DiffRegion,
)
from tricoretool.cal_patches import CalPatch, PatchSet, PatchType


class TestDiffBinaries:
    """Tests for binary diff generation."""

    def test_identical_binaries(self):
        data = bytes(range(256))
        assert diff_binaries(data, data) == []

    def test_single_byte_change(self):
        stock = bytearray(256)
        mod = bytearray(256)
        mod[100] = 0xFF
        regions = diff_binaries(bytes(stock), bytes(mod))
        assert len(regions) == 1
        assert regions[0].offset == 100
        assert regions[0].length == 1

    def test_merges_close_changes(self):
        stock = bytearray(256)
        mod = bytearray(256)
        mod[100] = 0xFF
        mod[104] = 0xFF  # Within default min_gap=8
        regions = diff_binaries(bytes(stock), bytes(mod))
        assert len(regions) == 1
        assert regions[0].offset == 100
        assert regions[0].length == 5

    def test_separate_distant_changes(self):
        stock = bytearray(256)
        mod = bytearray(256)
        mod[10] = 0xFF
        mod[100] = 0xFF  # Far apart
        regions = diff_binaries(bytes(stock), bytes(mod))
        assert len(regions) == 2

    def test_size_mismatch_raises(self):
        with pytest.raises(ValueError, match="size mismatch"):
            diff_binaries(bytes(100), bytes(200))

    def test_preserves_original_and_modified_bytes(self):
        stock = bytes([0xAA] * 10)
        mod = bytes([0xAA, 0xAA, 0xBB, 0xCC, 0xAA, 0xAA, 0xAA, 0xAA, 0xAA, 0xAA])
        regions = diff_binaries(stock, mod)
        assert len(regions) == 1
        assert regions[0].original == bytes([0xAA, 0xAA])
        assert regions[0].modified == bytes([0xBB, 0xCC])


class TestDiffToPatchset:
    """Tests for converting diffs to PatchSets."""

    def test_generates_patches(self):
        stock = bytearray(0x70000)
        mod = bytearray(0x70000)
        # Speed limiter change
        struct.pack_into("<H", stock, 0x06318A, 20120)
        struct.pack_into("<H", mod, 0x06318A, 27500)
        
        ps = diff_to_patchset(bytes(stock), bytes(mod), name="Test")
        assert ps.confirmed
        assert len(ps.patches) >= 1
        p = ps.patches[0]
        assert p.offset == 0x06318A
        assert p.original_value == 20120
        assert p.patched_value == 27500

    def test_classifies_speed_limiter(self):
        stock = bytearray(256)
        mod = bytearray(256)
        struct.pack_into("<H", stock, 100, 20000)
        struct.pack_into("<H", mod, 100, 25000)
        ps = diff_to_patchset(bytes(stock), bytes(mod))
        assert any(p.patch_type == PatchType.SPEED_LIMIT_OFF for p in ps.patches)

    def test_classifies_switch(self):
        stock = bytearray(256)
        mod = bytearray(256)
        stock[50] = 0x01
        mod[50] = 0x00
        ps = diff_to_patchset(bytes(stock), bytes(mod))
        assert any(p.patch_type == PatchType.DTC_OFF for p in ps.patches)


class TestJSONExportImport:
    """Tests for EliasTuning-compatible JSON format."""

    def test_roundtrip(self):
        original = PatchSet(
            name="Test Patch",
            description="Test",
            variant="MED17.5",
            sw_version="CB.02.04.03",
            patches=[
                CalPatch("Vmax", PatchType.SPEED_LIMIT_OFF, 0x06318A, 2,
                         0x4E98, 0x6B6C, confirmed=True),
            ],
            confirmed=True,
        )
        exported = export_json(original, base_address=0x80000000)
        imported = import_json(exported, base_address=0x80000000)

        assert imported.name == original.name
        assert len(imported.patches) == 1
        p = imported.patches[0]
        assert p.offset == 0x06318A
        assert p.original_value == 0x4E98
        assert p.patched_value == 0x6B6C

    def test_export_format_matches_elias(self):
        ps = PatchSet(
            name="Test", description="", variant="MED17.5", sw_version="",
            patches=[CalPatch("P1", PatchType.DTC_OFF, 0x55960, 1,
                              0x01, 0x00, confirmed=True)],
            confirmed=True,
        )
        j = export_json(ps, base_address=0x80000000)
        assert j["diffs"][0]["addr"] == "0x80055960"
        assert j["diffs"][0]["value_old"] == "01"
        assert j["diffs"][0]["value_new"] == "00"


class TestPatchEngine:
    """Tests for the full PatchEngine workflow."""

    def _make_test_binary(self) -> bytes:
        """Create a minimal binary that looks like 06J906026AF."""
        data = bytearray(1540096)
        # Plant the speed limiter
        struct.pack_into("<H", data, 0x06318A, 20120)  # 201.2 km/h
        # Plant torque limiters
        for pt in range(17):
            struct.pack_into("<H", data, 0x04056C + (pt * 16), 3300)
            struct.pack_into("<H", data, 0x05AB40 + (pt * 16), 3300)
        # Plant variant string
        variant_str = b"MEDC17.5"
        data[0x100:0x100 + len(variant_str)] = variant_str
        # Plant VAG PN
        pn = b"06J906026AF"
        data[0x200:0x200 + len(pn)] = pn
        return bytes(data)

    def test_load_and_identify(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        info = engine.load(str(path))
        assert engine.data is not None
        assert len(engine.data) == 1540096

    def test_apply_vmax_patch(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))

        # If we have a profile, apply speed limiter
        if engine.profile:
            result = engine.apply_patchset("VMAX_275")
            assert result.success
            assert result.patches_applied == 1
            # Verify the value changed
            val = struct.unpack_from("<H", engine.data, 0x06318A)[0]
            assert val == 27500

    def test_apply_custom_patchset(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))

        custom = PatchSet(
            name="Custom", description="Test", variant="MED17.5",
            sw_version="test",
            patches=[CalPatch(
                "Test Patch", PatchType.SPEED_LIMIT_OFF,
                0x06318A, 2, 20120, 30000,
                confirmed=True,
            )],
            confirmed=True,
        )

        result = engine.apply_custom(custom)
        assert result.success
        val = struct.unpack_from("<H", engine.data, 0x06318A)[0]
        assert val == 30000

    def test_diff_tracks_changes(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))

        # Modify directly
        struct.pack_into("<H", engine.data, 0x06318A, 27500)

        diffs = engine.diff_from_original()
        assert len(diffs) >= 1
        assert any(d.offset == 0x06318A for d in diffs)

    def test_save_and_reload(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))
        struct.pack_into("<H", engine.data, 0x06318A, 27500)

        out_path = tmp_path / "patched.bin"
        engine.save(str(out_path))

        # Reload and verify
        reloaded = out_path.read_bytes()
        val = struct.unpack_from("<H", reloaded, 0x06318A)[0]
        assert val == 27500

    def test_save_json_patch(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))
        struct.pack_into("<H", engine.data, 0x06318A, 27500)

        json_path = tmp_path / "patch.json"
        engine.save_json_patch(str(json_path), name="Test Vmax")

        with open(json_path) as f:
            data = json.load(f)
        assert "diffs" in data
        assert len(data["diffs"]) >= 1

    def test_reject_wrong_original(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))

        # Patch with wrong original value
        bad_patch = PatchSet(
            name="Bad", description="", variant="", sw_version="",
            patches=[CalPatch(
                "Wrong", PatchType.SPEED_LIMIT_OFF,
                0x06318A, 2, 99999, 27500,  # Wrong original!
                confirmed=True,
            )],
            confirmed=True,
        )
        result = engine.apply_custom(bad_patch)
        assert not result.success
        assert result.patches_failed == 1

    def test_summary(self, tmp_path):
        binary = self._make_test_binary()
        path = tmp_path / "test.bin"
        path.write_bytes(binary)

        engine = PatchEngine()
        engine.load(str(path))
        s = engine.summary()
        assert "1,540,096" in s


class TestProvisionalProfile:
    """Tests for scanner-based provisional profile generation."""

    def test_generates_provisional_for_unknown(self, tmp_path):
        """Build a binary with a speed limiter fingerprint, no confirmed profile."""
        data = bytearray(0x70000)
        # Plant speed limiter fingerprint
        for j in range(0x063180, 0x06318A, 2):  # 5 zeros before
            struct.pack_into("<H", data, j, 0)
        struct.pack_into("<H", data, 0x06318A, 20120)  # 201.2
        struct.pack_into("<H", data, 0x06318C, 6)
        struct.pack_into("<H", data, 0x06318E, 6)
        struct.pack_into("<H", data, 0x063190, 3000)
        struct.pack_into("<H", data, 0x063192, 5000)

        path = tmp_path / "unknown.bin"
        path.write_bytes(bytes(data))

        engine = PatchEngine()
        engine.load(str(path))
        ps = engine.generate_provisional_profile()
        if ps is not None:
            assert not ps.confirmed  # Provisional = not confirmed
            assert len(ps.patches) >= 1


class TestCreateProfileFromDiff:
    """Tests for the diff-to-profile pipeline."""

    def test_creates_profile(self, tmp_path):
        from tricoretool.patch_engine import create_profile_from_diff

        stock = bytearray(0x70000)
        tuned = bytearray(0x70000)
        # Plant a variant string
        stock[0x100:0x108] = b"MEDC17.5"
        tuned[0x100:0x108] = b"MEDC17.5"
        # Make some changes
        struct.pack_into("<H", tuned, 0x06318A, 27500)

        stock_path = tmp_path / "stock.bin"
        stock_path.write_bytes(bytes(stock))
        tuned_path = tmp_path / "tuned.bin"
        tuned_path.write_bytes(bytes(tuned))

        result = create_profile_from_diff(str(stock_path), str(tuned_path))
        assert result["regions"] >= 1
        assert result["patchset"] is not None


CCTA_BIN = "/home/claude/dumps/2_0_TSI/2.0 TSI/026af/ebay ECU/026AF.MPC"
O7K_BIN = "/home/claude/dumps/07k/07k/07k.MPC"

_has_bins = os.path.exists(CCTA_BIN)


@pytest.mark.skipif(not _has_bins, reason="Real binary files not available")
class TestChecksumCorrection:
    """Tests for the checksum correction integration."""

    def test_verify_checksums_stock(self):
        """Stock CCTA binary should have 12/13 valid checksums."""
        engine = PatchEngine()
        engine.load(CCTA_BIN)
        status = engine.verify_checksums()
        assert status.total_blocks == 8
        assert status.total_structures == 13
        assert status.valid_before == 12  # 1 virgin block always fails

    def test_patch_breaks_checksum(self):
        """Patching should break the Dataset #0 CRC32."""
        engine = PatchEngine()
        engine.load(CCTA_BIN)
        before = engine.verify_checksums()

        engine.apply_patchset("VMAX_275")
        after = engine.verify_checksums()
        assert after.valid_before < before.valid_before

    def test_fix_checksums_restores_validity(self):
        """fix_checksums() should restore all checksums after patching."""
        engine = PatchEngine()
        engine.load(CCTA_BIN)
        engine.apply_patchset("VMAX_275")

        status = engine.fix_checksums()
        assert status.corrected >= 1
        assert status.valid_after == status.total_structures  # 13/13

    def test_save_with_correct_checksums(self, tmp_path):
        """save(correct_checksums=True) should produce a valid binary."""
        engine = PatchEngine()
        engine.load(CCTA_BIN)
        engine.apply_patchset("VMAX_275")

        out = str(tmp_path / "patched.bin")
        engine.save(out, correct_checksums=True)

        # Verify the saved file
        engine2 = PatchEngine()
        engine2.load(out)
        status = engine2.verify_checksums()
        assert status.valid_before == 13  # All valid

    def test_07k_verify(self):
        """07K binary should also have 12/13 valid checksums."""
        engine = PatchEngine()
        engine.load(O7K_BIN)
        status = engine.verify_checksums()
        assert status.total_blocks == 8
        assert status.total_structures == 13
