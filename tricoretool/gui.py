"""
TriCoreTool Desktop — PyQt5 GUI for MED17/ME17/EDC17 firmware patching.

Bosch-inspired dark industrial aesthetic. Wired directly to:
  - PatchEngine for load/identify/patch/export workflow
  - Scanner for structural map discovery
  - Confirmed profiles for known firmware matching
"""

import sys
from pathlib import Path

from PyQt5.QtCore import QEventLoop, Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from tricoretool import __version__
from tricoretool.identify import identify_rom

# TriCoreTool imports
from tricoretool.patch_engine import (
    PatchEngine,
    diff_binaries,
    diff_to_patchset,
    export_json,
)
from tricoretool.scanner import print_scan_results

# =============================================================================
# Bosch color palette
# =============================================================================

COLORS = {
    "bg": "#0a0e14",
    "bg_panel": "#111820",
    "bg_card": "#161e28",
    "bg_hover": "#1c2632",
    "bg_active": "#1f2b3a",
    "border": "#253040",
    "text": "#c8d3e0",
    "text_muted": "#6b7b8f",
    "text_bright": "#e8edf3",
    "blue": "#007bc0",
    "blue_bright": "#2899d4",
    "red": "#e20015",
    "green": "#28a745",
    "yellow": "#e8a317",
}


def bosch_stylesheet():
    """Generate the complete Bosch-themed stylesheet."""
    c = COLORS
    return f"""
    QMainWindow, QWidget {{
        background-color: {c['bg']};
        color: {c['text']};
        font-family: 'Segoe UI', 'DM Sans', sans-serif;
        font-size: 12px;
    }}
    QTabWidget::pane {{
        border: 1px solid {c['border']};
        background-color: {c['bg']};
    }}
    QTabBar::tab {{
        background-color: {c['bg_panel']};
        color: {c['text_muted']};
        padding: 8px 16px;
        border: none;
        border-bottom: 2px solid transparent;
        font-size: 12px;
        min-width: 80px;
    }}
    QTabBar::tab:selected {{
        background-color: {c['bg_card']};
        color: {c['text_bright']};
        border-bottom: 2px solid {c['blue']};
        font-weight: bold;
    }}
    QTabBar::tab:hover {{
        color: {c['text_bright']};
        background-color: {c['bg_hover']};
    }}
    QGroupBox {{
        background-color: {c['bg_card']};
        border: 1px solid {c['border']};
        border-radius: 6px;
        margin-top: 12px;
        padding: 14px;
        padding-top: 28px;
        font-weight: bold;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        padding: 4px 10px;
        color: {c['blue']};
        font-size: 10px;
        font-weight: bold;
    }}
    QPushButton {{
        background-color: {c['blue']};
        color: white;
        border: none;
        padding: 8px 20px;
        border-radius: 4px;
        font-weight: bold;
        font-size: 12px;
    }}
    QPushButton:hover {{
        background-color: {c['blue_bright']};
    }}
    QPushButton:disabled {{
        background-color: {c['border']};
        color: {c['text_muted']};
    }}
    QPushButton#secondary {{
        background-color: {c['bg_card']};
        border: 1px solid {c['border']};
        color: {c['text']};
    }}
    QPushButton#secondary:hover {{
        border-color: {c['blue']};
        color: {c['text_bright']};
    }}
    QTableWidget {{
        background-color: {c['bg_card']};
        border: 1px solid {c['border']};
        gridline-color: {c['border']};
        color: {c['text']};
        font-size: 11px;
        border-radius: 4px;
    }}
    QTableWidget::item {{
        padding: 4px 8px;
        border-bottom: 1px solid {c['border']};
    }}
    QTableWidget::item:selected {{
        background-color: {c['bg_active']};
        color: {c['text_bright']};
    }}
    QHeaderView::section {{
        background-color: {c['bg_panel']};
        color: {c['blue']};
        border: none;
        border-bottom: 1px solid {c['border']};
        padding: 6px 8px;
        font-weight: bold;
        font-size: 10px;
        text-transform: uppercase;
    }}
    QTextEdit {{
        background-color: {c['bg_card']};
        color: {c['text']};
        border: 1px solid {c['border']};
        border-radius: 4px;
        font-family: 'Consolas', 'JetBrains Mono', monospace;
        font-size: 11px;
        padding: 8px;
    }}
    QProgressBar {{
        background-color: {c['border']};
        border: none;
        border-radius: 3px;
        height: 6px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background-color: {c['blue']};
        border-radius: 3px;
    }}
    QLabel#title {{
        font-size: 15px;
        font-weight: bold;
        color: {c['text_bright']};
    }}
    QLabel#subtitle {{
        font-size: 11px;
        color: {c['text_muted']};
    }}
    QLabel#hex {{
        font-family: 'Consolas', monospace;
        font-size: 11px;
        color: {c['blue_bright']};
    }}
    QLabel#value {{
        font-family: 'Consolas', monospace;
        font-size: 12px;
        color: {c['text_bright']};
        background: transparent;
    }}
    QLabel#key {{
        font-size: 12px;
        color: {c['text_muted']};
        background: transparent;
    }}
    QLabel#green {{
        color: {c['green']};
        font-weight: bold;
    }}
    QLabel#warning {{
        color: {c['red']};
        font-size: 11px;
    }}
    QLabel#yellow {{
        color: {c['yellow']};
    }}
    QCheckBox {{
        color: {c['text']};
        spacing: 6px;
    }}
    QCheckBox::indicator {{
        width: 14px;
        height: 14px;
    }}
    QStatusBar {{
        background-color: {c['bg_panel']};
        color: {c['text_muted']};
        border-top: 1px solid {c['border']};
        font-family: 'Consolas', monospace;
        font-size: 10px;
    }}
    QFrame#separator {{
        background-color: {c['border']};
        max-height: 1px;
    }}
    QSplitter::handle {{
        background-color: {c['border']};
    }}
    """


# =============================================================================
# Helper widgets
# =============================================================================

class InfoRow(QWidget):
    """A key-value display row."""
    def __init__(self, key: str, value: str, value_color: str = None):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)

        k = QLabel(key)
        k.setObjectName("key")

        v = QLabel(value)
        v.setObjectName("value")
        if value_color:
            v.setStyleSheet(f"color: {value_color};")
        v.setAlignment(Qt.AlignRight)

        layout.addWidget(k)
        layout.addStretch()
        layout.addWidget(v)


class HexBadge(QLabel):
    """A small hex-styled badge."""
    def __init__(self, text: str, color: str = COLORS["blue"]):
        super().__init__(text)
        self.setStyleSheet(
            f"background-color: {color}22; color: {color}; "
            f"border: 1px solid {color}44; border-radius: 3px; "
            f"padding: 2px 6px; font-family: Consolas, monospace; font-size: 11px;"
        )
        self.setFixedHeight(20)


class StatusDot(QWidget):
    """A colored status indicator dot with label."""
    def __init__(self, color: str, label: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(6)

        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(
            f"background-color: {color}; border-radius: 4px; "
            f"border: none;"
        )

        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")

        layout.addWidget(dot)
        layout.addWidget(lbl)
        layout.addStretch()


# =============================================================================
# Sidebar
# =============================================================================

class SidebarWidget(QWidget):
    """Right sidebar showing ECU summary and status."""

    def __init__(self):
        super().__init__()
        self.setFixedWidth(220)
        self.setStyleSheet(f"background-color: {COLORS['bg_panel']};")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(12, 12, 12, 12)
        self.layout.setSpacing(4)
        self._build_empty()

    def _build_empty(self):
        self._clear()
        lbl = QLabel("No file loaded")
        lbl.setObjectName("subtitle")
        self.layout.addWidget(lbl)
        self.layout.addStretch()

    def _clear(self):
        while self.layout.count():
            child = self.layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def update_info(self, engine: PatchEngine):
        self._clear()

        # ECU Summary section
        header = QLabel("ECU SUMMARY")
        header.setStyleSheet(
            f"color: {COLORS['blue']}; font-weight: bold; "
            f"font-size: 10px; letter-spacing: 1px;"
        )
        self.layout.addWidget(header)

        info = engine.rom_info

        proc = ""
        if info.variant:
            proc = info.variant.processor.value

        rows = [
            ("VAG PN", info.vag_part_number or "?"),
            ("Variant", info.variant.name if info.variant else "?"),
            ("CPU", proc or "?"),
            ("Size", f"{len(engine.data):,} B"),
        ]

        for key, val in rows:
            self.layout.addWidget(InfoRow(key, val))

        # Scanner status
        sep = QLabel("SCANNER")
        sep.setStyleSheet(
            f"color: {COLORS['blue']}; font-weight: bold; "
            f"font-size: 10px; letter-spacing: 1px; margin-top: 12px;"
        )
        self.layout.addWidget(sep)

        results = engine.scan_results
        if results:
            self.layout.addWidget(StatusDot(
                COLORS["green"] if results.speed_limiters else COLORS["text_muted"],
                f"Speed: {len(results.speed_limiters)} found"
            ))
            tq = sum(1 for c in results.torque_limiters if c.confidence == "high")
            self.layout.addWidget(StatusDot(
                COLORS["green"] if tq else COLORS["text_muted"],
                f"Torque: {tq} maps"
            ))
            dtc_n = sum(b.length for b in results.dtc_blocks)
            self.layout.addWidget(StatusDot(
                COLORS["green"] if dtc_n else COLORS["text_muted"],
                f"DTC: {dtc_n} switches"
            ))

        self.layout.addStretch()


# =============================================================================
# Tab: Identify
# =============================================================================

class _LoadWorker(QThread):
    """
    Load + identify + scan a binary off the GUI thread.

    Works on its own PatchEngine so the shared engine the tabs read is never
    touched mid-load; the GUI thread adopts the finished engine's state in
    one step. Also runs the per-tab scans once so they're in the scanner's
    content cache and the tab refreshes on the GUI thread are cheap.
    """

    loaded = pyqtSignal(object, str)   # (PatchEngine, auto_report text)
    failed = pyqtSignal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            engine = PatchEngine()
            engine.load(self.path)
            engine.scan()
            from tricoretool.dtc_patches import classify_dtc_blocks
            classify_dtc_blocks(bytes(engine.data))   # DTC/Maps/Scanner tabs
            report = engine.auto_report()
        except Exception as e:  # reported in the console, not a crash
            self.failed.emit(str(e) or type(e).__name__)
            return
        self.loaded.emit(engine, report)


class IdentifyTab(QWidget):
    """Load and identify a binary file."""

    file_loaded = pyqtSignal(str)  # Emits file path on load
    load_finished = pyqtSignal(bool)  # True = loaded, False = failed

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine
        self._worker: _LoadWorker | None = None
        self._loading_path = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("Load ECU flash dump")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel(
            "Drop a MED17/ME17/EDC17 PFLASH binary (.bin, .MPC, .Original)\n"
            "or a VW FlashDaten file (.sgo, .frf) to begin."
            "TriCoreTool identifies the variant, scans for maps, and matches profiles."
        )
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)
        layout.addSpacing(16)

        # Load button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.load_btn = QPushButton("  Load Binary File  ")
        self.load_btn.clicked.connect(self._on_load)
        btn_row.addWidget(self.load_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setMaximumWidth(300)
        prog_row = QHBoxLayout()
        prog_row.addStretch()
        prog_row.addWidget(self.progress)
        prog_row.addStretch()
        layout.addLayout(prog_row)
        layout.addSpacing(16)

        # Info cards (hidden until loaded)
        self.info_area = QWidget()
        self.info_area.setVisible(False)
        info_layout = QHBoxLayout(self.info_area)

        self.ecu_group = QGroupBox("ECU IDENTIFICATION")
        self.ecu_layout = QVBoxLayout(self.ecu_group)
        info_layout.addWidget(self.ecu_group)

        self.sec_group = QGroupBox("SECURITY && PROFILE")
        self.sec_layout = QVBoxLayout(self.sec_group)
        info_layout.addWidget(self.sec_group)

        layout.addWidget(self.info_area)

        # Console output
        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumHeight(140)
        self.console.setVisible(False)
        layout.addWidget(self.console)

        layout.addStretch()

    def _on_load(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open ECU Binary",
            "", "All Supported (*.bin *.MPC *.Original *.sgo *.frf);;"
                "Binary Files (*.bin *.MPC *.Original);;"
                "SGO Files (*.sgo);;"
                "FRF Files (*.frf);;"
                "All Files (*)"
        )
        if not path:
            return
        self.start_load(path)

    # -- async load -----------------------------------------------------------

    @property
    def is_loading(self) -> bool:
        return self._worker is not None

    def start_load(self, path: str) -> bool:
        """Begin loading `path` in a worker thread. False if a load is running."""
        if self.is_loading:
            return False
        self.load_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)          # busy indicator
        self.console.setVisible(True)
        self.console.clear()
        self.console.append(f"Loading {Path(path).name} — identifying and scanning...")

        self._loading_path = path
        self._worker = _LoadWorker(path, self)
        self._worker.loaded.connect(self._on_worker_loaded)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.start()
        return True

    def wait_for_load(self, timeout_ms: int = 120_000) -> bool:
        """Block (processing events) until the current load ends. For close/tests."""
        if not self.is_loading:
            return True
        loop = QEventLoop()
        self.load_finished.connect(loop.quit)
        QTimer.singleShot(timeout_ms, loop.quit)
        if self.is_loading:
            loop.exec_()
        self.load_finished.disconnect(loop.quit)
        return not self.is_loading

    def _end_worker(self):
        w, self._worker = self._worker, None
        if w is not None:
            w.wait()
            w.deleteLater()
        self.load_btn.setEnabled(True)
        self.progress.setRange(0, 100)

    def _on_worker_failed(self, msg: str):
        self._end_worker()
        self.console.append(f"ERROR: {msg}")
        self.progress.setValue(0)
        self.load_finished.emit(False)

    def _on_worker_loaded(self, loaded: PatchEngine, report: str):
        self._end_worker()
        # Adopt the worker's engine state into the shared engine every tab
        # holds a reference to (clear first so nothing from the previous
        # file survives, e.g. _sgo_result after loading a plain .bin).
        self.engine.__dict__.clear()
        self.engine.__dict__.update(loaded.__dict__)
        self._show_loaded(self._loading_path, report)
        self.load_finished.emit(True)

    def _do_load(self, path: str):
        """Synchronous load: start the worker and wait for it."""
        if self.start_load(path):
            self.wait_for_load()

    def _show_loaded(self, path: str, report: str):
        info = self.engine.rom_info
        self.console.append(f"Size: {len(self.engine.data):,} bytes")
        variant_str = info.variant.name if info.variant else "Unknown"
        pn = info.vag_part_number or "?"
        self.console.append(f"Variant: {variant_str}")
        self.console.append(f"VAG PN: {pn}")

        results = self.engine.scan_results
        tq = sum(1 for c in results.torque_limiters if c.confidence == "high")
        dtc_count = sum(b.length for b in results.dtc_blocks)
        self.console.append(
            f"✓ {len(results.speed_limiters)} speed limiter candidates"
        )
        self.console.append(
            f"✓ {tq} torque map pairs"
        )
        self.console.append(
            f"✓ {len(results.switch_clusters)} diagnostic switch clusters "
            f"({dtc_count} DTC switches)"
        )

        self.progress.setValue(100)

        # Show auto_report (computed in the worker)
        self.console.append("")
        self.console.append(report)

        # Update info cards
        self._populate_info(info)
        self.info_area.setVisible(True)

        self.file_loaded.emit(path)

    def _populate_info(self, info):
        # Clear existing
        for lay in (self.ecu_layout, self.sec_layout):
            while lay.count():
                w = lay.takeAt(0).widget()    # None for the trailing stretch
                if w is not None:
                    w.deleteLater()

        variant = info.variant.name if info.variant else "?"
        pn = info.vag_part_number or "?"

        # Processor info from variant
        proc = ""
        if info.variant:
            proc = info.variant.processor.value

        ecu_rows = [
            ("Variant", variant),
            ("VAG PN", pn),
            ("Processor", proc or "?"),
            ("File size", f"{len(self.engine.data):,} bytes"),
        ]

        for k, v in ecu_rows:
            self.ecu_layout.addWidget(InfoRow(k, v))
        self.ecu_layout.addStretch()

        # Scanner summary
        results = self.engine.scan_results
        if results:
            speed_n = len(results.speed_limiters)
            torque_n = sum(1 for c in results.torque_limiters if c.confidence == "high")
            ign_n = len(results.ignition_maps)
            vvt_n = len([v for v in results.vvt_maps if v.confidence == "high"])
            aouv_n = len(results.aouv_blocks)
            dtc_n = sum(b.length for b in results.dtc_blocks)
            boost_n = len(results.boost_targets)
            lambda_n = len(results.lambda_tables)
            sec_rows = [
                ("Speed limiters", f"{speed_n} found"),
                ("Torque maps", f"{torque_n} high-confidence"),
                ("Ignition maps", f"{ign_n} found"),
                ("VVT maps", f"{vvt_n} high-confidence"),
                ("Boost targets", f"{boost_n} found"),
                ("Lambda tables", f"{lambda_n} found"),
                ("AOUV blocks", f"{aouv_n} found"),
                ("DTC switches", f"{dtc_n} found"),
            ]
        else:
            sec_rows = [("Scanner", "pending")]

        for k, v in sec_rows:
            color = COLORS["green"] if "✓" in v else None
            self.sec_layout.addWidget(InfoRow(k, v, color))

        # MED17 block layout (scan_binary already found these)
        if results is not None:
            blocks = results.flash_blocks
        else:
            from tricoretool.scanner import find_med17_blocks
            blocks = find_med17_blocks(bytes(self.engine.data))
        if blocks:
            sep = QLabel("Flash Block Layout")
            sep.setObjectName("subtitle")
            sep.setStyleSheet(f"color: {COLORS['blue']}; margin-top: 8px;")
            self.sec_layout.addWidget(sep)
            for b in blocks:
                cal_tag = " ★" if b.block_id == 0x60 else ""
                row_text = (
                    f"0x{b.offset:06X}  {b.name}{cal_tag}  "
                    f"0x{b.size:X} bytes  [{b.identifier}]"
                )
                self.sec_layout.addWidget(InfoRow("Block", row_text))
        self.sec_layout.addStretch()


# =============================================================================
# Tab: Maps
# =============================================================================

class MapsTab(QWidget):
    """Display scanner-discovered calibration maps and data structures."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("Discovered Calibration Maps")
        title.setObjectName("title")
        hdr.addWidget(title)
        hdr.addStretch()
        self.badge = HexBadge("Scanner", COLORS["blue"])
        hdr.addWidget(self.badge)
        layout.addLayout(hdr)

        self.subtitle = QLabel("Load a binary to scan for calibration structures.")
        self.subtitle.setObjectName("subtitle")
        layout.addWidget(self.subtitle)
        layout.addSpacing(8)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Type", "Address", "Size", "Current Value", "Confidence", "Details"
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

    def refresh(self):
        import re
        import struct as _struct

        self.table.setRowCount(0)
        if not self.engine.data:
            return

        data = bytes(self.engine.data)

        from tricoretool.dtc_patches import classify_dtc_blocks
        from tricoretool.fr_database import identify_map_candidate
        from tricoretool.scanner import (
            find_aouv_oil_pressure,
            find_boost_targets,
            find_ignition_maps,
            find_lambda_tables,
            find_rev_limiter,
            find_speed_limiter,
            find_torque_request_map,
        )

        rows = []
        mono = QFont("Consolas", 10)

        def _fr_label(scanner_type, h):
            """Try to match a scanner hit to an FR parameter name."""
            fr = identify_map_candidate(
                scanner_type,
                h.value_range[0] if h.value_range else 0,
                h.value_range[1] if h.value_range else 0,
                h.size_bytes)
            return f" [{fr.name}]" if fr else ""

        # Speed limiters
        for h in find_speed_limiter(data):
            val = _struct.unpack_from("<H", data, h.offset)[0]
            rows.append(("Speed Limiter", h.offset, f"{h.size_bytes}B",
                         f"{val / 100:.1f} km/h", h.confidence,
                         h.description[:70] + _fr_label("SPEED_LIMITER", h)))

        # Rev limiters
        for h in find_rev_limiter(data):
            val = _struct.unpack_from("<H", data, h.offset)[0]
            rows.append(("Rev Limiter", h.offset, f"{h.size_bytes}B",
                         f"{val} RPM", h.confidence,
                         h.description[:70] + _fr_label("REV_LIMITER", h)))

        # Torque maps
        for h in find_torque_request_map(data):
            m = re.search(r'= ([\d.]+) Nm', h.description)
            nm = m.group(1) if m else "?"
            rows.append(("Torque Request", h.offset, f"{h.size_bytes}B",
                         f"{nm} Nm", h.confidence,
                         h.description[:70] + _fr_label("TORQUE_MAP", h)))

        # Boost targets
        for h in find_boost_targets(data):
            peak = h.value_range[1] if h.value_range else 0
            rows.append(("Boost Target", h.offset, f"{h.size_bytes}B",
                         f"{peak} mbar peak", h.confidence,
                         h.description[:70] + _fr_label("BOOST_MAP", h)))

        # Lambda enrichment tables
        for h in find_lambda_tables(data):
            min_l = h.value_range[0] / 128.0 if h.value_range else 0
            max_l = h.value_range[1] / 128.0 if h.value_range else 0
            rows.append(("Lambda Table", h.offset, f"{h.size_bytes}B",
                         f"\u03bb {min_l:.2f}\u2013{max_l:.2f}", h.confidence,
                         h.description[:70] + _fr_label("LAMBDA_TABLE", h)))

        # Ignition timing maps (KFZW family, 12x16)
        for h in find_ignition_maps(data):
            min_deg = h.value_range[0] * 0.0075 if h.value_range else 0
            max_deg = h.value_range[1] * 0.0075 if h.value_range else 0
            rows.append(("Ignition Map", h.offset, f"{h.size_bytes}B",
                         f"{min_deg:.1f}\u2013{max_deg:.1f}\u00b0", h.confidence,
                         h.description[:70] + _fr_label("IGNITION_MAP", h)))

        # VVT / cam timing maps (high-confidence only — ~10 per binary)
        from tricoretool.scanner import find_vvt_maps
        for h in find_vvt_maps(data):
            if h.confidence != "high":
                continue
            rows.append(("VVT Map", h.offset, f"{h.size_bytes}B",
                         f"range {h.value_range[0]}-{h.value_range[1]}",
                         h.confidence,
                         h.description[:70] + _fr_label("VVT_MAP", h)))

        # Rail pressure maps
        from tricoretool.scanner import find_rail_pressure_maps
        for h in find_rail_pressure_maps(data):
            rows.append(("Rail Pressure", h.offset, f"{h.size_bytes}B",
                         f"{h.value_range[0]*0.1:.0f}-{h.value_range[1]*0.1:.0f} bar",
                         h.confidence,
                         h.description[:70] + _fr_label("RAIL_PRESSURE_MAP", h)))

        # AOUV oil pressure control
        for h in find_aouv_oil_pressure(data):
            rows.append(("Oil Pressure", h.offset, f"{h.size_bytes}B",
                         "AOUV block", h.confidence,
                         h.description[:80]))

        # DTC blocks
        analysis = classify_dtc_blocks(data)
        for block in analysis.all_blocks:
            enabled = sum(1 for b in block.switches if b == 0x01)
            rows.append(("DTC Block", block.address, f"{block.length}B",
                         f"{enabled}/{block.length} enabled",
                         "high", "DFC switch block"))

        # Populate table
        self.table.setRowCount(len(rows))
        for row_idx, (type_str, offset, size, value, conf, detail) in enumerate(rows):
            type_item = QTableWidgetItem(type_str)
            type_item.setForeground(QColor(COLORS["blue_bright"]))
            type_item.setFont(mono)
            self.table.setItem(row_idx, 0, type_item)

            addr_item = QTableWidgetItem(f"0x{offset:06X}")
            addr_item.setFont(mono)
            addr_item.setForeground(QColor(COLORS["yellow"]))
            self.table.setItem(row_idx, 1, addr_item)

            size_item = QTableWidgetItem(size)
            size_item.setFont(mono)
            self.table.setItem(row_idx, 2, size_item)

            self.table.setItem(row_idx, 3, QTableWidgetItem(value))

            conf_item = QTableWidgetItem(conf)
            if conf in ("high", "confirmed"):
                conf_item.setForeground(QColor(COLORS["green"]))
            elif conf == "medium":
                conf_item.setForeground(QColor(COLORS["yellow"]))
            self.table.setItem(row_idx, 4, conf_item)

            self.table.setItem(row_idx, 5, QTableWidgetItem(detail))

        total = len(rows)
        self.badge.setText(f"{total} found")
        self.badge.setStyleSheet(
            f"background-color: {COLORS['green']}22; color: {COLORS['green']}; "
            f"border: 1px solid {COLORS['green']}44; border-radius: 3px; "
            f"padding: 2px 6px; font-family: Consolas; font-size: 11px;"
        )
        self.subtitle.setText(
            f"Scanner detected {total} calibration structures. "
            f"Use Tune tab to modify values, DTC tab to manage diagnostics."
        )


# =============================================================================
# Tab: Calibration (Tune)
# =============================================================================

class CalibrationTab(QWidget):
    """Scanner-driven calibration patching — speed, rev, torque, boost."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine
        self.file_path = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        # Header
        title = QLabel("Calibration Tuning")
        title.setObjectName("title")
        layout.addWidget(title)

        self.status_label = QLabel("Load a TriCore binary to see detected values.")
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addSpacing(8)

        # Scanner results + input fields
        self.fields_layout = QVBoxLayout()
        layout.addLayout(self.fields_layout)

        self.inputs = {}  # name -> (detected_label, input_field)

        for name, label, unit, default in [
            ("speed", "Speed Limiter", "km/h", ""),
            ("rev", "Rev Limiter", "RPM", ""),
            ("torque", "Torque Request (WOT)", "Nm", ""),
            ("boost", "Boost Target (peak)", "mbar", ""),
        ]:
            row = QHBoxLayout()
            lbl = QLabel(f"{label}:")
            lbl.setMinimumWidth(180)
            row.addWidget(lbl)

            detected = QLabel("—")
            detected.setMinimumWidth(120)
            detected.setObjectName("mono")
            row.addWidget(detected)

            arrow = QLabel(" → ")
            row.addWidget(arrow)

            inp = QLineEdit()
            inp.setPlaceholderText(f"New {unit}")
            inp.setMaximumWidth(120)
            row.addWidget(inp)

            unit_lbl = QLabel(unit)
            row.addWidget(unit_lbl)
            row.addStretch()

            self.fields_layout.addLayout(row)
            self.inputs[name] = (detected, inp)

        layout.addSpacing(12)

        # --- Standalone ECU Presets ---
        presets_group = QGroupBox("Standalone ECU Presets")
        presets_layout = QVBoxLayout(presets_group)

        presets_desc = QLabel(
            "Named patch groups for motorsport modifications. "
            "Each preset modifies specific Bosch FR parameters "
            "to give full user control of the ECU."
        )
        presets_desc.setObjectName("subtitle")
        presets_desc.setWordWrap(True)
        presets_layout.addWidget(presets_desc)

        from tricoretool.standalone_presets import PRESETS
        self.preset_checks = {}
        preset_grid = QGridLayout()

        for idx, (key, preset) in enumerate(PRESETS.items()):
            row_i = idx // 2
            col_i = idx % 2

            cb = QCheckBox(f"  {preset.name}")
            cb.setToolTip(
                f"{preset.description}\n\n"
                f"Category: {preset.category}\n"
                f"Parameters: {len(preset.params)}\n"
                f"{preset.warning}" if preset.warning else preset.description
            )
            cb.setEnabled(False)
            self.preset_checks[key] = cb
            preset_grid.addWidget(cb, row_i, col_i)

        presets_layout.addLayout(preset_grid)

        self.preset_apply_btn = QPushButton("  Apply Selected Presets  ")
        self.preset_apply_btn.setEnabled(False)
        self.preset_apply_btn.clicked.connect(self._apply_standalone_presets)
        presets_layout.addWidget(self.preset_apply_btn)

        layout.addWidget(presets_group)

        # Checksum checkbox
        self.cs_check = QCheckBox("Fix checksums after patching (required for OBD flash)")
        self.cs_check.setChecked(True)
        layout.addWidget(self.cs_check)

        # Apply button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.apply_btn = QPushButton("  Apply Calibration Patches  ")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self._on_apply)
        btn_row.addWidget(self.apply_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Log
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(150)
        layout.addWidget(self.log)
        layout.addStretch()

    # Every editing screen works on the engine's one working image, so the
    # Export tab (and each screen's own Save) sees the edits made everywhere.
    @property
    def data(self):
        return self.engine.data

    def refresh(self):
        """Scan the loaded binary and populate detected values."""
        import struct as _struct
        if not self.engine.data:
            return

        self.file_path = self.engine.file_path

        # Check TriCore (reuse the load-time identification if unmodified)
        if self.engine.rom_info is not None and bytes(self.data) == self.engine.original:
            info = self.engine.rom_info
        else:
            info = identify_rom(bytes(self.data))
        if info.variant and not info.variant.is_tricore:
            self.status_label.setText(
                f"⚠ {info.variant.name} ({info.variant.processor.value}) — "
                f"not TriCore. Calibration patches cannot be applied."
            )
            self.apply_btn.setEnabled(False)
            return

        variant = info.variant.name if info.variant else "Unknown"
        self.status_label.setText(f"ECU: {variant} — scanning calibration maps...")

        from tricoretool.scanner import (
            find_boost_targets,
            find_rev_limiter,
            find_speed_limiter,
        )

        # Speed
        ctx = [h for h in find_speed_limiter(bytes(self.data))
               if "context fingerprint" in h.description]
        if ctx:
            v = _struct.unpack_from("<H", self.data, ctx[0].offset)[0] / 100
            self.inputs["speed"][0].setText(f"{v:.1f} km/h")
        else:
            self.inputs["speed"][0].setText("not found")

        # Rev
        conf = [h for h in find_rev_limiter(bytes(self.data))
                if h.confidence == "confirmed"]
        if conf:
            v = _struct.unpack_from("<H", self.data, conf[0].offset)[0]
            self.inputs["rev"][0].setText(f"{v} RPM")
        else:
            self.inputs["rev"][0].setText("not found")

        # Torque
        from tricoretool.cal_patches import locate_torque_request
        trq = locate_torque_request(bytes(self.data))
        if trq:
            self.inputs["torque"][0].setText(f"{trq['old_raw'] / 10:.0f} Nm")
        else:
            self.inputs["torque"][0].setText("not found")

        # Boost
        bst = find_boost_targets(bytes(self.data))
        if bst:
            self.inputs["boost"][0].setText(f"{bst[0].value_range[1]} mbar")
        else:
            self.inputs["boost"][0].setText("not found")

        self.apply_btn.setEnabled(True)
        self.preset_apply_btn.setEnabled(True)
        for cb in self.preset_checks.values():
            cb.setEnabled(True)
        self.status_label.setText(
            f"ECU: {variant} — scan complete. Enter new values and apply."
        )

    def _apply_standalone_presets(self):
        """Apply selected standalone presets using the preset engine."""
        from PyQt5.QtWidgets import QMessageBox

        from tricoretool.preset_engine import apply_preset, format_apply_result
        from tricoretool.standalone_presets import PRESETS

        selected = [k for k, cb in self.preset_checks.items() if cb.isChecked()]
        if not selected:
            self.log.append("No presets selected.")
            return

        # Check prerequisites and auto-add
        warnings = []
        total_params = 0
        for key in list(selected):
            preset = PRESETS[key]
            total_params += len(preset.params)
            if preset.warning:
                warnings.append(f"• {preset.name}: {preset.warning}")
            for req in preset.requires:
                if req not in selected:
                    selected.append(req)
                    total_params += len(PRESETS[req].params)
                    warnings.append(
                        f"• {PRESETS[req].name} auto-added "
                        f"(required by {preset.name})"
                    )

        msg = f"Apply {len(selected)} preset(s) ({total_params} parameters):\n\n"
        msg += "\n".join(f"  ✓ {PRESETS[k].name}" for k in selected)
        if warnings:
            msg += "\n\n⚠ WARNINGS:\n" + "\n".join(warnings)
        msg += "\n\nThis will modify the binary in memory. Continue?"

        reply = QMessageBox.question(
            self, "Apply Standalone Presets", msg,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            self.log.append("Preset application cancelled.")
            return

        self.log.clear()
        self.log.append(f"Applying {len(selected)} presets...\n")

        # Like the calibration setters: run each preset on a stock copy and
        # transplant only the bytes it changed, so presets find their targets
        # even after other screens' edits, and re-applying doesn't compound.
        stock = self.engine.original
        for key in selected:
            preset = PRESETS[key]
            scratch = bytearray(stock)
            result = apply_preset(scratch, preset)
            for r in diff_binaries(stock, scratch, min_gap=1):
                self.data[r.offset:r.offset + r.length] = r.modified
            self.log.append(format_apply_result(result))
            self.log.append("")

        self.log.append(
            "Done. Changes are in the working image — save it here with "
            "'Apply Calibration Patches' or from the Export tab."
        )

    def _on_apply(self):
        """Apply all calibration patches with entered values."""
        from tricoretool.cal_patches import (
            set_boost_target,
            set_rev_limiter,
            set_speed_limiter,
            set_torque_request,
        )
        from tricoretool.checksum_correction import correct_checksums

        self.log.clear()
        applied = 0

        # Setters locate their target by fingerprinting the data they're given,
        # and a value already moved out of the scanner's range (e.g. VMAX
        # 280 km/h) won't be found again. So run each setter on a fresh copy
        # of the stock image, then transplant only the bytes it changed into
        # the working copy — preserving standalone-preset edits already made
        # in memory. (Never re-read self.file_path: for .sgo/.frf that's the
        # container, not the unpacked flash.)
        stock = self.engine.original

        for name, setter, converter in [
            ("speed", set_speed_limiter, float),
            ("rev", set_rev_limiter, int),
            ("torque", set_torque_request, float),
            ("boost", set_boost_target, int),
        ]:
            text = self.inputs[name][1].text().strip()
            if not text:
                continue
            try:
                value = converter(text)
            except ValueError:
                self.log.append(f"✗ {name}: invalid value '{text}'")
                continue

            scratch = bytearray(stock)
            ok, desc, _, _ = setter(scratch, value)
            icon = "✓" if ok else "✗"
            self.log.append(f"{icon} {desc}")
            if ok:
                # min_gap=1: contiguous runs only, so no untouched stock bytes
                # bridge two changes and clobber a preset edit in between.
                for r in diff_binaries(stock, scratch, min_gap=1):
                    self.data[r.offset:r.offset + r.length] = r.modified
                applied += 1

        if applied == 0:
            if bytes(self.data) == self.engine.original:
                self.log.append("No patches applied — enter values above.")
                return
            # e.g. standalone presets only: save the working image anyway
            self.log.append("No new values entered; saving the working image "
                            "with the changes already made.")

        if self.cs_check.isChecked():
            cs = correct_checksums(self.data)
            self.log.append(
                cs.summary()
            )

        # Save
        from PyQt5.QtWidgets import QFileDialog
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Save patched binary", "", "Binary files (*.bin *.MPC);;All (*)"
        )
        if out_path:
            with open(out_path, "wb") as f:
                f.write(self.data)
            what = f"{applied} patches" if applied else "Working image"
            self.log.append(f"✓ {what} saved to {out_path}")
        else:
            self.log.append("Save cancelled.")


# =============================================================================
# Tab: Patch Summary (scanner-driven overview)
# =============================================================================

class PatchTab(QWidget):
    """Scanner-driven patch overview — shows what was detected and current state."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        title = QLabel("Scanner Results")
        title.setObjectName("title")
        layout.addWidget(title)

        self.status_label = QLabel("Load a binary to scan for patchable calibration data.")
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addSpacing(8)

        # Detected items table
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(5)
        self.results_table.setHorizontalHeaderLabels(
            ["Type", "Current Value", "Address", "Confidence", "Details"])
        self.results_table.horizontalHeader().setStretchLastSection(True)
        self.results_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents)
        layout.addWidget(self.results_table)

        # Info
        info = QLabel(
            "Use the Tune tab to modify speed/rev/torque/boost values. "
            "Use the DTC tab to manage diagnostic fault codes. "
            "All patching is scanner-driven — no profile match required."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()

    def refresh(self):
        """Populate with scanner results."""
        import struct as _struct
        self.results_table.setRowCount(0)

        if not self.engine.data:
            return

        data = bytes(self.engine.data)

        import re

        from tricoretool.dtc_patches import classify_dtc_blocks
        from tricoretool.scanner import (
            find_aouv_oil_pressure,
            find_boost_targets,
            find_ignition_maps,
            find_lambda_tables,
            find_rev_limiter,
            find_speed_limiter,
            find_torque_request_map,
        )

        rows = []

        # Speed limiters
        for h in find_speed_limiter(data):
            val = _struct.unpack_from("<H", data, h.offset)[0]
            kmh = val / 100.0
            rows.append(("Speed Limiter", f"{kmh:.1f} km/h",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # Rev limiters
        for h in find_rev_limiter(data):
            val = _struct.unpack_from("<H", data, h.offset)[0]
            rows.append(("Rev Limiter", f"{val} RPM",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # Torque maps
        for h in find_torque_request_map(data):
            m = re.search(r'= ([\d.]+) Nm', h.description)
            nm = m.group(1) if m else "?"
            rows.append(("Torque Request", f"{nm} Nm",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # Boost targets
        for h in find_boost_targets(data):
            peak = h.value_range[1] if h.value_range else 0
            rows.append(("Boost Target", f"{peak} mbar",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # Lambda enrichment tables
        for h in find_lambda_tables(data):
            min_l = h.value_range[0] / 128.0 if h.value_range else 0
            max_l = h.value_range[1] / 128.0 if h.value_range else 0
            rows.append(("Lambda Table", f"\u03bb {min_l:.2f}\u2013{max_l:.2f}",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # Ignition timing maps
        for h in find_ignition_maps(data):
            min_deg = h.value_range[0] * 0.0075 if h.value_range else 0
            max_deg = h.value_range[1] * 0.0075 if h.value_range else 0
            rows.append(("Ignition Map", f"{min_deg:.1f}\u2013{max_deg:.1f}\u00b0",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # AOUV oil pressure control
        for h in find_aouv_oil_pressure(data):
            rows.append(("Oil Pressure", "AOUV",
                         f"0x{h.offset:06X}", h.confidence, h.description[:80]))

        # DTC blocks
        analysis = classify_dtc_blocks(data)
        for block in analysis.all_blocks:
            enabled = sum(1 for b in block.switches if b == 0x01)
            total = block.length
            rows.append(("DTC Block", f"{enabled}/{total} enabled",
                         f"0x{block.address:06X}", "high",
                         f"{total} diagnostic switches, {enabled} active"))

        # Populate table
        self.results_table.setRowCount(len(rows))
        for i, (type_str, value, addr, conf, detail) in enumerate(rows):
            self.results_table.setItem(i, 0, QTableWidgetItem(type_str))
            self.results_table.setItem(i, 1, QTableWidgetItem(value))

            addr_item = QTableWidgetItem(addr)
            addr_item.setFont(QFont("Consolas", 11))
            self.results_table.setItem(i, 2, addr_item)

            conf_item = QTableWidgetItem(conf)
            if conf == "high" or conf == "confirmed":
                conf_item.setForeground(QColor(COLORS["green"]))
            elif conf == "medium":
                conf_item.setForeground(QColor(COLORS["yellow"]))
            self.results_table.setItem(i, 3, conf_item)

            self.results_table.setItem(i, 4, QTableWidgetItem(detail))

        self.status_label.setText(
            f"Scanner found {len(rows)} patchable items. "
            f"Use Tune tab for calibration and DTC tab for diagnostics."
        )


# =============================================================================
# Tab: DTC Management (scanner-driven)
# =============================================================================

class DTCTab(QWidget):
    """Scanner-driven DTC management — detect, view, and patch fault codes."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine
        # Offsets this tab has changed in the shared working image, so
        # presets and Restore All can undo DTC edits without touching edits
        # made on other screens.
        self._touched: set[int] = set()
        self.file_path = None
        self.analysis = None

        # Everything sits in a scroll area, so on a small window the tables
        # keep a usable height and the page scrolls instead.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 16, 16, 16)

        # Header
        title = QLabel("Diagnostic Trouble Codes (DTC)")
        title.setObjectName("title")
        layout.addWidget(title)

        self.status_label = QLabel("Load a TriCore binary to scan for DTC blocks.")
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addSpacing(8)

        # DTC block summary cards
        self.summary_layout = QHBoxLayout()
        layout.addLayout(self.summary_layout)
        layout.addSpacing(8)

        # Preset buttons
        preset_group = QGroupBox("DTC Presets")
        preset_layout = QGridLayout(preset_group)

        self.preset_buttons = {}
        presets = [
            ("emissions_off", "Emissions Off",
             "Disable cat/O2/EGR/SAI/EVAP monitors only.\n"
             "For: cat delete, exhaust mods, decat."),
            ("all_off", "All DTCs Off",
             "Disable every per-fault switch (DFC tables).\n"
             "For: engine swaps, race builds."),
            ("swap_kit", "⚠ Engine Swap Kit",
             "Maximum suppression: DFC + enable blocks.\n"
             "For: swaps into different chassis/boats."),
        ]

        tooltips = {
            "emissions_off": (
                "Disables the named emissions monitors only: catalyst, O2\n"
                "sensors and heaters, EGR, secondary air, EVAP, exhaust temp.\n"
                "Other diagnostics stay active. Only switches whose address\n"
                "is certain in this file are changed (MED17.5 CD block);\n"
                "the log lists the ones left on.\n"
                "Use after removing catalytic converters or O2 sensors.\n"
                "Illegal for road use in most jurisdictions."
            ),
            "all_off": (
                "Turns off every switch in the per-fault DFC tables, so\n"
                "no fault codes are stored. Category enable blocks are\n"
                "left alone (Engine Swap Kit turns those off too).\n"
                "Use for dedicated race cars or off-road vehicles.\n"
                "Illegal for road use in most jurisdictions."
            ),
            "swap_kit": (
                "MAXIMUM suppression — All DTCs Off, plus every\n"
                "category enable block. If the file has no enable\n"
                "blocks, the result is the same as All DTCs Off.\n"
                "Use when swapping an engine into a different chassis\n"
                "where sensors and wiring do not match the ECU.\n"
                "Illegal for road use. A confirmation dialog will appear."
            ),
        }

        for col, (key, label, desc_text) in enumerate(presets):
            btn = QPushButton(f"  {label}  ")
            btn.setToolTip(tooltips[key])
            btn.setEnabled(False)
            btn.setMinimumHeight(40)
            self.preset_buttons[key] = btn
            preset_layout.addWidget(btn, 0, col)

            desc = QLabel(desc_text)
            desc.setObjectName("subtitle")
            desc.setWordWrap(True)
            desc.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 10px;")
            preset_layout.addWidget(desc, 1, col)

        self.preset_buttons["emissions_off"].clicked.connect(
            lambda: self._apply_preset("emissions_off"))
        self.preset_buttons["all_off"].clicked.connect(
            lambda: self._apply_preset("all_off"))
        self.preset_buttons["swap_kit"].clicked.connect(
            lambda: self._apply_preset("swap_kit"))

        layout.addWidget(preset_group)

        # DTC switch table
        self.table_group = QGroupBox("DFC Switch Table")
        table_layout = QVBoxLayout(self.table_group)

        table_header = QHBoxLayout()
        self.switch_count_label = QLabel("")
        table_header.addWidget(self.switch_count_label)
        table_header.addStretch()
        self.toggle_all_btn = QPushButton("Disable All Shown")
        self.toggle_all_btn.setEnabled(False)
        self.toggle_all_btn.clicked.connect(self._disable_all_shown)
        table_header.addWidget(self.toggle_all_btn)
        self.restore_btn = QPushButton("Restore All")
        self.restore_btn.setEnabled(False)
        self.restore_btn.clicked.connect(self._restore_all)
        table_header.addWidget(self.restore_btn)
        table_layout.addLayout(table_header)

        self.dtc_table = QTableWidget()
        self.dtc_table.setColumnCount(5)
        self.dtc_table.setHorizontalHeaderLabels(
            ["Index", "Address", "FR Name", "State", "Action"])
        self.dtc_table.horizontalHeader().setStretchLastSection(True)
        self.dtc_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents)
        self.dtc_table.verticalHeader().setDefaultSectionSize(30)
        self.dtc_table.setMinimumHeight(220)
        self.dtc_table.setMaximumHeight(320)
        table_layout.addWidget(self.dtc_table)

        layout.addWidget(self.table_group)

        # Bosch Codewords — named diagnostic functions
        cw_group = QGroupBox("Bosch Codewords (Named Diagnostic Functions)")
        cw_layout = QVBoxLayout(cw_group)

        cw_desc = QLabel(
            "Bosch Funktionsrahmen codewords identify diagnostic functions by name "
            "across all MED17/ME17/EDC17 variants. These map to the DFC switches above."
        )
        cw_desc.setObjectName("subtitle")
        cw_desc.setWordWrap(True)
        cw_layout.addWidget(cw_desc)

        self.cw_table = QTableWidget()
        self.cw_table.setColumnCount(4)
        self.cw_table.setHorizontalHeaderLabels(
            ["Codeword", "Function", "Category", "Patch"])
        self.cw_table.horizontalHeader().setStretchLastSection(True)
        self.cw_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents)
        self.cw_table.setMinimumHeight(150)
        self.cw_table.setMaximumHeight(220)
        self.cw_table.setEditTriggers(QTableWidget.NoEditTriggers)
        cw_layout.addWidget(self.cw_table)

        # Cross-ECU patch buttons
        cw_btn_row = QHBoxLayout()
        self.cw_patch_buttons = {}
        from tricoretool.codewords import CROSS_PATCHES
        for key, patch in CROSS_PATCHES.items():
            btn = QPushButton(f"  {patch.name}  ")
            btn.setToolTip(
                f"{patch.description}\n\n"
                f"Codewords: {', '.join(patch.codewords)}"
            )
            btn.setEnabled(False)
            btn.setMinimumHeight(32)
            self.cw_patch_buttons[key] = btn
            cw_btn_row.addWidget(btn)

        for key, btn in self.cw_patch_buttons.items():
            btn.clicked.connect(
                lambda checked, k=key: self._apply_codeword_patch(k))

        cw_layout.addLayout(cw_btn_row)
        layout.addWidget(cw_group)

        # Checksum + save
        save_row = QHBoxLayout()
        self.cs_check = QCheckBox("Fix checksums after patching")
        self.cs_check.setChecked(True)
        save_row.addWidget(self.cs_check)
        save_row.addStretch()
        self.save_btn = QPushButton("  Save Patched Binary  ")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save)
        save_row.addWidget(self.save_btn)
        layout.addLayout(save_row)

        # Log
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        layout.addWidget(self.log)
        layout.addStretch()

    # Every editing screen works on the engine's one working image, so the
    # Export tab (and each screen's own Save) sees the edits made everywhere.
    @property
    def data(self):
        return self.engine.data

    def _undo_own_edits(self):
        """Put back the stock bytes at every offset this tab changed."""
        orig = self.engine.original
        for off in self._touched:
            self.data[off] = orig[off]
        self._touched.clear()

    def _apply_on_stock(self, func):
        """Run ``func(data)`` on a stock copy; transplant only what it changed.

        Running on stock means the DTC/CD finders see the unmodified image
        (and the CD block as stock), whatever other screens have done.
        """
        stock = self.engine.original
        scratch = bytearray(stock)
        result = func(scratch)
        for r in diff_binaries(stock, scratch, min_gap=1):
            self.data[r.offset:r.offset + r.length] = r.modified
            self._touched.update(range(r.offset, r.offset + r.length))
        return result

    def refresh(self):
        """Scan the loaded binary for DTC blocks."""
        if not self.engine.data:
            return

        self._touched = set()
        self.file_path = self.engine.file_path

        from tricoretool.dtc_patches import classify_dtc_blocks
        self.analysis = classify_dtc_blocks(bytes(self.data))

        # Clear summary
        while self.summary_layout.count():
            child = self.summary_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        if not self.analysis.all_blocks:
            self.status_label.setText("No DTC blocks found in this binary.")
            for btn in self.preset_buttons.values():
                btn.setEnabled(False)
            return

        # Summary cards
        total_dtcs = 0
        total_enabled = 0
        for block in self.analysis.all_blocks:
            total_dtcs += block.length
            total_enabled += sum(1 for b in block.switches if b == 0x01)

        total_disabled = total_dtcs - total_enabled
        pct_on = (total_enabled / total_dtcs * 100) if total_dtcs else 0

        for label, value, color in [
            ("DTC Blocks", str(len(self.analysis.all_blocks)), COLORS["blue"]),
            ("Total Switches", str(total_dtcs), COLORS["blue"]),
            ("Enabled", f"{total_enabled} ({pct_on:.0f}%)", COLORS["green"]),
            ("Disabled", str(total_disabled), COLORS["red"] if total_disabled else COLORS["text_muted"]),
        ]:
            card = QFrame()
            card.setStyleSheet(
                f"background-color: {COLORS['bg_card']}; "
                f"border: 1px solid {COLORS['border']}; "
                f"border-radius: 5px; padding: 10px;")
            cl = QVBoxLayout(card)
            cl.setSpacing(2)
            vl = QLabel(value)
            vl.setStyleSheet(f"color: {color}; font-size: 18px; font-weight: bold;")
            vl.setAlignment(Qt.AlignCenter)
            cl.addWidget(vl)
            nl = QLabel(label)
            nl.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 10px;")
            nl.setAlignment(Qt.AlignCenter)
            cl.addWidget(nl)
            self.summary_layout.addWidget(card)

        # Enable preset buttons
        for btn in self.preset_buttons.values():
            btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.toggle_all_btn.setEnabled(True)
        self.restore_btn.setEnabled(True)

        self.status_label.setText(
            f"Found {len(self.analysis.all_blocks)} DFC blocks with "
            f"{total_dtcs} diagnostic switches ({total_enabled} enabled, "
            f"{total_disabled} already disabled)."
        )

        # Populate switch table (primary block)
        self._populate_table()

        # Populate codeword table
        self._populate_codewords()

    def _populate_table(self):
        """Fill the DFC switch table from primary block with FR labels."""
        from tricoretool.fr_database import CORE_DIAGNOSTICS

        self.dtc_table.setRowCount(0)
        block = self.analysis.primary_block if self.analysis else None
        if not block:
            self.switch_count_label.setText("No primary DFC block")
            return

        # Build a CD code lookup by position index
        # CD codes in the FR are ordered by subsystem — we map by index
        cd_by_index = {}
        for idx, param in enumerate(CORE_DIAGNOSTICS):
            cd_by_index[idx] = param

        max_show = min(block.length, 500)
        self.dtc_table.setRowCount(max_show)
        self.switch_count_label.setText(
            f"Primary DFC block: {block.length} entries at 0x{block.address:06X} "
            f"(showing {max_show})")

        for i in range(max_show):
            addr = block.address + i
            val = self.data[addr] if addr < len(self.data) else 0

            idx_item = QTableWidgetItem(f"DFC_{i:04d}")
            idx_item.setFlags(idx_item.flags() & ~Qt.ItemIsEditable)
            self.dtc_table.setItem(i, 0, idx_item)

            addr_item = QTableWidgetItem(f"0x{addr:06X}")
            addr_item.setFlags(addr_item.flags() & ~Qt.ItemIsEditable)
            self.dtc_table.setItem(i, 1, addr_item)

            # FR name — try to match known CD codes
            fr_name = ""
            if i < len(CORE_DIAGNOSTICS):
                p = CORE_DIAGNOSTICS[i]
                fr_name = f"{p.name} — {p.english}"
            fr_item = QTableWidgetItem(fr_name)
            fr_item.setFlags(fr_item.flags() & ~Qt.ItemIsEditable)
            if fr_name:
                fr_item.setForeground(QColor(COLORS["blue"]))
            self.dtc_table.setItem(i, 2, fr_item)

            if val == 0x01:
                state = QTableWidgetItem("ON")
                state.setForeground(QColor(COLORS["green"]))
            else:
                state = QTableWidgetItem("OFF")
                state.setForeground(QColor(COLORS["red"]))
            state.setFlags(state.flags() & ~Qt.ItemIsEditable)
            self.dtc_table.setItem(i, 3, state)

            btn = QPushButton("Disable" if val == 0x01 else "Enable")
            btn.setMinimumWidth(90)
            btn.setFixedHeight(24)
            btn.setStyleSheet("padding: 2px 12px;")
            btn.clicked.connect(lambda checked, idx=i, a=addr: self._toggle_switch(idx, a))
            self.dtc_table.setCellWidget(i, 4, btn)

    def _toggle_switch(self, row: int, addr: int):
        """Toggle a single DFC switch."""
        if addr >= len(self.data):
            return
        current = self.data[addr]
        new_val = 0x00 if current == 0x01 else 0x01
        self.data[addr] = new_val
        self._touched.add(addr)

        state_text = "ON" if new_val == 0x01 else "OFF"
        color = COLORS["green"] if new_val == 0x01 else COLORS["red"]
        state_item = QTableWidgetItem(state_text)
        state_item.setForeground(QColor(color))
        state_item.setFlags(state_item.flags() & ~Qt.ItemIsEditable)
        self.dtc_table.setItem(row, 3, state_item)

        btn_text = "Disable" if new_val == 0x01 else "Enable"
        btn = self.dtc_table.cellWidget(row, 4)
        if btn:
            btn.setText(btn_text)

        # Show FR name in log if known
        from tricoretool.fr_database import CORE_DIAGNOSTICS
        fr_name = ""
        if row < len(CORE_DIAGNOSTICS):
            fr_name = f" ({CORE_DIAGNOSTICS[row].name})"
        action = "disabled" if new_val == 0x00 else "re-enabled"
        self.log.append(f"DFC_{row:04d}{fr_name} at 0x{addr:06X} {action}")

    def _apply_preset(self, preset: str):
        """Apply a DTC preset with confirmation dialog."""
        from PyQt5.QtWidgets import QMessageBox

        preset_info = {
            "emissions_off": {
                "name": "Emissions Off",
                "warning": (
                    "This will disable O2/catalyst/SAI/EVAP diagnostic monitoring.\n\n"
                    "• Intended for: cat delete, exhaust mods, decat pipes\n"
                    "• The ECU will no longer detect or report emissions faults\n"
                    "• This modification is illegal for road use in most jurisdictions\n\n"
                    "Do you want to proceed?"
                ),
            },
            "all_off": {
                "name": "All DTCs Off",
                "warning": (
                    "This will disable every per-fault diagnostic switch.\n\n"
                    "• The check engine light will NOT illuminate for ANY fault\n"
                    "• Sensor failures, misfires, and mechanical faults will be silent\n"
                    "• Intended for: engine swaps, race builds, off-road only\n"
                    "• This modification is illegal for road use in most jurisdictions\n\n"
                    "Do you want to proceed?"
                ),
            },
            "swap_kit": {
                "name": "Engine Swap Kit",
                "warning": (
                    "This applies MAXIMUM diagnostic suppression:\n"
                    "  1. All per-fault DFC entries disabled\n"
                    "  2. All category enable blocks disabled\n\n"
                    "• NO diagnostic monitoring will remain active\n"
                    "• The ECU will not detect any faults whatsoever\n"
                    "• Intended for: engine swaps into different chassis/boats\n"
                    "• This is the most aggressive DTC suppression option\n"
                    "• This modification is illegal for road use\n\n"
                    "Do you want to proceed?"
                ),
            },
        }

        info = preset_info[preset]
        reply = QMessageBox.warning(
            self,
            f"Confirm: {info['name']}",
            info["warning"],
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply != QMessageBox.Yes:
            self.log.append(f"Preset '{info['name']}' cancelled by user.")
            return

        from tricoretool.dtc_patches import (
            classify_dtc_blocks,
            dtc_all_off,
            dtc_emissions_off,
            dtc_swap_kit,
        )

        try:
            # Presets are alternatives: undo this tab's earlier DTC edits and
            # run the preset on the stock image (the engine's unpacked
            # original — for .sgo/.frf the file on disk is the container).
            # Edits made on other screens are kept.
            self._undo_own_edits()
            stock_analysis = classify_dtc_blocks(self.engine.original)

            preset_map = {
                "emissions_off": dtc_emissions_off,
                "all_off": dtc_all_off,
                "swap_kit": dtc_swap_kit,
            }

            func = preset_map[preset]
            result = self._apply_on_stock(lambda d: func(d, stock_analysis))

            self.log.append(f"\n{'='*50}")
            self.log.append(f"Preset: {info['name']}")
            self.log.append(f"{'='*50}")
            self.log.append(f"{'✓' if result.success else '✗'} {result.description}")
            for w in result.warnings:
                self.log.append(f"  ⚠ {w}")

            # Re-scan and refresh table
            self.analysis = classify_dtc_blocks(bytes(self.data))
            self._populate_table()

            # Update summary
            total_enabled = sum(
                sum(1 for b in block.switches if b == 0x01)
                for block in self.analysis.all_blocks
            )
            self.status_label.setText(
                f"Preset applied. {total_enabled} DTCs still enabled "
                f"({result.dtcs_disabled} disabled by this operation)."
            )

        except Exception as e:
            self.log.append(f"\n✗ Preset '{info['name']}' failed: {e}")
            QMessageBox.critical(
                self,
                "Preset Failed",
                f"The '{info['name']}' preset encountered an error:\n\n{e}\n\n"
                f"The binary may be partially modified. Use 'Restore All' to revert.",
            )

    def _apply_codeword_patch(self, key: str):
        """Disable one Cross-ECU codeword group (adds to earlier DTC edits)."""
        from PyQt5.QtWidgets import QMessageBox

        from tricoretool.codewords import CROSS_PATCHES
        from tricoretool.dtc_patches import classify_dtc_blocks, dtc_disable_codewords

        patch = CROSS_PATCHES[key]
        reply = QMessageBox.warning(
            self,
            f"Confirm: {patch.name}",
            f"{patch.description}\n\nCodewords: {', '.join(patch.codewords)}\n\n"
            "This modification is illegal for road use in most jurisdictions.\n\n"
            "Do you want to proceed?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            self.log.append(f"'{patch.name}' cancelled by user.")
            return

        result = self._apply_on_stock(
            lambda d: dtc_disable_codewords(d, patch.codewords, label=patch.name))
        self.log.append(f"{'✓' if result.success else '✗'} {result.description}")
        for w in result.warnings:
            self.log.append(f"  ⚠ {w}")
        self.analysis = classify_dtc_blocks(bytes(self.data))
        self._populate_table()

    def _disable_all_shown(self):
        """Disable all switches currently shown in the table."""
        block = self.analysis.primary_block if self.analysis else None
        if not block:
            return

        count = 0
        for i in range(min(block.length, 500)):
            addr = block.address + i
            if addr < len(self.data) and self.data[addr] == 0x01:
                self.data[addr] = 0x00
                self._touched.add(addr)
                count += 1

        self.log.append(f"Disabled {count} switches in primary DFC block")
        from tricoretool.dtc_patches import classify_dtc_blocks
        self.analysis = classify_dtc_blocks(bytes(self.data))
        self._populate_table()

    def _restore_all(self):
        """Undo every DTC edit made on this tab (other screens' edits stay)."""
        if self.engine.original is not None:
            n = len(self._touched)
            self._undo_own_edits()
            from tricoretool.dtc_patches import classify_dtc_blocks
            self.analysis = classify_dtc_blocks(bytes(self.data))
            self._populate_table()
            self.log.append(f"Restored {n} DTC bytes to stock "
                            "(edits from other screens kept)")

    def _save(self):
        """Save patched binary with optional checksum correction."""
        if self.data is None:
            return

        if self.cs_check.isChecked():
            from tricoretool.checksum_correction import correct_checksums
            cs = correct_checksums(self.data)
            self.log.append(
                cs.summary())

        out_path, _ = QFileDialog.getSaveFileName(
            self, "Save patched binary", "", "Binary files (*.bin *.MPC);;All (*)")
        if out_path:
            with open(out_path, "wb") as f:
                f.write(self.data)
            self.log.append(f"✓ Saved to {out_path}")
        else:
            self.log.append("Save cancelled.")

    def _populate_codewords(self):
        """Fill the codeword reference table."""
        from tricoretool.codewords import get_switch_codewords

        codewords = get_switch_codewords()
        self.cw_table.setRowCount(len(codewords))

        for i, cw in enumerate(codewords):
            name_item = QTableWidgetItem(cw.name)
            name_item.setForeground(QColor(COLORS["yellow"]))
            name_item.setFont(QFont("Consolas", 10))
            self.cw_table.setItem(i, 0, name_item)

            func_item = QTableWidgetItem(cw.english)
            self.cw_table.setItem(i, 1, func_item)

            cat_item = QTableWidgetItem(cw.category.value.replace("_", " ").title())
            cat_item.setForeground(QColor(COLORS["text_muted"]))
            self.cw_table.setItem(i, 2, cat_item)

            patch_item = QTableWidgetItem(
                f"0x{cw.stock_value:02X} \u2192 0x{cw.patch_value:02X}")
            patch_item.setFont(QFont("Consolas", 10))
            self.cw_table.setItem(i, 3, patch_item)

        # Enable a codeword patch button only if at least one of its
        # codewords can be located in this file (dry run on a stock copy).
        from tricoretool.codewords import CROSS_PATCHES
        from tricoretool.dtc_patches import dtc_disable_codewords
        info = self.engine.rom_info
        variant = info.variant if info is not None else None
        for key, btn in self.cw_patch_buttons.items():
            names = CROSS_PATCHES[key].codewords
            dry = dtc_disable_codewords(bytearray(self.engine.original), names,
                                        variant=variant)
            btn.setEnabled(dry.success)
            base = btn.toolTip().split("\n\n⚠")[0]
            if not dry.success:
                base += ("\n\n⚠ Not available: no address known for these "
                         "codewords in this file.")
            elif dry.not_found:
                base += "\n\n⚠ Not located in this file: " + ", ".join(dry.not_found)
            btn.setToolTip(base)


# =============================================================================
# Tab: IMMO (Immobilizer — EEPROM-based, own file load/save)
# =============================================================================

class ImmoTab(QWidget):
    """Immobilizer EEPROM analysis and IMMO-OFF tool."""

    KEY_BLOCK_ADDRS = [
        0x0080, 0x0100, 0x0180,
        0x2280, 0x2300, 0x2380, 0x2400, 0x2480, 0x2500,
        0x2900, 0x2980, 0x2A00,
    ]
    KEY_OFFSET = 8
    KEY_LENGTH = 23
    VIN_OFFSET = 0x20
    VIN_LENGTH = 17
    BLOCK_SIZE = 0x80
    CHECKSUM_OFFSET = 0x7C

    def __init__(self):
        super().__init__()
        self.eeprom_data = None
        self.eeprom_path = None
        self.immo_off_data = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Immobilizer (IMMO) \u2014 EEPROM Tool")
        title.setObjectName("title")
        layout.addWidget(title)

        desc = QLabel(
            "Load an EEPROM dump (128KB .bin) to analyze IMMO key blocks. "
            "For IMMO-OFF, load both stock and IMMO-OFF dumps to generate the patch.")
        desc.setObjectName("subtitle")
        desc.setWordWrap(True)
        layout.addWidget(desc)
        layout.addSpacing(8)

        load_row = QHBoxLayout()
        self.load_stock_btn = QPushButton("  Load EEPROM Dump  ")
        self.load_stock_btn.clicked.connect(self._load_eeprom)
        load_row.addWidget(self.load_stock_btn)

        self.load_immo_off_btn = QPushButton("  Load IMMO-OFF Reference  ")
        self.load_immo_off_btn.setObjectName("secondary")
        self.load_immo_off_btn.setToolTip(
            "Load a known-good IMMO-OFF EEPROM for the same ECU.\n"
            "The tool will diff them and show exactly what changed.")
        self.load_immo_off_btn.clicked.connect(self._load_immo_off_ref)
        self.load_immo_off_btn.setEnabled(False)
        load_row.addWidget(self.load_immo_off_btn)
        load_row.addStretch()
        layout.addLayout(load_row)

        self.status_label = QLabel("No EEPROM loaded.")
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addSpacing(8)

        self.info_layout = QHBoxLayout()
        layout.addLayout(self.info_layout)
        layout.addSpacing(8)

        block_group = QGroupBox("IMMO Key Blocks")
        block_layout = QVBoxLayout(block_group)
        self.block_table = QTableWidget()
        self.block_table.setColumnCount(6)
        self.block_table.setHorizontalHeaderLabels(
            ["Block", "Address", "Key (hex)", "VIN", "Header", "Checksum"])
        self.block_table.horizontalHeader().setStretchLastSection(True)
        self.block_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents)
        self.block_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.block_table.setMaximumHeight(300)
        block_layout.addWidget(self.block_table)
        layout.addWidget(block_group)

        diff_group = QGroupBox("IMMO-OFF Diff")
        diff_layout = QVBoxLayout(diff_group)
        self.diff_status = QLabel("Load both dumps to see diff.")
        self.diff_status.setObjectName("subtitle")
        self.diff_status.setWordWrap(True)
        diff_layout.addWidget(self.diff_status)
        self.diff_table = QTableWidget()
        self.diff_table.setColumnCount(4)
        self.diff_table.setHorizontalHeaderLabels(
            ["Offset", "Stock", "IMMO-OFF", "Region"])
        self.diff_table.horizontalHeader().setStretchLastSection(True)
        self.diff_table.setMaximumHeight(200)
        self.diff_table.setEditTriggers(QTableWidget.NoEditTriggers)
        diff_layout.addWidget(self.diff_table)
        layout.addWidget(diff_group)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.apply_btn = QPushButton("  Apply IMMO-OFF && Save  ")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self._apply_and_save)
        save_row.addWidget(self.apply_btn)
        self.save_btn = QPushButton("  Save Current EEPROM  ")
        self.save_btn.setObjectName("secondary")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save_eeprom)
        save_row.addWidget(self.save_btn)
        layout.addLayout(save_row)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        layout.addWidget(self.log)
        layout.addStretch()

    def _load_eeprom(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load EEPROM Dump", "",
            "EEPROM dumps (*.bin *.eep *.dump);;All (*)")
        if not path:
            return
        data = open(path, "rb").read()
        if len(data) < 0x2B00:
            self.status_label.setText(
                f"\u2717 File too small ({len(data):,}B). Need 128KB EEPROM.")
            return
        self.eeprom_data = bytearray(data)
        self.eeprom_path = path
        self.load_immo_off_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self._analyze()
        self.log.append(f"Loaded: {Path(path).name} ({len(data):,}B)")

    def _load_immo_off_ref(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load IMMO-OFF Reference EEPROM", "",
            "EEPROM dumps (*.bin *.eep *.dump);;All (*)")
        if not path:
            return
        data = open(path, "rb").read()
        if len(data) != len(self.eeprom_data):
            self.diff_status.setText(
                f"\u2717 Size mismatch: stock={len(self.eeprom_data):,}B, "
                f"ref={len(data):,}B")
            return
        self.immo_off_data = bytearray(data)
        self._compute_diff()
        self.log.append(f"Loaded IMMO-OFF ref: {Path(path).name}")

    def _analyze(self):
        import re
        import struct
        data = self.eeprom_data
        while self.info_layout.count():
            child = self.info_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        first_key = None
        vin = None
        keys_found = 0
        keys_identical = True

        for addr in self.KEY_BLOCK_ADDRS:
            if addr + self.BLOCK_SIZE > len(data):
                continue
            key = bytes(data[addr + self.KEY_OFFSET:
                             addr + self.KEY_OFFSET + self.KEY_LENGTH])
            if first_key is None:
                first_key = key
            elif key != first_key:
                keys_identical = False
            keys_found += 1
            if vin is None:
                vb = data[addr + self.VIN_OFFSET:
                          addr + self.VIN_OFFSET + self.VIN_LENGTH]
                try:
                    vs = bytes(vb).decode("ascii")
                    if re.match(r'^[A-HJ-NPR-Z0-9]{17}$', vs):
                        vin = vs
                except (UnicodeDecodeError, ValueError):
                    pass

        for label, value, color in [
            ("Key Blocks", f"{keys_found}/12",
             COLORS["green"] if keys_found == 12 else COLORS["yellow"]),
            ("Keys Match", "Yes" if keys_identical else "No",
             COLORS["green"] if keys_identical else COLORS["red"]),
            ("VIN", vin or "Not found",
             COLORS["blue"] if vin else COLORS["text_muted"]),
            ("Size", f"{len(data) // 1024} KB", COLORS["blue"]),
        ]:
            card = QFrame()
            card.setStyleSheet(
                f"background-color: {COLORS['bg_card']}; "
                f"border: 1px solid {COLORS['border']}; "
                f"border-radius: 5px; padding: 10px;")
            cl = QVBoxLayout(card)
            cl.setSpacing(2)
            vl = QLabel(value)
            vl.setStyleSheet(
                f"color: {color}; font-size: 14px; font-weight: bold;")
            vl.setAlignment(Qt.AlignCenter)
            cl.addWidget(vl)
            nl = QLabel(label)
            nl.setStyleSheet(
                f"color: {COLORS['text_muted']}; font-size: 10px;")
            nl.setAlignment(Qt.AlignCenter)
            cl.addWidget(nl)
            self.info_layout.addWidget(card)

        mono = QFont("Consolas", 10)
        self.block_table.setRowCount(keys_found)
        for i, addr in enumerate(self.KEY_BLOCK_ADDRS):
            if addr + self.BLOCK_SIZE > len(data):
                break
            block = data[addr:addr + self.BLOCK_SIZE]
            key = bytes(block[self.KEY_OFFSET:
                              self.KEY_OFFSET + self.KEY_LENGTH])
            hdr = struct.unpack_from("<H", block, 2)[0]
            cksum = struct.unpack_from("<I", block, self.CHECKSUM_OFFSET)[0]
            vb = bytes(block[self.VIN_OFFSET:
                             self.VIN_OFFSET + self.VIN_LENGTH])
            try:
                vs = vb.decode("ascii", errors="replace")
            except Exception:
                vs = "?"

            self.block_table.setItem(i, 0, QTableWidgetItem(f"#{i+1}"))
            a = QTableWidgetItem(f"0x{addr:05X}")
            a.setFont(mono)
            a.setForeground(QColor(COLORS["yellow"]))
            self.block_table.setItem(i, 1, a)
            k = QTableWidgetItem(key[:8].hex().upper() + "...")
            k.setFont(mono)
            k.setToolTip(key.hex().upper())
            self.block_table.setItem(i, 2, k)
            self.block_table.setItem(i, 3, QTableWidgetItem(vs))
            h = QTableWidgetItem(f"0x{hdr:04X}")
            h.setFont(mono)
            self.block_table.setItem(i, 4, h)
            c = QTableWidgetItem(f"0x{cksum:08X}")
            c.setFont(mono)
            self.block_table.setItem(i, 5, c)

        active = first_key and any(b != 0 for b in first_key)
        self.status_label.setText(
            f"{keys_found} key blocks. VIN: {vin or '?'} "
            f"IMMO: {'ACTIVE' if active else 'VIRGIN/OFF'}")

    def _compute_diff(self):
        stock = self.eeprom_data
        ref = self.immo_off_data
        diffs = []
        for i in range(len(stock)):
            if stock[i] != ref[i]:
                region = "data"
                for addr in self.KEY_BLOCK_ADDRS:
                    if addr <= i < addr + self.BLOCK_SIZE:
                        rel = i - addr
                        part = ("key" if self.KEY_OFFSET <= rel <
                                self.KEY_OFFSET + self.KEY_LENGTH
                                else "header" if rel < self.KEY_OFFSET
                                else "checksum" if rel >= self.CHECKSUM_OFFSET
                                else "data")
                        region = f"Blk#{self.KEY_BLOCK_ADDRS.index(addr)+1} {part}"
                        break
                diffs.append((i, stock[i], ref[i], region))

        groups = []
        if diffs:
            gs, ge = diffs[0], diffs[0]
            for d in diffs[1:]:
                if d[0] == ge[0] + 1 and d[3] == ge[3]:
                    ge = d
                else:
                    groups.append((gs, ge))
                    gs, ge = d, d
            groups.append((gs, ge))

        mono = QFont("Consolas", 10)
        self.diff_table.setRowCount(len(groups))
        for i, (gs, ge) in enumerate(groups):
            n = ge[0] - gs[0] + 1
            sb = bytes(stock[gs[0]:ge[0]+1])
            mb = bytes(ref[gs[0]:ge[0]+1])
            o = QTableWidgetItem(f"0x{gs[0]:05X} ({n}B)")
            o.setFont(mono)
            o.setForeground(QColor(COLORS["yellow"]))
            self.diff_table.setItem(i, 0, o)
            s = QTableWidgetItem(sb[:10].hex().upper() + ("..." if n > 10 else ""))
            s.setFont(mono)
            s.setToolTip(sb.hex().upper())
            self.diff_table.setItem(i, 1, s)
            m = QTableWidgetItem(mb[:10].hex().upper() + ("..." if n > 10 else ""))
            m.setFont(mono)
            m.setForeground(QColor(COLORS["green"]))
            m.setToolTip(mb.hex().upper())
            self.diff_table.setItem(i, 2, m)
            self.diff_table.setItem(i, 3, QTableWidgetItem(gs[3]))

        self.diff_status.setText(
            f"{len(diffs)} bytes changed across {len(groups)} regions.")
        self.apply_btn.setEnabled(True)

    def _apply_and_save(self):
        from PyQt5.QtWidgets import QMessageBox
        if not self.eeprom_data or not self.immo_off_data:
            return
        reply = QMessageBox.warning(
            self, "Confirm: Apply IMMO-OFF",
            "This will apply the IMMO-OFF patch to the EEPROM.\n\n"
            "\u2022 The ECU will start without a valid transponder key\n"
            "\u2022 The modified EEPROM must be written back to the ECU\n"
            "\u2022 Always keep an unmodified backup\n\n"
            "Proceed?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            self.log.append("Cancelled.")
            return
        patched = bytearray(self.eeprom_data)
        changes = 0
        for i in range(len(patched)):
            if patched[i] != self.immo_off_data[i]:
                patched[i] = self.immo_off_data[i]
                changes += 1
        path, _ = QFileDialog.getSaveFileName(
            self, "Save IMMO-OFF EEPROM", "",
            "EEPROM dumps (*.bin *.eep);;All (*)")
        if path:
            with open(path, "wb") as f:
                f.write(patched)
            self.log.append(f"\u2714 IMMO-OFF: {changes}B changed. Saved to {Path(path).name}")
            self.eeprom_data = patched
            self._analyze()

    def _save_eeprom(self):
        if not self.eeprom_data:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save EEPROM", "",
            "EEPROM dumps (*.bin *.eep);;All (*)")
        if path:
            with open(path, "wb") as f:
                f.write(self.eeprom_data)
            self.log.append(f"\u2714 Saved to {Path(path).name}")


# =============================================================================
# Tab: Export
# =============================================================================

class ExportTab(QWidget):
    """Export patched binary and patch files."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Export options")
        title.setObjectName("title")
        layout.addWidget(title)
        layout.addSpacing(12)

        # Save binary
        btn1 = QPushButton("  💾  Save Patched Binary (.bin)  ")
        btn1.clicked.connect(self._save_binary)
        layout.addWidget(btn1)
        layout.addSpacing(6)

        # Export JSON
        btn2 = QPushButton("  { }  Export JSON Patch (.json)  ")
        btn2.clicked.connect(self._save_json)
        layout.addWidget(btn2)
        layout.addSpacing(6)

        # Export diff
        btn3 = QPushButton("  📋  Export Diff Report (.txt)  ")
        btn3.clicked.connect(self._save_diff)
        layout.addWidget(btn3)
        layout.addSpacing(6)

        layout.addSpacing(16)

        # Checksum section
        chk_frame = QFrame()
        chk_frame.setStyleSheet(
            f"background-color: {COLORS['bg_card']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 5px; padding: 10px;"
        )
        chk_layout = QVBoxLayout(chk_frame)
        chk_header = QLabel("Checksum Correction")
        chk_header.setStyleSheet(
            f"color: {COLORS['blue']}; font-weight: bold; font-size: 11px; border: none;"
        )
        chk_layout.addWidget(chk_header)

        chk_desc = QLabel(
            "Required for OBD flash. Bench flash (KTag/Kess) bypasses verification."
        )
        chk_desc.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; border: none;")
        chk_desc.setWordWrap(True)
        chk_layout.addWidget(chk_desc)

        btn_row = QHBoxLayout()
        self.verify_btn = QPushButton("Verify Checksums")
        self.verify_btn.setObjectName("secondary")
        self.verify_btn.clicked.connect(self._verify_checksums)
        btn_row.addWidget(self.verify_btn)

        self.fix_btn = QPushButton("Fix && Save Corrected")
        self.fix_btn.clicked.connect(self._fix_and_save)
        btn_row.addWidget(self.fix_btn)
        btn_row.addStretch()
        chk_layout.addLayout(btn_row)

        layout.addWidget(chk_frame)

        layout.addSpacing(12)

        # Flash Package section
        flash_frame = QFrame()
        flash_frame.setStyleSheet(
            f"background-color: {COLORS['bg_card']}; "
            f"border: 1px solid {COLORS['border']}; border-radius: 5px; padding: 10px;"
        )
        flash_layout = QVBoxLayout(flash_frame)

        flash_header = QLabel("Flash Package")
        flash_header.setStyleSheet(
            f"color: {COLORS['green']}; font-weight: bold; font-size: 11px; border: none;"
        )
        flash_layout.addWidget(flash_header)

        flash_desc = QLabel(
            "Create a flash-ready package: patched binary + checksum-corrected + "
            "patch report. Load an alternative file to compare or switch."
        )
        flash_desc.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; border: none;")
        flash_desc.setWordWrap(True)
        flash_layout.addWidget(flash_desc)

        # Current binary info
        self.binary_info = QLabel("No binary loaded")
        self.binary_info.setStyleSheet(
            f"color: {COLORS['text']}; font-family: Consolas; font-size: 10px; border: none;"
        )
        self.binary_info.setWordWrap(True)
        flash_layout.addWidget(self.binary_info)

        # Flash action buttons
        flash_btn_row = QHBoxLayout()

        self.flash_export_btn = QPushButton("Export Flash-Ready Binary")
        self.flash_export_btn.setToolTip(
            "Fix checksums and save a flash-ready binary.\n"
            "This is the file you load into your flash tool\n"
            "(MPPS, KessV2, PCMflash, CMD, etc.)"
        )
        self.flash_export_btn.clicked.connect(self._export_flash_ready)
        flash_btn_row.addWidget(self.flash_export_btn)

        self.load_alt_btn = QPushButton("Load Alternative Binary")
        self.load_alt_btn.setToolTip(
            "Load a different binary to compare with or switch to.\n"
            "Useful for comparing stock vs tuned, or loading\n"
            "a previously saved patch file."
        )
        self.load_alt_btn.clicked.connect(self._load_alternative)
        flash_btn_row.addWidget(self.load_alt_btn)

        flash_btn_row.addStretch()
        flash_layout.addLayout(flash_btn_row)

        layout.addWidget(flash_frame)

        layout.addSpacing(8)
        self.status = QLabel("")
        self.status.setObjectName("subtitle")
        layout.addWidget(self.status)
        layout.addStretch()

    def _save_binary(self):
        if self.engine.data is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Patched Binary", "", "Binary Files (*.bin)")
        if path:
            self.engine.save(path)
            self.status.setText(f"✓ Saved to {Path(path).name}")

    def _save_json(self):
        if self.engine.data is None or self.engine.original is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save JSON Patch", "", "JSON Files (*.json)")
        if path:
            try:
                self.engine.save_json_patch(path)
                self.status.setText(f"✓ JSON patch saved to {Path(path).name}")
            except ValueError as e:
                self.status.setText(f"⚠ {e}")

    def _save_diff(self):
        if self.engine.data is None or self.engine.original is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Diff Report", "", "Text Files (*.txt)")
        if path:
            regions = self.engine.diff_from_original()
            with open(path, "w") as f:
                f.write(f"TriCoreTool Diff Report\n{'='*60}\n")
                f.write(f"Regions: {len(regions)}\n")
                f.write(f"Total bytes changed: {sum(r.length for r in regions)}\n\n")
                for i, r in enumerate(regions):
                    f.write(f"Region {i+1}: 0x{r.offset:06X} ({r.length} bytes)\n")
                    f.write(f"  Stock:   {r.original[:16].hex().upper()}\n")
                    f.write(f"  Patched: {r.modified[:16].hex().upper()}\n\n")
            self.status.setText(f"✓ Diff report saved to {Path(path).name}")

    def _verify_checksums(self):
        if self.engine.data is None:
            return
        self.status.setText("Verifying checksums...")
        QApplication.processEvents()
        status = self.engine.verify_checksums()
        self.status.setText(status.summary(before=True))

    def _fix_and_save(self):
        if self.engine.data is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Corrected Binary", "", "Binary Files (*.bin)")
        if not path:
            return
        self.status.setText("Correcting checksums...")
        QApplication.processEvents()
        cs_status = self.engine.fix_checksums()
        self.engine.save(path)
        self.status.setText(
            f"{cs_status.summary()} ({cs_status.corrected} corrected). "
            f"Saved to {Path(path).name}"
        )

    def _export_flash_ready(self):
        """Export a checksum-corrected, flash-ready binary + patch report."""
        if self.engine.data is None:
            self.status.setText("No binary loaded.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save Flash-Ready Binary",
            "",
            "Binary Files (*.bin *.MPC);;All Files (*)"
        )
        if not path:
            return

        self.status.setText("Preparing flash package...")
        QApplication.processEvents()

        # Fix checksums
        cs_status = self.engine.fix_checksums()

        # Save binary
        self.engine.save(path)

        # Generate patch report alongside
        report_path = path + ".report.txt"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("TriCoreTool Flash Package Report\n")
            f.write(f"{'='*60}\n\n")
            f.write(f"Source: {self.engine.file_path or 'unknown'}\n")
            f.write(f"Output: {Path(path).name}\n")
            f.write(f"Size: {len(self.engine.data)} bytes\n")
            f.write(f"{cs_status.summary()}\n\n")

            # Show diff if we have original
            if self.engine.original:
                regions = self.engine.diff_from_original()
                f.write(f"Changes: {len(regions)} regions, "
                        f"{sum(r.length for r in regions)} bytes modified\n\n")
                for i, r in enumerate(regions):
                    f.write(f"  Region {i+1}: 0x{r.offset:06X} ({r.length} bytes)\n")
            else:
                f.write("No original binary for comparison.\n")

        self.status.setText(
            f"✓ Flash-ready binary saved: {Path(path).name}\n"
            f"  {cs_status.summary()}\n"
            f"  Report: {Path(report_path).name}"
        )

    def _load_alternative(self):
        """Load an alternative binary for comparison or switching."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Alternative Binary",
            "",
            "Binary Files (*.bin *.sgo *.MPC);;SGO Files (*.sgo);;All Files (*)"
        )
        if not path:
            return

        try:
            with open(path, "rb") as f:
                alt_data = f.read()

            # Try SGO unpack if it's an SGO file
            if path.lower().endswith('.sgo'):
                from tricoretool.sgo_unpack import unpack_sgo
                result = unpack_sgo(alt_data)
                alt_data = result.binary

            self.status.setText(
                f"✓ Loaded alternative: {Path(path).name} "
                f"({len(alt_data)} bytes)\n"
                f"Use Compare tab to diff against current binary, "
                f"or replace the working binary from the main toolbar."
            )
        except Exception as e:
            self.status.setText(f"✗ Failed to load: {e}")

    def refresh(self):
        """Update binary info display."""
        if self.engine.data:
            size = len(self.engine.data)
            path = Path(self.engine.file_path).name if self.engine.file_path else "in memory"

            # Count changes if we have original
            changes = ""
            if self.engine.original:
                regions = self.engine.diff_from_original()
                changed_bytes = sum(r.length for r in regions)
                changes = f" | {len(regions)} regions, {changed_bytes} bytes modified"

            self.binary_info.setText(
                f"Working: {path} ({size:,} bytes){changes}"
            )
        else:
            self.binary_info.setText("No binary loaded")


# =============================================================================
# Tab: Compare (binary diff → patch generation)
# =============================================================================

class CompareTab(QWidget):
    """Compare two binaries and generate patches from the diff."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        title = QLabel("Binary Compare → Patch Generator")
        title.setObjectName("title")
        layout.addWidget(title)

        subtitle = QLabel(
            "Load a stock and tuned binary to auto-generate patch definitions. "
            "This is how confirmed profiles are built."
        )
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)
        layout.addSpacing(12)

        # File selectors
        file_grid = QGridLayout()
        file_grid.addWidget(QLabel("Stock binary:"), 0, 0)
        self.stock_label = QLabel("(none)")
        self.stock_label.setObjectName("hex")
        file_grid.addWidget(self.stock_label, 0, 1)
        stock_btn = QPushButton("Browse")
        stock_btn.setObjectName("secondary")
        stock_btn.clicked.connect(self._load_stock)
        file_grid.addWidget(stock_btn, 0, 2)

        file_grid.addWidget(QLabel("Tuned binary:"), 1, 0)
        self.tuned_label = QLabel("(none)")
        self.tuned_label.setObjectName("hex")
        file_grid.addWidget(self.tuned_label, 1, 1)
        tuned_btn = QPushButton("Browse")
        tuned_btn.setObjectName("secondary")
        tuned_btn.clicked.connect(self._load_tuned)
        file_grid.addWidget(tuned_btn, 1, 2)
        layout.addLayout(file_grid)
        layout.addSpacing(8)

        # Diff button
        btn_row = QHBoxLayout()
        self.diff_btn = QPushButton("Generate Diff")
        self.diff_btn.setEnabled(False)
        self.diff_btn.clicked.connect(self._do_diff)
        btn_row.addWidget(self.diff_btn)

        self.export_btn = QPushButton("Export as JSON Patch")
        self.export_btn.setObjectName("secondary")
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._export_json)
        btn_row.addWidget(self.export_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addSpacing(8)

        # Results table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "Offset", "Size", "Stock (hex)", "Tuned (hex)", "Classification"
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        # Summary
        self.summary = QLabel("")
        self.summary.setObjectName("subtitle")
        layout.addWidget(self.summary)

        self._stock_data = None
        self._tuned_data = None
        self._regions = None

    def _load_stock(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Stock Binary", "", "All Files (*)")
        if path:
            with open(path, "rb") as f:
                self._stock_data = f.read()
            self.stock_label.setText(f"{Path(path).name} ({len(self._stock_data):,} B)")
            self._check_ready()

    def _load_tuned(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Tuned Binary", "", "All Files (*)")
        if path:
            with open(path, "rb") as f:
                self._tuned_data = f.read()
            self.tuned_label.setText(f"{Path(path).name} ({len(self._tuned_data):,} B)")
            self._check_ready()

    def _check_ready(self):
        ready = (self._stock_data is not None and self._tuned_data is not None
                 and len(self._stock_data) == len(self._tuned_data))
        self.diff_btn.setEnabled(ready)
        if (self._stock_data and self._tuned_data
                and len(self._stock_data) != len(self._tuned_data)):
            self.summary.setText(
                f"⚠ Size mismatch: stock={len(self._stock_data):,}, "
                f"tuned={len(self._tuned_data):,}"
            )

    def _do_diff(self):
        self._regions = diff_binaries(self._stock_data, self._tuned_data)
        total_bytes = sum(r.length for r in self._regions)

        self.table.setRowCount(len(self._regions))
        mono = QFont("Consolas", 10)

        for row, r in enumerate(self._regions):
            off = QTableWidgetItem(f"0x{r.offset:06X}")
            off.setFont(mono)
            off.setForeground(QColor(COLORS["yellow"]))
            self.table.setItem(row, 0, off)

            sz = QTableWidgetItem(f"{r.length}")
            sz.setFont(mono)
            self.table.setItem(row, 1, sz)

            s_hex = QTableWidgetItem(r.original[:12].hex().upper())
            s_hex.setFont(mono)
            self.table.setItem(row, 2, s_hex)

            t_hex = QTableWidgetItem(r.modified[:12].hex().upper())
            t_hex.setFont(mono)
            t_hex.setForeground(QColor(COLORS["green"]))
            self.table.setItem(row, 3, t_hex)

            # Auto-classify
            cls = self._classify_region(r)
            self.table.setItem(row, 4, QTableWidgetItem(cls))

        self.summary.setText(
            f"{len(self._regions)} regions, {total_bytes:,} bytes changed"
        )
        self.export_btn.setEnabled(True)

    def _classify_region(self, region):
        """Classify a diff region with FR identification."""
        from tricoretool.fr_database import CONFIRMED_DIMENSIONS

        if region.length <= 2:
            if region.length == 2:
                sv = int.from_bytes(region.original, "little")
                mv = int.from_bytes(region.modified, "little")
                if 15000 <= sv <= 26000 and mv > sv:
                    return "Speed limiter?"
                if 1500 <= sv <= 8000 and 1500 <= mv <= 8000:
                    return "Torque value?"
            if region.length == 1 and set(region.original + region.modified) <= {0, 1}:
                return "Diagnostic switch"

        # Try to match size against known FR map dimensions
        if region.length >= 32:
            size_b = region.length
            matches = [name for name, (r, c) in CONFIRMED_DIMENSIONS.items()
                       if r * c * 2 == size_b]
            if matches:
                names = ", ".join(matches[:3])
                extra = f" +{len(matches)-3}" if len(matches) > 3 else ""
                return f"Map ({size_b}B) → {names}{extra}"
            return f"Map ({region.length}B)"

        return f"Calibration ({region.length}B)"

    def _export_json(self):
        if not self._regions:
            return
        ps = diff_to_patchset(self._stock_data, self._tuned_data, name="Binary Compare")
        path, _ = QFileDialog.getSaveFileName(self, "Save JSON Patch", "", "JSON (*.json)")
        if path:
            import json
            with open(path, "w") as f:
                json.dump(export_json(ps), f, indent=2)
            self.summary.setText(f"✓ Exported {len(ps.patches)} patches to {Path(path).name}")


# =============================================================================
# Tab: Log
# =============================================================================

class LogTab(QWidget):
    """Operation log / scanner output."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        hdr = QHBoxLayout()
        title = QLabel("Operation log")
        title.setObjectName("title")
        hdr.addWidget(title)
        hdr.addStretch()

        scan_btn = QPushButton("Run Scanner")
        scan_btn.setObjectName("secondary")
        scan_btn.clicked.connect(self._run_scanner)
        hdr.addWidget(scan_btn)
        layout.addLayout(hdr)
        layout.addSpacing(8)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

    def append(self, text: str):
        self.log.append(text)

    def _run_scanner(self):
        if self.engine.data is None:
            self.log.append("No binary loaded.")
            return

        self.log.append("Running structural scanner...")
        QApplication.processEvents()

        results = self.engine.scan()
        self.log.append(print_scan_results(results))


# =============================================================================
# Advanced Map Editor
# =============================================================================

class MapEditorWidget(QWidget):
    """Advanced map editor — cell-by-cell calibration table editing."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine
        self._current_map = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Left panel: map list
        left = QWidget()
        left.setMaximumWidth(320)
        left.setStyleSheet(
            f"background-color: {COLORS['bg_panel']}; "
            f"border-right: 1px solid {COLORS['border']};")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 8, 8, 8)

        lbl = QLabel("CALIBRATION MAPS")
        lbl.setStyleSheet(
            f"color: {COLORS['blue']}; font-weight: bold; "
            f"font-size: 10px; letter-spacing: 1px;")
        left_layout.addWidget(lbl)

        self.scan_btn = QPushButton("Deep Scan (Layer 3)")
        self.scan_btn.clicked.connect(self._run_deep_scan)
        left_layout.addWidget(self.scan_btn)

        self.map_list = QTableWidget()
        self.map_list.setColumnCount(3)
        self.map_list.setHorizontalHeaderLabels(["Type", "Address", "Size"])
        self.map_list.horizontalHeader().setStretchLastSection(True)
        self.map_list.verticalHeader().setVisible(False)
        self.map_list.setSelectionBehavior(QTableWidget.SelectRows)
        self.map_list.setEditTriggers(QTableWidget.NoEditTriggers)
        self.map_list.clicked.connect(self._on_map_selected)
        left_layout.addWidget(self.map_list)

        self.map_info = QLabel("")
        self.map_info.setWordWrap(True)
        self.map_info.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 10px;")
        left_layout.addWidget(self.map_info)

        layout.addWidget(left)

        # Right panel: data grid + hex view
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 8, 8, 8)

        # Toolbar
        toolbar = QHBoxLayout()
        self.map_title = QLabel("Select a map from the list")
        self.map_title.setObjectName("title")
        toolbar.addWidget(self.map_title)
        toolbar.addStretch()

        self.elem_size_label = QLabel("Element: 16-bit")
        self.elem_size_label.setStyleSheet(f"color: {COLORS['text_muted']};")
        toolbar.addWidget(self.elem_size_label)

        self.cols_label = QLabel("Cols:")
        toolbar.addWidget(self.cols_label)
        self.cols_input = QLineEdit("16")
        self.cols_input.setMaximumWidth(40)
        self.cols_input.returnPressed.connect(self._reformat_grid)
        toolbar.addWidget(self.cols_input)

        self.save_map_btn = QPushButton("Save Changes")
        self.save_map_btn.setEnabled(False)
        self.save_map_btn.clicked.connect(self._save_map_changes)
        toolbar.addWidget(self.save_map_btn)

        right_layout.addLayout(toolbar)

        # Data grid (editable table of values)
        self.data_grid = QTableWidget()
        self.data_grid.setEditTriggers(QTableWidget.DoubleClicked)
        self.data_grid.itemChanged.connect(self._on_cell_edited)
        self.data_grid.setStyleSheet(
            f"QTableWidget {{ font-family: Consolas; font-size: 11px; "
            f"gridline-color: {COLORS['border']}; }}")
        right_layout.addWidget(self.data_grid)

        # Hex view (read-only)
        self.hex_view = QTextEdit()
        self.hex_view.setReadOnly(True)
        self.hex_view.setMaximumHeight(120)
        self.hex_view.setStyleSheet(
            f"font-family: Consolas; font-size: 10px; "
            f"background-color: {COLORS['bg_panel']}; "
            f"color: {COLORS['text_muted']};")
        right_layout.addWidget(self.hex_view)

        layout.addWidget(right, 1)

        self._editing = False  # Prevent recursive itemChanged

    # Every editing screen works on the engine's one working image, so the
    # Export tab (and each screen's own Save) sees the edits made everywhere.
    @property
    def data(self):
        return self.engine.data

    def refresh(self):
        """Populate map list from scanner results."""

        self.map_list.setRowCount(0)
        if not self.engine.data:
            return

        data = bytes(self.data)
        mono = QFont("Consolas", 10)

        from tricoretool.scanner import (
            find_boost_targets,
            find_ignition_maps,
            find_lambda_tables,
            find_rev_limiter,
            find_speed_limiter,
            find_torque_request_map,
        )

        maps = []
        for h in find_speed_limiter(data):
            maps.append(("Speed", h.offset, h.size_bytes, 2, h.description))
        for h in find_rev_limiter(data):
            maps.append(("Rev", h.offset, h.size_bytes, 2, h.description))
        for h in find_torque_request_map(data):
            maps.append(("Torque", h.offset, h.size_bytes, 2, h.description))
        for h in find_boost_targets(data):
            maps.append(("Boost", h.offset, h.size_bytes, 2, h.description))
        for h in find_lambda_tables(data):
            maps.append(("Lambda", h.offset, h.size_bytes, 1, h.description))
        for h in find_ignition_maps(data):
            maps.append(("Ignition", h.offset, h.size_bytes, 2, h.description))

        self._maps = maps
        self.map_list.setRowCount(len(maps))
        for i, (type_str, offset, size, elem_sz, desc) in enumerate(maps):
            t = QTableWidgetItem(type_str)
            t.setForeground(QColor(COLORS["blue_bright"]))
            self.map_list.setItem(i, 0, t)

            a = QTableWidgetItem(f"0x{offset:06X}")
            a.setFont(mono)
            a.setForeground(QColor(COLORS["yellow"]))
            self.map_list.setItem(i, 1, a)

            s = QTableWidgetItem(f"{size}B")
            s.setFont(mono)
            self.map_list.setItem(i, 2, s)

    def _run_deep_scan(self):
        """Run Layer 3 instruction analysis for additional map discovery."""
        if not self.engine.data:
            return

        from tricoretool.tricore_decoder import layer3_analyze
        results = layer3_analyze(bytes(self.engine.data))

        if not results.global_regs:
            self.map_info.setText("Layer 3: no global registers found")
            return

        # Add top referenced addresses as map candidates
        existing_offsets = {m[1] for m in self._maps}
        added = 0
        for addr, count in results.address_histogram.most_common(50):
            if addr in existing_offsets or addr < 0x30000:
                continue
            if count < 3:
                continue
            row = self.map_list.rowCount()
            self.map_list.setRowCount(row + 1)
            mono = QFont("Consolas", 10)

            t = QTableWidgetItem("L3 ref")
            t.setForeground(QColor(COLORS["text_muted"]))
            self.map_list.setItem(row, 0, t)

            a = QTableWidgetItem(f"0x{addr:06X}")
            a.setFont(mono)
            a.setForeground(QColor(COLORS["yellow"]))
            self.map_list.setItem(row, 1, a)

            s = QTableWidgetItem(f"{count}× ref")
            s.setFont(mono)
            self.map_list.setItem(row, 2, s)

            self._maps.append(("L3 ref", addr, 64, 2, f"Referenced {count} times"))
            existing_offsets.add(addr)
            added += 1

        self.map_info.setText(
            f"Layer 3: {len(results.global_regs)} global regs, "
            f"{len(results.unique_cal_addrs)} unique cal addresses, "
            f"{added} new maps added"
        )

    def _on_map_selected(self):
        """Display the selected map data in the grid."""
        row = self.map_list.currentRow()
        if row < 0 or row >= len(self._maps):
            return

        type_str, offset, size_bytes, elem_sz, desc = self._maps[row]
        self._current_map = (offset, size_bytes, elem_sz)
        self.save_map_btn.setEnabled(True)

        # Try to identify via FR database and auto-set dimensions
        from tricoretool.fr_database import (
            CONFIRMED_DIMENSIONS,
            identify_map_candidate,
        )

        scanner_type = {
            "Speed": "SPEED_LIMITER", "Rev": "REV_LIMITER",
            "Torque": "TORQUE_MAP", "Boost": "BOOST_MAP",
            "Lambda": "LAMBDA_TABLE", "Ignition": "IGNITION_MAP",
            "VVT": "VVT_MAP", "Rail Pressure": "RAIL_PRESSURE_MAP",
        }.get(type_str, "")

        fr_match = identify_map_candidate(
            scanner_type, 0, 0, size_bytes)

        fr_label = ""
        fr_info_parts = []
        if fr_match:
            fr_label = f" [{fr_match.name}]"
            # Auto-set columns from confirmed dimensions
            if fr_match.name in CONFIRMED_DIMENSIONS:
                rows_fr, cols_fr = CONFIRMED_DIMENSIONS[fr_match.name]
                self.cols_input.setText(str(cols_fr))
                fr_info_parts.append(f"{rows_fr}×{cols_fr}")
            elif fr_match.cols > 0:
                self.cols_input.setText(str(fr_match.cols))

            # Show unit and axis info
            if fr_match.unit:
                fr_info_parts.append(f"Unit: {fr_match.unit}")
            if fr_match.x_axis:
                axis_labels = {
                    "nmot_w": "RPM", "rl_w": "Load %",
                    "misol_w": "Torque Nm", "tmot": "Coolant °C",
                    "tahsost_w": "Intake Air °C",
                }
                x_label = axis_labels.get(fr_match.x_axis, fr_match.x_axis)
                y_label = axis_labels.get(fr_match.y_axis, fr_match.y_axis)
                fr_info_parts.append(f"Axes: {x_label} × {y_label}")
            if fr_match.scale != 1.0:
                fr_info_parts.append(f"Scale: ×{fr_match.scale}")
            if fr_match.english:
                fr_info_parts.append(fr_match.english)

        self.map_title.setText(f"{type_str}{fr_label} at 0x{offset:06X}")
        self.elem_size_label.setText(f"Element: {elem_sz * 8}-bit")

        # Show FR metadata if available, otherwise scanner description
        if fr_info_parts:
            self.map_info.setText(" | ".join(fr_info_parts[:4]))
        else:
            self.map_info.setText(desc[:120])

        self._populate_grid(offset, size_bytes, elem_sz)
        self._populate_hex(offset, size_bytes)

    def _populate_grid(self, offset: int, size_bytes: int, elem_sz: int):
        """Fill the editable grid with map values."""
        import struct as _struct

        self._editing = True
        try:
            cols = self._cols()
            n_elements = size_bytes // elem_sz
            rows = (n_elements + cols - 1) // cols

            self.data_grid.setRowCount(rows)
            self.data_grid.setColumnCount(cols)

            fmt = "<H" if elem_sz == 2 else ("<B" if elem_sz == 1 else "<I")

            for i in range(n_elements):
                r, c = divmod(i, cols)
                addr = offset + i * elem_sz
                if addr + elem_sz > len(self.data):
                    break
                val = _struct.unpack_from(fmt, self.data, addr)[0]
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.data_grid.setItem(r, c, item)

            # Clear unused cells
            for i in range(n_elements, rows * cols):
                r, c = divmod(i, cols)
                item = QTableWidgetItem("")
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.data_grid.setItem(r, c, item)
        finally:
            self._editing = False

    def _populate_hex(self, offset: int, size_bytes: int):
        """Show hex dump of the map region."""
        end = min(offset + size_bytes, len(self.data))
        chunk = self.data[offset:end]
        lines = []
        for i in range(0, len(chunk), 16):
            addr = offset + i
            hex_part = " ".join(f"{b:02X}" for b in chunk[i:i + 16])
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk[i:i + 16])
            lines.append(f"0x{addr:06X}  {hex_part:<48s}  {ascii_part}")
        self.hex_view.setPlainText("\n".join(lines))

    def _cols(self) -> int:
        """Column count from the toolbar box; non-numeric or 0 falls back to 16."""
        text = self.cols_input.text()
        return int(text) if text.isdigit() and int(text) > 0 else 16

    def _reformat_grid(self):
        """Re-display grid with new column count."""
        if self._current_map:
            self._populate_grid(*self._current_map)

    def _on_cell_edited(self, item):
        """Write edited cell value back to binary data."""
        import struct as _struct
        if self._editing or self._current_map is None:
            return

        offset, size_bytes, elem_sz = self._current_map
        cols = self._cols()
        idx = item.row() * cols + item.column()
        addr = offset + idx * elem_sz

        if addr + elem_sz > len(self.data):
            return

        try:
            val = int(item.text())
            fmt = "<H" if elem_sz == 2 else ("<B" if elem_sz == 1 else "<I")
            max_val = (1 << (elem_sz * 8)) - 1
            val = max(0, min(val, max_val))
            _struct.pack_into(fmt, self.data, addr, val)
            self._populate_hex(offset, size_bytes)
        except (ValueError, OverflowError):
            pass  # Ignore invalid input

    def _save_map_changes(self):
        """Save the modified binary."""
        if self.data is None:
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Save modified binary", "", "Binary files (*.bin *.MPC);;All (*)")
        if out_path:
            with open(out_path, "wb") as f:
                f.write(self.data)
            self.map_info.setText(f"Saved to {Path(out_path).name}")


# =============================================================================
# Main Window
# =============================================================================

class TriCoreToolWindow(QMainWindow):
    """Main application window with Patch Mode / Map Editor toggle."""

    def __init__(self):
        super().__init__()
        self.engine = PatchEngine()
        self._editor_mode = False

        self.setWindowTitle(f"TriCoreTool v{__version__}")
        self.setMinimumSize(1000, 650)
        self.resize(1100, 700)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Mode toggle toolbar
        mode_bar = QHBoxLayout()
        mode_bar.setContentsMargins(8, 4, 8, 4)
        self.mode_label = QLabel("PATCH MODE")
        self.mode_label.setStyleSheet(
            f"color: {COLORS['blue']}; font-weight: bold; "
            f"font-size: 11px; letter-spacing: 1px;")
        mode_bar.addWidget(self.mode_label)
        mode_bar.addStretch()

        self.mode_btn = QPushButton("  Switch to Map Editor  ")
        self.mode_btn.clicked.connect(self._toggle_mode)
        self.mode_btn.setStyleSheet(
            f"background-color: {COLORS['bg_card']}; "
            f"color: {COLORS['text']}; border: 1px solid {COLORS['border']}; "
            f"border-radius: 3px; padding: 4px 12px; font-size: 11px;")
        mode_bar.addWidget(self.mode_btn)
        main_layout.addLayout(mode_bar)

        # Stacked widget for mode switching
        from PyQt5.QtWidgets import QStackedWidget
        self.stack = QStackedWidget()

        # Patch mode (main)
        self.patch_mode = QWidget()
        patch_layout = QHBoxLayout(self.patch_mode)
        patch_layout.setContentsMargins(0, 0, 0, 0)
        patch_layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        self.identify_tab = IdentifyTab(self.engine)
        self.maps_tab = MapsTab(self.engine)
        self.cal_tab = CalibrationTab(self.engine)
        self.dtc_tab = DTCTab(self.engine)
        self.immo_tab = ImmoTab()
        self.patch_tab = PatchTab(self.engine)
        self.compare_tab = CompareTab(self.engine)
        self.export_tab = ExportTab(self.engine)
        self.log_tab = LogTab(self.engine)

        self.tabs.addTab(self.identify_tab, "◎  Identify")
        self.tabs.addTab(self.maps_tab, "▦  Maps")
        self.tabs.addTab(self.cal_tab, "⚙  Tune")
        self.tabs.addTab(self.dtc_tab, "⊘  DTC")
        self.tabs.addTab(self.immo_tab, "🔑  IMMO")
        self.tabs.addTab(self.patch_tab, "⚡  Scanner")
        self.tabs.addTab(self.compare_tab, "⇄  Compare")
        self.tabs.addTab(self.export_tab, "↗  Export")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.addTab(self.log_tab, "▤  Log")

        patch_layout.addWidget(self.tabs, 1)

        self.sidebar = SidebarWidget()
        patch_layout.addWidget(self.sidebar)

        self.stack.addWidget(self.patch_mode)

        # Map editor mode
        self.map_editor = MapEditorWidget(self.engine)
        self.stack.addWidget(self.map_editor)

        main_layout.addWidget(self.stack, 1)

        # Status bar
        self.statusBar().showMessage(
            f"TriCoreTool v{__version__} — MED17 / ME17 / EDC17 TriCore ECU Toolkit"
        )

        # Connections
        self.identify_tab.file_loaded.connect(self._on_file_loaded)

    def closeEvent(self, event):
        # A QThread destroyed while running aborts the process; let an
        # in-flight load finish (a few seconds at most) before closing.
        self.identify_tab.wait_for_load()
        super().closeEvent(event)

    def _toggle_mode(self):
        """Switch between Patch Mode and Map Editor."""
        self._editor_mode = not self._editor_mode
        if self._editor_mode:
            self.stack.setCurrentIndex(1)
            self.mode_label.setText("MAP EDITOR")
            self.mode_label.setStyleSheet(
                f"color: {COLORS['yellow']}; font-weight: bold; "
                f"font-size: 11px; letter-spacing: 1px;")
            self.mode_btn.setText("  Switch to Patch Mode  ")
            self.map_editor.refresh()
        else:
            self.stack.setCurrentIndex(0)
            self.mode_label.setText("PATCH MODE")
            self.mode_label.setStyleSheet(
                f"color: {COLORS['blue']}; font-weight: bold; "
                f"font-size: 11px; letter-spacing: 1px;")
            self.mode_btn.setText("  Switch to Map Editor  ")

    def _on_tab_changed(self, _index: int):
        # Export summarises the working image, which other tabs edit.
        if self.tabs.currentWidget() is self.export_tab:
            self.export_tab.refresh()

    def _on_file_loaded(self, path: str):
        self.sidebar.update_info(self.engine)
        self.maps_tab.refresh()
        self.cal_tab.refresh()
        self.dtc_tab.refresh()
        self.patch_tab.refresh()
        self.log_tab.append(f"Loaded: {Path(path).name}")
        self.log_tab.append(self.engine.summary())
        self.statusBar().showMessage(
            f"Loaded: {Path(path).name} — "
            f"{self.engine.rom_info.variant.name if self.engine.rom_info and self.engine.rom_info.variant else '?'}"
        )
        # Switch to maps tab
        self.tabs.setCurrentIndex(1)
        # Pre-populate map editor too
        self.map_editor.refresh()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(bosch_stylesheet())

    window = TriCoreToolWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
