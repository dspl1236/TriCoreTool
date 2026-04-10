"""
SGO Unpacker — Extract raw PFLASH binaries from VW FlashDaten SGO containers.

Decodes Bosch BCB Type1 compression with automatic XOR key cracking.
Ported from prj/unpacksgo (AGPL-3.0) with headless operation for batch use.

SGO format structure:
  - Magic: "SGML Object File" (plaintext, 17 bytes)
  - Header fields at fixed offsets (LE uint32)
  - XOR 0xFF encoded metadata with [TAG] sections:
    [SOURCE], [CHECKSUM], [FORMAT], [START_ADDRESS], [END_ADDRESS]
  - Flash segments: each has address/erase/prog ranges + BCB-compressed blob
  - BCB Type1: XOR key + literal/RLE block compression + 24-bit additive checksum

Supported ECU types (via map configs):
  - MED17.x (gasoline TriCore) — key auto-cracked
  - EDC17.x (diesel TriCore) — key auto-cracked
  - EDC16 (MPC5xx) — rolling key algorithm
  - EDC15, MED9, Simos, GS19, etc.
"""

import binascii
import os
import re
import struct
from typing import NamedTuple


class SGOSection(NamedTuple):
    """A flash segment extracted from an SGO container."""
    index: int
    address: int          # Flash start address (relative to PFLASH base)
    length: int           # Expected decompressed length
    erase_start: int
    erase_end: int
    prog_start: int
    prog_end: int
    crypt_flag: int
    sgo_offset: int       # Offset in SGO file
    sgo_length: int       # Compressed blob length
    blob: bytes           # Raw compressed blob


class SGOInfo(NamedTuple):
    """Metadata parsed from an SGO file header."""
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
    bcb_key: str            # The XOR key used for decompression
    success: bool
    error: str


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _get_word32(img: bytes, pos: int) -> int:
    return struct.unpack("<I", img[pos:pos + 4])[0]


def _get_word24(img: bytes, pos: int) -> int:
    return struct.unpack(">I", b"\x00" + img[pos:pos + 3])[0]


def _xor_decode(data: bytes, key: bytes) -> bytearray:
    out = bytearray(len(data))
    klen = len(key)
    for i in range(len(data)):
        out[i] = data[i] ^ key[i % klen]
    return out


def _strip_bcb_head(data: bytes) -> bytes:
    try:
        idx = data.index(b"\x1A\x01")
    except ValueError:
        raise RuntimeError(
            "BCB header marker (0x1A01) not found — data may be "
            "corrupt or not BCB-compressed"
        )
    return data[idx + 2:]


def _bcb_checksum(data: bytes, expected: int) -> bool:
    s = 0
    for b in data:
        s = (s + b) & 0xFFFFFF
    return s == expected


def _delete_repeat(s: bytes) -> bytes:
    """Remove repeating pattern from key."""
    h = binascii.hexlify(s)
    i = (h + h).find(h, 1, -1)
    return binascii.unhexlify(h) if i == -1 else binascii.unhexlify(h[:i])


# ---------------------------------------------------------------------------
# BCB Type1 decompression
# ---------------------------------------------------------------------------

def _decode_bcb(data_xored: bytes, key: bytes, expected_len: int) -> bytes:
    """
    Decompress BCB Type1 data.

    Block format: 2-byte big-endian header
      bits[15:14] = flag:
        0 = literal (copy next 'length' bytes verbatim)
        1 = RLE (repeat next byte 'length' times)
        2 = back-reference (copy 'length' bytes from output[-offset],
            where offset is the next 2-byte big-endian value)
        3 = end marker + 3-byte (24-bit) additive checksum

    Flag 2 copies byte-by-byte, allowing overlapping references
    (e.g., offset=1 with length=100 repeats one byte 100 times,
    similar to LZ77 overlapping match behavior).
    """
    raw = _strip_bcb_head(data_xored)

    if len(key) > 0:
        raw = _xor_decode(raw, key)

    p = 0
    result = bytearray()

    while p < len(raw) - 1:
        header = struct.unpack(">H", raw[p:p + 2])[0]
        p += 2

        flag = header >> 14
        length = header & 0x3FFF

        if flag == 0:  # Literal block
            result += raw[p:p + length]
            p += length
        elif flag == 1:  # RLE block
            result += bytearray([raw[p]] * length)
            p += 1
        elif flag == 2:  # Back-reference (LZ77-style)
            back_offset = struct.unpack(">H", raw[p:p + 2])[0]
            p += 2
            src_start = len(result) - back_offset
            if src_start < 0:
                raise RuntimeError(
                    f"BCB back-reference underflow: offset={back_offset}, "
                    f"output_size={len(result)}"
                )
            # Byte-by-byte copy allows overlapping references
            for _ in range(length):
                result.append(result[src_start])
                src_start += 1
        elif flag == 3:  # End marker + checksum
            checksum = _get_word24(raw, p)
            if not _bcb_checksum(result, checksum):
                raise RuntimeError(
                    f"BCB checksum mismatch: expected 0x{checksum:06X}, "
                    f"got 0x{sum(result) & 0xFFFFFF:06X}"
                )
            break
        else:
            raise RuntimeError(
                f"Unknown BCB flag {flag} at position 0x{p:X}"
            )

    if len(result) != expected_len:
        raise RuntimeError(
            f"BCB length mismatch: expected {expected_len}, got {len(result)}"
        )

    return bytes(result)


# ---------------------------------------------------------------------------
# XOR key auto-cracking via frequency analysis
# ---------------------------------------------------------------------------

def _crack_bcb_key(bcb_data: bytes, xor_byte: int = 0,
                   confidence: float = 50.0, max_len: int = 32) -> bytes:
    """
    Auto-crack BCB XOR key using byte frequency analysis.

    The most frequent byte at each key position XOR'd with xor_byte
    gives the key byte. Works because BCB literal blocks have predictable
    byte distributions (lots of 0x00/0xFF in flash data).
    """
    data = _strip_bcb_head(bcb_data)

    for klen in reversed(range(4, max_len + 1)):
        # Build frequency table per key position
        freq = [{y: 0 for y in range(256)} for _ in range(klen)]
        for i in range(len(data)):
            freq[i % klen][data[i]] += 1

        key = bytearray(klen)
        avg_conf = 0.0

        for pos in range(klen):
            sorted_freq = sorted(freq[pos].items(), key=lambda x: x[1], reverse=True)
            if sorted_freq[0][1] > 0:
                avg_conf += 100 - sorted_freq[1][1] / sorted_freq[0][1] * 100
            key[pos] = sorted_freq[0][0] ^ xor_byte

        avg_conf /= klen

        if avg_conf >= confidence:
            return _delete_repeat(bytes(key))

    return b""


# ---------------------------------------------------------------------------
# SGO header parsing
# ---------------------------------------------------------------------------

def parse_sgo_header(img: bytes) -> SGOInfo:
    """Parse SGO file header and extract metadata."""
    if not img[:16] == b"SGML Object File":
        raise ValueError("Not an SGO file (missing SGML Object File magic)")

    if len(img) < 0x800:
        raise ValueError(f"SGO file too small ({len(img)} bytes, minimum 2048)")

    file_size = len(img)

    # Decode XOR 0xFF metadata region
    decoded = _xor_decode(img, b"\xFF")
    text = decoded[0x1E0:0x800].decode("latin-1", errors="replace")

    def _find_tag(tag: str) -> str:
        m = re.search(rf'\[{tag}\]\s*([\x20-\x7E]+)', text)
        return m.group(1).strip() if m else ""

    source = _find_tag("SOURCE")
    checksum = _find_tag("CHECKSUM")
    fmt = _find_tag("FORMAT")

    start_str = _find_tag("START_ADDRESS")
    end_str = _find_tag("END_ADDRESS")
    start_addr = int(start_str, 16) if start_str else 0
    end_addr = int(end_str, 16) if end_str else 0

    # Count sections
    sgolen = _get_word32(img, 0x2D)
    metastart = _get_word32(img, 0x29)
    metalen = _get_word32(img, metastart)
    blockstart = metastart + metalen + 4

    num_sections = 0
    pos = blockstart
    while pos < sgolen:
        num_sections += 1
        sgo_blob_len = _get_word32(img, pos + 0x15)
        pos += 0x19 + sgo_blob_len

    return SGOInfo(
        source=source,
        checksum=checksum,
        format=fmt,
        start_address=start_addr,
        end_address=end_addr,
        file_size=file_size,
        num_sections=num_sections,
    )


# ---------------------------------------------------------------------------
# Main extraction
# ---------------------------------------------------------------------------

def unpack_sgo(img: bytes, key_override: str | None = None,
               verbose: bool = False) -> SGOResult:
    """
    Extract raw PFLASH binary from an SGO container.

    Args:
        img: Raw SGO file bytes
        key_override: BCB XOR key (auto-cracked if None)
        verbose: Print progress to stdout

    Returns:
        SGOResult with the extracted binary and metadata
    """
    if not img[:16] == b"SGML Object File":
        return SGOResult(
            info=SGOInfo("", "", "", 0, 0, len(img), 0),
            sections=[], binary=b"", bcb_key="",
            success=False, error="Not an SGO file"
        )

    try:
        info = parse_sgo_header(img)
    except ValueError as e:
        return SGOResult(
            info=SGOInfo("", "", "", 0, 0, len(img), 0),
            sections=[], binary=b"", bcb_key="",
            success=False, error=str(e)
        )

    # Parse section table
    sgolen = _get_word32(img, 0x2D)
    metastart = _get_word32(img, 0x29)
    metalen = _get_word32(img, metastart)
    blockstart = metastart + metalen + 4

    sections: list[SGOSection] = []
    section_idx = 0
    pos = blockstart

    while pos < sgolen:
        section_idx += 1
        addr = _get_word24(img, pos)
        crypt = img[pos + 0x3]
        length = _get_word24(img, pos + 0x4)
        erase_s = _get_word24(img, pos + 0x7)
        erase_e = _get_word24(img, pos + 0xA)
        prog_s = _get_word24(img, pos + 0xD)
        prog_e = _get_word24(img, pos + 0x10)
        sgo_blob_len = _get_word32(img, pos + 0x15)

        blob_start = pos + 0x19
        blob_end = blob_start + sgo_blob_len
        blob = img[blob_start:blob_end]

        sections.append(SGOSection(
            index=section_idx, address=addr, length=length,
            erase_start=erase_s, erase_end=erase_e,
            prog_start=prog_s, prog_end=prog_e,
            crypt_flag=crypt, sgo_offset=pos,
            sgo_length=sgo_blob_len, blob=blob,
        ))
        pos = blob_end

    # Crack BCB key
    bcb_key = b""
    if key_override:
        bcb_key = key_override.encode("ISO-8859-1")
    else:
        # Try frequency analysis on each section (smallest first for speed)
        sorted_sections = sorted(sections, key=lambda s: s.sgo_length)
        for sec in sorted_sections:
            if verbose:
                print(f"  Cracking key via section {sec.index}...", end="", flush=True)
            candidate = _crack_bcb_key(_xor_decode(sec.blob, b"\xFF"))
            if len(candidate) > 0:
                try:
                    test_data = _xor_decode(sec.blob, b"\xFF")
                    _decode_bcb(test_data, candidate, sec.length)
                    bcb_key = candidate
                    if verbose:
                        print(f" OK → key: {bcb_key.decode('ISO-8859-1', errors='replace')}")
                    break
                except RuntimeError:
                    if verbose:
                        print(" fail")
            elif verbose:
                print(" fail")

    if len(bcb_key) == 0:
        return SGOResult(
            info=info, sections=sections, binary=b"",
            bcb_key="", success=False,
            error="Failed to crack BCB XOR key"
        )

    # Decompress all sections
    max_end = 0
    decoded_sections: dict[int, bytes] = {}

    for sec in sections:
        try:
            xored = _xor_decode(sec.blob, b"\xFF")
            decoded = _decode_bcb(xored, bcb_key, sec.length)
            decoded_sections[sec.index] = decoded
            end = sec.address + len(decoded)
            if end > max_end:
                max_end = end
            if verbose:
                print(f"  Section {sec.index}: 0x{sec.address:06X} "
                      f"({len(decoded):,}B) OK")
        except RuntimeError as e:
            return SGOResult(
                info=info, sections=sections, binary=b"",
                bcb_key=bcb_key.decode("ISO-8859-1", errors="replace"),
                success=False,
                error=f"Section {sec.index} decode failed: {e}"
            )

    # Assemble full PFLASH image
    flash = bytearray(b'\xFF' * max_end)
    for sec in sections:
        data = decoded_sections[sec.index]
        flash[sec.address:sec.address + len(data)] = data

    key_str = bcb_key.decode("ISO-8859-1", errors="replace")

    return SGOResult(
        info=info, sections=sections,
        binary=bytes(flash), bcb_key=key_str,
        success=True, error=""
    )


def is_sgo_file(data: bytes) -> bool:
    """Check if data starts with SGO magic."""
    return data[:16] == b"SGML Object File"


# ---------------------------------------------------------------------------
# CLI helper
# ---------------------------------------------------------------------------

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
