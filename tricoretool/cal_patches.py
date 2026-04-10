"""
Lambda/O2 sensor and DTC patch framework for Bosch MED17/ME17 ECUs.

Handles:
  - Post-catalyst lambda sensor deactivation
  - Catalyst monitor disable (P0420/P0430 prevention)
  - Selective DTC masking
  - Lambda heater circuit monitor disable

All patches are variant-specific. Addresses come from DAMOS/A2L definitions
or community-confirmed calibration offsets.

WARNING: O2/cat delete patches are intended for motorsport and off-road use
only. Removing emissions equipment is illegal for road use in most
jurisdictions. Know your local laws.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class PatchType(Enum):
    """Classification of calibration patches."""
    LAMBDA_OFF = "lambda_off"             # Post-cat lambda sensor disable
    CAT_MONITOR_OFF = "cat_monitor_off"   # Catalyst efficiency monitor disable
    DTC_OFF = "dtc_off"                   # Specific DTC disable
    LAMBDA_HEATER_OFF = "heater_off"      # Lambda heater circuit monitor disable
    SAI_OFF = "sai_off"                   # Secondary Air Injection disable
    EGR_OFF = "egr_off"                   # EGR valve disable (diesel/some petrol)
    SPEED_LIMIT_OFF = "vmax_off"          # Vehicle speed limiter removal
    REV_LIMIT = "rev_limit"              # Rev limiter modification
    TORQUE_LIMIT = "torque_limit"        # Torque limiter modification
    BOOST_LIMIT = "boost_limit"          # Boost pressure limit modification
    LAUNCH_CONTROL = "launch_control"    # Launch control activation/modification


@dataclass
class CalPatch:
    """A single calibration patch — one byte or multi-byte modification."""
    name: str
    patch_type: PatchType
    offset: int             # Offset within the flash dump
    size: int               # Number of bytes (typically 1, 2, or 4)
    original_value: int     # Expected original value (for validation)
    patched_value: int      # Value to write for the patch
    description: str = ""
    confirmed: bool = False  # Has this been validated?

    def validate_original(self, data: bytes) -> bool:
        """Check if the original value matches the data at the patch offset."""
        if self.offset < 0 or self.offset + self.size > len(data):
            return False
        if self.size == 1:
            return data[self.offset] == self.original_value
        elif self.size == 2:
            val = int.from_bytes(data[self.offset:self.offset + 2], "little")
            return val == self.original_value
        elif self.size == 4:
            val = int.from_bytes(data[self.offset:self.offset + 4], "little")
            return val == self.original_value
        return False

    def apply(self, data: bytearray) -> bool:
        """
        Apply the patch to the data.

        Returns True if applied successfully.
        Raises ValueError if the original value doesn't match.
        """
        if not self.confirmed:
            raise ValueError(
                f"Patch '{self.name}' is UNCONFIRMED. "
                "Do not apply without manual verification."
            )
        if not self.validate_original(bytes(data)):
            raise ValueError(
                f"Original value mismatch at 0x{self.offset:06X}: "
                f"expected 0x{self.original_value:X}, "
                f"got 0x{int.from_bytes(data[self.offset:self.offset+self.size], 'little'):X}"
            )
        if self.size == 1:
            data[self.offset] = self.patched_value & 0xFF
        elif self.size == 2:
            data[self.offset:self.offset + 2] = (self.patched_value & 0xFFFF).to_bytes(2, "little")
        elif self.size == 4:
            data[self.offset:self.offset + 4] = (self.patched_value & 0xFFFFFFFF).to_bytes(4, "little")
        return True


@dataclass
class PatchSet:
    """A collection of patches that should be applied together."""
    name: str
    description: str
    variant: str            # ECU variant this applies to (e.g. "MED17.5")
    sw_version: str         # Software version string this is validated against
    patches: list[CalPatch] = field(default_factory=list)
    confirmed: bool = False

    def apply_all(self, data: bytearray) -> int:
        """Apply all patches. Returns count of patches applied."""
        count = 0
        for patch in self.patches:
            if patch.apply(data):
                count += 1
        return count


# =============================================================================
# Common DTC codes relevant to lambda/cat patches
# =============================================================================

COMMON_DTCS = {
    "P0420": "Catalyst System Efficiency Below Threshold (Bank 1)",
    "P0430": "Catalyst System Efficiency Below Threshold (Bank 2)",
    "P0140": "O2 Sensor No Activity Detected (Bank 1, Sensor 2)",
    "P0160": "O2 Sensor No Activity Detected (Bank 2, Sensor 2)",
    "P0141": "O2 Sensor Heater Circuit (Bank 1, Sensor 2)",
    "P0161": "O2 Sensor Heater Circuit (Bank 2, Sensor 2)",
    "P0138": "O2 Sensor Circuit High Voltage (Bank 1, Sensor 2)",
    "P0158": "O2 Sensor Circuit High Voltage (Bank 2, Sensor 2)",
    "P0139": "O2 Sensor Circuit Slow Response (Bank 1, Sensor 2)",
    "P0159": "O2 Sensor Circuit Slow Response (Bank 2, Sensor 2)",
    "P0401": "EGR Flow Insufficient",
    "P0402": "EGR Flow Excessive",
    "P2002": "DPF Efficiency Below Threshold (diesel)",
    "P2463": "DPF Soot Accumulation (diesel)",
}


# =============================================================================
# Patch database (placeholder entries — need SW-specific address confirmation)
# =============================================================================

# Example from ecuedit.com community data (one specific MED17 SW version):
# Lambda Sensor Deactivation #1:  0x55960  (1×1, 1=on 0=off)
# Lambda Sensor Deactivation #2:  0x55961  (1×1, 1=on 0=off)
# Catalytic Converter Diagnosis:  0x55965  (1×1, 1=on 0=off)
# Lambda Sensor Deactivation #1:  0x55972  (1×1, 1=on 0=off)
#
# WARNING: These are for ONE specific SW version and are NOT universally
# applicable. Different SW versions have different addresses.

PATCH_SETS: dict[str, PatchSet] = {
    # Placeholder — real patches need SW-specific validation
    "EXAMPLE_MED17_LAMBDA_OFF": PatchSet(
        name="Lambda/Cat Off (EXAMPLE)",
        description="Post-cat lambda deactivation + P0420 off. "
                    "EXAMPLE ONLY — addresses are from one specific SW version.",
        variant="MED17.x",
        sw_version="EXAMPLE_DO_NOT_USE",
        patches=[
            CalPatch(
                "Lambda Sensor 2 Deactivation",
                PatchType.LAMBDA_OFF,
                offset=0x55960,  # EXAMPLE — variant specific!
                size=1,
                original_value=0x01,
                patched_value=0x00,
                description="Disable post-cat lambda sensor (Bank 1)",
                confirmed=False,  # UNCONFIRMED
            ),
            CalPatch(
                "Cat Monitor Deactivation",
                PatchType.CAT_MONITOR_OFF,
                offset=0x55965,  # EXAMPLE — variant specific!
                size=1,
                original_value=0x01,
                patched_value=0x00,
                description="Disable catalyst efficiency monitoring",
                confirmed=False,  # UNCONFIRMED
            ),
        ],
        confirmed=False,
    ),
}


# =============================================================================
# Patch discovery helpers
# =============================================================================

def scan_for_codeword_switches(data: bytes, search_byte: int = 0x01,
                                window: int = 16) -> list[int]:
    """
    Scan for clusters of single-byte on/off switches (0x01) that look like
    diagnostic enable flags.

    This is a heuristic — look for groups of 0x00/0x01 bytes in the
    calibration area that could be feature enable/disable codewords.

    Returns offsets of candidate switch clusters.
    """
    candidates = []
    i = 0
    while i < len(data) - window:
        chunk = data[i:i + window]
        # Count bytes that are 0x00 or 0x01
        switch_count = sum(1 for b in chunk if b in (0x00, 0x01))
        # If most of the window is 0/1 switches, it's a candidate
        if switch_count >= window * 0.75:
            candidates.append(i)
            i += window  # Skip past this cluster
        else:
            i += 1
    return candidates

# =================================================================
# Write-back patch functions (scanner-based, context fingerprint)
# =================================================================


import struct
from tricoretool.scanner import find_speed_limiter, find_rev_limiter


@dataclass
class CalPatchResult:
    """Result of a calibration patch operation."""
    success: bool
    map_name: str
    address: int
    old_value: float
    new_value: float
    bytes_changed: int
    description: str


def patch_speed_limiter(data: bytearray, target_kmh: float) -> CalPatchResult:
    """Set speed limiter to target_kmh using context fingerprint detection."""
    hits = find_speed_limiter(bytes(data))
    ctx_hits = [h for h in hits if "context fingerprint" in h.description]
    
    if not ctx_hits:
        return CalPatchResult(
            success=False, map_name="SPEED_LIMITER", address=0,
            old_value=0, new_value=target_kmh, bytes_changed=0,
            description="No speed limiter found by context fingerprint"
        )
    
    h = ctx_hits[0]
    old_raw = struct.unpack_from("<H", data, h.offset)[0]
    old_kmh = old_raw / 100.0
    new_raw = max(0, min(65535, int(target_kmh * 100)))
    struct.pack_into("<H", data, h.offset, new_raw)
    
    return CalPatchResult(
        success=True, map_name="SPEED_LIMITER", address=h.offset,
        old_value=old_kmh, new_value=new_raw / 100.0, bytes_changed=2,
        description=f"Speed limiter: {old_kmh:.1f} -> {new_raw/100:.1f} km/h @ 0x{h.offset:06X}"
    )


def patch_rev_limiter(data: bytearray, target_rpm: int) -> CalPatchResult:
    """Set rev limiter to target_rpm using context fingerprint detection."""
    hits = find_rev_limiter(bytes(data))
    confirmed = [h for h in hits if h.confidence == "confirmed"]
    
    if not confirmed:
        return CalPatchResult(
            success=False, map_name="REV_LIMITER", address=0,
            old_value=0, new_value=target_rpm, bytes_changed=0,
            description="No rev limiter found by context fingerprint"
        )
    
    h = confirmed[0]
    old_rpm = struct.unpack_from("<H", data, h.offset)[0]
    target_rpm = max(3000, min(9999, target_rpm))
    
    bytes_changed = 0
    for i in range(0, 16, 2):
        addr = h.offset + i
        if addr + 2 > len(data): break
        val = struct.unpack_from("<H", data, addr)[0]
        if val == old_rpm:
            struct.pack_into("<H", data, addr, target_rpm)
            bytes_changed += 2
        else:
            break
    
    return CalPatchResult(
        success=True, map_name="REV_LIMITER", address=h.offset,
        old_value=old_rpm, new_value=target_rpm, bytes_changed=bytes_changed,
        description=f"Rev limiter: {old_rpm} -> {target_rpm} RPM @ 0x{h.offset:06X} ({bytes_changed//2} copies)"
    )


SPEED_PRESETS = {
    "VMAX_250": 250.0,
    "VMAX_275": 275.0,
    "VMAX_300": 300.0,
    "VMAX_OFF": 655.35,
}

REV_PRESETS = {
    "REV_7200": 7200,
    "REV_7500": 7500,
    "REV_8000": 8000,
    "REV_8500": 8500,
}


def list_cal_patches() -> dict:
    patches = {}
    for name, val in SPEED_PRESETS.items():
        patches[name] = f"Speed limiter -> {val:.1f} km/h"
    for name, val in REV_PRESETS.items():
        patches[name] = f"Rev limiter -> {val} RPM"
    return patches


def apply_cal_preset(data: bytearray, preset_name: str) -> CalPatchResult:
    if preset_name in SPEED_PRESETS:
        return patch_speed_limiter(data, SPEED_PRESETS[preset_name])
    elif preset_name in REV_PRESETS:
        return patch_rev_limiter(data, REV_PRESETS[preset_name])
    else:
        return CalPatchResult(
            success=False, map_name="UNKNOWN", address=0,
            old_value=0, new_value=0, bytes_changed=0,
            description=f"Unknown preset: {preset_name}"
        )
