"""
tricoretool.sgo_container
=========================
Parser for the SGO ("SGML Object File") flash container used by VW/Audi
FlashDaten: header, IDENT record, and the block descriptor table.

Provenance: vendored from LamboTool's ``lambotool/sgo.py`` @ 7ad9aaa, whose
container parser is in turn vendored from ``meseventool/sgo.py`` (MIT), a port
of ``lsdlsd88/TCU-FRF-SGO-UNPACKER`` (MIT) verified against the original
``SGO Extract.exe`` (2013). All MIT; see THIRD_PARTY_NOTICES.md.

Container layout (all u32 little-endian unless noted)::

    0x00  "SGML Object File\\0"       (17 bytes)
    0x11  u32 compat (= 2)
    0x15  u32 checksum
    0x19  u32 indexIDENT
    0x1d  u32 indexBaudrate2000
    0x21  u32 indexKwp2000Rei
    0x25  u32 indexKwp2000Acp
    0x29  u32 indexKwp2000Sa2
    0x2d  u32 indexDataBlocks     -> [u32 count][u32 descriptor offsets...]
    IDENT: 260-byte XOR-FF file name; 5-byte XOR-FF version; u32
    Descriptor (0x19 bytes) at each offset:
      +0x00 3B id/start, +0x03 1B format, +0x04 3B size_after_decomp,
      +0x07 3B erase_start, +0x0a 3B erase_end, +0x0d 3B check_start,
      +0x10 3B check_end,   +0x13 2B checksum,  +0x15 u32 data_size
      then data_size bytes of payload.
    Three-byte addresses/sizes are big-endian.
"""

from __future__ import annotations

import struct
from pathlib import Path

HEADER_MAGIC = b"SGML Object File\x00"
HEADER_LEN = 0x31
IDENT_NAME_LEN = 260
IDENT_VERSION_LEN = 5
DESCRIPTOR_LEN = 0x19


def be24(b: bytes) -> int:
    """Decode a 3-byte big-endian integer."""
    return (b[0] << 16) | (b[1] << 8) | b[2]


def le24(b: bytes) -> int:
    """Decode a 3-byte little-endian integer."""
    return b[0] | (b[1] << 8) | (b[2] << 16)


def _xorff_str(b: bytes) -> str:
    """Decode a NUL-terminated XOR-0xFF obfuscated latin-1 string."""
    out = []
    for c in b:
        if c == 0:
            break
        out.append(c ^ 0xFF)
    return bytes(out).decode("latin1")


def _descriptor(raw: bytes) -> dict:
    """Decode one 0x19-byte block descriptor (without its payload)."""
    if len(raw) < DESCRIPTOR_LEN:
        raise ValueError("truncated block descriptor")
    return {
        "id_le": le24(raw[0:3]),
        "id_be": be24(raw[0:3]),
        "format": raw[3],
        "decomp_be": be24(raw[4:7]),
        "erase": (be24(raw[7:10]), be24(raw[10:13])),
        "check": (be24(raw[13:16]), be24(raw[16:19])),
        "cksum": raw[19:21].hex(),
        "dsize": struct.unpack_from("<I", raw, 0x15)[0],
    }


class SGO:
    """A parsed SGML Object File. Pass a ``path``, or raw ``data`` to parse in
    memory; call :meth:`parse` (or use :func:`parse_sgo`). Every block's payload
    is in ``blocks[i]["data"]`` and its descriptor offset in ``block_offsets``."""

    def __init__(self, path=None, data=None):
        self.path = Path(path) if path is not None else None
        self.data = self.path.read_bytes() if data is None else bytes(data)
        d = self.data
        if not d.startswith(HEADER_MAGIC):
            raise ValueError("not an SGML Object File")
        self.require(0, HEADER_LEN, "header")
        (
            self.compat,
            self.checksum,
            self.i_ident,
            self.i_baud,
            self.i_rei,
            self.i_acp,
            self.i_sa2,
            self.i_blocks,
        ) = struct.unpack_from("<8I", d, 0x11)
        if self.compat != 2:
            raise ValueError(f"unsupported SGO compatibility {self.compat}")
        self.name = ""
        self.version = ""
        self.blocks: list[dict] = []
        self.block_offsets: tuple[int, ...] = ()

    def require(self, offset: int, size: int, label: str) -> None:
        if offset < 0 or size < 0 or offset + size > len(self.data):
            raise ValueError(
                f"truncated {label}: need {size:#x} bytes at {offset:#x}, "
                f"file size is {len(self.data):#x}"
            )

    def parse(self) -> SGO:
        d = self.data
        self.require(self.i_ident, IDENT_NAME_LEN + IDENT_VERSION_LEN + 4, "IDENT")
        self.name = _xorff_str(d[self.i_ident:self.i_ident + IDENT_NAME_LEN])
        vpos = self.i_ident + IDENT_NAME_LEN
        self.version = _xorff_str(d[vpos:vpos + IDENT_VERSION_LEN])

        self.blocks = []
        self.require(self.i_blocks, 4, "block index count")
        nb = struct.unpack_from("<I", d, self.i_blocks)[0]
        self.require(self.i_blocks + 4, nb * 4, "block index")
        self.block_offsets = struct.unpack_from(f"<{nb}I", d, self.i_blocks + 4)
        for bo in self.block_offsets:
            self.require(bo, DESCRIPTOR_LEN, "block descriptor")
            blk = _descriptor(d[bo:bo + DESCRIPTOR_LEN])
            blk["raw"] = d[bo:bo + DESCRIPTOR_LEN]
            self.require(bo + DESCRIPTOR_LEN, blk["dsize"], "block payload")
            blk["data"] = d[bo + DESCRIPTOR_LEN:bo + DESCRIPTOR_LEN + blk["dsize"]]
            self.blocks.append(blk)
        return self


def parse_sgo(path=None, data=None) -> SGO:
    """Parse an SGO from a path or from raw bytes."""
    return SGO(path, data=data).parse()
