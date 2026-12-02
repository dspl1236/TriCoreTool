"""Locate the MED17.5 CD (diagnostic enable) codeword block.

The CD codewords (CDKAT, CDLSH, CDTANKL, ...) are single bytes stored as one
contiguous block in alphabetical order, directly followed by the first CW
codewords (CWADRES, CWAGR, ...). Reference layout: the WinOLS DAMOS for the
VW Golf 6 GTI (1K0907115AK, MED17 CB.02.04.04), with 77 names at 0x0591A6,
preceded by the bytes ``1a 1a``.

Other software versions (checked: 06J906026AF/DN/EH, 8P0907115BA) keep the
same layout from CDLBK to the end of the block, but differ before it: one
name may be missing, and the block start is not always marked. So:

- The block **end** is found from landmarks: CDLBK = 7 at end-28, CDLLR = 3
  at end-26, CDNWS = 2 at end-14, every byte from CDLBK on is a codeword
  value (0..7), and the CW codewords after the block read
  ``CWAGR..CWALE = 01 01 00 00 01``. The match must be unique in the file.
- Names from CDLBK to CDWVERAD, and CWADRES/CWAGR/CWAGREO, are placed from
  the end (``addresses``).
- Names before CDLBK (CDKAT, CDAGR, CDHSH, ...) are placed only when the
  block has exactly the reference layout: ``1a 1a`` marker, 49 codeword bytes
  up to CDLBK. Otherwise they are listed in ``ambiguous`` and must not be
  written.

Versions up to v0.8.4 located the block by a 16-byte signature that actually
matches a calibration table (map axes), so codeword writes landed in map data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Reference CD names, in block order (CCZB DAMOS, 0x0591A6..0x0591F2).
REF_CD_NAMES: tuple[str, ...] = (
    "CDAAV", "CDAGR", "CDAGRE", "CDAGRL", "CDAGRS", "CDAGRV", "CDALLR",
    "CDATNV", "CDATR", "CDATS", "CDATVH", "CDATVV", "CDDCV", "CDDMTL",
    "CDDPL", "CDDSBKV", "CDDST", "CDDTESK", "CDDTKA", "CDDYLSF", "CDDYLSH",
    "CDDYLSU", "CDEDSS", "CDEGFE", "CDEHFM", "CDEONV", "CDFTDLA", "CDGGGTS",
    "CDHELSU", "CDHNOHK", "CDHNOHKE", "CDHRLSU", "CDHRLSUE", "CDHSF",
    "CDHSFE", "CDHSH", "CDHSHE", "CDHSV", "CDHSVSA", "CDICLSU", "CDKAT",
    "CDKATF", "CDKATSP", "CDKVS", "CDKVSCMB", "CDLASF", "CDLASH", "CDLATP",
    "CDLATV", "CDLBK", "CDLDP", "CDLLR", "CDLSF", "CDLSH", "CDLSV", "CDLSVE",
    "CDLSVST", "CDLSVV", "CDMD", "CDMKATS", "CDNOHK", "CDNOHKP", "CDNOLSU",
    "CDNWS", "CDPLLSU", "CDRHLSH", "CDSALSU", "CDSKNO", "CDSLS", "CDSLSE",
    "CDSWE", "CDTABKOM", "CDTANKL", "CDTES", "CDULSU", "CDVKT", "CDWVERAD",
)
REF_LEN = len(REF_CD_NAMES)                    # 77
_TAIL_FROM = REF_CD_NAMES.index("CDLBK")       # 49: names from here are end-anchored
_TAIL_LEN = REF_LEN - _TAIL_FROM               # 28

# CW codewords right after the block that match in every checked file
REF_CW_TAIL: dict[str, int] = {"CWADRES": 0, "CWAGR": 1, "CWAGREO": 2}

_START_MARKER = b"\x1a\x1a"
_MAX_CODEWORD = 7
_SEARCH_START = 0x040000
# end-28: CDLBK=7, end-26: CDLLR=3, end-14: CDNWS=2, end+1..+5: 01 01 00 00 01
_END_RE = re.compile(
    rb"(?=\x07.\x03.{11}\x02.{13}.\x01\x01\x00\x00\x01)", re.DOTALL)


@dataclass
class CDBlock:
    """A located CD block. Only ``addresses`` are safe to read or write."""
    end: int                              # address of CWADRES
    reference_layout: bool                # start marker + all 77 names placed
    addresses: dict[str, int] = field(default_factory=dict)
    ambiguous: list[str] = field(default_factory=list)

    @property
    def start(self) -> int | None:
        return self.end - REF_LEN if self.reference_layout else None

    def address(self, name: str) -> int | None:
        """Address of a CD name or tail CW name, or None if not certain."""
        if name in self.addresses:
            return self.addresses[name]
        if name in REF_CW_TAIL:
            return self.end + REF_CW_TAIL[name]
        return None


def _ends(data: bytes):
    for m in _END_RE.finditer(data, _SEARCH_START):
        end = m.start() + _TAIL_LEN
        if max(data[end - _TAIL_LEN:end]) <= _MAX_CODEWORD:
            yield end


def find_cd_block(data: bytes) -> CDBlock | None:
    """Return the CD block if exactly one candidate matches, else None."""
    data = bytes(data)
    ends = list(_ends(data))
    if len(ends) != 1:
        return None
    end = ends[0]
    start = end - REF_LEN
    reference = (
        start - 2 >= _SEARCH_START
        and data[start - 2:start] == _START_MARKER
        and max(data[start:end]) <= _MAX_CODEWORD
    )
    cd = CDBlock(end=end, reference_layout=reference)
    for i, name in enumerate(REF_CD_NAMES):
        if i >= _TAIL_FROM or reference:
            cd.addresses[name] = start + i
        else:
            cd.ambiguous.append(name)
    return cd
