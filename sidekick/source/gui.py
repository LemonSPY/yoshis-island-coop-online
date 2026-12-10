"""Sidekick's graphical launcher, sharing the terminal's command controller.

Layout: a frameless glass shell with an icon rail on the left, a status bar on
top, a full-bleed hero for the selected game, and a bottom bar holding the game
switcher. Lobby, settings, setup and activity open as a slide-in drawer on the
right so the game stays visible behind them.
"""
import argparse
from datetime import datetime
import getpass
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import webbrowser

from PySide6.QtCore import (
    QEasingCurve, QEvent, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QImage, QKeySequence, QLinearGradient,
    QIcon, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient, QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QFileDialog, QGraphicsOpacityEffect,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QScrollArea,
    QSlider, QStackedLayout, QVBoxLayout, QWidget,
)

from account import AccountError, PRIVACY_URL, SIGNUP_URL, SITE
from library import APP_VERSION, GAMES, REPO, Library
from main import Terminal, library_lock
from expansions import GAME_IDS, ExpansionError, NeedsPackages, is_owner, pack, upload_keys
from paths import DATA_DIR, resource
from files import FileError, describe_size, is_program

# Packaged builds unpack data beside the code in sys._MEIPASS.
ART = resource('art')
PROJECT_URL = f'https://github.com/{REPO}'

DESCRIPTIONS = {
    'yoshi': 'Explore the island together. Two Yoshis share one adventure, '
             'side by side on one screen or across the internet.',
    'mario': 'Take Mario and Luigi through the Mushroom Kingdom together '
             'using your existing native co-op build.',
}
PLAYTEST = {
    'yoshi': 'Online lobby and save/restore tested on one PC. Latency proxy tested.',
    'mario': 'Two native instances connected through a local latency proxy.',
}
THEMES = {
    'yoshi': dict(accent='#7be0a0', deep='#2f9d63', ink='#08170f', hue=None, focus=.62),
    'mario': dict(accent='#ff8a7a', deep='#d9443f', ink='#1d0806', hue='#c4502c', focus=.28),
}
ACTIVE = ['yoshi']  # game whose theme is on screen; new widgets pick it up


def theme():
    return THEMES[ACTIVE[0]]


SHORT = {'yoshi': "YOSHI'S ISLAND", 'mario': 'SUPER MARIO WORLD'}

UI_FONTS = ['Segoe UI Variable Text', 'Segoe UI', 'Inter', 'Cantarell', 'DejaVu Sans']
DISPLAY_FONTS = ['Segoe UI Black', 'Arial Black', 'Inter Black', 'DejaVu Sans']


# ── small helpers ────────────────────────────────────────────────────────────

def font(size, weight=QFont.DemiBold, display=False, spacing=0.0):
    value = QFont()
    value.setFamilies(DISPLAY_FONTS if display else UI_FONTS)
    value.setPixelSize(int(size))
    value.setWeight(QFont.Black if display else weight)
    if spacing:
        value.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return value


def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(int(a.red()+(b.red()-a.red())*t), int(a.green()+(b.green()-a.green())*t),
                  int(a.blue()+(b.blue()-a.blue())*t), int(a.alpha()+(b.alpha()-a.alpha())*t))


def alpha(color, value):
    color = QColor(color)
    color.setAlpha(max(0, min(255, int(value))))
    return color


def tween(owner, start, end, ms, setter, curve=QEasingCurve.OutCubic, done=None):
    animation = QVariantAnimation(owner)
    animation.setStartValue(float(start))
    animation.setEndValue(float(end))
    animation.setDuration(ms)
    animation.setEasingCurve(curve)
    animation.valueChanged.connect(setter)
    if done:
        animation.finished.connect(done)
    animation.start(QVariantAnimation.DeleteWhenStopped)
    return animation


def halt(animation):
    """Stop an animation that Qt may already have deleted after finishing."""
    try:
        if animation:
            animation.stop()
    except RuntimeError:
        pass


def fx(effect):
    """Opacity setter that switches the effect off at full opacity (cheaper repaints)."""
    def set_value(value):
        effect.setOpacity(value)
        effect.setEnabled(value < .999)
    return set_value


def key_value(key):
    return key.value if hasattr(key, 'value') else int(key)


def draw_icon(p, name, rect, color, width=1.8):
    """Line icons drawn on a 24-unit grid so they stay crisp at any size."""
    p.save()
    p.translate(rect.x(), rect.y())
    p.scale(rect.width()/24, rect.height()/24)
    pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    if name == 'home':
        path.moveTo(4, 11); path.lineTo(12, 4.5); path.lineTo(20, 11)
        path.moveTo(6.5, 9.5); path.lineTo(6.5, 19.5); path.lineTo(17.5, 19.5); path.lineTo(17.5, 9.5)
        path.moveTo(10.5, 19.5); path.lineTo(10.5, 15); path.lineTo(13.5, 15); path.lineTo(13.5, 19.5)
    elif name == 'grid':
        for x in (4.5, 13.5):
            for y in (4.5, 13.5):
                path.addRoundedRect(QRectF(x, y, 6, 6), 1.8, 1.8)
    elif name == 'user':
        path.addEllipse(QPointF(12, 8.5), 3.6, 3.6)
        path.moveTo(5, 19.5); path.cubicTo(5.5, 14.5, 18.5, 14.5, 19, 19.5)
    elif name == 'users':
        path.addEllipse(QPointF(9, 9), 3.2, 3.2)
        path.moveTo(3, 19); path.cubicTo(3.5, 14.5, 14.5, 14.5, 15, 19)
        path.moveTo(15, 5.8); path.cubicTo(18.5, 6, 18.5, 12, 15, 12.2)
        path.moveTo(17.5, 14.6); path.cubicTo(19.6, 15.2, 21, 16.8, 21, 19)
    elif name == 'gear':
        path.addEllipse(QPointF(12, 12), 3, 3)
        path.addEllipse(QPointF(12, 12), 6.6, 6.6)
        for i in range(8):
            angle = i*math.pi/4
            path.moveTo(12+math.cos(angle)*6.6, 12+math.sin(angle)*6.6)
            path.lineTo(12+math.cos(angle)*9, 12+math.sin(angle)*9)
    elif name == 'list':
        for y in (7, 12, 17):
            path.moveTo(9, y); path.lineTo(19.5, y)
            path.addEllipse(QPointF(5, y), .6, .6)
    elif name == 'play':
        tri = QPainterPath()
        tri.moveTo(8, 5.5); tri.lineTo(18.5, 12); tri.lineTo(8, 18.5); tri.closeSubpath()
        p.setBrush(QColor(color)); p.drawPath(tri)
    elif name == 'sliders':
        for y, x in ((7, 15), (12, 8.5), (17, 13)):
            path.moveTo(4, y); path.lineTo(x-2.2, y)
            path.moveTo(x+2.2, y); path.lineTo(20, y)
            path.addEllipse(QPointF(x, y), 2.2, 2.2)
    elif name == 'back':
        path.moveTo(14.5, 6); path.lineTo(8.5, 12); path.lineTo(14.5, 18)
    elif name == 'next':
        path.moveTo(9.5, 6); path.lineTo(15.5, 12); path.lineTo(9.5, 18)
    elif name == 'close':
        path.moveTo(7, 7); path.lineTo(17, 17); path.moveTo(17, 7); path.lineTo(7, 17)
    elif name == 'min':
        path.moveTo(7, 12.5); path.lineTo(17, 12.5)
    elif name == 'max':
        path.addRoundedRect(QRectF(7, 7, 10, 10), 1.5, 1.5)
    elif name == 'cloud':
        path.moveTo(7.5, 18); path.cubicTo(3, 18, 3, 11.5, 7.5, 11.5)
        path.cubicTo(8, 6.5, 15.5, 6, 16.5, 10.5); path.cubicTo(21.5, 10.5, 21.5, 18, 17, 18)
        path.closeSubpath()
        path.moveTo(12, 16); path.lineTo(12, 12); path.moveTo(10.2, 13.8); path.lineTo(12, 12); path.lineTo(13.8, 13.8)
    elif name == 'globe':
        path.addEllipse(QPointF(12, 12), 8, 8)
        path.addEllipse(QPointF(12, 12), 3.6, 8)
        path.moveTo(4, 12); path.lineTo(20, 12)
    elif name == 'refresh':
        path.arcMoveTo(QRectF(5, 5, 14, 14), 60)
        path.arcTo(QRectF(5, 5, 14, 14), 60, 300)
        path.moveTo(15.6, 3.6); path.lineTo(15.7, 6.9); path.lineTo(12.4, 7.2)
    elif name in ('star', 'star-fill'):
        star = QPainterPath()
        for i in range(10):
            radius = 8.5 if i % 2 == 0 else 3.8
            angle = -math.pi/2 + i*math.pi/5
            point = QPointF(12+math.cos(angle)*radius, 12.6+math.sin(angle)*radius)
            star.moveTo(point) if i == 0 else star.lineTo(point)
        star.closeSubpath()
        if name == 'star-fill':
            p.setBrush(QColor(color))
        p.drawPath(star)
    elif name == 'exit':
        path.moveTo(13, 5); path.lineTo(6, 5); path.lineTo(6, 19); path.lineTo(13, 19)
        path.moveTo(10, 12); path.lineTo(19.5, 12); path.moveTo(16.5, 9); path.lineTo(19.5, 12); path.lineTo(16.5, 15)
    elif name == 'save':
        path.addRoundedRect(QRectF(5, 5, 14, 14), 2, 2)
        path.moveTo(8.5, 5); path.lineTo(8.5, 9.5); path.lineTo(15, 9.5); path.lineTo(15, 5)
        path.addRoundedRect(QRectF(8.5, 13, 7, 6), 1, 1)
    elif name == 'resume':
        path.arcMoveTo(QRectF(4.5, 4.5, 15, 15), 140)
        path.arcTo(QRectF(4.5, 4.5, 15, 15), 140, -320)
        path.moveTo(4.2, 6.2); path.lineTo(5.4, 9.6); path.lineTo(8.8, 8.6)
        tri = QPainterPath()
        tri.moveTo(10.5, 9.3); tri.lineTo(15, 12); tri.lineTo(10.5, 14.7); tri.closeSubpath()
        p.setBrush(QColor(color)); p.drawPath(tri); p.setBrush(Qt.NoBrush)
    elif name == 'plus':
        path.moveTo(12, 6); path.lineTo(12, 18); path.moveTo(6, 12); path.lineTo(18, 12)
    elif name == 'pad':
        path.addRoundedRect(QRectF(3, 7, 18, 11), 5.5, 5.5)
        path.moveTo(8, 10.5); path.lineTo(8, 14.5); path.moveTo(6, 12.5); path.lineTo(10, 12.5)
        path.addEllipse(QPointF(15.5, 11.2), .7, .7); path.addEllipse(QPointF(17.5, 13.6), .7, .7)
    elif name == 'folder':
        path.moveTo(4, 7); path.lineTo(10, 7); path.lineTo(12, 9); path.lineTo(20, 9)
        path.lineTo(20, 18.5); path.lineTo(4, 18.5); path.closeSubpath()
    elif name == 'file':
        path.moveTo(6, 3.5); path.lineTo(14, 3.5); path.lineTo(18.5, 8); path.lineTo(18.5, 20.5)
        path.lineTo(6, 20.5); path.closeSubpath(); path.moveTo(14, 3.5); path.lineTo(14, 8); path.lineTo(18.5, 8)
    elif name == 'pencil':
        path.moveTo(5, 19); path.lineTo(5.8, 15.2); path.lineTo(15.5, 5.5); path.lineTo(18.5, 8.5)
        path.lineTo(8.8, 18.2); path.closeSubpath(); path.moveTo(13.5, 7.5); path.lineTo(16.5, 10.5)
    elif name == 'send':
        path.moveTo(4, 11.5); path.lineTo(20, 4.5); path.lineTo(13.5, 20); path.lineTo(11, 13.5); path.closeSubpath()
        path.moveTo(11, 13.5); path.lineTo(20, 4.5)
    elif name == 'inbox':
        path.moveTo(4, 13); path.lineTo(6.5, 5.5); path.lineTo(17.5, 5.5); path.lineTo(20, 13); path.lineTo(20, 19)
        path.lineTo(4, 19); path.closeSubpath(); path.moveTo(4, 13); path.lineTo(9, 13); path.lineTo(10, 15.5)
        path.lineTo(14, 15.5); path.lineTo(15, 13); path.lineTo(20, 13)
    elif name == 'disc':
        path.addRoundedRect(QRectF(5, 4, 14, 16), 2, 2)
        path.moveTo(9, 8); path.lineTo(15, 8); path.moveTo(9, 11); path.lineTo(15, 11)
    elif name == 'key':
        path.addEllipse(QPointF(8.5, 12), 3.5, 3.5)
        path.moveTo(12, 12); path.lineTo(20, 12); path.lineTo(20, 15); path.moveTo(17, 12); path.lineTo(17, 14.5)
    elif name == 'bolt':
        bolt = QPainterPath()
        bolt.moveTo(13, 3.5); bolt.lineTo(6, 13.5); bolt.lineTo(11.5, 13.5)
        bolt.lineTo(10.5, 20.5); bolt.lineTo(18, 10.5); bolt.lineTo(12.5, 10.5); bolt.closeSubpath()
        p.drawPath(bolt)
    elif name == 'dot':
        p.setBrush(QColor(color)); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(12, 12), 4, 4)
    p.drawPath(path)
    p.restore()


def blurred(image, size, tint=None, radius=14):
    """Gaussian blur at quarter resolution, then a smooth upscale to the target."""
    from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene
    target = QSize(max(1, size.width()), max(1, size.height()))
    small = QSize(max(16, target.width()//4), max(16, target.height()//4))
    pad = radius*2
    source = image.scaled(small + QSize(pad*2, pad*2), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(QPixmap.fromImage(source))
    effect = QGraphicsBlurEffect()
    effect.setBlurRadius(radius)
    effect.setBlurHints(QGraphicsBlurEffect.QualityHint)
    item.setGraphicsEffect(effect)
    scene.addItem(item)
    soft = QImage(source.size(), QImage.Format_ARGB32_Premultiplied)
    soft.fill(Qt.transparent)
    painter = QPainter(soft)
    scene.render(painter, QRectF(soft.rect()), QRectF(0, 0, source.width(), source.height()))
    painter.end()
    x, y = (soft.width()-small.width())//2, (soft.height()-small.height())//2
    soft = soft.copy(x, y, small.width(), small.height())
    return tinted(soft.scaled(target, Qt.IgnoreAspectRatio, Qt.SmoothTransformation), tint)


def tinted(image, tint):
    image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    if tint:
        painter = QPainter(image)
        painter.setCompositionMode(QPainter.CompositionMode_SoftLight)
        painter.fillRect(image.rect(), alpha(tint, 255))
        painter.setCompositionMode(QPainter.CompositionMode_Multiply)
        painter.fillRect(image.rect(), mix(tint, '#ffffff', .55))
        painter.end()
    return image


# ── animated controls ────────────────────────────────────────────────────────

class Hover:
    """Mixin giving a widget an eased 0→1 hover value."""
    def init_hover(self):
        self.hover = 0.0
        self._hover_anim = None
        self.setAttribute(Qt.WA_Hover)

    def hover_to(self, value, ms=180):
        halt(self._hover_anim)
        self._hover_anim = tween(self, self.hover, value, ms, self._set_hover)

    def _set_hover(self, value):
        self.hover = value
        self.update()

    def enterEvent(self, event):
        self.hover_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hover_to(0.0, 260)
        super().leaveEvent(event)


class Button(Hover, QAbstractButton):
    """Pill button. kind: accent | glass | ghost | chip | danger."""
    def __init__(self, text='', icon=None, kind='glass', height=40, action=None, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.setText(text)
        self.icon_name = icon
        self.kind = kind
        self.accent = QColor(theme()['accent'])
        self.ink = QColor(theme()['ink'])
        self.setFixedHeight(height)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.font_ = font(11 if height < 36 else 12, QFont.Bold, spacing=1.1)
        if action:
            self.clicked.connect(lambda checked=False: action())
        self.updateGeometry()

    def set_theme(self, accent, ink):
        self.accent, self.ink = QColor(accent), QColor(ink)
        self.update()

    def setText(self, text):
        super().setText(text)
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        metrics = QFontMetricsF(font(11 if self.height() < 36 else 12, QFont.Bold, spacing=1.1))
        text = metrics.horizontalAdvance(self.text().upper()) if self.text() else 0
        pad = self.height()*.55
        icon = self.height()*.42 + (8 if self.text() else 0) if self.icon_name else 0
        width = text + icon + pad*2 if self.text() else self.height()
        return QSize(int(width), self.height())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(.42)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        radius = rect.height()/2
        h = self.hover
        down = self.isDown()
        text_color = QColor('#f3f1ff')
        if self.kind == 'accent':
            top = mix(self.accent, '#ffffff', .18 + .12*h)
            bottom = mix(self.accent, '#000000', .08 if not down else .2)
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            grad.setColorAt(0, top); grad.setColorAt(1, bottom)
            if h > 0:  # soft halo
                p.setPen(Qt.NoPen)
                p.setBrush(alpha(self.accent, 40*h))
                p.drawRoundedRect(rect, radius, radius)
            p.setPen(QPen(alpha('#ffffff', 60 + 40*h), 1))
            p.setBrush(grad)
            text_color = self.ink
        elif self.kind == 'danger':
            p.setPen(QPen(alpha('#ff8f8f', 60 + 60*h), 1))
            p.setBrush(alpha('#ff5d5d', 26 + 40*h))
            text_color = QColor('#ffd9d9')
        elif self.kind == 'ghost':
            p.setPen(Qt.NoPen)
            p.setBrush(alpha('#ffffff', (28 if self.isChecked() else 0) + 22*h + (12 if down else 0)))
            text_color = mix('#b9b6cf', '#ffffff', h)
        elif self.kind == 'chip':
            p.setPen(Qt.NoPen)
            p.setBrush(alpha('#ffffff', 14 + 20*h))
            text_color = mix('#c9c6dc', '#ffffff', h)
        else:
            p.setPen(QPen(alpha('#ffffff', 22 + 34*h), 1))
            p.setBrush(alpha('#ffffff', 16 + 22*h + (14 if down else 0)))
        p.drawRoundedRect(rect, radius, radius)
        if self.hasFocus() and self.focusPolicy() != Qt.NoFocus:
            p.setPen(QPen(alpha(self.accent, 200), 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), radius-1.5, radius-1.5)
        size = rect.height()*.42
        p.setFont(font(11 if self.height() < 36 else 12, QFont.Bold, spacing=1.1))
        text = self.text().upper()
        text_w = QFontMetricsF(p.font()).horizontalAdvance(text) if text else 0
        gap = 8 if text else 0
        total = (size + gap if self.icon_name else 0) + text_w
        x = rect.center().x() - total/2
        if self.icon_name:
            icon_color = text_color if self.kind != 'chip' else self.accent
            draw_icon(p, self.icon_name, QRectF(x, rect.center().y()-size/2, size, size), icon_color,
                      2.0 if self.kind == 'accent' else 1.8)
            x += size + gap
        if text:
            p.setPen(text_color)
            p.drawText(QRectF(x, rect.top(), text_w+2, rect.height()), Qt.AlignVCenter | Qt.AlignLeft, text)


class RailButton(Hover, QAbstractButton):
    def __init__(self, icon, tip, action, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.icon_name = icon
        self.active = 0.0
        self.accent = QColor(theme()['accent'])
        self.setToolTip(tip)
        self.setFixedSize(42, 42)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda checked=False: action())
        self._anim = None

    def set_active(self, on):
        target = 1.0 if on else 0.0
        if abs(target - self.active) < .01:
            return
        halt(self._anim)
        self._anim = tween(self, self.active, target, 260, self._set_active)

    def _set_active(self, value):
        self.active = value
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        p.setPen(Qt.NoPen)
        p.setBrush(mix(alpha('#ffffff', 16*self.hover), alpha(self.accent, 46), self.active))
        p.drawEllipse(rect)
        color = mix(mix('#8d8aa6', '#ffffff', self.hover), self.accent, self.active)
        draw_icon(p, self.icon_name, rect.adjusted(9, 9, -9, -9), color)


class Toggle(QAbstractButton):
    def __init__(self, checked, action, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.knob = 1.0 if checked else 0.0
        self.accent = QColor(theme()['accent'])
        self.setFixedSize(42, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.toggled.connect(lambda on: (tween(self, self.knob, 1.0 if on else 0.0, 220, self._set,
                                               QEasingCurve.OutBack), action(on)))

    def _set(self, value):
        self.knob = value
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        t = max(0.0, min(1.0, self.knob))
        p.setPen(Qt.NoPen)
        p.setBrush(mix(alpha('#ffffff', 34), alpha(self.accent, 230), t))
        p.drawRoundedRect(rect, rect.height()/2, rect.height()/2)
        x = rect.left() + 3 + (rect.width()-rect.height())*self.knob
        p.setBrush(QColor('#ffffff'))
        p.drawEllipse(QRectF(x, rect.top()+3, rect.height()-6, rect.height()-6))


class Segmented(QWidget):
    """Pill of options with a highlight that glides to the chosen one."""
    changed = Signal(str)

    def __init__(self, options, current, height=34, parent=None):
        super().__init__(parent)
        self.options = options  # list of (key, label, dot colour or None)
        self.current = current
        self.accent = QColor(theme()['accent'])
        self.slide = float(self.index(current))
        self.hover_index = -1
        self.setFixedHeight(height)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.font_ = font(11, QFont.Bold, spacing=1.0)
        self._anim = None

    def index(self, key):
        return next((i for i, option in enumerate(self.options) if option[0] == key), 0)

    def widths(self):
        metrics = QFontMetricsF(self.font_)
        return [metrics.horizontalAdvance(label) + 34 + (14 if dot else 0) for _, label, dot in self.options]

    def sizeHint(self):
        return QSize(int(sum(self.widths()) + 8), self.height())

    def set_current(self, key, animate=True):
        if key == self.current:
            return
        self.current = key
        halt(self._anim)
        if animate:
            self._anim = tween(self, self.slide, self.index(key), 380, self._set_slide, QEasingCurve.OutQuint)
        else:
            self._set_slide(self.index(key))

    def _set_slide(self, value):
        self.slide = value
        self.update()

    def boxes(self):
        widths = self.widths()
        scale = (self.width()-8)/max(1.0, sum(widths))
        x, boxes = 4.0, []
        for width in widths:
            boxes.append(QRectF(x, 4, width*scale, self.height()-8))
            x += width*scale
        return boxes

    def mouseMoveEvent(self, event):
        found = next((i for i, box in enumerate(self.boxes()) if box.contains(event.position())), -1)
        if found != self.hover_index:
            self.hover_index = found
            self.update()

    def leaveEvent(self, event):
        self.hover_index = -1
        self.update()

    def mouseReleaseEvent(self, event):
        for box, (key, _, _) in zip(self.boxes(), self.options):
            if box.contains(event.position()) and key != self.current:
                self.changed.emit(key)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setPen(QPen(alpha('#ffffff', 20), 1))
        p.setBrush(alpha('#05060c', 120))
        p.drawRoundedRect(rect, rect.height()/2, rect.height()/2)
        boxes = self.boxes()
        low = max(0, min(len(boxes)-1, int(math.floor(self.slide))))
        high = min(len(boxes)-1, low+1)
        t = self.slide - low
        a, b = boxes[low], boxes[high]
        pill = QRectF(a.left()+(b.left()-a.left())*t, a.top(), a.width()+(b.width()-a.width())*t, a.height())
        p.setPen(Qt.NoPen)
        p.setBrush(alpha(self.accent, 52))
        p.drawRoundedRect(pill, pill.height()/2, pill.height()/2)
        p.setFont(self.font_)
        for i, (box, (key, label, dot)) in enumerate(zip(boxes, self.options)):
            weight = max(0.0, 1 - abs(self.slide - i))
            color = mix(mix('#9895b0', '#ffffff', .6 if i == self.hover_index else 0), self.accent, weight)
            text_rect = QRectF(box)
            if dot:
                metrics = QFontMetricsF(self.font_)
                start = box.center().x() - (metrics.horizontalAdvance(label)+14)/2
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(dot))
                p.drawEllipse(QPointF(start+4, box.center().y()), 3.5, 3.5)
                text_rect = QRectF(start+14, box.top(), box.width(), box.height())
                p.setPen(color)
                p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, label)
            else:
                p.setPen(color)
                p.drawText(text_rect, Qt.AlignCenter, label)


class Pill(Hover, QAbstractButton):
    """Two-line info capsule used in the top bar."""
    def __init__(self, icon, action=None, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.icon_name = icon
        self.title = ''
        self.subtitle = ''
        self.busy = False
        self.spin = 0.0
        self.accent = QColor(theme()['accent'])
        self.setFixedHeight(46)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._turn)
        if action:
            self.setCursor(Qt.PointingHandCursor)
            self.clicked.connect(lambda checked=False: action())

    def set_text(self, title, subtitle, busy=False):
        if (title, subtitle, busy) == (self.title, self.subtitle, self.busy):
            return
        self.title, self.subtitle, self.busy = title, subtitle, busy
        if busy and not self.timer.isActive():
            self.timer.start(16)
        elif not busy:
            self.timer.stop()
        self.updateGeometry()
        self.update()

    def _turn(self):
        self.spin = (self.spin + 7) % 360
        self.update()

    def sizeHint(self):
        width = max(QFontMetricsF(font(12, QFont.Bold)).horizontalAdvance(self.title),
                    QFontMetricsF(font(11, QFont.Normal)).horizontalAdvance(self.subtitle))
        return QSize(int(width + 74 + (30 if self.busy else 0)), 46)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setPen(QPen(alpha('#ffffff', 16 + 18*self.hover), 1))
        p.setBrush(alpha('#0a0b14', 120 + 30*self.hover))
        p.drawRoundedRect(rect, rect.height()/2, rect.height()/2)
        circle = QRectF(rect.left()+7, rect.top()+7, rect.height()-14, rect.height()-14)
        p.setPen(Qt.NoPen)
        p.setBrush(alpha('#ffffff', 18))
        p.drawEllipse(circle)
        draw_icon(p, self.icon_name, circle.adjusted(7, 7, -7, -7), '#e8e6f5')
        x = circle.right() + 10
        p.setPen(QColor('#f4f2ff'))
        p.setFont(font(12, QFont.Bold))
        p.drawText(QRectF(x, rect.top()+6, rect.width(), 18), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setPen(QColor('#8f8ca8'))
        p.setFont(font(11, QFont.Normal))
        p.drawText(QRectF(x, rect.top()+23, rect.width(), 16), Qt.AlignLeft | Qt.AlignVCenter, self.subtitle)
        if self.busy:
            spinner = QRectF(rect.right()-30, rect.center().y()-8, 16, 16)
            p.setPen(QPen(alpha('#ffffff', 30), 2.2))
            p.drawEllipse(spinner)
            p.setPen(QPen(self.accent, 2.2, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(spinner, int(-self.spin*16), 100*16)


class Avatar(Hover, QAbstractButton):
    def __init__(self, name, subtitle, action, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.name = name
        self.subtitle = subtitle
        self.accent = QColor(theme()['accent'])
        self.deep = QColor(theme()['deep'])
        self.setFixedHeight(46)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda checked=False: action())

    def set_subtitle(self, text):
        if text != self.subtitle:
            self.subtitle = text
            self.updateGeometry()
            self.update()

    def sizeHint(self):
        width = max(QFontMetricsF(font(13, QFont.Bold)).horizontalAdvance(self.name),
                    QFontMetricsF(font(11, QFont.Normal)).horizontalAdvance(self.subtitle))
        return QSize(int(width + 64), 46)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        circle = QRectF(rect.right()-42, rect.center().y()-20, 40, 40)
        ring = QRadialGradient(circle.center(), 26)
        ring.setColorAt(.75, alpha(self.accent, 90*self.hover))
        ring.setColorAt(1, alpha(self.accent, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(ring)
        p.drawEllipse(circle.adjusted(-6, -6, 6, 6))
        grad = QLinearGradient(circle.topLeft(), circle.bottomRight())
        grad.setColorAt(0, self.accent)
        grad.setColorAt(1, self.deep)
        p.setBrush(grad)
        p.setPen(QPen(alpha('#ffffff', 90), 1.5))
        p.drawEllipse(circle)
        p.setPen(QColor('#0c0d16'))
        p.setFont(font(16, display=True))
        p.drawText(circle, Qt.AlignCenter, (self.name[:1] or '?').upper())
        text = QRectF(rect.left(), rect.top()+5, circle.left()-12-rect.left(), 20)
        p.setPen(QColor('#f4f2ff'))
        p.setFont(font(13, QFont.Bold))
        p.drawText(text, Qt.AlignRight | Qt.AlignVCenter, self.name)
        p.setPen(QColor('#8f8ca8'))
        p.setFont(font(11, QFont.Normal))
        p.drawText(text.translated(0, 18), Qt.AlignRight | Qt.AlignVCenter, self.subtitle)


class GameCard(Hover, QAbstractButton):
    def __init__(self, key, art, action, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.key = key
        self.art = art
        self.selected = False
        self.ready = False
        self.favorite = False
        self.setFixedSize(258, 344)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda checked=False: action(key))
        self.cover = None
        self.custom = None      # user's own cover image, if set

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        theme = THEMES[self.key]
        accent = QColor(theme['accent'])
        lift = 8*self.hover
        rect = QRectF(self.rect()).adjusted(6, 10-lift, -6, -6-lift)
        # shadow
        for i in range(6):
            p.setPen(Qt.NoPen)
            p.setBrush(alpha('#000000', 18 - i*2))
            p.drawRoundedRect(rect.adjusted(-i, -i+4+lift*.5, i, i+4+lift*.5), 20+i, 20+i)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 18, 18)
        p.save()
        p.setClipPath(clip)
        if self.cover is None or self.cover.size() != rect.size().toSize():
            if self.custom is not None:
                scaled = self.custom.scaled(rect.size().toSize(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                x, y = (scaled.width()-int(rect.width()))//2, (scaled.height()-int(rect.height()))//2
                self.cover = QPixmap.fromImage(scaled.copy(x, y, int(rect.width()), int(rect.height())))
            else:
                source = tinted(self.art, theme['hue'])
                scaled = source.scaledToHeight(int(rect.height()*1.06), Qt.SmoothTransformation)
                x = int(max(0, min(scaled.width()-rect.width(), scaled.width()*theme['focus']-rect.width()/2)))
                self.cover = QPixmap.fromImage(scaled.copy(x, 0, int(rect.width()), int(rect.height())))
        zoom = 1 + .04*self.hover
        target = QRectF(rect.center().x()-rect.width()*zoom/2, rect.center().y()-rect.height()*zoom/2,
                        rect.width()*zoom, rect.height()*zoom)
        p.drawPixmap(target, self.cover, QRectF(self.cover.rect()))
        shade = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        shade.setColorAt(0, alpha('#06070d', 40))
        shade.setColorAt(.45, alpha('#06070d', 30))
        shade.setColorAt(1, alpha('#06070d', 235))
        p.fillRect(rect, shade)
        glow = QRadialGradient(rect.center().x(), rect.bottom(), rect.width())
        glow.setColorAt(0, alpha(accent, 70 + 50*self.hover))
        glow.setColorAt(1, alpha(accent, 0))
        p.fillRect(rect, glow)
        p.restore()
        border = mix(alpha('#ffffff', 26 + 40*self.hover), alpha(accent, 230), 1.0 if self.selected else 0.0)
        p.setPen(QPen(border, 2 if self.selected else 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect, 18, 18)
        # badges
        badge = 'SELECTED' if self.selected else ('READY' if self.ready else 'SETUP NEEDED')
        p.setFont(font(10, QFont.Bold, spacing=1.2))
        bw = QFontMetricsF(p.font()).horizontalAdvance(badge) + 26
        box = QRectF(rect.left()+14, rect.top()+14, bw, 24)
        p.setPen(Qt.NoPen)
        p.setBrush(alpha(accent, 220) if self.selected else alpha('#0a0b14', 170))
        p.drawRoundedRect(box, 12, 12)
        p.setBrush(QColor(theme['ink']) if self.selected else (accent if self.ready else QColor('#f2b35b')))
        p.drawEllipse(QPointF(box.left()+11, box.center().y()), 3, 3)
        p.setPen(QColor(theme['ink']) if self.selected else QColor('#eeeaff'))
        p.drawText(box.adjusted(19, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, badge)
        if self.favorite:
            draw_icon(p, 'star-fill', QRectF(rect.right()-36, rect.top()+14, 22, 22), '#ffd66b')
        p.setPen(QColor('#ffffff'))
        p.setFont(font(23, display=True))
        title = QRectF(rect.left()+18, rect.bottom()-112, rect.width()-36, 64)
        p.drawText(title, Qt.AlignLeft | Qt.AlignBottom | Qt.TextWordWrap, SHORT[self.key])
        p.setPen(QColor('#b7b3cc'))
        p.setFont(font(11, QFont.Normal))
        p.drawText(QRectF(rect.left()+18, rect.bottom()-44, rect.width()-36, 32),
                   Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, 'Native co-op · 2 players · Online rooms')


class AddCard(Hover, QAbstractButton):
    def __init__(self, action, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.setFixedSize(200, 344)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda checked=False: action())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(6, 10, -6, -6)
        p.setPen(QPen(alpha('#ffffff', 40 + 60*self.hover), 1.4, Qt.DashLine))
        p.setBrush(alpha('#ffffff', 6 + 10*self.hover))
        p.drawRoundedRect(rect, 18, 18)
        circle = QRectF(rect.center().x()-22, rect.center().y()-40, 44, 44)
        p.setPen(Qt.NoPen)
        p.setBrush(alpha('#ffffff', 20 + 20*self.hover))
        p.drawEllipse(circle)
        draw_icon(p, 'plus', circle.adjusted(11, 11, -11, -11), '#ffffff', 2)
        p.setPen(QColor('#e9e6f8'))
        p.setFont(font(12, QFont.Bold, spacing=1.0))
        p.drawText(QRectF(rect.left(), circle.bottom()+14, rect.width(), 20), Qt.AlignCenter, 'ADD GAME BUILD')
        p.setPen(QColor('#8f8ca8'))
        p.setFont(font(11, QFont.Normal))
        p.drawText(QRectF(rect.left()+20, circle.bottom()+36, rect.width()-40, 40),
                   Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, 'Point SplitSync at a native co-op executable')


class KeyCapture(Hover, QAbstractButton):
    captured = Signal(str)

    def __init__(self, value, parent=None):
        super().__init__(parent)
        self.init_hover()
        self.value = value
        self.capturing = False
        self.setFixedSize(124, 32)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.ClickFocus)
        self.clicked.connect(lambda checked=False: self.begin())

    def event(self, event):
        if self.capturing and event.type() == QEvent.ShortcutOverride:
            event.accept()
            return True
        return super().event(event)

    def begin(self):
        self.capturing = True
        self.setFocus()
        self.grabKeyboard()
        self.update()

    def end(self):
        self.capturing = False
        self.releaseKeyboard()
        self.update()

    def focusNextPrevChild(self, forward):
        return False if self.capturing else super().focusNextPrevChild(forward)

    def focusOutEvent(self, event):
        if self.capturing:
            self.end()
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        if not self.capturing:
            return super().keyPressEvent(event)
        if key_value(event.key()) == key_value(Qt.Key_Escape):
            self.end()
            return
        name = qt_key_name(event)
        if name:
            self.end()
            self.captured.emit(name)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -2.5)
        accent = QColor(theme()['accent'])
        p.setPen(Qt.NoPen)
        p.setBrush(alpha('#000000', 90))
        p.drawRoundedRect(rect.translated(0, 2), 8, 8)
        p.setPen(QPen(alpha(accent, 220) if self.capturing else alpha('#ffffff', 30 + 40*self.hover), 1))
        p.setBrush(alpha('#1d1e2e', 255))
        p.drawRoundedRect(rect, 8, 8)
        p.setPen(accent if self.capturing else QColor('#f1efff'))
        p.setFont(font(12, QFont.Bold))
        p.drawText(rect, Qt.AlignCenter, 'Press a key…' if self.capturing else self.value)


def qt_key_name(event):
    """Translate a Qt key press to the names controls.py accepts."""
    key = key_value(event.key())
    code = event.nativeScanCode()
    k = lambda name: key_value(getattr(Qt, name))
    if event.modifiers() & Qt.KeypadModifier:
        if k('Key_0') <= key <= k('Key_9'):
            return f'Keypad {key - k("Key_0")}'
        return {k('Key_Enter'): 'Keypad Enter', k('Key_Plus'): 'Keypad +', k('Key_Minus'): 'Keypad -',
                k('Key_Asterisk'): 'Keypad *', k('Key_Slash'): 'Keypad /', k('Key_Period'): 'Keypad .'}.get(key)
    if k('Key_A') <= key <= k('Key_Z') or k('Key_0') <= key <= k('Key_9'):
        return chr(key)
    if k('Key_F1') <= key <= k('Key_F12'):
        return f'F{key - k("Key_F1") + 1}'
    if key == k('Key_Shift'):
        return 'Right Shift' if code in (0x36, 62) else 'Left Shift'
    if key == k('Key_Control'):
        return 'Right Ctrl' if code in (0x11D, 105) else 'Left Ctrl'
    return {
        k('Key_Space'): 'Space', k('Key_Return'): 'Return', k('Key_Enter'): 'Return', k('Key_Tab'): 'Tab',
        k('Key_Up'): 'Up', k('Key_Down'): 'Down', k('Key_Left'): 'Left', k('Key_Right'): 'Right',
        k('Key_Backspace'): 'Backspace', k('Key_Delete'): 'Delete', k('Key_Insert'): 'Insert',
        k('Key_Home'): 'Home', k('Key_End'): 'End', k('Key_PageUp'): 'PageUp', k('Key_PageDown'): 'PageDown',
        k('Key_Minus'): '-', k('Key_Equal'): '=', k('Key_BracketLeft'): '[', k('Key_BracketRight'): ']',
        k('Key_Backslash'): '\\', k('Key_Semicolon'): ';', k('Key_Apostrophe'): "'", k('Key_Comma'): ',',
        k('Key_Period'): '.', k('Key_Slash'): '/', k('Key_QuoteLeft'): '`',
    }.get(key)


# ── containers ───────────────────────────────────────────────────────────────

class Rail(QWidget):
    def __init__(self, radius, parent=None):
        super().__init__(parent)
        self.radius = radius
        self.accent = QColor(theme()['accent'])
        self.setFixedWidth(76)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        r = self.radius()
        path = QPainterPath()
        path.moveTo(rect.right(), rect.top())
        path.lineTo(rect.left()+r, rect.top())
        path.arcTo(QRectF(rect.left(), rect.top(), 2*r, 2*r), 90, 90)
        path.lineTo(rect.left(), rect.bottom()-r)
        path.arcTo(QRectF(rect.left(), rect.bottom()-2*r, 2*r, 2*r), 180, 90)
        path.lineTo(rect.right(), rect.bottom())
        path.closeSubpath()
        p.fillPath(path, alpha('#06070d', 175))
        p.setPen(QPen(alpha('#ffffff', 14), 1))
        p.drawLine(QPointF(rect.right()-.5, rect.top()), QPointF(rect.right()-.5, rect.bottom()))
        # logo mark
        logo = QRectF(rect.center().x()-17, 24, 34, 34)
        p.setPen(Qt.NoPen)
        glow = QRadialGradient(logo.center(), 30)
        glow.setColorAt(0, alpha(self.accent, 70))
        glow.setColorAt(1, alpha(self.accent, 0))
        p.setBrush(glow)
        p.drawEllipse(logo.adjusted(-14, -14, 14, 14))
        from brand import draw_mark
        draw_mark(p, logo.adjusted(-3, -3, 3, 3))

    @staticmethod
    def group(widgets):
        holder = QWidget()
        holder.setObjectName('railGroup')
        holder.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(4, 6, 4, 6)
        layout.setSpacing(6)
        for widget in widgets:
            layout.addWidget(widget, 0, Qt.AlignHCenter)
        return holder


class Drawer(QWidget):
    """Scrim plus a glass panel that glides in from the right edge."""
    closed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.amount = 0.0
        self.radius = 20
        self.panel = QWidget(self)
        self.panel.setObjectName('panel')
        self.panel.paintEvent = self._paint_panel
        self.panel_layout = QVBoxLayout(self.panel)
        self.panel_layout.setContentsMargins(22, 20, 22, 20)
        self.panel_layout.setSpacing(14)
        header = QHBoxLayout()
        self.back = Button(icon='back', kind='ghost', height=32)
        self.back.hide()
        header.addWidget(self.back)
        self.heading = QLabel()
        self.heading.setObjectName('drawerTitle')
        header.addWidget(self.heading, 1)
        header.addWidget(Button(icon='close', kind='ghost', height=32, action=self.close_drawer))
        self.panel_layout.addLayout(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.panel_layout.addWidget(self.scroll, 1)
        self.fade = QGraphicsOpacityEffect(self.scroll)
        self.scroll.setGraphicsEffect(self.fade)
        self.kind = None
        self._anim = None
        self._back_action = None
        self.back.clicked.connect(lambda: self._back_action and self._back_action())
        self.hide()

    def panel_width(self):
        return min(400, self.width()-40)

    def show_page(self, kind, title, page, back=None):
        page.setObjectName('drawerPage')
        page.setAttribute(Qt.WA_StyledBackground, True)
        self.kind = kind
        self.heading.setText(title.upper())
        self._back_action = back
        self.back.setVisible(back is not None)
        old = self.scroll.takeWidget()
        if old:
            old.deleteLater()
        self.scroll.setWidget(page)
        if self.isVisible() and self.amount > .99:
            tween(self, 0.0, 1.0, 260, fx(self.fade))
        else:
            fx(self.fade)(1.0)
            self.open_drawer()

    def open_drawer(self):
        self.setGeometry(self.parent().rect())
        self.show()
        self.raise_()
        self._animate(1.0, 420, QEasingCurve.OutQuint)

    def close_drawer(self):
        if self.isVisible():
            self._animate(0.0, 280, QEasingCurve.InCubic, self._finish_close)

    def _finish_close(self):
        if self.amount < .01:
            self.hide()
            self.kind = None
            self.closed.emit()

    def _animate(self, target, ms, curve, done=None):
        halt(self._anim)
        self._anim = tween(self, self.amount, target, ms, self._set_amount, curve, done)

    def _set_amount(self, value):
        self.amount = value
        self.layout_panel()
        self.update()

    def layout_panel(self):
        width = self.panel_width()
        margin, top = 14, 54  # leave the window buttons uncovered
        x = self.width() - margin - width + (width+margin+20)*(1-self.amount)
        self.panel.setGeometry(int(x), top, width, self.height()-top-margin)

    def resizeEvent(self, event):
        self.layout_panel()

    def mousePressEvent(self, event):
        if not self.panel.geometry().contains(event.position().toPoint()):
            self.close_drawer()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        rect = QRectF(self.rect())
        r = self.radius
        path.moveTo(rect.left(), rect.top()); path.lineTo(rect.right()-r, rect.top())
        path.arcTo(QRectF(rect.right()-2*r, rect.top(), 2*r, 2*r), 90, -90)
        path.lineTo(rect.right(), rect.bottom()-r)
        path.arcTo(QRectF(rect.right()-2*r, rect.bottom()-2*r, 2*r, 2*r), 0, -90)
        path.lineTo(rect.left(), rect.bottom()); path.closeSubpath()
        p.fillPath(path, alpha('#04040a', 120*self.amount))

    def _paint_panel(self, event):
        p = QPainter(self.panel)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.panel.rect()).adjusted(.5, .5, -.5, -.5)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0, alpha('#1d1c31', 246))
        grad.setColorAt(1, alpha('#0e0f1b', 250))
        p.setPen(QPen(alpha('#ffffff', 26), 1))
        p.setBrush(grad)
        p.drawRoundedRect(rect, 18, 18)
        shine = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top()+90))
        shine.setColorAt(0, alpha('#ffffff', 14))
        shine.setColorAt(1, alpha('#ffffff', 0))
        p.setPen(Qt.NoPen)
        p.setBrush(shine)
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 17, 17)


class Toast(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.text = ''
        self.amount = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self._animate(0.0, 320))
        self._anim = None
        self.hide()

    def show_text(self, text):
        self.text = str(text)
        metrics = QFontMetricsF(font(13, QFont.DemiBold))
        width = min(self.parent().width()-160, metrics.horizontalAdvance(self.text) + 64)
        self.resize(int(width), 44)
        self.place()
        self.show()
        self.raise_()
        self._animate(1.0, 360)
        self.timer.start(4200)
        self.update()

    def place(self):
        parent = self.parent()
        y = parent.height() - 120 + 16*(1-self.amount)
        self.move(int((parent.width()-self.width())/2), int(y))

    def _animate(self, target, ms):
        halt(self._anim)
        self._anim = tween(self, self.amount, target, ms, self._set, QEasingCurve.OutCubic,
                           (lambda: self.hide()) if target == 0 else None)

    def _set(self, value):
        self.amount = value
        self.place()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self.amount)
        rect = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setPen(QPen(alpha('#ffffff', 30), 1))
        p.setBrush(alpha('#15152a', 240))
        p.drawRoundedRect(rect, rect.height()/2, rect.height()/2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(THEMES[self.parent().game_key()]['accent']))
        p.drawEllipse(QPointF(rect.left()+22, rect.center().y()), 4, 4)
        p.setPen(QColor('#f1efff'))
        p.setFont(font(13, QFont.DemiBold))
        p.drawText(rect.adjusted(36, 0, -20, 0), Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetricsF(p.font()).elidedText(self.text, Qt.ElideRight, rect.width()-60))


class UpdatePanel(QWidget):
    """Full-window overlay for launcher updates: prompt → countdown → progress → done/error."""
    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.mode = None
        self.count = 0
        self.done = 0
        self.total = 0
        self.message = ''
        self.amount = 0.0
        self.card = QWidget(self)
        self.card.setObjectName('updateCard')
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        box = QVBoxLayout(self.card)
        box.setContentsMargins(30, 26, 30, 24)
        box.setSpacing(10)
        self.title = QLabel()
        self.title.setObjectName('drawerTitle')
        self.versions = QLabel()
        self.versions.setObjectName('value')
        self.body = QLabel()
        self.body.setObjectName('description')
        self.body.setWordWrap(True)
        self.counter = QLabel()
        self.counter.setObjectName('muted')
        for widget in (self.title, self.versions, self.body, self.counter):
            box.addWidget(widget)
        box.addSpacing(8)
        row = QHBoxLayout()
        self.primary = Button('Update now', 'cloud', 'accent', 42)
        self.secondary = Button('Not now', None, 'glass', 42)
        row.addWidget(self.primary)
        row.addWidget(self.secondary)
        row.addStretch()
        box.addLayout(row)
        self.card.setFixedWidth(460)
        self.cancel = Button('Cancel', 'close', 'chip', 30)
        self.cancel.setParent(self)
        self.tick_timer = QTimer(self)
        self.tick_timer.timeout.connect(self._count_down)
        self.hide()

    def layout_children(self):
        self.setGeometry(self.window_.rect())
        self.card.adjustSize()
        shell = self.window_.shell_rect()
        self.card.move(int(shell.center().x()-self.card.width()/2), int(shell.center().y()-self.card.height()/2))
        self.cancel.adjustSize()
        self.cancel.move(int(shell.right()-self.cancel.width()-30), int(shell.bottom()-62))

    def resizeEvent(self, event):
        self.layout_children()

    def show_prompt(self, policy, countdown=True):
        from library import APP_VERSION
        required = policy.required
        self.mode = 'prompt'
        self.title.setText('UPDATE REQUIRED' if required else 'UPDATE AVAILABLE')
        self.versions.setText(f'{APP_VERSION}  →  {policy.latest}')
        summary = policy.release().get('summary', '')
        why = ('Other players have moved to a newer, incompatible version. You can keep using the lobby, '
               'but games stay locked until you update.') if required else 'Your saves and settings are kept.'
        self.body.setText(f'{summary}\n\n{why}'.strip())
        self.secondary.setText('Lobby only' if required else 'Not now')
        self._wire(self.primary, self.window_.start_update)
        self._wire(self.secondary, lambda: self.window_.dismiss_update(required))
        self.card.show()
        self.cancel.hide()
        self.count = 5 if countdown else 0
        self._update_counter()
        if countdown:
            self.tick_timer.start(1000)
        self._appear()

    def show_progress(self, version):
        self.tick_timer.stop()
        self.mode = 'progress'
        self.message = f'Updating SplitSync to {version}'
        self.done = self.total = 0
        self.card.hide()
        self._wire(self.cancel, self.window_.cancel_update)
        self.cancel.show()
        self._appear()
        self.update()

    def show_error(self, text, required):
        self.mode = 'prompt'
        self.title.setText('UPDATE PAUSED')
        self.versions.setText('')
        self.body.setText(f'{text}\n\nYour current version is untouched.')
        self.counter.setText('')
        self.primary.setText('Retry')
        self.secondary.setText('Lobby only' if required else 'Skip for now')
        self._wire(self.primary, self.window_.start_update)
        self._wire(self.secondary, lambda: self.window_.dismiss_update(required))
        self.cancel.hide()
        self.card.show()
        self._appear()

    def progress(self, done, total):
        self.done, self.total = done, total
        self.update()

    def _wire(self, button, action):
        # One permanent connection per button; only the target action changes.
        actions = self.__dict__.setdefault('_actions', {})
        if button not in actions:
            button.clicked.connect(lambda checked=False, button=button: self._actions[button]())
        actions[button] = action

    def _count_down(self):
        self.count -= 1
        self._update_counter()
        if self.count <= 0:
            self.tick_timer.stop()
            self.window_.start_update()

    def _update_counter(self):
        self.primary.setText('Update now')
        self.counter.setText(f'Starting in {self.count}…' if self.count > 0 else '')

    def _appear(self):
        self.layout_children()
        self.show()
        self.raise_()
        if self.amount < 1:
            tween(self, self.amount, 1.0, 320, self._set_amount)

    def _set_amount(self, value):
        self.amount = value
        self.update()

    def close_panel(self):
        self.tick_timer.stop()
        self.mode = None
        tween(self, self.amount, 0.0, 240, self._set_amount, done=self.hide)

    def keyPressEvent(self, event):
        if key_value(event.key()) == key_value(Qt.Key_Escape) and self.mode == 'prompt':
            self.secondary.click()

    def mousePressEvent(self, event):
        event.accept()            # the launcher underneath is paused while this is open

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        shell = self.window_.shell_rect()
        clip = QPainterPath()
        clip.addRoundedRect(shell, self.window_.radius(), self.window_.radius())
        p.setClipPath(clip)
        p.fillRect(shell, alpha('#05050c', (235 if self.mode == 'progress' else 200)*self.amount))
        if self.mode == 'progress':
            p.setOpacity(self.amount)
            p.setPen(QColor('#ffffff'))
            p.setFont(font(30, display=True, spacing=1))
            p.drawText(QRectF(shell.left(), shell.center().y()-60, shell.width(), 44), Qt.AlignCenter, self.message.upper())
            p.setFont(font(13, QFont.Normal))
            p.setPen(QColor('#a9a6c2'))
            p.drawText(QRectF(shell.left(), shell.center().y()-8, shell.width(), 22), Qt.AlignCenter,
                       'Keep SplitSync open. Your saves and settings are not touched.')
            bar = QRectF(shell.left(), shell.bottom()-8, shell.width(), 8)
            p.fillRect(bar, alpha('#ffffff', 26))
            share = self.done/self.total if self.total else 0
            accent = QColor(theme()['accent'])
            grad = QLinearGradient(bar.topLeft(), bar.topRight())
            grad.setColorAt(0, mix(accent, '#ffffff', .3))
            grad.setColorAt(1, accent)
            p.fillRect(QRectF(bar.left(), bar.top(), bar.width()*share, bar.height()), grad)
            mb = 1024*1024
            label = (f'{self.done/mb:.1f} MB / {self.total/mb:.1f} MB' if self.total
                     else f'{self.done/mb:.1f} MB')
            p.setPen(QColor('#e9e6f8'))
            p.setFont(font(13, QFont.Bold))
            p.drawText(QRectF(shell.left()+30, shell.bottom()-62, 400, 30), Qt.AlignVCenter | Qt.AlignLeft, label)


class SignInPanel(QWidget):
    """Full-window sign-in. A SplitSync account is required to use the launcher."""
    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.amount = 0.0
        self.busy = False
        self.card = QWidget(self)
        self.card.setObjectName('updateCard')
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        box = QVBoxLayout(self.card)
        box.setContentsMargins(30, 26, 30, 24)
        box.setSpacing(10)
        title = QLabel('SIGN IN TO SPLITSYNC')
        title.setObjectName('drawerTitle')
        intro = QLabel('Use your SplitSync account to play. Your games, saves and settings stay on this computer.')
        self.browser = Button('Sign in with your browser', 'globe', 'accent', 44, self.browser_sign_in)
        self.code = QLabel()
        self.code.setObjectName('drawerTitle')
        self.code.setAlignment(Qt.AlignCenter)
        self.code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.code.hide()
        self.code_note = QLabel()
        self.code_note.setObjectName('rowSub')
        self.code_note.setWordWrap(True)
        self.code_note.setOpenExternalLinks(True)
        self.code_note.hide()
        self.cancel_browser = Button('Cancel', None, 'ghost', 34, self.stop_browser)
        self.cancel_browser.hide()
        self.browser_cancelled = False
        alt = QLabel('Or use your email and password')
        alt.setObjectName('section')
        intro.setObjectName('description')
        intro.setWordWrap(True)
        self.email = QLineEdit()
        self.email.setPlaceholderText('Email')
        self.password = QLineEdit()
        self.password.setPlaceholderText('Password')
        self.password.setEchoMode(QLineEdit.Password)
        self.error = QLabel()
        self.error.setObjectName('rowSub')
        self.error.setWordWrap(True)
        self.error.setStyleSheet('color:#ff9a9a;')
        for widget in (title, intro, self.browser, self.code, self.code_note, self.cancel_browser,
                       alt, self.email, self.password, self.error):
            box.addWidget(widget)
        row = QHBoxLayout()
        self.primary = Button('Sign in', 'user', 'glass', 42, self.submit)
        create = Button('Create account', None, 'glass', 42, lambda: webbrowser.open(SIGNUP_URL))
        row.addWidget(self.primary)
        row.addWidget(create)
        row.addStretch()
        row.addWidget(Button('Quit', None, 'ghost', 42, window.close))
        box.addLayout(row)
        note = QLabel(f'Password reset isn\'t available yet. <a href="{PRIVACY_URL}" style="color:#b9b5d6;">Privacy</a>')
        note.setObjectName('muted')
        note.setOpenExternalLinks(True)
        box.addWidget(note)
        self.card.setFixedWidth(500)
        self.email.returnPressed.connect(self.password.setFocus)
        self.password.returnPressed.connect(self.submit)
        window.signin_done.connect(self.finished)
        window.signin_code.connect(self.show_code)
        self.hide()

    def browser_sign_in(self):
        if self.busy:
            return
        self.busy = True
        self.browser_cancelled = False
        self.error.setText('Opening your browser…')
        self.browser.setEnabled(False)
        self.primary.setEnabled(False)
        account, window = self.window_.controller.account, self.window_

        def work():
            try:
                window.signin_done.emit(account.browser_login(lambda code, url: window.signin_code.emit(code, url),
                                                              lambda: self.browser_cancelled), '')
            except (AccountError, OSError) as error:
                window.signin_done.emit('', '' if getattr(error, 'kind', '') == 'cancelled' else str(error))
        threading.Thread(target=work, daemon=True).start()

    def show_code(self, code, url):
        self.error.setText('')
        self.code.setText(code)
        self.code_note.setText(f'Check that your browser shows this code, then approve it. '
                               f'Browser didn\'t open? <a href="{url}" style="color:#b9b5d6;">Open the sign-in page</a>')
        for widget in (self.code, self.code_note, self.cancel_browser):
            widget.show()
        self.layout_children()

    def stop_browser(self):
        self.browser_cancelled = True

    def reset_browser(self):
        for widget in (self.code, self.code_note, self.cancel_browser):
            widget.hide()
        self.browser.setEnabled(True)
        self.layout_children()

    def layout_children(self):
        self.setGeometry(self.window_.rect())
        self.card.adjustSize()
        shell = self.window_.shell_rect()
        self.card.move(int(shell.center().x()-self.card.width()/2), int(shell.center().y()-self.card.height()/2))

    def resizeEvent(self, event):
        self.layout_children()

    def open(self, message=''):
        self.error.setText(message)
        self.email.setText(self.email.text() or self.window_.library.settings.get('last_account_email', ''))
        self.password.clear()
        self.layout_children()
        self.show()
        self.raise_()
        (self.password if self.email.text() else self.email).setFocus()
        if self.amount < 1:
            tween(self, self.amount, 1.0, 320, self._set_amount)

    def submit(self):
        if self.busy:
            return
        self.busy = True
        self.error.setText('Signing in…')
        self.primary.setEnabled(False)
        self.browser.setEnabled(False)
        email, password = self.email.text(), self.password.text()
        account, done = self.window_.controller.account, self.window_.signin_done

        def work():
            try:
                done.emit(account.login(email, password), '')
            except (AccountError, OSError) as error:
                done.emit('', str(error))
        threading.Thread(target=work, daemon=True).start()

    def finished(self, email, error):
        self.busy = False
        self.primary.setEnabled(True)
        self.reset_browser()
        if not email and not error:          # browser sign-in cancelled
            self.error.setText('')
            return
        if error:
            self.error.setText(error)
            self.password.selectAll()
            self.password.setFocus()
            return
        self.window_.library.settings['last_account_email'] = email
        self.window_.library.save_settings()
        self.password.clear()
        self.window_.report(f'Signed in as {email}.')
        QTimer.singleShot(600, self.window_.show_whats_new)
        tween(self, self.amount, 0.0, 240, self._set_amount, done=self.hide)
        self.window_.refresh()

    def _set_amount(self, value):
        self.amount = value
        self.update()

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        shell = self.window_.shell_rect()
        clip = QPainterPath()
        clip.addRoundedRect(shell, self.window_.radius(), self.window_.radius())
        p.setClipPath(clip)
        p.fillRect(shell, alpha('#05050c', 215*self.amount))


# ── window ───────────────────────────────────────────────────────────────────

class Window(QWidget):
    reported = Signal(str)
    update_progress = Signal(int, int)
    update_finished = Signal(str, str)   # (installer path or '', error or '')
    signin_done = Signal(str, str)       # (email or '', error or '')
    signin_code = Signal(str, str)       # (code to approve, browser url)
    package_done = Signal(str, str)      # (retry command or '', error or '')
    file_done = Signal(str, str)         # (message or '', error or '') from a file manager job
    MARGIN = 14

    def __init__(self, library):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setWindowTitle(f'SplitSync {APP_VERSION}')
        self.library = library
        self.controller = Terminal(library, lambda *parts: self.reported.emit(' '.join(map(str, parts))))
        self.controller.install_inline = False     # required downloads install in the background here
        self.package_running = False
        self.file_busy = False
        self.file_tab = 'mine'
        self.entries = []
        self.rooms = None
        self.rooms_game = None
        self.activity_box = None
        self.shown_game = self.controller.game
        self.pending_game = self.shown_game
        ACTIVE[0] = self.shown_game
        self.page = 'home'
        self.drift = 0.0
        self.fade = 1.0
        self.prev_backdrop = None
        self.backdrops = {}
        self.art = QImage(str(ART/'island-gateway.png'))
        if self.art.isNull():
            self.art = QImage(1600, 900, QImage.Format_ARGB32_Premultiplied)
            self.art.fill(QColor('#20304a'))
        self._capture_rooms()
        self.build()
        self.resize(1180, 740)
        self.setMinimumSize(1000, 640)
        self.reported.connect(self.report)
        self.file_done.connect(self.finish_file_job)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(350)
        self.frame_timer = QTimer(self)
        self.frame_timer.timeout.connect(self._drift)
        self.frame_timer.start(33)
        for sequence, action in [
            ('Ctrl+1', lambda: self.select_game('yoshi')), ('Ctrl+2', lambda: self.select_game('mario')),
            ('Ctrl+Tab', self.cycle_game), ('Escape', self.drawer.close_drawer),
            ('Ctrl+L', self.open_lobby), ('Ctrl+,', self.open_settings),
        ]:
            QShortcut(QKeySequence(sequence), self, activated=action)
        self.apply_game(animate=False)
        self.apply_custom_art()
        self.refresh()
        if not self.controller.account.signed_in:
            QTimer.singleShot(0, self.signin.open)

    # layout ──────────────────────────────────────────────────────────────
    def radius(self):
        return 0 if self.isMaximized() else 20

    def shell_rect(self):
        margin = 0 if self.isMaximized() else self.MARGIN
        return QRectF(self.rect()).adjusted(margin, margin, -margin, -margin)

    def build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(*[self.MARGIN]*4)
        root.setSpacing(0)

        self.rail = Rail(self.radius)
        rail = QVBoxLayout(self.rail)
        rail.setContentsMargins(0, 92, 0, 22)
        rail.setSpacing(14)
        self.nav_friends = RailButton('users', 'Friends & rooms', lambda: self.open_lobby('friends'))
        self.nav_files = RailButton('file', 'Files', self.open_files)
        self.nav_home = RailButton('home', 'Home', lambda: self.show_page('home'))
        self.nav_library = RailButton('grid', 'Library', lambda: self.show_page('library'))
        self.nav_settings = RailButton('gear', 'Settings', self.open_settings)
        self.nav_activity = RailButton('list', 'Activity', self.open_activity)
        rail.addStretch(2)
        rail.addWidget(Rail.group([self.nav_friends, self.nav_files]), 0, Qt.AlignHCenter)
        rail.addSpacing(6)
        rail.addWidget(Rail.group([self.nav_home, self.nav_library, self.nav_settings]), 0, Qt.AlignHCenter)
        rail.addStretch(3)
        rail.addWidget(Rail.group([self.nav_activity]), 0, Qt.AlignHCenter)
        root.addWidget(self.rail)

        self.content = QWidget()
        root.addWidget(self.content, 1)
        body = QVBoxLayout(self.content)
        body.setContentsMargins(40, 24, 30, 24)
        body.setSpacing(0)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.rooms_pill = Pill('users', self.open_lobby)
        self.status_pill = Pill('cloud', lambda: self.offer_update('manual')
                                if self.controller.policy.update_available else self.open_setup())
        self.avatar = Avatar(getpass.getuser() or 'Player', '', self.open_settings)
        left, middle, right = QHBoxLayout(), QHBoxLayout(), QHBoxLayout()
        left.addWidget(self.rooms_pill); left.addStretch()
        middle.addWidget(self.status_pill)
        right.addStretch(); right.addWidget(self.avatar); right.addSpacing(70)
        top.addLayout(left, 1); top.addLayout(middle, 0); top.addLayout(right, 1)
        body.addLayout(top)

        self.pages = QStackedLayout()
        holder = QWidget()
        holder.setLayout(self.pages)
        body.addWidget(holder, 1)
        self.home = self.build_home()
        self.library_page = self.build_library()
        self.pages.addWidget(self.home)
        self.pages.addWidget(self.library_page)
        self.page_fx = QGraphicsOpacityEffect(holder)
        fx(self.page_fx)(1.0)
        holder.setGraphicsEffect(self.page_fx)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.setup_button = Button('Game setup', 'disc', 'chip', 36, self.open_setup)
        bottom.addWidget(self.setup_button)
        self.switcher = Segmented([(key, SHORT[key], THEMES[key]['accent']) for key in GAMES],
                                  self.controller.game, 36)
        self.switcher.changed.connect(self.select_game)
        bottom.addWidget(self.switcher)
        bottom.addStretch()
        self.save_button = Button('Save slots', 'save', 'chip', 36, lambda: self.run('save'))
        self.exit_button = Button('Save & exit', 'exit', 'chip', 36, lambda: self.run('exit-game'))
        self.resume_button = Button('Resume', 'resume', 'chip', 36, lambda: self.run('resume'))
        for widget in (self.save_button, self.exit_button, self.resume_button):
            bottom.addWidget(widget)
        bottom.addSpacing(6)
        bottom.addWidget(Button('SplitSync site', 'globe', 'ghost', 36, lambda: webbrowser.open(SITE)))
        body.addLayout(bottom)

        controls = QWidget(self)
        row = QHBoxLayout(controls)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        row.addWidget(Button(icon='min', kind='ghost', height=30, action=self.showMinimized))
        row.addWidget(Button(icon='max', kind='ghost', height=30, action=self.toggle_maximized))
        self.close_button = Button(icon='close', kind='ghost', height=30, action=self.close)
        row.addWidget(self.close_button)
        controls.adjustSize()
        self.window_controls = controls

        self.drawer = Drawer(self.content)
        self.drawer.closed.connect(self.refresh)
        self.toast = Toast(self.content)
        self.updater = UpdatePanel(self)
        self.signin = SignInPanel(self)
        self.update_progress.connect(self.updater.progress)
        self.update_finished.connect(self.finish_update)
        self.package_done.connect(self.finish_packages)
        self.update_cancel = False
        self.update_running = False
        self.prompted = None
        self.last_input = time.monotonic()
        QApplication.instance().installEventFilter(self)
        self.idle_timer = QTimer(self)
        self.idle_timer.timeout.connect(self.check_idle_update)
        self.idle_timer.start(5000)
        self.opened_at = time.monotonic()
        self.content.game_key = lambda: self.controller.game

    def build_home(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(5)
        self.hero = QWidget()
        self.hero_fx = QGraphicsOpacityEffect(self.hero)
        self.hero.setGraphicsEffect(self.hero_fx)
        self.hero_box = QVBoxLayout(self.hero)
        self.hero_box.setContentsMargins(0, 0, 0, 0)
        self.hero_box.setSpacing(0)
        back = Button('All games', 'back', 'chip', 28, lambda: self.show_page('library'))
        self.hero_box.addWidget(back, 0, Qt.AlignLeft)
        self.hero_box.addSpacing(18)
        self.eyebrow = QLabel()
        self.eyebrow.setObjectName('eyebrow')
        self.eyebrow.setFont(font(11, QFont.Bold, spacing=2))
        self.hero_box.addWidget(self.eyebrow)
        self.hero_box.addSpacing(4)
        self.title = QLabel()
        self.title.setObjectName('heroTitle')
        self.hero_box.addWidget(self.title)
        self.hero_box.addSpacing(10)
        self.description = QLabel()
        self.description.setObjectName('description')
        self.description.setWordWrap(True)
        self.description.setMaximumWidth(470)
        self.hero_box.addWidget(self.description)
        self.hero_box.addSpacing(26)
        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.play_button = Button('Play', 'play', 'accent', 44, lambda: self.run('play'))
        self.lobby_button = Button('Lobby', 'users', 'glass', 44, self.open_lobby)
        self.config_button = Button('Configure', 'sliders', 'glass', 44, self.open_settings)
        self.favorite_button = Button(icon='star', kind='glass', height=44, action=lambda: self.run('favorite'))
        self.favorite_button.setToolTip('Favorite')
        for widget in (self.play_button, self.lobby_button, self.config_button, self.favorite_button):
            actions.addWidget(widget)
        actions.addStretch()
        self.hero_box.addLayout(actions)
        self.hero_box.addSpacing(18)
        self.meta = QLabel()
        self.meta.setObjectName('meta')
        self.meta.setWordWrap(True)
        self.meta.setMaximumWidth(660)
        self.hero_box.addWidget(self.meta)
        outer.addWidget(self.hero)
        outer.addStretch(4)
        return page

    def build_library(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 26, 0, 10)
        layout.setSpacing(4)
        heading = QLabel('LIBRARY')
        heading.setObjectName('pageTitle')
        layout.addWidget(heading)
        hint = QLabel('Pick a game to make it active. Swap any time with Ctrl+1 / Ctrl+2. '
                      'Set your own cover and background in Game setup → Look.')
        hint.setObjectName('muted')
        layout.addWidget(hint)
        layout.addSpacing(16)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.cards = {}
        for key in GAMES:
            card = GameCard(key, self.art, self.choose_from_library)
            self.cards[key] = card
            row.addWidget(card)
        row.addWidget(AddCard(self.open_setup))
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()
        return page

    # window chrome ───────────────────────────────────────────────────────
    def toggle_maximized(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange and hasattr(self, 'drawer'):
            margin = 0 if self.isMaximized() else self.MARGIN
            self.layout().setContentsMargins(margin, margin, margin, margin)
            self.drawer.radius = self.radius()
            self.backdrops.clear()
            self.update()
        super().changeEvent(event)

    def resizeEvent(self, event):
        self.backdrops.clear()
        self.prev_backdrop = None
        margin = 0 if self.isMaximized() else self.MARGIN
        self.window_controls.move(self.width()-margin-self.window_controls.width()-14, margin+12)
        self.window_controls.raise_()
        if self.drawer.isVisible():
            self.drawer.setGeometry(self.content.rect())
        if self.updater.isVisible():
            self.updater.layout_children()
        if self.signin.isVisible():
            self.signin.layout_children()
        self.fit_title()
        super().resizeEvent(event)

    def edges(self, pos):
        if self.isMaximized():
            return Qt.Edge(0)
        grip = self.MARGIN + 4
        edges = Qt.Edge(0)
        if pos.x() <= grip: edges |= Qt.LeftEdge
        if pos.x() >= self.width()-grip: edges |= Qt.RightEdge
        if pos.y() <= grip: edges |= Qt.TopEdge
        if pos.y() >= self.height()-grip: edges |= Qt.BottomEdge
        return edges

    def mouseMoveEvent(self, event):
        edges = self.edges(event.position())
        cursors = {
            Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor,
            Qt.TopEdge: Qt.SizeVerCursor, Qt.BottomEdge: Qt.SizeVerCursor,
        }
        if edges in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            self.setCursor(Qt.SizeFDiagCursor)
        elif edges in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            self.setCursor(Qt.SizeBDiagCursor)
        else:
            self.setCursor(cursors.get(edges, Qt.ArrowCursor))

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        edges = self.edges(event.position())
        if edges:
            self.windowHandle().startSystemResize(edges)
        elif event.position().y() < self.MARGIN + 90:
            self.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if event.position().y() < self.MARGIN + 90:
            self.toggle_maximized()

    # backdrop ────────────────────────────────────────────────────────────
    def backdrop(self, game):
        size = self.rect().adjusted(*([self.MARGIN, self.MARGIN, -self.MARGIN, -self.MARGIN]
                                      if not self.isMaximized() else [0, 0, 0, 0])).size()
        big = QSize(int(size.width()*1.08), int(size.height()*1.08))
        if game not in self.backdrops:
            custom = self.custom_image(game, 'background')
            image = blurred(custom, big) if custom is not None else blurred(self.art, big, THEMES[game]['hue'])
            self.backdrops[game] = QPixmap.fromImage(image)
        return self.backdrops[game]

    # custom art ──────────────────────────────────────────────────────────
    def custom_image(self, game, kind):
        """The user's own cover/background for a game, stored only in their data folder."""
        name = self.library.settings.get('custom_art', {}).get(game, {}).get(kind)
        if not name:
            return None
        image = QImage(str(self.library.root/'art'/name))
        return None if image.isNull() else image

    def set_art(self, game, kind, path):
        image = QImage(str(path))
        if image.isNull():
            self.report('That file is not an image SplitSync can read.')
            return False
        if image.width() > 2560:
            image = image.scaledToWidth(2560, Qt.SmoothTransformation)
        folder = self.library.root/'art'
        folder.mkdir(parents=True, exist_ok=True)
        name = f'{game}-{kind}.png'
        temp = folder/(name + '.pending.png')
        if not image.save(str(temp), 'PNG'):
            self.report('Could not save that image.')
            return False
        temp.replace(folder/name)
        art = self.library.settings.setdefault('custom_art', {}).setdefault(game, {})
        art[kind] = name
        self.library.save_settings()
        self.apply_custom_art()
        self.report(f'{GAMES[game]["title"]} {kind} updated.')
        return True

    def reset_art(self, game):
        for name in self.library.settings.get('custom_art', {}).pop(game, {}).values():
            (self.library.root/'art'/name).unlink(missing_ok=True)
        self.library.save_settings()
        self.apply_custom_art()
        self.report(f'{GAMES[game]["title"]} is back to the default art.')

    def apply_custom_art(self):
        self.backdrops.clear()
        self.prev_backdrop = None
        for key, card in self.cards.items():
            card.custom = self.custom_image(key, 'cover')
            card.cover = None
            card.update()
        self.update()

    def _drift(self):
        if self.library.settings.get('reduced_motion'):
            return
        self.drift += .033
        self.update(self.rect())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        margin = 0 if self.isMaximized() else self.MARGIN
        shell = QRectF(self.rect()).adjusted(margin, margin, -margin, -margin)
        radius = self.radius()
        if margin:
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))  # keeps edges clickable for resizing
            for i in range(margin):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, int(26*(1-i/margin)**2)))
                p.drawRoundedRect(shell.adjusted(-i, -i+3, i, i+3), radius+i, radius+i)
        clip = QPainterPath()
        clip.addRoundedRect(shell, radius, radius)
        p.setClipPath(clip)
        p.fillRect(shell, QColor('#0b0b15'))
        game = self.shown_game
        pix = self.backdrop(game)
        ox = (pix.width()-shell.width())/2 * (1 + .9*math.sin(self.drift*.11))
        oy = (pix.height()-shell.height())/2 * (1 + .9*math.cos(self.drift*.08))
        if self.prev_backdrop is not None and self.fade < 1:
            p.drawPixmap(QPointF(shell.left()-ox, shell.top()-oy), self.prev_backdrop)
            p.setOpacity(self.fade)
        p.drawPixmap(QPointF(shell.left()-ox, shell.top()-oy), pix)
        p.setOpacity(1)
        p.fillRect(shell, alpha('#08081a', 120))
        side = QLinearGradient(shell.topLeft(), shell.topRight())
        side.setColorAt(0, alpha('#05050d', 200))
        side.setColorAt(.5, alpha('#05050d', 70))
        side.setColorAt(1, alpha('#05050d', 30))
        p.fillRect(shell, side)
        low = QLinearGradient(shell.topLeft(), shell.bottomLeft())
        low.setColorAt(0, alpha('#05050d', 90))
        low.setColorAt(.25, alpha('#05050d', 0))
        low.setColorAt(.7, alpha('#05050d', 10))
        low.setColorAt(1, alpha('#05050d', 190))
        p.fillRect(shell, low)
        accent = QColor(THEMES[game]['accent'])
        glow = QRadialGradient(shell.left()+shell.width()*.22, shell.bottom()-shell.height()*.1, shell.width()*.55)
        glow.setColorAt(0, alpha(accent, 34))
        glow.setColorAt(1, alpha(accent, 0))
        p.fillRect(shell, glow)
        p.setClipping(False)
        p.setPen(QPen(alpha('#ffffff', 22), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(shell.adjusted(.5, .5, -.5, -.5), radius, radius)

    # theming ─────────────────────────────────────────────────────────────
    def game_key(self):
        return self.shown_game

    def stylesheet(self):
        theme = THEMES[self.shown_game]  # noqa: F811
        return f"""
        QWidget {{color:#eceaf8;}}
        QToolTip {{background:#16162a;color:#f1efff;border:1px solid #34345a;border-radius:6px;padding:5px 8px;}}
        QWidget#railGroup {{background:rgba(255,255,255,10);border:1px solid rgba(255,255,255,14);border-radius:25px;}}
        QLabel#heroTitle {{color:#ffffff;}}
        QLabel#pageTitle {{font-family:'Segoe UI Black','Arial Black','DejaVu Sans';font-weight:900;font-size:34px;color:#ffffff;}}
        QLabel#eyebrow {{color:{theme['accent']};}}
        QLabel#description {{color:#b3b0c8;font-size:14px;}}
        QLabel#meta {{color:#7f7c98;font-size:12px;}}
        QLabel#muted {{color:#8f8ca8;font-size:12px;}}
        QLabel#drawerTitle {{font-family:'Segoe UI Black','Arial Black','DejaVu Sans';font-weight:900;font-size:17px;color:#ffffff;}}
        QLabel#section {{color:#7f7c98;}}
        QLabel#rowTitle {{color:#f2f0ff;font-size:13px;font-weight:600;}}
        QLabel#rowSub {{color:#8f8ca8;font-size:11px;}}
        QLabel#value {{color:{theme['accent']};font-size:12px;font-weight:700;}}
        QWidget#drawerPage, QScrollArea, QScrollArea > QWidget > QWidget {{background:transparent;}}
        QWidget#updateCard {{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(32,31,54,250),stop:1 rgba(14,15,27,252));border:1px solid rgba(255,255,255,30);border-radius:18px;}}
        QWidget#card {{background:rgba(255,255,255,9);border:1px solid rgba(255,255,255,15);border-radius:14px;}}
        QWidget#card:hover {{background:rgba(255,255,255,13);}}
        QLineEdit {{background:rgba(0,0,0,70);border:1px solid rgba(255,255,255,26);border-radius:10px;padding:9px 12px;selection-background-color:{theme['deep']};}}
        QLineEdit:focus {{border:1px solid {theme['accent']};}}
        QPlainTextEdit {{background:rgba(0,0,0,70);border:1px solid rgba(255,255,255,20);border-radius:12px;padding:8px;font-family:'Cascadia Mono','Consolas','DejaVu Sans Mono';font-size:12px;color:#c9c6dc;}}
        QSlider::groove:horizontal {{background:rgba(255,255,255,30);height:4px;border-radius:2px;}}
        QSlider::sub-page:horizontal {{background:{theme['accent']};border-radius:2px;}}
        QSlider::handle:horizontal {{background:#ffffff;width:16px;height:16px;margin:-6px 0;border-radius:8px;}}
        QScrollBar:vertical {{background:transparent;width:8px;margin:2px;}}
        QScrollBar::handle:vertical {{background:rgba(255,255,255,40);border-radius:3px;min-height:30px;}}
        QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{height:0;background:none;}}
        """

    def apply_theme(self):
        ACTIVE[0] = self.shown_game
        theme = THEMES[self.shown_game]
        QApplication.instance().setStyleSheet(self.stylesheet())
        for widget in self.findChildren(QWidget):
            if isinstance(widget, (Button,)):
                widget.set_theme(theme['accent'], theme['ink'])
            elif isinstance(widget, (RailButton, Toggle, Segmented, Pill, Rail)):
                widget.accent = QColor(theme['accent'])
                widget.update()
        self.avatar.accent, self.avatar.deep = QColor(theme['accent']), QColor(theme['deep'])
        self.rail.accent = QColor(theme['accent'])
        self.rail.update()
        self.avatar.update()

    def fit_title(self):
        if not hasattr(self, 'title'):
            return
        available = max(300, self.content.width() - 120)
        size = 64
        text = SHORT[self.shown_game]
        while size > 34 and QFontMetricsF(font(size, display=True)).horizontalAdvance(text) > available:
            size -= 2
        self.title.setFont(font(size, display=True))

    # game switching ──────────────────────────────────────────────────────
    def apply_game(self, animate=True):
        game = self.controller.game
        self.pending_game = game
        if not animate:
            self.shown_game = game
            self._fill_hero()
            self.apply_theme()
            self.switcher.set_current(game, False)
            return
        self.prev_backdrop = self.backdrops.get(self.shown_game) or self.backdrop(self.shown_game)
        self.switcher.set_current(game)

        def swap():
            self.shown_game = game
            self._fill_hero()
            self.apply_theme()
            self.fade = 0.0
            tween(self, 0.0, 1.0, 700, self._set_fade, QEasingCurve.InOutSine)
            tween(self, 1.0, 0.0, 420, self._slide_hero, QEasingCurve.OutCubic)
            tween(self, 0.0, 1.0, 380, fx(self.hero_fx), QEasingCurve.OutCubic)

        tween(self, 0.0, -1.0, 150, self._slide_hero, QEasingCurve.InCubic)
        tween(self, 1.0, 0.0, 150, fx(self.hero_fx), QEasingCurve.InCubic, swap)

    def _set_fade(self, value):
        self.fade = value
        if value >= 1:
            self.prev_backdrop = None
        self.update()

    def _slide_hero(self, value):
        offset = int(28*value)
        self.hero_box.setContentsMargins(max(0, offset), 0, max(0, -offset), 0)

    def _fill_hero(self):
        game = self.shown_game
        self.title.setText(SHORT[game])
        self.fit_title()
        self.eyebrow.setText('●  NATIVE CO-OP  ·  2 PLAYERS  ·  ONLINE ROOMS')
        self.description.setText(DESCRIPTIONS[game])
        for key, card in self.cards.items():
            card.selected = key == game
            card.update()

    def select_game(self, key):
        if key in GAMES and key != self.controller.game:
            self.run('use', key)

    def cycle_game(self):
        keys = list(GAMES)
        self.select_game(keys[(keys.index(self.controller.game)+1) % len(keys)])

    def choose_from_library(self, key):
        self.select_game(key)
        QTimer.singleShot(160, lambda: self.show_page('home'))

    def show_page(self, name):
        self.drawer.close_drawer()
        if name == self.page:
            return
        self.page = name

        def swap():
            self.pages.setCurrentIndex(0 if name == 'home' else 1)
            tween(self, 0.0, 1.0, 320, fx(self.page_fx))
            if name == 'home':
                self._slide_hero(1.0)
                tween(self, 1.0, 0.0, 420, self._slide_hero)
        tween(self, 1.0, 0.0, 140, fx(self.page_fx), QEasingCurve.InCubic, swap)
        self.refresh()

    # controller bridge ───────────────────────────────────────────────────
    def _capture_rooms(self):
        original = self.controller.show_rooms

        def capture(result):
            self.rooms = [room for room in result.get('rooms', []) if room.get('compatible')] \
                if result.get('welcomed') else []
            self.rooms_game = self.controller.game
            self.refresh_lobby()
            self.quiet = True  # room lines go to Activity, not toasts
            try:
                return original(result)
            finally:
                self.quiet = False
        self.controller.show_rooms = capture

    def run(self, command, *args):
        before = len(self.entries)
        try:
            self.controller.execute(command, list(args))
            ok = True
        except NeedsPackages as needed:
            self.install_packages(needed.game, needed.packages, (command, list(args)))
            ok = False
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.report(str(error))
            ok = False
        self.refresh()
        return ok and len(self.entries) >= before

    def install_packages(self, game, packages, retry=None):
        """Download, unlock and install packages off the UI thread, then retry the launch."""
        if self.package_running:
            self.report('A download is already running.')
            return
        if self.controller.session:
            self.report('Close the game before installing downloads.')
            return
        self.package_running = True
        self.package_retry = retry
        self.report('Downloading ' + ', '.join(p['name'] for p in packages) + '…')

        def work():
            try:
                for package in packages:
                    marks = set()

                    def progress(done, total, name=package['name']):
                        step = done * 4 // max(total, 1)
                        if 0 < step < 4 and step not in marks:
                            marks.add(step)
                            self.reported.emit(f'{name}: {step * 25}%')
                    self.controller.expansions.install(game, package, progress, status=self.reported.emit)
                self.package_done.emit('retry' if retry else '', '')
            except (ExpansionError, OSError, ValueError) as error:
                self.package_done.emit('', str(error))
        threading.Thread(target=work, daemon=True).start()

    def finish_packages(self, retry, error):
        self.package_running = False
        if error:
            self.report(error)
        elif retry and self.package_retry:
            command, args = self.package_retry
            self.run(command, *args)
        if self.drawer.isVisible() and getattr(self.drawer, 'kind', None) == 'setup':
            self.open_setup()
        self.refresh()

    def remove_package(self, game, package_id):
        if self.controller.session:
            self.report('Close the game before removing downloads.')
            return
        try:
            self.controller.expansions.uninstall(game, package_id)
            self.report('Removed.')
        except (ExpansionError, OSError) as error:
            self.report(str(error))
        self.open_setup()

    def tick(self):
        try:
            self.controller.tick()
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.report(str(error))
        if not self.controller.account.signed_in and not self.signin.isVisible():
            self.signin.open('Your sign-in has ended. Sign in again to keep playing.'
                             if self.library.settings.get('last_account_email') else '')
        self.refresh_transfers()
        self.refresh()

    def sign_out(self):
        if self.controller.session:
            self.report('Close the game before signing out.')
            return
        self.controller.account.logout()
        self.drawer.close_drawer()
        self.report('Signed out.')
        self.signin.open()

    def report(self, text):
        self.entries = (self.entries + [f'{datetime.now():%H:%M}  {text}'])[-250:]
        if self.activity_box is not None:
            self.activity_box.appendPlainText(self.entries[-1])
        if not getattr(self, 'quiet', False):
            self.toast.show_text(text)

    def installed(self, game):
        try:
            current = self.library.current(game)
            return bool(current) and self.library.executable(game).is_file()
        except (OSError, TypeError, ValueError):
            return False

    def refresh(self):
        if self.controller.game != self.pending_game:
            self.apply_game()
        game = self.controller.game
        settings = self.library.settings
        session = self.controller.session
        ready = self.installed(game)
        title = GAMES[game]['title']
        if session:
            phase = session.last_status.get('phase', 'starting')
            self.status_pill.set_text(f'Playing {title}', phase.replace('-', ' ').capitalize(),
                                      phase in ('starting', 'waiting-team', 'reconnecting'))
        elif self.controller.update:
            self.status_pill.set_text('Checking for updates', 'Preview channel', True)
        elif self.controller.room_check:
            self.status_pill.set_text('Finding rooms', GAMES[game]['lobby'], True)
        elif self.controller.policy.required:
            self.status_pill.set_text('Update required', f'{self.controller.policy.latest} · games locked')
        elif self.controller.policy.update_available:
            self.status_pill.set_text('Launcher update', f'{self.controller.policy.latest} available · click to install')
        elif self.controller.staged:
            self.status_pill.set_text('Update ready', 'Installs when the game closes')
        elif ready:
            current = self.library.current(game)
            self.status_pill.set_text(f'{title} ready', f'Build {current.name}' if game == 'yoshi' else 'Local native build')
        else:
            self.status_pill.set_text('Setup needed', f'Add {title} in Game setup')
        if self.rooms is not None and self.rooms_game == game:
            count = len(self.rooms)
            self.rooms_pill.set_text('Open rooms', f'{count} compatible room{"s" if count != 1 else ""}')
        else:
            self.rooms_pill.set_text('Open rooms', 'Browse the lobby')
        device = settings.get('device', 'Xbox controller')
        self.avatar.set_subtitle(f'{device} · {settings.get("delay_frames", 8)}f delay')
        favorite = game in settings.get('favorites', [])
        self.favorite_button.icon_name = 'star-fill' if favorite else 'star'
        self.favorite_button.setToolTip('Remove from favorites' if favorite else 'Add to favorites')
        self.favorite_button.update()
        blocked = self.controller.policy.launch_block(game)
        self.play_button.setText('In game' if session else ('Locked' if blocked else 'Play'))
        self.play_button.setEnabled(session is None and not blocked)
        self.play_button.setToolTip(blocked or '')
        self.lobby_button.setEnabled(session is None)
        version = self.library.current(game).name if ready and game == 'yoshi' else ('Local build' if ready else 'Not installed')
        self.meta.setText(f'{version}   ·   Delay sync {settings.get("delay_frames", 8)}f   ·   {device}'
                          f'   ·   {PLAYTEST[game]}')
        self.save_button.setVisible(bool(session))
        self.exit_button.setVisible(bool(session))
        has_checkpoint = bool(settings.get('last_exit_checkpoint')) and game == 'yoshi'
        self.resume_button.setVisible(not session and has_checkpoint)
        for key, card in self.cards.items():
            state = (self.installed(key), key in settings.get('favorites', []))
            if (card.ready, card.favorite) != state:
                card.ready, card.favorite = state
                card.update()
        drawer = self.drawer.kind if self.drawer.isVisible() else None
        self.nav_home.set_active(self.page == 'home' and drawer is None)
        self.nav_library.set_active(self.page == 'library' and drawer is None)
        self.nav_settings.set_active(drawer == 'settings')
        self.nav_friends.set_active(drawer == 'lobby')
        self.nav_files.set_active(drawer == 'files')
        self.nav_activity.set_active(drawer == 'activity')
        self.status_pill.accent = QColor(THEMES[game]['accent'])

    # drawer pages ────────────────────────────────────────────────────────
    def page_layout(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(10)
        return page, layout

    def section(self, layout, text):
        layout.addSpacing(6)
        label = QLabel(text.upper())
        label.setObjectName('section')
        label.setFont(font(10, QFont.Bold, spacing=2))
        layout.addWidget(label)

    def row(self, title, subtitle='', trailing=None, icon=None, action=None):
        card = QWidget()
        card.setObjectName('card')
        card.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 11, 12, 11)
        layout.setSpacing(12)
        if icon:
            badge = QLabel()
            badge.setFixedSize(32, 32)
            pix = QPixmap(64, 64)
            pix.setDevicePixelRatio(2)
            pix.fill(Qt.transparent)
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(alpha(THEMES[self.shown_game]['accent'], 40))
            painter.drawEllipse(QRectF(0, 0, 32, 32))
            draw_icon(painter, icon, QRectF(8, 8, 16, 16), THEMES[self.shown_game]['accent'])
            painter.end()
            badge.setPixmap(pix)
            layout.addWidget(badge)
        text = QVBoxLayout()
        text.setSpacing(1)
        name = QLabel(title)
        name.setObjectName('rowTitle')
        text.addWidget(name)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName('rowSub')
            sub.setWordWrap(True)
            text.addWidget(sub)
        layout.addLayout(text, 1)
        if trailing is not None:
            layout.addWidget(trailing)
        if action:
            card.setCursor(Qt.PointingHandCursor)
            card.mouseReleaseEvent = lambda event: action()
            if trailing is None:
                chevron = QLabel('›')
                chevron.setStyleSheet('color:#8f8ca8;font-size:20px;')
                layout.addWidget(chevron)
        return card

    def open_lobby(self, tab='browse'):
        if tab not in ('browse', 'host', 'friends'):
            tab = 'browse'
        page, layout = self.page_layout()
        tabs = Segmented([('browse', 'BROWSE', None), ('host', 'HOST', None), ('friends', 'FRIENDS', None)], tab, 36)
        tabs.accent = QColor(THEMES[self.shown_game]['accent'])
        tabs.changed.connect(lambda key: (tabs.set_current(key), QTimer.singleShot(200, lambda: self.open_lobby(key))))
        layout.addWidget(tabs)
        layout.addSpacing(4)
        game = self.controller.game
        if tab == 'browse':
            head = QHBoxLayout()
            label = QLabel(f'Rooms for {GAMES[game]["title"]}')
            label.setObjectName('rowTitle')
            head.addWidget(label, 1)
            self.refresh_rooms_button = Button('Refresh', 'refresh', 'chip', 30, lambda: self.run('rooms'))
            head.addWidget(self.refresh_rooms_button)
            layout.addLayout(head)
            self.room_list = QVBoxLayout()
            self.room_list.setSpacing(8)
            layout.addLayout(self.room_list)
            self.section(layout, 'Join by name')
            join = QHBoxLayout()
            name = QLineEdit()
            name.setPlaceholderText('Room name')
            name.setMaxLength(20)
            join.addWidget(name, 1)
            go = Button('Join', 'next', 'accent', 38, lambda: self.join_room(name.text()))
            name.returnPressed.connect(go.click)
            join.addWidget(go)
            layout.addLayout(join)
            note = QLabel('Online play is experimental. Both players need the same game build; start with Delay sync.')
            note.setObjectName('muted')
            note.setWordWrap(True)
            layout.addWidget(note)
            self.drawer.show_page('lobby', 'Lobby', page)
            self.refresh_lobby()
            if self.rooms is None or self.rooms_game != game:
                if not self.controller.room_check:
                    try:
                        self.controller.rooms()
                    except (ValueError, OSError, RuntimeError) as error:
                        self.report(str(error))
        elif tab == 'host':
            label = QLabel('Open a room on this PC. Your friend joins it by name.')
            label.setObjectName('muted')
            label.setWordWrap(True)
            layout.addWidget(label)
            self.section(layout, 'Room name')
            name = QLineEdit(f'{getpass.getuser()}s island'[:20] if game == 'yoshi' else f'{getpass.getuser()}s world'[:20])
            name.setMaxLength(20)
            layout.addWidget(name)
            hint = QLabel('Up to 20 characters. Pick something distinct; rooms are public.')
            hint.setObjectName('rowSub')
            layout.addWidget(hint)
            self.section(layout, 'Session')
            layout.addWidget(self.row('Network mode', 'Delay sync, negotiated by the native lobby',
                                      self.value_label(f'{self.library.settings.get("delay_frames", 8)} frames'), 'bolt'))
            layout.addWidget(self.row('Your input', self.library.settings.get('device', 'Xbox controller'), None, 'pad',
                                      self.open_settings))
            layout.addSpacing(8)
            host = Button('Host room', 'play', 'accent', 44, lambda: self.host_room(name.text()))
            name.returnPressed.connect(host.click)
            layout.addWidget(host)
            self.drawer.show_page('lobby', 'Lobby', page)
        else:
            friends = self.library.settings.get('friend_rooms', {})
            emails = self.library.settings.get('friend_accounts', {})
            if not friends:
                empty = QLabel('No saved friends yet. Add a friend and the room they usually host. '
                               'Add their SplitSync email to send them files.')
                empty.setObjectName('muted')
                empty.setWordWrap(True)
                layout.addWidget(empty)
            for friend, room in friends.items():
                trailing = QWidget()
                buttons = QHBoxLayout(trailing)
                buttons.setContentsMargins(0, 0, 0, 0)
                buttons.setSpacing(4)
                buttons.addWidget(Button('Join', None, 'accent', 30, lambda friend=friend: self.friend_join(friend)))
                send = Button(icon='send', kind='glass', height=30, action=lambda friend=friend: self.pick_file_for(friend))
                send.setToolTip(f'Send {friend} a file')
                buttons.addWidget(send)
                buttons.addWidget(Button(icon='close', kind='ghost', height=30,
                                         action=lambda friend=friend: (self.run('friend-remove', friend),
                                                                       self.open_lobby('friends'))))
                who = f'  ·  {emails[friend]}' if friend in emails else '  ·  no email (needed for files)'
                layout.addWidget(self.row(friend, f'Room · {room}{who}', trailing, 'user'))
            self.section(layout, 'Add a friend')
            who = QLineEdit()
            who.setPlaceholderText('Name')
            who.setMaxLength(40)
            where = QLineEdit()
            where.setPlaceholderText('Their room name')
            where.setMaxLength(20)
            mail = QLineEdit()
            mail.setPlaceholderText('Their SplitSync email (optional, to send files)')
            mail.setMaxLength(254)
            layout.addWidget(who)
            layout.addWidget(where)
            layout.addWidget(mail)
            add = Button('Save friend', 'plus', 'glass', 40,
                         lambda: self.run('friend-add', who.text(), where.text(), mail.text())
                         and self.open_lobby('friends'))
            layout.addWidget(add)
            self.drawer.show_page('lobby', 'Lobby', page)
        layout.addStretch()
        self.refresh()

    def refresh_lobby(self):
        if self.drawer.kind != 'lobby' or not hasattr(self, 'room_list'):
            return
        try:
            while self.room_list.count():
                item = self.room_list.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
        except RuntimeError:  # the browse page was replaced
            return
        if self.controller.room_check:
            message = 'Looking for rooms…'
        elif self.rooms is None or self.rooms_game != self.controller.game:
            message = 'Refresh to look for open rooms.'
        elif not self.rooms:
            message = 'No compatible rooms right now. Host one, or check both players use the same build.'
        else:
            message = None
        if message:
            empty = QLabel(message)
            empty.setObjectName('muted')
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(70)
            self.room_list.addWidget(empty)
            return
        for room in self.rooms:
            players = f"{room.get('players', '?')}/{room.get('capacity', '?')} players"
            join = Button('Join', None, 'accent', 30, lambda name=room.get('name', ''): self.join_room(name))
            full = room.get('players') is not None and room.get('players') >= room.get('capacity', 99)
            join.setEnabled(not full)
            self.room_list.addWidget(self.row(room.get('name', '?'), players + ('  ·  full' if full else ''), join, 'globe'))

    def join_room(self, name):
        if name.strip() and self.run('join', name.strip()):
            self.drawer.close_drawer()

    def host_room(self, name):
        if name.strip() and self.run('host', name.strip()):
            self.drawer.close_drawer()

    def friend_join(self, friend):
        if self.run('friend-join', friend):
            self.drawer.close_drawer()

    # file manager ────────────────────────────────────────────────────────
    def file_job(self, work, after=None):
        """Run a slow file action (copy, upload, download) off the UI thread."""
        if self.file_busy:
            self.report('A file transfer is already running.')
            return
        self.file_busy = True
        self.file_after = after

        def run():
            try:
                self.file_done.emit(work() or '', '')
            except (FileError, AccountError, OSError) as error:
                self.file_done.emit('', str(error))
        threading.Thread(target=run, daemon=True).start()
        if self.drawer.isVisible() and self.drawer.kind == 'files':
            self.open_files(self.file_tab)

    def finish_file_job(self, message, error):
        self.file_busy = False
        self.report(error or message)
        after, self.file_after = self.file_after, None
        if after:
            after()
        elif self.drawer.isVisible() and self.drawer.kind == 'files':
            self.open_files(self.file_tab)

    def open_files(self, tab=None):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        tab = tab if tab in ('mine', 'transfers') else self.file_tab
        self.file_tab = tab
        shelf, transfers = self.controller.shelf, self.controller.transfers
        page, layout = self.page_layout()
        incoming, outgoing = transfers.incoming(), transfers.outgoing()
        waiting = sum(1 for item in incoming if item['status'] == 'offered')
        tabs = Segmented([('mine', 'MY FILES', None),
                          ('transfers', f'TRANSFERS ({waiting} NEW)' if waiting else 'TRANSFERS', None)], tab, 36)
        tabs.accent = QColor(THEMES[self.shown_game]['accent'])
        tabs.changed.connect(lambda key: (tabs.set_current(key), QTimer.singleShot(200, lambda: self.open_files(key))))
        layout.addWidget(tabs)
        if self.file_busy:
            busy = QLabel('Working on a file…')
            busy.setObjectName('muted')
            layout.addWidget(busy)
        if tab == 'mine':
            note = QLabel('Add any file from this PC. SplitSync keeps its own copy; your original stays where it is. '
                          'Send files straight to friends from here or from Lobby → Friends.')
            note.setObjectName('muted')
            note.setWordWrap(True)
            layout.addWidget(note)
            actions = QHBoxLayout()
            add = Button('Add files', 'plus', 'accent', 38, self.add_files)
            add.setEnabled(not self.file_busy)
            actions.addWidget(add)
            actions.addWidget(Button('Open folder', 'folder', 'glass', 38, lambda: (
                shelf.store.mkdir(parents=True, exist_ok=True),
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(shelf.store))))))
            layout.addLayout(actions)
            entries = shelf.entries()
            self.section(layout, f'{len(entries)} file{"s" if len(entries) != 1 else ""}')
            if not entries:
                empty = QLabel('No files yet.')
                empty.setObjectName('muted')
                layout.addWidget(empty)
            for entry in entries:
                trailing = QWidget()
                buttons = QHBoxLayout(trailing)
                buttons.setContentsMargins(0, 0, 0, 0)
                buttons.setSpacing(4)
                for icon, tip, action in (('send', 'Send to a friend', lambda e=entry: self.open_send(e['id'])),
                                          ('save', 'Save a copy to…', lambda e=entry: self.export_file(e)),
                                          ('pencil', 'Rename', lambda e=entry: self.rename_file(e)),
                                          ('close', 'Remove from the file manager', lambda e=entry: self.remove_file(e))):
                    button = Button(icon=icon, kind='ghost', height=30, action=action)
                    button.setToolTip(tip)
                    button.setEnabled(not self.file_busy or icon in ('save', 'pencil'))
                    buttons.addWidget(button)
                origin = f"from {entry['from']}" if entry.get('from') else 'added'
                added = datetime.fromtimestamp(entry.get('added', 0)).strftime('%b %d')
                layout.addWidget(self.row(entry['name'], f"{describe_size(entry['size'])} · {origin} {added}",
                                          trailing, 'file'))
        else:
            note = QLabel('Files go straight between your PCs; no ports to open. Nothing downloads until you accept '
                          'it, and an interrupted transfer carries on when both launchers are open again. '
                          'SplitSync never opens or runs received files.')
            note.setObjectName('muted')
            note.setWordWrap(True)
            layout.addWidget(note)
            if transfers.unavailable:
                warn = QLabel("Sending files to friends isn't live on the SplitSync service yet.")
                warn.setObjectName('muted')
                warn.setWordWrap(True)
                layout.addWidget(warn)
            self.section(layout, 'From friends')
            if not incoming:
                empty = QLabel('Nothing yet.')
                empty.setObjectName('muted')
                layout.addWidget(empty)
            for item in incoming:
                layout.addWidget(self.transfer_row(item, incoming=True))
            self.section(layout, 'Sent by you')
            if not outgoing:
                empty = QLabel('Nothing yet.')
                empty.setObjectName('muted')
                layout.addWidget(empty)
            for item in outgoing:
                layout.addWidget(self.transfer_row(item, incoming=False))
        layout.addStretch()
        self.files_signature = self.transfer_signature()
        self.drawer.show_page('files', 'Files', page)
        self.refresh()

    STATUS = {'offered': 'Waiting for you', 'accepted': 'Downloading', 'sending': 'Sending', 'preparing': 'Preparing',
              'done': 'Done', 'declined': 'Declined', 'cancelled': 'Cancelled', 'expired': 'Expired',
              'failed': 'Not sent'}

    def transfer_row(self, item, incoming):
        transfers = self.controller.transfers
        who = transfers.friend_name(item['from'] if incoming else item['to'])
        trailing = QWidget()
        buttons = QHBoxLayout(trailing)
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(4)
        status = item['status']
        if incoming and status == 'offered':
            buttons.addWidget(Button('Accept', None, 'accent', 30, lambda i=item: self.accept_transfer(i)))
        active = status in (('offered', 'accepted') if incoming else ('preparing', 'offered', 'accepted', 'sending'))
        close = Button(icon='close', kind='ghost', height=30, action=lambda i=item: self.stop_transfer(i, incoming))
        close.setToolTip(('Decline' if status == 'offered' else 'Stop and delete the partial file') if incoming and active
                         else 'Stop sending' if active else 'Remove from this list')
        buttons.addWidget(close)
        label = 'Offered' if status == 'offered' and not incoming else self.STATUS.get(status, status)
        if status in ('accepted', 'sending') and item['size']:
            label += f" {item.get('done', 0) * 100 // item['size']}%"
        extra = f" · {item['note']}" if item.get('note') and status not in ('done',) else ''
        warn = ' · a program: only open it if you trust the sender' if incoming and is_program(item['name']) else ''
        direction = f'from {who}' if incoming else f'to {who}'
        return self.row(item['name'], f"{describe_size(item['size'])} {direction} · {label}{extra}{warn}",
                        trailing, 'inbox' if incoming else 'send')

    def transfer_signature(self):
        transfers = self.controller.transfers
        return repr([(i['id'], i['status'], i.get('done', 0) * 50 // max(i['size'], 1), i.get('note'))
                     for i in transfers.incoming() + transfers.outgoing()]) + repr(transfers.unavailable)

    def refresh_transfers(self):
        """Redraw the Transfers tab when something changed (called from tick)."""
        if not (self.drawer.isVisible() and self.drawer.kind == 'files' and self.file_tab == 'transfers'):
            return
        if time.monotonic() - getattr(self, 'files_drawn', 0) < 1.0:
            return
        self.files_drawn = time.monotonic()
        if self.transfer_signature() != getattr(self, 'files_signature', None):
            scroll = self.drawer.scroll.verticalScrollBar().value()
            self.open_files('transfers')
            QTimer.singleShot(0, lambda: self.drawer.scroll.verticalScrollBar().setValue(scroll))

    def accept_transfer(self, item):
        if is_program(item['name']):
            answer = QMessageBox.question(self, 'Accept a program', f'{item["name"]} is a program or script. '
                                          'Only accept it if you trust the sender. Accept it?')
            if answer != QMessageBox.Yes:
                return
        self.run('file-accept', item['id'])
        self.open_files('transfers')

    def stop_transfer(self, item, incoming):
        status = item['status']
        if incoming and status in ('offered', 'accepted'):
            question = ('Decline {name}?' if status == 'offered'
                        else 'Stop downloading {name}? The part already downloaded is deleted.').format(name=item['name'])
            if QMessageBox.question(self, 'Files', question) == QMessageBox.Yes:
                self.run('file-decline', item['id'])
        elif not incoming and status in ('preparing', 'offered', 'accepted', 'sending'):
            if QMessageBox.question(self, 'Files', f'Stop sending {item["name"]}?') == QMessageBox.Yes:
                self.run('file-cancel', item['id'])
        else:
            self.run('file-clear', item['id'])
        self.open_files('transfers')

    def add_files(self):
        paths = QFileDialog.getOpenFileNames(self, 'Add files to SplitSync', str(Path.home()), 'Any file (*)')[0]
        if not paths:
            return

        def work():
            names = [self.controller.shelf.add(path)['name'] for path in paths]
            return f'Added {names[0]}.' if len(names) == 1 else f'Added {len(names)} files.'
        self.file_job(work)

    def export_file(self, entry):
        from files import default_export_folder
        folder = QFileDialog.getExistingDirectory(self, f'Save a copy of {entry["name"]}', str(default_export_folder()))
        if folder:
            self.file_job(lambda: f'Saved a copy to {self.controller.shelf.export(entry["id"], folder)}')

    def rename_file(self, entry):
        name, ok = QInputDialog.getText(self, 'Rename file', 'New name', QLineEdit.Normal, entry['name'])
        if ok and name.strip() and self.run('file-rename', entry['id'], name.strip()):
            self.open_files('mine')

    def remove_file(self, entry):
        answer = QMessageBox.question(self, 'Remove file', f'Remove {entry["name"]} from the SplitSync file manager? '
                                      'Copies you saved elsewhere are kept.')
        if answer == QMessageBox.Yes and self.run('file-remove', entry['id']):
            self.open_files('mine')

    def open_send(self, entry_id, friend=None):
        """Choose who gets a file: a lobby friend with an email, or any SplitSync email."""
        try:
            entry = self.controller.shelf.get(entry_id)
        except FileError as error:
            self.report(str(error))
            return
        settings = self.library.settings
        emails = settings.get('friend_accounts', {})
        page, layout = self.page_layout()
        layout.addWidget(self.row(entry['name'], describe_size(entry['size']), None, 'file'))
        self.section(layout, 'Friends in your lobby')
        friends = [name for name in settings.get('friend_rooms', {}) if name in emails]
        if not friends:
            empty = QLabel('No friends with a SplitSync email yet. Add one in Lobby → Friends, or type an email below.')
            empty.setObjectName('muted')
            empty.setWordWrap(True)
            layout.addWidget(empty)
        for name in friends:
            button = Button('Send', 'send', 'accent', 30, lambda name=name: self.send_file(entry, name))
            button.setEnabled(not self.file_busy)
            layout.addWidget(self.row(name, emails[name], button, 'user'))
        self.section(layout, 'Or send to an email')
        mail = QLineEdit()
        mail.setPlaceholderText('friend@example.com')
        mail.setMaxLength(254)
        layout.addWidget(mail)
        go = Button('Send', 'send', 'glass', 40, lambda: self.send_file(entry, mail.text().strip()))
        mail.returnPressed.connect(go.click)
        layout.addWidget(go)
        note = QLabel('Sent directly to their PC, no ports to open. They accept it first, and it carries on after '
                      'interruptions while both launchers are open. Offers expire after 7 days. Game ROMs '
                      'cannot be sent.')
        note.setObjectName('muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        back = (lambda: self.open_lobby('friends')) if friend else (lambda: self.open_files('mine'))
        self.drawer.show_page('files', 'Send a file', page, back=back)

    def send_file(self, entry, who, after=None):
        if not who:
            return
        transfers = self.controller.transfers
        try:
            transfers.recipient(who)
        except FileError as error:
            self.report(str(error))
            return

        def work():
            sent = transfers.send(entry['id'], who)     # checks the file, so off the UI thread
            return f"Offering {sent['name']} to {transfers.friend_name(sent['to'])}. It sends once they accept."
        self.file_job(work, after or (lambda: self.open_files('transfers')))

    def pick_file_for(self, friend):
        """Lobby → Friends → Send: make sure we know their account, then choose a file."""
        emails = self.library.settings.get('friend_accounts', {})
        if friend not in emails:
            email, ok = QInputDialog.getText(self, f'Send {friend} a file',
                                             f'{friend}\'s SplitSync account email', QLineEdit.Normal, '')
            if not ok or not email.strip():
                return
            if not self.run('friend-email', friend, email.strip()):
                return
        entries = self.controller.shelf.entries()
        page, layout = self.page_layout()
        add = Button('Add a file from this PC', 'plus', 'accent', 40, lambda: self.add_and_send(friend))
        add.setEnabled(not self.file_busy)
        layout.addWidget(add)
        self.section(layout, 'From your files')
        if not entries:
            empty = QLabel('Your file manager is empty.')
            empty.setObjectName('muted')
            layout.addWidget(empty)
        for entry in entries:
            button = Button('Send', 'send', 'glass', 30, lambda e=entry: self.send_file(e, friend))
            button.setEnabled(not self.file_busy)
            layout.addWidget(self.row(entry['name'], describe_size(entry['size']), button, 'file'))
        layout.addStretch()
        self.drawer.show_page('lobby', f'Send to {friend}', page, back=lambda: self.open_lobby('friends'))

    def add_and_send(self, friend):
        path = QFileDialog.getOpenFileName(self, f'Send {friend} a file', str(Path.home()), 'Any file (*)')[0]
        if not path:
            return
        transfers = self.controller.transfers

        def work():
            entry = self.controller.shelf.add(path)
            sent = transfers.send(entry['id'], friend)
            return f"Offering {sent['name']} to {friend}. It sends once they accept."
        self.file_job(work, lambda: self.open_files('transfers'))

    def send_keys(self):
        repo = self.library.settings.get('mods_repo')
        if not repo:
            self.report('Encrypt a package first so SplitSync knows your package folder.')
            return
        sent, pending, message = upload_keys(repo, self.controller.account)
        self.report(f'{len(sent)} key(s) sent.' + (f' {len(pending)} waiting: {message}' if pending else ''))

    def open_packer(self, values=None):
        """Owner only: encrypt a file into a local copy of the package repository."""
        values = values or {}
        settings = self.library.settings
        page, layout = self.page_layout()
        fields = {}

        def field(key, title, hint, default=''):
            box = QLineEdit(values.get(key, default))
            box.setPlaceholderText(hint)
            label = QLabel(title)
            label.setObjectName('rowSub')
            layout.addWidget(label)
            layout.addWidget(box)
            fields[key] = box
        current = lambda: {**values, **{k: v.text() for k, v in fields.items()},
                           'game': game.current, 'install_root': root.current, **flags}

        def choose(key, folder):
            value = (QFileDialog.getExistingDirectory(self, 'Choose the package repository folder') if folder
                     else QFileDialog.getOpenFileName(self, 'Choose the mod file or zip')[0])
            if value:
                self.open_packer({**current(), key: value})
        self.section(layout, 'Files')
        layout.addWidget(self.row('Mod file or zip', values.get('source') or 'Not chosen', None, 'folder',
                                  lambda: choose('source', False)))
        layout.addWidget(self.row('Package repository', values.get('repo') or settings.get('mods_repo') or 'Not chosen',
                                  None, 'folder', lambda: choose('repo', True)))
        self.section(layout, 'Package')
        game = Segmented([('yoshi', 'YOSHI', None), ('mario', 'MARIO', None)],
                         values.get('game', self.controller.game), 34)
        layout.addWidget(game)
        field('package_id', 'Package id', 'lowercase-with-hyphens, e.g. hd-sprites')
        field('version', 'Version', '1.0.0', '1.0.0')
        field('name', 'Name players see', 'HD sprites')
        field('description', 'What it does', 'One line for the Downloads list')
        source = values.get('source', '')
        is_zip = source.lower().endswith('.zip')
        field('target', 'Unpack into (blank = install root)' if is_zip else 'Path inside the install root',
              'mods/hd-sprites' if is_zip else 'mods/hd-sprites.dat')
        self.section(layout, 'Install')
        root = Segmented([('expansions', 'SPLITSYNC DOWNLOADS FOLDER', None), ('game', 'GAME FILES', None)],
                         values.get('install_root', 'expansions'), 34)
        layout.addWidget(root)
        flags = {key: values.get(key, default) for key, default in
                 (('required', False), ('owner_only', True), ('strip_root', True), ('keep', False))}

        def flag(key, title, sub):
            layout.addWidget(self.row(title, sub, Toggle(flags[key], lambda on: flags.__setitem__(key, on))))
        flag('required', 'Required download', 'Players must have it before the game starts')
        flag('owner_only', 'Only visible to me', 'Test it yourself before friends see it')
        if is_zip:
            flag('strip_root', 'Drop the zip’s top folder', 'When everything sits inside one folder')
            flag('keep', 'Keep players’ existing files', 'Off: replace them (the originals are backed up)')

        def encrypt():
            data = current()
            repo = data.get('repo') or settings.get('mods_repo')
            if not data.get('source') or not repo:
                self.report('Choose the mod file and the package repository folder.')
                return
            base = None
            if source.lower().endswith('.bps'):
                import mario_setup
                base = GAMES['yoshi']['rom_hash'] if game.current == 'yoshi' else mario_setup.CLEAN_ROM_SHA256
            try:
                entry, _ = pack(repo, data['source'], GAME_IDS[game.current], data['package_id'].strip(),
                                data['version'].strip(), target=data['target'].strip(),
                                install_root=root.current, name=data['name'].strip() or None,
                                description=data['description'].strip(), required=flags['required'],
                                audience='owner' if flags['owner_only'] else 'everyone',
                                strip_root=flags['strip_root'], overwrite='keep' if flags['keep'] else 'replace',
                                base_sha256=base)
            except (ExpansionError, ValueError, OSError) as error:
                self.report(str(error))
                return
            self.controller.setting('mods_repo', repo)
            sent, pending, message = upload_keys(repo, self.controller.account)
            self.report(f"Encrypted {entry['name']} {entry['version']}. Commit catalog.json and objects/ in the "
                        'package repository.' + (' Key sent to SplitSync.' if not pending else f' {message}'))
            self.open_packer()
        layout.addSpacing(6)
        layout.addWidget(Button('Encrypt', 'key', 'accent', 44, encrypt))
        note = QLabel('Keys stay on this computer in keys.local.json (never committed) and are sent to '
                      'SplitSync, which gives them only to signed-in players. Never pack ROMs or saves.')
        note.setObjectName('rowSub')
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        self.drawer.show_page('settings', 'Encrypt a mod', page, back=self.open_settings)

    def show_whats_new(self, notes=None):
        """Once after an update: the patch notes since the version the player last ran."""
        if notes is None:
            if self.signin.isVisible() or self.updater.isVisible():
                return                      # shown again after sign-in
            from updater import take_whats_new
            notes = take_whats_new(self.library, self.controller.policy)
            if not notes:
                return
        page, layout = self.page_layout()
        intro = QLabel(f'SplitSync updated to {APP_VERSION}. Here is what changed.')
        intro.setObjectName('description')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        for version, summary in notes[:8]:
            self.section(layout, version)
            text = QLabel(summary)
            text.setObjectName('rowSub')
            text.setWordWrap(True)
            card = QWidget()
            card.setObjectName('card')
            card.setAttribute(Qt.WA_StyledBackground, True)
            box = QVBoxLayout(card)
            box.setContentsMargins(14, 12, 14, 12)
            box.addWidget(text)
            layout.addWidget(card)
        layout.addSpacing(6)
        layout.addWidget(Button('Got it', None, 'accent', 42, self.drawer.close_drawer))
        layout.addStretch()
        self.drawer.show_page('news', "What's new", page)

    def value_label(self, text):
        label = QLabel(text)
        label.setObjectName('value')
        return label

    def open_settings(self):
        settings = self.library.settings
        page, layout = self.page_layout()
        account = self.controller.account
        self.section(layout, 'Account')
        sign_out = Button('Sign out', None, 'chip', 30, self.sign_out)
        layout.addWidget(self.row(account.email or 'Not signed in', account.describe().split('; ', 1)[-1].capitalize(),
                                  sign_out, 'user'))
        layout.addWidget(self.row('SplitSync website', 'Account, downloads and project status', None, 'cloud',
                                  lambda: webbrowser.open(SITE)))
        layout.addWidget(self.row('Download or delete your account', 'On the SplitSync site. Game saves on this '
                                  'computer are never deleted.', None, 'user', lambda: webbrowser.open(SIGNUP_URL)))
        layout.addWidget(self.row('Privacy', 'What the SplitSync account stores', None, 'list',
                                  lambda: webbrowser.open(PRIVACY_URL)))
        layout.addWidget(self.row('Save logs for a bug report', 'A zip of recent logs with personal details '
                                  'blanked out. Nothing is uploaded.', None, 'save', self.save_logs))
        if is_owner(account):
            self.section(layout, 'Package owner')
            layout.addWidget(self.row('Encrypt a mod', 'Pack a file or zip into the package repository', None, 'key',
                                      self.open_packer))
            layout.addWidget(self.row('Send saved keys', 'Give SplitSync any package keys it does not have yet',
                                      None, 'cloud', self.send_keys))
        self.section(layout, 'Online')
        delay_card = QWidget()
        delay_card.setObjectName('card')
        delay_card.setAttribute(Qt.WA_StyledBackground, True)
        box = QVBoxLayout(delay_card)
        box.setContentsMargins(14, 12, 14, 12)
        head = QHBoxLayout()
        title = QLabel('Preferred online delay')
        title.setObjectName('rowTitle')
        head.addWidget(title, 1)
        value = self.value_label(f'{settings.get("delay_frames", 8)} frames')
        head.addWidget(value)
        box.addLayout(head)
        slider = QSlider(Qt.Horizontal)
        slider.setRange(2, 16)
        slider.setValue(settings.get('delay_frames', 8))
        slider.valueChanged.connect(lambda v: value.setText(f'{v} frames'))
        slider.sliderReleased.connect(lambda: self.run('delay', str(slider.value())))
        slider.valueChanged.connect(lambda v: None if slider.isSliderDown() else self.run('delay', str(v)))
        box.addWidget(slider)
        hint = QLabel('8 is recommended. The native lobby may negotiate a different delay.')
        hint.setObjectName('rowSub')
        hint.setWordWrap(True)
        box.addWidget(hint)
        layout.addWidget(delay_card)

        self.section(layout, 'Input')
        device = Segmented([('xbox', 'XBOX CONTROLLER', None), ('keyboard', 'KEYBOARD', None)],
                           'keyboard' if settings.get('device') == 'Keyboard' else 'xbox', 34)
        device.accent = QColor(THEMES[self.shown_game]['accent'])
        device.changed.connect(lambda key: (device.set_current(key), self.run('device', key)))
        layout.addWidget(device)
        layout.addWidget(self.row('Keyboard mapping', 'Remap Yoshi actions for this PC', None, 'key', self.open_bindings))

        self.section(layout, 'Audio · Yoshi')
        volume_card = QWidget()
        volume_card.setObjectName('card')
        volume_card.setAttribute(Qt.WA_StyledBackground, True)
        vbox = QVBoxLayout(volume_card)
        vbox.setContentsMargins(14, 12, 14, 12)
        vhead = QHBoxLayout()
        vtitle = QLabel('Game volume')
        vtitle.setObjectName('rowTitle')
        vhead.addWidget(vtitle, 1)
        vvalue = self.value_label(f'{settings.get("game_volume", 100)}%')
        vhead.addWidget(vvalue)
        vbox.addLayout(vhead)
        volume = QSlider(Qt.Horizontal)
        volume.setRange(0, 100)
        volume.setValue(settings.get('game_volume', 100))
        volume.valueChanged.connect(lambda v: vvalue.setText(f'{v}%'))
        volume.sliderReleased.connect(lambda: self.run('volume', str(volume.value())))
        volume.valueChanged.connect(lambda v: None if volume.isSliderDown() else self.run('volume', str(v)))
        vbox.addWidget(volume)
        layout.addWidget(volume_card)
        layout.addWidget(self.row('Mute Yoshi', '', Toggle(settings.get('game_muted', False),
                                  lambda on: self.run('mute' if on else 'unmute'))))

        self.section(layout, 'Display & updates')
        for title, sub, command, key, default in [
            ('Reduce motion', 'Calmer startup and a still background', 'motion', 'reduced_motion', False),
            ('FPS display', 'Yoshi only', 'fps', 'show_fps', False),
            ('Check for game updates', 'Every minute on the preview channel', 'auto-update', 'auto_updates', True),
            ('Coordinate live updates', 'Hand off compatible matches through a checkpoint', 'live-update', 'live_updates', True),
        ]:
            toggle = Toggle(settings.get(key, default), lambda on, command=command: self.run(command, 'on' if on else 'off'))
            layout.addWidget(self.row(title, sub, toggle))
        layout.addStretch()
        about = QLabel(f'SplitSync launcher {APP_VERSION}  ·  by LemonSPY')
        about.setObjectName('rowSub')
        about.setAlignment(Qt.AlignCenter)
        layout.addSpacing(10)
        layout.addWidget(about)
        self.drawer.show_page('settings', 'Settings', page)
        self.refresh()

    def open_bindings(self):
        from controls import ACTIONS, DEFAULTS
        from update_core import atomic_json, read_json
        path = self.library.game_root('yoshi')/'userdata'/'controls.json'
        bindings = {**DEFAULTS, **read_json(path, {}).get('bindings', {})}
        page, layout = self.page_layout()
        hint = QLabel('Click a key, then press the replacement. Esc cancels. Applies on next launch.')
        hint.setObjectName('muted')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        for action, title in ACTIONS:
            capture = KeyCapture(bindings[action])

            def chosen(name, action=action, capture=capture):
                if self.run('bind', action, name):
                    capture.value = name
                    capture.update()
            capture.captured.connect(chosen)
            layout.addWidget(self.row(title, '', capture))

        def reset():
            data = read_json(path, {})
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(path, {**data, 'bindings': dict(DEFAULTS)})
            self.report('Keyboard mapping reset to defaults.')
            self.open_bindings()
        layout.addSpacing(6)
        layout.addWidget(Button('Reset defaults', 'refresh', 'glass', 40, reset))
        layout.addStretch()
        self.drawer.show_page('settings', 'Keyboard', page, back=self.open_settings)

    def open_setup(self):
        page, layout = self.page_layout()
        game = self.controller.game
        ready = self.installed(game)
        state = QLabel(('Installed · ' + (self.library.current(game).name if game == 'yoshi' else 'local build'))
                       if ready else 'Not set up yet')
        state.setObjectName('value' if ready else 'muted')
        layout.addWidget(self.row(GAMES[game]['title'], 'Selected game', state, 'disc'))

        def pick(command, title, folder=False):
            value = (QFileDialog.getExistingDirectory(self, title) if folder
                     else QFileDialog.getOpenFileName(self, title)[0])
            if value and self.run(command, value):
                self.open_setup()
        self.section(layout, 'Install')
        layout.addWidget(self.row('Choose native game build', 'Point at the selected game’s co-op executable',
                                  None, 'folder', lambda: pick('game-path', 'Choose the selected game’s native executable')))
        if game == 'mario':
            if ready:
                import mario_setup
                folder = self.library.executable('mario').parent
                ok, problems = mario_setup.check(self.library.executable('mario'))
                status = QLabel('Two-player ready' if ok else 'Needs setup')
                status.setObjectName('value' if ok else 'muted')
                layout.addWidget(self.row('Co-op check', 'Ready to play online together' if ok else problems[0],
                                          status, 'pad'))
                if mario_setup.has_coop_mod(folder):
                    layout.addWidget(self.row('Two-player mode', 'The build’s native co-op mod (both players need it on)',
                                              Toggle(mario_setup.coop_enabled(folder),
                                                     lambda on: (self.run('mario-coop', 'on' if on else 'off'),
                                                                 self.open_setup())), 'users'))
                layout.addWidget(self.row('Add Super Mario World ROM', 'Your own clean USA ROM, verified locally',
                                          None, 'disc', lambda: pick('mario-rom', 'Choose your Super Mario World (USA) ROM')))
            else:
                layout.addWidget(self.row('How to set up Mario', 'Get the same co-op build as your friend, then '
                                          'choose its SuperMarioWorldSNESRecomp file above and add your own ROM.',
                                          None, 'list'))
        else:
            layout.addWidget(self.row('Add Yoshi ROM', 'Your own USA 1.0 ROM, verified locally', None, 'disc',
                                      lambda: pick('rom', 'Choose your USA 1.0 Yoshi ROM')))
        layout.addWidget(self.row('Import legacy launcher', 'Copy an older YoshiCoopClient install', None, 'exit',
                                  lambda: pick('import', 'Choose the old launcher folder', True)))
        packages = self.controller.expansions.available(game, refresh=False)
        if packages:
            self.section(layout, 'Downloads')
            for package in packages:
                state = self.controller.expansions.status(game, package)
                if state == 'installed':
                    trailing = Button('Remove', None, 'chip', 30,
                                      lambda pid=package['packageId']: self.remove_package(game, pid))
                    if package['required']:
                        trailing = self.value_label('Installed')
                else:
                    trailing = Button('Update' if state == 'update' else 'Install', None, 'chip', 30,
                                      lambda pk=package: self.install_packages(game, [pk]))
                tags = [package['version'], 'required' if package['required'] else 'optional']
                if package['audience'] == 'owner':
                    tags.append('only you can see this')
                layout.addWidget(self.row(package['name'], ' · '.join(filter(None, [package['description'],
                                                                              ', '.join(tags)])),
                                          trailing, 'cloud'))
        self.section(layout, 'Look')

        def pick_art(kind):
            value = QFileDialog.getOpenFileName(self, f'Choose a {kind} image', '',
                                                'Images (*.png *.jpg *.jpeg *.webp *.bmp)')[0]
            if value and self.set_art(game, kind, value):
                self.open_setup()
        art = self.library.settings.get('custom_art', {}).get(game, {})
        layout.addWidget(self.row('Cover image', 'Your own picture for the Library card' +
                                  (' · custom' if 'cover' in art else ''), None, 'grid', lambda: pick_art('cover')))
        layout.addWidget(self.row('Background image', 'Shown softly behind the launcher' +
                                  (' · custom' if 'background' in art else ''), None, 'home',
                                  lambda: pick_art('background')))
        if art:
            layout.addWidget(self.row('Reset to default art', 'Removes your pictures for this game', None, 'refresh',
                                      lambda: (self.reset_art(game), self.open_setup())))
        self.section(layout, 'Saves')
        latest = self.controller.vault.latest(game)
        layout.addWidget(self.row('Save backups', 'Last backup ' + self.when(latest) if latest else
                                  'Made automatically whenever saves change', None, 'save', self.open_backups))
        self.section(layout, 'Online')
        layout.addWidget(self.row('Game service sign-in', 'Opens the port’s own sign-in screen', None, 'user',
                                  lambda: self.run('sign-in') and self.drawer.close_drawer()))
        layout.addWidget(self.row('Check for updates', 'Verified downloads, saves are kept', None, 'cloud',
                                  lambda: self.run('update')))
        layout.addStretch()
        self.drawer.show_page('setup', 'Game setup', page)
        self.refresh()

    @staticmethod
    def when(entry):
        return datetime.fromisoformat(entry['created']).astimezone().strftime('%b %d, %H:%M')

    def open_backups(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        game = self.controller.game
        vault = self.controller.vault
        page, layout = self.page_layout()
        note = QLabel('Every change to your saves is copied here and to Documents/SplitSync. '
                      'Restoring backs up your current saves first.')
        note.setObjectName('muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        actions = QHBoxLayout()
        actions.addWidget(Button('Back up now', 'save', 'accent', 38,
                                 lambda: (self.run('backup'), self.open_backups())))
        actions.addWidget(Button('Open folder', 'folder', 'glass', 38, lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str((vault.mirror_root/game) if (vault.mirror_root/game).is_dir() else vault.mirror_root)))))
        layout.addLayout(actions)
        self.section(layout, f'{GAMES[game]["title"]} backups')
        entries = vault.listing(game)
        if not entries:
            empty = QLabel('No backups yet.')
            empty.setObjectName('muted')
            layout.addWidget(empty)
        labels = {'auto': 'Saved in game', 'manual': 'Backed up by you', 'pre-update': 'Before an update',
                  'pre-restore': 'Before a restore'}
        for entry in entries[:25]:
            places = ' + '.join('Documents' if key == 'documents' else 'App' for key in sorted(entry['locations']))
            restore = Button('Restore', 'resume', 'glass', 30,
                             lambda snap=entry['id']: self.confirm_restore(snap))
            restore.setEnabled(self.controller.session is None)
            layout.addWidget(self.row(f"{self.when(entry)} · {labels.get(entry['reason'], entry['reason'])}",
                                      f"{len(entry['files'])} files · {entry.get('game_version') or 'unknown build'} · {places}",
                                      restore))
        layout.addStretch()
        self.drawer.show_page('setup', 'Save backups', page, back=self.open_setup)

    def confirm_restore(self, snap):
        answer = QMessageBox.question(self, 'Restore saves',
                                      'Replace your current saves with this backup? Your current saves are backed up first.')
        if answer == QMessageBox.Yes and self.run('restore', snap):
            self.open_backups()

    def open_activity(self):
        page, layout = self.page_layout()
        box = QPlainTextEdit('\n'.join(self.entries) or 'Nothing yet.')
        box.setReadOnly(True)
        box.setMinimumHeight(420)
        layout.addWidget(box, 1)
        layout.addWidget(Button('Save logs for a bug report', 'save', 'glass', 42, self.save_logs))
        self.activity_box = box
        box.destroyed.connect(lambda *_: setattr(self, 'activity_box', None))
        self.drawer.show_page('activity', 'Activity', page)

    def save_logs(self):
        """Zip recent logs with personal details blanked out; the player decides who gets it."""
        import logbundle
        target = QFileDialog.getSaveFileName(self, 'Save logs for a bug report', str(logbundle.default_path()),
                                             'Zip files (*.zip)')[0]
        if not target:
            return
        try:
            path, count = logbundle.save(self.library, target, self.entries)
        except OSError as error:
            self.report(f'Could not save the logs: {error}')
            return
        self.report(f'Saved {count} log file(s) to {path.name}. Emails, names, IPs and tokens are blanked out.')
        if os.name == 'nt':
            subprocess.Popen(['explorer', '/select,', str(path)])
        self.refresh()

    # launcher updates ───────────────────────────────────────────────────
    def eventFilter(self, watched, event):
        if event.type() in (QEvent.MouseButtonPress, QEvent.KeyPress, QEvent.Wheel, QEvent.MouseMove):
            self.last_input = time.monotonic()
        return False

    def idle(self):
        return (self.controller.session is None and not self.drawer.isVisible() and not self.update_running
                and time.monotonic() - self.last_input > 60)

    def offer_update(self, reason='launch'):
        policy = self.controller.policy
        if not policy.update_available or self.update_running or self.updater.mode:
            return
        if not policy.required and self.library.settings.get('skipped_update') == policy.latest and reason != 'manual':
            return
        if reason == 'idle':
            # Come to the front so the countdown is seen.
            self.showNormal()
            self.raise_()
            self.activateWindow()
        self.prompted = policy.latest
        self.updater.show_prompt(policy, countdown=reason != 'manual')

    def check_idle_update(self):
        policy = self.controller.policy
        if not policy.update_available or self.prompted == policy.latest:
            return
        if time.monotonic() - self.opened_at < 120 and self.controller.session is None and not self.update_running:
            self.offer_update('launch')        # the fresh policy arrived just after opening
        elif self.idle():
            self.offer_update('idle')

    def start_update(self):
        from updater import RELEASE_URL, apply, asset_name, download, expected_digest, packaged, prune_downloads
        policy = self.controller.policy
        if self.controller.session:
            self.report('Close the game before updating.')
            return
        self.update_from_source = not packaged()
        kind, version = ('source', policy.latest) if self.update_from_source else (policy.plan() or (None, None))
        if not kind:
            self.report('There is no update this copy of SplitSync can install yet.')
            return
        name = asset_name(version)
        target = self.library.root/'downloads'/'launcher'/name
        self.update_cancel = False
        self.update_running = True
        self.updater.show_progress(version)

        def work():
            try:
                if kind == 'source':
                    from updater import source_update
                    source_update(version, lambda done, total: self.update_progress.emit(done, total),
                                  lambda: self.update_cancel, patch=version == policy.latest_patch)
                    self.update_finished.emit('source', '')
                    return
                if kind == 'patch':
                    from paths import DATA_DIR
                    from updater import install_patch
                    install_patch(version, DATA_DIR, lambda done, total: self.update_progress.emit(done, total),
                                  lambda: self.update_cancel)
                    self.update_finished.emit('patch', '')
                    return
                prune_downloads(target.parent, name)
                digest = expected_digest(version, name)
                download(RELEASE_URL.format(version=version, name=name), target, digest,
                         lambda done, total: self.update_progress.emit(done, total),
                         lambda: self.update_cancel)
                self.update_finished.emit(str(target), '')
            except InterruptedError:
                self.update_finished.emit('', 'cancelled')
            except Exception as error:   # network drops, HTTP errors, checksum failures
                self.update_finished.emit('', str(error) or error.__class__.__name__)
        threading.Thread(target=work, daemon=True).start()

    def cancel_update(self):
        self.update_cancel = True

    def finish_update(self, path, error):
        from updater import apply
        self.update_running = False
        policy = self.controller.policy
        if error == 'cancelled':
            self.updater.show_error('The download was cancelled.', policy.required)
            return
        if error:
            self.updater.show_error(f'The update could not finish: {error}', policy.required)
            return
        try:
            self.vault_snapshot_all('pre-update')
            if path == 'source':
                from updater import restart_source
                restart_source()
            elif path == 'patch':
                from updater import restart_app
                restart_app()
            else:
                apply(path)
        except OSError as failure:
            self.updater.show_error(f'Installing failed: {failure}', policy.required)
            return
        self.report('Installing the update. SplitSync will reopen.')
        self.controller.pool.shutdown(cancel_futures=True)
        QTimer.singleShot(400, QApplication.instance().quit)

    def patch_started(self):
        """The window has been up for a while: keep the code patch it runs (see bootstrap.py)."""
        try:
            import bootstrap
            bootstrap.mark_good()
        except Exception:      # a source checkout or an older build
            pass
        note = getattr(sys, '_splitsync_patch_note', None)
        if note:
            self.report(note)

    def vault_snapshot_all(self, reason):
        for key in GAMES:
            try:
                if self.library.current(key):
                    self.controller.vault.snapshot(key, reason)
            except (OSError, ValueError):
                pass

    def dismiss_update(self, required):
        policy = self.controller.policy
        if not required:
            self.library.settings['skipped_update'] = policy.latest
            self.library.save_settings()
            self.report(f'Update {policy.latest} skipped. Use the status pill to install it later.')
        else:
            self.report('Lobby-only mode: update to start games.')
        self.updater.close_panel()

    # lifecycle ───────────────────────────────────────────────────────────
    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, '_intro_done', False):
            self._intro_done = True
            QTimer.singleShot(5000, self.patch_started)
            QTimer.singleShot(1500, lambda: self.offer_update('launch'))
            QTimer.singleShot(900, self.show_whats_new)
            self.setWindowOpacity(0.0)
            tween(self, 0.0, 1.0, 380, self.setWindowOpacity)
            fx(self.hero_fx)(0.0)
            self._slide_hero(1.0)
            QTimer.singleShot(120, lambda: (tween(self, 0.0, 1.0, 520, fx(self.hero_fx)),
                                            tween(self, 1.0, 0.0, 620, self._slide_hero, QEasingCurve.OutQuint)))

    def closeEvent(self, event):
        if self.controller.session:
            self.report('Close the game before quitting SplitSync.')
            event.ignore()
            return
        if any(future and not future.done() for future in [self.controller.update, self.controller.room_check]):
            self.report('Wait for the network check to finish before quitting.')
            event.ignore()
            return
        self.controller.transfers.stop()      # unfinished transfers resume next launch
        self.controller.pool.shutdown(cancel_futures=True)
        event.accept()


def run_with_splash(app, library):
    from splash import Splash
    splash = Splash(QImage(str(ART/'island-gateway.png')), ART/'lemonspy.png',
                    library.settings.get('reduced_motion', False))
    screen = app.primaryScreen().availableGeometry()
    splash.move(screen.center() - splash.rect().center())
    splash.show()
    holder = {}

    def build():
        splash.set_status('Loading your library…')
        app.processEvents()
        try:
            holder['window'] = Window(library)
        except (OSError, ValueError, RuntimeError) as error:
            splash.close()
            QMessageBox.warning(None, 'SplitSync', str(error))
            app.exit(1)
            return
        splash.ready()

    def reveal():
        window = holder['window']
        window.setGeometry(splash.geometry())
        window.show()
        splash.raise_()
    splash.finished.connect(reveal)
    QTimer.singleShot(150, build)
    return app.exec()


def files_rules_ok():
    import files
    return files.RULES_PATH.is_file() and '.sfc' in files.rules()['extensions']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=DATA_DIR)
    parser.add_argument('--smoke-test', action='store_true', help='open, render every panel, then quit (CI)')
    parser.add_argument('--no-splash', action='store_true', help='skip the startup animation')
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName('SplitSync')
    app.setFont(font(13, QFont.Normal))
    app.setWindowIcon(QIcon(str(ART/'icon.png')))
    try:
        library = Library(args.data)
        with library_lock(library):
            if not (args.smoke_test or args.no_splash):
                return run_with_splash(app, library)
            window = Window(library)
            window.show()
            if args.smoke_test:
                def check():
                    for panel in (window.open_lobby, lambda: window.open_lobby('friends'), window.open_files,
                                  lambda: window.open_files('transfers'), window.open_settings, window.open_setup,
                                  window.open_activity):
                        panel()
                        app.processEvents()
                    if window.art.isNull() or window.grab().isNull():
                        raise SystemExit('smoke test: rendering failed')
                    import p2p
                    if not p2p.available() or not files_rules_ok():
                        raise SystemExit('smoke test: file sharing library or file-rules.json missing')
                    print(f'Sidekick {APP_VERSION} smoke test passed', flush=True)
                    window.controller.pool.shutdown(cancel_futures=True)
                    app.exit(0)
                QTimer.singleShot(1200, check)
            return app.exec()
    except (OSError, ValueError, RuntimeError) as error:
        QMessageBox.warning(None, 'SplitSync', str(error))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
