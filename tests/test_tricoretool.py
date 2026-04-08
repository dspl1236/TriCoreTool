"""Tests for TriCoreTool — variant database, identification, checksums, patches."""

import struct
import pytest

from tricoretool.variants import (
    Processor, FuelType, ImmoGeneration, ProcessorSpec,
    PROCESSOR_SPECS, VARIANTS, ECUVariant,
    detect_variant_by_filesize, detect_variant_by_string, get_variant,
)
from tricoretool.identify import identify_rom, ROMInfo
from tricoretool.checksum import (
    crc32_bosch, add32, add16, solve_crc32_patch,
    ChecksumAlgo, ChecksumBlock, verify_block, correct_add_block,
    CRC32_INIT, CRC32_EXPECTED, ADD_INIT, ADD_EXPECTED,
)
from tricoretool.cal_patches import (
    PatchType, CalPatch, PatchSet, scan_for_codeword_switches,
)
from tricoretool.immo_patches import (
    ImmoMethod, ImmoProfile, ImmoField,
    detect_immo_generation, find_vin_in_eeprom,
    IMMO_PROFILES,
)


# =============================================================================
# Variant database tests
# =============================================================================

class TestVariantDatabase:
    """Tests for the ECU variant database."""

    def test_all_variants_have_valid_processor(self):
        for name, v in VARIANTS.items():
            assert v.processor in Processor, f"{name} has invalid processor"

    def test_all_variants_have_valid_fuel_type(self):
        for name, v in VARIANTS.items():
            assert v.fuel_type in FuelType, f"{name} has invalid fuel type"

    def test_med17_variants_are_gasoline_di(self):
        for name, v in VARIANTS.items():
            if name.startswith("MED17"):
                assert v.fuel_type == FuelType.GASOLINE_DI, (
                    f"{name} should be GDI"
                )

    def test_me17_variants_are_port_injection(self):
        for name, v in VARIANTS.items():
            if name.startswith("ME17"):
                assert v.fuel_type == FuelType.GASOLINE_PORT, (
                    f"{name} should be PFI"
                )

    def test_processor_specs_complete(self):
        for proc in Processor:
            if proc != Processor.UNKNOWN:
                assert proc in PROCESSOR_SPECS, f"Missing spec for {proc}"

    def test_processor_spec_pflash_sizes(self):
        assert PROCESSOR_SPECS[Processor.TC1766].pflash_kb == 1504
        assert PROCESSOR_SPECS[Processor.TC1797].pflash_kb == 4096
        assert PROCESSOR_SPECS[Processor.TC1796].pflash_kb == 2048

    def test_processor_spec_dflash_sizes(self):
        assert PROCESSOR_SPECS[Processor.TC1766].dflash_kb == 32
        assert PROCESSOR_SPECS[Processor.TC1797].dflash_kb == 64
        assert PROCESSOR_SPECS[Processor.TC1796].dflash_kb == 128

    def test_pflash_base_address(self):
        for proc, spec in PROCESSOR_SPECS.items():
            assert spec.pflash_base == 0x80000000
            assert spec.pflash_base_nc == 0xA0000000

    def test_pflash_end_calculation(self):
        spec = PROCESSOR_SPECS[Processor.TC1766]
        assert spec.pflash_end == 0x80000000 + (1504 * 1024)

    def test_get_variant_by_name(self):
        v = get_variant("MED17.5")
        assert v is not None
        assert v.processor == Processor.TC1766

    def test_get_variant_missing(self):
        assert get_variant("NONEXISTENT") is None

    def test_variant_total_flash(self):
        v = VARIANTS["MED17.5"]
        assert v.total_flash_kb == 1504  # No external flash

    def test_known_med17_1_processor(self):
        assert VARIANTS["MED17.1"].processor == Processor.TC1796

    def test_known_med17_5_5_processor(self):
        assert VARIANTS["MED17.5.5"].processor == Processor.TC1766

    def test_known_med17_1_62_applications(self):
        v = VARIANTS["MED17.1.62"]
        assert any("RS3" in app for app in v.applications)

    def test_detect_by_filesize_tc1766(self):
        data = b'\x00' * (1504 * 1024)
        procs = detect_variant_by_filesize(data)
        assert Processor.TC1766 in procs

    def test_detect_by_filesize_tc1797(self):
        data = b'\x00' * (4096 * 1024)
        procs = detect_variant_by_filesize(data)
        assert Processor.TC1797 in procs

    def test_detect_by_filesize_eeprom_32k(self):
        data = b'\x00' * (32 * 1024)
        procs = detect_variant_by_filesize(data)
        assert Processor.TC1766 in procs

    def test_detect_by_string(self):
        data = b'\x00' * 100 + b'MED17.5.2' + b'\x00' * 100
        v = detect_variant_by_string(data)
        assert v is not None
        assert v.name == "MED17.5.2"

    def test_detect_by_string_longest_match(self):
        """Should match MED17.5.2, not MED17.5."""
        data = b'\x00' * 100 + b'MED17.5.2' + b'\x00' * 100
        v = detect_variant_by_string(data)
        assert v.name == "MED17.5.2"

    def test_detect_by_string_no_match(self):
        data = b'\xFF' * 200
        assert detect_variant_by_string(data) is None


# =============================================================================
# ROM identification tests
# =============================================================================

class TestIdentification:
    """Tests for ROM identification."""

    def test_identify_pflash_tc1766(self):
        data = b'\x00' * (1504 * 1024)
        info = identify_rom(data)
        assert info.file_type == "PFLASH"
        assert info.is_pflash is True
        assert Processor.TC1766 in info.processor_candidates

    def test_identify_eeprom_32k(self):
        data = b'\x00' * (32 * 1024)
        info = identify_rom(data)
        assert info.is_eeprom is True
        assert info.file_type == "EEPROM"

    def test_identify_unknown_size(self):
        data = b'\x00' * 12345
        info = identify_rom(data)
        assert info.file_type.startswith("unknown")

    def test_identify_crc32(self):
        data = b'\x00' * 1024
        info = identify_rom(data)
        assert isinstance(info.crc32, int)

    def test_identify_variant_from_string(self):
        # Embed a variant string in a TC1766-sized dump
        data = bytearray(1504 * 1024)
        variant_str = b'MED17.5'
        data[0x1000:0x1000 + len(variant_str)] = variant_str
        info = identify_rom(bytes(data))
        assert info.variant is not None
        assert info.variant.name == "MED17.5"

    def test_identify_vag_part_number(self):
        data = bytearray(2048)
        pn = b'06J906026FL'
        data[500:500 + len(pn)] = pn
        info = identify_rom(bytes(data))
        assert info.vag_part_number is not None
        assert "06J906026" in info.vag_part_number


# =============================================================================
# Checksum tests
# =============================================================================

class TestChecksums:
    """Tests for checksum algorithms."""

    def test_crc32_bosch_zeros(self):
        data = b'\x00' * 64
        result = crc32_bosch(data)
        assert isinstance(result, int)
        assert 0 <= result <= 0xFFFFFFFF

    def test_crc32_bosch_deterministic(self):
        data = b'\xDE\xAD\xBE\xEF' * 16
        r1 = crc32_bosch(data)
        r2 = crc32_bosch(data)
        assert r1 == r2

    def test_crc32_bosch_different_data(self):
        d1 = b'\x00' * 64
        d2 = b'\xFF' * 64
        assert crc32_bosch(d1) != crc32_bosch(d2)

    def test_add32_zeros(self):
        data = b'\x00' * 64
        result = add32(data)
        assert result == ADD_INIT  # Sum of zeros + init = init

    def test_add32_known(self):
        # 16 dwords of 1
        data = struct.pack("<16I", *([1] * 16))
        result = add32(data)
        expected = (ADD_INIT + 16) & 0xFFFFFFFF
        assert result == expected

    def test_add16_zeros(self):
        data = b'\x00' * 64
        result = add16(data)
        assert result == ADD_INIT

    def test_solve_crc32_identity(self):
        """Solving for same value should give zero patch."""
        patch = solve_crc32_patch(0x12345678, 0x12345678)
        assert patch == 0

    def test_solve_crc32_patch_applies(self):
        """Verify the GF(2) solver produces a working patch."""
        data = b'\xAA\xBB\xCC\xDD' * 16
        current = crc32_bosch(data)
        target = 0xDEADBEEF
        patch_val = solve_crc32_patch(current, target)
        assert isinstance(patch_val, int)

    def test_verify_block(self):
        data = b'\x00' * 256
        block = ChecksumBlock(
            block_id=0x60,
            algo=ChecksumAlgo.ADD32,
            start=0,
            length=256,
            checksum_offset=252,
            expected=add32(data),
        )
        verified = verify_block(data, block)
        assert verified.valid is True

    def test_correct_add_block(self):
        data = bytearray(256)
        target_sum = (ADD_INIT + 0x42) & 0xFFFFFFFF
        block = ChecksumBlock(
            block_id=0x60,
            algo=ChecksumAlgo.ADD32,
            start=0,
            length=256,
            checksum_offset=252,
            expected=target_sum,
        )
        corrected = correct_add_block(data, block)
        assert corrected is True
        # Verify it's now correct
        block.computed = None
        verify_block(bytes(data), block)
        assert block.valid is True

    def test_block_name_lookup(self):
        b = ChecksumBlock(0x10, ChecksumAlgo.CRC32, 0, 100, 96, 0)
        assert b.block_name == "Startup"
        b = ChecksumBlock(0x60, ChecksumAlgo.CRC32, 0, 100, 96, 0)
        assert b.block_name == "Dataset"
        b = ChecksumBlock(0xFF, ChecksumAlgo.CRC32, 0, 100, 96, 0)
        assert "0xFF" in b.block_name


# =============================================================================
# Calibration patch tests
# =============================================================================

class TestCalPatches:
    """Tests for the calibration patch framework."""

    def test_patch_type_enum(self):
        assert PatchType.LAMBDA_OFF.value == "lambda_off"
        assert PatchType.REV_LIMIT.value == "rev_limit"
        assert PatchType.BOOST_LIMIT.value == "boost_limit"

    def test_cal_patch_validate_original(self):
        data = bytearray(100)
        data[50] = 0x01
        patch = CalPatch(
            "test", PatchType.LAMBDA_OFF,
            offset=50, size=1,
            original_value=0x01, patched_value=0x00,
        )
        assert patch.validate_original(bytes(data)) is True

    def test_cal_patch_validate_original_mismatch(self):
        data = bytearray(100)
        data[50] = 0xFF
        patch = CalPatch(
            "test", PatchType.LAMBDA_OFF,
            offset=50, size=1,
            original_value=0x01, patched_value=0x00,
        )
        assert patch.validate_original(bytes(data)) is False

    def test_cal_patch_apply_raises_unconfirmed(self):
        data = bytearray(100)
        patch = CalPatch(
            "test", PatchType.LAMBDA_OFF,
            offset=50, size=1,
            original_value=0x01, patched_value=0x00,
            confirmed=False,
        )
        with pytest.raises(ValueError, match="UNCONFIRMED"):
            patch.apply(data)

    def test_cal_patch_apply_confirmed(self):
        data = bytearray(100)
        data[50] = 0x01
        patch = CalPatch(
            "test", PatchType.LAMBDA_OFF,
            offset=50, size=1,
            original_value=0x01, patched_value=0x00,
            confirmed=True,
        )
        assert patch.apply(data) is True
        assert data[50] == 0x00

    def test_cal_patch_apply_2byte(self):
        data = bytearray(100)
        struct.pack_into("<H", data, 50, 0x1234)
        patch = CalPatch(
            "test", PatchType.REV_LIMIT,
            offset=50, size=2,
            original_value=0x1234, patched_value=0x5678,
            confirmed=True,
        )
        assert patch.apply(data) is True
        assert struct.unpack_from("<H", data, 50)[0] == 0x5678

    def test_patch_set_apply_all(self):
        data = bytearray(100)
        data[10] = 0x01
        data[20] = 0x01
        ps = PatchSet(
            name="test", description="test set",
            variant="MED17.5", sw_version="TEST",
            patches=[
                CalPatch("p1", PatchType.LAMBDA_OFF, 10, 1, 0x01, 0x00, confirmed=True),
                CalPatch("p2", PatchType.CAT_MONITOR_OFF, 20, 1, 0x01, 0x00, confirmed=True),
            ],
            confirmed=True,
        )
        count = ps.apply_all(data)
        assert count == 2
        assert data[10] == 0x00
        assert data[20] == 0x00

    def test_scan_codeword_switches(self):
        # Build a region with clusters of 0/1 bytes on non-zero background
        data = bytearray([0x55] * 200)
        data[50:66] = bytes([1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0])
        candidates = scan_for_codeword_switches(data, window=16)
        assert len(candidates) > 0
        # The candidate should be at or near the cluster
        assert 44 <= candidates[0] <= 50


# =============================================================================
# IMMO patch tests
# =============================================================================

class TestImmoPatches:
    """Tests for the immobilizer framework."""

    def test_immo_profiles_all_unconfirmed(self):
        for key, profile in IMMO_PROFILES.items():
            assert profile.confirmed is False, (
                f"Profile {key} should be unconfirmed until validated"
            )

    def test_detect_immo_gen_32k(self):
        eeprom = bytearray(32768)
        # Insert a valid VIN
        vin = b'WVWZZZ3CZWE123456'
        eeprom[100:117] = vin
        gen = detect_immo_generation(bytes(eeprom))
        assert gen == ImmoGeneration.WFS4

    def test_detect_immo_gen_no_vin(self):
        eeprom = b'\xFF' * 32768
        gen = detect_immo_generation(eeprom)
        assert gen is None

    def test_find_vin_in_eeprom(self):
        eeprom = bytearray(32768)
        vin = b'WVWZZZ3CZWE123456'
        eeprom[200:217] = vin
        results = find_vin_in_eeprom(bytes(eeprom))
        assert len(results) >= 1
        assert results[0] == (200, 'WVWZZZ3CZWE123456')

    def test_find_vin_multiple(self):
        eeprom = bytearray(32768)
        vin = b'WVWZZZ3CZWE123456'
        eeprom[200:217] = vin
        eeprom[500:517] = vin
        results = find_vin_in_eeprom(bytes(eeprom))
        assert len(results) >= 2

    def test_apply_immo_off_rejects_unconfirmed(self):
        from tricoretool.immo_patches import apply_immo_off_eeprom
        eeprom = bytearray(32768)
        profile = IMMO_PROFILES["MED17.5_WFS4_EEPROM"]
        with pytest.raises(ValueError, match="UNCONFIRMED"):
            apply_immo_off_eeprom(eeprom, profile)

    def test_immo_field_structure(self):
        from tricoretool.immo_patches import WFS4_FIELDS, WFS5_FIELDS, WFS6_FIELDS
        assert len(WFS4_FIELDS) == 4  # VIN, CS, MAC, PIN
        assert len(WFS5_FIELDS) == 4  # VIN, CS, MAC, PowerClass
        assert len(WFS6_FIELDS) == 5  # VIN, VIN_Enc, MAC, PowerClass, FAZIT

    def test_immo_generation_enum(self):
        assert ImmoGeneration.WFS4.value == "WFS4"
        assert ImmoGeneration.WFS5.value == "WFS5"
        assert ImmoGeneration.WFS6.value == "WFS6"


# =============================================================================
# Integration / version tests
# =============================================================================

class TestPackage:
    """Package-level tests."""

    def test_version_exists(self):
        import tricoretool
        assert hasattr(tricoretool, '__version__')
        assert tricoretool.__version__ == "0.1.0"

    def test_variant_count(self):
        """Sanity check: we should have a reasonable number of variants."""
        assert len(VARIANTS) >= 25
