"""
SGO Unpacker — extract raw PFLASH binaries from VW FlashDaten SGO containers.

Built on clean-room / MIT components (see THIRD_PARTY_NOTICES.md):

  * :mod:`tricoretool.sgo_container` — SGO container parser (header, IDENT,
    block descriptor table); MIT lineage LamboTool → MESevenTool → lsdlsd88.
  * :mod:`tricoretool.bcb` / :mod:`tricoretool.bcb_type1` — Bosch BCB Type1
    block decode (run-length tokens under a short repeating XOR text mask,
    24-bit byte-sum checksum), worked out clean-room for LamboTool.

The public API (``SGOSection``, ``SGOInfo``, ``SGOResult``, ``parse_sgo_header``,
``unpack_sgo``, ``is_sgo_file``, ``extract_sgo_to_file``) is unchanged from
earlier TriCoreTool releases. This module previously contained a port of
prj/unpacksgo (AGPL-3.0); none of that code remains.

SGO structure, briefly: an "SGML Object File" header, an XOR-FF IDENT record,
and a table of flash blocks. Each block is XOR-FF'd; de-XOR'd it is a BCB Type1
container — an ASCII ``[SOURCE]``/``[CHECKSUM]``/``[FORMAT]``/
``[START_ADDRESS]``/``[END_ADDRESS]`` header, then the ``1A 01`` payload.
"""

from __future__ import annotations

import os
from typing import NamedTuple

from .bcb import BcbError, decompress, parse_bcb
from .bcb_type1 import mask_text
from .sgo_container import parse_sgo

SGO_MAGIC = b"SGML Object File"
_MIN_SGO_SIZE = 0x800


class SGOSection(NamedTuple):
    """A flash segment extracted from an SGO container."""
    index: int            # 1-based, in block-table order
    address: int          # Flash start address (relative to PFLASH base)
    length: int           # Expected decompressed length
    erase_start: int
    erase_end: int
    prog_start: int       # descriptor check range start
    prog_end: int         # descriptor check range end
    crypt_flag: int       # descriptor format byte (0x11 = BCB Type1)
    sgo_offset: int       # Offset of the block descriptor in the SGO file
    sgo_length: int       # Compressed blob length
    blob: bytes           # Raw compressed blob (still XOR-FF'd)


class SGOInfo(NamedTuple):
    """Metadata from an SGO file (the first block's BCB header)."""
    source: str
    checksum: str
    format: str
    start_address: int
    end_address: int
    file_size: int
    num_sections: int


class SGOResult(NamedTuple):
    """Result of SGO extraction."""
    info: SGOInfo
    sections: list[SGOSection]
    binary: bytes           # Full PFLASH image (0xFF-padded)
    bcb_key: str            # The XOR mask(s) used for decompression
    success: bool
    error: str


def _empty_info(size: int) -> SGOInfo:
    return SGOInfo("", "", "", 0, 0, size, 0)


def _fail(info: SGOInfo, error: str, sections=(), key: str = "") -> SGOResult:
    return SGOResult(info=info, sections=list(sections), binary=b"",
                     bcb_key=key, success=False, error=error)


def _sections(img: bytes) -> list[SGOSection]:
    sgo = parse_sgo(data=img)
    out = []
    for i, (blk, off) in enumerate(zip(sgo.blocks, sgo.block_offsets), start=1):
        out.append(SGOSection(
            index=i, address=blk["id_be"], length=blk["decomp_be"],
            erase_start=blk["erase"][0], erase_end=blk["erase"][1],
            prog_start=blk["check"][0], prog_end=blk["check"][1],
            crypt_flag=blk["format"], sgo_offset=off,
            sgo_length=blk["dsize"], blob=blk["data"],
        ))
    return out


def parse_sgo_header(img: bytes) -> SGOInfo:
    """Parse an SGO's block table and the first block's BCB header."""
    if img[:16] != SGO_MAGIC:
        raise ValueError("Not an SGO file (missing SGML Object File magic)")
    if len(img) < _MIN_SGO_SIZE:
        raise ValueError(f"SGO file too small ({len(img)} bytes, minimum 2048)")
    sections = _sections(img)
    first = parse_bcb(sections[0].blob) if sections else None
    return SGOInfo(
        source=first.source if first else "",
        checksum=first.checksum if first else "",
        format=first.format if first else "",
        start_address=first.start_address if first else 0,
        end_address=first.end_address if first else 0,
        file_size=len(img),
        num_sections=len(sections),
    )


def _decode_section(sec: SGOSection, mask: bytes | None, extra: tuple):
    """Decode one block; returns a BcbResult or raises BcbError."""
    blk = parse_bcb(sec.blob)
    try:
        res = decompress(blk, mask=mask, extra_masks=extra)
    except BcbError:
        # Some files' ASCII header disagrees with the stream (e.g. a stale
        # [CHECKSUM]); the stream trailer checksum + descriptor length below
        # still have to hold.
        res = decompress(blk, mask=mask, extra_masks=extra, verify_header=False)
    if len(res.data) != sec.length:
        raise BcbError(f"BCB length mismatch: expected {sec.length}, got {len(res.data)}")
    return res


def unpack_sgo(img: bytes, key_override: str | None = None,
               verbose: bool = False) -> SGOResult:
    """
    Extract the raw PFLASH binary from an SGO container.

    Args:
        img: Raw SGO file bytes
        key_override: BCB XOR mask to use (found automatically if None)
        verbose: Print progress to stdout

    Returns:
        SGOResult with the extracted binary and metadata
    """
    if img[:16] != SGO_MAGIC:
        return _fail(_empty_info(len(img)), "Not an SGO file")
    try:
        info = parse_sgo_header(img)
        sections = _sections(img)
    except ValueError as e:
        return _fail(_empty_info(len(img)), str(e))

    forced = key_override.encode("ISO-8859-1") if key_override else None

    # Decode smallest-first so masks found on small blocks are tried early on
    # large ones; retry failures with every mask that worked elsewhere.
    decoded: dict[int, bytes] = {}
    masks: list[bytes] = []
    errors: dict[int, str] = {}
    for sec in sorted(sections, key=lambda s: s.sgo_length):
        try:
            res = _decode_section(sec, forced, tuple(masks))
        except BcbError as e:
            errors[sec.index] = str(e)
            if verbose:
                print(f"  Section {sec.index}: fail ({e})")
            continue
        decoded[sec.index] = res.data
        if res.mask not in masks:
            masks.append(res.mask)
        if verbose:
            print(f"  Section {sec.index}: 0x{sec.address:06X} "
                  f"({len(res.data):,}B) OK, mask {mask_text(res.mask)}")
    if errors and masks and forced is None:
        for idx in list(errors):
            sec = sections[idx - 1]
            try:
                decoded[idx] = _decode_section(sec, None, tuple(masks)).data
                del errors[idx]
            except BcbError as e:
                errors[idx] = str(e)

    key_str = ",".join(m.decode("ISO-8859-1") for m in masks)
    if not decoded:
        return _fail(info, "Failed to find the BCB XOR mask", sections)
    if errors:
        idx = min(errors)
        return _fail(info, f"Section {idx} decode failed: {errors[idx]}",
                     sections, key_str)

    # Assemble the full PFLASH image (0xFF in the gaps)
    max_end = max(s.address + len(decoded[s.index]) for s in sections)
    flash = bytearray(b"\xFF" * max_end)
    for sec in sections:
        data = decoded[sec.index]
        flash[sec.address:sec.address + len(data)] = data

    return SGOResult(info=info, sections=sections, binary=bytes(flash),
                     bcb_key=key_str, success=True, error="")


def is_sgo_file(data: bytes) -> bool:
    """Check if data starts with SGO magic."""
    return data[:16] == SGO_MAGIC


def extract_sgo_to_file(sgo_path: str, output_path: str | None = None,
                        verbose: bool = True) -> str | None:
    """
    Extract an SGO file to a raw BIN file.

    Returns the output path on success, None on failure.
    """
    with open(sgo_path, "rb") as f:
        img = f.read()

    if verbose:
        print(f"Loading: {os.path.basename(sgo_path)} ({len(img):,} bytes)")

    result = unpack_sgo(img, verbose=verbose)

    if not result.success:
        if verbose:
            print(f"  ERROR: {result.error}")
        return None

    if output_path is None:
        base = os.path.splitext(sgo_path)[0]
        output_path = base + ".sgo.bin"

    with open(output_path, "wb") as f:
        f.write(result.binary)

    if verbose:
        print(f"  Output: {os.path.basename(output_path)} "
              f"({len(result.binary):,} bytes, key={result.bcb_key})")

    return output_path
