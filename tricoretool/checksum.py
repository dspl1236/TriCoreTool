"""
Checksum correction for Bosch MED17/EDC17 TriCore ECU firmware.

Supports:
  - CRC32 (IEEE 802.3, polynomial 0xEDB88320)
  - ADD32 (32-bit dword sum)
  - ADD16 (16-bit word sum from 32-bit dwords)
  - GF(2) matrix solving for CRC32 patch value computation

Reference: ConnorHowell/medc17-checksum-tool (MIT), Bosch block structure
documentation from community RE efforts.
"""

import struct
from dataclasses import dataclass
from enum import Enum
from typing import Optional


# Bosch standard constants
CRC32_POLY = 0xEDB88320
CRC32_INIT = 0xFADECAFE
CRC32_EXPECTED = 0x35015001
ADD_INIT = 0xFADECAFE
ADD_EXPECTED = 0xCAFEAFFE


class ChecksumAlgo(Enum):
    CRC32 = "CRC32"
    ADD32 = "ADD32"
    ADD16 = "ADD16"


@dataclass
class ChecksumBlock:
    """A checksum-protected region within the firmware."""
    block_id: int           # Bosch block identifier (0x10, 0x30, 0x40, 0x60, etc.)
    algo: ChecksumAlgo
    start: int              # Offset into file where protected data starts
    length: int             # Length of protected region in bytes
    checksum_offset: int    # Offset where the expected checksum value is stored
    expected: int           # Expected checksum value read from binary
    computed: Optional[int] = None  # Computed checksum (filled by verify)

    @property
    def end(self) -> int:
        return self.start + self.length

    @property
    def valid(self) -> bool:
        return self.computed is not None and self.computed == self.expected

    @property
    def block_name(self) -> str:
        names = {
            0x10: "Startup",
            0x30: "Customer",
            0x40: "ASW",
            0x60: "Dataset",
            0x80: "Variant Dataset",
            0xC0: "Absolute Constants",
        }
        return names.get(self.block_id, f"Block_0x{self.block_id:02X}")


# =============================================================================
# Core checksum algorithms
# =============================================================================

def crc32_bosch(data: bytes, init: int = CRC32_INIT) -> int:
    """
    Compute CRC32 using Bosch's TriCore convention.

    Polynomial: 0xEDB88320 (IEEE 802.3 bit-reversed)
    Processes data as 32-bit little-endian dwords.
    """
    crc = init
    # Process as 32-bit dwords
    for i in range(0, len(data) - 3, 4):
        dword = struct.unpack_from("<I", data, i)[0]
        crc ^= dword
        for _ in range(32):
            if crc & 1:
                crc = (crc >> 1) ^ CRC32_POLY
            else:
                crc >>= 1
    return crc & 0xFFFFFFFF


def add32(data: bytes, init: int = ADD_INIT) -> int:
    """32-bit dword sum, overflow ignored."""
    total = init
    for i in range(0, len(data) - 3, 4):
        dword = struct.unpack_from("<I", data, i)[0]
        total = (total + dword) & 0xFFFFFFFF
    return total


def add16(data: bytes, init: int = ADD_INIT) -> int:
    """Sum of 16-bit words extracted from 32-bit dwords."""
    total = init
    for i in range(0, len(data) - 3, 4):
        dword = struct.unpack_from("<I", data, i)[0]
        lo = dword & 0xFFFF
        hi = (dword >> 16) & 0xFFFF
        total = (total + lo + hi) & 0xFFFFFFFF
    return total


ALGO_FUNCS = {
    ChecksumAlgo.CRC32: crc32_bosch,
    ChecksumAlgo.ADD32: add32,
    ChecksumAlgo.ADD16: add16,
}


# =============================================================================
# GF(2) CRC32 solver — compute exact patch bytes to force target CRC
# =============================================================================

def _build_crc32_matrix() -> list[int]:
    """Build the 32x32 GF(2) matrix for CRC32 bit influence."""
    matrix = []
    for bit in range(32):
        # Feed a single bit through the CRC32 polynomial
        val = 1 << bit
        for _ in range(32):
            if val & 1:
                val = (val >> 1) ^ CRC32_POLY
            else:
                val >>= 1
        matrix.append(val)
    return matrix


def solve_crc32_patch(current_crc: int, target_crc: int) -> int:
    """
    Find a 4-byte patch value that transforms current_crc into target_crc.

    Uses Gaussian elimination over GF(2) instead of brute-force search.
    Returns the 32-bit value to XOR into the data stream.
    """
    delta = current_crc ^ target_crc
    matrix = _build_crc32_matrix()

    # Augmented matrix: 32 rows of (32 bits matrix | 1 bit delta)
    aug = []
    for i in range(32):
        row = matrix[i] | (((delta >> i) & 1) << 32)
        aug.append(row)

    # Forward elimination
    for col in range(32):
        # Find pivot
        pivot = None
        for row in range(col, 32):
            if aug[row] & (1 << col):
                pivot = row
                break
        if pivot is None:
            continue
        aug[col], aug[pivot] = aug[pivot], aug[col]
        # Eliminate
        for row in range(32):
            if row != col and (aug[row] & (1 << col)):
                aug[row] ^= aug[col]

    # Extract solution
    result = 0
    for i in range(32):
        if aug[i] & (1 << 32):
            result |= (1 << i)

    return result


def crc32_forge_patch(data: bytes, patch_offset: int,
                      target_crc: int, init: int = CRC32_INIT) -> bytes:
    """
    Compute a 4-byte patch at patch_offset that forces the CRC32 of the
    entire data region to equal target_crc.

    Returns the 4-byte patch value as bytes (little-endian).
    """
    # Compute CRC up to patch point
    pre_data = data[:patch_offset]
    post_data = data[patch_offset + 4:]

    crc_pre = crc32_bosch(pre_data, init)

    # CRC of zeros at patch position
    zeros = b'\x00\x00\x00\x00'
    crc_with_zeros = crc32_bosch(zeros, crc_pre)

    # CRC of data after patch
    crc_full_zeros = crc32_bosch(post_data, crc_with_zeros)

    # Solve for patch value
    patch_val = solve_crc32_patch(crc_full_zeros, target_crc)

    return struct.pack("<I", patch_val)


# =============================================================================
# Block detection and verification
# =============================================================================

def verify_block(data: bytes, block: ChecksumBlock) -> ChecksumBlock:
    """Compute the checksum for a block and update its computed field."""
    region = data[block.start:block.end]
    algo_func = ALGO_FUNCS[block.algo]
    block.computed = algo_func(region)
    return block


def verify_all(data: bytes, blocks: list[ChecksumBlock]) -> list[ChecksumBlock]:
    """Verify all checksum blocks in the firmware."""
    return [verify_block(data, b) for b in blocks]


def correct_add_block(data: bytearray, block: ChecksumBlock) -> bool:
    """
    Correct an ADD32 or ADD16 block by modifying its last 4 bytes.
    Returns True if correction was applied.
    """
    if block.algo not in (ChecksumAlgo.ADD32, ChecksumAlgo.ADD16):
        return False

    if block.valid:
        return False

    algo_func = ALGO_FUNCS[block.algo]
    region = bytes(data[block.start:block.end])
    current = algo_func(region)
    target = block.expected

    # Adjust last dword to correct the sum
    last_dword_offset = block.end - 4
    old_dword = struct.unpack_from("<I", data, last_dword_offset)[0]
    adjustment = (target - current) & 0xFFFFFFFF
    new_dword = (old_dword + adjustment) & 0xFFFFFFFF
    struct.pack_into("<I", data, last_dword_offset, new_dword)

    return True
