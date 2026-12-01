"""Regression tests for the known issues fixed after v0.8.3.

Uses the real FlashDaten dumps in dumps/sgo (skipped if absent):
  06J906026AF (MED17.5): torque limiter 0x04056C with MoF shadow 0x05AB40
  07K906055M  (ME17.5.6): no MoF shadow pair; 13 category enable blocks
"""

import struct
from pathlib import Path

import pytest

from tricoretool.cal_patches import locate_torque_request, set_torque_request
from tricoretool.checksum_correction import (
    ChecksumStatus,
    correct_checksums,
    verify_checksums,
)
from tricoretool.dtc_patches import classify_dtc_blocks, dtc_all_off, dtc_swap_kit
from tricoretool.patch_engine import PatchEngine

DUMPS = Path(__file__).resolve().parent.parent / "dumps" / "sgo"
SGO_06J = DUMPS / "06J906026AF_4060.sgo"
SGO_07K = DUMPS / "07K906055M__9971.sgo"


def _load(path):
    if not path.exists():
        pytest.skip(f"{path.name} not present")
    engine = PatchEngine()
    engine.load(str(path))
    return engine


def _changed(engine):
    stock, data = engine.original, engine.data
    return [i for i in range(len(stock)) if data[i] != stock[i]]


def u16(data, addr):
    return struct.unpack_from("<H", data, addr)[0]


class TestTorqueRequestPair:

    def test_06j_changes_primary_and_mof_shadow(self):
        engine = _load(SGO_06J)
        loc = locate_torque_request(bytes(engine.data))
        assert loc["old_raw"] == 3300 and loc["shadow"]
        ok, desc, _, old = set_torque_request(engine.data, 420.0)
        assert ok and old == 330.0
        assert "MoF shadow at 0x05AB" in desc
        # Same WOT points in both copies, all at 420 Nm
        for a, s in zip(loc["addrs"], loc["shadow"], strict=True):
            assert u16(engine.data, a) == u16(engine.data, s) == 4200
        assert len(loc["addrs"]) >= 16
        # The largest-but-wrong candidate (410 Nm @ 0x05879E) is untouched
        assert all(not 0x05879E <= i < 0x05879E + 30 * 16 for i in _changed(engine))
        # Nothing else changed
        assert len(_changed(engine)) <= 2 * 2 * len(loc["addrs"])

    def test_07k_without_shadow_warns(self):
        engine = _load(SGO_07K)
        ok, desc, _, _ = set_torque_request(engine.data, 350.0)
        assert ok
        assert "no MoF shadow copy found" in desc


class TestAllOffVsSwapKit:

    def test_06j_all_off_only_touches_dfc_tables(self):
        engine = _load(SGO_06J)
        analysis = classify_dtc_blocks(engine.original)
        dtc_all_off(engine.data)
        allowed = set()
        for b in analysis.dfc_blocks:
            allowed.update(range(b.address, b.address + b.length))
        changed = _changed(engine)
        assert changed and set(changed) <= allowed
        # The alternating (interleaved data) blocks are untouched
        for b in analysis.all_blocks:
            if b not in analysis.dfc_blocks and b not in analysis.enable_blocks:
                assert engine.data[b.address:b.address + b.length] == \
                    engine.original[b.address:b.address + b.length]

    def test_07k_swap_kit_also_clears_enable_blocks(self):
        all_off = _load(SGO_07K)
        dtc_all_off(all_off.data)
        swap = _load(SGO_07K)
        result = dtc_swap_kit(swap.data)
        assert len(_changed(swap)) > len(_changed(all_off))
        for b in classify_dtc_blocks(swap.original).enable_blocks:
            assert 0x01 not in swap.data[b.address:b.address + b.length]
        assert "DFC + enable" in result.description

    def test_06j_swap_kit_says_no_enable_blocks(self):
        engine = _load(SGO_06J)
        result = dtc_swap_kit(engine.data)
        assert any("same as All DTCs Off" in w for w in result.warnings)


class TestBuiltInChecksums:

    def test_verify_stock_06j(self):
        engine = _load(SGO_06J)
        status = verify_checksums(engine.original)
        assert status.total_structures == 8 and status.valid_before == 8
        assert status.summary(before=True).startswith("✓ Checksums: 8/8 valid")

    def test_correct_after_patch(self, tmp_path):
        engine = _load(SGO_06J)
        set_torque_request(engine.data, 400.0)
        assert verify_checksums(bytes(engine.data)).valid_before < 8
        out = tmp_path / "fixed.bin"
        status = correct_checksums(engine.data, str(out))
        assert status.all_valid and status.corrected >= 1
        assert verify_checksums(out.read_bytes()).valid_before == 8

    def test_nothing_checked_is_not_success(self):
        status = verify_checksums(bytes(0x10000))
        assert status.total_structures == 0
        assert not status.all_valid
        assert "NOT checked" in status.summary()
        assert ChecksumStatus().summary().startswith("⚠")
