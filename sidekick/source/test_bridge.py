"""Command mapping for the web UI bridge. Offline: a fake Terminal records what would run; data is a temp folder."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from account import AccountError
from bridge import Core
from library import GAMES, Library


class FakeTerminal:
    def __init__(self, library, report):
        self.library = library
        self.report = report
        self.ran = []
        self.account = SimpleNamespace(signed_in=False, info={}, login=None, browser_login=None)
        self.policy = SimpleNamespace(update_available=False, required=False, latest='0.3.0')
        self.transfers = SimpleNamespace(incoming=lambda: [], outgoing=lambda: [],
                                         friend_name=lambda x: x)
        self.shelf = SimpleNamespace(entries=lambda: [])
        self.vault = SimpleNamespace(listing=lambda game: [])
        self.found_games = []

    def execute(self, cmd, args=()):
        self.ran.append((cmd, list(args)))
        if cmd == 'version':
            self.report('Launcher ok')
        if cmd == 'boom':
            raise ValueError('Unknown or incomplete command. Type help.')
        if cmd == 'delay' and args == ['99']:
            raise ValueError('Choose between 2 and 16 delay frames.')
        return True

    def setting(self, key, value):
        self.library.settings[key] = value


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.library = Library(Path(self.tmp.name))
        self.windows = []
        self.core = Core(self.library, lambda report: FakeTerminal(self.library, report),
                         window=self.windows.append)
        self.term = self.core.terminal

    def tearDown(self):
        self.tmp.cleanup()

    def test_game_scoped_commands_select_the_game_first(self):
        result = self.core.call('play', ['mario'])
        self.assertTrue(result['ok'])
        self.assertEqual(self.term.ran, [('use', ['mario']), ('play', [])])

    def test_host_takes_game_and_room(self):
        self.core.call('host', ['yoshi', 'Sunday island'])
        self.assertEqual(self.term.ran, [('use', ['yoshi']), ('host', ['Sunday island'])])

    def test_restore_selects_game_and_passes_snapshot_id(self):
        self.core.call('restore', ['mario', '20260101-000000-manual'])
        self.assertEqual(self.term.ran[-1], ('restore', ['20260101-000000-manual']))
        self.assertEqual(self.term.ran[0], ('use', ['mario']))

    def test_plain_terminal_command_passes_through_as_strings(self):
        result = self.core.call('delay', [8])
        self.assertTrue(result['ok'])
        self.assertEqual(self.term.ran, [('delay', ['8'])])

    def test_unknown_command_is_refused_without_running_anything(self):
        result = self.core.call('format-disk', [])
        self.assertFalse(result['ok'])
        self.assertIn('Unknown command', result['error'])
        self.assertEqual(self.term.ran, [])

    def test_terminal_errors_become_ui_errors(self):
        result = self.core.call('delay', ['99'])
        self.assertEqual(result['error'], 'Choose between 2 and 16 delay frames.')
        self.assertFalse(result['ok'])

    def test_success_message_is_the_last_report_line(self):
        result = self.core.call('version', [])
        self.assertEqual(result['message'], 'Launcher ok')

    def test_account_errors_are_returned_not_raised(self):
        def refuse(email, password):
            raise AccountError('Wrong email or password.', 'credentials')
        self.term.account.login = refuse
        result = self.core.call('login-password', ['a@example.com', 'bad'])
        self.assertEqual(result['error'], 'Wrong email or password.')
        self.assertFalse(result['ok'])

    def test_signup_passes_the_age_confirmation(self):
        seen = []
        self.term.account.signup = lambda email, password, age: seen.append((email, password, age)) or email
        result = self.core.call('signup', ['a@example.com', 'correct horse battery', 'age-confirmed'])
        self.assertEqual(result['message'], 'Account created. Signed in as a@example.com.')
        self.core.call('signup', ['a@example.com', 'correct horse battery', 'no'])
        self.assertEqual([call[2] for call in seen], [True, False])
        self.assertFalse(self.core.call('signup', ['a@example.com'])['ok'])

    def test_profile_commands_reach_the_account(self):
        seen = []
        account = self.term.account
        account.username_available = lambda name: (False, 'That username is taken.')
        account.update_profile = lambda *values: seen.append(values)
        account.set_avatar = seen.append
        self.assertEqual(self.core.call('username-check', ['mia'])['data'],
                         {'available': False, 'message': 'That username is taken.'})
        self.assertTrue(self.core.call('profile-save', ['Mia', 'mia'])['ok'])
        self.assertTrue(self.core.call('avatar-save', ['data:image/png;base64,aGVsbG8='])['ok'])
        for bad in ('C:/picture.png', 'data:image/png;base64,***'):
            self.assertFalse(self.core.call('avatar-save', [bad])['ok'])
        self.assertEqual(seen, [('Mia', 'mia'), b'hello'])

    def test_state_carries_the_profile(self):
        account = self.term.account
        account.signed_in, account.info = True, {'email': 'p@example.com', 'displayName': 'Mia', 'username': None}
        account.avatar_data = lambda: ''
        state = self.core.state()['account']
        self.assertEqual((state['displayName'], state['username'], state['avatar']), ('Mia', None, 'mint-spark'))
        account.avatar_data = lambda: 'data:image/webp;base64,AAAA'
        self.assertEqual(self.core.state()['account']['avatar'], 'data:image/webp;base64,AAAA')

    def test_window_commands_go_to_the_window_callback(self):
        self.core.call('window', ['minimize'])
        self.assertEqual(self.windows, ['minimize'])

    def test_ui_only_setting_is_stored_lowercase_under_its_own_key(self):
        self.core.call('set', ['transparency', 'Off'])
        self.assertEqual(self.library.settings['ui_transparency'], 'off')
        self.assertEqual(self.core.state()['settings']['transparency'], 'off')

    def test_state_reports_games_and_honest_presence(self):
        self.library.settings['friend_rooms'] = {'Mia': 'Island'}
        state = self.core.state()
        self.assertEqual({g['id'] for g in state['games']}, set(GAMES))
        self.assertTrue(all(g['status'] == 'setup' and not g['installed'] for g in state['games']))
        self.assertEqual(state['friends'][0]['presence'], 'offline')   # no presence backend yet
        self.assertIsNone(state['account'])
        self.assertEqual(state['window'], {'translucent': False})   # opaque until the window reports a blur

    def test_file_pick_adds_each_chosen_path(self):
        self.core.file_picker = lambda: ['/tmp/a.txt', '/tmp/b.txt']
        result = self.core.call('file-pick', [])
        self.assertEqual(result['data'], {'added': 2})
        self.assertEqual(self.term.ran, [('file-add', ['/tmp/a.txt']), ('file-add', ['/tmp/b.txt'])])


if __name__ == '__main__':
    unittest.main()
