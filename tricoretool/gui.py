"""
TriCoreTool Desktop — PyQt5 GUI for MED17/ME17/EDC17 firmware patching.

Bosch-inspired dark industrial aesthetic. Wired directly to:
  - PatchEngine for load/identify/patch/export workflow
  - Scanner for structural map discovery
  - Confirmed profiles for known firmware matching
"""

import sys
import os
import struct
import json
from pathlib import Path

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QFileDialog, QTableWidget,
    QTableWidgetItem, QHeaderView, QTextEdit, QGroupBox, QGridLayout,
    QCheckBox, QProgressBar, QMessageBox, QSplitter, QFrame,
    QSizePolicy, QStatusBar,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QColor, QPalette, QIcon

# TriCoreTool imports
from tricoretool.patch_engine import (
    PatchEngine, diff_binaries, diff_to_patchset, export_json,
)
from tricoretool.scanner import scan_binary, print_scan_results
from tricoretool.identify import identify_rom
from tricoretool.confirmed_profiles import get_profile, FIRMWARE_PROFILES
from tricoretool import __version__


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
    }}
    QLabel#key {{
        font-size: 12px;
        color: {c['text_muted']};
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
        profile = engine.profile

        rows = [
            ("VAG PN", info.vag_part_number or "?"),
            ("Variant", info.variant.name if info.variant else "?"),
            ("Size", f"{len(engine.data):,} B"),
        ]
        if profile:
            rows.extend([
                ("CPU", profile.processor),
                ("PFLASH", profile.flash_size_str if hasattr(profile, 'flash_size_str') else f"{profile.flash_size // 1024} KB"),
                ("SW", profile.sw_version),
                ("IMMO", "WFS4"),
            ])

        for key, val in rows:
            self.layout.addWidget(InfoRow(key, val))

        # Detection layers
        sep = QLabel("DETECTION")
        sep.setStyleSheet(
            f"color: {COLORS['blue']}; font-weight: bold; "
            f"font-size: 10px; letter-spacing: 1px; margin-top: 12px;"
        )
        self.layout.addWidget(sep)

        self.layout.addWidget(StatusDot(
            COLORS["green"] if profile else COLORS["text_muted"],
            "L1 — Profile" + (" matched" if profile else " none")
        ))
        self.layout.addWidget(StatusDot(COLORS["green"], "L2 — Scanner"))
        self.layout.addWidget(StatusDot(COLORS["text_muted"], "L3 — Instruction decode"))

        self.layout.addStretch()


# =============================================================================
# Tab: Identify
# =============================================================================

class IdentifyTab(QWidget):
    """Load and identify a binary file."""

    file_loaded = pyqtSignal(str)  # Emits file path on load

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("Load ECU flash dump")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel(
            "Drop a MED17/ME17/EDC17 PFLASH binary (.bin, .MPC, .Original)\n"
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
            "", "All Files (*);;Binary Files (*.bin *.MPC *.Original)"
        )
        if not path:
            return

        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.console.setVisible(True)
        self.console.clear()

        QTimer.singleShot(100, lambda: self._do_load(path))

    def _do_load(self, path: str):
        self.console.append(f"Loading {Path(path).name}...")
        self.progress.setValue(20)
        QApplication.processEvents()

        try:
            info = self.engine.load(path)
        except Exception as e:
            self.console.append(f"ERROR: {e}")
            self.progress.setValue(0)
            return

        self.progress.setValue(50)
        self.console.append(f"Size: {len(self.engine.data):,} bytes")
        QApplication.processEvents()

        variant_str = info.variant.name if info.variant else "Unknown"
        pn = info.vag_part_number or "?"
        self.console.append(f"Variant: {variant_str}")
        self.console.append(f"VAG PN: {pn}")
        self.progress.setValue(70)
        QApplication.processEvents()

        if self.engine.profile:
            p = self.engine.profile
            self.console.append(f"✓ Confirmed profile matched: {p.vag_pn}")
            self.console.append(f"✓ {len(p.maps)} calibration maps")
            self.console.append(f"✓ {len(p.patches)} patch sets available")
        else:
            self.console.append("⚠ No confirmed profile — scanner mode only")

        self.progress.setValue(90)
        QApplication.processEvents()

        # Run scanner
        self.console.append("Running structural scanner...")
        results = self.engine.scan()
        tq = sum(1 for c in results.torque_limiters if c.confidence == "high")
        self.console.append(
            f"Scanner: {len(results.speed_limiters)} speed candidates, "
            f"{tq} torque pairs, {len(results.switch_clusters)} switch clusters"
        )

        # If no confirmed profile, try provisional
        if not self.engine.profile:
            prov = self.engine.generate_provisional_profile()
            if prov:
                self.console.append(
                    f"⚡ Provisional speed limiter: {prov.patches[0].description}"
                )

        self.progress.setValue(100)

        # Show auto_report
        self.console.append("")
        self.console.append(self.engine.auto_report())

        # Update info cards
        self._populate_info(info)
        self.info_area.setVisible(True)

        self.file_loaded.emit(path)

    def _populate_info(self, info):
        # Clear existing
        while self.ecu_layout.count():
            self.ecu_layout.takeAt(0).widget().deleteLater()
        while self.sec_layout.count():
            self.sec_layout.takeAt(0).widget().deleteLater()

        variant = info.variant.name if info.variant else "?"
        pn = info.vag_part_number or "?"
        profile = self.engine.profile

        ecu_rows = [
            ("Variant", variant),
            ("VAG PN", pn),
            ("File size", f"{len(self.engine.data):,} bytes"),
        ]
        if profile:
            ecu_rows.extend([
                ("Processor", profile.processor),
                ("SW Version", profile.sw_version),
                ("Description", profile.description[:50]),
            ])

        for k, v in ecu_rows:
            self.ecu_layout.addWidget(InfoRow(k, v))

        sec_rows = [
            ("Profile", "CONFIRMED ✓" if profile else "Not found"),
        ]
        if profile:
            sec_rows.extend([
                ("Patch sets", f"{len(profile.patches)} available"),
                ("Maps", f"{len(profile.maps)} addresses"),
                ("EEPROM", f"{profile.flash_size // 1024} KB PFLASH"),
            ])

        for k, v in sec_rows:
            color = COLORS["green"] if "✓" in v else None
            self.sec_layout.addWidget(InfoRow(k, v, color))


# =============================================================================
# Tab: Maps
# =============================================================================

class MapsTab(QWidget):
    """Display calibration map addresses."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("Calibration map addresses")
        title.setObjectName("title")
        hdr.addWidget(title)
        hdr.addStretch()
        self.badge = HexBadge("No profile", COLORS["text_muted"])
        hdr.addWidget(self.badge)
        layout.addLayout(hdr)

        self.subtitle = QLabel("")
        self.subtitle.setObjectName("subtitle")
        layout.addWidget(self.subtitle)
        layout.addSpacing(8)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Map Name", "Address", "Size", "Encoding", "Unit", "Description"
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

    def refresh(self):
        profile = self.engine.profile
        if not profile:
            self.subtitle.setText("Load a binary with a confirmed profile to see maps.")
            self.badge.setText("No profile")
            self.table.setRowCount(0)
            return

        self.badge.setText("Layer 1 — Confirmed")
        self.badge.setStyleSheet(
            f"background-color: {COLORS['green']}22; color: {COLORS['green']}; "
            f"border: 1px solid {COLORS['green']}44; border-radius: 3px; "
            f"padding: 2px 6px; font-family: Consolas; font-size: 11px;"
        )
        self.subtitle.setText(
            f"{len(profile.maps)} maps · {profile.ecu_variant} · {profile.description[:60]}"
        )

        self.table.setRowCount(len(profile.maps))
        mono = QFont("Consolas", 10)

        for row, m in enumerate(profile.maps):
            name_item = QTableWidgetItem(m.name)
            name_item.setFont(mono)
            name_item.setForeground(QColor(COLORS["blue_bright"]))
            self.table.setItem(row, 0, name_item)

            addr_item = QTableWidgetItem(f"0x{m.offset:06X}")
            addr_item.setFont(mono)
            addr_item.setForeground(QColor(COLORS["yellow"]))
            self.table.setItem(row, 1, addr_item)

            size_item = QTableWidgetItem(f"{m.size_bytes}B")
            size_item.setFont(mono)
            self.table.setItem(row, 2, size_item)

            self.table.setItem(row, 3, QTableWidgetItem(m.encoding))
            self.table.setItem(row, 4, QTableWidgetItem(m.unit))
            self.table.setItem(row, 5, QTableWidgetItem(m.notes[:60] if m.notes else ""))


# =============================================================================
# Tab: Calibration (Tune)
# =============================================================================

class CalibrationTab(QWidget):
    """Scanner-driven calibration patching — speed, rev, torque, boost."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine
        self.data = None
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

    def refresh(self):
        """Scan the loaded binary and populate detected values."""
        import struct as _struct
        if not self.engine.data:
            return

        self.data = bytearray(self.engine.data)
        self.file_path = self.engine.file_path

        # Check TriCore
        from tricoretool.identify import identify_rom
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
            find_speed_limiter, find_rev_limiter,
            find_torque_request_map, find_boost_targets,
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
        trq = find_torque_request_map(bytes(self.data))
        if trq:
            import re
            m = re.search(r'= ([\d.]+) Nm', trq[0].description)
            nm = m.group(1) if m else "?"
            self.inputs["torque"][0].setText(f"{nm} Nm")
        else:
            self.inputs["torque"][0].setText("not found")

        # Boost
        bst = find_boost_targets(bytes(self.data))
        if bst:
            self.inputs["boost"][0].setText(f"{bst[0].value_range[1]} mbar")
        else:
            self.inputs["boost"][0].setText("not found")

        self.apply_btn.setEnabled(True)
        self.status_label.setText(
            f"ECU: {variant} — scan complete. Enter new values and apply."
        )

    def _on_apply(self):
        """Apply all calibration patches with entered values."""
        from tricoretool.cal_patches import (
            set_speed_limiter, set_rev_limiter,
            set_torque_request, set_boost_target,
        )
        from tricoretool.checksum_correction import correct_checksums

        self.log.clear()
        applied = 0

        # Re-read data fresh
        if self.file_path:
            self.data = bytearray(open(self.file_path, "rb").read())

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

            ok, desc, _, _ = setter(self.data, value)
            icon = "✓" if ok else "✗"
            self.log.append(f"{icon} {desc}")
            if ok:
                applied += 1

        if applied == 0:
            self.log.append("No patches applied — enter values above.")
            return

        if self.cs_check.isChecked():
            cs = correct_checksums(self.data)
            self.log.append(
                f"✓ Checksums: {cs.valid_after}/{cs.total_structures} valid"
            )

        # Save
        from PyQt5.QtWidgets import QFileDialog
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Save patched binary", "", "Binary files (*.bin *.MPC);;All (*)"
        )
        if out_path:
            with open(out_path, "wb") as f:
                f.write(self.data)
            self.log.append(f"✓ {applied} patches saved to {out_path}")
        else:
            self.log.append("Save cancelled.")


# =============================================================================
# Tab: Patch
# =============================================================================

class PatchTab(QWidget):
    """Select and apply patch sets."""

    def __init__(self, engine: PatchEngine):
        super().__init__()
        self.engine = engine
        self.checkboxes = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("Available patch sets")
        title.setObjectName("title")
        hdr.addWidget(title)
        hdr.addStretch()
        self.apply_btn = QPushButton("Apply Selected")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self._on_apply)
        hdr.addWidget(self.apply_btn)
        layout.addLayout(hdr)

        subtitle = QLabel("Select patches — original values validated before write")
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)
        layout.addSpacing(8)

        # Patch list area
        self.patch_area = QVBoxLayout()
        layout.addLayout(self.patch_area)

        # Warning
        warn = QLabel(
            "⚠ WARNING: Torque limiter patches MUST modify both primary and MoF shadow "
            "simultaneously. Mismatched values trigger limp mode. "
            "Checksum correction is required after all patches are applied."
        )
        warn.setObjectName("warning")
        warn.setWordWrap(True)
        warn.setStyleSheet(
            f"background-color: {COLORS['red']}10; "
            f"border: 1px solid {COLORS['red']}33; "
            f"border-radius: 4px; padding: 10px; "
            f"color: {COLORS['red']}; font-size: 11px;"
        )
        layout.addWidget(warn)

        # Log
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        layout.addWidget(self.log)

        layout.addStretch()

    def refresh(self):
        # Clear existing
        while self.patch_area.count():
            child = self.patch_area.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        self.checkboxes.clear()

        patches = self.engine.available_patches()
        if not patches:
            lbl = QLabel("No patches available — load a binary with a confirmed profile.")
            lbl.setObjectName("subtitle")
            self.patch_area.addWidget(lbl)
            return

        for name, patchset in patches.items():
            frame = QFrame()
            frame.setStyleSheet(
                f"background-color: {COLORS['bg_card']}; "
                f"border: 1px solid {COLORS['border']}; border-radius: 5px; padding: 8px;"
            )
            fl = QHBoxLayout(frame)

            cb = QCheckBox()
            cb.stateChanged.connect(self._on_check_change)
            self.checkboxes[name] = cb
            fl.addWidget(cb)

            info = QVBoxLayout()
            nm = QLabel(patchset.name)
            nm.setStyleSheet(f"color: {COLORS['text_bright']}; font-weight: bold; font-size: 13px; border: none;")
            info.addWidget(nm)

            desc = QLabel(f"{patchset.description[:80]}  —  {len(patchset.patches)} patches")
            desc.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; border: none;")
            info.addWidget(desc)
            fl.addLayout(info)
            fl.addStretch()

            badge = HexBadge(
                "CONFIRMED" if patchset.confirmed else "UNCONFIRMED",
                COLORS["green"] if patchset.confirmed else COLORS["yellow"]
            )
            fl.addWidget(badge)

            self.patch_area.addWidget(frame)

    def _on_check_change(self):
        selected = sum(1 for cb in self.checkboxes.values() if cb.isChecked())
        self.apply_btn.setEnabled(selected > 0)
        self.apply_btn.setText(f"Apply Selected ({selected})")

    def _on_apply(self):
        selected_names = [name for name, cb in self.checkboxes.items() if cb.isChecked()]
        if not selected_names:
            return

        total_applied = 0
        total_failed = 0

        for name in selected_names:
            self.log.append(f"Applying {name}...")
            QApplication.processEvents()

            result = self.engine.apply_patchset(name)
            if result.success:
                self.log.append(
                    f"  ✓ {result.patches_applied} patches applied successfully"
                )
                total_applied += result.patches_applied
            else:
                for err in result.errors:
                    self.log.append(f"  ✗ {err}")
                total_failed += result.patches_failed

        self.log.append(
            f"\nTotal: {total_applied} applied, {total_failed} failed"
        )
        if total_failed == 0:
            self.log.append("All patches applied. Run checksum correction before flash.")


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

        # Export XDF
        btn4 = QPushButton("  📊  Export TunerPro XDF (.xdf)  ")
        btn4.clicked.connect(self._save_xdf)
        layout.addWidget(btn4)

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

    def _save_xdf(self):
        if not self.engine.profile:
            self.status.setText("⚠ XDF export requires a confirmed profile")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save TunerPro XDF", "", "XDF Files (*.xdf)")
        if path:
            from tricoretool.xdf_parser import export_xdf
            xdf_content = export_xdf(self.engine.profile)
            with open(path, "w") as f:
                f.write(xdf_content)
            self.status.setText(f"✓ XDF saved to {Path(path).name}")

    def _verify_checksums(self):
        if self.engine.data is None:
            return
        self.status.setText("Verifying checksums...")
        QApplication.processEvents()
        status = self.engine.verify_checksums()
        self.status.setText(
            f"Checksums: {status.valid_before}/{status.total_structures} valid"
            + (" — all OK" if status.valid_before == status.total_structures
               else f" — {status.total_structures - status.valid_before} need correction")
        )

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
            f"✓ {cs_status.corrected} checksums corrected, "
            f"{cs_status.valid_after}/{cs_status.total_structures} valid. "
            f"Saved to {Path(path).name}"
        )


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
        from tricoretool.patch_engine import diff_binaries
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
        """Simple heuristic classification of a diff region."""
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
        if region.length >= 32:
            return f"Map ({region.length}B)"
        return f"Calibration ({region.length}B)"

    def _export_json(self):
        if not self._regions:
            return
        from tricoretool.patch_engine import diff_to_patchset, export_json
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
# Main Window
# =============================================================================

class TriCoreToolWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.engine = PatchEngine()

        self.setWindowTitle(f"TriCoreTool v{__version__}")
        self.setMinimumSize(1000, 650)
        self.resize(1100, 700)

        # Central widget with splitter
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Tab widget
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        self.identify_tab = IdentifyTab(self.engine)
        self.maps_tab = MapsTab(self.engine)
        self.cal_tab = CalibrationTab(self.engine)
        self.patch_tab = PatchTab(self.engine)
        self.compare_tab = CompareTab(self.engine)
        self.export_tab = ExportTab(self.engine)
        self.log_tab = LogTab(self.engine)

        self.tabs.addTab(self.identify_tab, "◎  Identify")
        self.tabs.addTab(self.maps_tab, "▦  Maps")
        self.tabs.addTab(self.cal_tab, "⚙  Tune")
        self.tabs.addTab(self.patch_tab, "⚡  Patch")
        self.tabs.addTab(self.compare_tab, "⇄  Compare")
        self.tabs.addTab(self.export_tab, "↗  Export")
        self.tabs.addTab(self.log_tab, "▤  Log")

        main_layout.addWidget(self.tabs, 1)

        # Sidebar
        self.sidebar = SidebarWidget()
        main_layout.addWidget(self.sidebar)

        # Status bar
        self.statusBar().showMessage(
            f"TriCoreTool v{__version__} — MED17 / ME17 / EDC17 TriCore ECU Toolkit"
        )

        # Connections
        self.identify_tab.file_loaded.connect(self._on_file_loaded)

    def _on_file_loaded(self, path: str):
        self.sidebar.update_info(self.engine)
        self.maps_tab.refresh()
        self.cal_tab.refresh()
        self.patch_tab.refresh()
        self.log_tab.append(f"Loaded: {Path(path).name}")
        self.log_tab.append(self.engine.summary())
        self.statusBar().showMessage(
            f"Loaded: {Path(path).name} — "
            f"{self.engine.rom_info.variant.name if self.engine.rom_info and self.engine.rom_info.variant else '?'}"
        )
        # Switch to maps tab
        self.tabs.setCurrentIndex(1)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(bosch_stylesheet())

    window = TriCoreToolWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
