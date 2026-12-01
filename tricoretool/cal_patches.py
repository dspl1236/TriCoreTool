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


# =============================================================================
# Context-fingerprint based calibration patches (v0.3.0+)
# =============================================================================

def set_speed_limiter(data: bytearray, target_kmh: float):
    """
    Set the speed limiter to a specific value in km/h.
    Uses context-fingerprint detection — works across all firmware versions.
    Returns (success: bool, description: str, address: int, old_kmh: float).
    """
    import struct as _struct

    from tricoretool.scanner import find_speed_limiter as _fsl
    
    hits = _fsl(bytes(data))
    ctx = [h for h in hits if "context fingerprint" in h.description]
    if not ctx:
        return False, "No speed limiter found via context fingerprint", 0, 0.0
    
    h = ctx[0]
    old_raw = _struct.unpack_from("<H", data, h.offset)[0]
    old_kmh = old_raw / 100.0
    new_raw = int(round(target_kmh * 100))
    if new_raw < 0 or new_raw > 65535:
        return False, f"Target {target_kmh} km/h out of uint16 range", 0, 0.0
    
    _struct.pack_into("<H", data, h.offset, new_raw)
    return True, f"Speed limiter: {old_kmh:.1f} → {target_kmh:.1f} km/h", h.offset, old_kmh


def set_rev_limiter(data: bytearray, target_rpm: int):
    """
    Set the rev limiter to a specific RPM value.
    Uses context-fingerprint detection. Patches all consecutive identical values.
    Returns (success: bool, description: str, address: int, old_rpm: int).
    """
    import struct as _struct

    from tricoretool.scanner import find_rev_limiter as _frl
    
    hits = _frl(bytes(data))
    confirmed = [h for h in hits if h.confidence == "confirmed"]
    if not confirmed:
        return False, "No rev limiter found via context fingerprint", 0, 0
    
    h = confirmed[0]
    old_rpm = _struct.unpack_from("<H", data, h.offset)[0]
    if target_rpm < 3000 or target_rpm > 10000:
        return False, f"Target {target_rpm} RPM out of safe range (3000-10000)", 0, 0
    
    # Patch all consecutive identical values
    addr = h.offset
    count = 0
    while addr < len(data) - 2:
        v = _struct.unpack_from("<H", data, addr)[0]
        if v == old_rpm:
            _struct.pack_into("<H", data, addr, target_rpm)
            count += 1
            addr += 2
        else:
            break
    
    return True, f"Rev limiter: {old_rpm} → {target_rpm} RPM ({count} values)", h.offset, old_rpm


def locate_torque_request(data: bytes) -> dict | None:
    """
    Pick the torque request map (MDFUE) whose WOT column a tune should change.

    Prefers the map whose WOT column holds a torque limiter that has a
    matching MoF ("monitoring") shadow copy elsewhere in the calibration: that
    pair is the real request limit, and both copies must be changed together
    or the ECU's plausibility check can trip limp mode. On 06J906026AF the
    largest map (0x05879E, 410 Nm) is not it; the pair is 0x04056C/0x05AB40
    at 330 Nm. Without such a pair, falls back to the largest map.

    Returns None if there is no torque request map, else a dict with:
      offset, rows, stride, wot_col, old_raw: the chosen map
      addrs:  WOT-column addresses holding old_raw (map rows + pair points)
      shadow: MoF shadow address list (same order as addrs), or None
    """
    import re
    import struct as _struct

    from tricoretool.scanner import find_torque_limiter_pair as _fpair
    from tricoretool.scanner import find_torque_request_map as _ftrq

    hits = _ftrq(bytes(data))
    if not hits:
        return None

    pairs = []
    for c in _fpair(bytes(data)):
        m = re.search(r"MoF shadow at 0x([0-9A-Fa-f]+)", c.description)
        if c.name == "TORQUE_LIMITER_PRIMARY" and m:
            pairs.append((c.offset, int(m.group(1), 16)))

    def parse(h):
        m = re.search(r"(\d+)x(\d+).*stride=(\d+).*col (\d+) = ", h.description)
        return (int(m.group(1)), int(m.group(3)), int(m.group(4))) if m else None

    def u16(a):
        return _struct.unpack_from("<H", data, a)[0] if 0 <= a <= len(data) - 2 else None

    chosen = None
    for h in hits:
        dims = parse(h)
        if dims is None:
            continue
        rows, stride, wot_col = dims
        col = [h.offset + wot_col * 2 + r * stride for r in range(rows)]
        for prim, shadow in pairs:
            points = [prim + 16 * k for k in range(17)]
            if stride == 16 and set(points) & set(col):
                chosen = (h, rows, stride, wot_col, col + points, shadow - prim)
                break
        if chosen:
            break

    if chosen is None:
        h = hits[0]
        dims = parse(h)
        if dims is None:
            return None
        rows, stride, wot_col = dims
        col = [h.offset + wot_col * 2 + r * stride for r in range(rows)]
        chosen = (h, rows, stride, wot_col, col, None)

    h, rows, stride, wot_col, cand, delta = chosen
    old_raw = u16(h.offset + wot_col * 2)
    addrs = sorted(a for a in set(cand) if u16(a) == old_raw)
    shadow = None
    if delta is not None:
        shadow = [a + delta for a in addrs]
        # Only mirror where the shadow really holds the same value
        keep = [k for k, s in enumerate(shadow) if u16(s) == old_raw]
        addrs = [addrs[k] for k in keep]
        shadow = [shadow[k] for k in keep]
    return {"offset": h.offset, "rows": rows, "stride": stride,
            "wot_col": wot_col, "old_raw": old_raw,
            "addrs": addrs, "shadow": shadow}


def set_torque_request(data: bytearray, target_nm: float):
    """
    Set the WOT torque request limit in the MDFUE torque map, and its MoF
    shadow copy when one is found (see ``locate_torque_request``).
    This is what Stage 1 tunes modify (e.g., 330→420 Nm for CCTA).
    Returns (success: bool, description: str, address: int, old_nm: float).
    """
    import struct as _struct

    loc = locate_torque_request(bytes(data))
    if loc is None:
        return False, "No torque request map found", 0, 0.0

    new_raw = int(round(target_nm * 10))
    if not 0 <= new_raw <= 0xFFFF:
        return False, f"Torque {target_nm} Nm out of range", 0, 0.0
    old_raw = loc["old_raw"]
    for a in loc["addrs"]:
        _struct.pack_into("<H", data, a, new_raw)
    for a in loc["shadow"] or ():
        _struct.pack_into("<H", data, a, new_raw)

    n = len(loc["addrs"])
    if loc["shadow"]:
        where = f"{n} rows + MoF shadow at 0x{loc['shadow'][0]:06X}"
    else:
        where = f"{n} rows; no MoF shadow copy found, check the backup limit"
    return (True, f"Torque request: {old_raw/10:.1f} → {target_nm:.1f} Nm ({where})",
            loc["offset"], old_raw / 10.0)


def set_boost_target(data: bytearray, target_mbar: int):
    """
    Scale the primary boost request map (KF_LDRSOLL / LDRREQ) to a new peak.

    Applies proportional scaling: each cell = cell * (target / old_peak).
    Only affects turbo boost maps (peak > 1100 mbar).

    Args:
        data: Mutable binary data
        target_mbar: Desired peak boost pressure in mbar (1200-4000)

    Returns (success: bool, description: str, address: int, old_peak: int).
    """
    import struct as _struct

    from tricoretool.scanner import find_boost_targets as _fbt

    hits = _fbt(bytes(data))
    turbo = [h for h in hits if h.confidence == "high"]
    if not turbo:
        turbo = hits  # Fall back to medium confidence
    if not turbo:
        return False, "No boost target map found", 0, 0

    h = turbo[0]
    n_pts = h.size_bytes // 2

    # Read current values
    old_vals = [_struct.unpack_from("<H", data, h.offset + i * 2)[0] for i in range(n_pts)]
    old_peak = max(old_vals)

    if old_peak < 1100:
        return False, f"Peak {old_peak} mbar too low (NA engine?), skipping", h.offset, old_peak

    if target_mbar < 1200 or target_mbar > 4000:
        return False, f"Target {target_mbar} mbar out of safe range (1200-4000)", 0, 0

    # Proportional scaling
    scale = target_mbar / old_peak
    count = 0
    for i in range(n_pts):
        old_v = old_vals[i]
        new_v = int(round(old_v * scale))
        new_v = max(800, min(new_v, 4000))  # Clamp
        _struct.pack_into("<H", data, h.offset + i * 2, new_v)
        if new_v != old_v:
            count += 1

    return True, f"Boost target: {old_peak} → {target_mbar} mbar ({count}/{n_pts} cells scaled)", h.offset, old_peak


# Registry of all available calibration patches
AVAILABLE_PATCHES = {
    "SPEED_LIMITER": {
        "function": set_speed_limiter,
        "description": "Set vehicle speed limiter (VMAX)",
        "parameter": "km/h (e.g. 250.0)",
        "verified": ["MED17.5", "ME17.5.6", "MED17.1", "MED17.1.62"],
    },
    "REV_LIMITER": {
        "function": set_rev_limiter,
        "description": "Set engine rev limiter",
        "parameter": "RPM (e.g. 7500)",
        "verified": ["MED17.5", "ME17.5.6", "MED17.1", "MED17.1.62"],
    },
    "TORQUE_REQUEST": {
        "function": set_torque_request,
        "description": "Set WOT torque request limit (MDFUE)",
        "parameter": "Nm (e.g. 420.0)",
        "verified": ["MED17.5", "ME17.5.6"],
    },
    "BOOST_TARGET": {
        "function": set_boost_target,
        "description": "Modify boost request map (KF_LDRSOLL)",
        "parameter": "target peak mbar (e.g. 2800)",
        "verified": ["MED17.5", "ME17.5.6", "MED17.1"],
    },
}


