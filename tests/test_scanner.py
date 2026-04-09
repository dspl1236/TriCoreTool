"""Tests for the TriCore binary pattern scanner."""

import struct
import pytest

from tricoretool.scanner import (
    find_global_registers, find_speed_limiter,
    find_torque_limiter_pair, find_diagnostic_switch_clusters,
    scan_binary, ScanResults, MapCandidate, GlobalRegister,
)


class TestSpeedLimiterScanner:
    """Tests for speed limiter detection."""

    def test_finds_known_speed_limiter(self):
        """Build a synthetic binary with 06J906026AF speed limiter fingerprint."""
        data = bytearray(0x70000)
        # Place speed limiter at 0x06318A
        # Preceded by zeros, followed by 6, 6, 3000, 5000
        struct.pack_into("<H", data, 0x06318A, 20120)  # 201.2 km/h
        struct.pack_into("<H", data, 0x06318C, 6)
        struct.pack_into("<H", data, 0x06318E, 6)
        struct.pack_into("<H", data, 0x063190, 3000)
        struct.pack_into("<H", data, 0x063192, 5000)

        results = find_speed_limiter(bytes(data))
        offsets = [c.offset for c in results]
        assert 0x06318A in offsets

    def test_rejects_out_of_range_value(self):
        """Values outside 150-260 km/h should not match."""
        data = bytearray(0x70000)
        struct.pack_into("<H", data, 0x06318A, 50000)  # 500 km/h — too high
        struct.pack_into("<H", data, 0x06318C, 6)
        struct.pack_into("<H", data, 0x063190, 3000)

        results = find_speed_limiter(bytes(data))
        offsets = [c.offset for c in results]
        assert 0x06318A not in offsets


class TestTorqueLimiterScanner:
    """Tests for torque limiter pair detection."""

    def test_finds_paired_torque_limiters(self):
        """Build a synthetic binary with primary + shadow torque limiter."""
        data = bytearray(0x70000)
        # Primary at 0x04056C — 17 values at 16-byte stride
        for pt in range(17):
            struct.pack_into("<H", data, 0x04056C + (pt * 16), 3300)
        # Shadow copy at 0x05AB40 — identical
        for pt in range(17):
            struct.pack_into("<H", data, 0x05AB40 + (pt * 16), 3300)

        results = find_torque_limiter_pair(bytes(data))
        # Should find the pair
        high_conf = [c for c in results if c.confidence == "high"]
        assert len(high_conf) >= 2  # primary + shadow
        names = [c.name for c in high_conf]
        assert "TORQUE_LIMITER_PRIMARY" in names
        assert "TORQUE_LIMITER_MOF_SHADOW" in names


class TestSwitchClusterScanner:
    """Tests for diagnostic switch cluster detection."""

    def test_finds_switch_cluster(self):
        """A run of 0x00/0x01 bytes should be detected."""
        data = bytearray([0x55] * 0x50000)
        # Insert 20 switches at 0x045000
        data[0x045000:0x045014] = bytes([1, 1, 0, 1, 0, 0, 1, 1,
                                          0, 1, 1, 0, 1, 0, 1, 1,
                                          0, 0, 1, 0])

        results = find_diagnostic_switch_clusters(
            bytes(data), cal_start=0x040000, cal_end=0x050000
        )
        assert len(results) >= 1
        assert any(0x044FF0 <= c.offset <= 0x045010 for c in results)

    def test_ignores_non_switch_data(self):
        """Random data should not produce false switch clusters."""
        import random
        random.seed(42)
        data = bytes(random.randint(2, 254) for _ in range(0x50000))
        results = find_diagnostic_switch_clusters(
            data, cal_start=0x040000, cal_end=0x050000
        )
        # May find some by chance, but should be minimal
        large_clusters = [c for c in results if c.size_bytes >= 16]
        assert len(large_clusters) <= 5


class TestFullScan:
    """Tests for the combined scan pipeline."""

    def test_scan_returns_results(self):
        data = bytearray(0x70000)
        results = scan_binary(bytes(data))
        assert isinstance(results, ScanResults)

    def test_scan_empty_binary(self):
        data = bytes(0x70000)
        results = scan_binary(data)
        assert isinstance(results.all_candidates, list)
