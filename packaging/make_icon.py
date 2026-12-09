"""Render the SplitSync app icon (art/icon.png, packaging/icon.ico, packaging/icon.png).

Run: python packaging/make_icon.py   (needs PySide6 and Pillow)
"""
from pathlib import Path
import sys
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import QApplication
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SIZE = 1024


def render():
    image = QImage(SIZE, SIZE, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    box = QRectF(64, 64, SIZE-128, SIZE-128)
    shape = QPainterPath()
    shape.addRoundedRect(box, 200, 200)
    bg = QLinearGradient(box.topLeft(), box.bottomRight())
    bg.setColorAt(0, QColor('#1f2140'))
    bg.setColorAt(1, QColor('#0a0b14'))
    p.fillPath(shape, bg)
    glow = QRadialGradient(box.center(), box.width()*.48)
    glow.setColorAt(0, QColor(123, 224, 160, 95))
    glow.setColorAt(1, QColor(123, 224, 160, 0))
    p.fillPath(shape, glow)
    p.setPen(QColor(255, 255, 255, 40))
    p.drawPath(shape)
    sys.path.insert(0, str(ROOT/'sidekick'/'source'))
    from brand import draw_mark
    draw_mark(p, box.adjusted(110, 110, -110, -110))
    p.end()
    return image


if __name__ == '__main__':
    app = QApplication([])
    icon = render()
    icon.save(str(ROOT/'packaging'/'icon.png'))
    icon.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(str(ROOT/'sidekick'/'art'/'icon.png'))
    Image.open(ROOT/'packaging'/'icon.png').save(
        ROOT/'packaging'/'icon.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('icons written')
