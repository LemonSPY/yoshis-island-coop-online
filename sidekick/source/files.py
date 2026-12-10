"""File manager and sending files directly to friends.

The file manager keeps copies of any files the player adds (from anywhere on
the PC) or accepts from a friend, under <data>/files. Adding a file copies it;
the original is never moved or changed. Every stored file has its SHA-256
recorded and is checked again before it is sent or exported.

Sending is peer to peer (p2p.py): no port forwarding, and no file data on any
server. The SplitSync account mailbox only carries small messages: the offer
(name, size, piece checksums), accept/decline, and each side's one-time
connection details. Transfers resume after a dropped connection or either
launcher closing; progress is kept on disk piece by piece. Nothing is opened or
run, and the recipient decides whether to accept. Blocked file types and
checksums come from file-rules.json (see docs/file-sharing.md).
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

import account
from account import AccountError
from paths import resource
from update_core import atomic_json, read_json

MAX_LOCAL = 4 * 1024**3            # one file in the file manager, and one file sent
CHUNK = 1024 * 1024
OFFER_DAYS = 7
RESERVED = {'con', 'prn', 'aux', 'nul', *(f'com{n}' for n in range(1, 10)), *(f'lpt{n}' for n in range(1, 10))}
EMAIL = re.compile(r'^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]+$')
ID = re.compile(r'^[0-9a-f]{12}$')
TID = re.compile(r'^[0-9a-f]{16}$')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
HEX32 = re.compile(r'^[0-9a-f]{32}$')
RULES_PATH = resource('file-rules.json')
NOT_LIVE = ("Sending files to friends isn't live on the SplitSync service yet. "
            'Your file manager still works.')


import logs
_log = logs.child('files')


class FileError(ValueError):
    """A file problem with a message the player can act on."""


class SharingUnavailable(FileError):
    """The service does not offer the mailbox (yet)."""


# blocked files ────────────────────────────────────────────────────────────

_rules = None


def rules():
    """file-rules.json, shipped with the launcher. Missing or damaged: block ROM types anyway."""
    global _rules
    if _rules is None:
        data = read_json(RULES_PATH, {}) if RULES_PATH.is_file() else {}
        _rules = {
            'extensions': {str(e).lower() for e in data.get('blocked_extensions',
                                                            ['.sfc', '.smc', '.swc', '.fig', '.sfx', '.bs'])},
            'sha256': {str(h).lower() for h in data.get('blocked_sha256', {})},
            'message': data.get('blocked_message') or "This kind of file can't be sent.",
            'warn': {str(e).lower() for e in data.get('warn_extensions', [])},
        }
    return _rules


def blocked_reason(name, sha256=None, path=None):
    """Why this file may not be sent, or None. Checks type, checksum, and checksum without a copier header."""
    rule = rules()
    if Path(str(name)).suffix.lower() in rule['extensions']:
        return rule['message']
    if sha256 and sha256.lower() in rule['sha256']:
        return rule['message']
    if path:
        size = Path(path).stat().st_size
        if size % 1024 == 512 and size <= 16 * 1024**2 + 512:
            with open(path, 'rb') as source:
                source.seek(512)
                if hashlib.sha256(source.read()).hexdigest() in rule['sha256']:
                    return rule['message']
    return None


def is_program(name):
    return Path(str(name)).suffix.lower() in rules()['warn']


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




# mailbox (small messages through the SplitSync account) ──────────────────

def _mail(method, path, token, body=None, timeout=20, site=None):
    headers = {'User-Agent': account.USER_AGENT, 'Authorization': 'Bearer ' + token,
               'Accept': 'application/json'}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request((site or account.SITE) + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read(1024 * 1024) or b'{}')
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read() or b'{}')
        except ValueError:
            detail = {}
        code = detail.get('error') or detail.get('code')
        if error.code == 401:
            raise AccountError('Your sign-in has ended. Sign in again.', 'expired') from None
        if code == 'mailbox_not_ready' or (error.code in (404, 405, 501) and code in (None, 'not_found')):
            raise SharingUnavailable(NOT_LIVE) from None
        messages = {
            'recipient_not_found': 'No SplitSync account uses that email. Check it with your friend.',
            'rate_limited': 'Too many messages at once. Try again in a few minutes.',
        }
        raise FileError(messages.get(code) or f'The SplitSync service has a problem right now (error {error.code}).') from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise FileError("Can't reach SplitSync. Check your internet connection.") from None


class Mailbox:
    site = None                      # None: the SplitSync site. tools/smoke_test.py points it at a local stand-in.

    def __init__(self, account_):
        self.account = account_

    def token(self):
        if not self.account.signed_in:
            raise FileError('Sign in to your SplitSync account first (login).')
        return self.account._token()

    def post(self, to, kind, body, ttl):
        _mail('POST', '/api/client/mailbox', self.token(), {'to': to, 'kind': kind, 'body': body, 'ttlSeconds': ttl},
              site=self.site)

    def fetch(self):
        reply = _mail('GET', '/api/client/mailbox', self.token(), site=self.site)
        messages = []
        for item in reply.get('messages', []):
            try:
                messages.append({'id': str(item['id']), 'from': str(item['from']['email']).lower(),
                                 'kind': str(item['kind']), 'body': dict(item.get('body') or {})})
            except (KeyError, TypeError, ValueError):
                continue
        return messages

    def ack(self, ids):
        if ids:
            _mail('POST', '/api/client/mailbox/ack', self.token(), {'ids': ids}, site=self.site)


# transfers ────────────────────────────────────────────────────────────────

class Transfers:
    """Offers, downloads and uploads, run on a background asyncio thread.

    State lives in <data>/files/transfers: out/<id>.json for files this player
    sends, in/<id>/state.json plus data.partial for files they receive. Every
    method meant for the UI is safe to call from any thread.
    """
    FAST, ACTIVE, PENDING, IDLE = 1.5, 3, 10, 45     # mailbox poll intervals (seconds)
    RETRY = 20                                      # seconds between connection attempts

    def __init__(self, shelf, account_, report=print):
        self.shelf, self.account, self.report = shelf, account_, report
        self.mailbox = Mailbox(account_)
        self.root = shelf.root/'transfers'
        self.lock = threading.RLock()
        self.loop = None
        self.thread = None
        self.kick = None
        self.waiting = {}            # session -> future for the sender's connection details
        self.tasks = {}              # transfer id -> asyncio task
        self.notes = {}              # transfer id -> what is happening now
        self.progress = {}           # transfer id -> bytes done
        self.unavailable = False
        self.last_connect = 0.0
        self.closing = False

    # state files
    def _out_path(self, tid):
        return self.root/'out'/(tid + '.json')

    def _in_dir(self, tid):
        return self.root/'in'/tid

    def _read_all(self, kind):
        folder = self.root/kind
        if not folder.is_dir():
            return []
        paths = folder.glob('*.json') if kind == 'out' else folder.glob('*/state.json')
        items = []
        for path in paths:
            item = read_json(path, {})
            if TID.match(item.get('id', '')):
                items.append(item)
        return sorted(items, key=lambda item: item.get('created', 0), reverse=True)

    def outgoing(self):
        with self.lock:
            return [dict(t, note=self.notes.get(t['id'], ''), done=self.progress.get(t['id'], t.get('done', 0)))
                    for t in self._read_all('out')]

    def incoming(self):
        with self.lock:
            return [dict(t, note=self.notes.get(t['id'], ''), done=self.progress.get(t['id'], t.get('done', 0)))
                    for t in self._read_all('in')]

    def _get(self, kind, tid):
        path = self._out_path(tid) if kind == 'out' else self._in_dir(tid)/'state.json'
        return read_json(path, {}) if path.is_file() else None

    def _put(self, kind, item):
        with self.lock:
            if kind == 'out':
                atomic_json(self._out_path(item['id']), item)
            else:
                atomic_json(self._in_dir(item['id'])/'state.json', item)

    def _update(self, kind, tid, **changes):
        with self.lock:
            item = self._get(kind, tid)
            if item:
                item.update(changes)
                self._put(kind, item)
            return item

    def find(self, key, kind=None):
        key = str(key or '').strip().lower()
        pool = ([('out', t) for t in self._read_all('out')] if kind != 'in' else []) + \
               ([('in', t) for t in self._read_all('in')] if kind != 'out' else [])
        matches = [p for p in pool if p[1]['id'] == key] or [p for p in pool if len(key) >= 4 and p[1]['id'].startswith(key)]
        if len(matches) != 1:
            raise FileError('No transfer with that id. Type transfers.')
        return matches[0]

    # public actions
    def recipient(self, who):
        """A friend name from the lobby friend list, or an account email."""
        who = str(who or '').strip()
        settings = self.shelf.library.settings
        email = settings.get('friend_accounts', {}).get(who, who)
        if not EMAIL.match(email):
            if who in settings.get('friend_rooms', {}):
                raise FileError(f'Add {who}\'s SplitSync account email first (friend-email "{who}" email).')
            raise FileError('Send to a friend from your lobby friend list, or a SplitSync account email.')
        if self.account.email and email.lower() == self.account.email.lower():
            raise FileError('You cannot send a file to yourself.')
        return email.lower()

    def friend_name(self, email):
        for name, value in self.shelf.library.settings.get('friend_accounts', {}).items():
            if value.lower() == email.lower():
                return name
        return email

    def check_sendable(self, entry):
        path = self.shelf.verify(entry)
        reason = blocked_reason(entry['name'], entry['sha256'], path)
        if reason:
            raise FileError(reason)
        return path

    def send(self, key, who):
        entry = self.shelf.get(key)
        self.check_sendable(entry)
        email = self.recipient(who)
        self.require_engine()
        tid = uuid.uuid4().hex[:16]
        self._put('out', {'id': tid, 'entry': entry['id'], 'name': entry['name'], 'size': entry['size'],
                          'sha256': entry['sha256'], 'to': email, 'status': 'preparing', 'created': int(time.time()),
                          'expires': int(time.time()) + OFFER_DAYS * 86400})
        self._soon(self._offer(tid))
        return {'id': tid, 'to': email, 'name': entry['name']}

    def accept(self, key):
        kind, item = self.find(key, 'in')
        if item['status'] not in ('offered', 'paused'):
            raise FileError('That file is not waiting to be accepted.')
        reason = blocked_reason(item['name'], item['sha256'])
        if reason:
            raise FileError(reason)
        self.require_engine()
        item = self._update('in', item['id'], status='accepted')
        self._soon(self._post_quiet(item['from'], 'file-answer', {'transfer': item['id'], 'accept': True}))
        self._soon(self._start_download(item['id']))
        return item

    def decline(self, key):
        kind, item = self.find(key, 'in')
        self._cancel_task(item['id'])
        self._update('in', item['id'], status='declined')
        (self._in_dir(item['id'])/'data.partial').unlink(missing_ok=True)
        self._soon(self._post_quiet(item['from'], 'file-answer', {'transfer': item['id'], 'accept': False}))
        return item

    def cancel(self, key):
        kind, item = self.find(key, 'out')
        if item['status'] in ('done', 'declined', 'cancelled'):
            raise FileError('That transfer has already ended.')
        self._cancel_task(item['id'])
        self._update('out', item['id'], status='cancelled')
        self._soon(self._post_quiet(item['to'], 'file-cancel', {'transfer': item['id']}))
        return item

    def forget(self, key):
        """Remove a finished, declined or cancelled transfer from the list."""
        kind, item = self.find(key)
        if item['status'] in ('preparing', 'offered', 'accepted', 'sending') and kind == 'out' or \
                item['status'] == 'accepted' and kind == 'in':
            raise FileError('Cancel or decline it first.')
        self._cancel_task(item['id'])
        with self.lock:
            if kind == 'out':
                self._out_path(item['id']).unlink(missing_ok=True)
            else:
                shutil.rmtree(self._in_dir(item['id']), ignore_errors=True)

    # engine thread
    def require_engine(self):
        import p2p
        if not p2p.available():
            raise FileError('Sending files needs the aioice package (pip install -r sidekick/requirements-gui.txt).')
        if not self.account.signed_in:
            raise FileError('Sign in to your SplitSync account first (login).')
        self.start()

    def start(self):
        import p2p
        if self.thread or not p2p.available():
            return
        self.closing = False
        ready = threading.Event()

        def run():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            self.kick = asyncio.Event()
            ready.set()
            self.loop.run_until_complete(self._main())
        self.thread = threading.Thread(target=run, name='splitsync-transfers', daemon=True)
        self.thread.start()
        ready.wait(5)

    def stop(self):
        if not self.thread:
            return
        self.closing = True
        self.loop.call_soon_threadsafe(self.kick.set)
        self.thread.join(10)
        self.thread = None

    def _soon(self, coroutine):
        if not self.loop:
            coroutine.close()
            return
        asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        self.loop.call_soon_threadsafe(self.kick.set)

    def _cancel_task(self, tid):
        task = self.tasks.pop(tid, None)
        if task and self.loop:
            self.loop.call_soon_threadsafe(task.cancel)

    def _note(self, tid, text):
        if self.notes.get(tid) != text:
            _log.info('transfer %s: %s', tid[:8], text)
        self.notes[tid] = text

    async def _io(self, function, *args):
        return await asyncio.get_running_loop().run_in_executor(None, function, *args)

    async def _post_quiet(self, to, kind, body, ttl=OFFER_DAYS * 86400):
        try:
            await self._io(self.mailbox.post, to, kind, body, ttl)
        except (FileError, AccountError) as error:
            _log.warning('mailbox %s message not sent: %s', kind, error)

    def _interval(self):
        if self.waiting:
            return self.FAST
        now = time.time()
        if any(t['status'] == 'sending' for t in self._read_all('out')) or now - self.last_connect < 600 \
                and any(t['status'] in ('offered', 'accepted') for t in self._read_all('out')):
            return self.ACTIVE
        if any(t['status'] in ('offered', 'accepted') for t in self._read_all('out')):
            return self.PENDING
        return self.IDLE

    async def _main(self):
        for item in self._read_all('in'):
            if item['status'] == 'accepted':
                self.tasks[item['id']] = asyncio.create_task(self._download(item['id']))
        for item in self._read_all('out'):
            if item['status'] == 'preparing':
                asyncio.create_task(self._offer(item['id']))
        delay = 0
        while not self.closing:
            try:
                await asyncio.wait_for(self.kick.wait(), delay)
            except asyncio.TimeoutError:
                pass
            self.kick.clear()
            if self.closing:
                break
            if self.account.signed_in:
                try:
                    messages = await self._io(self.mailbox.fetch)
                    self.unavailable = False
                    for message in messages:
                        try:
                            await self._handle(message)
                        except (KeyError, TypeError, ValueError, OSError):
                            pass                 # a malformed message is dropped
                    await self._io(self.mailbox.ack, [m['id'] for m in messages])
                except SharingUnavailable:
                    self.unavailable = True
                except (FileError, AccountError):
                    pass                         # offline: try again later
            self._expire()
            delay = 1800 if self.unavailable else self._interval()
        for task in list(self.tasks.values()):
            task.cancel()
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)

    def _expire(self):
        now = time.time()
        for kind in ('out', 'in'):
            for item in self._read_all(kind):
                if item['status'] in ('preparing', 'offered', 'accepted', 'sending') and item.get('expires', now + 1) < now:
                    self._cancel_task(item['id'])
                    self._update(kind, item['id'], status='expired')
                    if kind == 'in':
                        (self._in_dir(item['id'])/'data.partial').unlink(missing_ok=True)

    async def _handle(self, message):
        kind, body, sender = message['kind'], message['body'], message['from']
        tid = str(body.get('transfer', ''))
        if not TID.match(tid):
            return
        if kind == 'file-offer':
            await self._receive_offer(tid, sender, body)
        elif kind == 'file-answer':
            item = self._get('out', tid)
            if item and item['to'] == sender and item['status'] in ('offered', 'accepted'):
                status = 'accepted' if body.get('accept') else 'declined'
                self._update('out', tid, status=status)
                if status == 'declined':
                    self.report(f"{self.friend_name(sender)} declined {item['name']}.")
        elif kind == 'file-done':
            item = self._get('out', tid)
            if item and item['to'] == sender and item['status'] != 'done':
                self._finish_out(item)
        elif kind == 'file-cancel':
            item = self._get('in', tid)
            if item and item['from'] == sender and item['status'] not in ('done', 'declined'):
                self._cancel_task(tid)
                self._update('in', tid, status='cancelled')
                (self._in_dir(tid)/'data.partial').unlink(missing_ok=True)
                self.report(f"{self.friend_name(sender)} cancelled sending {item['name']}.")
        elif kind == 'p2p-connect':
            self.last_connect = time.time()
            item = self._get('out', tid)
            if not item or item['to'] != sender or item['status'] not in ('offered', 'accepted', 'sending'):
                await self._post_quiet(sender, 'file-cancel', {'transfer': tid})
                return
            old = self.tasks.pop(tid, None)
            if old:
                old.cancel()
            self.tasks[tid] = asyncio.create_task(self._serve(item, str(body.get('session', '')), body.get('desc') or {}))
        elif kind == 'p2p-answer':
            future = self.waiting.get(str(body.get('session', '')))
            if future and not future.done():
                future.set_result(body.get('desc') or {})

    # sending
    async def _offer(self, tid):
        import p2p
        item = self._get('out', tid)
        try:
            entry = self.shelf.get(item['entry'])
            path = self.shelf.path(entry)
            self._note(tid, 'Checking the file…')
            info = await self._io(p2p.manifest, path, entry['size'])
            if info['sha256'] != entry['sha256']:
                raise FileError(f"{entry['name']} changed in the file manager. Remove it and add it again.")
            self._update('out', tid, pieceSize=info['pieceSize'], pieces=info['pieces'])
            await self._io(self.mailbox.post, item['to'], 'file-offer',
                           {'transfer': tid, 'name': item['name'], 'size': item['size'], 'sha256': item['sha256'],
                            'pieceSize': info['pieceSize'], 'pieces': info['pieces'], 'expires': item['expires']},
                           OFFER_DAYS * 86400)
        except SharingUnavailable as error:
            self._update('out', tid, status='failed')
            self._note(tid, str(error))
            self.report(str(error))
            return
        except (FileError, AccountError, OSError) as error:
            self._update('out', tid, status='failed')
            self._note(tid, str(error))
            self.report(f"Couldn't offer {item['name']}: {error}")
            return
        self._update('out', tid, status='offered')
        self._note(tid, f"Waiting for {self.friend_name(item['to'])} to accept")
        self.report(f"Offered {item['name']} to {self.friend_name(item['to'])}. It sends once they accept.")

    async def _serve(self, item, session, remote):
        import p2p
        tid, who = item['id'], self.friend_name(item['to'])
        endpoint = p2p.Endpoint(controlling=False)
        try:
            entry = self.shelf.get(item['entry'])
            path = self.shelf.path(entry)
            desc = await endpoint.gather()
            await self._io(self.mailbox.post, item['to'], 'p2p-answer',
                           {'transfer': tid, 'session': session, 'desc': desc}, 60)
            self._note(tid, f'Connecting to {who}…')
            link = await endpoint.connect(remote, tid)
        except (p2p.LinkError, FileError, AccountError, OSError, asyncio.TimeoutError) as error:
            await endpoint.close()
            self._note(tid, f"Couldn't connect to {who} yet; tries again automatically")
            return
        self._update('out', tid, status='sending')
        self._note(tid, f'Sending directly to {who}')
        try:
            await p2p.serve(link, path, {'size': item['size'], 'pieceSize': item['pieceSize'],
                                         'pieces': item['pieces']})
            self._finish_out(self._get('out', tid))
        except p2p.LinkError:
            self._note(tid, f'Connection to {who} lost; continues when they reconnect')
            self._update('out', tid, status='accepted')
        finally:
            await link.close()
            if self.tasks.get(tid) is asyncio.current_task():
                self.tasks.pop(tid, None)

    def _finish_out(self, item):
        if item and item['status'] != 'done':
            self._update('out', item['id'], status='done', done=item['size'])
            self.progress.pop(item['id'], None)
            self._note(item['id'], '')
            self.report(f"{self.friend_name(item['to'])} received {item['name']}.")

    # receiving
    async def _receive_offer(self, tid, sender, body):
        if self._get('in', tid):
            return
        name = safe_name(body['name'])
        size, sha, piece = int(body['size']), str(body['sha256']).lower(), int(body['pieceSize'])
        pieces = [str(p).lower() for p in body['pieces']]
        valid = (0 < size <= MAX_LOCAL and HEX64.match(sha) and piece >= 1024 and
                 len(pieces) == (size + piece - 1) // piece and all(HEX32.match(p) for p in pieces))
        if not valid or blocked_reason(name, sha):
            await self._post_quiet(sender, 'file-answer', {'transfer': tid, 'accept': False})
            return
        self._in_dir(tid).mkdir(parents=True, exist_ok=True)
        self._put('in', {'id': tid, 'from': sender, 'name': name, 'size': size, 'sha256': sha, 'pieceSize': piece,
                         'pieces': pieces, 'have': [], 'status': 'offered', 'created': int(time.time()),
                         'expires': min(int(body.get('expires') or 0) or time.time() + OFFER_DAYS * 86400,
                                        time.time() + OFFER_DAYS * 86400)})
        warn = ' It is a program: only accept it if you trust them.' if is_program(name) else ''
        self.report(f"{self.friend_name(sender)} wants to send you {name} ({describe_size(size)}). "
                    f"Accept it in Files → Transfers (terminal: transfers).{warn}")

    async def _start_download(self, tid):
        if tid not in self.tasks:
            self.tasks[tid] = asyncio.create_task(self._download(tid))

    async def _download(self, tid):
        """Keep trying until the file is complete, the sender cancels, or the player declines."""
        import p2p
        failures = 0
        try:
            while True:
                item = self._get('in', tid)
                if not item or item['status'] != 'accepted':
                    return
                who = self.friend_name(item['from'])
                try:
                    finished = await self._attempt(item, who)
                except p2p.LinkError as error:
                    finished = False
                    failures += 1
                    self._note(tid, f'{error} Retrying…' if failures < 3 else
                               f"Can't connect directly to {who}. Both networks may block direct "
                               'connections; still retrying.')
                except (FileError, AccountError, OSError):
                    finished = False
                    self._note(tid, f'Waiting for {who} to come online')
                if finished:
                    return
                await asyncio.sleep(self.RETRY if failures < 3 else self.RETRY * 3)
        finally:
            if self.tasks.get(tid) is asyncio.current_task():
                self.tasks.pop(tid, None)

    async def _attempt(self, item, who):
        import p2p
        tid = item['id']
        endpoint = p2p.Endpoint(controlling=True)
        session = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        try:
            self._note(tid, f'Looking for {who}…')
            desc = await endpoint.gather()
            self.waiting[session] = future
            await self._io(self.mailbox.post, item['from'], 'p2p-connect',
                           {'transfer': tid, 'session': session, 'desc': desc}, 45)
            self.kick.set()
            try:
                remote = await asyncio.wait_for(future, 40)
            except asyncio.TimeoutError:
                self._note(tid, f'Waiting for {who} to come online')
                await endpoint.close()
                return False
        except BaseException:
            await endpoint.close()
            raise
        finally:
            self.waiting.pop(session, None)
        self._note(tid, f'Connecting to {who}…')
        link = await endpoint.connect(remote, tid)
        self._note(tid, f'Receiving directly from {who}')
        have = set(item['have'])
        partial = self._in_dir(tid)/'data.partial'
        if not partial.exists():
            partial.touch()
        info = {'size': item['size'], 'pieceSize': item['pieceSize'], 'pieces': item['pieces']}
        try:
            with open(partial, 'r+b') as out:
                def write_piece(index, data):
                    out.seek(index * item['pieceSize'])
                    out.write(data)
                    out.flush()
                    os.fsync(out.fileno())
                    self._update('in', tid, have=sorted(have | {index}))

                def progress(done):
                    self.progress[tid] = done
                await p2p.fetch(link, info, have, write_piece, progress)
        finally:
            await link.close()
        self._note(tid, 'Checking the file…')
        digest = await self._io(file_sha256, partial)
        if digest != item['sha256'] or partial.stat().st_size != item['size']:
            partial.unlink(missing_ok=True)
            self._update('in', tid, have=[])
            raise p2p.LinkError('The finished file did not match; starting it again.')
        entry = await self._io(self.shelf.adopt, partial, item['name'], item['size'], item['sha256'], item['from'])
        self._update('in', tid, status='done', have=[], entry=entry['id'], done=item['size'])
        self.progress.pop(tid, None)
        self._note(tid, '')
        await self._post_quiet(item['from'], 'file-done', {'transfer': tid})
        self.report(f"Received {item['name']} from {who}. It's in Files; it was checked but not opened.")
        return True
