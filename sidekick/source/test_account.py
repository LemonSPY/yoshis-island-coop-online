"""Account sign-in against a local stand-in for the SplitSync client API."""
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import logs
import account
from account import Account, AccountError
from library import Library

TOKEN = 'ab' * 32


PNG = b'\x89PNG\r\n\x1a\n' + b'test'
WEBP = b'RIFF\x04\x00\x00\x00WEBPtest'


class FakeSite(BaseHTTPRequestHandler):
    mode = 'ok'            # ok | wrong | limited | broken
    tokens = set()
    seen = []
    device_script = []
    device_url = None

    def log_message(self, *args):
        pass

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def bearer(self):
        value = self.headers.get('Authorization', '')
        return value[7:] if value.startswith('Bearer ') else None

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        FakeSite.seen.append((self.path, body, dict(self.headers)))
        if self.path == '/api/client/signup':
            if self.mode == 'limited':
                return self.reply(429, {'error': 'rate_limited', 'retryAfterSeconds': 600})
            if self.mode == 'taken':
                return self.reply(409, {'error': 'email_registered'})
            if self.mode == 'wrong':
                return self.reply(400, {'error': 'invalid_signup'})
            FakeSite.tokens.add(TOKEN)
            return self.reply(201, {'token': TOKEN, 'expiresAt': int(time.time()) + 30 * 86400,
                                    'user': {'id': 'u2', 'email': body['email'].lower()}})
        if self.path == '/api/client/login':
            if self.mode == 'broken':
                return self.reply(500, {})
            if self.mode == 'limited':
                return self.reply(429, {'error': 'rate_limited', 'retryAfterSeconds': 600})
            if self.mode == 'wrong' or body.get('password') != 'correct horse battery':
                return self.reply(401, {'error': 'invalid_credentials'})
            FakeSite.tokens.add(TOKEN)
            return self.reply(200, {'token': TOKEN, 'expiresAt': int(time.time()) + 30 * 86400,
                                    'user': {'id': 'u1', 'email': body['email'].lower()}})
        if self.path == '/api/client/device/start':
            host = self.headers['Host']
            url = FakeSite.device_url or f'http://{host}/connect'
            return self.reply(201, {'deviceCode': 'secret-device', 'userCode': 'ABCD-EFGH',
                                    'verificationUrl': url, 'expiresAt': int(time.time()) + 600,
                                    'intervalSeconds': 1})
        if self.path == '/api/client/device/poll':
            assert body['deviceCode'] == 'secret-device'
            status, reply = FakeSite.device_script.pop(0)
            if status == 200:
                FakeSite.tokens.add(TOKEN)
            return self.reply(status, reply)
        if self.path == '/api/client/logout':
            FakeSite.tokens.discard(self.bearer())
            return self.reply(200, {'ok': True})
        self.reply(404, {})

    def do_GET(self):
        if self.path.startswith('/avatars/'):               # public, like the real site
            self.send_response(200)
            self.send_header('Content-Length', str(len(WEBP)))
            self.end_headers()
            return self.wfile.write(WEBP)
        if self.path.startswith('/api/client/username-available') and self.bearer() in FakeSite.tokens:
            name = self.path.partition('u=')[2]
            if name == 'taken':
                return self.reply(200, {'available': False, 'reason': 'taken'})
            if name == 'a':
                return self.reply(200, {'available': False, 'reason': 'invalid_username'})
            return self.reply(200, {'available': True})
        if self.path == '/api/client/me' and self.bearer() in FakeSite.tokens:
            return self.reply(200, {'user': {'id': 'u1', 'email': 'player@example.com', **FakeSite.profile}})
        self.reply(401, {'error': 'unauthorized'})

    def do_PATCH(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        FakeSite.seen.append((self.path, body, dict(self.headers)))
        if self.bearer() not in FakeSite.tokens:
            return self.reply(401, {'error': 'unauthorized'})
        if body.get('username') == 'taken':
            return self.reply(409, {'error': 'username_taken'})
        if body.get('username') == 'a':
            return self.reply(400, {'error': 'invalid_username'})
        FakeSite.profile.update(body)
        self.reply(200, {'user': {'id': 'u1', 'email': 'player@example.com', **FakeSite.profile}})

    def do_PUT(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        FakeSite.seen.append((self.path, body, dict(self.headers)))
        if self.bearer() not in FakeSite.tokens:
            return self.reply(401, {'error': 'unauthorized'})
        FakeSite.profile['avatarUrl'] = '/avatars/u1.webp'
        self.reply(200, {'avatarUrl': '/avatars/u1.webp'})


class AccountTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeSite)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.site = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        account.SITE = self.site
        FakeSite.mode = 'ok'
        FakeSite.tokens = set()
        FakeSite.seen = []
        FakeSite.device_url = None
        FakeSite.profile = {}
        self.temp = tempfile.TemporaryDirectory()
        self.library = Library(self.temp.name)
        self.account = Account(self.library)

    def tearDown(self):
        self.account.store.clear()
        logs.close(self.temp.name)
        self.temp.cleanup()

    def test_sign_in_stores_token_protected_and_never_in_settings(self):
        self.assertFalse(self.account.signed_in)
        self.assertEqual(self.account.login('Player@Example.com', 'correct horse battery'), 'player@example.com')
        settings = (Path(self.temp.name)/'settings.json').read_text()
        self.assertNotIn(TOKEN, settings)
        self.assertNotIn('correct horse battery', settings)
        if self.account.store.available and account.os.name == 'nt':
            self.assertNotIn(TOKEN.encode(), (Path(self.temp.name)/'account.token').read_bytes())
        self.assertTrue(Account(self.library).signed_in)            # survives a restart
        self.assertTrue(Account(self.library).verify())
        path, body, headers = FakeSite.seen[0]
        self.assertTrue(body['deviceName'].startswith('SplitSync on'))
        self.assertTrue(headers['User-Agent'].startswith('SplitSync/'))

    def test_sign_up_creates_the_account_and_signs_in(self):
        self.assertEqual(self.account.signup(' New@Example.com ', 'correct horse battery', True), 'new@example.com')
        self.assertTrue(Account(self.library).signed_in)
        settings = (Path(self.temp.name)/'settings.json').read_text()
        self.assertNotIn(TOKEN, settings)
        self.assertNotIn('correct horse battery', settings)
        path, body, headers = FakeSite.seen[0]
        self.assertEqual(path, '/api/client/signup')
        self.assertEqual(body['email'], 'New@Example.com')
        self.assertIs(body['ageConfirmed'], True)
        self.assertTrue(body['deviceName'].startswith('SplitSync on'))

    def test_sign_up_refusals(self):
        for email, password, age in (('nobody', 'correct horse battery', True),
                                     ('a@example.com', 'short', True),
                                     ('a@example.com', 'x' * 129, True),
                                     ('a@example.com', 'correct horse battery', False)):
            with self.assertRaises(AccountError):
                self.account.signup(email, password, age)
        self.assertEqual(FakeSite.seen, [])                        # nothing was sent
        cases = {'taken': ('credentials', 'already has an account'),
                 'wrong': ('credentials', '12 to 128'),
                 'limited': ('rate_limited', 'Too many sign-up attempts. Try again in 10 min')}
        for mode, (kind, text) in cases.items():
            FakeSite.mode = mode
            with self.assertRaises(AccountError) as caught:
                self.account.signup('a@example.com', 'correct horse battery', True)
            self.assertEqual(caught.exception.kind, kind)
            self.assertIn(text, str(caught.exception))
        self.assertFalse(self.account.signed_in)

    def test_profile_is_checked_saved_and_kept_for_offline(self):
        self.account.login('player@example.com', 'correct horse battery')
        self.assertEqual(self.account.username_available(' @Luigi '), (True, '@luigi is available.'))
        self.assertEqual(self.account.username_available('taken'), (False, 'That username is taken.'))
        self.assertEqual(self.account.username_available('a'), (False, "That username isn't allowed."))
        self.account.update_profile(' Lou ', '@Luigi')
        self.assertEqual(FakeSite.seen[-1][1], {'displayName': 'Lou', 'username': 'luigi'})
        self.account.set_avatar(PNG)
        self.assertEqual(FakeSite.seen[-1][2]['Content-Type'], 'image/png')
        self.assertEqual(FakeSite.seen[-1][1], PNG)
        again = Account(self.library)                               # a restart, no network needed
        self.assertEqual((again.info['displayName'], again.info['username']), ('Lou', 'luigi'))
        self.assertTrue(again.avatar_data().startswith('data:image/webp;base64,'))
        self.account.logout()
        self.assertEqual(self.account.avatar_data(), '')

    def test_profile_from_another_device_arrives_with_verify(self):
        self.account.login('player@example.com', 'correct horse battery')
        FakeSite.profile = {'displayName': 'Lou', 'username': 'luigi', 'avatarUrl': '/avatars/u1.webp'}
        self.assertTrue(self.account.verify())
        self.assertEqual(self.account.info['username'], 'luigi')
        self.assertTrue(self.account.avatar_data())
        FakeSite.profile = {'avatarUrl': 'https://elsewhere.example/picture.webp'}
        self.account.verify()
        self.assertEqual(self.account.avatar_data(), '')            # only the SplitSync site is fetched

    def test_profile_refusals(self):
        with self.assertRaises(AccountError):
            self.account.update_profile('Lou')                      # not signed in
        self.account.login('player@example.com', 'correct horse battery')
        sent = len(FakeSite.seen)
        self.account.update_profile('  ', '')
        for image in (b'GIF89a....', PNG + b'0' * (2 * 1024 * 1024)):
            with self.assertRaises(AccountError):
                self.account.set_avatar(image)
        self.assertEqual(len(FakeSite.seen), sent)                  # nothing was sent
        for username, text in (('taken', 'is taken'), ('a', "isn't allowed")):
            with self.assertRaisesRegex(AccountError, text):
                self.account.update_profile(username=username)

    def test_browser_sign_in(self):
        FakeSite.device_script = [
            (202, {'error': 'authorization_pending'}),
            (200, {'token': TOKEN, 'expiresAt': '2099-01-01T00:00:00Z',
                   'user': {'id': 'u1', 'email': 'player@example.com'}})]
        shown, opened = [], []
        email = self.account.browser_login(lambda code, url: shown.append(code), open_url=opened.append)
        self.assertEqual(email, 'player@example.com')
        self.assertEqual(shown, ['ABCD-EFGH'])
        self.assertTrue(opened[0].endswith('/connect'))
        self.assertTrue(Account(self.library).signed_in)
        self.assertNotIn('secret-device', (Path(self.temp.name)/'settings.json').read_text())

    def test_browser_sign_in_denied_cancelled_or_off_site(self):
        FakeSite.device_script = [(403, {'error': 'access_denied'})]
        with self.assertRaises(AccountError) as caught:
            self.account.browser_login(lambda *a: None, open_url=lambda url: None)
        self.assertIn('denied', str(caught.exception))
        with self.assertRaises(AccountError) as caught:
            self.account.browser_login(lambda *a: None, cancelled=lambda: True, open_url=lambda url: None)
        self.assertEqual(caught.exception.kind, 'cancelled')
        FakeSite.device_url = 'https://evil.example/connect'
        opened = []
        with self.assertRaises(AccountError):
            self.account.browser_login(lambda *a: None, open_url=opened.append)
        self.assertEqual(opened, [])
        self.assertFalse(self.account.signed_in)

    def test_error_messages(self):
        cases = {'wrong': ('credentials', 'Wrong email or password.'),
                 'limited': ('rate_limited', 'Try again in 10 min'),
                 'broken': ('service', 'error 500')}
        for mode, (kind, text) in cases.items():
            FakeSite.mode = mode
            with self.assertRaises(AccountError) as caught:
                self.account.login('player@example.com', 'correct horse battery')
            self.assertEqual(caught.exception.kind, kind)
            self.assertIn(text, str(caught.exception))
            self.assertFalse(self.account.signed_in)
        account.SITE = 'http://127.0.0.1:9'                       # nothing listens there
        with self.assertRaises(AccountError) as caught:
            self.account.login('player@example.com', 'correct horse battery')
        self.assertEqual(caught.exception.kind, 'offline')

    def test_offline_keeps_saved_sign_in_and_revoked_token_signs_out(self):
        self.account.login('player@example.com', 'correct horse battery')
        account.SITE = 'http://127.0.0.1:9'
        self.assertTrue(self.account.verify())
        self.assertTrue(self.account.offline)
        account.SITE = self.site
        FakeSite.tokens.clear()                                    # revoked on the site
        self.assertFalse(self.account.verify())
        self.assertFalse(self.account.signed_in)
        self.assertFalse(Account(self.library).signed_in)

    def test_expired_sign_in_needs_a_new_one(self):
        self.account.login('player@example.com', 'correct horse battery')
        self.library.settings['account']['expires_at'] = int(time.time()) - 1
        self.assertFalse(Account(self.library).signed_in)

    def test_logout_revokes_and_forgets(self):
        self.account.login('player@example.com', 'correct horse battery')
        self.account.logout()
        self.assertNotIn(TOKEN, FakeSite.tokens)
        self.assertFalse(Account(self.library).signed_in)
        self.assertFalse((Path(self.temp.name)/'account.token').exists())

    def test_terminal_requires_sign_in_to_play(self):
        from main import Terminal
        terminal = Terminal(self.library, report=lambda *a: None)
        try:
            for command in (('play', []), ('host', ['Room']), ('rooms', [])):
                with self.assertRaisesRegex(ValueError, 'Sign in'):
                    terminal.execute(*command)
        finally:
            terminal.pool.shutdown(cancel_futures=True)


if __name__ == '__main__':
    unittest.main()
