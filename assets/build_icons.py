"""
Rebuild assets/icon.ico (Windows exe icon) and assets/icon-256.png from the SVGs.

Small frames (16-48 px) come from icon-small.svg, which is simplified to stay
legible; large frames (64-256 px) come from icon.svg.

    pip install PyQt5 Pillow
    python assets/build_icons.py
"""

import io
import sys
from pathlib import Path

from PIL import Image
from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
SMALL = [16, 24, 32, 48]
LARGE = [64, 128, 256]


def render(svg: Path, size: int) -> Image.Image:
    renderer = QSvgRenderer(str(svg))
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    renderer.render(p, QRectF(0, 0, size, size))
    p.end()
    buf = QByteArray()
    dev = QBuffer(buf)
    dev.open(QIODevice.WriteOnly)
    img.save(dev, "PNG")
    return Image.open(io.BytesIO(bytes(buf))).convert("RGBA")


def main() -> int:
    QApplication.instance() or QApplication(sys.argv)
    frames = [render(HERE / "icon-small.svg", s) for s in SMALL]
    frames += [render(HERE / "icon.svg", s) for s in LARGE]
    largest = frames[-1]
    largest.save(HERE / "icon-256.png")
    largest.save(HERE / "icon.ico", sizes=[(f.width, f.height) for f in frames],
                 append_images=frames[:-1])
    print("wrote", HERE / "icon.ico", [f.width for f in frames])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
