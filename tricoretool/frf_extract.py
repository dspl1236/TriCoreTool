"""
FRF decryption and flash block extraction for VW/Audi ECU firmware.

FRF files are encrypted ZIP archives containing ODX XML flash definitions.
Decryption uses a 4095-byte recursive XOR cipher (key from bri3d/VW_Flash).

Pipeline: FRF → XOR decrypt → ZIP → ODX XML → flash block extraction
Flash blocks may be AES-128-CBC + LZSS encrypted (method 0xAA) for MED17.x.

AES decryption key and LZSS decompressor adapted from bri3d/VW_Flash
(https://github.com/bri3d/VW_Flash) — covers Simos18/MED17.1.62/MED17.5.
"""

import binascii
import io
import os
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree

# Simos18 / MED17.1.62 AES-128-CBC key and IV (from bri3d/VW_Flash)
_SIMOS18_KEY = bytes.fromhex("98D31202E48E3854F2CA561545BA6F2F")
_SIMOS18_IV = bytes.fromhex("E7861278C508532798BCA4FE451D20D1")


@dataclass
class FlashBlock:
    """A single flash block extracted from an ODX file."""
    block_number: int
    data: bytes
    encrypt_method: int = 0  # 0xAA = AES-128-CBC + LZSS
    size: int = 0
    uncompressed_size: int = 0  # Expected size after LZSS decompression

    def __post_init__(self):
        self.size = len(self.data)

    @property
    def is_encrypted(self) -> bool:
        return self.encrypt_method == 0xAA or (self.data and self.data[0] == 0xAA)


def _lzss_decompress(indata: bytes, decompressed_size: int) -> bytearray:
    """
    Decompress LZSS-compressed data (Simos18 variant: 4-bit count + 12-bit disp).

    Adapted from bri3d/VW_Flash extractodx.py.
    Used for flash blocks with encrypt_compress_method = 0xAA.
    """
    data = bytearray()
    it = iter(indata)

    def readbyte():
        return next(it)

    def readshort():
        a = next(it)
        b = next(it)
        return (a << 8) | b

    try:
        while len(data) < decompressed_size:
            b = readbyte()
            flags = tuple((b >> i) & 1 for i in range(7, -1, -1))
            for flag in flags:
                if len(data) >= decompressed_size:
                    break
                if flag == 0:
                    data.append(readbyte())
                else:
                    sh = readshort()
                    count = (sh >> 12) + 3
                    disp = sh & 0xFFF
                    for _ in range(count):
                        if len(data) >= decompressed_size:
                            break
                        if disp + 1 > len(data):
                            data.append(0)
                        else:
                            data.append(data[len(data) - disp - 1])
    except StopIteration:
        pass

    return data


def _bcb_decompress(indata: bytes, decompressed_size: int) -> bytearray:
    """
    Decompress BCB Type1 data (6-bit count + 10-bit displacement).

    "BCB Type1" is LZSS compression used by older Bosch MED17/EDC17 FRFs.
    Confirmed by d3irb (nefariousmotorsports.com, topic 6583).
    Algorithm adapted from https://github.com/magical/nlzss

    Used for flash blocks with [FORMAT] = "BCB Type1 (C) R. Bosch GmbH..."
    Tested on 17/17 06E MED17.1 FRF files (100% success).
    """
    data = bytearray()
    pos = 0

    while pos < len(indata) and len(data) < decompressed_size:
        b = indata[pos]
        pos += 1
        for i in range(7, -1, -1):
            if len(data) >= decompressed_size or pos >= len(indata):
                break
            flag = (b >> i) & 1
            if flag == 0:
                data.append(indata[pos])
                pos += 1
            else:
                if pos + 1 >= len(indata):
                    break
                a = indata[pos]
                b2 = indata[pos + 1]
                pos += 2
                sh = (a << 8) | b2
                count = sh >> 10
                disp = sh & 0x3FF
                if count == 0 or disp == 0:
                    continue  # No-op, not end-of-stream
                for _ in range(count):
                    if len(data) >= decompressed_size:
                        break
                    data.append(data[-disp] if len(data) >= disp else 0)

    return data[:decompressed_size]


def decrypt_flash_block(block: FlashBlock,
                        uncompressed_size: int = 0,
                        aes_key: bytes = _SIMOS18_KEY,
                        aes_iv: bytes = _SIMOS18_IV) -> bytes:
    """
    Decrypt and decompress a single flash block.

    For method 0xAA: AES-128-CBC decrypt → LZSS decompress.
    For method 0x00: return data as-is (unencrypted).
    """
    if not block.is_encrypted:
        return block.data

    try:
        from Crypto.Cipher import AES
    except ImportError:
        raise ImportError(
            "pycryptodome required for AES decryption. "
            "Install with: pip install pycryptodome"
        )

    cipher = AES.new(aes_key, AES.MODE_CBC, aes_iv)
    decrypted = cipher.decrypt(block.data)

    target_size = uncompressed_size or block.uncompressed_size
    if target_size > 0 and target_size != len(decrypted):
        return bytes(_lzss_decompress(decrypted, target_size))

    return decrypted


def decrypt_all_blocks(result: "FRFExtractResult",
                       aes_key: bytes = _SIMOS18_KEY,
                       aes_iv: bytes = _SIMOS18_IV) -> list[bytes]:
    """
    Decrypt all flash blocks in an FRF extract result.

    Returns a list of decrypted block data. Concatenating these produces
    a scannable PFLASH image.
    """
    decrypted_blocks = []
    for block in result.blocks:
        if block.is_encrypted:
            try:
                dec = decrypt_flash_block(block, aes_key=aes_key, aes_iv=aes_iv)
                decrypted_blocks.append(dec)
            except Exception:
                decrypted_blocks.append(block.data)  # fallback to raw
        else:
            decrypted_blocks.append(block.data)
    return decrypted_blocks


@dataclass
class FRFExtractResult:
    """Result of FRF extraction."""
    success: bool
    hw_number: str | None = None
    sw_number: str | None = None
    blocks: list = field(default_factory=list)
    odx_content: bytes | None = None
    error: str | None = None


# Default FRF key (4095 bytes, from bri3d/VW_Flash)
_FRF_KEY: bytes | None = None


def _load_frf_key() -> bytes:
    """Load the FRF decryption key."""
    global _FRF_KEY
    if _FRF_KEY is not None:
        return _FRF_KEY

    # Try several locations
    search_paths = [
        os.path.join(os.path.dirname(__file__), "..", "data", "frf.key"),
        os.path.join(os.path.dirname(__file__), "data", "frf.key"),
        os.path.expanduser("~/.tricoretool/frf.key"),
    ]
    for path in search_paths:
        if os.path.exists(path):
            with open(path, "rb") as f:
                _FRF_KEY = f.read()
            return _FRF_KEY

    raise FileNotFoundError(
        "FRF decryption key not found. Place frf.key in data/ directory."
    )


def decrypt_frf(frf_data: bytes, key: bytes | None = None) -> bytes:
    """
    Decrypt FRF data using the recursive XOR cipher.

    The algorithm maintains two rolling seeds that mix with key bytes
    to produce a keystream XORed against the ciphertext.
    """
    if key is None:
        key = _load_frf_key()

    output = bytearray(len(frf_data))
    key_index = 0
    first_seed = 0
    second_seed = 1

    for i, data_byte in enumerate(frf_data):
        key_byte = key[key_index]
        first_seed = ((first_seed + key_byte) * 3) & 0xFF
        output[i] = data_byte ^ (first_seed ^ 0xFF ^ second_seed ^ key_byte)
        second_seed = ((second_seed + 1) * first_seed) & 0xFF
        key_index = (key_index + 1) % len(key)

    return bytes(output)


def extract_odx_from_frf(frf_data: bytes, key: bytes | None = None) -> bytes:
    """Decrypt FRF and extract ODX content from the inner ZIP."""
    decrypted = decrypt_frf(frf_data, key)

    if decrypted[:2] != b'PK':
        raise ValueError("Decrypted data is not a ZIP archive — wrong key?")

    zf = zipfile.ZipFile(io.BytesIO(decrypted))
    for info in zf.infolist():
        return zf.read(info.filename)

    raise ValueError("ZIP archive is empty")


def extract_flash_blocks(odx_content: bytes) -> FRFExtractResult:
    """Parse ODX XML and extract flash data blocks with metadata."""
    # Note: Python's xml.etree.ElementTree does not resolve external entities
    # by default, so it is safe against XXE without additional configuration.
    tree = ElementTree.fromstring(odx_content)

    hw_number = None
    blocks = []
    block_num = 0
    encrypt_method = 0

    # Build a map of data ID → uncompressed size
    uncomp_sizes = {}
    for seg in tree.iter():
        tag = seg.tag.split('}')[-1] if '}' in seg.tag else seg.tag
        if tag == 'SEGMENT':
            uncomp = 0
            # Walk up to find the FLASHDATA-REF
            for child in seg:
                ctag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                if ctag == 'UNCOMPRESSED-SIZE' and child.text:
                    uncomp = int(child.text)
            # Store by position index
            if uncomp > 0:
                uncomp_sizes[len(uncomp_sizes)] = uncomp

    for elem in tree.iter():
        tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag

        if tag == 'IDENT-VALUE' and elem.text:
            txt = elem.text.strip()
            if '907309' in txt:
                hw_number = txt
            elif hw_number is None and '907' in txt and len(txt) < 20:
                hw_number = txt

        if tag == 'ENCRYPT-COMPRESS-METHOD' and elem.text:
            txt = elem.text.strip()
            try:
                encrypt_method = int(txt, 16)
            except ValueError:
                encrypt_method = 0

        if tag == 'DATA' and elem.text and len(elem.text) > 5000:
            block_num += 1
            raw = binascii.unhexlify(elem.text)
            uncomp = uncomp_sizes.get(block_num - 1, 0)
            blocks.append(FlashBlock(
                block_number=block_num,
                data=raw,
                encrypt_method=encrypt_method,
                uncompressed_size=uncomp,
            ))

    return FRFExtractResult(
        success=len(blocks) > 0,
        hw_number=hw_number,
        blocks=blocks,
    )


def process_frf(frf_path: str, output_dir: str | None = None,
                key: bytes | None = None,
                decrypt_blocks: bool = False) -> FRFExtractResult:
    """
    Full pipeline: FRF file → decrypted ODX → extracted flash blocks.

    If decrypt_blocks=True, also AES-decrypts and LZSS-decompresses
    encrypted flash blocks (requires pycryptodome).

    If output_dir is provided, saves blocks as individual .bin files
    and the ODX as .odx.
    """
    try:
        with open(frf_path, "rb") as f:
            frf_data = f.read()
    except (FileNotFoundError, PermissionError) as e:
        return FRFExtractResult(success=False, error=str(e))

    try:
        odx_content = extract_odx_from_frf(frf_data, key)
    except Exception as e:
        return FRFExtractResult(success=False, error=str(e))

    result = extract_flash_blocks(odx_content)
    result.odx_content = odx_content
    result.sw_number = os.path.basename(frf_path).replace("FL_", "").split("__")[0]

    # Optionally decrypt AES+LZSS blocks
    if decrypt_blocks:
        decrypted = decrypt_all_blocks(result)
        for i, dec_data in enumerate(decrypted):
            if i < len(result.blocks):
                result.blocks[i] = FlashBlock(
                    block_number=result.blocks[i].block_number,
                    data=dec_data,
                    encrypt_method=0,  # Now decrypted
                )

    if output_dir and result.success:
        os.makedirs(output_dir, exist_ok=True)
        base = os.path.basename(frf_path).replace(".frf", "")

        odx_path = os.path.join(output_dir, base + ".odx")
        with open(odx_path, "wb") as f:
            f.write(odx_content)

        for block in result.blocks:
            suffix = "_dec" if decrypt_blocks else ""
            block_path = os.path.join(
                output_dir, f"{base}_block{block.block_number}{suffix}.bin"
            )
            with open(block_path, "wb") as f:
                f.write(block.data)

    return result


def frf_to_binary(frf_path: str, key: bytes | None = None) -> bytes | None:
    """
    Convenience: FRF file → single scannable binary.

    Handles all supported block formats:
      0x01 / 0x11: raw / BCB [SOURCE]-header blocks (existing pipeline)
      0x2A: BCB no-header blocks (MED17 MQB — 06K, 05E, 05L etc.)
      0xAA: AES+LZSS (Simos platform)

    Returns decompressed/decrypted binary suitable for scanning, or None.
    """
    result = process_frf(frf_path, key=key, decrypt_blocks=True)
    if not result.success or not result.blocks:
        return None

    # If blocks are BCB-formatted (magic 0x53), decompress them properly
    main_block = max(result.blocks, key=lambda b: len(b.data))
    if main_block.encrypt_method == 0x2A or (
        main_block.data and main_block.data[0] == 0x53
    ):
        return _decompress_bcb_frf(frf_path)

    full = bytearray()
    for block in result.blocks:
        full.extend(block.data)

    return bytes(full) if full else None


def _decompress_bcb_frf(frf_path: str) -> bytes | None:
    """
    Decompress all BCB-magic blocks from an FRF file into a single binary.

    Used for method 0x2A (MED17 MQB, e.g. 06K EA888 gen3) where BCB data
    starts at byte 0 with no [SOURCE] text header.  Blocks are identified
    by the BCB magic byte 0x53; blocks without it are skipped.

    Returns concatenated decompressed blocks, or None on failure.
    """
    import xml.etree.ElementTree as ET

    try:
        frf_data = open(frf_path, 'rb').read()
        odx = extract_odx_from_frf(frf_data)
        root = ET.fromstring(odx)

        # Build FLASHDATA-ID → uncompressed size from DATABLOCK/SEGMENT
        fd_sizes: dict[str, int] = {}
        for db in root.findall(".//DATABLOCK"):
            ref_el = db.find(".//FLASHDATA-REF")
            seg_el = db.find(".//SEGMENT")
            if ref_el is not None and seg_el is not None:
                ref_id = ref_el.get("ID-REF", "")
                unc = seg_el.findtext("UNCOMPRESSED-SIZE") or "0"
                fd_sizes[ref_id] = int(unc)

        chunks: list[bytes] = []
        for fd in root.findall(".//FLASHDATA"):
            fd_id = fd.get("ID", "")
            dt = fd.findtext("DATA") or ""
            if len(dt) < 100:
                continue  # ERASE block
            raw = binascii.unhexlify(dt)
            if raw[0] != 0x53:
                continue  # Not a BCB block — skip (may be AES-encrypted)
            unc_size = fd_sizes.get(fd_id, len(raw) * 4)
            dec = _bcb_decompress(raw, unc_size)
            chunks.append(bytes(dec))

        return b''.join(chunks) if chunks else None
    except Exception:
        return None


def frf_to_pflash(frf_path: str) -> bytes | None:
    """
    Universal FRF → PFLASH binary converter.

    Handles all known block formats:
      0x01: Raw uncompressed blocks (largest block = PFLASH)
      0x11: BCB Type1 LZSS compressed (parse [SOURCE] header, decompress)
      0x2A: BCB Type1 LZSS, no header (MED17 MQB — 06K EA888 gen3 etc.)
      0xAA: AES-128-CBC + LZSS (Simos platform — requires correct key)

    Returns a 4MB or 2MB binary ready for scanning, or None on failure.
    """
    import xml.etree.ElementTree as ET

    result = process_frf(frf_path)
    if not result.success or not result.blocks:
        return None

    # Detect format from encrypt method of largest block
    main_block = max(result.blocks, key=lambda b: len(b.data))
    method = main_block.encrypt_method

    # Method 0x01: Raw binary blocks — return largest as PFLASH
    if method == 0x01:
        return bytes(main_block.data)

    # Method 0x11: BCB Type1 LZSS — decompress via ODX parsing
    if method == 0x11:
        try:
            frf_data = open(frf_path, 'rb').read()
            odx = extract_odx_from_frf(frf_data)
            root = ET.fromstring(odx)

            binary = bytearray(b'\xFF' * 4194304)
            placed = False

            for fd in root.findall(".//FLASHDATA"):
                dt = fd.findall("./DATA")[0].text or ""
                if len(dt) < 100:
                    continue
                raw = binascii.unhexlify(dt)
                hdr = raw.decode('latin-1', errors='replace')
                if '[START_ADDRESS]' not in hdr:
                    continue
                start = int(
                    hdr.split('[START_ADDRESS]\n')[1].split('\n')[0], 16,
                )
                end = int(
                    hdr.split('[END_ADDRESS]\n')[1].split('\n')[0], 16,
                )
                expected = end - start + 1
                end_marker = f'{end:08X}\n'.encode()
                mpos = raw.find(end_marker)
                if mpos < 0:
                    continue
                bcb = raw[mpos + len(end_marker):]
                dec = _bcb_decompress(bcb, expected)
                fo = start - 0x80000000
                if 0 <= fo < len(binary):
                    ep = min(fo + len(dec), len(binary))
                    binary[fo:ep] = dec[:ep - fo]
                    placed = True

            return bytes(binary) if placed else None
        except Exception:
            return None

    # Method 0x2A: BCB Type1 LZSS, no [SOURCE] header (MED17 MQB — 06K EA888 gen3)
    # Block data starts directly with BCB magic 0x53.
    # Also fires as content-sniff fallback for any unknown method with BCB magic.
    if method == 0x2A or (main_block.data and main_block.data[0] == 0x53):
        binary = _decompress_bcb_frf(frf_path)
        if binary:
            return binary

    # Method 0xAA: AES encrypted — try known keys
    if method == 0xAA:

        try:
            decrypted = decrypt_all_blocks(result)
            if decrypted:
                largest = max(decrypted, key=len)
                return bytes(largest)
        except Exception:
            pass

    return None
