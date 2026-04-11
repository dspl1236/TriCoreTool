"""
XDF (TunerPro) parser for community calibration definitions.

XDF files are XML-based map definitions used by TunerPro, WinOLS, and
the community tuning ecosystem. Each XDFTABLE defines a calibration
map with address, dimensions, encoding, and axis information.

This parser extracts map addresses and metadata for cross-referencing
with our scanner results and A2L data.
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class XDFMap:
    """A calibration map from an XDF file."""
    title: str
    address: int                # Raw mmedaddress from XDF
    file_offset: int            # Adjusted by base offset
    rows: int = 1
    cols: int = 1
    element_bits: int = 16
    category: str = ""
    unit: str = ""
    description: str = ""


@dataclass
class XDFFile:
    """Parsed contents of an XDF file."""
    filename: str = ""
    base_offset: int = 0        # BASEOFFSET value
    base_subtract: bool = False # Whether to subtract base
    maps: dict[str, XDFMap] = field(default_factory=dict)
    categories: dict[int, str] = field(default_factory=dict)

    @property
    def map_count(self) -> int:
        return len(self.maps)

    def file_offset(self, raw_address: int) -> int:
        """Convert raw XDF address to file offset."""
        if self.base_subtract:
            return raw_address - self.base_offset
        return raw_address + self.base_offset

    def maps_in_range(self, start: int, end: int) -> list[XDFMap]:
        """Return maps whose file_offset falls in [start, end)."""
        return [m for m in self.maps.values()
                if start <= m.file_offset < end]

    def find_map(self, keyword: str) -> list[XDFMap]:
        """Find maps by keyword in title (case-insensitive)."""
        kw = keyword.lower()
        return [m for m in self.maps.values() if kw in m.title.lower()]


def parse_xdf(filepath: str) -> XDFFile:
    """
    Parse a TunerPro XDF file.

    Args:
        filepath: Path to .xdf file

    Returns:
        XDFFile with parsed map definitions
    """
    result = XDFFile(filename=Path(filepath).name)

    tree = ET.parse(filepath)
    root = tree.getroot()

    # Parse base offset
    for bo in root.iter("BASEOFFSET"):
        result.base_offset = int(bo.get("offset", "0"))
        result.base_subtract = bo.get("subtract", "0") == "1"

    # Parse categories
    for cat in root.iter("CATEGORY"):
        idx = int(cat.get("index", "0"), 0)
        name = cat.get("name", "")
        result.categories[idx] = name

    # Parse tables
    for table in root.iter("XDFTABLE"):
        title_el = table.find("title")
        if title_el is None or not title_el.text:
            continue
        title = title_el.text.strip()

        # Skip axis definitions (they have "x " or "y " prefix patterns)
        if title.endswith(")") and (" x " in title or " y " in title):
            # This might be an axis label, but keep the main table
            pass

        # Get embedded data (the Z-axis / main data)
        raw_addr = 0
        rows = 1
        cols = 1
        bits = 16

        # Look for Z-axis embedded data (the actual map values)
        for axis in table.iter("XDFAXIS"):
            axis_id = axis.get("id", "")
            if axis_id == "z":
                for ed in axis.iter("EMBEDDEDDATA"):
                    addr_str = ed.get("mmedaddress", "")
                    if addr_str:
                        raw_addr = int(addr_str, 0)
                    r = ed.get("mmedrowcount", "")
                    if r:
                        rows = int(r)
                    c = ed.get("mmedcolcount", "")
                    if c:
                        cols = int(c)
                    b = ed.get("mmedelementsizebits", "")
                    if b:
                        bits = int(b)

        # Some XDFs put the address directly in a top-level EMBEDDEDDATA
        if raw_addr == 0:
            for ed in table.iter("EMBEDDEDDATA"):
                addr_str = ed.get("mmedaddress", "")
                if addr_str:
                    raw_addr = int(addr_str, 0)
                    r = ed.get("mmedrowcount", "")
                    if r:
                        rows = int(r)
                    c = ed.get("mmedcolcount", "")
                    if c:
                        cols = int(c)
                    b = ed.get("mmedelementsizebits", "")
                    if b:
                        bits = int(b)
                    break

        if raw_addr == 0:
            continue

        # Compute file offset
        file_off = result.file_offset(raw_addr)

        # Get category
        cat_name = ""
        for ci in table.iter("CATEGORYMEM"):
            cat_idx = int(ci.get("index", "0"), 0)
            cat_name = result.categories.get(cat_idx, "")
            break

        # Get units from math equation if available
        unit = ""
        for math_el in table.iter("MATH"):
            unit_str = math_el.get("units", "")
            if unit_str:
                unit = unit_str

        xdf_map = XDFMap(
            title=title,
            address=raw_addr,
            file_offset=file_off,
            rows=rows,
            cols=cols,
            element_bits=bits,
            category=cat_name,
            unit=unit,
        )
        result.maps[title] = xdf_map

    return result


def xdf_summary(xdf: XDFFile) -> str:
    """Generate a summary of an XDF file."""
    lines = [
        f"XDF: {xdf.filename}",
        f"Base offset: {xdf.base_offset} (subtract={xdf.base_subtract})",
        f"Maps: {xdf.map_count}",
        f"Categories: {len(xdf.categories)}",
    ]

    # Group by category
    by_cat = {}
    for m in xdf.maps.values():
        cat = m.category or "(uncategorized)"
        if cat not in by_cat:
            by_cat[cat] = []
        by_cat[cat].append(m)

    lines.append("\nBy category:")
    for cat in sorted(by_cat):
        lines.append(f"  {cat}: {len(by_cat[cat])} maps")

    return "\n".join(lines)


# =============================================================================
# export_xdf was removed in v0.5.0 — the GUI is fully scanner-driven
# and no longer depends on confirmed profiles for XDF generation.
