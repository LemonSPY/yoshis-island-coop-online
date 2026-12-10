"""Bridge between the web UI (sidekick/ui) and the launcher core.

The UI calls `call(command, argsJson)` and gets JSON back: {"ok": bool, "data"?, "message"?, "error"?}.
Commands run through the same `Terminal.execute` the terminal uses, so the GUI and the terminal can never
disagree. Nothing here changes backend logic. `Core` has no Qt import (tested offline); `WebBridge` is the
QWebChannel object the page talks to.
"""
import base64
import json
import threading
from pathlib import Path

from account import AccountError
from library import APP_VERSION, GAMES

# Commands the UI may run. Each maps 1:1 to Terminal.execute(name, args).
TERMINAL_COMMANDS = {
    'use', 'play', 'host', 'join', 'backup', 'backups', 'restore', 'game-path', 'delay', 'device', 'volume',
    'mute', 'unmute', 'fps', 'motion', 'auto-update', 'live-update', 'settings', 'version', 'whats-new',
    'rooms', 'friends', 'friend-add', 'friend-email', 'friend-remove', 'friend-join', 'files', 'file-add',
    'file-rename', 'file-remove', 'file-export', 'file-send', 'transfers', 'file-accept', 'file-decline',
    'file-cancel', 'file-clear', 'mods', 'mod-install', 'mod-remove', 'send-logs', 'logout', 'account',
    'saves', 'favorite', 'update', 'scan-forget',
}
# Per-game commands: the UI passes the game first, Core selects it with `use` before running.
GAME_SCOPED = {'play', 'host', 'join', 'backup', 'backups', 'restore', 'game-path', 'mods', 'mod-install',
               'mod-remove', 'update', 'saves'}
# UI-only settings are stored in settings.json under these keys.
UI_SETTINGS = {'transparency'}
SYSTEMS = {'yoshi': 'SNES', 'mario': 'SNES'}


import logs
_log = logs.child('bridge')


def scan_summary(report):
    """(text, tone) for the toast after a scan."""
    new = sum(not item['added'] for item in report['found'])
    if new:
        text, tone = f"Found {new} new game{'' if new == 1 else 's'}.", 'good'
    elif report['found']:
        text, tone = 'No new games. The ones found are already added.', 'info'
    else:
        text, tone = f"No known games in {report['checked']} game files. Zipped games are not read.", 'info'
    if report['missing']:
        text, tone = text + f" Folder not found: {report['missing'][0]}", 'warn'
    if not report['complete']:
        text, tone = text + ' Stopped early: choose a smaller folder.', 'warn'
    return text, tone


class Core:
    """Maps UI calls to Terminal commands and builds the state snapshot. `terminal_factory(report)` makes the Terminal."""

    def __init__(self, library, terminal_factory, file_picker=None, window=None, emit=None, folder_picker=None):
        self.library = library
        self.lines = []
        self.terminal = terminal_factory(self.report)
        self.file_picker = file_picker or (lambda: [])
        self.window = window or (lambda op: None)
        self.folder_picker = folder_picker or (lambda: '')
        self.scanning = False
        self.installing = set()
        self.emit = emit or (lambda kind, payload: None)
        self.lock = threading.Lock()
        self.translucent = False      # set by the window once the OS has (or hasn't) given it a blur

    def report(self, *parts):
        self.lines.append(' '.join(map(str, parts)))

    # --- commands -------------------------------------------------------------------------------
    def call(self, command, args=None):
        args = [str(a) for a in (args or []) if a is not None]
        with self.lock:
            self.lines = []
            try:
                data = self.dispatch(command, args)
                message = self.lines[-1] if self.lines else None
                return {'ok': True, 'data': data, 'message': message, 'lines': list(self.lines)}
            except AccountError as error:
                _log.info('ui call %s: %s', command, error)
                return {'ok': False, 'error': str(error), 'lines': list(self.lines)}
            except (ValueError, OSError, RuntimeError) as error:
                _log.info('ui call %s failed: %s', command, error)
                return {'ok': False, 'error': str(error) or 'That did not work.', 'lines': list(self.lines)}
            except Exception as error:  # the UI must always get an answer, never a dead promise
                _log.exception('ui call %s crashed', command)
                return {'ok': False, 'error': f'Unexpected error: {error}', 'lines': list(self.lines)}

    def dispatch(self, command, args):
        if command == 'state':
            return self.state()
        if command == 'window':
            self.window(args[0] if args else '')
            return None
        if command == 'file-pick':
            added = []
            for path in self.file_picker():
                self.terminal.execute('file-add', [path])
                added.append(path)
            return {'added': len(added)}
        if command == 'scan-pick':
            folder = self.folder_picker()
            if folder:
                self.library.add_scan_folder(folder)
                self.start_scan()
            return None
        if command == 'scan':
            self.start_scan()
            return None
        if command == 'scan-add':
            game = args[0] if args else ''
            self.terminal.add_found(game)
            title = GAMES[game]['title']
            if game == 'mario':
                self.report(f'Added {title}.')
            else:
                self.report(f'Added {title}. Setting up its co-op build…')
                self.start_build_install(game)
            return None
        if command == 'login-password':
            if len(args) < 2:
                raise ValueError('Enter your email and password.')
            email = self.terminal.account.login(args[0], args[1])
            self.terminal.account.verify()          # brings in the display name, username and avatar
            self.report(f'Signed in as {email}.')
            return None
        if command == 'signup':
            if len(args) < 3:
                raise ValueError('Enter your email and a password, and confirm your age.')
            email = self.terminal.account.signup(args[0], args[1], args[2] == 'age-confirmed')
            self.report(f'Account created. Signed in as {email}.')
            return None
        if command == 'profile-refresh':
            self.terminal.account.verify()
            return None
        if command == 'username-check':
            available, message = self.terminal.account.username_available(args[0] if args else '')
            return {'available': available, 'message': message}
        if command == 'profile-save':
            display_name, username = (args + ['', ''])[:2]
            self.terminal.account.update_profile(display_name, username)
            return None
        if command == 'avatar-save':
            head, _, encoded = (args[0] if args else '').partition(',')
            if not head.startswith('data:image/') or not head.endswith(';base64'):
                raise ValueError('Pick a PNG, JPEG or WebP picture under 2 MB.')
            self.terminal.account.set_avatar(base64.b64decode(encoded, validate=True))
            return None
        if command == 'login-browser':
            self.start_browser_login()
            return None
        if command == 'check-updates':
            return self.terminal.execute('version', [])
        if command == 'set':
            if len(args) != 2 or args[0] not in UI_SETTINGS:
                raise ValueError('Unknown setting.')
            self.terminal.setting('ui_' + args[0], args[1].lower())
            return None
        if command == 'host' or command == 'join':
            game, room = (args + ['', ''])[:2]
            if game in GAMES:
                self.terminal.execute('use', [game])
                args = [room]
            self.terminal.execute(command, args)
            return None
        if command in GAME_SCOPED and args and args[0] in GAMES:
            self.terminal.execute('use', [args[0]])
            args = args[1:]
            if command in ('play',):
                args = []
        if command not in TERMINAL_COMMANDS and command not in GAME_SCOPED:
            raise ValueError(f'Unknown command: {command}')
        self.terminal.execute(command, args)
        return None

    # Scanning and downloading take a while, so they leave the UI thread and report back with events.
    def start_scan(self):
        if not self.library.scan_folders():
            raise ValueError('Choose a games folder first.')
        if self.scanning:
            return
        self.scanning = True
        self.report('Scanning on this PC. Nothing is uploaded.')

        def run():
            try:
                report = self.library.scan()
                self.terminal.found_games = report['found']
                text, tone = scan_summary(report)
            except Exception as error:
                _log.exception('folder scan failed')
                text, tone = f'The scan did not finish: {error}', 'bad'
            self.scanning = False
            self.emit('notice', {'text': text, 'tone': tone})
            self.emit('state', self.state())

        threading.Thread(target=run, daemon=True).start()

    def start_build_install(self, game):
        if game in self.installing:
            return
        self.installing.add(game)

        def run():
            try:
                # Its own report: progress lines must not become another command's message.
                outcome = self.terminal.install_coop_build(game, report=lambda *parts: None)
                tone = {'failed': 'bad', 'installed': 'good', 'up-to-date': 'good'}.get(outcome['status'], 'info')
                text = outcome['message']
            except Exception as error:
                _log.exception('co-op build install failed')
                text, tone = f'Co-op build not installed: {error}', 'bad'
            self.installing.discard(game)
            self.emit('notice', {'text': text, 'tone': tone})
            self.emit('state', self.state())

        threading.Thread(target=run, daemon=True).start()

    def found(self):
        """Scanned games that are not set up yet; 'needs' says why one cannot be added with a click."""
        items = []
        for item in self.terminal.found_games:
            if item['added']:
                continue
            game = item['game']
            entry = {'gameId': game, 'title': item['title'], 'system': SYSTEMS.get(game, 'SNES'),
                     'path': item['path'], 'folder': str(Path(item['path']).parent)}
            if game == 'mario' and not self.library.current('mario'):
                entry['needs'] = 'Add your Super Mario World co-op build first.'
            items.append(entry)
        return items

    def start_browser_login(self):
        def show(code, url):
            self.emit('auth_code', {'code': code, 'url': url})

        def run():
            try:
                email = self.terminal.account.browser_login(show)
                self.terminal.account.verify()
                self.emit('notice', {'text': f'Signed in as {email}.', 'tone': 'good'})
            except AccountError as error:
                self.emit('notice', {'text': str(error), 'tone': 'bad'})
            self.emit('state', self.state())

        threading.Thread(target=run, daemon=True).start()

    # --- state ----------------------------------------------------------------------------------
    def state(self):
        t, lib = self.terminal, self.library
        settings = lib.settings
        account = t.account.info if t.account.signed_in else {}
        games = []
        for key, game in GAMES.items():
            installed = bool(lib.current(key))
            games.append({
                'id': key, 'title': game['title'], 'system': SYSTEMS.get(key, 'SNES'), 'mode': 'coop',
                'status': 'ready' if installed else 'setup', 'installed': installed,
                'lastPlayed': '', 'art': {'cover': '', 'hero': ''},
            })
        friend_rooms = settings.get('friend_rooms', {})
        friend_accounts = settings.get('friend_accounts', {})
        friends = [{
            'id': name, 'name': name, 'username': '', 'presence': 'offline', 'activity': f'Room: {room}',
            'avatar': 'mint-spark', 'sharesSave': False, 'email': friend_accounts.get(name, ''),
        } for name, room in friend_rooms.items()]
        transfers = []
        for item in t.transfers.incoming():
            transfers.append({'id': item['id'], 'name': item['name'], 'size': item['size'], 'direction': 'in',
                              'friend': t.transfers.friend_name(item['from']),
                              'status': f"{item['status']} {item.get('note', '')}".strip(),
                              'done': item.get('done', 0) * 100 // max(item['size'], 1)})
        for item in t.transfers.outgoing():
            transfers.append({'id': item['id'], 'name': item['name'], 'size': item['size'], 'direction': 'out',
                              'friend': t.transfers.friend_name(item['to']),
                              'status': f"{item['status']} {item.get('note', '')}".strip(),
                              'done': item.get('done', 0) * 100 // max(item['size'], 1)})
        files = [{'id': e['id'], 'name': e['name'], 'size': e['size'], 'from': e.get('from') or e.get('origin'),
                  'added': e.get('added', 0)} for e in t.shelf.entries()]
        saves = []
        for key in GAMES:
            for entry in t.vault.listing(key)[:10]:
                saves.append({'id': entry['id'], 'game': key, 'when': entry['created'],
                              'note': f"{entry['reason']} · {len(entry['files'])} files · {entry.get('game_version') or 'unknown build'}",
                              'kind': 'documents' if 'documents' in entry['locations'] else 'local'})
        policy = t.policy
        return {
            'version': APP_VERSION,
            'account': {'email': account.get('email', ''), 'signedIn': True,
                        'displayName': account.get('displayName') or None, 'username': account.get('username') or None,
                        'avatar': t.account.avatar_data() or 'mint-spark'} if account else None,
            'games': games,
            'friends': friends,
            'rooms': [],
            'found': self.found(),
            'scanning': self.scanning,
            'transfers': transfers,
            'files': files,
            'saves': saves,
            'settings': {
                'delay': settings.get('delay_frames', 8),
                'device': settings.get('device', 'Xbox controller'),
                'volume': settings.get('game_volume', 100),
                'muted': bool(settings.get('game_muted', False)),
                'fps': bool(settings.get('show_fps', False)),
                'reduceMotion': bool(settings.get('reduced_motion', False)),
                'transparency': settings.get('ui_transparency', 'auto'),
                'autoUpdate': bool(settings.get('auto_updates', True)),
                'folders': lib.scan_folders(),
                'theme': 'default',
            },
            'update': {'available': bool(policy.update_available), 'required': bool(policy.required),
                       'latest': policy.latest},
            'notices': [],
            'window': {'translucent': self.translucent},
        }


try:  # the QWebChannel object exists only where Qt is installed (the app, not the unit tests)
    from PySide6.QtCore import QObject, Signal, Slot

    class WebBridge(QObject):
        """Object registered as `splitsync` on the web channel. Slots return JSON strings."""
        event = Signal(str)

        def __init__(self, core: Core):
            super().__init__()
            self.core = core
            core.emit = self._emit

        def _emit(self, kind, payload):
            self.event.emit(json.dumps({'kind': kind, 'payload': payload}))

        @Slot(str, str, result=str)
        def call(self, command, args_json):
            try:
                args = json.loads(args_json or '[]')
            except json.JSONDecodeError:
                args = []
            return json.dumps(self.core.call(command, args))

        @Slot(result=str)
        def state(self):
            return json.dumps(self.core.state())
except ImportError:  # pragma: no cover - Qt-free environments (tests, terminal)
    WebBridge = None
