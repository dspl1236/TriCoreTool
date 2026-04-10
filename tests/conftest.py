"""Shared test fixtures for TriCoreTool test suite."""

import struct
import tempfile

import pytest


@pytest.fixture
def tmp_dir():
    """Provide a temporary directory that is cleaned up after the test."""
    with tempfile.TemporaryDirectory(prefix="tricoretool_test_") as d:
        yield d


@pytest.fixture
def mock_tricore_binary():
    """
    Create a minimal 1MB TriCore-sized binary filled with 0xFF,
    with embedded markers that the scanner and identifier can find.
    """
    size = 1024 * 1024  # 1MB — typical TC1766 PFLASH
    data = bytearray(b'\xFF' * size)

    # Embed a VAG part number for identification
    pn = b"06J906026AF\x00"
    data[0x100:0x100 + len(pn)] = pn

    # Embed a Bosch HW number
    hw = b"0261201954\x00"
    data[0x200:0x200 + len(hw)] = hw

    # Embed a speed limiter value at a known offset (201.00 km/h = 20100)
    struct.pack_into("<H", data, 0x06318A, 20100)

    return data


@pytest.fixture
def mock_sgo_header():
    """Create a minimal SGO-like header (just the magic, too small to parse)."""
    return b"SGML Object File" + b"\x00" * 16


@pytest.fixture
def empty_binary():
    """An empty bytes object for edge case testing."""
    return b""
