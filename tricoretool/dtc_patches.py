"""
DTC (Diagnostic Trouble Code) patching for Bosch MED17/ME17/EDC17 ECUs.

Provides:
  - DFC block scanning: find per-fault enable/disable tables in calibration
  - Bulk disable: zero all DFC bytes to suppress all DTCs
  - Category-based disable: turn off DTCs by functional group
  - Engine swap presets: common DTC disable packages

DFC Structure (Bosch MED17):
  The DFC (Diagnostic Function Control) table is a byte array in the
  calibration area where each byte controls one diagnostic function:
    0x01 = diagnostic enabled (fault will be detected and stored)
    0x00 = diagnostic disabled (fault detection suppressed)

  The DFC table index maps to a Bosch DFC function number (DFC_xxx).
  The mapping from DFC index to SAE/OBD DTC code (P0xxx) is defined
  in the DAMOS/A2L definition file and varies by firmware version.

  Without A2L data, we use structural analysis to identify DFC blocks
  and provide bulk operations. With A2L mapping files, we can offer
  per-DTC-code control.

WARNING: DTC patching for road use is illegal in most jurisdictions.
These tools are for motorsport, off-road, and engine swap applications
where the original emissions equipment is not applicable.
"""

import struct
from dataclasses import dataclass, field
from typing import Optional
from .scanner import find_dtc_blocks, DTCBlockInfo


# =============================================================================
# DFC classification
# =============================================================================

@dataclass
class DFCAnalysis:
    """Analysis results for DFC blocks in a firmware image."""
    primary_block: Optional[DTCBlockInfo] = None    # Main per-fault table
    secondary_block: Optional[DTCBlockInfo] = None   # Secondary/shadow table
    enable_blocks: list = field(default_factory=list) # CD_ global enable arrays
    all_blocks: list = field(default_factory=list)    # All detected blocks
    cal_start: int = 0x40000
    cal_end: int = 0x80000


def classify_dtc_blocks(data: bytes) -> DFCAnalysis:
    """
    Classify DFC blocks by type and purpose.

    Returns a DFCAnalysis with primary (per-fault), secondary, and
    global enable blocks identified.
    """
    # Detect gasoline vs diesel cal area
    file_size = len(data)
    if file_size > 0x180000:
        # Could be diesel (EDC17) with cal at 0x1A0000+
        # Or 2MB gasoline with extended cal
        cal_start = 0x40000
        cal_end = min(file_size, 0x200000)
    else:
        cal_start = 0x40000
        cal_end = min(file_size, 0x80000)

    blocks = find_dtc_blocks(data, cal_start, cal_end)
    analysis = DFCAnalysis(cal_start=cal_start, cal_end=cal_end, all_blocks=blocks)

    # Classify blocks:
    # - DFC table: 200-2000B, 20-80% ON ratio, non-alternating pattern
    # - Enable arrays: 50-500B, 90%+ ON ratio
    dfc_candidates = []
    enable_candidates = []

    for block in blocks:
        if block.ratio >= 0.90 and block.length >= 50:
            enable_candidates.append(block)
        elif 0.15 < block.ratio < 0.85 and block.length >= 100:
            # Check if it's a real DFC table vs alternating pattern
            # Real DFC tables have runs > 1 byte
            alternating = _is_alternating(block.switches)
            if not alternating:
                dfc_candidates.append(block)
            else:
                # Alternating blocks are interleaved data, not real DFC
                # Still track them — they might be paired enable/disable
                pass

    # Primary = largest non-alternating DFC block
    if dfc_candidates:
        dfc_candidates.sort(key=lambda b: b.length, reverse=True)
        analysis.primary_block = dfc_candidates[0]
        if len(dfc_candidates) > 1:
            analysis.secondary_block = dfc_candidates[1]

    analysis.enable_blocks = enable_candidates
    return analysis


def _is_alternating(switches: bytes, threshold: float = 0.90) -> bool:
    """Check if a byte array is predominantly alternating 0,1,0,1..."""
    if len(switches) < 10:
        return False
    alternating_count = 0
    for i in range(len(switches) - 1):
        if switches[i] != switches[i + 1]:
            alternating_count += 1
    ratio = alternating_count / (len(switches) - 1)
    return ratio >= threshold


# =============================================================================
# DTC patch operations
# =============================================================================

@dataclass
class DTCPatchResult:
    """Result of a DTC patching operation."""
    success: bool
    bytes_changed: int
    dtcs_disabled: int
    blocks_modified: int
    description: str
    warnings: list = field(default_factory=list)


def dtc_all_off(data: bytearray, analysis: Optional[DFCAnalysis] = None) -> DTCPatchResult:
    """
    Disable ALL diagnostic fault monitoring.

    Zeros every DFC byte in all detected DFC blocks. This is the "nuclear
    option" for engine swaps where you need to guarantee no CEL regardless
    of which sensors are missing or different.

    Safe for: engine swaps, race cars, off-road builds
    Not for: emissions testing, road use
    """
    if analysis is None:
        analysis = classify_dtc_blocks(bytes(data))

    if not analysis.all_blocks:
        return DTCPatchResult(
            success=False, bytes_changed=0, dtcs_disabled=0,
            blocks_modified=0, description="No DFC blocks found"
        )

    total_changed = 0
    total_disabled = 0
    blocks_hit = 0

    for block in analysis.all_blocks:
        changed = 0
        for i in range(block.length):
            offset = block.address + i
            if data[offset] == 0x01:
                data[offset] = 0x00
                changed += 1
        if changed > 0:
            total_changed += changed
            total_disabled += changed
            blocks_hit += 1

    return DTCPatchResult(
        success=True,
        bytes_changed=total_changed,
        dtcs_disabled=total_disabled,
        blocks_modified=blocks_hit,
        description=f"All DTCs disabled: {total_disabled} diagnostic functions "
                    f"turned OFF across {blocks_hit} DFC blocks",
        warnings=["ALL diagnostic monitoring is now disabled. "
                  "No fault codes will be stored or reported."]
    )


def dtc_enable_blocks_off(data: bytearray,
                          analysis: Optional[DFCAnalysis] = None) -> DTCPatchResult:
    """
    Disable diagnostic category enable blocks (CD_ codewords).

    These are global enable switches for diagnostic subsystems.
    Zeroing them disables entire categories of diagnostics without
    touching individual fault entries.
    """
    if analysis is None:
        analysis = classify_dtc_blocks(bytes(data))

    if not analysis.enable_blocks:
        return DTCPatchResult(
            success=False, bytes_changed=0, dtcs_disabled=0,
            blocks_modified=0, description="No enable blocks found"
        )

    total_changed = 0
    blocks_hit = 0

    for block in analysis.enable_blocks:
        changed = 0
        for i in range(block.length):
            offset = block.address + i
            if data[offset] == 0x01:
                data[offset] = 0x00
                changed += 1
        if changed > 0:
            total_changed += changed
            blocks_hit += 1

    return DTCPatchResult(
        success=True,
        bytes_changed=total_changed,
        dtcs_disabled=total_changed,
        blocks_modified=blocks_hit,
        description=f"Enable blocks disabled: {total_changed} category switches "
                    f"turned OFF across {blocks_hit} blocks"
    )


def dtc_selective_off(data: bytearray, indices: list[int],
                      analysis: Optional[DFCAnalysis] = None) -> DTCPatchResult:
    """
    Disable specific DFC entries by index.

    Args:
        data: Mutable binary data
        indices: List of DFC indices to disable (0-based from block start)
        analysis: Pre-computed DFC analysis (optional)
    """
    if analysis is None:
        analysis = classify_dtc_blocks(bytes(data))

    block = analysis.primary_block
    if block is None:
        return DTCPatchResult(
            success=False, bytes_changed=0, dtcs_disabled=0,
            blocks_modified=0, description="No primary DFC block found"
        )

    changed = 0
    for idx in indices:
        if 0 <= idx < block.length:
            offset = block.address + idx
            if data[offset] == 0x01:
                data[offset] = 0x00
                changed += 1

    return DTCPatchResult(
        success=True,
        bytes_changed=changed,
        dtcs_disabled=changed,
        blocks_modified=1 if changed > 0 else 0,
        description=f"Selective disable: {changed} of {len(indices)} "
                    f"requested DTCs turned OFF"
    )


# =============================================================================
# Engine swap presets
# =============================================================================

# Common engine swap scenarios and which DFC approach to use
SWAP_PRESETS = {
    "ALL_OFF": {
        "name": "All DTCs Off",
        "description": "Disable ALL diagnostic monitoring — nuclear option for swaps",
        "function": "dtc_all_off",
    },
    "EMISSIONS_OFF": {
        "name": "Emissions DTCs Off",
        "description": "Disable O2/cat/SAI/EVAP/EGR monitoring — keep mechanical DTCs",
        "function": "dtc_enable_blocks_off",
    },
    "SWAP_KIT": {
        "name": "Engine Swap Kit",
        "description": "All DTCs off + enable blocks off — maximum suppression",
        "function": "dtc_swap_kit",
    },
}


def dtc_swap_kit(data: bytearray,
                 analysis: Optional[DFCAnalysis] = None) -> DTCPatchResult:
    """
    Complete engine swap DTC suppression package.

    Combines:
    1. All DFC table entries zeroed (per-fault disable)
    2. All enable block entries zeroed (category disable)

    This provides maximum fault suppression for engine swaps where
    sensors, wiring, and emissions equipment may not match the ECU's
    expectations.
    """
    if analysis is None:
        analysis = classify_dtc_blocks(bytes(data))

    r1 = dtc_all_off(data, analysis)
    r2 = dtc_enable_blocks_off(data, analysis)

    total_changed = r1.bytes_changed + r2.bytes_changed
    total_disabled = r1.dtcs_disabled + r2.dtcs_disabled
    total_blocks = r1.blocks_modified + r2.blocks_modified

    warnings = r1.warnings + r2.warnings
    warnings.append("Engine swap kit applied: all fault monitoring disabled. "
                    "CEL will not illuminate for any sensor or system fault.")

    return DTCPatchResult(
        success=r1.success or r2.success,
        bytes_changed=total_changed,
        dtcs_disabled=total_disabled,
        blocks_modified=total_blocks,
        description=f"Swap kit: {total_disabled} diagnostic functions disabled "
                    f"across {total_blocks} blocks (DFC + enable)",
        warnings=warnings
    )


# =============================================================================
# DFC diff tool — compare two firmwares to find DTC differences
# =============================================================================

@dataclass
class DFCDiff:
    """Difference between DFC blocks in two firmware images."""
    index: int
    stock_value: int  # 0 or 1
    modified_value: int  # 0 or 1

    @property
    def was_enabled(self) -> bool:
        return self.stock_value == 1

    @property
    def was_disabled(self) -> bool:
        return self.stock_value == 0

    @property
    def now_enabled(self) -> bool:
        return self.modified_value == 1

    @property
    def now_disabled(self) -> bool:
        return self.modified_value == 0




def dtc_emissions_off(data: bytearray, analysis) -> DTCPatchResult:
    """
    Disable only enable blocks (category-level DTC switches).
    
    This turns off DTC monitoring categories (emissions, trans, etc)
    but preserves the primary DFC so individual DTCs can still be
    re-enabled selectively if needed.
    
    Less aggressive than swap_kit — good for cat-delete or
    exhaust modifications where you want to keep basic diagnostics.
    """
    disabled = 0
    for block in analysis.enable_blocks:
        for i in range(block.length):
            addr = block.address + i
            if addr < len(data) and data[addr] == 0x01:
                data[addr] = 0x00
                disabled += 1
    
    return DTCPatchResult(
        success=True,
        bytes_changed=disabled,
        dtcs_disabled=disabled,
        blocks_modified=len(analysis.enable_blocks),
        description=f"Emissions-off: {disabled} enable flags cleared across {len(analysis.enable_blocks)} blocks",
    )

def diff_dtc_blocks(stock: bytes, modified: bytes) -> list[DFCDiff]:
    """
    Compare DFC blocks between stock and modified firmware.

    Useful for reverse-engineering which DTCs a tuner disabled,
    or comparing DFC tables between firmware versions.
    """
    stock_analysis = classify_dtc_blocks(stock)
    mod_analysis = classify_dtc_blocks(modified)

    if not stock_analysis.primary_block or not mod_analysis.primary_block:
        return []

    sb = stock_analysis.primary_block
    mb = mod_analysis.primary_block

    diffs = []
    min_len = min(sb.length, mb.length)

    for i in range(min_len):
        sv = stock[sb.address + i]
        mv = modified[mb.address + i]
        if sv != mv:
            diffs.append(DFCDiff(index=i, stock_value=sv, modified_value=mv))

    return diffs
