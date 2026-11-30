"""
tricoretool.bcb
===============
Reader / re-encoder for the Bosch **BCB Type1** container stored in SGO
``format 0x11`` blocks (MED9, MED17/EDC17, EDC15, ...). Each block is XOR-FF'd;
de-XOR'd it is an ASCII section header followed by a compressed payload::

    [SOURCE]
    R49H8H_2Ng.S19 22.01.2010 12:56:18
    [CHECKSUM]
    4177D5
    [FORMAT]
    BCB Type1 (C) R. Bosch GmbH 2000 K3/EMW3-Ws
    [START_ADDRESS]
    404000
    [END_ADDRESS]
    47FFFF
    <payload: 1A 01 + masked token stream, see tricoretool.bcb_type1>

Provenance: the subset of LamboTool's clean-room ``lambotool/bcb.py`` @ 7ad9aaa
(same author, MIT) that TriCoreTool needs — container parse, checksum-verified
decompress, and checksum-correct re-encode. See THIRD_PARTY_NOTICES.md. Nothing
here re-signs or bypasses a signature check.
"""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass, field

from .bcb_type1 import (
    KNOWN_MASKS,
    BcbError,
    BcbResult,
    decode_payload,
    encode_payload,
    mask_text,
)

SGO_BLOCK_FORMAT_BCB = 0x11

__all__ = [
    "BcbBlock", "BcbError", "BcbResult", "KNOWN_MASKS", "SGO_BLOCK_FORMAT_BCB",
    "decompress", "encode_bcb", "encode_payload", "looks_like_bcb", "mask_text",
    "parse_bcb", "sgo_block_cksum", "xorff",
]

_BCB_MAGIC = b"[SOURCE]"
_SECTION_RE = re.compile(r"^\[([A-Z_]+)\]$")
_CTRL_OK = frozenset((0x09, 0x0A, 0x0D))     # tab, LF, CR are allowed in the header
_XOR_FF_TABLE = bytes(b ^ 0xFF for b in range(256))


def xorff(b: bytes) -> bytes:
    """The XOR-0xFF obfuscation wrapping each SGO block."""
    return bytes(b).translate(_XOR_FF_TABLE)


def looks_like_bcb(data: bytes) -> tuple[bool, bool]:
    """Classify a raw block as BCB Type1 and say how it is wrapped.

    ``(True, True)`` — clear container (``[SOURCE]`` at the start, as in an
    ODX-F method-11 FLASHDATA); ``(True, False)`` — XOR-FF'd, as stored in an
    SGO block; ``(False, False)`` — not BCB Type1. The second value is exactly
    what to pass as :func:`parse_bcb`'s ``decoded=``.
    """
    head = data[:len(_BCB_MAGIC)]
    if head == _BCB_MAGIC:
        return True, True
    if xorff(head) == _BCB_MAGIC:
        return True, False
    return False, False


def _header_end(x: bytes, limit: int = 8192) -> int:
    """Offset of the first byte that is not printable ASCII / allowed whitespace
    — where the ASCII header ends and the binary payload begins."""
    for i in range(min(len(x), limit)):
        c = x[i]
        if c > 0x7E or (c < 0x20 and c not in _CTRL_OK):
            return i
    return min(len(x), limit)


@dataclass
class BcbBlock:
    source: str = ""
    checksum: str = ""
    format: str = ""
    start_address: int = 0
    end_address: int = 0
    payload: bytes = b""              # compressed binary (XOR-FF already removed)
    sections: dict[str, str] = field(default_factory=dict)
    header_raw: bytes = b""           # de-XOR'd ASCII header bytes (for re-encode)

    @property
    def region_size(self) -> int:
        return (self.end_address - self.start_address + 1) \
            if self.end_address > self.start_address else 0

    @property
    def is_bcb(self) -> bool:
        return self.format.upper().startswith("BCB")


def _hexint(s: str) -> int:
    s = (s or "").strip()
    try:
        return int(s, 16)
    except ValueError:
        return 0


def parse_bcb(block_data: bytes, decoded: bool = False) -> BcbBlock:
    """Parse one BCB block. ``block_data`` is the raw SGO block payload (still
    XOR-FF'd) unless ``decoded=True``. A non-BCB block still returns a
    :class:`BcbBlock` (``is_bcb`` False)."""
    x = block_data if decoded else xorff(block_data)
    he = _header_end(x)
    text = x[:he].decode("latin-1", "replace")
    sections: dict[str, str] = {}
    cur: str | None = None
    for line in text.splitlines():
        m = _SECTION_RE.match(line.strip())
        if m:
            cur = m.group(1)
            sections.setdefault(cur, "")
        elif cur is not None and not sections[cur] and line.strip():
            sections[cur] = line.strip()      # first value line of the section
    return BcbBlock(
        source=sections.get("SOURCE", ""),
        checksum=sections.get("CHECKSUM", ""),
        format=sections.get("FORMAT", ""),
        start_address=_hexint(sections.get("START_ADDRESS", "")),
        end_address=_hexint(sections.get("END_ADDRESS", "")),
        payload=x[he:],
        sections=sections,
        header_raw=x[:he],
    )


def _patch_checksum(header: bytes, cksum: int) -> bytes:
    """The ASCII header with ``[CHECKSUM]`` set to ``cksum``, every other byte
    unchanged. Keeps the field's original width (MED9: 6 hex digits; the ODX-F
    generator: minimal width), widening only if needed."""
    m = re.search(rb"(\[CHECKSUM\]\r?\n)([0-9A-Fa-f]+)", header)
    if not m:
        return header
    hexval = f"{cksum:X}"
    if len(hexval) < len(m.group(2)):
        hexval = hexval.rjust(len(m.group(2)), "0")
    return header[:m.start(2)] + hexval.encode("ascii") + header[m.end(2):]


def sgo_block_cksum(data: bytes) -> int:
    """The SGO descriptor's 2-byte block check for decoded ``data``: the low 16
    bits of the standard (zlib) CRC-32."""
    return zlib.crc32(data) & 0xFFFF


def encode_bcb(blk: BcbBlock, data: bytes, mask: bytes, *, wrap: bool = True) -> bytes:
    """Rebuild a BCB Type1 block from edited plain flash ``data``: the original
    header byte-for-byte except ``[CHECKSUM]`` (set to ``sum(data) & 0xFFFFFF``),
    plus ``data`` re-compressed under ``mask``. ``wrap=True`` re-applies the
    XOR-FF wrapper (SGO block); ``wrap=False`` gives the clear ODX-F form."""
    if not blk.header_raw:
        raise BcbError("block has no stored header to rebuild from (parse it first)")
    cksum = sum(data) & 0xFFFFFF
    body = _patch_checksum(blk.header_raw, cksum) + encode_payload(data, mask)
    return xorff(body) if wrap else body


def decompress(blk: BcbBlock, *, mask: bytes | None = None,
               extra_masks: tuple[bytes, ...] = (),
               verify_header: bool = True) -> BcbResult:
    """Decompress a parsed BCB block to plain flash bytes.

    With ``verify_header`` the container's ``[CHECKSUM]`` and region span are
    checked too (and help pick the mask). The stream's own trailer checksum is
    always verified.
    """
    if not blk.is_bcb:
        raise BcbError(f"not a BCB Type1 block (format {blk.format!r})")
    checksum: int | None = None
    span: int | None = None
    if verify_header:
        if blk.checksum:
            try:
                checksum = int(blk.checksum, 16)
            except ValueError:
                checksum = None
        span = blk.region_size or None
    return decode_payload(blk.payload, checksum=checksum, span=span,
                          mask=mask, extra_masks=extra_masks)
