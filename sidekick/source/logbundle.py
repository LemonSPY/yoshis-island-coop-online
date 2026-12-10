"""Bundle recent logs for a bug report, with personal details blanked out.

Nothing is uploaded. The player saves a zip and chooses who to send it to.
"""
import getpass
import json
import os
from pathlib import Path
import platform
import re
import time
import zipfile

from library import APP_VERSION, GAMES

MAX_FILE = 512 * 1024          # keep the end of each log
SESSIONS = 5
SAFE_SETTINGS = ('selected_game', 'delay_frames', 'show_fps', 'device', 'game_volume', 'auto_updates',
                 'live_updates', 'reduced_motion', 'last_seen_version')

EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
SECRET = re.compile(r'(?i)(bearer\s+|token["\'=:\s]+|secret["\'=:\s]+|key["\'=:\s]+|password["\'=:\s]+)\S+')
LONG = re.compile(r'\b[A-Za-z0-9_\-]{32,}={0,2}')
IPV4 = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
HOME = re.compile(r'(?i)([A-Z]:[\\/]+Users[\\/]+|/Users/|/home/)[^\\/\s"\']+')


class Redactor:
    def __init__(self, library):
        settings = library.settings
        words = {getpass.getuser(), platform.node(), settings.get('last_account_email', ''),
                 (settings.get('account') or {}).get('email', '')}
        for name, room in (settings.get('friend_rooms') or {}).items():
            words |= {name, room}
        self.words = sorted((w for w in words if w and len(w) >= 3), key=len, reverse=True)
        self.home = str(Path.home())

    def __call__(self, text):
        text = text.replace(self.home, '~').replace(self.home.replace('\\', '/'), '~')
        text = HOME.sub(lambda m: m.group(1) + '[user]', text)
        text = EMAIL.sub('[email]', text)
        text = SECRET.sub(lambda m: m.group(1) + '[redacted]', text)
        text = LONG.sub('[redacted]', text)
        text = IPV4.sub(lambda m: m.group(0) if m.group(0).startswith(('127.', '0.')) else '[ip]', text)
        for word in self.words:
            text = re.sub(re.escape(word), '[name]', text, flags=re.I)
        return text


def _tail(path):
    with open(path, 'rb') as handle:
        size = handle.seek(0, os.SEEK_END)
        handle.seek(max(0, size - MAX_FILE))
        data = handle.read()
    return ('[…earlier lines cut…]\n' if size > MAX_FILE else '') + data.decode('utf-8', 'replace')


def collect(library):
    """(name in zip, path) for the logs worth sending, newest sessions first."""
    root = library.root
    found = []
    sessions = sorted((p for p in (root/'sessions').glob('*') if p.is_dir()),
                      key=lambda p: p.stat().st_mtime, reverse=True)[:SESSIONS]
    for number, folder in enumerate(sessions, 1):
        for name in ('game.log', 'launcher.json', 'status.json'):
            if (folder/name).is_file():
                found.append((f'sessions/{number}/{name}', folder/name))
    for path in sorted((root/'logs').glob('launcher.log*')) if (root/'logs').is_dir() else []:
        found.append((f'launcher/{path.name}', path))
    for game in GAMES:
        logs = root/'games'/game/'logs'
        for path in sorted(logs.glob('*.log')) if logs.is_dir() else []:
            found.append((f'{game}/{path.name}', path))
        try:
            exe = library.executable(game)
            for path in sorted(exe.parent.glob('*.log')) if exe.is_file() else []:
                found.append((f'{game}/game-folder/{path.name}', path))
        except (OSError, TypeError, ValueError):
            pass
    return found


def summary(library):
    settings = library.settings
    lines = [f'SplitSync {APP_VERSION}', f'{platform.system()} {platform.release()} {platform.machine()}',
             f'Python {platform.python_version()}', time.strftime('Saved %Y-%m-%d %H:%M %Z'), '']
    for game, info in GAMES.items():
        try:
            current = library.current(game)
            state = (current.name if game == 'yoshi' else 'local build') if current else 'not set up'
        except (OSError, TypeError, ValueError):
            state = 'unknown'
        lines.append(f"{info['title']}: {state}")
    lines += ['', 'Settings:'] + [f'  {k}: {settings[k]}' for k in SAFE_SETTINGS if k in settings]
    lines.append(f"  signed in: {'yes' if settings.get('account') else 'no'}")
    return '\n'.join(lines) + '\n'


def save(library, destination, activity=()):
    """Write the redacted zip to destination. Returns (path, number of files)."""
    redact = Redactor(library)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_suffix('.partial')
    count = 0
    with zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr('README.txt', 'SplitSync logs for a bug report. Emails, names, user folders, IP '
                        'addresses and tokens were blanked out before saving. Nothing was uploaded.\n')
        bundle.writestr('summary.txt', redact(summary(library)))
        if activity:
            bundle.writestr('activity.txt', redact('\n'.join(activity) + '\n'))
        for name, path in collect(library):
            try:
                bundle.writestr(name, redact(_tail(path)))
                count += 1
            except OSError:
                continue
    os.replace(temp, destination)
    return destination, count


def default_path():
    folder = Path.home()/'Desktop'
    if not folder.is_dir():
        folder = Path.home()
    return folder/time.strftime('SplitSync-logs-%Y%m%d-%H%M.zip')
