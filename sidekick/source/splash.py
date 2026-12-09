"""Startup sequence shown before the launcher window.

1. SplitSync card: placeholder logo, name, credits and a loading ring. Stays for
   at least MIN_LOADING seconds and until the launcher reports it is ready.
2. Fade to black.
3. LemonSPY card: "By LemonSPY" scrolls down into place in steady steps (a
   handheld-console boot nod); as it lands the lemon fades in and a light sweeps
   across the text.
4. The splash fades out over the launcher window.

Click, Space, Enter or Esc skips the remaining animation, but only once
startup work is done. Reduced motion swaps the movement for short fades.
Errors never wait for the animation: callers show them before or instead.
"""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

MIN_LOADING = 3.0
BLACK_FADE = 0.45
LEMON_HOLD = 3.3
OUT_FADE = 0.45

CREDITS = ('SplitSync by LemonSPY  ·  Native co-op built on community recompilation projects  ·  '
           'Not affiliated with Nintendo. Bring your own ROM.')


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t)**3


def draw_splitsync_logo(p, rect, phase=0.0):
    """Placeholder mark: two halves of a ring, offset, with sync arrowheads."""
    p.save()
    size = min(rect.width(), rect.height())
    center = rect.center()
    ring = QRectF(center.x()-size*.36, center.y()-size*.36, size*.72, size*.72)
    width = size*.13
    spin = phase*20
    for start, color, shift in ((90+spin, '#7be0a0', -1), (270+spin, '#ff8a7a', 1)):
        pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(ring.translated(shift*size*.035, 0), int((start+14)*16), int(152*16))
        angle = math.radians(start+14+152)
        tip = QPointF(ring.center().x()+shift*size*.035 + math.cos(angle)*ring.width()/2,
                      ring.center().y() - math.sin(angle)*ring.height()/2)
        head = QPainterPath()
        heading = angle + math.pi/2
        for spread in (-.55, .55):
            head.moveTo(tip)
            head.lineTo(tip.x() - math.cos(heading+spread)*width*1.2, tip.y() + math.sin(heading+spread)*width*1.2)
        p.setPen(QPen(QColor(color), width*.6, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(head)
    p.restore()


class Splash(QWidget):
    finished = Signal()

    def __init__(self, backdrop, lemon_path, reduced_motion=False, geometry=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle('SplitSync')
        self.backdrop_image = backdrop
        self.backdrop = None
        self.lemon = QPixmap(str(lemon_path))
        self.reduced = reduced_motion
        self.status = 'Starting…'
        self.ready_at = None
        self.started = time.monotonic()
        self.phase = 'loading'
        self.phase_start = self.started
        self.skip = False
        self.done = False
        self.out = 0.0
        self.resize(1180, 740)
        if geometry:
            self.setGeometry(geometry)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(16)
        self.setCursor(Qt.BusyCursor)

    # driving ──────────────────────────────────────────────────────────
    def set_status(self, text):
        self.status = text
        self.update()

    def ready(self):
        if self.ready_at is None:
            self.ready_at = time.monotonic()
            self.setCursor(Qt.ArrowCursor)

    def elapsed(self):
        return time.monotonic() - self.phase_start

    def enter(self, phase):
        self.phase = phase
        self.phase_start = time.monotonic()

    def step(self):
        now = time.monotonic()
        if self.phase == 'loading':
            if self.ready_at is not None and (now - self.started >= MIN_LOADING or self.skip):
                self.enter('black')
        elif self.phase == 'black':
            if self.elapsed() >= (0.2 if self.skip else BLACK_FADE):
                self.enter('lemon')
        elif self.phase == 'lemon':
            if self.elapsed() >= (0.6 if self.skip else LEMON_HOLD):
                self.enter('out')
                self.finished.emit()
        elif self.phase == 'out':
            self.out = min(1.0, self.elapsed()/OUT_FADE)
            self.setWindowOpacity(1 - self.out)
            if self.out >= 1:
                self.timer.stop()
                self.done = True
                self.close()
                return
        self.update()

    def request_skip(self):
        if self.ready_at is not None:
            self.skip = True

    def mousePressEvent(self, event):
        self.request_skip()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self.request_skip()

    # painting ─────────────────────────────────────────────────────────
    def shell(self):
        return QRectF(self.rect()).adjusted(14, 14, -14, -14)

    def paintEvent(self, event):
        from gui import alpha, blurred, font   # shared look; imported late to avoid a cycle
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        shell = self.shell()
        clip = QPainterPath()
        clip.addRoundedRect(shell, 20, 20)
        p.setClipPath(clip)
        p.fillRect(shell, QColor('#07070d'))
        if self.phase in ('loading', 'black'):
            if self.backdrop is None or self.backdrop.size() != shell.size().toSize():
                self.backdrop = QPixmap.fromImage(blurred(self.backdrop_image, shell.size().toSize()))
            p.drawPixmap(shell.topLeft(), self.backdrop)
            p.fillRect(shell, alpha('#07070f', 175))
            self.paint_card(p, shell, font, alpha)
            if self.phase == 'black':
                p.fillRect(shell, alpha('#000000', 255*ease(self.elapsed()/BLACK_FADE)))
        else:
            p.fillRect(shell, QColor('#000000'))
            self.paint_lemon(p, shell, font, alpha)

    def paint_card(self, p, shell, font, alpha):
        t = time.monotonic() - self.started
        show = ease(t/0.6) if not self.reduced else min(1.0, t/0.3)
        rise = 0 if self.reduced else 18*(1-show)
        p.setOpacity(show)
        center = shell.center()
        logo = QRectF(center.x()-58, center.y()-150+rise, 116, 116)
        draw_splitsync_logo(p, logo, 0 if self.reduced else math.sin(t*1.4)*.4)
        title = font(58, display=True, spacing=6)
        p.setFont(title)
        p.setPen(QColor('#ffffff'))
        p.drawText(QRectF(shell.left(), logo.bottom()+10, shell.width(), 74), Qt.AlignCenter, 'SPLITSYNC')
        p.setFont(font(13, QFont.DemiBold, spacing=3))
        p.setPen(QColor('#a9a6c2'))
        p.drawText(QRectF(shell.left(), logo.bottom()+82, shell.width(), 22), Qt.AlignCenter,
                   'CO-OP FOR CLASSIC GAMES')
        ring = QRectF(center.x()-15, logo.bottom()+138, 30, 30)
        p.setPen(QPen(alpha('#ffffff', 34), 3))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(ring)
        p.setPen(QPen(QColor('#7be0a0'), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(ring, int(-t*420*16) % (360*16), 110*16)
        p.setFont(font(12, QFont.Normal))
        p.setPen(QColor('#8f8ca8'))
        status = 'Ready' if self.ready_at is not None else self.status
        p.drawText(QRectF(shell.left(), ring.bottom()+12, shell.width(), 20), Qt.AlignCenter, status)
        p.setFont(font(11, QFont.Normal))
        p.setPen(QColor('#6f6c88'))
        p.drawText(QRectF(shell.left()+40, shell.bottom()-46, shell.width()-80, 20), Qt.AlignCenter, CREDITS)
        p.setOpacity(1)

    def paint_lemon(self, p, shell, font, alpha):
        t = self.elapsed()
        center = shell.center()
        # The lemon arrives as the text lands, so the scroll never crosses it.
        appear = ease(t/0.6) if self.reduced else ease((t-1.6)/0.6)
        if not self.lemon.isNull():
            p.setOpacity(appear)
            size = 170
            pix = self.lemon.scaled(size*2, size*2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pix.setDevicePixelRatio(2)
            box = QRectF(center.x()-pix.width()/4, center.y()-130, pix.width()/2, pix.height()/2)
            p.drawPixmap(box.topLeft(), pix)
            p.setOpacity(1)
        text = 'By LemonSPY'
        face = font(30, display=True, spacing=2)
        rest_y = center.y()+78
        if self.reduced:
            y = rest_y
            p.setOpacity(ease((t-0.3)/0.5))
        else:
            # Moves in whole 3px steps, like a scanline-bound boot logo.
            travel = min(1.0, max(0.0, (t-0.25)/1.45))
            y = shell.top()-40 + (rest_y - shell.top() + 40)*travel
            y = rest_y if travel >= 1 else math.floor(y/3)*3
        metrics = QFontMetricsF(face)
        width = metrics.horizontalAdvance(text)
        path = QPainterPath()
        path.addText(center.x()-width/2, y, face, text)
        p.fillPath(path, QColor('#ffd34d'))
        shine_t = (t-1.85)/0.45
        if 0 <= shine_t <= 1 and not self.reduced:
            x = center.x()-width/2 - 60 + (width+120)*shine_t
            sweep = QLinearGradient(x-40, 0, x+40, 0)
            sweep.setColorAt(0, alpha('#ffffff', 0))
            sweep.setColorAt(.5, alpha('#ffffff', 230))
            sweep.setColorAt(1, alpha('#ffffff', 0))
            p.save()
            p.setClipPath(path)
            p.fillRect(QRectF(x-40, y-60, 80, 80), sweep)
            p.restore()
        p.setOpacity(1)
