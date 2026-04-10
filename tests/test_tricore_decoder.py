"""Tests for tricore_decoder.py — TriCore instruction decoding."""

import struct

from tricoretool.tricore_decoder import (
    BO_OPCODES,
    PFLASH_BASE,
    CalReference,
    Layer3Results,
    decode_bo_base_reg,
    decode_bo_dest_reg,
    decode_bo_offset,
    find_global_regs_layer3,
    layer3_analyze,
    print_layer3_results,
    scan_cal_references,
)


class TestDecodeBoOffset:
    """Test BO-format offset extraction."""

    def test_zero_offset(self):
        # Instruction with zero offset fields
        insn = 0x00000019  # ld.w with offset=0
        assert decode_bo_offset(insn) == 0

    def test_positive_offset(self):
        # off1=0x3F (bits 21:16), off2=0x0 (bits 31:28) → offset=0x3F
        insn = 0x003F0019
        assert decode_bo_offset(insn) == 0x3F

    def test_negative_offset_sign_extension(self):
        # Set bit 9 of offset (off2 bit 3 = bit 31 of insn, off1 bits = 0)
        # off2=0x8 → upper 4 bits, off1=0 → lower 6 bits
        # combined = 0x200 → sign-extended = -512
        insn = 0x80000019
        assert decode_bo_offset(insn) == -512

    def test_full_positive(self):
        # off2=0x3, off1=0x3F → (3 << 6) | 0x3F = 0xFF = 255
        insn = 0x303F0019
        assert decode_bo_offset(insn) == 255

    def test_negative_one(self):
        # offset = 0x3FF → sign-extended = -1
        # off2=0xF, off1=0x3F → (0xF << 6) | 0x3F = 0x3FF
        insn = 0xF03F0019
        assert decode_bo_offset(insn) == -1


class TestDecodeBoRegisters:
    """Test register number extraction from BO-format instructions."""

    def test_base_reg_zero(self):
        insn = 0x00000019  # base reg = 0
        assert decode_bo_base_reg(insn) == 0

    def test_base_reg_a0(self):
        insn = 0x00000019  # bits[15:12] = 0
        assert decode_bo_base_reg(insn) == 0

    def test_base_reg_a9(self):
        insn = 0x00009019  # bits[15:12] = 9
        assert decode_bo_base_reg(insn) == 9

    def test_dest_reg(self):
        insn = 0x00000519  # bits[11:8] = 5
        assert decode_bo_dest_reg(insn) == 5

    def test_dest_reg_15(self):
        insn = 0x00000F19  # bits[11:8] = 0xF
        assert decode_bo_dest_reg(insn) == 15


class TestBOOpcodes:
    """Test that the opcode table is correct."""

    def test_ld_w_present(self):
        assert 0x19 in BO_OPCODES
        assert BO_OPCODES[0x19] == "ld.w"

    def test_st_w_present(self):
        assert 0x59 in BO_OPCODES
        assert BO_OPCODES[0x59] == "st.w"

    def test_lea_opcodes(self):
        assert BO_OPCODES[0xC9] == "lea"
        assert BO_OPCODES[0xD9] == "lea"

    def test_all_opcodes_are_byte_values(self):
        for opcode in BO_OPCODES:
            assert 0 <= opcode <= 255


class TestFindGlobalRegs:
    """Test global register discovery via movh.a + lea pattern."""

    def test_no_regs_in_zeros(self):
        data = b"\x00" * 4096
        result = find_global_regs_layer3(data)
        assert result == {}

    def test_no_regs_in_ff(self):
        data = b"\xFF" * 4096
        result = find_global_regs_layer3(data)
        assert result == {}

    def test_finds_movh_a_lea_pair(self):
        # Construct a movh.a + lea instruction pair for register a0
        # movh.a a0, 0x8004 → opcode 0x91, reg=0, HIS=0x8004
        # Format: HIS[15:0] | reg[3:0] | 0x91 (lower 12 bits)
        his = 0x8004
        movh_a = (his << 16) | (0 << 8) | 0x91
        # lea a0, [a0]0x1234 → opcode 0xD9 with base_reg=0
        # off1 = offset & 0x3F, off2 = (offset >> 6) & 0xF
        offset = 0x34  # small positive offset
        off1 = offset & 0x3F
        off2 = (offset >> 6) & 0xF
        lea = (off2 << 28) | (off1 << 16) | (0 << 12) | (0 << 8) | 0xD9

        data = bytearray(0x100)
        struct.pack_into("<I", data, 0x10, movh_a)
        struct.pack_into("<I", data, 0x14, lea)

        result = find_global_regs_layer3(bytes(data))
        assert "a0" in result
        expected = ((his << 16) + offset) & 0xFFFFFFFF
        assert result["a0"] == expected

    def test_ignores_non_target_regs(self):
        # movh.a for register a5 (not in target set a0/a1/a8/a9)
        his = 0x8004
        movh_a = (his << 16) | (5 << 8) | 0x91
        data = bytearray(0x100)
        struct.pack_into("<I", data, 0x10, movh_a)
        result = find_global_regs_layer3(bytes(data))
        assert "a5" not in result
        assert len(result) == 0


class TestScanCalReferences:
    """Test calibration reference scanning."""

    def test_empty_data(self):
        refs = scan_cal_references(b"", {})
        assert refs == []

    def test_no_refs_without_global_regs(self):
        data = b"\x19" * 100  # ld.w opcode but no valid instructions
        refs = scan_cal_references(data, {})
        assert refs == []

    def test_finds_reference_in_cal_range(self):
        # Set up a global reg
        base_addr = 0x80040000  # Start of cal area
        global_regs = {"a0": base_addr}

        # Create a ld.w instruction using a0 with offset 0
        # ld.w d0, [a0]0 → opcode=0x19, base=0 (a0), dest=0 (d0), offset=0
        insn = (0 << 28) | (0 << 16) | (0 << 12) | (0 << 8) | 0x19
        data = bytearray(16)
        struct.pack_into("<I", data, 0, insn)

        refs = scan_cal_references(bytes(data), global_regs)
        assert len(refs) >= 1
        assert refs[0].data_address == base_addr
        assert refs[0].instruction == "ld.w"
        assert refs[0].access_size == 4

    def test_excludes_refs_outside_cal_range(self):
        # Base addr outside cal range
        global_regs = {"a0": 0x80000000}  # Before cal_start
        insn = (0 << 28) | (0 << 16) | (0 << 12) | (0 << 8) | 0x19
        data = bytearray(16)
        struct.pack_into("<I", data, 0, insn)

        refs = scan_cal_references(bytes(data), global_regs)
        assert refs == []


class TestLayer3Analyze:
    """Test the full Layer 3 analysis pipeline."""

    def test_empty_data(self):
        result = layer3_analyze(b"")
        assert isinstance(result, Layer3Results)
        assert result.global_regs == {}
        assert result.cal_references == []

    def test_ff_filled_data(self):
        result = layer3_analyze(b"\xFF" * 65536)
        assert result.global_regs == {}

    def test_returns_layer3_results(self):
        result = layer3_analyze(b"\x00" * 1024)
        assert isinstance(result, Layer3Results)


class TestPrintLayer3Results:
    """Test Layer 3 results formatting."""

    def test_no_regs_message(self):
        results = Layer3Results()
        output = print_layer3_results(results)
        assert "No global registers found" in output

    def test_with_regs(self):
        results = Layer3Results(global_regs={"a0": 0x80040000})
        output = print_layer3_results(results)
        assert "a0 = 0x80040000" in output

    def test_with_refs(self):
        from collections import Counter
        results = Layer3Results(
            global_regs={"a0": 0x80040000},
            cal_references=[
                CalReference(0, 0x80040100, 0x40100, "a0", "ld.w", 4),
            ],
            address_histogram=Counter({0x40100: 3}),
            unique_cal_addrs={0x40100},
        )
        output = print_layer3_results(results)
        assert "0x040100" in output
        assert "Calibration References: 1 total" in output

    def test_pflash_base_constant(self):
        assert PFLASH_BASE == 0x80000000
