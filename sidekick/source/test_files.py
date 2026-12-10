"""File manager, blocked-file rules, and direct transfers between two launchers.

Two real transfer engines run in this process and connect with ICE over the
local network stack. The SplitSync mailbox is a local stand-in (FakeMailbox)
for the proposed /api/client/mailbox contract. test_nat.py runs the same flow
across two simulated home routers.
"""
import hashlib
import itertools
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import account
import files
import logs
import p2p
from files import FileError, FileShelf, Transfers, blocked_reason, is_program, rules, safe_name
from library import Library

SENDER, RECEIVER = 'a1' * 32, 'b2' * 32
USERS = {SENDER: 'sender@example.com', RECEIVER: 'friend@example.com'}


class FakeMailbox(BaseHTTPRequestHandler):
    """Stand-in for the site's mailbox: per-account messages with a lifetime."""
    live = True
    messages = []
    counter = itertools.count(1)
    lock = threading.Lock()
    users = USERS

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
        return self.users.get(value[7:]) if value.startswith('Bearer ') else None

    def guard(self):
        if not FakeMailbox.live:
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
        with FakeMailbox.lock:
            if self.path == '/api/client/mailbox':
                if body['to'] not in self.users.values():
                    return self.reply(404, {'error': 'recipient_not_found'})
                assert len(json.dumps(body['body'])) <= 64 * 1024, 'message over 64 KB'
                FakeMailbox.messages.append({'id': str(next(FakeMailbox.counter)), 'to': body['to'], 'from': user,
                                             'kind': body['kind'], 'body': body['body'],
                                             'expires': time.time() + body['ttlSeconds']})
                return self.reply(201, {'ok': True})
            if self.path == '/api/client/mailbox/ack':
                FakeMailbox.messages = [m for m in FakeMailbox.messages
                                        if not (m['to'] == user and m['id'] in body['ids'])]
                return self.reply(200, {'ok': True})
        self.reply(404, {'error': 'not_found'})

    def do_GET(self):
        user = self.guard()
        if not user:
            return
        with FakeMailbox.lock:
            mine = [{'id': m['id'], 'from': {'email': m['from']}, 'kind': m['kind'], 'body': m['body']}
                    for m in FakeMailbox.messages if m['to'] == user and m['expires'] > time.time()]
        self.reply(200, {'messages': mine})


class Person:
    """A signed-in account without touching the OS keychain."""

    def __init__(self, token, email=None):
        self.token, self.email, self.signed_in = token, email or USERS[token], True

    def _token(self):
        return self.token


def wait_until(condition, timeout=60, what='condition'):
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError('timed out waiting for ' + what)


def fast(engine):
    engine.FAST = engine.ACTIVE = engine.PENDING = 0.2
    engine.IDLE = 0.4
    return engine


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['SPLITSYNC_STUN'] = 'none'
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeMailbox)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.saved_site = account.SITE
        account.SITE = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        account.SITE = cls.saved_site
        cls.server.shutdown()

    def setUp(self):
        FakeMailbox.live, FakeMailbox.messages = True, []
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
        self.lines = []
        self.engines = []

    def engine(self, side):
        shelf, token = (self.out, SENDER) if side == 'sender' else (self.inn, RECEIVER)
        engine = fast(Transfers(shelf, Person(token), lambda text: self.lines.append(f'{side}: {text}')))
        self.engines.append(engine)
        return engine

    def tearDown(self):
        for engine in self.engines:
            engine.stop()
        self.temp.cleanup()

    def make(self, name, data):
        path = self.pc/name
        path.write_bytes(data)
        return path


class ShelfTest(Base):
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


class RulesTest(Base):
    def test_config_file_is_read(self):
        data = json.loads(files.RULES_PATH.read_text('utf-8'))
        self.assertEqual(rules()['extensions'], set(data['blocked_extensions']))
        self.assertEqual(rules()['sha256'], set(data['blocked_sha256']))
        self.assertIn('9b4957466798bbdb5b43a450bbb60b2591ae81d95b891430f62d53ca62e8bc7b', rules()['sha256'])

    def test_blocked_by_type_checksum_and_header(self):
        self.assertTrue(blocked_reason('game.SFC'))
        self.assertIsNone(blocked_reason('photo.png'))
        data = b'pretend rom' * 100
        digest = hashlib.sha256(data).hexdigest()
        rules()['sha256'].add(digest)
        try:
            self.assertTrue(blocked_reason('picture.png', digest))
            headed = self.make('headed.dat', b'\0' * 512 + data + b'\0' * (1024 - len(data) % 1024))
            rules()['sha256'].add(hashlib.sha256(headed.read_bytes()[512:]).hexdigest())
            self.assertTrue(blocked_reason('headed.dat', 'f' * 64, headed))
        finally:
            files._rules = None
        self.assertTrue(is_program('setup.EXE'))
        self.assertFalse(is_program('notes.txt'))

    def test_adding_to_the_config_blocks_more(self):
        saved = files.RULES_PATH
        custom = self.pc/'rules.json'
        custom.write_text(json.dumps({'blocked_extensions': ['.iso'], 'blocked_sha256': {}}))
        files.RULES_PATH, files._rules = custom, None
        try:
            self.assertTrue(blocked_reason('disc.iso'))
            self.assertIsNone(blocked_reason('game.sfc'))
        finally:
            files.RULES_PATH, files._rules = saved, None


class TransferTest(Base):
    def offer(self, sender, receiver, data, name='level pack.zip'):
        entry = self.out.add(self.make(name, data))
        sent = sender.send(entry['id'], 'Sam')
        wait_until(lambda: receiver.incoming(), 30, 'the offer')
        return entry, sent, receiver.incoming()[0]

    def test_send_accept_round_trip(self):
        sender, receiver = self.engine('sender'), self.engine('receiver')
        sender.start(), receiver.start()
        data = os.urandom(3 * 1024 * 1024 + 777)
        entry, sent, offer = self.offer(sender, receiver, data)
        self.assertEqual((offer['name'], offer['from'], offer['status']), ('level pack.zip', 'sender@example.com', 'offered'))
        receiver.accept(offer['id'][:6])
        wait_until(lambda: receiver.incoming()[0]['status'] == 'done', 60, 'the download')
        got = self.inn.get(receiver.incoming()[0]['entry'])
        self.assertEqual(self.inn.path(got).read_bytes(), data)
        self.assertEqual((got['origin'], got['from']), ('received', 'sender@example.com'))
        wait_until(lambda: sender.outgoing()[0]['status'] == 'done', 10, 'the sender to see it finish')
        self.assertTrue(any('received level pack.zip' in line for line in self.lines))
        self.assertFalse((receiver.root/'in'/offer['id']/'data.partial').exists())

    def test_receiver_closes_and_resumes(self):
        sender, receiver = self.engine('sender'), self.engine('receiver')
        sender.start(), receiver.start()
        data = os.urandom(40 * 1024 * 1024)
        entry, sent, offer = self.offer(sender, receiver, data)
        receiver.accept(offer['id'])
        wait_until(lambda: len(receiver.incoming()[0]['have']) >= 3, 60, 'some pieces')
        receiver.stop()                                    # launcher closed mid-transfer
        kept = len(receiver.incoming()[0]['have'])
        self.assertGreater(kept, 2)
        self.assertLess(kept, 40)
        again = self.engine('receiver')                    # launcher opened again
        self.assertEqual(again.incoming()[0]['status'], 'accepted')
        again.start()
        wait_until(lambda: again.incoming()[0]['status'] == 'done', 90, 'the resumed download')
        got = self.inn.get(again.incoming()[0]['entry'])
        self.assertEqual(hashlib.sha256(self.inn.path(got).read_bytes()).digest(), hashlib.sha256(data).digest())

    def test_sender_closes_and_resumes(self):
        p2p_idle, p2p.IDLE_TIMEOUT = p2p.IDLE_TIMEOUT, 3
        retry, Transfers.RETRY = Transfers.RETRY, 1
        try:
            sender, receiver = self.engine('sender'), self.engine('receiver')
            sender.start(), receiver.start()
            data = os.urandom(40 * 1024 * 1024)
            entry, sent, offer = self.offer(sender, receiver, data)
            receiver.accept(offer['id'])
            wait_until(lambda: len(receiver.incoming()[0]['have']) >= 3, 60, 'some pieces')
            sender.stop()                                  # the friend closes their launcher
            time.sleep(4)
            self.assertEqual(receiver.incoming()[0]['status'], 'accepted')
            back = self.engine('sender')                   # and opens it again later
            back.start()
            wait_until(lambda: receiver.incoming()[0]['status'] == 'done', 120, 'the resumed download')
            got = self.inn.get(receiver.incoming()[0]['entry'])
            self.assertEqual(self.inn.path(got).read_bytes(), data)
        finally:
            p2p.IDLE_TIMEOUT, Transfers.RETRY = p2p_idle, retry

    def test_decline_and_cancel(self):
        sender, receiver = self.engine('sender'), self.engine('receiver')
        sender.start(), receiver.start()
        entry, sent, offer = self.offer(sender, receiver, b'x' * 5000)
        receiver.decline(offer['id'])
        wait_until(lambda: sender.outgoing()[0]['status'] == 'declined', 10, 'the decline')
        second = self.out.add(self.make('b.txt', b'y'))
        sent = sender.send(second['id'], 'Sam')
        wait_until(lambda: any(i['name'] == 'b.txt' for i in receiver.incoming()), 10, 'the second offer')
        sender.cancel(sent['id'])
        wait_until(lambda: next(i for i in receiver.incoming() if i['name'] == 'b.txt')['status'] == 'cancelled',
                   10, 'the cancel')

    def test_refusals(self):
        sender = self.engine('sender')
        entry = self.out.add(self.make('a.txt', b'x'))
        with self.assertRaisesRegex(FileError, 'yourself'):
            sender.send(entry['id'], 'sender@example.com')
        self.sender.settings['friend_rooms']['Lee'] = 'lees room'
        with self.assertRaisesRegex(FileError, 'email first'):
            sender.send(entry['id'], 'Lee')
        rom = self.out.add(self.make('game.sfc', b'\0' * 1024))
        with self.assertRaisesRegex(FileError, 'ROM'):
            sender.send(rom['id'], 'Sam')
        sender.start()
        sent = sender.send(entry['id'], 'nobody@example.com')
        wait_until(lambda: sender.outgoing()[0]['status'] == 'failed', 10, 'the failure')
        self.assertIn('No SplitSync account', sender.outgoing()[0]['note'])

    def test_receiver_refuses_blocked_offer(self):
        receiver = self.engine('receiver')
        receiver.start()
        FakeMailbox.messages.append({'id': '999', 'to': 'friend@example.com', 'from': 'sender@example.com',
                                     'kind': 'file-offer', 'expires': time.time() + 60,
                                     'body': {'transfer': 'ab' * 8, 'name': 'game.smc', 'size': 10, 'sha256': 'a' * 64,
                                              'pieceSize': 1048576, 'pieces': ['b' * 32]}})
        wait_until(lambda: any(m['kind'] == 'file-answer' for m in FakeMailbox.messages), 10, 'the refusal')
        self.assertEqual(receiver.incoming(), [])

    def test_service_not_live(self):
        FakeMailbox.live = False
        sender = self.engine('sender')
        sender.start()
        entry = self.out.add(self.make('a.txt', b'x'))
        sender.send(entry['id'], 'Sam')
        wait_until(lambda: sender.outgoing()[0]['status'] == 'failed', 10, 'the failure')
        self.assertTrue(sender.unavailable)
        self.assertEqual(len(self.out.entries()), 1)     # local file manager unaffected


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
            terminal.execute('transfers')
            self.assertEqual(lines[-1], 'No transfers.')
            terminal.execute('friend-remove', ['Sam'])
            self.assertEqual(terminal.library.settings['friend_accounts'], {})
            terminal.execute('file-export', [entry['id'], str(root)])
            self.assertEqual((root/'renamed.txt').read_text(), 'hi')
            terminal.execute('file-remove', [entry['id']])
            self.assertEqual(terminal.shelf.entries(), [])
            terminal.transfers.stop()
            terminal.pool.shutdown(wait=False, cancel_futures=True)
            logs.close(root/'data')


if __name__ == '__main__':
    unittest.main()
