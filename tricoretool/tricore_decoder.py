"""
Layer 3: TriCore instruction decoder for automatic calibration map discovery.

Decodes a subset of TriCore instructions sufficient to:
  1. Find global register (A0/A1/A8/A9) base address assignments
  2. Resolve all ld/st/lea references using those base registers
  3. Collect every calibration address referenced in the firmware

This replaces Ghidra/IDA for the specific task of finding map addresses.
Based on the algorithm from fknbrkn/IDA-PRO---MED17-python-script and
EliasTuning/GlobalsFinder.

Key TriCore instruction formats used:
  - movh.a: opcode 0x91 (32-bit) — sets upper 16 bits of address register
  - lea:    opcode 0xD9, 0xC9 (32-bit) — load effective address with offset
  - ld.w:   opcode 0x19 (32-bit) — load 32-bit word from [base + offset]
  - ld.a:   opcode 0x99 (32-bit) — load address register
  - st.w:   opcode 0x59 (32-bit) — store 32-bit word
  - ld.h/hu: opcode 0x09, 0x39 (32-bit) — load 16-bit half-word
  - ld.bu:  opcode 0xB9 (32-bit) — load unsigned byte
"""

import struct
from dataclasses import dataclass, field
from typing import Optional
from collections import Counter


# =============================================================================
# TriCore instruction decoding
# =============================================================================

# BO-format opcodes that use [base_reg + offset] addressing
BO_OPCODES = {
    0x19: "ld.w",
    0x39: "ld.h",
    0x09: "ld.hu",
    0x59: "st.w",
    0x99: "ld.a",
    0xB9: "ld.bu",
    0xF9: "st.b",
    0xC9: "lea",
    0xD9: "lea",
}


def decode_bo_offset(insn: int) -> int:
    """
    Extract the signed 16-bit offset from a BO-format TriCore instruction.

    BO format (32-bit):
      bits [31:28]: off2 (4 bits, high part of offset)
      bits [27:22]: op2 (secondary opcode, ignored here)
      bits [21:16]: off1 (6 bits, low part of offset)
      bits [15:12]: b (base register)
      bits [11:8]:  a (source/dest register)
      bits [7:0]:   primary opcode

    The 10-bit offset is: (off2 << 6) | off1, then sign-extended to 16-bit.
    Some instructions use a wider offset encoding.
    """
    off1 = (insn >> 16) & 0x3F    # bits [21:16]
    off2 = (insn >> 28) & 0xF     # bits [31:28]
    offset = (off2 << 6) | off1   # 10-bit combined
    # Sign extend from 10 bits
    if offset & 0x200:
        offset -= 0x400
    return offset


def decode_bo_base_reg(insn: int) -> int:
    """Extract the base register number from a BO-format instruction."""
    return (insn >> 12) & 0xF


def decode_bo_dest_reg(insn: int) -> int:
    """Extract the destination register number from a BO-format instruction."""
    return (insn >> 8) & 0xF


@dataclass
class CalReference:
    """A calibration data reference found by instruction decoding."""
    code_offset: int        # Offset of the instruction in the binary
    data_address: int       # Resolved absolute address being accessed
    file_offset: int        # data_address - PFLASH_BASE
    base_reg: str           # Which base register (a0, a1, etc.)
    instruction: str        # Decoded instruction mnemonic
    access_size: int = 0    # 1, 2, or 4 bytes


@dataclass
class Layer3Results:
    """Results from Layer 3 instruction-level analysis."""
    global_regs: dict[str, int] = field(default_factory=dict)
    cal_references: list[CalReference] = field(default_factory=list)
    address_histogram: Counter = field(default_factory=Counter)
    unique_cal_addrs: set = field(default_factory=set)


PFLASH_BASE = 0x80000000


def find_global_regs_layer3(data: bytes, search_limit: int = 0x20000) -> dict[str, int]:
    """
    Find A0/A1/A8/A9 global register values by decoding movh.a instructions.

    Scans for movh.a (opcode 0x91) followed by lea that combines HIS+LOS.
    Returns dict of register_name → resolved base address.
    """
    target_regs = {0: "a0", 1: "a1", 8: "a8", 9: "a9"}
    results = {}

    i = 0
    while i < min(len(data) - 8, search_limit):
        if data[i] != 0x91:
            i += 2
            continue

        insn = struct.unpack_from("<I", data, i)[0]
        reg_num = (insn >> 8) & 0xF
        if reg_num not in target_regs:
            i += 4
            continue

        his = (insn >> 16) & 0xFFFF
        first_nibble = (his >> 12) & 0xF
        if first_nibble not in (0x8, 0xA, 0xB, 0xC, 0xD):
            i += 4
            continue

        # Look for lea at i+4 or i+6
        for step in (4, 6):
            if i + step + 4 > len(data):
                break
            next_byte = data[i + step]
            if next_byte not in (0xD9, 0xC9):
                continue
            next_insn = struct.unpack_from("<I", data, i + step)[0]
            next_base = decode_bo_base_reg(next_insn)
            if next_base != reg_num:
                continue

            offset = decode_bo_offset(next_insn)
            base_addr = ((his << 16) + offset) & 0xFFFFFFFF
            reg_name = target_regs[reg_num]

            # Only keep if not already found, or if this is earlier in flash
            if reg_name not in results:
                results[reg_name] = base_addr
            break

        i += 4

    return results


def scan_cal_references(data: bytes, global_regs: dict[str, int],
                        code_start: int = 0, code_end: int = 0,
                        cal_start: int = 0x80040000,
                        cal_end: int = 0x80180000) -> list[CalReference]:
    """
    Scan all BO-format instructions for references to the calibration area.

    For each ld/st/lea instruction using a known global register,
    resolves the absolute address and checks if it falls in the
    calibration data region.
    """
    if code_end == 0:
        code_end = len(data)

    # Build reverse map: reg_number → (reg_name, base_value)
    reg_map = {}
    name_to_num = {"a0": 0, "a1": 1, "a8": 8, "a9": 9}
    for name, addr in global_regs.items():
        if name in name_to_num:
            reg_map[name_to_num[name]] = (name, addr)

    refs = []
    access_sizes = {
        0x19: 4,   # ld.w
        0x59: 4,   # st.w
        0x39: 2,   # ld.h
        0x09: 2,   # ld.hu
        0xB9: 1,   # ld.bu
        0xF9: 1,   # st.b
        0x99: 4,   # ld.a
        0xC9: 0,   # lea
        0xD9: 0,   # lea
    }

    for i in range(code_start, code_end - 4, 2):
        opcode = data[i]
        if opcode not in BO_OPCODES:
            continue

        insn = struct.unpack_from("<I", data, i)[0]
        base_num = decode_bo_base_reg(insn)

        if base_num not in reg_map:
            continue

        reg_name, base_addr = reg_map[base_num]
        offset = decode_bo_offset(insn)
        abs_addr = (base_addr + offset) & 0xFFFFFFFF

        # Check if this falls in the calibration area
        if cal_start <= abs_addr <= cal_end:
            file_offset = abs_addr - PFLASH_BASE
            refs.append(CalReference(
                code_offset=i,
                data_address=abs_addr,
                file_offset=file_offset,
                base_reg=reg_name,
                instruction=BO_OPCODES[opcode],
                access_size=access_sizes.get(opcode, 0),
            ))

    return refs


def layer3_analyze(data: bytes) -> Layer3Results:
    """
    Full Layer 3 analysis: find global registers, then resolve all
    calibration references.

    This is the automatic map discovery pipeline — finds every address
    in the calibration area that the firmware code accesses.
    """
    results = Layer3Results()

    # Step 1: Find global registers
    results.global_regs = find_global_regs_layer3(data)

    if not results.global_regs:
        return results

    # Step 2: Scan for all calibration references
    results.cal_references = scan_cal_references(data, results.global_regs)

    # Step 3: Build histogram of referenced addresses
    for ref in results.cal_references:
        results.address_histogram[ref.file_offset] += 1
        results.unique_cal_addrs.add(ref.file_offset)

    return results


def print_layer3_results(results: Layer3Results, top_n: int = 30) -> str:
    """Format Layer 3 results as a human-readable report."""
    lines = [
        "=" * 60,
        "  Layer 3: TriCore Instruction Analysis",
        "=" * 60,
    ]

    if results.global_regs:
        lines.append("\nGlobal Registers:")
        for name, addr in sorted(results.global_regs.items()):
            lines.append(f"  {name} = 0x{addr:08X}")
    else:
        lines.append("\n  No global registers found")
        return "\n".join(lines)

    lines.append(f"\nCalibration References: {len(results.cal_references)} total")
    lines.append(f"Unique Addresses: {len(results.unique_cal_addrs)}")

    if results.address_histogram:
        lines.append(f"\nTop {top_n} Most-Referenced Addresses:")
        for addr, count in results.address_histogram.most_common(top_n):
            lines.append(f"  0x{addr:06X}: {count:>4d} references")

    lines.append("=" * 60)
    return "\n".join(lines)
