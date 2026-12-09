"""Save snapshots: watched, verified, and mirrored to the Documents folder.

Every game's save files are fingerprinted every few seconds. When they change
and then hold still (so a half-written save is never captured), a snapshot is
written to two independent places:

    <data>/backups/<game>/<id>/            (beside the app's library)
    <Documents>/SplitSync/Backups/<game>/<id>/

Each snapshot holds a manifest with a SHA-256 per file, so a damaged copy is
detected and the other location is used instead. Restores always snapshot the
current saves first. Online sign-in data (saves/netplay) is never copied.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

from update_core import atomic_json, read_json

KEEP = 40                    # snapshots retained per game and location
STABLE_SECONDS = 4           # a change must hold this long before it is captured
SCAN_SECONDS = 2
SAVE_SUFFIXES = ('.sav', '.srm', '.state', '.bin', '.dat')
SKIP_DIRS = {'netplay'}


def documents_dir():
    override = os.environ.get('SPLITSYNC_DOCUMENTS')
    if override:
        return Path(override)
    if os.name == 'nt':
        try:  # follows OneDrive / moved Documents folders
            import ctypes
            from ctypes import wintypes
            from uuid import UUID
            folder = UUID('FDD39AD0-238F-46AF-ADB4-6C85480369C7').bytes_le
            path = ctypes.c_wchar_p()
            shell = ctypes.windll.shell32
            shell.SHGetKnownFolderPath.argtypes = [ctypes.c_char_p, wintypes.DWORD, wintypes.HANDLE,
                                                   ctypes.POINTER(ctypes.c_wchar_p)]
            if shell.SHGetKnownFolderPath(folder, 0, None, ctypes.byref(path)) == 0:
                value = Path(path.value)
                ctypes.windll.ole32.CoTaskMemFree(path)
                return value
        except (OSError, AttributeError, ValueError):
            pass
    elif sys.platform.startswith('linux'):
        try:
            import subprocess
            value = subprocess.run(['xdg-user-dir', 'DOCUMENTS'], capture_output=True, text=True,
                                   timeout=3).stdout.strip()
            if value and Path(value).is_dir() and Path(value) != Path.home():
                return Path(value)
        except (OSError, subprocess.SubprocessError):
            pass
    return Path.home()/'Documents'


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as handle:
        while block := handle.read(1 << 20):
            hasher.update(block)
    return hasher.hexdigest()


class SaveVault:
    def __init__(self, library, report=print):
        self.library = library
        self.report = report
        self.local_root = library.root/'backups'
        self.mirror_root = documents_dir()/'SplitSync'/'Backups'
        self.seen = {}       # game -> fingerprint last captured
        self.pending = {}    # game -> (fingerprint, first seen at)
        self.next_scan = 0.0

    # where saves live ─────────────────────────────────────────────────
    def sources(self, game):
        """(label, folder) pairs holding this game's save data."""
        found = []
        try:
            current = self.library.current(game)
        except (OSError, ValueError):
            current = None
        if current and (current/'saves').is_dir():
            found.append(('saves', current/'saves'))
        elif current and current.is_dir():
            found.append(('saves', current))   # loose .srm/.sav beside a native build
        checkpoints = self.library.game_root(game)/'checkpoints'
        if checkpoints.is_dir():
            found.append(('checkpoints', checkpoints))
        return found

    def files(self, game):
        result = {}
        for label, folder in self.sources(game):
            loose = label == 'saves' and folder.name != 'saves'
            walker = folder.glob('*') if loose else folder.rglob('*')
            for path in walker:
                relative = path.relative_to(folder)
                if not path.is_file() or SKIP_DIRS & set(relative.parts[:-1]):
                    continue
                if loose and path.suffix.lower() not in SAVE_SUFFIXES:
                    continue
                if path.suffix in ('.pending', '.tmp'):
                    continue
                result[f'{label}/{relative.as_posix()}'] = path
        return result

    def fingerprint(self, game):
        prints = {}
        for name, path in self.files(game).items():
            try:
                info = path.stat()
            except OSError:
                continue
            prints[name] = (info.st_size, info.st_mtime_ns)
        return prints

    # watching ─────────────────────────────────────────────────────────
    def tick(self, games):
        """Call often; captures saves once a change has held still."""
        now = time.monotonic()
        if now < self.next_scan:
            return
        self.next_scan = now + SCAN_SECONDS
        for game in games:
            current = self.fingerprint(game)
            if game not in self.seen:
                latest = self.latest(game)
                self.seen[game] = current if latest and latest.get('fingerprint') == self._key(current) else None
            if not current or self._key(current) == self._key(self.seen[game] or {}):
                self.pending.pop(game, None)
                continue
            waiting = self.pending.get(game)
            if not waiting or waiting[0] != current:
                self.pending[game] = (current, now)
            elif now - waiting[1] >= STABLE_SECONDS:
                self.pending.pop(game, None)
                self.snapshot(game, 'auto', current)

    @staticmethod
    def _key(prints):
        return sorted([name, size, stamp] for name, (size, stamp) in prints.items())

    # snapshots ────────────────────────────────────────────────────────
    def snapshot(self, game, reason='manual', prints=None):
        files = self.files(game)
        if not files:
            if reason == 'manual':
                self.report('No save files to back up yet.')
            return None
        prints = prints if prints is not None else self.fingerprint(game)
        previous = self.latest(game)
        empty = [name for name, path in files.items() if path.stat().st_size == 0]
        if empty and previous and any(previous['files'].get(name, {}).get('size') for name in empty):
            self.report('A save file became empty. It was not backed up; earlier backups are kept.')
            self.seen[game] = prints
            return None
        stamp = datetime.now(timezone.utc)
        snap_id = stamp.strftime('%Y%m%d-%H%M%S-') + reason
        manifest = {'schema': 1, 'id': snap_id, 'game': game, 'reason': reason,
                    'created': stamp.isoformat(timespec='seconds'),
                    'game_version': self._version(game), 'fingerprint': self._key(prints), 'files': {}}
        copied = 0
        for root in (self.local_root, self.mirror_root):
            try:
                self._write(root/game, snap_id, files, manifest)
                self._prune(root/game)
                copied += 1
            except OSError as error:
                self.report(f'Backup to {root} failed: {error}')
        self.seen[game] = prints
        if copied:
            if reason != 'auto':
                self.report(f'Saves backed up ({snap_id}).')
            return snap_id
        return None

    def _write(self, folder, snap_id, files, manifest):
        folder.mkdir(parents=True, exist_ok=True)
        final = folder/snap_id
        if final.exists():
            return
        staging = folder/(snap_id + '.partial')
        shutil.rmtree(staging, ignore_errors=True)
        entries = {}
        for name, source in files.items():
            target = staging/'files'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            entries[name] = {'size': target.stat().st_size, 'sha256': digest(target)}
        atomic_json(staging/'manifest.json', {**manifest, 'files': entries})
        os.replace(staging, final)
        manifest['files'] = entries

    def _prune(self, folder):
        snaps = sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.endswith('.partial'))
        for old in snaps[:-KEEP]:
            shutil.rmtree(old, ignore_errors=True)

    def _version(self, game):
        try:
            current = self.library.current(game)
            return current.name if current else None
        except (OSError, ValueError):
            return None

    # listing and restoring ────────────────────────────────────────────
    def listing(self, game):
        """Newest first; each entry notes which locations hold a copy."""
        merged = {}
        for source, root in (('app', self.local_root), ('documents', self.mirror_root)):
            folder = root/game
            if not folder.is_dir():
                continue
            for snap in folder.iterdir():
                manifest = read_json(snap/'manifest.json') if snap.is_dir() else None
                if not manifest or snap.name.endswith('.partial'):
                    continue
                entry = merged.setdefault(manifest['id'], {**manifest, 'locations': {}})
                entry['locations'][source] = snap
        return sorted(merged.values(), key=lambda entry: entry['id'], reverse=True)

    def latest(self, game):
        entries = self.listing(game)
        return entries[0] if entries else None

    @staticmethod
    def verify(snap, manifest):
        for name, info in manifest['files'].items():
            path = snap/'files'/name
            if not path.is_file() or path.stat().st_size != info['size'] or digest(path) != info['sha256']:
                return False
        return True

    def restore(self, game, snap_id):
        entry = next((e for e in self.listing(game) if e['id'] == snap_id or e['id'].startswith(snap_id)), None)
        if not entry:
            raise ValueError('No backup with that id. Type backups to list them.')
        source = next((snap for snap in entry['locations'].values() if self.verify(snap, entry)), None)
        if source is None:
            raise ValueError('Every copy of that backup is damaged. Choose an older one.')
        targets = dict(self.sources(game))
        if 'saves' not in targets:
            raise ValueError('Install this game before restoring its saves.')
        self.snapshot(game, 'pre-restore')
        for name in entry['files']:
            label, _, relative = name.partition('/')
            base = targets.get(label) or self.library.game_root(game)/label
            target = base/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_name(target.name + '.pending')
            shutil.copy2(source/'files'/name, temp)
            os.replace(temp, target)
        self.seen[game] = self.fingerprint(game)
        self.report(f"Restored saves from {entry['created']} ({entry['id']}).")
        return entry

    def describe(self, entry):
        when = datetime.fromisoformat(entry['created']).astimezone().strftime('%b %d %H:%M')
        where = ' + '.join(sorted(entry['locations']))
        version = entry.get('game_version') or 'unknown build'
        return f"{entry['id']}  {when}  {entry['reason']}  {len(entry['files'])} files  {version}  [{where}]"
