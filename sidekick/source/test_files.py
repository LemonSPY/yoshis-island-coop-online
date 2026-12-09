"""File manager and friend file sharing against a local stand-in for the SplitSync API."""
import hashlib
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import account
import files
from files import FileDrops, FileError, FileShelf, SharingUnavailable, is_game_image, safe_name
from library import GAMES, Library

SENDER, RECEIVER = 'a1' * 32, 'b2' * 32
USERS = {SENDER: 'sender@example.com', RECEIVER: 'friend@example.com'}


class FakeSite(BaseHTTPRequestHandler):
    live = True
    corrupt = False
    drops = {}

    def log_message(self, *args):
        pass

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def user(self):
        value = self.headers.get('Authorization', '')
        return USERS.get(value[7:]) if value.startswith('Bearer ') else None

    def guard(self):
        if not FakeSite.live:
            self.reply(404, {})
            return None
        user = self.user()
        if not user:
            self.reply(401, {'error': 'unauthorized'})
        return user

    def do_POST(self):
        user = self.guard()
        if not user:
            return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path != '/api/client/files':
            return self.reply(404, {'error': 'not_found'})
        if body['to'] not in USERS.values():
            return self.reply(404, {'error': 'recipient_not_found'})
        if body['size'] > files.MAX_SEND:
            return self.reply(413, {'error': 'file_too_large'})
        drop = 'drop' + str(len(FakeSite.drops) + 1).zfill(4)
        FakeSite.drops[drop] = dict(body, sender=user, data=None)
        self.reply(201, {'id': drop, 'expiresAt': int(time.time()) + 7 * 86400})

    def do_PUT(self):
        user = self.guard()
        if not user:
            return
        drop = FakeSite.drops.get(self.path.split('/')[4])
        data = self.rfile.read(int(self.headers['Content-Length']))
        if not drop or drop['sender'] != user:
            return self.reply(404, {'error': 'drop_not_found'})
        if hashlib.sha256(data).hexdigest() != drop['sha256'] or len(data) != drop['size']:
            return self.reply(422, {'error': 'hash_mismatch'})
        drop['data'] = data
        self.reply(200, {'ok': True})

    def do_GET(self):
        user = self.guard()
        if not user:
            return
        if self.path == '/api/client/files/inbox':
            waiting = [{'id': key, 'name': d['name'], 'size': d['size'], 'sha256': d['sha256'],
                        'from': {'email': d['sender']}, 'sentAt': 0, 'expiresAt': 0}
                       for key, d in FakeSite.drops.items() if d['to'] == user and d['data'] is not None]
            return self.reply(200, {'files': waiting})
        drop = FakeSite.drops.get(self.path.split('/')[4])
        if not drop or drop['to'] != user or drop['data'] is None:
            return self.reply(404, {'error': 'drop_not_found'})
        data = drop['data'][:-1] + b'X' if FakeSite.corrupt else drop['data']
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_DELETE(self):
        user = self.guard()
        if not user:
            return
        key = self.path.split('/')[4]
        drop = FakeSite.drops.get(key)
        if not drop or user not in (drop['to'], drop['sender']):
            return self.reply(404, {'error': 'drop_not_found'})
        del FakeSite.drops[key]
        self.reply(200, {'ok': True})


class Person:
    """A signed-in account without touching the OS keychain."""

    def __init__(self, token):
        self.token, self.email, self.signed_in = token, USERS[token], True

    def _token(self):
        return self.token


class FilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeSite)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.saved_site = account.SITE
        account.SITE = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        account.SITE = cls.saved_site
        cls.server.shutdown()

    def setUp(self):
        FakeSite.live, FakeSite.corrupt, FakeSite.drops = True, False, {}
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.pc = root/'pc'
        self.pc.mkdir()
        self.sender = Library(root/'sender')
        self.sender.settings['friend_rooms'] = {'Sam': 'sams island'}
        self.sender.settings['friend_accounts'] = {'Sam': 'friend@example.com'}
        self.receiver = Library(root/'receiver')
        self.out = FileShelf(self.sender)
        self.inn = FileShelf(self.receiver)
        self.send = FileDrops(self.out, Person(SENDER))
        self.recv = FileDrops(self.inn, Person(RECEIVER))

    def tearDown(self):
        self.temp.cleanup()

    def make(self, name, data):
        path = self.pc/name
        path.write_bytes(data)
        return path

    def test_add_copies_and_leaves_original(self):
        original = self.make('notes.txt', b'hello')
        entry = self.out.add(original)
        self.assertEqual(original.read_bytes(), b'hello')
        self.assertEqual(self.out.path(entry).read_bytes(), b'hello')
        self.assertEqual(entry['sha256'], hashlib.sha256(b'hello').hexdigest())
        self.assertEqual([e['id'] for e in FileShelf(self.sender).entries()], [entry['id']])

    def test_rename_remove_export(self):
        entry = self.out.add(self.make('a.txt', b'1'))
        self.assertEqual(self.out.rename(entry['id'], '../../evil.txt'), 'evil.txt')
        self.assertTrue((self.out.store/entry['id']/'evil.txt').is_file())
        first = self.out.export(entry['id'][:6], self.pc)
        second = self.out.export(entry['id'], self.pc)
        self.assertEqual((first.name, second.name), ('evil.txt', 'evil (2).txt'))
        self.out.remove(entry['id'])
        self.assertEqual(self.out.entries(), [])
        self.assertFalse((self.out.store/entry['id']).exists())
        self.assertTrue(first.is_file())     # exported copies stay

    def test_damaged_file_is_not_exported(self):
        entry = self.out.add(self.make('a.txt', b'good'))
        self.out.path(entry).write_bytes(b'bad!')
        with self.assertRaisesRegex(FileError, 'damaged'):
            self.out.export(entry['id'], self.pc)

    def test_safe_names(self):
        self.assertEqual(safe_name('C:\\x\\CON.txt'), '_CON.txt')
        self.assertEqual(safe_name('a<b>?.txt. '), 'a_b__.txt')
        self.assertEqual(safe_name(''), 'file')
        self.assertLessEqual(len(safe_name('x' * 300 + '.zip')), 120)

    def test_send_accept_round_trip(self):
        data = bytes(range(256)) * 9000          # > 2 MB, several chunks
        entry = self.out.add(self.make('level pack.zip', data))
        seen = []
        sent = self.send.send(entry['id'], 'Sam', lambda done, total: seen.append((done, total)))
        self.assertEqual(sent['to'], 'friend@example.com')
        self.assertEqual(seen[-1], (len(data), len(data)))
        waiting = self.recv.inbox()
        self.assertEqual([(d['name'], d['from']) for d in waiting], [('level pack.zip', 'sender@example.com')])
        got = self.recv.accept(waiting[0]['id'])
        self.assertEqual(self.inn.path(got).read_bytes(), data)
        self.assertEqual((got['origin'], got['from']), ('received', 'sender@example.com'))
        self.assertEqual(self.recv.inbox(), [])         # removed from the service once accepted
        self.assertEqual(list(self.inn.incoming().iterdir()), [])

    def test_corrupt_download_is_discarded(self):
        entry = self.out.add(self.make('a.bin', b'x' * 5000))
        self.send.send(entry['id'], 'friend@example.com')
        drop = self.recv.inbox()[0]
        FakeSite.corrupt = True
        with self.assertRaisesRegex(FileError, 'did not match'):
            self.recv.accept(drop['id'])
        self.assertEqual(self.inn.entries(), [])
        self.assertEqual(list(self.inn.incoming().iterdir()), [])
        self.assertEqual(len(self.recv.inbox()), 1)     # still waiting; can retry

    def test_decline(self):
        entry = self.out.add(self.make('a.txt', b'x'))
        self.send.send(entry['id'], 'Sam')
        self.recv.decline(self.recv.inbox()[0]['id'])
        self.assertEqual(self.recv.inbox(), [])
        self.assertEqual(self.inn.entries(), [])

    def test_refusals(self):
        entry = self.out.add(self.make('a.txt', b'x'))
        with self.assertRaisesRegex(FileError, 'yourself'):
            self.send.send(entry['id'], 'sender@example.com')
        with self.assertRaisesRegex(FileError, 'No SplitSync account'):
            self.send.send(entry['id'], 'nobody@example.com')
        self.sender.settings['friend_rooms']['Lee'] = 'lees room'
        with self.assertRaisesRegex(FileError, 'email first'):
            self.send.send(entry['id'], 'Lee')
        rom = self.out.add(self.make('game.sfc', b'\0' * 1024))
        with self.assertRaisesRegex(FileError, 'ROM'):
            self.send.send(rom['id'], 'Sam')
        old = files.MAX_SEND
        files.MAX_SEND = 0
        try:
            with self.assertRaisesRegex(FileError, 'up to'):
                self.send.send(entry['id'], 'Sam')
        finally:
            files.MAX_SEND = old
        self.assertEqual(FakeSite.drops, {})

    def test_renamed_rom_is_still_refused(self):
        data = b'rom data'
        path = self.make('totally-a-picture.png', data)
        original = GAMES['yoshi']['rom_hash']
        GAMES['yoshi']['rom_hash'] = hashlib.sha256(data).hexdigest()
        try:
            self.assertTrue(is_game_image(path))
            headed = self.make('headed.dat', b'\0' * 512 + data + b'\0' * (1024 - len(data)))
            GAMES['yoshi']['rom_hash'] = hashlib.sha256(headed.read_bytes()[512:]).hexdigest()
            self.assertTrue(is_game_image(headed))
        finally:
            GAMES['yoshi']['rom_hash'] = original
        self.assertFalse(is_game_image(self.make('photo.png', b'png')))

    def test_service_not_live(self):
        FakeSite.live = False
        entry = self.out.add(self.make('a.txt', b'x'))
        with self.assertRaises(SharingUnavailable):
            self.send.send(entry['id'], 'Sam')
        with self.assertRaises(SharingUnavailable):
            self.recv.inbox()
        self.assertTrue(self.recv.unavailable)
        self.assertEqual(len(self.out.entries()), 1)     # local file manager unaffected

    def test_offline(self):
        entry = self.out.add(self.make('a.txt', b'x'))
        saved = account.SITE
        account.SITE = 'http://127.0.0.1:9'
        try:
            with self.assertRaisesRegex(FileError, "Can't reach"):
                self.send.send(entry['id'], 'Sam')
        finally:
            account.SITE = saved


class TerminalFilesTest(unittest.TestCase):
    def test_terminal_commands(self):
        from main import Terminal
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'doc.txt').write_text('hi')
            lines = []
            terminal = Terminal(Library(root/'data'), lines.append)
            terminal.execute('file-add', [str(root/'doc.txt')])
            entry = terminal.shelf.entries()[0]
            terminal.execute('file-rename', [entry['id'], 'renamed.txt'])
            terminal.execute('files')
            self.assertIn('renamed.txt', lines[-1])
            terminal.execute('friend-add', ['Sam', 'sams island', 'friend@example.com'])
            self.assertEqual(terminal.library.settings['friend_accounts'], {'Sam': 'friend@example.com'})
            terminal.execute('friend-remove', ['Sam'])
            self.assertEqual(terminal.library.settings['friend_accounts'], {})
            terminal.execute('file-export', [entry['id'], str(root)])
            self.assertEqual((root/'renamed.txt').read_text(), 'hi')
            terminal.execute('file-remove', [entry['id']])
            self.assertEqual(terminal.shelf.entries(), [])
            terminal.pool.shutdown(wait=False, cancel_futures=True)


if __name__ == '__main__':
    unittest.main()
