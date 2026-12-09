"""Bug-report log bundles never carry personal details."""
import getpass
import tempfile
import unittest
import zipfile
from pathlib import Path

import logbundle
from library import Library


class LogBundleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.library = Library(Path(self.temp.name)/'data')
        self.library.settings.update(last_account_email='Player@Example.com', delay_frames=8,
                                     account={'email': 'player@example.com', 'id': 'u1', 'expires_at': 1},
                                     friend_rooms={'Sammy': 'sams room'})
        session = self.library.root/'sessions'/('a' * 32)
        session.mkdir(parents=True)
        home = str(Path.home())
        (session/'game.log').write_text(
            f'joined sams room from 192.168.1.66 via 69.1.41.56 and 127.0.0.1\n'
            f'user player@example.com host Sammy path {home}\\game\\x.sfc C:\\Users\\someone\\a.txt\n'
            f'Authorization: Bearer {"ab" * 32}\nnetplay_secret=hunter2hunter2\n'
            f'loaded games/yoshi/installed/versions/0.1.0-preview.2/config.ini\n'
            f'whoami {getpass.getuser()}\n')

    def tearDown(self):
        self.temp.cleanup()

    def test_bundle_is_redacted(self):
        out, count = logbundle.save(self.library, Path(self.temp.name)/'out.zip', activity=['13:01  Signed in as player@example.com.'])
        self.assertEqual(count, 1)
        with zipfile.ZipFile(out) as z:
            text = '\n'.join(z.read(n).decode() for n in z.namelist())
            self.assertIn('sessions/1/game.log', z.namelist())
        for secret in ('player@example.com', 'Player@Example.com', '192.168.1.66', '69.1.41.56', 'Sammy',
                       'sams room', 'ab' * 32, 'hunter2', 'someone', str(Path.home()), getpass.getuser(), 'u1'):
            self.assertNotIn(secret, text, secret)
        self.assertIn('127.0.0.1', text)
        self.assertIn('games/yoshi/installed/versions/0.1.0-preview.2/config.ini', text)
        self.assertIn('delay_frames: 8', text)
        self.assertIn('signed in: yes', text)


if __name__ == '__main__':
    unittest.main()
