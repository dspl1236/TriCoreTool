"""
FRF decryption and flash block extraction for VW/Audi ECU firmware.

FRF files are encrypted ZIP archives containing ODX XML flash definitions.
Decryption uses a 4095-byte recursive XOR cipher (key from bri3d/VW_Flash).

Pipeline: FRF → XOR decrypt → ZIP → ODX XML → flash block extraction
Flash blocks are AES-128-CBC + LZSS encrypted (method 0xAA) for MED17.x.
"""

import binascii
import io
import os
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree


@dataclass
class FlashBlock:
    """A single flash block extracted from an ODX file."""
    block_number: int
    data: bytes
    encrypt_method: int = 0  # 0xAA = AES-128-CBC + LZSS
    size: int = 0

    def __post_init__(self):
        self.size = len(self.data)

    @property
    def is_encrypted(self) -> bool:
        return self.encrypt_method == 0xAA or (self.data and self.data[0] == 0xAA)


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
    """Parse ODX XML and extract flash data blocks."""
    # Note: Python's xml.etree.ElementTree does not resolve external entities
    # by default, so it is safe against XXE without additional configuration.
    tree = ElementTree.fromstring(odx_content)

    hw_number = None
    blocks = []
    block_num = 0
    encrypt_method = 0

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
                encrypt_method = int(txt, 16)  # Always hex (AA = 0xAA = 170)
            except ValueError:
                encrypt_method = 0

        if tag == 'DATA' and elem.text and len(elem.text) > 5000:
            block_num += 1
            raw = binascii.unhexlify(elem.text)
            blocks.append(FlashBlock(
                block_number=block_num,
                data=raw,
                encrypt_method=encrypt_method,
            ))

    return FRFExtractResult(
        success=len(blocks) > 0,
        hw_number=hw_number,
        blocks=blocks,
    )


def process_frf(frf_path: str, output_dir: str | None = None,
                key: bytes | None = None) -> FRFExtractResult:
    """
    Full pipeline: FRF file → decrypted ODX → extracted flash blocks.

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

    if output_dir and result.success:
        os.makedirs(output_dir, exist_ok=True)
        base = os.path.basename(frf_path).replace(".frf", "")

        # Save ODX
        odx_path = os.path.join(output_dir, base + ".odx")
        with open(odx_path, "wb") as f:
            f.write(odx_content)

        # Save blocks
        for block in result.blocks:
            block_path = os.path.join(output_dir, f"{base}_block{block.block_number}.bin")
            with open(block_path, "wb") as f:
                f.write(block.data)

    return result
