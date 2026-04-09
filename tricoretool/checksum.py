"""
Checksum correction for Bosch MED17/EDC17 TriCore ECU firmware.

Based on ConnorHowell/medc17-checksum-tool (MIT License).
Adapted for integration with TriCoreTool's PatchEngine.

Supports:
  - CRC32 (IEEE 802.3, polynomial 0xEDB88320) — algorithm 0x00
  - ADD32 (32-bit dword sum) — algorithm 0x01
  - ADD16 (16-bit word sum) — algorithm 0x10
  - GF(2) matrix solving for CRC32 patch value computation
  - RIPEMD-160 + Bleichenbacher RSA signature forging

Block structure: Bosch blocks start at non-zero bytes, end with DEADBEEF.
Each block header contains N x 32-byte checksum structures.
Two-pass correction: ADD32/ADD16 first, then CRC32.
"""

import struct
import hashlib
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

CRC32_POLY = 0xEDB88320
CRC32_INIT = 0xFADECAFE
CRC32_EXPECTED = 0x35015001
ADD_INIT = 0xFADECAFE
ADD_EXPECTED = 0xCAFEAFFE
DEADBEEF = 0xDEADBEEF

BLOCK_NAMES = {
    0x10: "Startup Block", 0x20: "Tuning protection", 0x30: "Customer Block",
    0x40: "ASW #0", 0x50: "ASW #1", 0x60: "Dataset #0", 0x70: "Dataset #1",
    0x80: "Variant dataset", 0x90: "Customer Tuning prot", 0xA0: "ASW #2",
    0xC0: "Abs constants #0", 0xD0: "Emulation ext chip",
}

class ChecksumAlgo(Enum):
    CRC32 = "CRC32"
    ADD32 = "ADD32"
    ADD16 = "ADD16"

# --- Core algorithms ---

def crc32_bosch(data, start, end_incl, init=CRC32_INIT):
    crc = init
    pos = start
    while pos + 3 <= end_incl:
        dword = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        for _ in range(32):
            xor_r = dword ^ crc
            dword >>= 1
            crc = ((crc >> 1) ^ CRC32_POLY) if (xor_r & 1) else (crc >> 1)
    return crc

def add32(data, start, end_incl, init=ADD_INIT):
    s = init; pos = start
    while pos + 3 <= end_incl:
        s = (s + struct.unpack_from("<I", data, pos)[0]) & 0xFFFFFFFF; pos += 4
    return s

def add16(data, start, end_incl, init=ADD_INIT):
    """ADD16: sum 16-bit words, last word shifted left 16 (per ConnorHowell)."""
    s = init; pos = start
    while pos <= end_incl - 2:
        w = data[pos] | (data[pos+1] << 8); pos += 2
        s = (s + w) & 0xFFFFFFFF
    # Last word contributes shifted
    if pos + 1 <= end_incl:
        w = data[pos] | (data[pos+1] << 8)
        s = (s + (w << 16)) & 0xFFFFFFFF
    return s

# --- Data structures ---

@dataclass
class ChecksumStructure:
    offset: int; cs_block_id: int; cs_start: int; cs_end: int
    cs_start_val: int; cs_expected_val: int; block_id_ref: int
    block_id_addr: int; cs_algorithm: int
    calculated: Optional[int] = None; is_valid: Optional[bool] = None
    @property
    def algo(self):
        return {0: ChecksumAlgo.CRC32, 1: ChecksumAlgo.ADD32, 0x10: ChecksumAlgo.ADD16}.get(self.cs_algorithm, ChecksumAlgo.ADD32)

@dataclass
class BoschBlock:
    bin_start: int; bin_end: int; block_start: int; block_end: int
    block_id: int; block_name: str; size: int; num_cs: int
    checksum_structures: list = field(default_factory=list)

# --- Block parsing ---

def _is_flash(a): return 0x80000000 <= a <= 0x8FFFFFFF
def _rd32(d, o): return struct.unpack_from("<I", d, o)[0] if o+4 <= len(d) else 0
def _next_nz(d, s):
    for i in range(s, len(d)):
        if d[i]: return i
    return None

def _parse_block(data, offset):
    if offset + 0x40 > len(data): return None
    bid = _rd32(data, offset); sz = _rd32(data, offset+4); be = _rd32(data, offset+12)
    bt = bid & 0xFF
    if bt not in BLOCK_NAMES: return None
    if sz < 0x40 or sz > len(data) or offset+sz > len(data): return None
    if _rd32(data, offset+sz-4) != DEADBEEF: return None
    if not _is_flash(be): return None
    bs = ((be+5)-sz-1)
    if not _is_flash(bs): return None
    ncs = _rd32(data, offset+44)
    if ncs > 100: return None
    structs = []
    for i in range(ncs):
        so = offset + 0x34 + i*32
        if so+32 > len(data): break
        structs.append(ChecksumStructure(
            offset=so, cs_block_id=data[so],
            cs_start=_rd32(data,so+4), cs_end=_rd32(data,so+8),
            cs_start_val=_rd32(data,so+12), cs_expected_val=_rd32(data,so+16),
            block_id_ref=_rd32(data,so+20), block_id_addr=_rd32(data,so+24),
            cs_algorithm=data[so+28]))
    return BoschBlock(bin_start=offset, bin_end=offset+sz-1, block_start=bs,
        block_end=be+3, block_id=bt, block_name=BLOCK_NAMES.get(bt, f"0x{bt:02X}"),
        size=sz, num_cs=ncs, checksum_structures=structs)

def find_bosch_blocks(data):
    blocks = []; pos = _next_nz(data, 0)
    while pos is not None and pos < len(data):
        b = _parse_block(data, pos)
        if b is None:
            nxt = _next_nz(data, pos+1)
            if nxt is None: break
            pos = nxt; continue
        blocks.append(b)
        nxt = _next_nz(data, b.bin_end+1)
        if nxt is None: break
        pos = nxt
    return blocks

# --- Validation ---

def validate_structure(data, cs, block_start_mem, block_start_bin):
    so = cs.cs_start - block_start_mem + block_start_bin
    eo = cs.cs_end - block_start_mem + block_start_bin
    if so < 0 or eo >= len(data) or so >= eo:
        cs.calculated = None; cs.is_valid = False; return False
    if cs.cs_algorithm == 0x00:
        cs.calculated = crc32_bosch(data, so, eo, cs.cs_start_val)
        cs.is_valid = (cs.calculated == CRC32_EXPECTED)
    elif cs.cs_algorithm == 0x01:
        cs.calculated = add32(data, so, eo, cs.cs_start_val)
        cs.is_valid = (cs.calculated == cs.cs_expected_val)
    elif cs.cs_algorithm == 0x10:
        cs.calculated = add16(data, so, eo, cs.cs_start_val)
        cs.is_valid = (cs.calculated == cs.cs_expected_val)
    else:
        cs.calculated = None; cs.is_valid = None
    return cs.is_valid if cs.is_valid is not None else False

def validate_all(data, blocks):
    total = valid = 0
    for b in blocks:
        for cs in b.checksum_structures:
            validate_structure(data, cs, b.block_start, b.bin_start)
            total += 1
            if cs.is_valid: valid += 1
    return valid, total

# --- Correction: ADD32/ADD16 ---

def correct_add32(data, cs, bsm, bsb):
    if cs.cs_algorithm != 0x01: return False
    so = cs.cs_start - bsm + bsb; eo = cs.cs_end - bsm + bsb
    cur = add32(bytes(data), so, eo, cs.cs_start_val)
    diff = (cs.cs_expected_val - cur) & 0xFFFFFFFF
    lo = eo - 3; old = struct.unpack_from("<I", data, lo)[0]
    struct.pack_into("<I", data, lo, (old + diff) & 0xFFFFFFFF)
    return True

def correct_add16(data, cs, bsm, bsb):
    if cs.cs_algorithm != 0x10: return False
    so = cs.cs_start - bsm + bsb; eo = cs.cs_end - bsm + bsb
    cur = add16(bytes(data), so, eo, cs.cs_start_val)
    diff = (cs.cs_expected_val - cur) & 0xFFFFFFFF
    lo = eo - 3; old = struct.unpack_from("<I", data, lo)[0]
    struct.pack_into("<I", data, lo, (old + diff) & 0xFFFFFFFF)
    return True

# --- Correction: CRC32 with GF(2) solver + RSA signature forge ---

def _crc32_dword(crc, dword):
    for _ in range(32):
        x = dword ^ crc; dword >>= 1
        crc = ((crc >> 1) ^ CRC32_POLY) if (x & 1) else (crc >> 1)
    return crc

def _build_matrix(icrc):
    baseline = _crc32_dword(icrc, 0); m = []
    for ob in range(32):
        row = 0
        for ib in range(32):
            eff = _crc32_dword(icrc, 1 << ib) ^ baseline
            if (eff >> ob) & 1: row |= (1 << ib)
        m.append(row)
    return m

def _gf2_solve(matrix, target):
    aug = [[matrix[i], (target >> i) & 1] for i in range(32)]
    for col in range(32):
        piv = next((r for r in range(col, 32) if (aug[r][0] >> col) & 1), None)
        if piv is None: continue
        aug[col], aug[piv] = aug[piv], aug[col]
        for r in range(32):
            if r != col and (aug[r][0] >> col) & 1:
                aug[r][0] ^= aug[col][0]; aug[r][1] ^= aug[col][1]
    result = 0
    for r in range(32):
        if aug[r][0] == 0:
            if aug[r][1]: return None
            continue
        for c in range(32):
            if (aug[r][0] >> c) & 1:
                if aug[r][1]: result |= (1 << c)
                break
    return result

def _cube_root(n):
    if n == 0: return 0
    x = n; y = (2*x + n//(x*x))//3
    while y < x: x = y; y = (2*x + n//(x*x))//3
    return x

def _forge_sig(ripemd_hash):
    t = bytearray(127); t[0] = 0x01
    for i in range(1,9): t[i] = 0xFF
    t[9] = 0x00; t[10:30] = ripemd_hash
    ti = int.from_bytes(bytes(t), "big"); si = _cube_root(ti)
    best = si
    for c in [si-1, si, si+1, si+2]:
        if c >= 0 and c**3 <= ti and c > best: best = c
    return best.to_bytes(128, "big")

def correct_crc32(data, cs, bsm, bsb, bbe):
    if cs.cs_algorithm != 0x00: return False
    so = cs.cs_start - bsm + bsb; eo = cs.cs_end - bsm + bsb
    if so < 0 or eo >= len(data): return False
    adj_off = bbe - 7; sig_off = adj_off - 128
    if adj_off < so or adj_off + 3 > eo: return False
    # RIPEMD-160 hash of block before signature
    h = hashlib.new("ripemd160"); h.update(bytes(data[bsb:sig_off]))
    data[sig_off:sig_off+128] = _forge_sig(h.digest())
    # GF(2) solve for dCSAdjust
    icrc = crc32_bosch(bytes(data), so, adj_off-1, cs.cs_start_val)
    matrix = _build_matrix(icrc)
    saved = bytes(data[adj_off:adj_off+4])
    struct.pack_into("<I", data, adj_off, 0)
    crc0 = crc32_bosch(bytes(data), so, eo, cs.cs_start_val)
    data[adj_off:adj_off+4] = saved
    pv = _gf2_solve(matrix, CRC32_EXPECTED ^ crc0)
    if pv is not None:
        struct.pack_into("<I", data, adj_off, pv)
        return crc32_bosch(bytes(data), so, eo, cs.cs_start_val) == CRC32_EXPECTED
    return False

# --- Full pipeline ---

def correct_all(data, blocks):
    corrected = 0; log = []
    # Pass 1: ADD
    for b in blocks:
        for cs in b.checksum_structures:
            if cs.cs_algorithm not in (0x01, 0x10): continue
            validate_structure(bytes(data), cs, b.block_start, b.bin_start)
            if cs.is_valid: continue
            an = "ADD32" if cs.cs_algorithm == 0x01 else "ADD16"
            ok = correct_add32(data,cs,b.block_start,b.bin_start) if cs.cs_algorithm==0x01 else correct_add16(data,cs,b.block_start,b.bin_start)
            if ok: corrected += 1; log.append(f"  ✓ {b.block_name}: {an} corrected")
            else: log.append(f"  ✗ {b.block_name}: {an} FAILED")
    # Pass 2: CRC32
    for b in blocks:
        for cs in b.checksum_structures:
            if cs.cs_algorithm != 0x00: continue
            validate_structure(bytes(data), cs, b.block_start, b.bin_start)
            if cs.is_valid: continue
            ok = correct_crc32(data,cs,b.block_start,b.bin_start,b.bin_end)
            if ok: corrected += 1; log.append(f"  ✓ {b.block_name}: CRC32 corrected")
            else: log.append(f"  ✗ {b.block_name}: CRC32 FAILED")
    return corrected, log

def checksum_report(data):
    blocks = find_bosch_blocks(data)
    if not blocks: return "No Bosch checksum blocks found."
    valid, total = validate_all(data, blocks)
    lines = [f"Bosch Checksum Analysis: {len(blocks)} blocks, {total} structures ({valid}/{total} valid)", "",
             f"{'Block':25s} {'Algo':>5s}  {'Range':>25s}  {'Status'}", "-"*78]
    for b in blocks:
        for cs in b.checksum_structures:
            algo = {0:"CRC32",1:"ADD32",0x10:"ADD16"}.get(cs.cs_algorithm,"?")
            rng = f"0x{cs.cs_start:08X}-0x{cs.cs_end:08X}"
            st = "✓ VALID" if cs.is_valid else (f"✗ 0x{cs.calculated:08X}" if cs.calculated else "? UNK")
            lines.append(f"  {b.block_name:23s} {algo:>5s}  {rng:>25s}  {st}")
    lines.append("")
    lines.append("All valid." if valid==total else f"{total-valid} INVALID — correction needed for OBD flash.")
    return "\n".join(lines)
