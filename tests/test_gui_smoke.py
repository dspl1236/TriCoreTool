"""
GUI smoke tests — build the real main window headlessly, load synthetic
binaries, and drive every tab through its main buttons.

These tests do NOT check that patches are *correct* (the engine tests do
that); they check that the GUI wiring doesn't crash. The Tune tab shipped
dead once with every engine test green — that's the class of bug this file
exists to catch.

Runs on Qt's ``offscreen`` platform, so no display is needed. Modal dialogs
(QFileDialog / QMessageBox) are stubbed for every test so nothing can block.
Exceptions raised inside Qt slots don't propagate to pytest by themselves,
so a sys.excepthook collector turns them into test failures.

If PyQt5 isn't installed the module is skipped — unless
TRICORETOOL_REQUIRE_GUI_TESTS=1 is set (CI sets it), in which case a missing
PyQt5 is an error instead of a silent skip.
"""

import os
import struct
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

if os.environ.get("TRICORETOOL_REQUIRE_GUI_TESTS") == "1":
    import PyQt5.QtWidgets  # noqa: F401  — fail loudly in CI
else:
    pytest.importorskip("PyQt5.QtWidgets")

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from tricoretool import gui  # noqa: E402

# =============================================================================
# Synthetic firmware builders
# =============================================================================

SPEED_OFF = 0x06318A      # speed limiter value (context fingerprint)
REV_OFF = 0x066008        # rev limiter value (pattern 2)
DTC_OFF = 0x070000        # DFC switch block
AOUV_OFF = 0x030000       # AOUV oil-pressure block
CD_OFF = 0x0591A6         # MED17.5 CD (diagnostic enable) block, CCZB layout
CD_LEN = 77 + 6           # 77 CD codewords + the CW codewords after them


def make_petrol_binary() -> bytearray:
    """
    1.5 MB MED17.5-style image that trips the main scanners:
    speed + rev limiter, torque request map, AOUV block, one DFC block.
    Erased flash is 0xFF; the calibration area is zero-filled so the
    limiter fingerprints (which need runs of zero words) match.
    """
    d = bytearray(b"\xFF" * 0x178000)
    d[0x040000:0x068000] = bytes(0x28000)

    # Speed limiter: [0 x5, VMAX, 6, 6, 3000, 5000]  (201.2 km/h)
    struct.pack_into("<HHHHH", d, SPEED_OFF, 20120, 6, 6, 3000, 5000)
    # Rev limiter pattern 2: [4800 x3, 0, rev, rev, rev, rev, rev]
    struct.pack_into("<9H", d, REV_OFF - 8,
                     4800, 4800, 4800, 0, 6400, 6400, 6400, 6400, 6400)
    # Torque request map WOT column (330 Nm) + MoF shadow
    for pt in range(17):
        struct.pack_into("<H", d, 0x04056C + pt * 16, 3300)
        struct.pack_into("<H", d, 0x05AB40 + pt * 16, 3300)
    # AOUV oil-pressure fingerprint
    struct.pack_into("<14H", d, AOUV_OFF,
                     52, 0, 14482, 609, 69, 130, 25, 243, 1954, 102, 20, 104, 155, 10)
    # Primary DFC table: 400 B, runs of 6 ON / 4 OFF (60% ON, non-alternating)
    for i in range(400):
        d[DTC_OFF + i] = 0x01 if i % 10 < 6 else 0x00
    # Category enable array: 80 B all ON
    d[DTC_OFF + 0x800:DTC_OFF + 0x850] = b"\x01" * 0x50
    # CD block in the reference layout (see tricoretool.cd_block): "1a 1a"
    # marker, 77 codewords (all on, plus the landmark values), then
    # CWADRES and CWAGR..CWALE = 01 01 00 00 01.
    from tricoretool.cd_block import REF_CD_NAMES
    cd = bytearray(b"\x01" * 77)
    for name, value in (("CDLBK", 7), ("CDLLR", 3), ("CDNWS", 2)):
        cd[REF_CD_NAMES.index(name)] = value
    d[CD_OFF - 2:CD_OFF] = b"\x1a\x1a"
    d[CD_OFF:CD_OFF + CD_LEN] = bytes(cd) + b"\x0b\x01\x01\x00\x00\x01"

    d[0x100:0x108] = b"MEDC17.5"
    d[0x200:0x20B] = b"06J906026AF"
    return d


def make_diesel_binary() -> bytearray:
    """2 MB EDC17-style image (same layout as test_preset_engine)."""
    d = bytearray(b"\xFF" * 0x200000)
    d[0x1A0000:0x1A0004] = b"\x60\x00\x00\x00"
    for off in range(0x50):
        d[0x1A0100 + off] = 0x01
    return d


def make_eeprom(vin: bytes = b"WVWZZZ1KZ8W123456", key_byte: int = 0xA5) -> bytearray:
    """128 KB ECU EEPROM with all 12 IMMO key blocks populated."""
    d = bytearray(0x20000)
    for addr in gui.ImmoTab.KEY_BLOCK_ADDRS:
        k = gui.ImmoTab.KEY_OFFSET
        d[addr + k:addr + k + gui.ImmoTab.KEY_LENGTH] = bytes([key_byte]) * gui.ImmoTab.KEY_LENGTH
        v = gui.ImmoTab.VIN_OFFSET
        d[addr + v:addr + v + len(vin)] = vin
    return d


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(gui.bosch_stylesheet())
    yield app


@pytest.fixture(autouse=True)
def slot_errors(monkeypatch):
    """Collect exceptions raised inside Qt slots and fail the test on any."""
    errors = []

    def hook(exc_type, exc, tb):
        errors.append((exc_type, exc, tb))

    monkeypatch.setattr(sys, "excepthook", hook)
    yield errors
    if errors:
        import traceback
        msg = "".join(
            "".join(traceback.format_exception(t, e, tb)) for t, e, tb in errors)
        pytest.fail(f"{len(errors)} exception(s) raised inside Qt slots:\n{msg}")


class DialogStub:
    """Scripted replacements for QFileDialog / QMessageBox."""

    def __init__(self):
        self.open_paths: list[str] = []    # consumed by getOpenFileName
        self.save_paths: list[str] = []    # consumed by getSaveFileName
        self.reply = QMessageBox.Yes       # answer for question()/warning()
        self.asked: list[str] = []         # titles of question/warning boxes
        self.criticals: list[str] = []     # bodies of critical() boxes

    def _open(self, *a, **k):
        return (self.open_paths.pop(0) if self.open_paths else "", "")

    def _save(self, *a, **k):
        return (self.save_paths.pop(0) if self.save_paths else "", "")

    def _ask(self, parent, title, *a, **k):
        self.asked.append(title)
        return self.reply

    def _critical(self, parent, title, text, *a, **k):
        self.criticals.append(text)
        return QMessageBox.Ok


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    stub = DialogStub()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(stub._open))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(stub._save))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(stub._ask))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(stub._ask))
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(stub._critical))
    yield stub
    assert not stub.criticals, f"critical error dialog shown: {stub.criticals}"


@pytest.fixture
def window(qapp):
    w = gui.TriCoreToolWindow()
    w.show()
    qapp.processEvents()
    yield w
    w.close()
    w.deleteLater()
    qapp.processEvents()


@pytest.fixture(scope="session")
def petrol_bytes():
    return bytes(make_petrol_binary())


@pytest.fixture
def petrol_path(tmp_path, petrol_bytes):
    p = tmp_path / "petrol_06J906026AF.bin"
    p.write_bytes(petrol_bytes)
    return p


@pytest.fixture
def diesel_path(tmp_path):
    p = tmp_path / "diesel_edc17.bin"
    p.write_bytes(bytes(make_diesel_binary()))
    return p


@pytest.fixture
def blank_path(tmp_path):
    p = tmp_path / "blank.bin"
    p.write_bytes(b"\xFF" * 0x100000)
    return p


def load(window, path, qapp):
    """Load a file the same way the Load button does (minus the dialog)."""
    loaded = []
    window.identify_tab.file_loaded.connect(loaded.append)
    window.identify_tab._do_load(str(path))
    qapp.processEvents()
    return loaded


def visit_all_tabs(window, qapp):
    for i in range(window.tabs.count()):
        window.tabs.setCurrentIndex(i)
        qapp.processEvents()


def wait_until(qapp, cond, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        qapp.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


# =============================================================================
# Window construction + empty state
# =============================================================================

class TestEmptyWindow:

    def test_constructs_with_all_tabs(self, window):
        titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
        for name in ("Identify", "Maps", "Tune", "DTC", "IMMO",
                     "Scanner", "Compare", "Export", "Log"):
            assert any(name in t for t in titles), f"missing tab {name}: {titles}"
        assert window.mode_label.text() == "PATCH MODE"

    def test_visit_tabs_and_refresh_without_binary(self, window, qapp):
        visit_all_tabs(window, qapp)
        for tab in (window.maps_tab, window.cal_tab, window.dtc_tab,
                    window.patch_tab, window.export_tab, window.map_editor):
            tab.refresh()
        assert window.export_tab.binary_info.text() == "No binary loaded"

    def test_buttons_without_binary_are_safe(self, window, qapp):
        e = window.export_tab
        for fn in (e._save_binary, e._save_json, e._save_diff,
                   e._verify_checksums, e._fix_and_save, e._export_flash_ready):
            fn()
        assert "No binary" in e.status.text()
        window.log_tab._run_scanner()
        assert "No binary loaded" in window.log_tab.log.toPlainText()
        window.map_editor.scan_btn.click()
        window.compare_tab._do_diff  # noqa: B018 — button disabled, just exists
        assert not window.compare_tab.diff_btn.isEnabled()

    def test_cancelled_load_dialog_does_nothing(self, window, dialogs, qapp):
        window.identify_tab.load_btn.click()   # dialog returns "" → cancel
        qapp.processEvents()
        assert window.engine.data is None

    def test_mode_toggle_without_binary(self, window, qapp):
        window.mode_btn.click()
        assert window.mode_label.text() == "MAP EDITOR"
        assert window.stack.currentIndex() == 1
        window.mode_btn.click()
        assert window.mode_label.text() == "PATCH MODE"
        assert window.stack.currentIndex() == 0


# =============================================================================
# Loading binaries
# =============================================================================

class TestLoad:

    @pytest.mark.parametrize("which", ["petrol", "diesel", "blank"])
    def test_load_and_visit_everything(self, which, window, qapp, request):
        path = request.getfixturevalue(f"{which}_path")
        loaded = load(window, path, qapp)

        assert loaded == [str(path)]
        assert window.engine.data is not None
        assert window.engine.file_path == str(path)
        assert "ERROR" not in window.identify_tab.console.toPlainText()
        assert window.statusBar().currentMessage().startswith("Loaded:")
        assert window.tabs.currentIndex() == 1   # jumps to Maps

        visit_all_tabs(window, qapp)
        window.export_tab.refresh()
        assert path.name in window.export_tab.binary_info.text()
        window.mode_btn.click()
        qapp.processEvents()
        window.mode_btn.click()
        qapp.processEvents()

    def test_petrol_populates_scanner_tables(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)

        def types(table):
            return {table.item(r, 0).text() for r in range(table.rowCount())}

        maps = types(window.maps_tab.table)
        assert {"Speed Limiter", "Torque Request", "DTC Block", "Oil Pressure"} <= maps
        scan = types(window.patch_tab.results_table)
        assert {"Speed Limiter", "Torque Request", "DTC Block", "Oil Pressure"} <= scan
        assert window.map_editor.map_list.rowCount() > 0
        assert window.cal_tab.inputs["speed"][0].text() == "201.2 km/h"
        assert window.cal_tab.apply_btn.isEnabled()
        assert window.dtc_tab.save_btn.isEnabled()
        assert window.dtc_tab.dtc_table.rowCount() > 0

    def test_scanner_tab_rows_are_well_formed(self, window, petrol_path, qapp):
        """Every Scanner-tab row has text in its Type/Value/Address columns."""
        load(window, petrol_path, qapp)
        t = window.patch_tab.results_table
        for r in range(t.rowCount()):
            assert t.item(r, 2).text().startswith("0x"), (
                f"row {r} address column = {t.item(r, 2).text()!r}")

    def test_load_via_button(self, window, petrol_path, dialogs, qapp):
        dialogs.open_paths = [str(petrol_path)]
        loaded = []
        window.identify_tab.file_loaded.connect(loaded.append)
        window.identify_tab.load_btn.click()
        assert wait_until(qapp, lambda: loaded), "file_loaded never emitted"
        assert window.identify_tab.progress.value() == 100

    def test_load_unreadable_file_reports_error(self, window, tmp_path, qapp):
        loaded = load(window, tmp_path / "does_not_exist.bin", qapp)
        assert loaded == []
        assert "ERROR" in window.identify_tab.console.toPlainText()
        visit_all_tabs(window, qapp)

    def test_load_tiny_file(self, window, tmp_path, qapp):
        p = tmp_path / "tiny.bin"
        p.write_bytes(b"\x00" * 64)
        load(window, p, qapp)
        visit_all_tabs(window, qapp)

    def test_reload_second_binary(self, window, petrol_path, diesel_path, qapp):
        load(window, petrol_path, qapp)
        load(window, diesel_path, qapp)
        assert len(window.engine.data) == 0x200000
        assert diesel_path.name in window.statusBar().currentMessage()

    def test_reload_drops_previous_engine_state(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        window.engine._sgo_result = "left over from an earlier .sgo"
        load(window, petrol_path, qapp)
        assert not hasattr(window.engine, "_sgo_result")
        assert window.engine.file_path == str(petrol_path)


# =============================================================================
# Background load
# =============================================================================

class TestAsyncLoad:

    def test_gui_stays_responsive_during_load(self, window, petrol_path, qapp):
        """A 20 ms timer must keep firing on the GUI thread throughout a cold
        load (the scan used to run on the GUI thread and freeze it for 15+ s)."""
        from PyQt5.QtCore import QTimer

        from tricoretool import scanner
        scanner.clear_scan_cache()          # make the load do real work

        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(time.monotonic()))
        timer.start(20)
        t0 = time.monotonic()
        assert window.identify_tab.start_load(str(petrol_path))
        assert wait_until(qapp, lambda: not window.identify_tab.is_loading, 120)
        elapsed = time.monotonic() - t0
        timer.stop()

        assert window.engine.data is not None
        assert elapsed > 0.3, "load was too fast to tell anything"
        gaps = [b - a for a, b in zip([t0] + ticks, ticks)]
        # A synchronous load stalls for ~the whole load. In the background the
        # only stalls are GIL switching and the tab refresh at the end.
        # Relative bound so a slow CI runner doesn't flake.
        worst = max(gaps)
        assert worst < min(1.0, elapsed / 2), (
            f"GUI thread stalled {worst:.2f} s during a {elapsed:.2f} s load")

    def test_busy_state_and_double_load_refused(self, window, petrol_path, qapp):
        tab = window.identify_tab
        assert tab.start_load(str(petrol_path))
        assert tab.is_loading
        assert not tab.load_btn.isEnabled()
        assert tab.progress.maximum() == 0          # busy indicator
        assert not tab.start_load(str(petrol_path))  # second load refused
        assert tab.wait_for_load()
        assert tab.load_btn.isEnabled()
        assert tab.progress.value() == 100

    def test_failed_load_restores_ui(self, window, tmp_path, qapp):
        tab = window.identify_tab
        results = []
        tab.load_finished.connect(results.append)
        assert tab.start_load(str(tmp_path / "missing.bin"))
        assert tab.wait_for_load()
        assert results == [False]
        assert tab.load_btn.isEnabled()
        assert "ERROR" in tab.console.toPlainText()
        assert window.engine.data is None

    def test_close_while_loading(self, qapp, petrol_path):
        from tricoretool import scanner
        scanner.clear_scan_cache()
        w = gui.TriCoreToolWindow()
        w.show()
        assert w.identify_tab.start_load(str(petrol_path))
        w.close()                      # must wait for the worker, not abort
        assert not w.identify_tab.is_loading
        w.deleteLater()
        qapp.processEvents()


# =============================================================================
# Tune tab
# =============================================================================

class TestTuneTab:

    def test_apply_speed_limit_and_save(self, window, petrol_path, dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.inputs["speed"][1].setText("250")
        cal.cs_check.setChecked(False)
        out = tmp_path / "tuned.bin"
        dialogs.save_paths = [str(out)]
        cal.apply_btn.click()

        assert out.exists(), cal.log.toPlainText()
        assert struct.unpack_from("<H", out.read_bytes(), SPEED_OFF)[0] == 25000

    def test_apply_with_checksum_fix(self, window, petrol_path, dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.inputs["speed"][1].setText("250")
        dialogs.save_paths = [str(tmp_path / "tuned.bin")]
        cal.apply_btn.click()
        assert "Checksums" in cal.log.toPlainText()

    def test_invalid_and_empty_input(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.apply_btn.click()
        assert "No patches applied" in cal.log.toPlainText()
        cal.inputs["rev"][1].setText("fast")
        cal.apply_btn.click()
        assert "invalid value" in cal.log.toPlainText()

    def test_save_cancelled(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        window.cal_tab.inputs["speed"][1].setText("250")
        window.cal_tab.cs_check.setChecked(False)
        window.cal_tab.apply_btn.click()
        assert "Save cancelled" in window.cal_tab.log.toPlainText()

    def test_standalone_presets_apply(self, window, petrol_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.preset_apply_btn.click()
        assert "No presets selected" in cal.log.toPlainText()
        # boost_unlimit pulls in torque_unlimit via `requires`
        for key in ("boost_unlimit", "oil_pressure_high"):
            cal.preset_checks[key].setChecked(True)
        cal.preset_apply_btn.click()
        assert dialogs.asked == ["Apply Standalone Presets"]
        log = cal.log.toPlainText()
        assert "Done." in log
        assert "Applying 3 presets" in log

    def test_every_standalone_preset_applies(self, window, petrol_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        for cb in cal.preset_checks.values():
            cb.setChecked(True)
        cal.preset_apply_btn.click()
        assert "Done." in cal.log.toPlainText()

    def test_standalone_preset_cancel(self, window, petrol_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        next(iter(cal.preset_checks.values())).setChecked(True)
        dialogs.reply = QMessageBox.No
        cal.preset_apply_btn.click()
        assert "cancelled" in cal.log.toPlainText()

    def test_apply_saves_presets_without_values(self, window, petrol_path, dialogs,
                                                tmp_path, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.cs_check.setChecked(False)
        cal.apply_btn.click()                       # nothing changed yet
        assert "No patches applied" in cal.log.toPlainText()

        cal.preset_checks["oil_pressure_high"].setChecked(True)
        cal.preset_apply_btn.click()
        out = tmp_path / "presets.bin"
        dialogs.save_paths = [str(out)]
        cal.apply_btn.click()
        assert out.read_bytes() == bytes(window.engine.data)
        assert out.read_bytes() != window.engine.original
        assert "Working image saved" in cal.log.toPlainText()

    def test_dtc_tab_scrolls_instead_of_squashing(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        window.resize(900, 500)
        qapp.processEvents()
        assert window.dtc_tab.dtc_table.height() >= 220

    def test_presets_survive_apply(self, window, petrol_path, dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.preset_checks["oil_pressure_high"].setChecked(True)
        cal.preset_apply_btn.click()
        after_presets = bytes(cal.data)
        assert after_presets != bytes(window.engine.original), "presets changed nothing"

        cal.inputs["speed"][1].setText("250")
        cal.cs_check.setChecked(False)
        out = tmp_path / "tuned.bin"
        dialogs.save_paths = [str(out)]
        cal.apply_btn.click()
        saved = out.read_bytes()
        diffs = [i for i in range(len(saved))
                 if saved[i] != after_presets[i] and not SPEED_OFF <= i < SPEED_OFF + 2]
        assert not diffs, f"{len(diffs)} preset bytes lost on apply"
        assert struct.unpack_from("<H", saved, SPEED_OFF)[0] == 25000

    def test_repeat_apply_beyond_scanner_range(self, window, petrol_path, dialogs,
                                               tmp_path, qapp):
        """280 km/h is outside the speed scanner's 150-260 window; a second
        Apply must still find the limiter (setter runs on the stock image)."""
        load(window, petrol_path, qapp)
        cal = window.cal_tab
        cal.cs_check.setChecked(False)
        cal.inputs["speed"][1].setText("280")
        for n in (1, 2):
            out = tmp_path / f"run{n}.bin"
            dialogs.save_paths = [str(out)]
            cal.log.clear()
            cal.apply_btn.click()
            assert "✗" not in cal.log.toPlainText(), cal.log.toPlainText()
            assert struct.unpack_from("<H", out.read_bytes(), SPEED_OFF)[0] == 28000

    def test_apply_ignores_file_on_disk(self, window, petrol_path, dialogs,
                                        tmp_path, qapp):
        """For .sgo/.frf the file on disk is a container, not the flash image.
        Simulate that by replacing the file after load: output must be built
        from the loaded image."""
        load(window, petrol_path, qapp)
        petrol_path.write_bytes(b"SGML container, not flash" * 10)
        cal = window.cal_tab
        cal.cs_check.setChecked(False)
        cal.inputs["speed"][1].setText("250")
        out = tmp_path / "tuned.bin"
        dialogs.save_paths = [str(out)]
        cal.apply_btn.click()
        saved = out.read_bytes()
        assert len(saved) == len(window.engine.original)
        assert struct.unpack_from("<H", saved, SPEED_OFF)[0] == 25000


# =============================================================================
# DTC tab
# =============================================================================

class TestDTCTab:

    @pytest.mark.parametrize("preset", ["emissions_off", "all_off", "swap_kit"])
    def test_presets(self, preset, window, petrol_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        dtc = window.dtc_tab
        dtc.preset_buttons[preset].click()
        assert len(dialogs.asked) == 1
        assert "Preset applied" in dtc.status_label.text(), dtc.log.toPlainText()

    def test_preset_cancel_leaves_data(self, window, petrol_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        dtc = window.dtc_tab
        before = bytes(dtc.data)
        dialogs.reply = QMessageBox.No
        dtc.preset_buttons["all_off"].click()
        assert bytes(dtc.data) == before
        assert "cancelled" in dtc.log.toPlainText()

    def test_codeword_buttons(self, window, petrol_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        dtc = window.dtc_tab
        assert dtc.cw_table.rowCount() > 0
        enabled = [k for k, b in dtc.cw_patch_buttons.items() if b.isEnabled()]
        assert set(enabled) == {"O2_DELETE", "SAI_DELETE", "EGR_DELETE",
                                "EVAP_DELETE", "FULL_DECAT"}

        stock = window.engine.original
        for key in enabled:
            dtc.cw_patch_buttons[key].click()
            changed = [i for i in range(len(stock)) if dtc.data[i] != stock[i]]
            assert changed, key
            # Only CD-block bytes, never the DFC table or enable array
            assert all(CD_OFF <= i < CD_OFF + CD_LEN for i in changed), key
        assert len(dialogs.asked) == len(enabled)
        # Additive: EGR (CDAGR @ +0x01) is still off after the later buttons
        assert dtc.data[CD_OFF + 0x01] == 0x00

    def test_emissions_off_touches_only_emissions_switches(self, window, petrol_path,
                                                           dialogs, qapp):
        load(window, petrol_path, qapp)
        dtc = window.dtc_tab
        dtc.preset_buttons["emissions_off"].click()
        stock = window.engine.original
        changed = [i for i in range(len(stock)) if dtc.data[i] != stock[i]]
        assert changed
        assert all(CD_OFF <= i < CD_OFF + CD_LEN for i in changed)
        # The DFC table and category enable array are untouched
        assert dtc.data[DTC_OFF:DTC_OFF + 0x850] == stock[DTC_OFF:DTC_OFF + 0x850]
        assert "Emissions off:" in dtc.log.toPlainText()

    def test_toggle_disable_all_restore(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        dtc = window.dtc_tab
        addr = dtc.analysis.primary_block.address
        first = dtc.data[addr]
        dtc.dtc_table.cellWidget(0, 4).click()
        assert dtc.data[addr] == (0x00 if first == 0x01 else 0x01)
        assert dtc.dtc_table.item(0, 3).text() in ("ON", "OFF")

        dtc.toggle_all_btn.click()
        blk = dtc.analysis.primary_block
        if blk is not None:
            assert 0x01 not in dtc.data[blk.address:blk.address + min(blk.length, 500)]

        dtc.restore_btn.click()
        assert bytes(dtc.data) == bytes(window.engine.original)

    def test_save(self, window, petrol_path, dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        dtc = window.dtc_tab
        dtc.preset_buttons["emissions_off"].click()
        dtc.save_btn.click()                       # cancelled
        assert "Save cancelled" in dtc.log.toPlainText()
        out = tmp_path / "dtc.bin"
        dialogs.save_paths = [str(out)]
        dtc.save_btn.click()
        assert out.read_bytes() == bytes(dtc.data)

    def test_preset_and_restore_ignore_file_on_disk(self, window, petrol_path,
                                                    dialogs, qapp):
        """Presets/restore start from the loaded (unpacked) image, not the file."""
        load(window, petrol_path, qapp)
        petrol_path.write_bytes(b"SGML container, not flash" * 10)
        dtc = window.dtc_tab
        dtc.preset_buttons["emissions_off"].click()
        assert "Preset applied" in dtc.status_label.text(), dtc.log.toPlainText()
        assert len(dtc.data) == len(window.engine.original)
        dtc.restore_btn.click()
        assert bytes(dtc.data) == bytes(window.engine.original)

    def test_no_dtc_blocks_disables_presets(self, window, blank_path, qapp):
        load(window, blank_path, qapp)
        dtc = window.dtc_tab
        assert "No DTC blocks" in dtc.status_label.text()
        assert not any(b.isEnabled() for b in dtc.preset_buttons.values())


# =============================================================================
# IMMO tab
# =============================================================================

class TestImmoTab:

    def test_analyze_diff_apply_save(self, window, dialogs, tmp_path, qapp):
        immo = window.immo_tab
        stock = tmp_path / "stock.eep"
        stock.write_bytes(bytes(make_eeprom()))
        ref = tmp_path / "off.eep"
        ref.write_bytes(bytes(make_eeprom(key_byte=0x00)))

        dialogs.open_paths = [str(stock)]
        immo.load_stock_btn.click()
        assert immo.block_table.rowCount() == 12
        assert "WVWZZZ1KZ8W123456" in immo.status_label.text()
        assert "ACTIVE" in immo.status_label.text()

        dialogs.open_paths = [str(ref)]
        immo.load_immo_off_btn.click()
        assert immo.diff_table.rowCount() == 12
        assert immo.apply_btn.isEnabled()

        out = tmp_path / "patched.eep"
        dialogs.save_paths = [str(out)]
        immo.apply_btn.click()
        assert out.read_bytes() == ref.read_bytes()
        assert "VIRGIN/OFF" in immo.status_label.text()

        out2 = tmp_path / "copy.eep"
        dialogs.save_paths = [str(out2)]
        immo.save_btn.click()
        assert out2.read_bytes() == ref.read_bytes()

    def test_too_small_and_size_mismatch(self, window, dialogs, tmp_path, qapp):
        immo = window.immo_tab
        small = tmp_path / "small.eep"
        small.write_bytes(b"\x00" * 0x100)
        dialogs.open_paths = [str(small)]
        immo.load_stock_btn.click()
        assert "too small" in immo.status_label.text()
        assert immo.eeprom_data is None

        stock = tmp_path / "stock.eep"
        stock.write_bytes(bytes(make_eeprom()))
        other = tmp_path / "other.eep"
        other.write_bytes(bytes(0x10000))
        dialogs.open_paths = [str(stock), str(other)]
        immo.load_stock_btn.click()
        immo.load_immo_off_btn.click()
        assert "Size mismatch" in immo.diff_status.text()


# =============================================================================
# Export / Compare / Log
# =============================================================================

class TestExportTab:

    def test_all_exports(self, window, petrol_path, dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        window.engine.data[SPEED_OFF:SPEED_OFF + 2] = struct.pack("<H", 25000)
        e = window.export_tab

        outs = {n: tmp_path / n for n in
                ("bin.bin", "patch.json", "diff.txt", "fixed.bin", "flash.bin")}
        dialogs.save_paths = [str(outs["bin.bin"])]
        e._save_binary()
        dialogs.save_paths = [str(outs["patch.json"])]
        e._save_json()
        dialogs.save_paths = [str(outs["diff.txt"])]
        e._save_diff()
        e.verify_btn.click()
        # The synthetic image has no Bosch checksum blocks: must not look OK
        assert "NOT checked" in e.status.text()
        dialogs.save_paths = [str(outs["fixed.bin"])]
        e.fix_btn.click()
        dialogs.save_paths = [str(outs["flash.bin"])]
        e.flash_export_btn.click()

        for name in ("bin.bin", "diff.txt", "fixed.bin", "flash.bin"):
            assert outs[name].exists(), name
        assert (tmp_path / "flash.bin.report.txt").exists()
        assert "Regions: 1" in outs["diff.txt"].read_text()

        e.refresh()
        assert "1 regions" in e.binary_info.text()

    def test_exports_include_edits_from_every_screen(self, window, petrol_path,
                                                    dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        stock = window.engine.original

        cal = window.cal_tab
        cal.cs_check.setChecked(False)
        cal.inputs["speed"][1].setText("250")
        dialogs.save_paths = []                      # cancel Tune's own save
        cal.apply_btn.click()

        dtc = window.dtc_tab
        dtc.preset_buttons["all_off"].click()
        dfc_after = bytes(window.engine.data[DTC_OFF:DTC_OFF + 400])
        assert dfc_after != stock[DTC_OFF:DTC_OFF + 400]

        window.mode_btn.click()
        ed = window.map_editor
        busy = [(SPEED_OFF, 2), (DTC_OFF, 0x850), (CD_OFF, CD_LEN)]
        for row in range(ed.map_list.rowCount()):    # a map no other tab edits
            select_map(ed, row)
            m_off, m_size, m_elem = ed._current_map
            if all(m_off + m_size <= o or o + n <= m_off for o, n in busy):
                break
        else:
            pytest.fail("no free map in the synthetic image")
        ed.data_grid.item(0, 0).setText("77")

        # A later DTC preset and Restore All only undo the DTC tab's own edits
        dtc.preset_buttons["emissions_off"].click()
        assert bytes(window.engine.data[DTC_OFF:DTC_OFF + 400]) == stock[DTC_OFF:DTC_OFF + 400]
        assert struct.unpack_from("<H", window.engine.data, SPEED_OFF)[0] == 25000
        dtc.restore_btn.click()
        assert struct.unpack_from("<H", window.engine.data, SPEED_OFF)[0] == 25000
        dtc.preset_buttons["all_off"].click()

        # Switching to Export refreshes its summary
        window.tabs.setCurrentWidget(window.export_tab)
        assert "regions" in window.export_tab.binary_info.text()

        out = tmp_path / "all.bin"
        dialogs.save_paths = [str(out)]
        window.export_tab._save_binary()
        saved = out.read_bytes()
        assert struct.unpack_from("<H", saved, SPEED_OFF)[0] == 25000
        assert saved[DTC_OFF:DTC_OFF + 400] == dfc_after
        fmt = "<H" if m_elem == 2 else "<B"
        assert struct.unpack_from(fmt, saved, m_off)[0] == 77

    def test_load_alternative(self, window, petrol_path, diesel_path, dialogs, qapp):
        load(window, petrol_path, qapp)
        dialogs.open_paths = [str(diesel_path)]
        window.export_tab.load_alt_btn.click()
        assert "Loaded alternative" in window.export_tab.status.text()


class TestCompareTab:

    def test_diff_and_export(self, window, petrol_bytes, dialogs, tmp_path, qapp):
        stock = tmp_path / "stock.bin"
        stock.write_bytes(petrol_bytes)
        tuned_data = bytearray(petrol_bytes)
        struct.pack_into("<H", tuned_data, SPEED_OFF, 25000)
        tuned_data[DTC_OFF + 1] = 0x00
        tuned = tmp_path / "tuned.bin"
        tuned.write_bytes(bytes(tuned_data))

        c = window.compare_tab
        dialogs.open_paths = [str(stock), str(tuned)]
        c._load_stock()
        c._load_tuned()
        assert c.diff_btn.isEnabled()
        c.diff_btn.click()
        assert c.table.rowCount() == 2
        classes = {c.table.item(r, 4).text() for r in range(2)}
        assert classes == {"Speed limiter?", "Diagnostic switch"}

        out = tmp_path / "cmp.json"
        dialogs.save_paths = [str(out)]
        c.export_btn.click()
        assert out.exists()

    def test_size_mismatch(self, window, dialogs, tmp_path, qapp):
        a = tmp_path / "a.bin"
        a.write_bytes(b"\x00" * 100)
        b = tmp_path / "b.bin"
        b.write_bytes(b"\x00" * 200)
        c = window.compare_tab
        dialogs.open_paths = [str(a), str(b)]
        c._load_stock()
        c._load_tuned()
        assert not c.diff_btn.isEnabled()
        assert "Size mismatch" in c.summary.text()


def test_log_tab_run_scanner(window, petrol_path, qapp):
    load(window, petrol_path, qapp)
    window.log_tab._run_scanner()
    assert "Running structural scanner" in window.log_tab.log.toPlainText()


# =============================================================================
# Map Editor
# =============================================================================

def select_map(editor, row=0):
    editor.map_list.selectRow(row)
    editor.map_list.clicked.emit(editor.map_list.model().index(row, 0))


class TestMapEditor:

    def test_select_edit_save(self, window, petrol_path, dialogs, tmp_path, qapp):
        load(window, petrol_path, qapp)
        window.mode_btn.click()
        ed = window.map_editor
        assert ed.map_list.rowCount() > 0
        select_map(ed, 0)
        offset, size, elem = ed._current_map
        assert ed.data_grid.rowCount() > 0
        assert ed.hex_view.toPlainText().startswith(f"0x{offset:06X}")

        ed.data_grid.item(0, 0).setText("1234")
        assert struct.unpack_from("<H" if elem == 2 else "<B", ed.data, offset)[0] == (
            1234 if elem == 2 else 255)
        # Editor edits go into the shared working image (seen by Export)
        assert ed.data is window.engine.data
        assert bytes(window.engine.data) != bytes(window.engine.original)

        ed.data_grid.item(0, 0).setText("not a number")   # ignored, no crash

        out = tmp_path / "edited.bin"
        dialogs.save_paths = [str(out)]
        ed.save_map_btn.click()
        assert out.read_bytes() == bytes(ed.data)

    def test_select_every_map(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        ed = window.map_editor
        for r in range(ed.map_list.rowCount()):
            select_map(ed, r)
            assert ed.map_title.text() != "Select a map from the list"

    def test_change_columns(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        ed = window.map_editor
        select_map(ed, 0)
        for cols in ("4", "1", "abc", "0"):
            ed.cols_input.setText(cols)
            ed.cols_input.returnPressed.emit()
            qapp.processEvents()
        assert ed.data_grid.columnCount() >= 1

    def test_deep_scan(self, window, petrol_path, qapp):
        load(window, petrol_path, qapp)
        ed = window.map_editor
        ed.scan_btn.click()
        assert ed.map_info.text().startswith("Layer 3")

    def test_double_click_edit_trigger(self, window, petrol_path, qapp):
        """Grid is editable on double-click only."""
        load(window, petrol_path, qapp)
        ed = window.map_editor
        assert ed.data_grid.editTriggers() == ed.data_grid.DoubleClicked
        select_map(ed, 0)
        assert ed.data_grid.item(0, 0).flags() & Qt.ItemIsEditable
