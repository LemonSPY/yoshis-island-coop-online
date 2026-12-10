"""Window for the web UI (sidekick/ui/dist) in a Qt WebEngine view.

Frameless window. Translucency is native per OS: Windows 11 asks DWM for the acrylic backdrop; everywhere else
(and whenever the OS refuses) the window is opaque and the UI switches to its solid theme (data-transparency=off).
The UI is served from the custom scheme `splitsync://app/`, because Chromium blocks ES modules from file://.
"""
import mimetypes
import os
import platform
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QUrl, Qt
from PySide6.QtGui import QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestJob, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget, QVBoxLayout

from bridge import Core, WebBridge

SCHEME = b'splitsync'
DIST = Path(__file__).resolve().parent / 'ui' / 'dist'


class DistHandler(QWebEngineUrlSchemeHandler):
    """Serves the built UI. Anything outside dist/ is refused; unknown paths fall back to index.html."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.buffers = []

    def requestStarted(self, job: QWebEngineUrlRequestJob):
        path = job.requestUrl().path().lstrip('/') or 'index.html'
        file = (DIST / path).resolve()
        if not file.is_file() or not file.is_relative_to(DIST):
            file = DIST / 'index.html'
        mime = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
        buffer = QBuffer(self)
        buffer.setData(QByteArray(file.read_bytes()))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.buffers.append(buffer)
        job.reply(QByteArray(mime.encode()), buffer)


def register_scheme():
    scheme = QWebEngineUrlScheme(SCHEME)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.LocalScheme
                    | QWebEngineUrlScheme.Flag.LocalAccessAllowed | QWebEngineUrlScheme.Flag.CorsEnabled)
    QWebEngineUrlScheme.registerScheme(scheme)


def windows11_backdrop(window: QWidget, acrylic: bool) -> bool:
    """Ask DWM for the Windows 11 system backdrop. Returns False when the OS does not give it."""
    if os.name != 'nt' or not acrylic:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        dwm = ctypes.windll.dwmapi
        hwnd = wintypes.HWND(int(window.winId()))
        dark = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))      # immersive dark mode
        backdrop = ctypes.c_int(3)                                                       # DWMSBT_TRANSIENTWINDOW (acrylic)
        result = dwm.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
        class Margins(ctypes.Structure):
            _fields_ = [('l', ctypes.c_int), ('r', ctypes.c_int), ('t', ctypes.c_int), ('b', ctypes.c_int)]
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(Margins(-1, -1, -1, -1)))
        return result == 0
    except (OSError, AttributeError):
        return False


def windows11() -> bool:
    if os.name != 'nt':
        return False
    try:
        return int(platform.version().split('.')[2]) >= 22000
    except (IndexError, ValueError):
        return False


class Window(QWidget):
    def __init__(self, core: Core, dev_url: str = ''):
        super().__init__()
        self.core = core
        self.setWindowTitle('SplitSync')
        self.resize(1280, 800)
        self.setMinimumSize(900, 600)
        self.acrylic = windows11()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        if self.acrylic:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.view = QWebEngineView(self)
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0) if self.acrylic else QColor('#0f1520'))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)

        profile = QWebEngineProfile.defaultProfile()
        self.handler = DistHandler(profile)
        profile.installUrlSchemeHandler(SCHEME, self.handler)
        self.channel = QWebChannel(self.view.page())
        self.bridge = WebBridge(core)
        self.channel.registerObject('splitsync', self.bridge)
        self.view.page().setWebChannel(self.channel)
        self.view.loadFinished.connect(self._after_load)
        self.view.load(QUrl(dev_url) if dev_url else QUrl(f'{SCHEME.decode()}://app/index.html'))

    def _after_load(self, ok: bool):
        opaque = not (self.acrylic and windows11_backdrop(self, True))
        if opaque:
            self.view.page().runJavaScript("document.documentElement.dataset.transparency='off'")

    def window_op(self, op: str):
        if op == 'minimize':
            self.showMinimized()
        elif op == 'maximize':
            self.showNormal() if self.isMaximized() else self.showMaximized()
        elif op == 'close':
            self.close()
        elif op == 'drag' and self.windowHandle():
            self.windowHandle().startSystemMove()


def pick_game_files() -> list[str]:
    paths, _ = QFileDialog.getOpenFileNames(None, 'Add files to your file manager')
    return paths


def main(library, dev_url: str = '') -> int:
    from main import Terminal, library_lock
    register_scheme()
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName('SplitSync')
    with library_lock(library):
        holder = {}
        core = Core(library, lambda report: Terminal(library, report),
                    file_picker=pick_game_files,
                    window=lambda op: holder['window'].window_op(op))
        window = Window(core, dev_url)
        holder['window'] = window
        window.show()
        return app.exec()
