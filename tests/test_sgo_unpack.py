"""Tests for SGO unpacker module."""
import os
import struct

import pytest

from tricoretool.sgo_unpack import (
    _strip_bcb_head,
    _xor_decode,
    is_sgo_file,
    parse_sgo_header,
    unpack_sgo,
)

# Paths to test SGO files (from FlashDaten)
SGO_CCTA = os.path.join(os.path.dirname(__file__), "..", "dumps",
                         "sgo", "06J906026AF_4060.sgo")
SGO_07K = os.path.join(os.path.dirname(__file__), "..", "dumps",
                        "sgo", "07K906055M__9971.sgo")

# Skip if SGO test files not present
has_sgo_ccta = pytest.mark.skipif(
    not os.path.exists(SGO_CCTA),
    reason="SGO test file not available"
)
has_sgo_07k = pytest.mark.skipif(
    not os.path.exists(SGO_07K),
    reason="SGO test file not available"
)


class TestIsSGOFile:
    def test_valid_magic(self):
        data = b"SGML Object File" + b"\x00" * 100
        assert is_sgo_file(data) is True

    def test_invalid_magic(self):
        assert is_sgo_file(b"\x90\x00\x80\x00" + b"\x00" * 100) is False
        assert is_sgo_file(b"") is False
        assert is_sgo_file(b"SGML") is False

    def test_raw_bin_not_sgo(self):
        """A raw MED17 PFLASH dump should not be detected as SGO."""
        fake_pflash = b"\x90\x00\x80\x00\x00\x40\x00\x00" + b"\xFF" * 100
        assert is_sgo_file(fake_pflash) is False


class TestXORDecode:
    def test_identity(self):
        data = bytes(range(256))
        result = _xor_decode(data, b"\x00")
        assert result == bytearray(data)

    def test_ff_roundtrip(self):
        data = b"Hello World"
        encoded = _xor_decode(data, b"\xFF")
        decoded = _xor_decode(encoded, b"\xFF")
        assert decoded == bytearray(data)

    def test_multi_byte_key(self):
        data = b"\x00\x00\x00\x00"
        key = b"\xAB\xCD"
        result = _xor_decode(data, key)
        assert result == bytearray(b"\xAB\xCD\xAB\xCD")


@has_sgo_ccta
class TestParseSGOHeader:
    @pytest.fixture
    def ccta_img(self):
        with open(SGO_CCTA, "rb") as f:
            return f.read()

    def test_magic(self, ccta_img):
        assert ccta_img[:16] == b"SGML Object File"

    def test_parse_info(self, ccta_img):
        info = parse_sgo_header(ccta_img)
        assert "06J906026AF" in info.source or "V461" in info.source
        assert info.format.startswith("BCB Type1")
        assert info.start_address == 0x80004000
        assert info.num_sections == 4

    def test_invalid_data_raises(self):
        with pytest.raises(ValueError, match="Not an SGO"):
            parse_sgo_header(b"\x00" * 100)


@has_sgo_ccta
class TestUnpackSGOCCTA:
    @pytest.fixture
    def ccta_result(self):
        with open(SGO_CCTA, "rb") as f:
            img = f.read()
        return unpack_sgo(img)

    def test_extraction_succeeds(self, ccta_result):
        assert ccta_result.success is True
        assert ccta_result.error == ""

    def test_output_size(self, ccta_result):
        # MED17.5 PFLASH = 1,540,096 bytes (1504 KB)
        assert len(ccta_result.binary) == 1_540_096

    def test_bcb_key_cracked(self, ccta_result):
        assert ccta_result.bcb_key == "BiWbBuD101"

    def test_four_sections(self, ccta_result):
        assert len(ccta_result.sections) == 4

    def test_section_addresses(self, ccta_result):
        addrs = sorted(s.address for s in ccta_result.sections)
        assert 0x004000 in addrs  # Customer block
        assert 0x020000 in addrs  # ASW part 1
        assert 0x040000 in addrs  # Cal/Dataset
        assert 0x080000 in addrs  # ASW part 2

    def test_identifies_as_med17(self, ccta_result):
        """Extracted binary should be identifiable by TriCoreTool."""
        from tricoretool.identify import identify_rom
        info = identify_rom(ccta_result.binary)
        assert info.variant is not None
        assert "MED17" in info.variant.name

    def test_checksums_valid(self, ccta_result):
        """Extracted binary should have valid checksums."""
        from tricoretool.checksum_correction import verify_checksums
        cs = verify_checksums(ccta_result.binary)
        assert cs.valid_before == cs.total_structures

    def test_speed_limiter_present(self, ccta_result):
        """Speed limiter value should be readable at known CCTA address."""
        val = struct.unpack_from("<H", ccta_result.binary, 0x06318A)[0]
        speed_kmh = val / 100.0
        assert 180.0 <= speed_kmh <= 260.0  # Reasonable range


@has_sgo_07k
class TestUnpackSGO07K:
    @pytest.fixture
    def result_07k(self):
        with open(SGO_07K, "rb") as f:
            img = f.read()
        return unpack_sgo(img)

    def test_extraction_succeeds(self, result_07k):
        assert result_07k.success is True

    def test_output_size(self, result_07k):
        assert len(result_07k.binary) == 1_540_096

    def test_five_sections(self, result_07k):
        # 07K has 5 segments (extra tuning protection block)
        assert len(result_07k.sections) == 5

    def test_bcb_key_matches(self, result_07k):
        assert result_07k.bcb_key == "BiWbBuD101"

    def test_checksums_valid(self, result_07k):
        from tricoretool.checksum_correction import verify_checksums
        cs = verify_checksums(result_07k.binary)
        assert cs.valid_before == cs.total_structures


class TestStripBCBHead:
    """Test BCB header marker stripping with edge cases."""

    def test_missing_marker_raises_runtime_error(self):
        """Data without 0x1A01 marker should raise descriptive error."""
        with pytest.raises(RuntimeError, match="BCB header marker"):
            _strip_bcb_head(b"\x00\x00\x00\x00\x00")

    def test_empty_data_raises(self):
        with pytest.raises(RuntimeError, match="BCB header marker"):
            _strip_bcb_head(b"")

    def test_valid_marker_strips(self):
        data = b"\x00\x00\x1A\x01\xAB\xCD"
        result = _strip_bcb_head(data)
        assert result == b"\xAB\xCD"


class TestParseSGOHeaderEdgeCases:
    """Test SGO header parsing edge cases."""

    def test_truncated_sgo_raises(self):
        """SGO file smaller than minimum should raise ValueError."""
        data = b"SGML Object File" + b"\x00" * 10
        with pytest.raises(ValueError, match="too small"):
            parse_sgo_header(data)

    def test_invalid_magic_raises(self):
        with pytest.raises(ValueError, match="Not an SGO"):
            parse_sgo_header(b"\x00" * 2048)


class TestUnpackSGOEdgeCases:
    def test_not_sgo_returns_failure(self):
        result = unpack_sgo(b"\x90\x00\x80\x00" + b"\xFF" * 1000)
        assert result.success is False
        assert "Not an SGO" in result.error

    def test_empty_data(self):
        result = unpack_sgo(b"")
        assert result.success is False

    def test_truncated_sgo_returns_failure(self):
        """SGO with valid magic but truncated body."""
        data = b"SGML Object File" + b"\x00" * 50
        result = unpack_sgo(data)
        assert result.success is False
