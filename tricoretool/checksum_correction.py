"""
Checksum correction for MED17/ME17/EDC17 firmware — powered by ConnorHowell's
medc17-checksum-tool (MIT license).

Wraps the MEDC17BinaryParser to provide:
  - Block discovery and validation
  - Two-pass correction (ADD32/ADD16 → CRC32 with RSA signature forging)
  - CVN (Calibration Verification Number) calculation and correction
  - Integration with TriCoreTool's PatchEngine

Reference: github.com/ConnorHowell/medc17-checksum-tool
"""

import sys
import struct
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

# Add ConnorHowell's tool to path
_MEDC17_PATH = Path(__file__).parent.parent.parent / "medc17-checksum-tool"
if _MEDC17_PATH.exists() and str(_MEDC17_PATH) not in sys.path:
    sys.path.insert(0, str(_MEDC17_PATH))


@dataclass
class ChecksumStatus:
    """Result of checksum verification/correction."""
    total_blocks: int = 0
    total_structures: int = 0
    valid_before: int = 0
    corrected: int = 0
    failed: int = 0
    valid_after: int = 0
    output_path: str = ""
    details: list = None

    def __post_init__(self):
        if self.details is None:
            self.details = []

    @property
    def all_valid(self) -> bool:
        return self.valid_after == self.total_structures


def verify_checksums(data: bytes) -> ChecksumStatus:
    """
    Verify all checksums in a MED17/ME17/EDC17 binary.

    Returns ChecksumStatus with validation results.
    """
    try:
        from main import MEDC17BinaryParser
    except ImportError:
        return ChecksumStatus(details=["medc17-checksum-tool not found"])

    import tempfile, os
    # Write data to temp file (parser needs a file path)
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as f:
        f.write(data)
        tmp_path = f.name

    try:
        parser = MEDC17BinaryParser(tmp_path)
        parser.data = data  # Skip file I/O

        # Suppress rich output
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            parser.find_bosch_blocks()
            parser.validate_all_checksums()

        status = ChecksumStatus(
            total_blocks=len(parser.bosch_blocks),
        )

        algo_names = {0: "CRC32", 1: "ADD32", 0x10: "ADD16"}

        for block in parser.bosch_blocks:
            for cs in block.checksum_structures:
                status.total_structures += 1
                algo = algo_names.get(cs.cs_algorithm, f"0x{cs.cs_algorithm:02X}")

                if cs.is_valid:
                    status.valid_before += 1
                    status.details.append(
                        f"✓ {algo} 0x{cs.cs_start:08X}-0x{cs.cs_end:08X}"
                    )
                elif cs.is_valid is False:
                    status.details.append(
                        f"✗ {algo} 0x{cs.cs_start:08X}-0x{cs.cs_end:08X} "
                        f"(calc=0x{cs.calculated_checksum:08X})"
                    )
                else:
                    status.details.append(
                        f"? {algo} 0x{cs.cs_start:08X}-0x{cs.cs_end:08X} (unknown algo)"
                    )

        status.valid_after = status.valid_before
        return status

    finally:
        os.unlink(tmp_path)


def correct_checksums(data: bytearray, output_path: str = "") -> ChecksumStatus:
    """
    Correct all checksums in a MED17/ME17/EDC17 binary.

    Two-pass algorithm:
      1. Correct ADD32 and ADD16 checksums (simple arithmetic)
      2. Correct CRC32 checksums (RIPEMD-160 + Bleichenbacher RSA + GF(2) solve)

    Args:
        data: Mutable binary data (bytearray)
        output_path: Optional path to save corrected binary

    Returns ChecksumStatus with correction results.
    """
    try:
        from main import MEDC17BinaryParser
    except ImportError:
        return ChecksumStatus(details=["medc17-checksum-tool not found"])

    import tempfile, os
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as f:
        f.write(bytes(data))
        tmp_path = f.name

    try:
        parser = MEDC17BinaryParser(tmp_path)
        parser.data = bytes(data)

        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            parser.find_bosch_blocks()
            parser.validate_all_checksums()

        status = ChecksumStatus(
            total_blocks=len(parser.bosch_blocks),
        )

        # Count valid before
        for block in parser.bosch_blocks:
            for cs in block.checksum_structures:
                status.total_structures += 1
                if cs.is_valid:
                    status.valid_before += 1

        # Run correction
        save_path = output_path or tmp_path + ".corrected"
        with redirect_stdout(io.StringIO()):
            status.corrected = parser.correct_all_checksums(save_path)

        # Read corrected data back
        with open(save_path, "rb") as f:
            corrected = f.read()

        # Copy corrected data back into the input bytearray
        data[:] = corrected

        # Verify
        parser2 = MEDC17BinaryParser(save_path)
        parser2.data = corrected
        with redirect_stdout(io.StringIO()):
            parser2.find_bosch_blocks()
            parser2.validate_all_checksums()

        status.valid_after = sum(
            1 for b in parser2.bosch_blocks
            for cs in b.checksum_structures if cs.is_valid
        )

        algo_names = {0: "CRC32", 1: "ADD32", 0x10: "ADD16"}
        for block in parser2.bosch_blocks:
            for cs in block.checksum_structures:
                algo = algo_names.get(cs.cs_algorithm, "?")
                sym = "✓" if cs.is_valid else "✗"
                status.details.append(f"{sym} {algo} 0x{cs.cs_start:08X}-0x{cs.cs_end:08X}")

        if output_path:
            status.output_path = output_path

        # Clean up temp files
        if os.path.exists(save_path) and save_path != output_path:
            os.unlink(save_path)

        return status

    finally:
        os.unlink(tmp_path)
