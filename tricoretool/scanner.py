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

import copy
import functools
import hashlib
import struct
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

# =============================================================================
# Scan cache
# =============================================================================
# The GUI runs the same finders from several tabs on every load, and
# preset_engine re-scans per preset. Results depend only on the input bytes
# and arguments, so memoize on a content hash. Callers get deep copies:
# some (scan_frf_blocks) annotate the candidates they receive.

_SCAN_CACHE_SIZE = 4          # distinct binaries kept per finder
_scan_caches: list[OrderedDict] = []
# The GUI scans in a load worker thread and on the GUI thread; guard the
# OrderedDicts (the scan itself runs outside the lock).
_scan_cache_lock = threading.Lock()


def _scan_cached(fn):
    cache: OrderedDict = OrderedDict()
    _scan_caches.append(cache)

    @functools.wraps(fn)
    def wrapper(data, *args, **kwargs):
        key = (hashlib.blake2b(data, digest_size=16).digest(), len(data),
               args, tuple(sorted(kwargs.items())))
        with _scan_cache_lock:
            hit = cache.get(key)
            if hit is not None:
                cache.move_to_end(key)
        if hit is None:
            hit = fn(data, *args, **kwargs)
            with _scan_cache_lock:
                cache[key] = hit
                cache.move_to_end(key)
                while len(cache) > _SCAN_CACHE_SIZE:
                    cache.popitem(last=False)
        return copy.deepcopy(hit)

    wrapper.uncached = fn
    return wrapper


def clear_scan_cache() -> None:
    """Drop all memoized scanner results."""
    with _scan_cache_lock:
        for c in _scan_caches:
            c.clear()


def _words(data: bytes, start: int, end: int) -> tuple:
    """data[start:end] as a tuple of uint16 LE (trailing odd byte dropped)."""
    n = max(0, (end - start) // 2)
    return struct.unpack_from(f"<{n}H", data, start) if n else ()


def _cal_range(data: bytes, start: int = 0x40000) -> tuple[int, int]:
    """
    Calculate calibration area search range based on binary size.

    For standard 1.5MB MED17.5 SGO dumps: 0x40000 - 0x80000
    For 2MB binaries (8J0): 0x40000 - 0xC0000
    For 3MB TTRS FRF decrypted images: 0x40000 - 0x280000

    Returns (cal_start, cal_end).
    """
    size = len(data)
    if size > 0x200000:       # >2MB — extended TTRS / FRF concat
        return (start, min(size, 0x280000))
    elif size > 0x180000:     # >1.5MB — 2MB flash
        return (start, min(size, 0x180000))
    else:                     # Standard 1.5MB
        return (start, min(size, 0x80000))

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


@_scan_cached
def find_speed_limiter(data: bytes,
                       search_start: int | None = None,
                       search_end: int | None = None) -> list[MapCandidate]:
    """
    Find speed limiter candidates by structural fingerprint.

    Known fingerprint (from 06J906026AF and 07K906055M analysis):
    - Isolated uint16 LE value in range 15000-26000 (150-260 km/h × 100)
    - Preceded by 5+ consecutive zero words (the limiter sits alone)
    - Followed by small constants (≤10), then RPM-like values (2000-7000)
    - The confirmed pattern: [0,0,0,0,0, VMAX, 6, 6, 3000, 5000]

    Known false positives (from 1798-file cross-analysis):
    - Same (addr, value) appearing in 5+ different SW versions = structural constant
    - Values like 214.8, 156.4, 248.7, 169.0 at fixed addresses are code, not cal

    Args:
        data: Binary to scan.
        search_start: Override start offset (None = auto 0x40000 for SGO).
        search_end:   Override end offset (None = auto).
    """
    candidates = []

    # Known false-positive addresses (from mass-scanning 37 MED17 files)
    # Only applied when using default SGO range (not FRF block mode)
    FALSE_POS_ADDRS = {
        0x067740, 0x0678D0, 0x067B14, 0x067B54, 0x0683A0,
        0x05E760, 0x05B618, 0x05B61A, 0x05C0F8, 0x057966,
    }

    # Known false-positive VALUES — constants that happen to fall in speed range
    # 16380 (0x3FFC) = 16KB block boundary, common in diesel EDC17 calibration
    # 16384 (0x4000) = 16KB block size
    FALSE_POS_VALS = {16380, 16384}

    # Scale search range to file size
    # Gasoline MED17: cal at 0x40000-0x80000 (1504KB) or 0x40000-0xC0000 (2048KB)
    # Diesel EDC17:   cal at 0x1A0000-0x1FFFFF (2048KB)
    # We search both ranges to handle gasoline and diesel with one pass
    # Override: when called from scan_frf_blocks(), search_start=0 to scan from
    # block start (FRF blocks are not address-mapped to 0x80000000).
    if search_start is None:
        search_start = 0x40000
        apply_addr_filter = True
    else:
        apply_addr_filter = False  # FRF block mode — no fixed-addr false-pos filter
    if search_end is None:
        search_end = min(len(data) - 20, max(0x80000, len(data) - 0x10000))

    for i in range(search_start, search_end, 2):
        if apply_addr_filter and i in FALSE_POS_ADDRS:
            continue

        val = struct.unpack_from("<H", data, i)[0]

        # Speed limiter range: 150-260 km/h × 100
        if not (15000 <= val <= 26000):
            continue

        # Filter known false-positive values
        if val in FALSE_POS_VALS:
            continue

        # Strict pre-context: require 5+ consecutive zero words before
        pre_zeros = 0
        for j in range(i - 2, max(0, i - 14), -2):
            if struct.unpack_from("<H", data, j)[0] == 0:
                pre_zeros += 1
            else:
                break

        if pre_zeros < 4:
            continue

        # Post-context: first 2 values should be small (≤20), then RPM-like
        if i + 12 > len(data):
            continue

        post1 = struct.unpack_from("<H", data, i + 2)[0]
        post2 = struct.unpack_from("<H", data, i + 4)[0]
        post3 = struct.unpack_from("<H", data, i + 6)[0]
        post4 = struct.unpack_from("<H", data, i + 8)[0]

        # Pattern: small, small, then RPM-like
        small_count = sum(1 for v in [post1, post2] if v <= 20)
        rpm_like = any(1500 <= v <= 8000 for v in [post3, post4])

        if small_count < 1 or not rpm_like:
            continue

        # Score: higher is better match to confirmed fingerprint
        score = pre_zeros + small_count
        if post1 == post2:  # Identical small values (like 6, 6)
            score += 2

        kmh = val / 100.0
        confidence = "high" if score >= 6 else "medium"

        candidates.append(MapCandidate(
            "VMAX_SPEED_LIMITER",
            offset=i,
            size_bytes=2,
            confidence=confidence,
            description=f"Speed limiter candidate: {kmh:.1f} km/h (score {score})",
            encoding="uint16 LE, km/h × 100",
            value_range=(val, val),
        ))

    # Pattern C: confirmed context fingerprint (from 21-file FlashDaten analysis)
    # The speed limiter uint16 is followed by [06 00 06 00 B8 0B]
    # This 6-byte tail is a universal MED17/ME17 fingerprint across ALL known
    # SW versions — survives address shifts between firmware revisions.
    # Discovered by batch-scanning 82 CCTA SGOs and 74 07K SGOs.
    SPEED_CONTEXT_TAILS = [
        bytes([0x06, 0x00, 0x06, 0x00, 0xB8, 0x0B]),  # CCTA/07K (201.2 km/h variants)
        bytes([0x00, 0x00, 0x00, 0x00, 0xC1, 0x07]),  # 07K (250 km/h variants, 1985rpm)
        bytes([0x05, 0x00, 0x80, 0x0C, 0x60, 0x0E]),  # MED17.1.62 TT-RS/RS3 (DAZA/DNWA)
    ]

    for i in range(search_start, search_end, 2):
        val = struct.unpack_from("<H", data, i)[0]
        if not (15000 <= val <= 35000):  # 150-350 km/h
            continue
        tail = data[i + 2:i + 8]
        for ctx in SPEED_CONTEXT_TAILS:
            if tail == ctx:
                kmh = val / 100.0
                # Avoid duplicates with Pattern A
                if any(c.offset == i for c in candidates):
                    # Upgrade existing candidate to high confidence
                    for c in candidates:
                        if c.offset == i:
                            c.confidence = "confirmed"
                            c.description = f"Speed limiter: {kmh:.1f} km/h (context fingerprint match)"
                    break
                candidates.append(MapCandidate(
                    "VMAX_SPEED_LIMITER",
                    offset=i,
                    size_bytes=2,
                    confidence="confirmed",
                    description=f"Speed limiter: {kmh:.1f} km/h (context fingerprint match)",
                    encoding="uint16 LE, km/h × 100",
                    value_range=(val, val),
                ))
                break

    # Pattern B: doubled value (Golf6 GTI style)
    # [small, VMAX, VMAX, small(100-200), 0, 0]
    for i in range(search_start, search_end, 2):
        if apply_addr_filter and i in FALSE_POS_ADDRS:
            continue
        val = struct.unpack_from("<H", data, i)[0]
        if not (15000 <= val <= 26000):
            continue
        if i + 8 > len(data) or i < 2:
            continue

        # Check: same value at i+2 (doubled)
        val2 = struct.unpack_from("<H", data, i + 2)[0]
        if val != val2:
            continue

        # Check: small value (50-500) at i+4
        post1 = struct.unpack_from("<H", data, i + 4)[0]
        if not (50 <= post1 <= 500):
            continue

        # Check: value before is small (0-10)
        pre1 = struct.unpack_from("<H", data, i - 2)[0]
        if pre1 > 10:
            continue

        # Avoid duplicates with Pattern A
        if any(c.offset == i for c in candidates):
            continue

        kmh = val / 100.0
        candidates.append(MapCandidate(
            "VMAX_SPEED_LIMITER",
            offset=i,
            size_bytes=2,
            confidence="medium",
            description=f"Speed limiter candidate: {kmh:.1f} km/h (pattern B, doubled)",
            encoding="uint16 LE, km/h × 100",
            value_range=(val, val),
        ))

    # Pattern D: EA888 gen3 / 06K FRF style — isolated market speed, zero pre,
    # small-or-zero post (no adjacent RPM table).  Catches EU 256 km/h, US 192 km/h,
    # and other market variants where the limiter sits alone in sparse cal data.
    # Only fires when NOT already found by Patterns A–C (dedup by offset).
    MARKET_SPEEDS = {
        19200,          # 192 km/h  US/global
        19500,          # 195 km/h  specific markets
        20000,          # 200 km/h
        24000,          # 240 km/h
        24500,          # 245 km/h
        25000,          # 250 km/h  DE/EU standard
        25500,          # 255 km/h
        25600,          # 256 km/h  newer EA888 gen3 EU
        26000,          # 260 km/h
    }
    found_offsets = {c.offset for c in candidates}

    for i in range(search_start, search_end, 2):
        if i in found_offsets:
            continue
        val = struct.unpack_from("<H", data, i)[0]
        if val not in MARKET_SPEEDS:
            continue
        if val in FALSE_POS_VALS:
            continue

        # Require 8+ zero bytes in preceding 10 bytes
        if i < 10:
            continue
        pre10 = data[i - 10:i]
        if pre10.count(0x00) < 8:
            continue

        # Post: first two words must be small (≤ 1000) — no RPM table follows
        if i + 6 > len(data):
            continue
        post1 = struct.unpack_from("<H", data, i + 2)[0]
        post2 = struct.unpack_from("<H", data, i + 4)[0]
        if post1 > 1000 or post2 > 1000:
            continue

        kmh = val / 100.0
        candidates.append(MapCandidate(
            "VMAX_SPEED_LIMITER",
            offset=i,
            size_bytes=2,
            confidence="medium",
            description=f"Speed limiter candidate: {kmh:.1f} km/h (pattern D, isolated market speed)",
            encoding="uint16 LE, km/h × 100",
            value_range=(val, val),
        ))

    return candidates



@_scan_cached
def find_rev_limiter(data: bytes,
                     search_start: int | None = None,
                     search_end: int | None = None) -> list[MapCandidate]:
    """
    Find rev limiter candidates by context fingerprint.

    Two confirmed patterns discovered from cross-variant analysis of 48 firmware files:

    Pattern 1 (older firmware, ~7196 RPM):
      Pre: [xxxx, small, 0, 0]  Value: [rev, rev]  Post: [0x0606, 0x0606, 0x0606]
      
    Pattern 2 (newer firmware, ~6400 RPM):
      Pre: [4800, 4800, 4800, 0]  Value: [rev, rev]  Post: [rev, rev, rev]
      
    Rev limiter is stored as uint16 LE = RPM direct (e.g., 6400 = 6400 RPM).
    The doubled value (same RPM appears at offset and offset+2) is the primary indicator.

    Args:
        data: Binary to scan.
        search_start: Override start offset (None = auto 0x40000 for SGO).
        search_end:   Override end offset (None = auto).
    """
    candidates = []
    
    if search_start is None:
        cal_start = 0x40000
    else:
        cal_start = search_start
    if search_end is None:
        cal_end = min(len(data), 0x0A0000)
        if len(data) > 0x180000:
            cal_end = min(len(data), 0x200000)
    else:
        cal_end = search_end
    
    for i in range(cal_start, cal_end - 12, 2):
        val = struct.unpack_from("<H", data, i)[0]
        if not (5500 <= val <= 9000):
            continue
        
        # Filter: reject values where both bytes are identical (0x1A1A, 0x2323 etc)
        # UNLESS the post-context has the characteristic rev limiter ramp-down pattern
        # (real rev limiters like 7196=0x1C1C have identical bytes but valid context)
        if (val & 0xFF) == ((val >> 8) & 0xFF):
            # Check post context — real rev limiters have structured post data
            if i + 12 <= len(data):
                p1 = struct.unpack_from("<H", data, i + 4)[0]
                p2 = struct.unpack_from("<H", data, i + 6)[0]
                # Real: post has ramp values (0x0606=1542) or more rev values
                # Fake: post has same repeating byte or random data
                if p1 == p2 and p1 != val and p1 < val:
                    pass  # Looks like real ramp-down — allow through
                elif p1 == val:
                    pass  # More rev values — allow through
                else:
                    continue  # Reject — likely repeating data block
        
        # Must be doubled (same value at i+2)
        val2 = struct.unpack_from("<H", data, i + 2)[0]
        if val != val2:
            continue
        
        if i < 8:
            continue
            
        # Pattern 2: pre = [4800, 4800, 4800, 0]
        pre = [struct.unpack_from("<H", data, i - 8 + j*2)[0] for j in range(4)]
        post = [struct.unpack_from("<H", data, i + 4 + j*2)[0] for j in range(4)] if i + 12 <= len(data) else []
        
        if pre[0] == pre[1] == pre[2] and pre[3] == 0 and 3000 <= pre[0] <= 6000:
            # Pattern 2 confirmed
            confidence = "confirmed"
            if post and all(p == val for p in post[:3]):
                confidence = "confirmed"
            candidates.append(MapCandidate(
                "REV_LIMITER",
                offset=i,
                size_bytes=2,
                confidence=confidence,
                description=f"Rev limiter: {val} RPM (context pattern 2, pre={pre[0]})",
                encoding="uint16 LE, RPM direct",
                value_range=(val, val),
            ))
            continue
        
        # Pattern 1: pre = [xxxx, small(<=100), 0, 0], post has repeating small vals (0x0606)
        if pre[2] == 0 and pre[3] == 0 and pre[1] <= 200:
            # Post should be: [rev, small_repeated, small_repeated, small_repeated]
            if post and post[0] == val:
                candidates.append(MapCandidate(
                    "REV_LIMITER",
                    offset=i,
                    size_bytes=2,
                    confidence="confirmed",
                    description=f"Rev limiter: {val} RPM (context pattern 1, pre1={pre[1]})",
                    encoding="uint16 LE, RPM direct",
                    value_range=(val, val),
                ))
            elif post and len(post) >= 3 and post[0] == post[1] and post[0] <= 3000:
                # Post is the ramp-down values (e.g., 0x0606=1542 repeated)
                candidates.append(MapCandidate(
                    "REV_LIMITER",
                    offset=i,
                    size_bytes=2,
                    confidence="confirmed",
                    description=f"Rev limiter: {val} RPM (context pattern 1, ramp={post[0]})",
                    encoding="uint16 LE, RPM direct",
                    value_range=(val, val),
                ))
    
    return candidates



@_scan_cached
def find_torque_request_map(data: bytes) -> list[MapCandidate]:
    """
    Find MDFUE torque request maps — the primary torque limit table
    that Stage 1 tunes modify (e.g., 330→420 Nm for CCTA).

    Structure: N rows × M columns at stride S bytes.
    The WOT (wide-open throttle) column has a uniform high value = max torque.
    Values are uint16 LE in 1/10 Nm (3300 = 330.0 Nm).

    Two confirmed layouts:
      Standard (MED17.5/ME17.5.6): stride=16, 8 cols, WOT at col 6
      Extended (MED17.1 TT-RS): stride=24, 12 cols, WOT at col 10
    """
    candidates = []
    
    cal_start = 0x40000
    cal_end = min(len(data), 0x180000)
    if len(data) > 0x180000:
        # Also scan 0x180000+ for MED17.1.62
        cal_end = min(len(data), 0x200000)
    
    w = _words(data, 0, len(data))   # w[k] = uint16 at byte offset 2k

    for stride, wot_col in [(16, 6), (16, 5), (24, 10)]:
        cols = stride // 2
        for offset in range(cal_start, cal_end - stride * 10, 2):
            wot_val = w[(offset >> 1) + wot_col]
            if not (2000 <= wot_val <= 5500):
                continue
            
            row_count = 0
            for row in range(30):
                row_addr = offset + row * stride + wot_col * 2
                if row_addr + 2 > len(data):
                    break
                if struct.unpack_from("<H", data, row_addr)[0] == wot_val:
                    row_count += 1
                else:
                    break
            
            if row_count >= 10:
                # Quality check: WOT column should be >= all preceding columns
                # in most rows (MDFUE structure: values ramp up to WOT)
                good_rows = 0
                check_rows = 0
                for qr in range(1, row_count):
                    qr_wot = struct.unpack_from("<H", data, offset + qr * stride + wot_col * 2)[0]
                    if qr_wot != wot_val:
                        continue
                    check_rows += 1
                    preceding = [struct.unpack_from("<H", data, offset + qr * stride + c * 2)[0]
                                 for c in range(wot_col)]
                    if all(v <= qr_wot for v in preceding):
                        good_rows += 1
                
                quality = good_rows / check_rows if check_rows > 0 else 0
                if quality < 0.7:
                    continue  # Skip noise hits
                
                # Deduplicate
                if not any(abs(offset - c.offset) < 256 for c in candidates):
                    candidates.append(MapCandidate(
                        "TORQUE_REQUEST",
                        offset=offset,
                        size_bytes=stride * row_count,
                        confidence="confirmed",
                        description=(
                            f"Torque request map: {row_count}x{cols} (stride={stride}), "
                            f"WOT col {wot_col} = {wot_val/10:.0f} Nm"
                        ),
                        encoding=f"uint16 LE, 1/10 Nm, {row_count}x{cols} @ stride {stride}",
                        value_range=(wot_val, wot_val),
                    ))
    
    # Sort: largest map first (most rows = most likely the primary MDFUE),
    # then by lowest WOT for tie-breaking
    candidates.sort(key=lambda c: (-c.size_bytes, c.value_range[0]))
    
    return candidates


@_scan_cached
def find_torque_limiter_pair(data: bytes) -> list[MapCandidate]:
    """
    Find torque limiter pairs (primary + MoF shadow) by structural fingerprint.

    Known fingerprint (from 06J906026AF):
    - 17 uint16 values at 16-byte stride
    - Values in range 2000-6000 (200-600 Nm × 10)
    - Low variance across the 17 points (limiter is typically flat or gentle slope)
    - A second identical copy exists 0x10000-0x30000 bytes later (MoF shadow)

    Deduplication: only the first offset in a contiguous cluster is reported.
    """
    candidates = []
    last_match = -100  # For dedup — skip offsets within 32 bytes of last match

    # Search the calibration area
    # Scale search range to file size
    tq_start = 0x30000
    tq_end = min(len(data) - 300, max(0x70000, len(data) - 0x10000))
    w = _words(data, 0, len(data))   # w[k] = uint16 at byte offset 2k

    for i in range(tq_start, tq_end, 2):
        # Dedup: skip if too close to last match
        if i - last_match < 32:
            continue

        # Check if this could be the start of a 16-byte-stride torque array:
        # 17 points, every one in bounds and in 2000-6000 (200-600 Nm × 10)
        base = i >> 1
        if not (2000 <= w[base] <= 6000) or base + 128 >= len(w):
            continue
        vals = w[base:base + 129:8]
        if not all(2000 <= v <= 6000 for v in vals):
            continue

        # Require low variance — torque limiters are flat or gently varying
        val_range = max(vals) - min(vals)
        if val_range > 2000:  # Max 200 Nm spread across RPM range
            continue

        # Require most values to be similar (at least 12 of 17 within 500 of median)
        median_val = sorted(vals)[8]
        near_median = sum(1 for v in vals if abs(v - median_val) <= 500)
        if near_median < 12:
            continue

        last_match = i  # Mark for dedup

        # Look for a matching copy elsewhere (MoF shadow)
        # (first even j in [i+0x10000, j_end) whose 17 stride-16 words equal
        # the primary's; bytes.find jumps between positions holding the
        # first value instead of testing every offset)
        shadow_offset = None
        first = bytes(data[i:i + 2])
        j_end = min(len(data) - 300, i + 0x30000)
        j = i + 0x10000
        while j < j_end:
            j = data.find(first, j, j_end + 1)
            if j < 0:
                break
            if j & 1:            # only word-aligned like i
                j += 1
                continue
            jb = j >> 1
            if jb + 128 < len(w) and w[jb:jb + 129:8] == vals:
                shadow_offset = j
                break
            j += 2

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
class DTCBlockInfo:
    """Information about a DFC (Diagnostic Function Control) switch block."""
    address: int
    length: int
    enabled_count: int      # Switches set to 0x01 (diagnostic ON)
    disabled_count: int     # Switches set to 0x00 (diagnostic OFF)
    switches: bytes         # Raw switch byte data

    @property
    def ratio(self) -> float:
        return self.enabled_count / self.length if self.length > 0 else 0


@_scan_cached
def find_dtc_blocks(data: bytes, cal_start: int = 0x40000,
                    cal_end: int = 0) -> list[DTCBlockInfo]:
    """
    Find DFC (Diagnostic Function Control) switch blocks.

    These are contiguous arrays of 0x00/0x01 bytes in the calibration area
    that control per-DTC enable/disable. Found in all MED17/ME17/EDC17 variants.

    Two types exist:
    - DFC table: 400-2000B mixed block (~45% ON) — per-fault enable/disable
    - Enable arrays: 50-350B pure-ON blocks — diagnostic function enables (CD_ codewords)

    Returns blocks sorted by size (largest first).
    """
    if cal_end == 0:
        cal_end = min(len(data), 0x80000)
    else:
        cal_end = min(cal_end, len(data))   # never read past end of buffer

    # Real DFC/CD blocks are ≤4KB. Cap individual runs here so a huge
    # zero-padded region doesn't merge with a small calibration block.
    MAX_BLOCK = 4096

    blocks = []
    i = cal_start
    while i < cal_end:
        if data[i] in (0, 1):
            start = i
            end = min(cal_end, start + MAX_BLOCK)
            while i < end and data[i] in (0, 1):
                i += 1
            length = i - start
            if length >= 40:
                chunk = data[start:start + length]
                ones = sum(1 for b in chunk if b == 1)
                # Exclude blank flash (all-zero or trivially sparse) —
                # a real DFC block has ≥5% enabled switches on stock firmware.
                if ones >= max(5, int(length * 0.05)):
                    blocks.append(DTCBlockInfo(
                        address=start,
                        length=length,
                        enabled_count=ones,
                        disabled_count=length - ones,
                        switches=bytes(chunk),
                    ))
        else:
            i += 1

    blocks.sort(key=lambda b: b.length, reverse=True)
    return blocks


@_scan_cached
def find_lambda_tables(data: bytes) -> list[MapCandidate]:
    """
    Find WOT lambda enrichment tables.

    Signature: runs of 16+ bytes dominated by 0x80 (128 = λ1.0 stoich),
    with occasional deviations indicating WOT enrichment (<128 = rich)
    or lean cruise (>128 = lean). Scaling: value / 128 = lambda ratio.

    Returns tables sorted by deviation count (most interesting first).
    """
    candidates = []
    cal_start = 0x40000
    cal_end = min(len(data), 0x200000)

    i = cal_start
    while i < cal_end - 20:
        run_start = i
        count_stoich = 0
        count_total = 0
        while i < cal_end:
            v = data[i]
            if 100 <= v <= 150:
                count_total += 1
                if v == 128:
                    count_stoich += 1
                i += 1
            else:
                break

        if count_total >= 20 and count_stoich / count_total > 0.5:
            stoich_pct = count_stoich / count_total * 100
            deviations = sum(1 for j in range(count_total) if data[run_start + j] != 128)

            if deviations >= 3 and stoich_pct < 95:
                # Find min/max lambda
                vals = [data[run_start + j] for j in range(count_total)]
                min_lambda = min(vals) / 128.0
                max_lambda = max(vals) / 128.0

                candidates.append(MapCandidate(
                    "LAMBDA_TABLE",
                    offset=run_start,
                    size_bytes=count_total,
                    confidence="high" if deviations >= 5 else "medium",
                    description=(
                        f"Lambda table: {count_total}B, {stoich_pct:.0f}% stoich, "
                        f"{deviations} enrichment points "
                        f"(λ {min_lambda:.2f}–{max_lambda:.2f})"
                    ),
                    encoding="uint8, value/128 = lambda ratio",
                    value_range=(min(vals), max(vals)),
                ))
        else:
            i = max(i, run_start + 1)

    candidates.sort(key=lambda c: c.size_bytes, reverse=True)
    return candidates


@dataclass
class ScanResults:
    """Complete results from scanning a MED17 binary."""
    global_registers: list[GlobalRegister] = field(default_factory=list)
    speed_limiters: list[MapCandidate] = field(default_factory=list)
    rev_limiters: list[MapCandidate] = field(default_factory=list)
    torque_limiters: list[MapCandidate] = field(default_factory=list)
    torque_request_maps: list[MapCandidate] = field(default_factory=list)
    boost_targets: list[MapCandidate] = field(default_factory=list)
    lambda_tables: list[MapCandidate] = field(default_factory=list)
    ignition_maps: list[MapCandidate] = field(default_factory=list)
    aouv_blocks: list[MapCandidate] = field(default_factory=list)
    vvt_maps: list[MapCandidate] = field(default_factory=list)
    rail_pressure_maps: list[MapCandidate] = field(default_factory=list)
    switch_clusters: list[MapCandidate] = field(default_factory=list)
    dtc_blocks: list[DTCBlockInfo] = field(default_factory=list)
    all_candidates: list[MapCandidate] = field(default_factory=list)
    flash_blocks: list = field(default_factory=list)  # list[MED17Block]
    cal_range: tuple[int, int] = (0x40000, 0x80000)


@_scan_cached
def find_boost_targets(data: bytes) -> list[MapCandidate]:
    """
    Find boost request/setpoint maps (KF_LDRSOLL / LDRREQ).

    Signature: contiguous uint16 arrays where all values fall in the
    plausible manifold pressure range (800-3500 mbar). Boost maps have:
    - At least 30 contiguous uint16 values in range
    - Smooth variation (no wild jumps between adjacent cells)
    - Values spanning at least 200 mbar (not a flat constant)

    Returns maps sorted by size (largest = most likely real boost map).
    """
    candidates = []
    seen_offsets = set()

    # Scan calibration region
    cal_start = 0x30000
    cal_end = min(len(data) - 2, 0x200000)

    MIN_POINTS = 30
    MIN_VAL = 800   # mbar — below atmospheric vacuum
    MAX_VAL = 3500  # mbar — ~2.5 bar gauge, beyond any stock map
    MAX_JUMP = 800  # mbar between adjacent cells
    MIN_SPAN = 200  # mbar total range (exclude flat constant arrays)

    i = cal_start
    while i < cal_end:
        if i in seen_offsets:
            i += 2
            continue

        v = struct.unpack_from("<H", data, i)[0]
        if not (MIN_VAL <= v <= MAX_VAL):
            i += 2
            continue

        # Walk forward collecting contiguous in-range values
        run_start = i
        vals = []
        j = i
        while j + 2 <= len(data) and j < cal_end + 1000:
            val = struct.unpack_from("<H", data, j)[0]
            if not (MIN_VAL <= val <= MAX_VAL):
                break
            # Check adjacent smoothness (skip for first value)
            if vals and abs(val - vals[-1]) > MAX_JUMP:
                break
            vals.append(val)
            j += 2

        n_pts = len(vals)
        if n_pts < MIN_POINTS:
            i = j if j > i else i + 2
            continue

        # Check span
        val_span = max(vals) - min(vals)
        if val_span < MIN_SPAN:
            i = j
            continue

        # Mark these offsets as used
        for k in range(run_start, run_start + n_pts * 2, 2):
            seen_offsets.add(k)

        # Guess dimensions: try common row counts
        rows, cols = n_pts, 1
        for try_cols in [6, 8, 10, 12, 14, 5, 7, 9, 11, 23]:
            if n_pts % try_cols == 0:
                rows = n_pts // try_cols
                cols = try_cols
                break

        max_mbar = max(vals)
        is_turbo = max_mbar > 1500  # >0.5 bar boost

        # Filter out monotonic ramps (axis breakpoints, ADC conversion tables)
        ascending = sum(1 for k in range(len(vals) - 1) if vals[k + 1] >= vals[k])
        descending = sum(1 for k in range(len(vals) - 1) if vals[k + 1] <= vals[k])
        monotonic_ratio = max(ascending, descending) / max(len(vals) - 1, 1)
        if monotonic_ratio > 0.95:
            # >92% monotonic = axis breakpoint table, skip
            i = j
            continue

        candidates.append(MapCandidate(
            "BOOST_TARGET",
            offset=run_start,
            size_bytes=n_pts * 2,
            confidence="high" if n_pts >= 40 and is_turbo else "medium",
            description=(
                f"Boost target map: {n_pts}pts ({rows}×{cols}), "
                f"{min(vals)}-{max(vals)} mbar "
                f"(~{(max_mbar - 1013) / 1000:.2f} bar gauge peak)"
            ),
            encoding=f"{n_pts} × uint16 LE contiguous",
            value_range=(min(vals), max(vals)),
        ))

        i = j

    # Sort by size descending (largest map is usually the real boost request)
    candidates.sort(key=lambda c: c.size_bytes, reverse=True)
    return candidates


@_scan_cached
def find_aouv_oil_pressure(data: bytes) -> list[MapCandidate]:
    """
    Find AOUV oil pressure control valve parameters.

    The AOUV (Ansteuerung Ölumschaltventil) block controls the variable
    oil pump solenoid that switches between low (~1.8 bar, fuel economy)
    and high (~3.5 bar, full lubrication) oil pressure.

    Confirmed fingerprint across all EA888 MED17.5 binaries:
      [52, 0, 14482, 609, 69, 130, 25, 243, 1954, 102, 20, 104, 155, 10]

    Key scalars for force-high-pressure patch:
      POELNMOT (RPM threshold) = 1954 RPM → set to 0
      POELMILSOL (torque threshold) = 609 (60.9 Nm) → set to 0
    """
    import struct as _struct

    # The fingerprint: 14482 is a constant that always precedes the block
    fingerprint = _struct.pack("<HHHH", 14482, 609, 69, 130)

    candidates = []
    # Search in scalar/parameter area (0x20000-0x50000)
    search_start = 0x20000
    search_end = min(len(data), 0x50000)

    pos = search_start
    while pos < search_end:
        pos = data.find(fingerprint, pos, search_end)
        if pos == -1:
            break

        # Found fingerprint — verify the full block
        block_start = pos - 4  # DNMOTHDR is 4 bytes before fingerprint
        if block_start < 0:
            pos += 2
            continue

        # Read the expected 14-value block
        try:
            vals = [_struct.unpack_from("<H", data, block_start + i * 2)[0]
                    for i in range(14)]
        except _struct.error:
            pos += 2
            continue

        # Validate expected patterns
        dnmothdr = vals[0]      # RPM hysteresis (~50)
        poelmilsol = vals[3]    # Torque threshold (~609 = 60.9 Nm)
        toelmn = vals[4]        # Min oil temp (~69°C)
        toelmx = vals[5]        # Max oil temp (~130°C)
        # vals[6] = TNSEMNAOUV (time after start ~25s)
        # vals[7] = DMILSOLHDR (torque hysteresis ~243 = 24.3 Nm)
        poelnmot = vals[8]      # RPM threshold (~1954)
        tmotmx = vals[9]        # Max coolant temp (~102°C)
        tmotmn = vals[10]       # Min coolant temp (~20°C)

        # Sanity checks
        if not (20 <= dnmothdr <= 200):
            pos += 2
            continue
        if not (50 <= toelmn <= 90 and 100 <= toelmx <= 160):
            pos += 2
            continue
        if not (1000 <= poelnmot <= 4000):
            pos += 2
            continue
        if not (0 <= tmotmn <= 50 and 80 <= tmotmx <= 130):
            pos += 2
            continue

        # Calculate addresses of the key patch targets
        poelnmot_addr = block_start + 8 * 2   # offset [8]
        poelmilsol_addr = block_start + 3 * 2  # offset [3]

        desc = (
            f"AOUV oil pressure: POELNMOT={poelnmot} RPM @ 0x{poelnmot_addr:06X}, "
            f"POELMILSOL={poelmilsol} ({poelmilsol * 0.1:.1f} Nm) @ "
            f"0x{poelmilsol_addr:06X}, "
            f"oil temps {toelmn}-{toelmx}°C, "
            f"coolant {tmotmn}-{tmotmx}°C"
        )

        candidates.append(MapCandidate(
            "AOUV_OIL_PRESSURE",
            offset=block_start,
            size_bytes=28,  # 14 values × 2 bytes
            confidence="confirmed",
            description=desc,
            encoding="uint16 LE scalars",
            value_range=(poelnmot, poelmilsol),
        ))

        pos += 28  # Skip past this block

    return candidates


@_scan_cached
def find_ignition_maps(data: bytes) -> list[MapCandidate]:
    """
    Find ignition timing maps (KFZW/KFZWOP family).

    Confirmed from Funktionsrahmen: KFZW maps are 12×16 = 384 bytes (192 uint16).
    Values represent ignition advance in °KW (crank degrees BTDC).

    Signature:
    - Exactly 384 bytes (12 rows × 16 columns × 2 bytes)
    - All uint16 values in plausible ignition range (0-8000 raw)
    - NOT flat (>30 unique values in 192 elements)
    - Row progression: values generally decrease with increasing load
    - Mean value in mid-range (1000-5500 raw ≈ 7.5-41° at 0.0075 scale)
    """
    candidates = []
    cal_start, cal_end = _cal_range(data)
    block_bytes = 384  # 12×16 × 2

    # Unpack the cal area once; each window is then a C-level slice instead
    # of 192 struct calls per offset (identical values, ~10× faster).
    words = _words(data, cal_start, cal_end)

    # Scan at word-aligned offsets
    for offset in range(cal_start, cal_end - block_bytes, 2):
        k = (offset - cal_start) >> 1
        # Quick pre-check: first and last values should be in range
        if words[k] > 8000 or words[k + 191] > 8000:
            continue

        # Read all 192 values
        vals = words[k:k + 192]

        min_v = min(vals)
        max_v = max(vals)

        # Range check
        if max_v > 8000 or max_v - min_v < 800:
            continue

        # Uniqueness check (real maps have variety)
        unique = len(set(vals))
        if unique < 30:
            continue

        # Mean check
        mean = sum(vals) / 192
        if mean < 800 or mean > 5500:
            continue

        # Shape check: compute row averages (12 rows of 16)
        row_avgs = []
        for r in range(12):
            row = vals[r * 16:(r + 1) * 16]
            row_avgs.append(sum(row) / 16)

        # Ignition maps typically have variation across rows (load axis)
        row_spread = max(row_avgs) - min(row_avgs)
        if row_spread < 300:
            continue

        # Column check: at least some columns should show a trend
        col_avgs = []
        for c in range(16):
            col_vals = [vals[r * 16 + c] for r in range(12)]
            col_avgs.append(sum(col_vals) / 12)

        # Columns should not be flat either
        col_spread = max(col_avgs) - min(col_avgs)
        if col_spread < 200:
            continue

        # Confidence based on how well it matches expected ignition shape
        if unique > 100 and row_spread > 1000 and col_spread > 500:
            confidence = "high"
        elif unique > 50 and row_spread > 500:
            confidence = "medium"
        else:
            confidence = "low"

        # Determine likely scaling
        if max_v <= 750:
            scale_desc = f"0.1°/raw, range {min_v * 0.1:.1f}-{max_v * 0.1:.1f}°"
        elif max_v <= 8000:
            scale_desc = f"0.0075°/raw, range {min_v * 0.0075:.1f}-{max_v * 0.0075:.1f}°"
        else:
            scale_desc = f"raw {min_v}-{max_v}"

        candidates.append(MapCandidate(
            "IGNITION_MAP",
            offset=offset,
            size_bytes=block_bytes,
            confidence=confidence,
            description=(
                f"12×16 ignition map: {unique} unique values, "
                f"mean={mean:.0f}, {scale_desc}"
            ),
            encoding="uint16 LE",
            value_range=(min_v, max_v),
        ))

        # Skip past this map to avoid overlapping detections
        offset += block_bytes - 2

    # Remove overlapping candidates (keep highest confidence)
    if candidates:
        candidates.sort(key=lambda c: c.offset)
        filtered = [candidates[0]]
        for c in candidates[1:]:
            prev = filtered[-1]
            if c.offset >= prev.offset + prev.size_bytes:
                filtered.append(c)
            elif c.confidence == "high" and prev.confidence != "high":
                filtered[-1] = c
        candidates = filtered

    candidates.sort(key=lambda c: (-{"high": 3, "medium": 2, "low": 1}.get(c.confidence, 0), c.offset))
    return candidates


@_scan_cached
def find_vvt_maps(data: bytes) -> list[MapCandidate]:
    """
    Find VVT / cam timing maps (KFNWKHE/KFNWSE family).

    From Funktionsrahmen: main VVT maps are 12×12 = 288 bytes (144 uint16).
    Values represent cam phase angle in °CA.

    Signature:
    - 288 bytes (12×12) — distinct from 12×16=384B ignition maps
    - All uint16 values in plausible cam range (0-5000 raw)
    - NOT flat (>30 unique values for high-confidence)
    - Mean value in typical cam range (100-2500)
    - Both row and column spread > 100 (2D variation required)
    """
    candidates = []
    cal_start, cal_end = _cal_range(data)
    block_bytes = 288  # 12×12 × 2
    n_vals = 144
    words = _words(data, cal_start, cal_end)

    for offset in range(cal_start, cal_end - block_bytes, 2):
        k = (offset - cal_start) >> 1
        if words[k] > 5000 or words[k + n_vals - 1] > 5000:
            continue

        vals = words[k:k + n_vals]

        # All values must be in range
        min_v, max_v = min(vals), max(vals)
        if max_v > 5000:
            continue
        if max_v - min_v < 200:
            continue

        unique = len(set(vals))
        if unique < 25:
            continue

        mean = sum(vals) / n_vals
        if mean < 50 or mean > 3500:
            continue

        # Row/col spread (12×12) — require genuine 2D variation
        row_avgs = [sum(vals[r*12:(r+1)*12]) / 12 for r in range(12)]
        col_avgs = [sum(vals[r*12 + c] for r in range(12)) / 12 for c in range(12)]
        row_spread = max(row_avgs) - min(row_avgs)
        col_spread = max(col_avgs) - min(col_avgs)

        if row_spread < 100 or col_spread < 50:
            continue

        # Smoothness check — adjacent cells shouldn't jump wildly
        jumps = 0
        for r in range(12):
            for c in range(11):
                diff = abs(vals[r*12 + c] - vals[r*12 + c + 1])
                if diff > max_v * 0.5:
                    jumps += 1
        if jumps > 10:
            continue

        if unique > 80 and row_spread > 300 and col_spread > 200:
            confidence = "high"
        elif unique > 40 and row_spread > 150:
            confidence = "medium"
        else:
            confidence = "low"

        candidates.append(MapCandidate(
            "VVT_MAP",
            offset=offset,
            size_bytes=block_bytes,
            confidence=confidence,
            description=(
                f"12×12 VVT map: {unique} unique, "
                f"mean={mean:.0f}, range {min_v}-{max_v}"
            ),
            encoding="uint16 LE",
            value_range=(min_v, max_v),
        ))

    # Dedup overlapping
    if candidates:
        candidates.sort(key=lambda c: c.offset)
        filtered = [candidates[0]]
        for c in candidates[1:]:
            if c.offset >= filtered[-1].offset + filtered[-1].size_bytes:
                filtered.append(c)
            elif c.confidence == "high" and filtered[-1].confidence != "high":
                filtered[-1] = c
        candidates = filtered

    candidates.sort(key=lambda c: (-{"high": 3, "medium": 2, "low": 1}.get(c.confidence, 0), c.offset))
    return candidates


@_scan_cached
def find_rail_pressure_maps(data: bytes) -> list[MapCandidate]:
    """
    Find rail pressure target maps (KFPRSOL family).

    From Funktionsrahmen: all KFPRSOL maps are 8×16 = 256 bytes (128 uint16).
    Values represent fuel rail pressure (typical 50-200 bar).

    Signature:
    - 256 bytes (8×16)
    - All uint16 values in plausible rail pressure range (300-2500 raw)
    - NOT flat (>15 unique values)
    - Rows should be monotonically increasing (pressure rises with load)
    - First row average < last row average (load progression)
    - Mean value in mid-range (600-1800)
    """
    candidates = []
    cal_start, cal_end = _cal_range(data)
    block_bytes = 256  # 8×16 × 2
    n_vals = 128

    for offset in range(cal_start, cal_end - block_bytes, 2):
        first = struct.unpack_from("<H", data, offset)[0]
        if not (300 <= first <= 2500):
            continue
        last = struct.unpack_from("<H", data, offset + block_bytes - 2)[0]
        if not (300 <= last <= 2500):
            continue

        vals = [struct.unpack_from("<H", data, offset + i * 2)[0]
                for i in range(n_vals)]

        if any(v < 300 or v > 2500 for v in vals):
            continue

        min_v, max_v = min(vals), max(vals)
        if max_v - min_v < 200:
            continue

        unique = len(set(vals))
        if unique < 15:
            continue

        mean = sum(vals) / n_vals
        if mean < 600 or mean > 1800:
            continue

        # Row averages (8 rows of 16) — pressure must increase with load
        row_avgs = [sum(vals[r*16:(r+1)*16]) / 16 for r in range(8)]

        # Require at least 5 of 7 row transitions to be increasing
        increases = sum(1 for i in range(7) if row_avgs[i+1] > row_avgs[i])
        if increases < 5:
            continue

        # Last row must be significantly higher than first
        if row_avgs[-1] - row_avgs[0] < 200:
            continue

        row_spread = max(row_avgs) - min(row_avgs)
        col_avgs = [sum(vals[r*16 + c] for r in range(8)) / 8 for c in range(16)]
        col_spread = max(col_avgs) - min(col_avgs)

        if unique > 40 and row_spread > 400 and increases >= 6 and col_spread > 50:
            confidence = "high"
        elif unique > 20 and row_spread > 200:
            confidence = "medium"
        else:
            confidence = "low"

        candidates.append(MapCandidate(
            "RAIL_PRESSURE_MAP",
            offset=offset,
            size_bytes=block_bytes,
            confidence=confidence,
            description=(
                f"8×16 rail pressure: {unique} unique, "
                f"range {min_v*0.1:.0f}-{max_v*0.1:.0f} bar, "
                f"rows {row_avgs[0]*0.1:.0f}→{row_avgs[-1]*0.1:.0f} bar"
            ),
            encoding="uint16 LE",
            value_range=(min_v, max_v),
        ))

    # Dedup
    if candidates:
        candidates.sort(key=lambda c: c.offset)
        filtered = [candidates[0]]
        for c in candidates[1:]:
            if c.offset >= filtered[-1].offset + filtered[-1].size_bytes:
                filtered.append(c)
            elif c.confidence == "high" and filtered[-1].confidence != "high":
                filtered[-1] = c
        candidates = filtered

    candidates.sort(key=lambda c: (-{"high": 3, "medium": 2, "low": 1}.get(c.confidence, 0), c.offset))
    return candidates


def scan_binary(data: bytes) -> ScanResults:
    """
    Perform a comprehensive structural scan of a MED17/ME17/EDC17 binary.

    This is the entry point for Layer 2 pattern matching.
    Automatically detects gasoline vs diesel layout and adjusts search ranges.
    """
    results = ScanResults()

    # Detect blank/empty flash images (all 0xFF or all 0x00)
    if len(data) >= 0x10000:
        sample = data[:0x10000]
        if all(b == 0xFF for b in sample) or all(b == 0x00 for b in sample):
            return results  # Empty flash image — nothing to scan

    # Detect if this is a diesel binary (cal area at 0x1A0000+)
    # Diesel EDC17 has Bosch blocks starting at 0x180000+
    is_diesel = len(data) >= 0x1C0000 and any(
        data[off:off+4] == b'\x60\x00\x00\x00' or  # Dataset #0 block ID
        data[off:off+4] == b'\x80\x00\x00\x00'      # Variant dataset ID
        for off in (0x180000, 0x1A0000) if off + 4 <= len(data)
    )

    # Step 0: Find MED17 block headers and calibration range
    results.flash_blocks = find_med17_blocks(data)
    results.cal_range = find_cal_range(data)

    # Step 1: Find global registers
    results.global_registers = find_global_registers(data)

    # Step 2: Find speed limiters (works for both gasoline and diesel)
    results.speed_limiters = find_speed_limiter(data)
    results.rev_limiters = find_rev_limiter(data)

    # Step 3: Find torque limiter pairs (gasoline-specific 17-pt stride-16)
    results.torque_limiters = find_torque_limiter_pair(data)

    # Step 3b: Find boost target maps
    results.boost_targets = find_boost_targets(data)

    # Step 3c: Find torque request maps (MDFUE)
    results.torque_request_maps = find_torque_request_map(data)

    # Step 3d: Find lambda enrichment tables
    results.lambda_tables = find_lambda_tables(data)

    # Step 3e: Find ignition timing maps (KFZW family, 12×16)
    results.ignition_maps = find_ignition_maps(data)

    # Step 3f: Find AOUV oil pressure control block
    results.aouv_blocks = find_aouv_oil_pressure(data)

    # Step 3g: Find VVT / cam timing maps (KFNW family, 12×12)
    results.vvt_maps = find_vvt_maps(data)

    # Step 3h: Find rail pressure target maps (KFPRSOL family, 8×16)
    results.rail_pressure_maps = find_rail_pressure_maps(data)

    # Step 4: Find diagnostic switch clusters
    if is_diesel:
        # Diesel cal area starts at 0x1A0000
        results.switch_clusters = find_diagnostic_switch_clusters(
            data, cal_start=0x1A0000, cal_end=0x1FFFFF
        )
        results.dtc_blocks = find_dtc_blocks(
            data, cal_start=0x1A0000, cal_end=0x1FFFFF
        )
    else:
        results.switch_clusters = find_diagnostic_switch_clusters(data)
        results.dtc_blocks = find_dtc_blocks(data)

    # Combine all
    results.all_candidates = (
        results.speed_limiters
        + results.torque_limiters
        + results.torque_request_maps
        + results.boost_targets
        + results.ignition_maps
        + results.vvt_maps
        + results.rail_pressure_maps
        + results.switch_clusters
    )

    return results


def print_scan_results(results: ScanResults) -> str:
    """Format scan results as a human-readable report with FR labels."""
    from tricoretool.fr_database import identify_map_candidate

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
        ("torque_req", results.torque_request_maps, "Torque Request Maps (MDFUE)"),
        ("boost", results.boost_targets, "Boost Target Maps"),
        ("lambda", results.lambda_tables, "Lambda Enrichment Tables"),
        ("ignition", results.ignition_maps, "Ignition Timing Maps (KFZW)"),
        ("vvt", results.vvt_maps, "VVT / Cam Timing Maps (KFNW)"),
        ("rail_pressure", results.rail_pressure_maps, "Rail Pressure Maps (KFPRSOL)"),
        ("aouv", results.aouv_blocks, "AOUV Oil Pressure Control"),
        ("switch", results.switch_clusters, "Diagnostic Switch Clusters"),
    ]:
        lines.append(f"\n{label}: ({len(items)} found)")
        for c in items[:10]:
            # Try FR identification
            fr = identify_map_candidate(
                c.name, c.value_range[0], c.value_range[1], c.size_bytes
            )
            fr_label = f" → {fr.name}" if fr else ""
            lines.append(
                f"  0x{c.offset:06X} [{c.confidence:6s}] "
                f"{c.description}{fr_label}"
            )

    # DTC blocks summary
    if results.dtc_blocks:
        lines.append(f"\nDTC Blocks: ({len(results.dtc_blocks)} found)")
        for blk in results.dtc_blocks[:5]:
            lines.append(
                f"  0x{blk.address:06X} {blk.length} switches, "
                f"{blk.enabled_count} enabled / {blk.disabled_count} disabled"
            )

    lines.append("=" * 60)
    return "\n".join(lines)


# =============================================================================
# MED17 Block Header Parsing (from fanyi3315/bosch-med17-block-reader)
# =============================================================================

@dataclass
class MED17Block:
    """A MED17/ME17 flash block header."""
    offset: int             # File offset
    block_id: int           # Block identifier (0x40=ASW#0, 0x60=CAL, etc.)
    name: str               # Human-readable name
    size: int               # Block size in bytes
    next_sector: int        # PFLASH address of next block (linked list)
    block_end: int          # PFLASH address of block end
    identifier: str         # Software part number string


# MED17 block identifier names
_BLOCK_NAMES = {
    0x10: "Startup",
    0x20: "Tuning Protection",
    0x30: "Customer Block",
    0x40: "ASW #0",
    0x50: "ASW #1",
    0x60: "Dataset (CAL)",
    0x90: "Customer Tuning Protection",
    0xA0: "ASW #2",
    0xC0: "Absolute Constants",
}


def find_med17_blocks(data: bytes) -> list[MED17Block]:
    """
    Parse MED17/ME17 flash block headers from a binary dump.

    Block header structure (from fanyi3315/bosch-med17-block-reader):
      +0x00: blockIdentifier (uint32)
      +0x04: size (uint32)
      +0x08: nextSector (uint32) — PFLASH address of next block
      +0x0C: blockEnd (uint32) — PFLASH address of block end
      +0x10: table1Pointer (uint32)
      +0x14: table2Pointer (uint32)
      +0x18: table1Size (uint8)
      +0x19: table2Size (uint8)
      +0x1A: identifier (18 bytes) — software part number
      +0x2C: numberOfChecksumStructures (uint32)

    Scans at 4KB sector boundaries for valid block headers.
    """
    blocks = []
    for offset in range(0, min(len(data), 0x200000), 0x1000):
        if offset + 48 > len(data):
            break

        block_id = struct.unpack_from("<I", data, offset)[0]
        if block_id not in _BLOCK_NAMES:
            continue

        size = struct.unpack_from("<I", data, offset + 4)[0]
        if size == 0 or size > 0x400000:
            continue

        next_sector = struct.unpack_from("<I", data, offset + 8)[0]
        if next_sector != 0 and not (0x80000000 <= next_sector <= 0x90000000):
            continue

        block_end = struct.unpack_from("<I", data, offset + 12)[0]
        if not (0x80000000 <= block_end <= 0x90000000):
            continue

        ident_bytes = data[offset + 26:offset + 44]
        ident = ''.join(chr(b) if 32 <= b < 127 else '' for b in ident_bytes).strip()

        blocks.append(MED17Block(
            offset=offset,
            block_id=block_id,
            name=_BLOCK_NAMES[block_id],
            size=size,
            next_sector=next_sector,
            block_end=block_end,
            identifier=ident,
        ))

    return blocks


def find_cal_range(data: bytes) -> tuple[int, int]:
    """
    Find the calibration dataset range using MED17 block headers.

    Returns (cal_start, cal_end) from the Dataset block (0x60).
    Falls back to _cal_range() heuristic if no block header found.
    """
    blocks = find_med17_blocks(data)
    for b in blocks:
        if b.block_id == 0x60:  # Dataset (CAL)
            return (b.offset, b.offset + b.size)

    # Fallback to heuristic
    return _cal_range(data)


def scan_frf_blocks(blocks: list) -> "ScanResults":
    """
    Scan decompressed FRF flash blocks for calibration parameters.

    Unlike scan_binary(), searches each block from offset 0 (FRF blocks are
    not mapped to 0x80000000, so the SGO range restriction would miss values
    in the first ~256KB of each block).

    Speed limiter results are post-filtered to one best hit per distinct
    km/h value.  Known market-standard values (192/250/256/260 km/h) are
    promoted from low → medium confidence.  Final list capped at 10.

    Args:
        blocks: list of (block_name: str, data: bytes) tuples.
    """
    _MARKET_VALS = {
        19200,  # 192 km/h  US/ROW
        20000,  # 200 km/h
        21000,  # 210 km/h
        24000,  # 240 km/h
        25000,  # 250 km/h  DE voluntary limit
        25600,  # 256 km/h  EA888 gen3 DE standard
        26000,  # 260 km/h
    }
    _CONF_RANK = {"high": 2, "medium": 1, "low": 0}

    merged = ScanResults()
    all_speed: list[MapCandidate] = []

    for _idx, (block_name, data) in enumerate(blocks):
        if not data:
            continue
        if len(data) >= 0x1000 and (
            all(b == 0xFF for b in data[:0x1000]) or
            all(b == 0x00 for b in data[:0x1000])
        ):
            continue  # blank block

        # Speed limiters — full block, search_start=0
        spd = find_speed_limiter(data, search_start=0, search_end=len(data) - 20)
        for c in spd:
            if c.value_range[0] in _MARKET_VALS and c.confidence == "low":
                c.confidence = "medium"
            c.description = f"[{block_name}+0x{c.offset:06X}] {c.description}"
        all_speed.extend(spd)

        # Rev limiters — full block
        rev = find_rev_limiter(data, search_start=0, search_end=len(data) - 20)
        for c in rev:
            c.description = f"[{block_name}+0x{c.offset:06X}] {c.description}"
        merged.rev_limiters.extend(rev)

        # DTC blocks — DTCBlockInfo objects, no .description attribute
        merged.dtc_blocks.extend(
            find_dtc_blocks(data, cal_start=0, cal_end=len(data))
        )

        # AOUV fingerprint search (no range restriction for FRF mode)
        try:
            fp = struct.pack("<HHHH", 14482, 609, 69, 130)
            pos = 0
            while pos < len(data) - 32:
                pos = data.find(fp, pos)
                if pos == -1:
                    break
                merged.aouv_blocks.append(MapCandidate(
                    "AOUV_OIL_PRESSURE",
                    offset=pos,
                    size_bytes=28,
                    confidence="high",
                    description=(
                        f"[{block_name}+0x{pos:06X}] AOUV oil pressure block"
                    ),
                    encoding="uint16 LE array",
                    value_range=(0, 65535),
                ))
                pos += 2
        except Exception:
            pass

    # Post-filter: one best hit per distinct km/h value
    seen: dict[int, MapCandidate] = {}
    for c in all_speed:
        v = c.value_range[0]
        if v not in seen or (
            _CONF_RANK.get(c.confidence, 0) > _CONF_RANK.get(seen[v].confidence, 0)
        ):
            seen[v] = c

    def _sort_key(c: MapCandidate) -> tuple:
        v = c.value_range[0]
        return (0 if v in _MARKET_VALS else 1, -v)

    merged.speed_limiters = sorted(seen.values(), key=_sort_key)[:10]
    return merged

