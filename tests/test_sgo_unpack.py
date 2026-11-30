"""Tests for SGO unpacker module."""
import os
import struct

import pytest

from tricoretool.bcb import BcbBlock, BcbError, decompress, encode_bcb, parse_bcb, xorff
from tricoretool.bcb_type1 import decode_payload, encode_payload
from tricoretool.sgo_unpack import (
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


class TestXorFF:
    def test_roundtrip(self):
        data = bytes(range(256))
        assert xorff(xorff(data)) == data
        assert xorff(b"\x00\xFF") == b"\xFF\x00"


# A BCB Type1 block as stored in an SGO, built with the clean-room encoder.
_HEADER = (b"[SOURCE]\r\nTEST.S19 01.01.2026 00:00:00\r\n[CHECKSUM]\r\n000000\r\n"
           b"[FORMAT]\r\nBCB Type1 (C) R. Bosch GmbH 2000 K3/EMW3-Ws\r\n"
           b"[START_ADDRESS]\r\n80004000\r\n[END_ADDRESS]\r\n%X\r\n")


def _make_block(data: bytes, mask: bytes = b"BiWbBuD101", start=0x80004000) -> bytes:
    header = _HEADER.replace(b"80004000", f"{start:X}".encode()) % (start + len(data) - 1)
    blk = parse_bcb(header, decoded=True)
    return encode_bcb(blk, data, mask)          # XOR-FF wrapped, checksum corrected


class TestBcbType1:
    def test_missing_magic_raises(self):
        with pytest.raises(BcbError, match="expected 1a01"):
            decode_payload(b"\x00\x00\x00\x00\x00")

    def test_empty_raises(self):
        with pytest.raises(BcbError):
            decode_payload(b"")

    @pytest.mark.parametrize("mask", [b"BiWbBuD101", b"CodeRobert", b"GEHEIM"])
    def test_encode_decode_roundtrip(self, mask):
        data = bytes(range(256)) * 8 + b"\xFF" * 5000 + b"\x00" * 40 + b"tail"
        res = decode_payload(encode_payload(data, mask))   # mask found automatically
        assert res.data == data
        assert res.mask == mask
        assert res.checksum == sum(data) & 0xFFFFFF

    def test_corrupt_payload_fails_checksum(self):
        data = bytes(range(200)) * 4
        payload = bytearray(encode_payload(data, b"GEHEIM"))
        payload[10] ^= 0x01                      # flip one literal byte
        with pytest.raises(BcbError):
            decode_payload(bytes(payload), mask=b"GEHEIM")

    def test_block_header_parsed_and_checksum_corrected(self):
        data = bytes(range(256)) * 16
        raw = _make_block(data)
        blk = parse_bcb(raw)
        assert blk.is_bcb
        assert blk.start_address == 0x80004000
        assert blk.region_size == len(data)
        assert int(blk.checksum, 16) == sum(data) & 0xFFFFFF
        assert decompress(blk).data == data

    def test_non_bcb_block(self):
        blk = parse_bcb(xorff(b"not a bcb container"))
        assert not blk.is_bcb
        with pytest.raises(BcbError, match="not a BCB"):
            decompress(blk)
        assert isinstance(blk, BcbBlock)


def _make_sgo(blocks: list[tuple[int, bytes]]) -> bytes:
    """A minimal SGML Object File holding the given (address, flash bytes)."""
    header_len, ident_len = 0x31, 260 + 5 + 4
    i_ident = header_len
    pos = i_ident + ident_len
    body = bytearray()
    offsets = []
    for addr, data in blocks:
        raw = _make_block(data, start=0x80000000 | addr)
        desc = (addr.to_bytes(3, "big") + b"\x11" + len(data).to_bytes(3, "big")
                + addr.to_bytes(3, "big") + (addr + len(data) - 1).to_bytes(3, "big")
                + addr.to_bytes(3, "big") + (addr + len(data) - 1).to_bytes(3, "big")
                + b"\x00\x00" + struct.pack("<I", len(raw)))
        offsets.append(pos + len(body))
        body += desc + raw
    i_blocks = pos + len(body)
    index = struct.pack("<I", len(offsets)) + b"".join(struct.pack("<I", o) for o in offsets)
    ident = bytes(c ^ 0xFF for c in b"TEST.SGO".ljust(260, b"\xFF")) + b"\xCE" * 5 + b"\x00" * 4
    head = (b"SGML Object File\x00" + struct.pack("<8I", 2, 0, i_ident, 0, 0, 0, 0, i_blocks))
    return head + ident + bytes(body) + index


class TestSyntheticSGO:
    def test_unpack_two_blocks(self):
        a = bytes(range(256)) * 64            # 16 KiB
        b = b"\xA5" * 0x2000 + bytes(range(100))
        img = _make_sgo([(0x004000, a), (0x020000, b)])
        r = unpack_sgo(img)
        assert r.success, r.error
        assert r.bcb_key == "BiWbBuD101"
        assert [s.address for s in r.sections] == [0x004000, 0x020000]
        assert r.binary[0x4000:0x4000 + len(a)] == a
        assert r.binary[0x20000:0x20000 + len(b)] == b
        assert r.binary[:0x4000] == b"\xFF" * 0x4000      # gap filled with 0xFF
        info = parse_sgo_header(img)
        assert info.num_sections == 2
        assert info.format.startswith("BCB Type1")
        assert info.start_address == 0x80004000

    def test_key_override(self):
        img = _make_sgo([(0x004000, bytes(range(256)) * 16)])
        assert unpack_sgo(img, key_override="BiWbBuD101").success
        bad = unpack_sgo(img, key_override="WRONGMASK")
        assert not bad.success

    def test_corrupt_block_reports_section(self):
        img = bytearray(_make_sgo([(0x004000, bytes(range(256)) * 16)]))
        img[-40] ^= 0xFF                       # inside the block payload
        r = unpack_sgo(bytes(img))
        assert not r.success
        assert r.binary == b""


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
