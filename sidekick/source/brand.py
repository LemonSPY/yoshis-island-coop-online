"""The SplitSync mark: an "S" built from two halves, one per player.

The top half (mint) and bottom half (coral) are separate strokes with a small
gap: split, but in sync. `sync` animates the halves: 0 = locked together,
1 = slid apart. Pure QPainter, so it renders the same in the app, the splash
and the generated app icon.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen

MINT = '#7be0a0'
CORAL = '#ff8a7a'


def mark_paths(rect, sync=0.0):
    """Return (top_path, bottom_path, stroke_width) for the mark inside rect."""
    size = min(rect.width(), rect.height())
    c = rect.center()
    r = size * 0.215                       # radius of each half's bowl
    width = size * 0.16
    slide = size * (0.035 + 0.11 * sync)    # horizontal split between halves
    lift = size * 0.02 * sync

    def arc(center, start, sweep):
        path = QPainterPath()
        box = QRectF(center.x() - r, center.y() - r, 2 * r, 2 * r)
        a = math.radians(start)
        path.moveTo(center.x() + r * math.cos(a), center.y() - r * math.sin(a))
        path.arcTo(box, start, sweep)
        return path
    top = arc(QPointF(c.x() - slide, c.y() - r - lift), 25, 245)        # upper-right, over, down to the middle
    bottom = arc(QPointF(c.x() + slide, c.y() + r + lift), 90, -245)    # middle, round, out lower-left
    return top, bottom, width


def draw_mark(p, rect, sync=0.0, top_color=MINT, bottom_color=CORAL, opacity=1.0):
    top, bottom, width = mark_paths(rect, sync)
    p.save()
    p.setOpacity(p.opacity() * opacity)
    p.setBrush(Qt.NoBrush)
    for path, color in ((top, top_color), (bottom, bottom_color)):
        p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
    p.restore()


def loader_sync(t):
    """Loading animation: halves drift apart, then snap back into sync (period 1.6 s)."""
    phase = (t % 1.6) / 1.6
    if phase < 0.45:
        return math.sin(phase / 0.45 * math.pi / 2)            # ease out to apart
    if phase < 0.7:
        x = (phase - 0.45) / 0.25
        return 1 - x * x * (3 - 2 * x)                          # smooth snap back
    return 0.0                                                  # hold locked
