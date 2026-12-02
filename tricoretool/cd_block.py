"""Locate the MED17.5 CD (diagnostic enable) codeword block.

The CD codewords (CDKAT, CDLSH, CDTANKL, ...) are single bytes stored as one
contiguous block in alphabetical order, directly followed by the first CW
codewords (CWADRES, CWAGR, ...). Reference layout: the WinOLS DAMOS for the
VW Golf 6 GTI (1K0907115AK, MED17 CB.02.04.04), with 77 names at 0x0591A6.
Other software versions leave out one or two names (CDKATF, CDDCV, CDDMTL
seen so far), so the block can be 75, 76 or 77 bytes long.

How the block is found:

1. **End** (address of CWADRES), from landmarks: CDLBK = 7 at end-28,
   CDLLR = 3 at end-26, CDNWS = 2 at end-14, every byte from CDLBK on is a
   codeword value (0..7), and the CW codewords after the block read
   ``CWAGR..CWALE = 01 01 00 00 01``. The match must be unique in the file.
   The last 28 names (CDLBK..CDWVERAD) have the same layout everywhere and
   are always placed from the end.
2. **Full layout, from the engine code.** The calibration objects are
   reached through a sorted table of pointers (register A9 holds its base),
   and one entry of it points to the start of the CD block, which gives the
   block length. One function, the codeword evaluator, reads every CD byte
   with a fixed offset, in a fixed source order (``_EVAL_ORDER``, taken from
   the Golf). The names a file leaves out are the set for which the Golf
   order, shifted by the missing names, reproduces the file's reads exactly.
   Only an exact, unique match is used.
3. **Fallback**: without a usable code match, a block preceded by
   ``1a 1a`` with 77 codeword bytes is the reference layout. Otherwise only
   the tail is placed and the other names are listed in ``ambiguous``.

Versions up to v0.8.4 located the block by a 16-byte signature that actually
matches a calibration table (map axes), so codeword writes landed in map data.
"""

from __future__ import annotations

import itertools
import re
import struct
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

# Order in which the Golf's codeword evaluator (ld.a a15,[a9]0x654 at
# 0x12F840) reads the CD bytes. CDWVERAD is never read.
_EVAL_ORDER: tuple[str, ...] = (
    "CDDYLSF", "CDLSVV", "CDDMTL", "CDATVV", "CDEONV", "CDDTESK", "CDDTKA",
    "CDNOLSU", "CDMD", "CDSWE", "CDLSV", "CDLSH", "CDHSV", "CDLSVST",
    "CDLASH", "CDLATV", "CDLATP", "CDHSVSA", "CDKVS", "CDDSBKV", "CDLASF",
    "CDDST", "CDTES", "CDLDP", "CDAGR", "CDSLS", "CDSLSE", "CDATVH",
    "CDHSH", "CDKAT", "CDNWS", "CDNWS", "CDNWS", "CDATNV", "CDVKT",
    "CDAGRV", "CDLLR", "CDLLR", "CDLBK", "CDLBK", "CDLBK", "CDLBK",
    "CDTANKL", "CDAGRL", "CDAGRS", "CDHSHE", "CDAGRE", "CDHNOHK",
    "CDHNOHKE", "CDNOHK", "CDSKNO", "CDEDSS", "CDEHFM", "CDATS", "CDATR",
    "CDKATSP", "CDKATSP", "CDKATSP", "CDGGGTS", "CDDCV", "CDHRLSU",
    "CDHRLSUE", "CDNOHKP", "CDAAV", "CDLSF", "CDHSF", "CDHSFE", "CDSALSU",
    "CDDYLSU", "CDHELSU", "CDPLLSU", "CDULSU", "CDICLSU", "CDFTDLA",
    "CDEGFE", "CDKATF", "CDKVSCMB", "CDLSVE", "CDALLR", "CDRHLSH",
    "CDDYLSH", "CDDPL", "CDTABKOM", "CDMKATS",
)
_EVAL_IDX = tuple(REF_CD_NAMES.index(n) for n in _EVAL_ORDER)
_MAX_MISSING = 2                               # most seen: 2 (75-byte blocks)

# CW codewords right after the block that match in every checked file
REF_CW_TAIL: dict[str, int] = {"CWADRES": 0, "CWAGR": 1, "CWAGREO": 2}

_START_MARKER = b"\x1a\x1a"
_MAX_CODEWORD = 7
_SEARCH_START = 0x040000
_FLASH = 0x80000000
# end-28: CDLBK=7, end-26: CDLLR=3, end-14: CDNWS=2, end+1..+5: 01 01 00 00 01
_END_RE = re.compile(
    rb"(?=\x07.\x03.{11}\x02.{13}.\x01\x01\x00\x00\x01)", re.DOTALL)


@dataclass
class CDBlock:
    """A located CD block. Only ``addresses`` are safe to read or write."""
    end: int                              # address of CWADRES
    start: int | None = None              # set when the full layout is known
    source: str = "tail"                  # "code", "marker" or "tail"
    missing: list[str] = field(default_factory=list)   # names this software lacks
    addresses: dict[str, int] = field(default_factory=dict)
    ambiguous: list[str] = field(default_factory=list)

    @property
    def full_layout(self) -> bool:
        return self.start is not None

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


# --- full layout from the engine code ---------------------------------------

def _u32(data: bytes, i: int) -> int:
    return struct.unpack_from("<I", data, i)[0]


def _table_entry(data: bytes, start: int) -> tuple[int, int] | None:
    """(table base, entry index) of a sorted calibration pointer table entry
    pointing at ``start``; None unless exactly one such entry exists."""
    needle = struct.pack("<I", _FLASH + start)
    found = []
    pos = data.find(needle)
    while pos != -1:
        if pos % 4 == 0 and pos >= 4 and pos + 8 <= len(data):
            prev, nxt = _u32(data, pos - 4), _u32(data, pos + 4)
            if _FLASH <= prev < _FLASH + start < nxt < _FLASH + len(data):
                base = pos
                while base >= 4 and _FLASH <= _u32(data, base - 4) < _u32(data, base):
                    base -= 4
                found.append((base, (pos - base) // 4))
        pos = data.find(needle, pos + 1)
    return found[0] if len(found) == 1 else None


def _bol_off(w: int) -> int:
    off = ((w >> 16) & 0x3F) | (((w >> 28) & 0xF) << 6) | (((w >> 22) & 0x3F) << 10)
    return off - 0x10000 if off & 0x8000 else off


_BOL_LOADS = (0x39, 0x79, 0xC9, 0xB9, 0x19, 0x99, 0xD9)   # ld.bu/b/h/hu/w/a, lea
_BO_LOADS = (0x20, 0x21, 0x22, 0x23, 0x24, 0x26, 0x28)


def _reads(data: bytes, pos: int, areg: int, limit: int = 0x4000) -> list[int]:
    """Offsets of loads through ``areg`` from ``pos`` until return or reload."""
    out: list[int] = []
    end = min(len(data) - 4, pos + limit)
    while pos < end:
        if data[pos] & 1 == 0:                       # 16-bit instruction
            hw = data[pos] | data[pos + 1] << 8
            if hw == 0x9000:                         # ret
                break
            op, b = hw & 0xFF, (hw >> 12) & 0xF
            if op == 0x0C and b == areg:             # ld.bu d15,[a b]off4
                out.append((hw >> 8) & 0xF)
            elif op == 0x14 and b == areg:           # ld.bu d,[a b]
                out.append(0)
            elif op == 0x08 and areg == 15:          # ld.bu d,[a15]off4
                out.append((hw >> 12) & 0xF)
            pos += 2
            continue
        w = _u32(data, pos)
        op, a, b = w & 0xFF, (w >> 8) & 0xF, (w >> 12) & 0xF
        if op == 0x99 and a == areg and b == 9:      # pointer reloaded from table
            break
        if op in _BOL_LOADS and b == areg:
            out.append(_bol_off(w))
        elif op == 0x09 and b == areg and ((w >> 22) & 0x3F) in _BO_LOADS:
            off = ((w >> 16) & 0x3F) | (((w >> 28) & 0xF) << 6)
            out.append(off - 0x400 if off & 0x200 else off)
        pos += 4
    return out


def _evaluator_reads(data: bytes, index: int) -> list[int]:
    """CD-object reads of the longest ``ld.a aX,[a9]<index*4>`` user."""
    off = 4 * index
    if off > 0x7FFF:
        return []
    w = 0x99 | (9 << 12) | ((off & 0x3F) << 16) | (((off >> 10) & 0x3F) << 22) \
        | (((off >> 6) & 0xF) << 28)
    pat = re.compile(re.escape(bytes([0x99])) + rb"[\x90-\x9f]"
                     + re.escape(struct.pack("<I", w)[2:]))
    best: list[int] = []
    for m in pat.finditer(data):
        if m.start() % 2:
            continue
        seq = _reads(data, m.start() + 4, data[m.start() + 1] & 0xF)
        if len(seq) > len(best):
            best = seq
    return best


def _solve_missing(reads: list[int], length: int) -> tuple[int, ...] | None:
    """Reference indices of the names left out, if exactly one set fits."""
    target = [k for k in reads if k < length]
    sols = []
    # Only names before the tail can be missing: the tail is fixed by landmarks.
    for drop in itertools.combinations(range(_TAIL_FROM), REF_LEN - length):
        ds = set(drop)
        expect = [r - sum(1 for d in drop if d < r) for r in _EVAL_IDX if r not in ds]
        if expect == target:
            sols.append(drop)
            if len(sols) > 1:
                return None
    return sols[0] if sols else None


def _layout_from_code(data: bytes, end: int) -> tuple[int, tuple[int, ...]] | None:
    for length in range(REF_LEN, REF_LEN - _MAX_MISSING - 1, -1):
        start = end - length
        if max(data[start:end]) > _MAX_CODEWORD:
            continue
        entry = _table_entry(data, start)
        if entry is None:
            continue
        drop = _solve_missing(_evaluator_reads(data, entry[1]), length)
        return (start, drop) if drop is not None else None
    return None


def find_cd_block(data: bytes) -> CDBlock | None:
    """Return the CD block if exactly one candidate matches, else None."""
    data = bytes(data)
    ends = list(_ends(data))
    if len(ends) != 1:
        return None
    end = ends[0]
    cd = CDBlock(end=end)

    layout = _layout_from_code(data, end)
    if layout is not None:
        cd.start, drop = layout
        cd.source = "code"
        cd.missing = [REF_CD_NAMES[i] for i in drop]
        names = [n for i, n in enumerate(REF_CD_NAMES) if i not in drop]
        for i, name in enumerate(names):
            cd.addresses[name] = cd.start + i
        return cd

    start = end - REF_LEN
    if (start - 2 >= _SEARCH_START
            and data[start - 2:start] == _START_MARKER
            and max(data[start:end]) <= _MAX_CODEWORD):
        cd.start, cd.source = start, "marker"
    for i, name in enumerate(REF_CD_NAMES):
        if i >= _TAIL_FROM or cd.start is not None:
            cd.addresses[name] = start + i
        else:
            cd.ambiguous.append(name)
    return cd
