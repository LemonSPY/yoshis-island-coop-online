import hashlib
import http.server
from pathlib import Path
import tempfile
import threading
import unittest

from updater import Policy, download

DATA = {
    'schema': 1,
    'launcher': {'latest': '0.4.0', 'minimum': '0.3.0-preview.1',
                 'releases': [{'version': '0.4.0', 'summary': 'New things'}]},
    'games': {'yoshi': {'state_abi': 'yi-native-v2-exec1', 'launcher_minimum': '0.3.5'}},
}


class PolicyTest(unittest.TestCase):
    def test_optional_update_does_not_block_other_games(self):
        policy = Policy(DATA, '0.3.5')
        self.assertTrue(policy.update_available)
        self.assertFalse(policy.required)
        self.assertIsNone(policy.launch_block('yoshi'))
        self.assertEqual(policy.release()['summary'], 'New things')

    def test_below_minimum_blocks_games_but_explains_lobby(self):
        policy = Policy(DATA, '0.2.0')
        self.assertTrue(policy.required)
        self.assertIn('lobbies', policy.launch_block('mario'))

    def test_per_game_minimum_and_state_abi(self):
        self.assertIn('0.3.5', Policy(DATA, '0.3.0').launch_block('yoshi'))
        changed = {**DATA, 'games': {'yoshi': {'state_abi': 'yi-native-v3'}}}
        self.assertIn('save-state', Policy(changed, '0.4.0').launch_block('yoshi'))

    def test_no_policy_blocks_nothing(self):
        policy = Policy(None, '0.3.0-preview.1')
        self.assertFalse(policy.update_available or policy.required)
        self.assertIsNone(policy.launch_block('yoshi'))


class DownloadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = b'installer-bytes' * 50000
        payload = cls.payload

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass
        cls.server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/setup.exe'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.target = Path(self.temp.name)/'setup.exe'

    def tearDown(self):
        self.temp.cleanup()

    def test_verified_download_reports_progress(self):
        seen = []
        download(self.url, self.target, hashlib.sha256(self.payload).hexdigest(),
                 lambda done, total: seen.append((done, total)), allowed=('http://127.0.0.1',))
        self.assertEqual(self.target.read_bytes(), self.payload)
        self.assertEqual(seen[-1], (len(self.payload), len(self.payload)))

    def test_checksum_mismatch_leaves_nothing_behind(self):
        with self.assertRaises(ValueError):
            download(self.url, self.target, '0'*64, allowed=('http://127.0.0.1',))
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])

    def test_cancel_and_insecure_urls_leave_nothing_behind(self):
        with self.assertRaises(InterruptedError):
            download(self.url, self.target, '0'*64, cancelled=lambda: True, allowed=('http://127.0.0.1',))
        with self.assertRaises(ValueError):
            download(self.url, self.target, '0'*64)        # plain http is refused by default
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
