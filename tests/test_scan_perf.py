"""Scan cache + fast-path equivalence tests (see scanner._scan_cached)."""

import random
import time

import pytest

from tricoretool import preset_engine, scanner
from tricoretool.standalone_presets import PRESETS

from .test_gui_smoke import make_diesel_binary, make_petrol_binary


@pytest.fixture(autouse=True)
def _fresh_cache():
    scanner.clear_scan_cache()
    yield
    scanner.clear_scan_cache()


@pytest.fixture(scope="module")
def petrol():
    return bytes(make_petrol_binary())


class TestScanCache:

    def test_cached_equals_uncached(self, petrol):
        for name in ("find_speed_limiter", "find_rev_limiter", "find_torque_request_map",
                     "find_aouv_oil_pressure", "find_ignition_maps", "find_vvt_maps"):
            fn = getattr(scanner, name)
            assert repr(fn(petrol)) == repr(fn.uncached(petrol)), name

    def test_returns_independent_copies(self, petrol):
        a = scanner.find_speed_limiter(petrol)
        a[0].description = "mutated by caller"
        a.append("junk")
        b = scanner.find_speed_limiter(petrol)
        assert "mutated" not in b[0].description
        assert "junk" not in b

    def test_keyed_on_content_not_identity(self, petrol):
        data = bytearray(petrol)
        before = scanner.find_speed_limiter(data)
        assert before
        data[before[0].offset:before[0].offset + 2] = b"\xFF\xFF"   # 655 km/h
        after = scanner.find_speed_limiter(data)
        assert all(c.offset != before[0].offset for c in after)

    def test_keyed_on_arguments(self, petrol):
        full = scanner.find_dtc_blocks(petrol, cal_end=len(petrol))
        default = scanner.find_dtc_blocks(petrol)
        assert repr(full) == repr(scanner.find_dtc_blocks.uncached(petrol, cal_end=len(petrol)))
        assert repr(default) == repr(scanner.find_dtc_blocks.uncached(petrol))

    def test_second_call_is_fast(self, petrol):
        scanner.find_ignition_maps(petrol)
        t = time.perf_counter()
        scanner.find_ignition_maps(petrol)
        assert time.perf_counter() - t < 0.1


def _find_cd_block_reference(data):
    """The original O(77n) fallback, kept to check the sliding-window rewrite."""
    pos = data.find(preset_engine._CD_BLOCK_SIGNATURE)
    if pos >= 0:
        return pos - preset_engine._CD_SIG_OFFSET
    for s in range(0x050000, min(len(data), 0x070000)):
        cand = data[s:s + 77]
        if len(cand) < 77:
            break
        nz = sum(1 for b in cand if b > 0)
        if 40 <= nz <= 75 and 0 < cand[0x28] < 200 and cand[0x01] > 0:
            return s
    return None


class TestFindCdBlockFallback:

    @pytest.mark.parametrize("seed", range(6))
    def test_matches_reference(self, seed):
        rng = random.Random(seed)
        size = rng.choice([0x050040, 0x060000, 0x080000, 0x100000])
        data = bytearray(size)
        # Sparse non-zero noise, plus (sometimes) one dense CD-like window.
        for _ in range(size // 400):
            data[rng.randrange(size)] = rng.randrange(1, 256)
        if seed % 2 and size > 0x060100:
            at = rng.randrange(0x050000, 0x060000)
            for i in range(77):
                data[at + i] = rng.randrange(0, 4) and rng.randrange(1, 150)
        data = bytes(data)
        assert preset_engine._find_cd_block(data) == _find_cd_block_reference(data)

    def test_short_and_signature(self):
        assert preset_engine._find_cd_block(b"\x00" * 100) is None
        sig = preset_engine._CD_BLOCK_SIGNATURE
        data = bytes(0x1000) + sig + bytes(0x1000)
        assert preset_engine._find_cd_block(data) == 0x1000 - preset_engine._CD_SIG_OFFSET


def _find_edc17_cd_block_reference(data):
    """The original byte-walking implementation."""
    START, END, MIN_RUN = 0x040000, min(len(data), 0x400000), 20
    i = START
    while i < END - MIN_RUN:
        if data[i] != 0x01:
            i += 1
            continue
        run_start = i
        while i < END and data[i] == 0x01:
            i += 1
        if i - run_start >= MIN_RUN:
            return run_start
    return None


class TestFindEdc17CdBlock:

    @pytest.mark.parametrize("size", [0x040000, 0x040014, 0x040015, 0x050000, 0x200000])
    @pytest.mark.parametrize("run_at_end", [19, 20, 21, 22, 40])
    def test_boundaries_match_reference(self, size, run_at_end):
        # A run of ones that ends exactly at the end of the data, of
        # varying distance from END — the off-by-one-prone case.
        data = bytearray(size)
        lo = max(0x040000, size - run_at_end)
        data[lo:size] = b"\x01" * (size - lo)
        data = bytes(data)
        assert (preset_engine._find_edc17_cd_block(data)
                == _find_edc17_cd_block_reference(data))

    @pytest.mark.parametrize("seed", range(8))
    def test_random_runs_match_reference(self, seed):
        rng = random.Random(seed)
        data = bytearray(0x060000)
        for _ in range(60):
            at = rng.randrange(0x03FFF0, len(data) - 1)
            n = rng.choice([3, 15, 19, 20, 21, 35])
            data[at:at + n] = b"\x01" * min(n, len(data) - at)
        data = bytes(data)
        assert (preset_engine._find_edc17_cd_block(data)
                == _find_edc17_cd_block_reference(data))


class TestPresetsFast:

    def test_all_presets_petrol_and_diesel_under_budget(self):
        """Was ~75 s for petrol alone before lazy scans + fast finders."""
        t = time.perf_counter()
        for build in (make_petrol_binary, make_diesel_binary):
            data = build()
            for preset in PRESETS.values():
                preset_engine.apply_preset(bytearray(data), preset)
        assert time.perf_counter() - t < 30
