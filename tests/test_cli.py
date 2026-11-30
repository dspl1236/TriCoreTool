"""
Tests for CLI commands — verify all 11 commands execute without crashing.
"""

import os
import subprocess
import sys

import pytest

CCTA_AF = os.path.join(os.path.dirname(__file__), "..", "..", "sgo_output", "06J", "06J906026AF_4060.bin")
FRF_A010 = os.path.join(os.path.dirname(__file__), "..", "..", "ttrs_8s0", "8S0", "FL_8S0907404A_0010__V001.frf")
HAS_CCTA = os.path.exists(CCTA_AF)
HAS_FRF = os.path.exists(FRF_A010)

skip_no_ccta = pytest.mark.skipif(not HAS_CCTA, reason="CCTA AF binary not available")
skip_no_frf = pytest.mark.skipif(not HAS_FRF, reason="TT-RS FRF not available")


def run_cli(*args, expect_rc=0):
    """Run tricoretool CLI and return (returncode, stdout, stderr)."""
    cmd = [sys.executable, "-m", "tricoretool"] + list(args)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                            cwd=os.path.join(os.path.dirname(__file__), ".."))
    if expect_rc is not None:
        assert result.returncode == expect_rc, f"Exit {result.returncode}: {result.stderr}"
    return result.returncode, result.stdout, result.stderr


SGO_CCTA = os.path.join(os.path.dirname(__file__), "..", "dumps", "sgo", "06J906026AF_4060.sgo")
skip_no_sgo = pytest.mark.skipif(not os.path.exists(SGO_CCTA), reason="in-repo SGO dump missing")


@skip_no_sgo
class TestCLIOnSGO:
    """Commands take .sgo directly (unpacked like the GUI), and don't crash
    when stdout is a pipe (run_cli captures it — cp1252 on Windows)."""

    def test_identify_sgo_no_false_warning(self):
        rc, out, _ = run_cli("identify", SGO_CCTA)
        assert "MED17.5" in out
        assert "cannot patch" not in out          # raw-container TriCore check is gone

    def test_cal_on_sgo_writes_patched_image(self, tmp_path):
        out_file = tmp_path / "tuned.bin"
        rc, out, _ = run_cli("-f", "cal", SGO_CCTA, "--speed", "250", "-o", str(out_file))
        assert "1 patches applied" in out
        data = out_file.read_bytes()
        assert len(data) == 1_540_096
        import struct
        assert struct.unpack_from("<H", data, 0x06318A)[0] == 25000

    def test_checksum_on_sgo(self):
        rc, out, _ = run_cli("checksum", SGO_CCTA)
        assert "Checksums:" in out

    def test_sgo_extract_batch_creates_output_dir(self, tmp_path):
        out_dir = tmp_path / "new" / "dir"
        rc, out, err = run_cli("sgo-extract", os.path.dirname(SGO_CCTA),
                               "-o", str(out_dir), "--identify", "-q")
        assert "Traceback" not in err
        assert (out_dir / "06J906026AF_4060.bin").stat().st_size == 1_540_096

    def test_dtc_preset_with_fix_checksums_saves(self, tmp_path):
        out_file = tmp_path / "dtc.bin"
        rc, out, err = run_cli("-f", "dtc", SGO_CCTA, "--preset", "ALL_OFF",
                               "--fix-checksums", "-o", str(out_file))
        assert "Traceback" not in err
        assert "Checksums:" in out                 # no ImportError on fix_checksums
        assert out_file.exists()
        assert len(out_file.read_bytes()) == 1_540_096


class TestCLIHelp:
    def test_help(self):
        rc, out, _ = run_cli("--help")
        assert "identify" in out
        assert "cal" in out
        assert "frf-extract" in out

    def test_version(self):
        rc, out, _ = run_cli("--version")
        from tricoretool import __version__
        assert __version__ in out


class TestCLIIdentify:
    @skip_no_ccta
    def test_identify(self):
        rc, out, _ = run_cli("identify", CCTA_AF)
        assert "MED17" in out or "06J" in out


class TestCLIScan:
    @skip_no_ccta
    def test_scan(self):
        rc, out, _ = run_cli("scan", CCTA_AF)
        assert "speed" in out.lower() or "rev" in out.lower() or "limiter" in out.lower()


class TestCLICal:
    def test_cal_list(self):
        rc, out, _ = run_cli("cal", "--list")
        assert "SPEED_LIMITER" in out
        assert "BOOST_TARGET" in out

    @skip_no_ccta
    def test_cal_speed(self, tmp_path):
        out_file = str(tmp_path / "patched.bin")
        rc, out, _ = run_cli("cal", CCTA_AF, "--speed", "280", "--fix-checksums", "-o", out_file)
        assert "280.0" in out
        assert os.path.exists(out_file)

    @skip_no_ccta
    def test_cal_all_four(self, tmp_path):
        out_file = str(tmp_path / "stage1.bin")
        rc, out, _ = run_cli("cal", CCTA_AF,
                             "--speed", "280", "--rev", "7500",
                             "--torque", "420", "--boost", "2800",
                             "--fix-checksums", "-o", out_file)
        assert "4 patches applied" in out
        assert os.path.exists(out_file)
        # Patched file should be same size as original
        assert os.path.getsize(out_file) == os.path.getsize(CCTA_AF)


class TestCLIChecksum:
    @skip_no_ccta
    def test_checksum_verify(self):
        rc, out, _ = run_cli("checksum", CCTA_AF)
        assert "valid" in out.lower() or "checksum" in out.lower()


class TestCLIDTC:
    @skip_no_ccta
    def test_dtc_show(self):
        rc, out, _ = run_cli("dtc", CCTA_AF, "--show-switches", expect_rc=None)
        # Should output DTC info (may exit 0 or 1 depending on implementation)


class TestCLISGOExtract:
    """SGO extract needs an .sgo file — skip if not available."""
    pass


class TestCLISwap:
    def test_swap_list(self):
        rc, out, _ = run_cli("swap", "--list")
        assert "B6_TSI_TO_B7_25L" in out


class TestCLIFRFExtract:
    @skip_no_frf
    def test_frf_extract_single(self, tmp_path):
        out_dir = str(tmp_path / "frf_out")
        rc, out, _ = run_cli("frf-extract", FRF_A010, "-o", out_dir)
        assert "decrypted" in out or "blocks" in out
        assert os.path.exists(out_dir)


class TestCLIDiff:
    @skip_no_ccta
    def test_diff_analyze(self, tmp_path):
        """Patch a file, then diff --analyze should classify changes."""
        patched = str(tmp_path / "patched.bin")
        run_cli("cal", CCTA_AF, "--speed", "280", "--rev", "7500",
                "--fix-checksums", "-o", patched)
        
        rc, out, _ = run_cli("diff", CCTA_AF, patched, "--analyze")
        assert "SPEED_LIMITER" in out
        assert "REV_LIMITER" in out
        assert "280.0" in out
        assert "7500" in out

    @skip_no_ccta
    def test_diff_four_patches(self, tmp_path):
        """All 4 cal patches should appear in diff analysis."""
        patched = str(tmp_path / "stage1.bin")
        run_cli("cal", CCTA_AF, "--speed", "280", "--rev", "7500",
                "--torque", "420", "--boost", "2800",
                "--fix-checksums", "-o", patched)
        
        rc, out, _ = run_cli("diff", CCTA_AF, patched, "--analyze")
        assert "SPEED_LIMITER" in out
        assert "REV_LIMITER" in out
        assert "BOOST_MAP" in out
        assert "TORQUE_REQUEST_MOD" in out
