"""Tests for the A2L parser."""

import tempfile
import pytest

from tricoretool.a2l_parser import (
    parse_a2l, A2LFile, A2LCharacteristic, A2LMeasurement,
    type_size, _bitmask_to_bit,
)


SAMPLE_A2L = """
ASAP2_VERSION 1 40
/begin MODULE TestModule ""

    /begin CHARACTERISTIC
        KFZW
        "Ignition timing base map"
        MAP
        0x80050E79
        RECORD_LAYOUT RL_SWORD
        100.0
        CONVERSION CM_DEGREE
        -40.0
        80.0
        DISPLAY_IDENTIFIER KFZW
    /end CHARACTERISTIC

    /begin CHARACTERISTIC
        CDKAT
        "Catalyst monitoring enable"
        VALUE
        0x80055960
        RECORD_LAYOUT RL_UBYTE
        0
        NO_COMPU_METHOD
        0
        1
    /end CHARACTERISTIC

    /begin CHARACTERISTIC
        VMAX_SPEED
        "Maximum vehicle speed"
        VALUE
        0x8006318A
        RECORD_LAYOUT RL_UWORD
        100
        NO_COMPU_METHOD
        0
        30000
    /end CHARACTERISTIC

    /begin MEASUREMENT
        nmot_w
        "Engine speed"
        UWORD
        NO_COMPU_METHOD
        0
        0
        0.0
        8000.0
        ECU_ADDRESS 0xD0001234
        DISPLAY_IDENTIFIER nmot
    /end MEASUREMENT

    /begin MEASUREMENT
        B_cdkat
        "Catalyst diag active"
        UBYTE
        NO_COMPU_METHOD
        0
        0
        0.0
        1.0
        ECU_ADDRESS 0xD0005678
        BIT_MASK 0x04
        DISPLAY_IDENTIFIER B_cdkat
    /end MEASUREMENT

/end MODULE
"""


class TestA2LParser:
    """Tests for the A2L file parser."""

    @pytest.fixture
    def a2l_file(self, tmp_path):
        path = tmp_path / "test.a2l"
        path.write_text(SAMPLE_A2L, encoding='latin-1')
        return str(path)

    def test_parse_characteristics(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert len(result.characteristics) == 3
        assert "KFZW" in result.characteristics
        assert "CDKAT" in result.characteristics
        assert "VMAX_SPEED" in result.characteristics

    def test_characteristic_address(self, a2l_file):
        result = parse_a2l(a2l_file)
        kfzw = result.characteristics["KFZW"]
        assert kfzw.address == 0x80050E79
        assert kfzw.file_offset == 0x050E79

    def test_characteristic_description(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert result.characteristics["KFZW"].description == "Ignition timing base map"

    def test_characteristic_type(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert result.characteristics["KFZW"].char_type == "MAP"
        assert result.characteristics["CDKAT"].char_type == "VALUE"

    def test_parse_measurements(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert len(result.measurements) == 2
        assert "nmot_w" in result.measurements

    def test_measurement_address(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert result.measurements["nmot_w"].address == 0xD0001234

    def test_measurement_bitmask(self, a2l_file):
        result = parse_a2l(a2l_file)
        m = result.measurements["B_cdkat"]
        assert m.bitmask == 0x04
        assert m.bit_position == 2

    def test_display_identifier(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert result.measurements["nmot_w"].display_id == "nmot"

    def test_counts(self, a2l_file):
        result = parse_a2l(a2l_file)
        assert result.map_count == 3
        assert result.measurement_count == 2


class TestTypeSize:
    def test_ubyte(self):
        assert type_size("UBYTE") == 1

    def test_uword(self):
        assert type_size("UWORD") == 2

    def test_bosch_internal(self):
        assert type_size("KwUb") == 1
        assert type_size("KwWU16") == 2
        assert type_size("KwUl") == 4

    def test_unknown(self):
        assert type_size("NONEXISTENT") == 0


class TestBitmask:
    def test_bit0(self):
        assert _bitmask_to_bit("0x01") == 0

    def test_bit2(self):
        assert _bitmask_to_bit("0x04") == 2

    def test_bit7(self):
        assert _bitmask_to_bit("0x80") == 7


class TestXDFParser:
    """Tests for the TunerPro XDF parser."""

    @pytest.fixture
    def xdf_path(self):
        path = "/home/claude/MxT/example/med17/404H/404H_normal.xdf"
        import os
        if not os.path.exists(path):
            pytest.skip("MxT example XDF not available")
        return path

    def test_parse_xdf(self, xdf_path):
        from tricoretool.xdf_parser import parse_xdf
        xdf = parse_xdf(xdf_path)
        assert xdf.map_count > 100  # Should have thousands of maps

    def test_find_speed_maps(self, xdf_path):
        from tricoretool.xdf_parser import parse_xdf
        xdf = parse_xdf(xdf_path)
        speed = xdf.find_map("speed limit")
        assert len(speed) >= 1

    def test_maps_in_range(self, xdf_path):
        from tricoretool.xdf_parser import parse_xdf
        xdf = parse_xdf(xdf_path)
        # Cal area range
        maps = xdf.maps_in_range(0x030000, 0x070000)
        assert len(maps) > 0

    def test_base_offset(self, xdf_path):
        from tricoretool.xdf_parser import parse_xdf
        xdf = parse_xdf(xdf_path)
        assert xdf.base_offset > 0
        assert xdf.base_subtract is True
