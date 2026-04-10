"""Tests for xdf_parser.py — XDF parsing and export."""

import os
import xml.etree.ElementTree as ET

import pytest

from tricoretool.xdf_parser import (
    XDFFile,
    XDFMap,
    _map_category,
    _xml_escape,
    export_xdf,
    parse_xdf,
    xdf_summary,
)

# -----------------------------------------------------------------------
# Minimal XDF content for testing parse_xdf without external files
# -----------------------------------------------------------------------

MINIMAL_XDF = """\
<XDFFORMAT version="1.70">
  <XDFHEADER>
    <flags>0x1</flags>
    <deftitle>Test XDF</deftitle>
    <BASEOFFSET offset="0" subtract="0" />
  </XDFHEADER>
  <CATEGORY index="0x01" name="Speed Limiter" />
  <XDFTABLE uniqueid="0x0001" flags="0x0">
    <title>VMAX_SPEED_LIMITER</title>
    <CATEGORYMEM category="1" />
    <XDFAXIS id="z">
      <EMBEDDEDDATA mmedaddress="0x6318A"
        mmedelementsizebits="16"
        mmedcolcount="1" mmedrowcount="1" />
      <units>km/h</units>
    </XDFAXIS>
  </XDFTABLE>
  <XDFTABLE uniqueid="0x0002" flags="0x0">
    <title>TORQUE_MAP</title>
    <XDFAXIS id="z">
      <EMBEDDEDDATA mmedaddress="0x50000"
        mmedelementsizebits="16"
        mmedcolcount="8" mmedrowcount="16" />
      <units>Nm</units>
    </XDFAXIS>
  </XDFTABLE>
</XDFFORMAT>
"""

MINIMAL_XDF_WITH_BASE = """\
<XDFFORMAT version="1.70">
  <XDFHEADER>
    <BASEOFFSET offset="2147483648" subtract="1" />
  </XDFHEADER>
  <XDFTABLE uniqueid="0x0001" flags="0x0">
    <title>MAP_WITH_BASE</title>
    <XDFAXIS id="z">
      <EMBEDDEDDATA mmedaddress="0x80050000"
        mmedelementsizebits="8"
        mmedcolcount="4" mmedrowcount="4" />
    </XDFAXIS>
  </XDFTABLE>
</XDFFORMAT>
"""


class TestParseXDF:
    """Test XDF file parsing."""

    def test_parse_minimal_xdf(self, tmp_dir):
        path = os.path.join(tmp_dir, "test.xdf")
        with open(path, "w") as f:
            f.write(MINIMAL_XDF)

        xdf = parse_xdf(path)
        assert xdf.map_count == 2
        assert "VMAX_SPEED_LIMITER" in xdf.maps
        assert "TORQUE_MAP" in xdf.maps

    def test_map_address(self, tmp_dir):
        path = os.path.join(tmp_dir, "test.xdf")
        with open(path, "w") as f:
            f.write(MINIMAL_XDF)

        xdf = parse_xdf(path)
        vmax = xdf.maps["VMAX_SPEED_LIMITER"]
        assert vmax.address == 0x6318A

    def test_map_dimensions(self, tmp_dir):
        path = os.path.join(tmp_dir, "test.xdf")
        with open(path, "w") as f:
            f.write(MINIMAL_XDF)

        xdf = parse_xdf(path)
        torque = xdf.maps["TORQUE_MAP"]
        assert torque.rows == 16
        assert torque.cols == 8
        assert torque.element_bits == 16

    def test_base_offset_subtract(self, tmp_dir):
        path = os.path.join(tmp_dir, "test.xdf")
        with open(path, "w") as f:
            f.write(MINIMAL_XDF_WITH_BASE)

        xdf = parse_xdf(path)
        assert xdf.base_offset == 0x80000000
        assert xdf.base_subtract is True
        m = xdf.maps["MAP_WITH_BASE"]
        assert m.file_offset == 0x80050000 - 0x80000000

    def test_category_parsing(self, tmp_dir):
        path = os.path.join(tmp_dir, "test.xdf")
        with open(path, "w") as f:
            f.write(MINIMAL_XDF)

        xdf = parse_xdf(path)
        assert 1 in xdf.categories
        assert xdf.categories[1] == "Speed Limiter"

    def test_filename_stored(self, tmp_dir):
        path = os.path.join(tmp_dir, "my_maps.xdf")
        with open(path, "w") as f:
            f.write(MINIMAL_XDF)

        xdf = parse_xdf(path)
        assert xdf.filename == "my_maps.xdf"


class TestXDFFile:
    """Test XDFFile dataclass methods."""

    def test_file_offset_add(self):
        xdf = XDFFile(base_offset=100, base_subtract=False)
        assert xdf.file_offset(50) == 150

    def test_file_offset_subtract(self):
        xdf = XDFFile(base_offset=0x80000000, base_subtract=True)
        assert xdf.file_offset(0x80050000) == 0x50000

    def test_maps_in_range(self):
        m1 = XDFMap("a", address=0, file_offset=100, rows=1, cols=1)
        m2 = XDFMap("b", address=0, file_offset=200, rows=1, cols=1)
        m3 = XDFMap("c", address=0, file_offset=300, rows=1, cols=1)
        xdf = XDFFile(maps={"a": m1, "b": m2, "c": m3})
        found = xdf.maps_in_range(150, 250)
        assert len(found) == 1
        assert found[0].title == "b"

    def test_find_map_by_keyword(self):
        m1 = XDFMap("VMAX_SPEED", address=0, file_offset=0)
        m2 = XDFMap("TORQUE_MAP", address=0, file_offset=0)
        xdf = XDFFile(maps={"VMAX_SPEED": m1, "TORQUE_MAP": m2})
        found = xdf.find_map("speed")
        assert len(found) == 1
        assert found[0].title == "VMAX_SPEED"

    def test_find_map_case_insensitive(self):
        m1 = XDFMap("Boost_Target", address=0, file_offset=0)
        xdf = XDFFile(maps={"Boost_Target": m1})
        assert len(xdf.find_map("BOOST")) == 1
        assert len(xdf.find_map("boost")) == 1

    def test_map_count(self):
        xdf = XDFFile()
        assert xdf.map_count == 0
        xdf.maps["a"] = XDFMap("a", address=0, file_offset=0)
        assert xdf.map_count == 1


class TestXDFSummary:
    """Test XDF summary output."""

    def test_summary_output(self):
        m1 = XDFMap("SPEED_LIMIT", 0, 0, category="Speed Limiter")
        xdf = XDFFile(filename="test.xdf", maps={"SPEED_LIMIT": m1})
        summary = xdf_summary(xdf)
        assert "test.xdf" in summary
        assert "Maps: 1" in summary


class TestMapCategory:
    """Test map category classification."""

    def test_speed(self):
        assert _map_category("VMAX_SPEED_LIMITER") == "Speed Limiter"

    def test_torque(self):
        assert _map_category("TORQUE_REQUEST") == "Torque Limiting"

    def test_boost(self):
        assert _map_category("BOOST_TARGET") == "Boost Control"

    def test_ignition(self):
        assert _map_category("KFZW_BASE") == "Ignition"

    def test_knock(self):
        assert _map_category("KNOCK_THRESHOLD") == "Knock Control"

    def test_torque_model(self):
        assert _map_category("KFMIRL") == "Torque Model"
        assert _map_category("KFMIOP") == "Torque Model"

    def test_default_calibration(self):
        assert _map_category("SOME_UNKNOWN_MAP") == "Calibration"


class TestXmlEscape:
    """Test XML special character escaping."""

    def test_ampersand(self):
        assert _xml_escape("A & B") == "A &amp; B"

    def test_less_than(self):
        assert _xml_escape("a < b") == "a &lt; b"

    def test_greater_than(self):
        assert _xml_escape("a > b") == "a &gt; b"

    def test_quote(self):
        assert _xml_escape('say "hello"') == 'say &quot;hello&quot;'

    def test_no_escaping_needed(self):
        assert _xml_escape("plain text") == "plain text"

    def test_combined(self):
        assert _xml_escape('<a&b>') == '&lt;a&amp;b&gt;'


class TestExportXDF:
    """Test XDF export from FirmwareProfile."""

    def test_export_generates_valid_xml(self):
        from tricoretool.confirmed_profiles import FirmwareProfile, MapAddress

        profile = FirmwareProfile(
            vag_pn="06J906026AF",
            bosch_hw="0261201954",
            sw_version="CB.02.04.03",
            ecu_variant="MED17.5",
            processor="TC1766",
            flash_size=0x100000,
            description="Test profile",
            maps=[
                MapAddress(
                    "VMAX_SPEED_LIMITER",
                    offset=0x06318A,
                    size_bytes=2,
                    element_size=2,
                    unit="km/h",
                ),
            ],
        )

        xdf_text = export_xdf(profile)
        # Should be valid XML
        root = ET.fromstring(xdf_text)
        assert root.tag == "XDFFORMAT"

    def test_export_contains_map_title(self):
        from tricoretool.confirmed_profiles import FirmwareProfile, MapAddress

        profile = FirmwareProfile(
            vag_pn="06J906026AF",
            bosch_hw="0261201954",
            sw_version="CB.02.04.03",
            ecu_variant="MED17.5",
            processor="TC1766",
            flash_size=0x100000,
            maps=[
                MapAddress("VMAX_SPEED_LIMITER", offset=0x06318A,
                           size_bytes=2, element_size=2),
            ],
        )

        xdf_text = export_xdf(profile)
        assert "VMAX_SPEED_LIMITER" in xdf_text

    def test_export_contains_address(self):
        from tricoretool.confirmed_profiles import FirmwareProfile, MapAddress

        profile = FirmwareProfile(
            vag_pn="TEST",
            bosch_hw="TEST",
            sw_version="1.0",
            ecu_variant="MED17.5",
            processor="TC1766",
            flash_size=0x100000,
            maps=[
                MapAddress("MAP1", offset=0x50000, size_bytes=32,
                           element_size=2, rows=4, cols=4),
            ],
        )

        xdf_text = export_xdf(profile)
        assert "0x50000" in xdf_text

    def test_export_rejects_non_profile(self):
        with pytest.raises(TypeError, match="Expected FirmwareProfile"):
            export_xdf({"not": "a profile"})
