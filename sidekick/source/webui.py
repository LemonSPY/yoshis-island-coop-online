"""Window for the web UI (sidekick/ui/dist) in a Qt WebEngine view.

Frameless window. Translucency is native per OS: Windows 11 asks DWM for the acrylic backdrop; everywhere else
(and whenever the OS refuses) the window is opaque and the UI switches to its solid theme (data-transparency=off).
The UI is served from the custom scheme `splitsync://app/`, because Chromium blocks ES modules from file://.
"""
import argparse
import json
import mimetypes
import os
import platform
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QEasingCurve, QIODevice, QPropertyAnimation, QTimer, QUrl, Qt
from PySide6.QtGui import QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestJob, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget, QVBoxLayout

from bridge import Core, WebBridge
from library import APP_VERSION, Library
import logs
from paths import DATA_DIR, resource

log = logs.child('webui')

SCHEME = b'splitsync'
# Fixed types for what Vite emits. mimetypes alone reads the Windows registry, which can map .js to text/plain;
# Chromium refuses a module script with that type and the window stays blank.
MIME = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
        '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
        '.webp': 'image/webp', '.woff2': 'font/woff2', '.ico': 'image/x-icon'}
# sidekick/ui/dist from source; <bundle>/ui/dist in a packaged build (paths.resource; a code patch's copy wins).
DIST = resource('ui/dist').resolve()


class MissingUI(RuntimeError):
    pass


def check_dist(dist: Path = DIST) -> Path:
    """The built UI must exist before the window opens; say how to build it instead of showing a blank window."""
    if not (dist / 'index.html').is_file():
        raise MissingUI(f'The new UI is not built ({dist / "index.html"} is missing). '
                        'Run `npm ci && npm run build` in sidekick/ui, or start without --new-ui.')
    return dist


class DistHandler(QWebEngineUrlSchemeHandler):
    """Serves the built UI from dist/. Paths outside dist/ are refused and missing files are a 404, so a bad build
    shows up as a console error instead of index.html being served as a script (a blank window)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.buffers = []

    def requestStarted(self, job: QWebEngineUrlRequestJob):
        path = job.requestUrl().path().lstrip('/') or 'index.html'
        file = (DIST / path).resolve()          # DIST is resolved too, so links in the install path compare equal
        if not file.is_relative_to(DIST):
            job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
            return
        if not file.is_file():                  # never raise inside the scheme handler: the page would stay blank
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        mime = MIME.get(file.suffix.lower()) or mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
        buffer = QBuffer(self)
        buffer.setData(QByteArray(file.read_bytes()))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.buffers.append(buffer)
        job.reply(QByteArray(mime.encode()), buffer)


class LoggedPage(QWebEnginePage):
    """Writes the page's console warnings and errors (and everything with SPLITSYNC_DEBUG=1) to launcher.log."""
    errors = []

    def javaScriptConsoleMessage(self, level, message, line, source):
        Level = QWebEnginePage.JavaScriptConsoleMessageLevel
        where = f'{source.rsplit("/", 1)[-1]}:{line}'
        if level == Level.ErrorMessageLevel:
            LoggedPage.errors.append(f'{message} ({where})')
            log.error('page: %s (%s)', message, where)
        elif level == Level.WarningMessageLevel:
            log.warning('page: %s (%s)', message, where)
        else:
            log.debug('page: %s (%s)', message, where)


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
        self.view.setPage(LoggedPage(self.view))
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
        log.info('page loaded: %s (%s)', ok, self.view.url().toString())
        self.core.translucent = self.acrylic and windows11_backdrop(self, True)
        self.bridge._emit('state', self.core.state())     # the UI switches to its opaque theme when False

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


def pick_games_folder() -> str:
    return QFileDialog.getExistingDirectory(None, 'Choose your games folder')


def fade_in(window: QWidget):
    """Open the window with a short fade instead of popping in (the splash then takes over inside)."""
    window.setWindowOpacity(0.0)
    window.show()
    animation = QPropertyAnimation(window, b'windowOpacity', window)
    animation.setDuration(260)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    animation.start()
    window._fade = animation          # keep a reference until it finishes


def main(library, dev_url: str = '', smoke_test: bool = False) -> int:
    from main import Terminal, library_lock
    if not dev_url:
        check_dist()
    register_scheme()
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName('SplitSync')
    with library_lock(library):
        holder = {}
        core = Core(library, lambda report: Terminal(library, report),
                    file_picker=pick_game_files, folder_picker=pick_games_folder,
                    window=lambda op: holder['window'].window_op(op))
        window = Window(core, dev_url)
        holder['window'] = window
        fade_in(window)
        log.info('window open (acrylic %s)', window.acrylic)
        if smoke_test:
            run_smoke_test(window)
        elif os.environ.get('SPLITSYNC_SELF_CHECK'):
            self_check(window, int(os.environ['SPLITSYNC_SELF_CHECK']))
        return app.exec()


def cli() -> int:
    """`SplitSync --new-ui`, from source and from the packaged app."""
    parser = argparse.ArgumentParser(description='SplitSync with the new UI')
    parser.add_argument('--new-ui', action='store_true')
    parser.add_argument('--data', type=Path, default=DATA_DIR)
    parser.add_argument('--ui-dev-url', default='', help='load a running `npm run dev` instead of the built UI')
    parser.add_argument('--smoke-test', action='store_true', help='open, check the page rendered, then quit (CI)')
    args = parser.parse_args()
    try:
        return main(Library(args.data), args.ui_dev_url, args.smoke_test)
    except (OSError, ValueError, RuntimeError) as error:
        # The packaged app has no console: show a window, except in CI where nobody could close it.
        if sys.stderr:
            print(error, file=sys.stderr)
        if not args.smoke_test:
            app = QApplication.instance() or QApplication(sys.argv[:1])
            QMessageBox.warning(None, 'SplitSync', str(error))
        return 1


SNAPSHOT = ("JSON.stringify((() => { const app = document.getElementById('app') || document.body;"
            " return {title: document.title, nodes: app.querySelectorAll('*').length,"
            " text: (app.innerText || '').slice(0, 300), bridge: !!(window.qt && window.qt.webChannelTransport),"
            " nav: [...document.querySelectorAll('nav a, nav button')].map(e => e.innerText.trim()).filter(Boolean)}; })())")


def snapshot(window: 'Window', done):
    """Call done(dict) with what the page shows right now."""
    def parse(result):
        try:
            data = json.loads(result)
        except (TypeError, ValueError):
            data = {'raw': result}
        data['console_errors'] = list(LoggedPage.errors)
        done(data)

    window.view.page().runJavaScript(SNAPSHOT, 0, parse)


def smoke_problem(data: dict) -> str:
    """Why this snapshot is not a working UI, or '' when it is."""
    if data.get('console_errors'):
        return 'page errors: ' + '; '.join(data['console_errors'])[:500]
    if not data.get('bridge'):
        return 'the Qt bridge is missing'
    if (data.get('nodes') or 0) < 30 or not data.get('text', '').strip():      # no nav check: sign-in has none
        return f"the page looks blank ({data.get('nodes')} elements)"
    return ''


def run_smoke_test(window: 'Window', seconds: int = 60):
    """--smoke-test: exit 0 once the UI has rendered with its bridge, 1 if it has not within `seconds`."""
    state = {'problem': 'the page never answered', 'done': False}
    poll = QTimer(window)
    deadline = QTimer(window)
    deadline.setSingleShot(True)

    def finish(code, line):
        state['done'] = True
        poll.stop()
        deadline.stop()
        print(line, flush=True)
        window.core.terminal.pool.shutdown(cancel_futures=True)
        QApplication.instance().exit(code)

    def check(data):
        if state['done']:
            return
        state['problem'] = smoke_problem(data)
        if not state['problem']:
            finish(0, f'SplitSync {APP_VERSION} new UI smoke test passed')

    poll.timeout.connect(lambda: snapshot(window, check))
    deadline.timeout.connect(lambda: finish(1, 'new UI smoke test failed: ' + state['problem']))
    poll.start(1000)
    deadline.start(seconds * 1000)


def self_check(window: 'Window', seconds: int):
    """tools/smoke_test.py: after `seconds`, print what rendered as one JSON line and close."""
    def report(data):
        print('SELF_CHECK ' + json.dumps(data), flush=True)
        QApplication.instance().quit()

    QTimer.singleShot(seconds * 1000, lambda: snapshot(window, report))
