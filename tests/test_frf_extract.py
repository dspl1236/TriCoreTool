"""
Tests for FRF decryption and flash block extraction.
"""

import os

import pytest

# Look for FRF test files
TTRS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "ttrs_8s0", "8S0")
FRF_A010 = os.path.join(TTRS_DIR, "FL_8S0907404A_0010__V001.frf")
FRF_H003 = os.path.join(TTRS_DIR, "FL_8S0907404H_0003__V001.frf")

HAS_FRF = os.path.exists(FRF_A010)
skip_no_frf = pytest.mark.skipif(not HAS_FRF, reason="TT-RS FRF files not available")


class TestDecryptFRF:
    def test_key_loads(self):
        from tricoretool.frf_extract import _load_frf_key
        key = _load_frf_key()
        assert len(key) == 4095

    @skip_no_frf
    def test_decrypt_produces_zip(self):
        from tricoretool.frf_extract import decrypt_frf
        with open(FRF_A010, "rb") as f:
            data = f.read()
        decrypted = decrypt_frf(data)
        assert decrypted[:2] == b'PK'  # ZIP magic

    @skip_no_frf
    def test_extract_odx(self):
        from tricoretool.frf_extract import extract_odx_from_frf
        with open(FRF_A010, "rb") as f:
            data = f.read()
        odx = extract_odx_from_frf(data)
        assert len(odx) > 100000
        assert b'<?xml' in odx[:100] or b'<ODX' in odx[:200]

    def test_decrypt_bad_data(self):
        from tricoretool.frf_extract import decrypt_frf
        result = decrypt_frf(b'\x00' * 100)
        assert len(result) == 100  # Doesn't crash


class TestExtractFlashBlocks:
    @skip_no_frf
    def test_a010_four_blocks(self):
        from tricoretool.frf_extract import process_frf
        result = process_frf(FRF_A010)
        assert result.success
        assert len(result.blocks) == 4

    @skip_no_frf
    def test_a010_hw_number(self):
        from tricoretool.frf_extract import process_frf
        result = process_frf(FRF_A010)
        assert result.hw_number == "07K907309E"

    @skip_no_frf
    def test_a010_all_encrypted(self):
        from tricoretool.frf_extract import process_frf
        result = process_frf(FRF_A010)
        for block in result.blocks:
            assert block.is_encrypted
            assert block.encrypt_method == 0xAA

    @skip_no_frf
    def test_a010_block_sizes(self):
        from tricoretool.frf_extract import process_frf
        result = process_frf(FRF_A010)
        sizes = [b.size for b in result.blocks]
        # SBOOT ~51K, CBOOT+ASW ~1.1M, CAL ~682K, ASW2 ~164K
        assert sizes[0] < 100_000  # SBOOT
        assert sizes[1] > 1_000_000  # CBOOT+ASW
        assert sizes[2] > 500_000  # CAL
        assert sizes[3] > 100_000  # ASW2

    @skip_no_frf
    def test_h003_hw_309f(self):
        """H003 uses newer 07K907309F hardware."""
        if not os.path.exists(FRF_H003):
            pytest.skip("H003 FRF not available")
        from tricoretool.frf_extract import process_frf
        result = process_frf(FRF_H003)
        assert result.hw_number == "07K907309F"

    @skip_no_frf
    def test_output_dir(self, tmp_path):
        from tricoretool.frf_extract import process_frf
        out = str(tmp_path / "frf_out")
        result = process_frf(FRF_A010, output_dir=out)
        assert result.success
        # Should have ODX + 4 block files
        files = os.listdir(out)
        assert len(files) >= 5
        assert any(f.endswith(".odx") for f in files)
        assert any("block1" in f for f in files)


class TestExtractFlashBlocksEdgeCases:
    """Edge case tests for ODX XML parsing."""

    def test_empty_xml(self):
        from tricoretool.frf_extract import extract_flash_blocks
        result = extract_flash_blocks(b"<root/>")
        assert result.success is False
        assert len(result.blocks) == 0

    def test_xml_no_data_elements(self):
        from tricoretool.frf_extract import extract_flash_blocks
        odx = b"<ODX><IDENT-VALUE>test</IDENT-VALUE></ODX>"
        result = extract_flash_blocks(odx)
        assert result.success is False

    def test_xml_with_hw_number(self):
        from tricoretool.frf_extract import extract_flash_blocks
        odx = b"<ODX><IDENT-VALUE>07K907309E</IDENT-VALUE></ODX>"
        result = extract_flash_blocks(odx)
        assert result.hw_number == "07K907309E"


class TestFlashBlock:
    """Test FlashBlock dataclass."""

    def test_size_auto_set(self):
        from tricoretool.frf_extract import FlashBlock
        block = FlashBlock(block_number=1, data=b"\x00" * 100)
        assert block.size == 100

    def test_is_encrypted_by_method(self):
        from tricoretool.frf_extract import FlashBlock
        block = FlashBlock(block_number=1, data=b"\x00", encrypt_method=0xAA)
        assert block.is_encrypted is True

    def test_is_encrypted_by_first_byte(self):
        from tricoretool.frf_extract import FlashBlock
        block = FlashBlock(block_number=1, data=b"\xAA\x00\x00")
        assert block.is_encrypted is True

    def test_not_encrypted(self):
        from tricoretool.frf_extract import FlashBlock
        block = FlashBlock(block_number=1, data=b"\x00\x00", encrypt_method=0)
        assert block.is_encrypted is False


class TestProcessFRFErrors:
    def test_missing_file(self):
        from tricoretool.frf_extract import process_frf
        result = process_frf("/nonexistent/file.frf")
        assert not result.success

    def test_bad_frf_data(self, tmp_path):
        from tricoretool.frf_extract import process_frf
        bad = tmp_path / "bad.frf"
        bad.write_bytes(b'\x00' * 1000)
        result = process_frf(str(bad))
        assert not result.success

    def test_permission_error(self, tmp_path):
        """Test handling of unreadable files."""
        from tricoretool.frf_extract import process_frf
        bad = tmp_path / "noperm.frf"
        bad.write_bytes(b'\x00' * 100)
        bad.chmod(0o000)
        result = process_frf(str(bad))
        assert not result.success
        bad.chmod(0o644)  # Restore for cleanup
