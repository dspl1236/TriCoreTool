"""CD block layout from the engine code, on synthetic images.

Each image holds a CD block, a sorted calibration pointer table with an entry
for the block start, and a codeword evaluator: ``ld.a a15,[a9]<entry*4>``
followed by one ``ld.bu d15,[a15]k`` per read and ``ret``.
"""

import struct

from tricoretool.cd_block import (
    _EVAL_ORDER,
    REF_CD_NAMES,
    find_cd_block,
)

CD_START = 0x050000
TABLE = 0x090000
CODE = 0x0A0000


def _bol(op, a, b, off):
    return struct.pack("<I", op | (a << 8) | (b << 12) | ((off & 0x3F) << 16)
                       | (((off >> 10) & 0x3F) << 22) | (((off >> 6) & 0xF) << 28))


def _image(missing=(), order=_EVAL_ORDER, with_code=True, marker=False):
    names = [n for n in REF_CD_NAMES if n not in missing]
    block = bytearray(b"\x01" * len(names))
    block[names.index("CDLBK")] = 7
    block[names.index("CDLLR")] = 3
    block[names.index("CDNWS")] = 2
    data = bytearray(0x100000)
    if marker:
        data[CD_START - 2:CD_START] = b"\x1a\x1a"
    data[CD_START:CD_START + len(block)] = block
    end = CD_START + len(block)
    data[end:end + 6] = b"\x0b\x01\x01\x00\x00\x01"           # CWADRES, CWAGR..CWALE
    if not with_code:
        return data, end
    ptrs = [0x80040000, 0x80040100, 0x80000000 + CD_START, 0x80000000 + end + 0x40]
    for i, p in enumerate(ptrs):
        struct.pack_into("<I", data, TABLE + 4 * i, p)
    code = bytearray(_bol(0x99, 15, 9, 4 * 2))                 # ld.a a15,[a9]8
    for n in order:
        if n in names:
            code += _bol(0x39, 15, 15, names.index(n))          # ld.bu d15,[a15]k
    code += b"\x00\x90"                                         # ret
    data[CODE:CODE + len(code)] = code
    return data, end


class TestLayoutFromCode:

    def test_full_layout(self):
        data, end = _image()
        cd = find_cd_block(data)
        assert cd.source == "code" and cd.start == CD_START and cd.missing == []
        assert cd.addresses["CDKAT"] == CD_START + 40
        assert cd.end == end

    def test_two_missing(self):
        data, end = _image(missing=("CDDCV", "CDKATF"))
        cd = find_cd_block(data)
        assert cd.source == "code"
        assert cd.start == end - 75
        assert cd.missing == ["CDDCV", "CDKATF"]
        assert cd.addresses["CDKAT"] == cd.start + 39
        assert cd.addresses["CDDMTL"] == cd.start + 12
        assert cd.address("CDKATF") is None
        assert cd.addresses["CDLBK"] == end - 28

    def test_one_missing(self):
        data, _ = _image(missing=("CDKATF",))
        cd = find_cd_block(data)
        assert cd.missing == ["CDKATF"] and cd.addresses["CDKAT"] == cd.start + 40
        assert cd.addresses["CDKATSP"] == cd.start + 41

    def test_unknown_read_order_falls_back_to_tail(self):
        order = list(_EVAL_ORDER)
        order[0], order[1] = order[1], order[0]
        data, end = _image(missing=("CDKATF",), order=order)
        cd = find_cd_block(data)
        assert cd.source == "tail" and cd.start is None
        assert "CDKAT" in cd.ambiguous
        assert cd.addresses["CDTANKL"] == end - 5

    def test_no_code_marker_fallback(self):
        data, end = _image(with_code=False, marker=True)
        cd = find_cd_block(data)
        assert cd.source == "marker" and cd.start == end - 77
        assert cd.addresses["CDKAT"] == CD_START + 40

    def test_no_code_no_marker_tail_only(self):
        data, end = _image(missing=("CDKATF",), with_code=False)
        cd = find_cd_block(data)
        assert cd.source == "tail" and cd.start is None
        assert cd.address("CDKAT") is None
        assert cd.addresses["CDTES"] == end - 4
