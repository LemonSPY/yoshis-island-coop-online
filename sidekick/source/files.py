"""File manager and sending files to friends.

The file manager keeps copies of any files the player adds (from anywhere on
the PC) or accepts from a friend, under <data>/files. Adding a file copies it;
the original is never moved or changed. Every stored file has its SHA-256
recorded and is checked again before it is sent or exported.

Sending goes through the SplitSync service (see docs/file-sharing.md): the
sender uploads the file for one recipient account, the recipient sees it in
their inbox and decides to accept or decline it. Nothing is downloaded,
opened or run without the recipient choosing it. Game ROM images are refused:
each player supplies their own ROM.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

import account
from account import AccountError
from library import GAMES
from update_core import atomic_json, read_json

MAX_LOCAL = 4 * 1024**3            # one file in the file manager
MAX_SEND = 100 * 1024**2           # one file sent to a friend (service limit)
CHUNK = 1024 * 1024
ROM_SUFFIXES = {'.sfc', '.smc', '.swc', '.fig', '.sfx', '.bs'}
PROGRAM_SUFFIXES = {'.exe', '.msi', '.bat', '.cmd', '.com', '.scr', '.ps1', '.vbs', '.js', '.jar',
                    '.lnk', '.reg', '.sh', '.app', '.dmg', '.pkg', '.appimage', '.deb', '.run'}
RESERVED = {'con', 'prn', 'aux', 'nul', *(f'com{n}' for n in range(1, 10)), *(f'lpt{n}' for n in range(1, 10))}
EMAIL = re.compile(r'^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]+$')
ID = re.compile(r'^[0-9a-f]{12}$')
DROP_ID = re.compile(r'^[A-Za-z0-9_-]{6,64}$')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
NOT_LIVE = ("Sending files to friends isn't live on the SplitSync service yet. "
            'Your file manager still works.')


class FileError(ValueError):
    """A file problem with a message the player can act on."""


class SharingUnavailable(FileError):
    """The service does not offer file sharing (yet)."""


def safe_name(name):
    """A file name that is valid on Windows, macOS and Linux and cannot point elsewhere."""
    name = re.split(r'[\\/]', str(name or ''))[-1]
    name = re.sub(r'[<>:"|?*\x00-\x1f]', '_', name).strip().rstrip(' .')
    if not name or name in ('.', '..'):
        name = 'file'
    if name.split('.')[0].lower() in RESERVED:
        name = '_' + name
    if len(name) > 120:
        stem, dot, suffix = name.rpartition('.')
        name = (stem[:120 - len(suffix) - 1] + '.' + suffix) if dot and len(suffix) <= 16 else name[:120]
    return name


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as source:
        for block in iter(lambda: source.read(CHUNK), b''):
            digest.update(block)
    return digest.hexdigest()


def known_rom_hashes():
    hashes = {game['rom_hash'] for game in GAMES.values() if game.get('rom_hash')}
    try:
        from mario_setup import CLEAN_ROM_SHA256
        hashes.add(CLEAN_ROM_SHA256)
    except ImportError:
        pass
    return hashes


def is_game_image(path, digest=None):
    """True for SNES ROM images: by file type, or by matching a supported game's ROM."""
    path = Path(path)
    if path.suffix.lower() in ROM_SUFFIXES:
        return True
    size = path.stat().st_size
    if size > 8 * 1024**2 + 512:
        return False
    hashes = known_rom_hashes()
    if (digest or file_sha256(path)) in hashes:
        return True
    if size % 1024 == 512:          # copier header in front of the ROM
        with open(path, 'rb') as source:
            source.seek(512)
            if hashlib.sha256(source.read()).hexdigest() in hashes:
                return True
    return False


def is_program(name):
    return Path(name).suffix.lower() in PROGRAM_SUFFIXES


def describe_size(size):
    for unit in ('bytes', 'KB', 'MB', 'GB'):
        if size < 1024 or unit == 'GB':
            return f'{size} {unit}' if unit == 'bytes' else f'{size:.1f} {unit}'
        size /= 1024


class FileShelf:
    """The player's local file manager."""

    def __init__(self, library):
        self.library = library
        self.root = library.root/'files'
        self.store = self.root/'store'
        self.index_path = self.root/'index.json'

    def _index(self):
        data = read_json(self.index_path, {})
        return [entry for entry in data.get('files', []) if ID.match(entry.get('id', ''))]

    def _write(self, entries):
        self.root.mkdir(parents=True, exist_ok=True)
        atomic_json(self.index_path, {'schema': 1, 'files': entries})

    def entries(self):
        return sorted(self._index(), key=lambda entry: entry.get('added', 0), reverse=True)

    def get(self, key):
        key = str(key or '').strip().lower()
        matches = [entry for entry in self._index() if entry['id'] == key] or \
                  [entry for entry in self._index() if len(key) >= 4 and entry['id'].startswith(key)]
        if len(matches) != 1:
            raise FileError('No file with that id in your file manager. Type files.')
        return matches[0]

    def path(self, entry):
        path = (self.store/entry['id']/safe_name(entry['name'])).resolve()
        if not path.is_relative_to(self.store.resolve()):
            raise FileError('That file entry is damaged.')
        return path

    def verify(self, entry):
        path = self.path(entry)
        if not path.is_file() or path.stat().st_size != entry['size'] or file_sha256(path) != entry['sha256']:
            raise FileError(f'{entry["name"]} has changed or is damaged in the file manager. Remove it and add it again.')
        return path

    def add(self, source, name=None, origin='added', sender=None):
        """Copy a file from anywhere on this PC into the file manager."""
        source = Path(source).expanduser()
        if not source.is_file():
            raise FileError('Choose a file to add.')
        if source.stat().st_size > MAX_LOCAL:
            raise FileError(f'Files up to {describe_size(MAX_LOCAL)} can be added.')
        entry_id = uuid.uuid4().hex[:12]
        folder = self.store/entry_id
        folder.mkdir(parents=True)
        target = folder/safe_name(name or source.name)
        temp = folder/'.partial'
        digest = hashlib.sha256()
        size = 0
        try:
            with open(source, 'rb') as reader, open(temp, 'wb') as writer:
                for block in iter(lambda: reader.read(CHUNK), b''):
                    digest.update(block)
                    size += len(block)
                    if size > MAX_LOCAL:
                        raise FileError(f'Files up to {describe_size(MAX_LOCAL)} can be added.')
                    writer.write(block)
                writer.flush()
                os.fsync(writer.fileno())
            os.replace(temp, target)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return self._remember(entry_id, target.name, size, digest.hexdigest(), origin, sender)

    def adopt(self, temp, name, size, sha256, sender):
        """Move a verified download into the file manager."""
        entry_id = uuid.uuid4().hex[:12]
        folder = self.store/entry_id
        folder.mkdir(parents=True)
        target = folder/safe_name(name)
        os.replace(temp, target)
        return self._remember(entry_id, target.name, size, sha256, 'received', sender)

    def _remember(self, entry_id, name, size, sha256, origin, sender):
        entry = {'id': entry_id, 'name': name, 'size': size, 'sha256': sha256,
                 'added': int(time.time()), 'origin': origin}
        if sender:
            entry['from'] = sender
        self._write(self._index() + [entry])
        return entry

    def rename(self, key, name):
        if not str(name or '').strip():
            raise FileError('Enter a new name.')
        entry = self.get(key)
        new = safe_name(name)
        old = self.path(entry)
        os.replace(old, old.with_name(new))
        entries = [dict(item, name=new) if item['id'] == entry['id'] else item for item in self._index()]
        self._write(entries)
        return new

    def remove(self, key):
        entry = self.get(key)
        self._write([item for item in self._index() if item['id'] != entry['id']])
        shutil.rmtree(self.store/entry['id'], ignore_errors=True)
        return entry

    def export(self, key, folder):
        """Copy a stored file out to a folder the player chose. Never overwrites."""
        entry = self.get(key)
        source = self.verify(entry)
        folder = Path(folder).expanduser()
        if not folder.is_dir():
            raise FileError('Choose a folder to save the file in.')
        target = folder/entry['name']
        stem, suffix, number = target.stem, target.suffix, 2
        while target.exists():
            target = folder/f'{stem} ({number}){suffix}'
            number += 1
        temp = target.with_name(target.name + '.partial')
        shutil.copyfile(source, temp)
        os.replace(temp, target)
        return target

    def incoming(self):
        folder = self.root/'incoming'
        folder.mkdir(parents=True, exist_ok=True)
        return folder


def default_export_folder():
    downloads = Path.home()/'Downloads'
    return downloads if downloads.is_dir() else Path.home()


# sending to friends ───────────────────────────────────────────────────────

def _call(method, path, token, body=None, data=None, length=None, timeout=30):
    """One request to the file-sharing API. Returns the open response."""
    headers = {'User-Agent': account.USER_AGENT, 'Authorization': 'Bearer ' + token}
    if body is not None:
        data = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
        headers['Accept'] = 'application/json'
    elif data is not None:
        headers['Content-Type'] = 'application/octet-stream'
        headers['Content-Length'] = str(length)
    request = urllib.request.Request(account.SITE + path, data=data, headers=headers, method=method)
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read() or b'{}')
        except ValueError:
            detail = {}
        code = detail.get('error') or detail.get('code')
        if error.code == 401:
            raise AccountError('Your sign-in has ended. Sign in again.', 'expired') from None
        if code == 'file_sharing_not_ready' or (error.code in (404, 405, 501) and code in (None, 'not_found')):
            raise SharingUnavailable(NOT_LIVE) from None
        messages = {
            'recipient_not_found': 'No SplitSync account uses that email. Check it with your friend.',
            'recipient_is_sender': 'You cannot send a file to yourself.',
            'file_too_large': f'Friends can be sent files up to {describe_size(MAX_SEND)}.',
            'quota_exceeded': 'You have too many files waiting for friends. Wait until they accept or the files expire.',
            'rate_limited': 'Too many files sent at once. Try again in a few minutes.',
            'hash_mismatch': 'The upload was damaged on the way. Try again.',
            'drop_not_found': 'That file is no longer waiting. It was accepted, declined or expired.',
            'drop_expired': 'That file has expired. Ask your friend to send it again.',
            'file_blocked': 'SplitSync does not deliver game ROMs. Each player uses their own.',
        }
        if code in messages:
            raise FileError(messages[code]) from None
        raise FileError(f'The SplitSync service has a problem right now (error {error.code}). '
                        'Try again in a few minutes.') from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise FileError("Can't reach SplitSync. Check your internet connection.") from None


def _json(response):
    with response:
        return json.loads(response.read(1024 * 1024) or b'{}')


class _Progress:
    """A file reader that reports progress and can be cancelled."""

    def __init__(self, path, size, progress, cancelled):
        self.file = open(path, 'rb')
        self.size, self.done = size, 0
        self.progress, self.cancelled = progress, cancelled

    def read(self, amount=-1):
        if self.cancelled():
            raise FileError('Cancelled.')
        block = self.file.read(CHUNK if amount is None or amount < 0 else min(amount, CHUNK))
        self.done += len(block)
        self.progress(self.done, self.size)
        return block

    def close(self):
        self.file.close()


class FileDrops:
    """Send files to friends' SplitSync accounts and receive theirs."""

    def __init__(self, shelf, account_):
        self.shelf = shelf
        self.account = account_
        self.waiting = []           # last inbox listing
        self.unavailable = False    # the service said file sharing isn't live

    def _token(self):
        if not self.account.signed_in:
            raise FileError('Sign in to your SplitSync account first (login).')
        return self.account._token()

    def recipient(self, who):
        """A friend name from the friend list, or an email address."""
        who = str(who or '').strip()
        accounts = self.shelf.library.settings.get('friend_accounts', {})
        email = accounts.get(who, who)
        if not EMAIL.match(email):
            if who in self.shelf.library.settings.get('friend_rooms', {}):
                raise FileError(f'Add {who}\'s SplitSync account email first (friend-email "{who}" email).')
            raise FileError('Send to a saved friend or a SplitSync account email.')
        if self.account.email and email.lower() == self.account.email.lower():
            raise FileError('You cannot send a file to yourself.')
        return email

    def check_sendable(self, entry):
        if entry['size'] > MAX_SEND:
            raise FileError(f'Friends can be sent files up to {describe_size(MAX_SEND)}. '
                            f'{entry["name"]} is {describe_size(entry["size"])}.')
        path = self.shelf.verify(entry)
        if is_game_image(path, entry['sha256']):
            raise FileError('Game ROMs cannot be sent. Each player adds their own ROM.')
        return path

    def send(self, key, who, progress=lambda done, total: None, cancelled=lambda: False):
        entry = self.shelf.get(key)
        path = self.check_sendable(entry)
        email = self.recipient(who)
        token = self._token()
        reply = _json(_call('POST', '/api/client/files', token,
                            {'to': email, 'name': entry['name'], 'size': entry['size'], 'sha256': entry['sha256']}))
        drop = str(reply.get('id', ''))
        if not DROP_ID.match(drop):
            raise FileError('The SplitSync service sent an unexpected reply. Try again later.')
        reader = _Progress(path, entry['size'], progress, cancelled)
        try:
            _json(_call('PUT', f'/api/client/files/{drop}/content', token, data=reader,
                        length=entry['size'], timeout=120))
        except BaseException:
            try:
                _call('DELETE', f'/api/client/files/{drop}', token).close()
            except (FileError, AccountError):
                pass
            raise
        finally:
            reader.close()
        self.unavailable = False
        return {'id': drop, 'to': email, 'name': entry['name'], 'expiresAt': reply.get('expiresAt')}

    def inbox(self):
        try:
            reply = _json(_call('GET', '/api/client/files/inbox', self._token()))
        except SharingUnavailable:
            self.unavailable = True
            raise
        self.unavailable = False
        waiting = []
        for item in reply.get('files', []):
            try:
                drop = {'id': str(item['id']), 'name': safe_name(item['name']), 'size': int(item['size']),
                        'sha256': str(item['sha256']).lower(), 'from': str(item.get('from', {}).get('email', 'a friend')),
                        'sentAt': item.get('sentAt'), 'expiresAt': item.get('expiresAt')}
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            if DROP_ID.match(drop['id']) and HEX64.match(drop['sha256']) and 0 <= drop['size'] <= MAX_SEND:
                waiting.append(drop)
        self.waiting = waiting
        return waiting

    def find(self, key):
        key = str(key or '').strip()
        matches = [drop for drop in self.waiting if drop['id'] == key] or \
                  [drop for drop in self.waiting if len(key) >= 4 and drop['id'].startswith(key)]
        if len(matches) != 1:
            raise FileError('No waiting file with that id. Type inbox to check again.')
        return matches[0]

    def accept(self, key, progress=lambda done, total: None, cancelled=lambda: False):
        """Download, verify and keep a friend's file. Nothing is opened or run."""
        drop = self.find(key)
        token = self._token()
        temp = self.shelf.incoming()/(uuid.uuid4().hex + '.partial')
        digest = hashlib.sha256()
        size = 0
        try:
            with _call('GET', f'/api/client/files/{drop["id"]}/content', token, timeout=120) as response, \
                    open(temp, 'wb') as out:
                while True:
                    if cancelled():
                        raise FileError('Cancelled.')
                    block = response.read(CHUNK)
                    if not block:
                        break
                    size += len(block)
                    if size > drop['size']:
                        raise FileError('The download was larger than announced and was thrown away.')
                    digest.update(block)
                    out.write(block)
                    progress(size, drop['size'])
                out.flush()
                os.fsync(out.fileno())
            if size != drop['size'] or digest.hexdigest() != drop['sha256']:
                raise FileError('The download did not match what your friend sent and was thrown away. Try again.')
            entry = self.shelf.adopt(temp, drop['name'], size, drop['sha256'], drop['from'])
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
        self._forget(drop, token)
        return entry

    def decline(self, key):
        drop = self.find(key)
        self._forget(drop, self._token(), strict=True)
        return drop

    def _forget(self, drop, token, strict=False):
        try:
            _call('DELETE', f'/api/client/files/{urllib.parse.quote(drop["id"])}', token).close()
        except (FileError, AccountError):
            if strict:
                raise
        self.waiting = [item for item in self.waiting if item['id'] != drop['id']]
