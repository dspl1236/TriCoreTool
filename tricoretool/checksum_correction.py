"""
Checksum correction for MED17/ME17/EDC17 firmware — powered by ConnorHowell's
medc17-checksum-tool (MIT license).

Wraps the MEDC17BinaryParser to provide:
  - Block discovery and validation
  - Two-pass correction (ADD32/ADD16 → CRC32 with RSA signature forging)
  - CVN (Calibration Verification Number) calculation and correction
  - Integration with TriCoreTool's PatchEngine

Reference: github.com/ConnorHowell/medc17-checksum-tool

If that tool isn't cloned next to TriCoreTool, the built-in port in
``tricoretool.checksum`` is used instead (this is what the Windows .exe and a
plain pip install use). ``ChecksumStatus.engine`` says which one ran.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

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
    engine: str = ""        # "medc17-checksum-tool" or "built-in"

    def __post_init__(self):
        if self.details is None:
            self.details = []

    @property
    def all_valid(self) -> bool:
        return self.total_structures > 0 and self.valid_after == self.total_structures

    def summary(self, before: bool = False) -> str:
        """One line for logs. Never reports success when nothing was checked."""
        if self.total_structures == 0:
            return ("⚠ Checksums NOT checked: no Bosch checksum blocks found "
                    "in this file. Correct them with your flash tool.")
        valid = self.valid_before if before else self.valid_after
        bad = self.total_structures - valid
        head = f"Checksums: {valid}/{self.total_structures} valid"
        if not bad:
            return f"✓ {head}"
        return f"✗ {head}, {bad} " + ("need correction" if before else "still invalid")


def _native_verify(data: bytes) -> ChecksumStatus:
    from tricoretool import checksum as ck
    algo_names = {0: "CRC32", 1: "ADD32", 0x10: "ADD16"}
    blocks = ck.find_bosch_blocks(bytes(data))
    valid, total = ck.validate_all(bytes(data), blocks)
    status = ChecksumStatus(total_blocks=len(blocks), total_structures=total,
                            valid_before=valid, valid_after=valid,
                            engine="built-in")
    for b in blocks:
        for cs in b.checksum_structures:
            algo = algo_names.get(cs.cs_algorithm, f"0x{cs.cs_algorithm:02X}")
            sym = "✓" if cs.is_valid else ("✗" if cs.is_valid is False else "?")
            status.details.append(f"{sym} {algo} 0x{cs.cs_start:08X}-0x{cs.cs_end:08X}")
    return status


def _native_correct(data: bytearray, output_path: str = "") -> ChecksumStatus:
    from tricoretool import checksum as ck
    before = _native_verify(data)
    corrected, log = ck.correct_all(data, ck.find_bosch_blocks(bytes(data)))
    status = _native_verify(data)
    status.valid_before = before.valid_before
    status.corrected = corrected
    status.failed = sum(1 for line in log if "FAILED" in line)
    status.details = log + status.details
    if output_path:
        with open(output_path, "wb") as f:
            f.write(data)
        status.output_path = output_path
    return status


def verify_checksums(data: bytes) -> ChecksumStatus:
    """
    Verify all checksums in a MED17/ME17/EDC17 binary.

    Returns ChecksumStatus with validation results.
    """
    try:
        from main import MEDC17BinaryParser
    except ImportError:
        return _native_verify(data)

    import os
    import tempfile
    tmpdir = tempfile.mkdtemp(prefix="tricoretool_")

    try:
        tmp_path = os.path.join(tmpdir, "verify.bin")
        with open(tmp_path, "wb") as f:
            f.write(data)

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
            engine="medc17-checksum-tool",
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
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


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
        return _native_correct(data, output_path)

    import os
    import tempfile
    tmpdir = tempfile.mkdtemp(prefix="tricoretool_")

    try:
        tmp_path = os.path.join(tmpdir, "input.bin")
        with open(tmp_path, "wb") as f:
            f.write(bytes(data))

        parser = MEDC17BinaryParser(tmp_path)
        parser.data = bytes(data)

        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            parser.find_bosch_blocks()
            parser.validate_all_checksums()

        status = ChecksumStatus(
            total_blocks=len(parser.bosch_blocks),
            engine="medc17-checksum-tool",
        )

        # Count valid before
        for block in parser.bosch_blocks:
            for cs in block.checksum_structures:
                status.total_structures += 1
                if cs.is_valid:
                    status.valid_before += 1

        # Run correction
        save_path = output_path or os.path.join(tmpdir, "corrected.bin")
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

        return status

    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)
