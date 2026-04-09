"""
TriCore binary pattern scanner for automatic map/calibration discovery.

Implements a subset of TriCore instruction decoding sufficient to:
  1. Find global register (A0/A1/A8/A9) base addresses
  2. Locate calibration map regions by structural fingerprints
  3. Identify speed limiters, torque limiters, and diagnostic switches

This is Layer 2 of the detection pipeline — works on raw binary without
Ghidra or IDA. Based on algorithms from:
  - fknbrkn/IDA-PRO---MED17-python-script (global reg resolution)
  - EliasTuning/GlobalsFinder (Ghidra-based approach)
  - Our own binary diff analysis of 06J906026AF

Key TriCore encoding facts:
  - Little-endian byte order
  - Instructions are 16-bit or 32-bit (determined by first byte)
  - movh.a: first byte 0x91 (32-bit instruction)
  - lea:    first byte 0xD9 or 0xC9 (32-bit)
  - ld/st:  various first bytes (0x19, 0x59, 0x99, 0xB9, 0xF9, etc.)
"""

import struct
from dataclasses import dataclass, field
from typing import Optional


# =============================================================================
# TriCore instruction decoding (minimal subset)
# =============================================================================

@dataclass
class GlobalRegister:
    """A resolved global address register."""
    name: str           # e.g. "a0", "a1", "a8", "a9"
    value: int          # Resolved base address
    found_at: int       # Offset in binary where the assignment was found
    confidence: str = "high"  # "high", "medium", "low"


def find_global_registers(data: bytes,
                          search_start: int = 0,
                          search_end: int = 0) -> list[GlobalRegister]:
    """
    Scan a MED17 PFLASH dump for global register assignments.

    TriCore global registers (A0, A1, A8, A9) are typically set up
    in the boot/init code near the beginning of flash using:
        movh.a  aX, #HIS       ; load upper 16 bits
        lea     aX, [aX]LOS    ; add lower 16 bits (signed)

    The movh.a instruction has opcode byte 0x91.

    Returns list of GlobalRegister with resolved base addresses.
    """
    if search_end == 0:
        search_end = min(len(data), 0x20000)  # Search first 128KB

    results = {}  # reg_name -> list of (offset, value)
    target_regs = {0: "a0", 1: "a1", 8: "a8", 9: "a9"}

    i = search_start
    while i < search_end - 6:
        # Look for movh.a (opcode 0x91)
        if data[i] != 0x91:
            i += 2  # TriCore instructions are 2-byte aligned
            continue

        # Decode movh.a: 32-bit instruction
        # Format: [0x91] [reg_field | imm_lo] [imm_hi_lo] [imm_hi_hi]
        if i + 4 > len(data):
            break

        insn = struct.unpack_from("<I", data, i)[0]

        # Extract register number from bits [11:8]
        reg_num = (insn >> 8) & 0xF
        if reg_num not in target_regs:
            i += 4
            continue

        # Extract HIS (upper 16-bit immediate)
        # movh.a format: bits [31:16] contain the 16-bit immediate
        his = (insn >> 16) & 0xFFFF

        # Check if it looks like a valid base address
        # MED17 uses: 0x80xx (PFLASH cached), 0xA0xx (PFLASH non-cached),
        #             0xC0xx/0xD0xx (RAM), 0xB0xx (peripherals)
        first_nibble = (his >> 12) & 0xF
        if first_nibble not in (0x8, 0xA, 0xB, 0xC, 0xD):
            i += 4
            continue

        # Now look for the lea instruction that adds LOS
        # Check next few instructions (may have an intervening nop)
        los = None
        for offset in (4, 6):  # Check i+4 and i+6
            if i + offset + 4 > len(data):
                break
            next_byte = data[i + offset]
            # lea: opcode 0xD9 or 0xC9
            # Also check for addi/addih patterns
            if next_byte in (0xD9, 0xC9):
                next_insn = struct.unpack_from("<I", data, i + offset)[0]
                # Check if same register
                next_reg = (next_insn >> 8) & 0xF
                if next_reg == reg_num:
                    # Extract LOS (signed 16-bit offset)
                    # The offset encoding varies by instruction format
                    # For lea [aX]offset: offset is in bits [31:16] (signed)
                    raw_los = (next_insn >> 16) & 0xFFFF
                    # Sign extend
                    if raw_los & 0x8000:
                        los = raw_los - 0x10000
                    else:
                        los = raw_los
                    break

        if los is not None:
            base_addr = ((his << 16) + los) & 0xFFFFFFFF
            reg_name = target_regs[reg_num]

            if reg_name not in results:
                results[reg_name] = []
            results[reg_name].append((i, base_addr))

        i += 4

    # Pick the best candidate for each register
    # (first occurrence in flash is usually the init code)
    globals_found = []
    for reg_name in ["a0", "a1", "a8", "a9"]:
        if reg_name in results and results[reg_name]:
            candidates = results[reg_name]
            # Filter for plausible addresses
            valid = [(off, val) for off, val in candidates
                     if 0x80000000 <= val <= 0xDFFFFFFF]
            if valid:
                # Take the first occurrence (init code runs first)
                off, val = valid[0]
                confidence = "high" if len(valid) >= 2 else "medium"
                globals_found.append(GlobalRegister(
                    reg_name, val, off, confidence
                ))

    return globals_found


# =============================================================================
# Structural map fingerprinting
# =============================================================================

@dataclass
class MapCandidate:
    """A candidate calibration map found by structural analysis."""
    name: str
    offset: int
    size_bytes: int
    confidence: str     # "confirmed", "high", "medium", "low"
    description: str = ""
    encoding: str = ""
    value_range: tuple = (0, 0)  # (min_val, max_val) found


def find_speed_limiter(data: bytes) -> list[MapCandidate]:
    """
    Find speed limiter candidates by structural fingerprint.

    Known fingerprint (from 06J906026AF analysis):
    - Isolated uint16 LE value surrounded by zeros or small constants
    - Value in range 15000-25000 (150-250 km/h × 100)
    - Nearby context: values 6, 6, 3000, 5000 (RPM-like constants)
    """
    candidates = []

    for i in range(0x50000, min(len(data) - 16, 0x80000), 2):
        val = struct.unpack_from("<H", data, i)[0]

        # Speed limiter range: 150-260 km/h × 100
        if not (15000 <= val <= 26000):
            continue

        # Check surrounding context
        # Before: should be zeros or small values
        pre_vals = []
        for j in range(max(0, i - 10), i, 2):
            pre_vals.append(struct.unpack_from("<H", data, j)[0])

        # After: small constants (gear/config values)
        post_vals = []
        for j in range(i + 2, min(len(data), i + 12), 2):
            post_vals.append(struct.unpack_from("<H", data, j)[0])

        # Fingerprint: preceded by zeros, followed by small values then RPM-like
        pre_zeros = sum(1 for v in pre_vals if v == 0)
        post_small = sum(1 for v in post_vals if 0 <= v <= 10)

        if pre_zeros >= 3 and post_small >= 1:
            # Check for RPM-like values nearby (2000-7000 range)
            nearby_rpm = any(2000 <= v <= 7000 for v in post_vals)
            if nearby_rpm:
                kmh = val / 100.0
                candidates.append(MapCandidate(
                    "VMAX_SPEED_LIMITER",
                    offset=i,
                    size_bytes=2,
                    confidence="high" if nearby_rpm else "medium",
                    description=f"Speed limiter candidate: {kmh:.1f} km/h",
                    encoding="uint16 LE, km/h × 100",
                    value_range=(val, val),
                ))

    return candidates


def find_torque_limiter_pair(data: bytes) -> list[MapCandidate]:
    """
    Find torque limiter pairs (primary + MoF shadow) by structural fingerprint.

    Known fingerprint (from 06J906026AF):
    - 17 uint16 values at 16-byte stride
    - Values in range 2000-6000 (200-600 Nm × 10)
    - A second identical copy exists elsewhere in the binary (MoF shadow)
    """
    candidates = []

    # Search the calibration area
    for i in range(0x30000, min(len(data) - 300, 0x70000), 2):
        # Check if this could be the start of a 16-byte-stride torque array
        vals = []
        valid = True
        for pt in range(17):
            offset = i + (pt * 16)
            if offset + 2 > len(data):
                valid = False
                break
            v = struct.unpack_from("<H", data, offset)[0]
            if not (1500 <= v <= 8000):  # Plausible Nm × 10 range
                valid = False
                break
            vals.append(v)

        if not valid or len(vals) != 17:
            continue

        # Check that values are relatively consistent (torque limiters are
        # typically flat or gently varying across RPM)
        val_range = max(vals) - min(vals)
        if val_range > 3000:  # Too much variation
            continue

        # Look for a matching copy elsewhere (MoF shadow)
        shadow_offset = None
        for j in range(i + 0x10000, min(len(data) - 300, i + 0x30000), 2):
            match = True
            for pt in range(17):
                off1 = i + (pt * 16)
                off2 = j + (pt * 16)
                if off2 + 2 > len(data):
                    match = False
                    break
                v1 = struct.unpack_from("<H", data, off1)[0]
                v2 = struct.unpack_from("<H", data, off2)[0]
                if v1 != v2:
                    match = False
                    break
            if match:
                shadow_offset = j
                break

        avg_nm = sum(vals) / len(vals) / 10.0
        candidates.append(MapCandidate(
            "TORQUE_LIMITER_PRIMARY",
            offset=i,
            size_bytes=17 * 2,
            confidence="high" if shadow_offset else "medium",
            description=f"Torque limiter: 17pt, 16-byte stride, avg ~{avg_nm:.0f} Nm"
                        + (f" — MoF shadow at 0x{shadow_offset:06X}" if shadow_offset else ""),
            encoding="17 × uint16 LE, 16-byte stride",
            value_range=(min(vals), max(vals)),
        ))

        if shadow_offset:
            candidates.append(MapCandidate(
                "TORQUE_LIMITER_MOF_SHADOW",
                offset=shadow_offset,
                size_bytes=17 * 2,
                confidence="high",
                description=f"MoF shadow of primary at 0x{i:06X}",
                encoding="17 × uint16 LE, 16-byte stride",
                value_range=(min(vals), max(vals)),
            ))

    return candidates


def find_diagnostic_switch_clusters(data: bytes,
                                     cal_start: int = 0x40000,
                                     cal_end: int = 0x70000) -> list[MapCandidate]:
    """
    Find clusters of diagnostic enable/disable switches (0x00/0x01 bytes).

    These are the codeword switches (CDKAT, CDLSH, etc.) that control
    diagnostic monitoring. They appear as groups of 8+ consecutive bytes
    that are exclusively 0x00 or 0x01.
    """
    candidates = []
    min_cluster = 8
    i = cal_start

    while i < min(cal_end, len(data)):
        # Count consecutive 0x00/0x01 bytes
        run_start = i
        while i < min(cal_end, len(data)) and data[i] in (0x00, 0x01):
            i += 1
        run_len = i - run_start

        if run_len >= min_cluster:
            # Count how many are 0x01 (enabled) vs 0x00 (disabled)
            ones = sum(1 for b in data[run_start:run_start + run_len] if b == 0x01)
            zeros = run_len - ones

            candidates.append(MapCandidate(
                "DIAGNOSTIC_SWITCH_CLUSTER",
                offset=run_start,
                size_bytes=run_len,
                confidence="high" if run_len >= 16 else "medium",
                description=f"{run_len} switches: {ones} enabled, {zeros} disabled",
                encoding="uint8 array, 0x01=enabled 0x00=disabled",
                value_range=(0, 1),
            ))

        i += 1  # Skip past non-switch byte

    return candidates


# =============================================================================
# Full binary scan
# =============================================================================

@dataclass
class ScanResults:
    """Complete results from scanning a MED17 binary."""
    global_registers: list[GlobalRegister] = field(default_factory=list)
    speed_limiters: list[MapCandidate] = field(default_factory=list)
    torque_limiters: list[MapCandidate] = field(default_factory=list)
    switch_clusters: list[MapCandidate] = field(default_factory=list)
    all_candidates: list[MapCandidate] = field(default_factory=list)


def scan_binary(data: bytes) -> ScanResults:
    """
    Perform a comprehensive structural scan of a MED17/ME17 binary.

    This is the entry point for Layer 2 pattern matching.
    """
    results = ScanResults()

    # Step 1: Find global registers
    results.global_registers = find_global_registers(data)

    # Step 2: Find speed limiters
    results.speed_limiters = find_speed_limiter(data)

    # Step 3: Find torque limiter pairs
    results.torque_limiters = find_torque_limiter_pair(data)

    # Step 4: Find diagnostic switch clusters
    results.switch_clusters = find_diagnostic_switch_clusters(data)

    # Combine all
    results.all_candidates = (
        results.speed_limiters
        + results.torque_limiters
        + results.switch_clusters
    )

    return results


def print_scan_results(results: ScanResults) -> str:
    """Format scan results as a human-readable report."""
    lines = [
        "=" * 60,
        "TriCoreTool Binary Pattern Scan",
        "=" * 60,
    ]

    if results.global_registers:
        lines.append("\nGlobal Registers:")
        for gr in results.global_registers:
            lines.append(
                f"  {gr.name}: 0x{gr.value:08X} "
                f"(found at 0x{gr.found_at:06X}, {gr.confidence})"
            )
    else:
        lines.append("\n  No global registers found in search range")

    for category, items, label in [
        ("speed", results.speed_limiters, "Speed Limiter Candidates"),
        ("torque", results.torque_limiters, "Torque Limiter Candidates"),
        ("switch", results.switch_clusters, "Diagnostic Switch Clusters"),
    ]:
        lines.append(f"\n{label}: ({len(items)} found)")
        for c in items[:10]:  # Limit output
            lines.append(
                f"  0x{c.offset:06X} [{c.confidence:6s}] {c.description}"
            )

    lines.append("=" * 60)
    return "\n".join(lines)
