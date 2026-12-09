"""What's new after an update."""
import tempfile
import unittest

import updater
from library import APP_VERSION, Library
from updater import Policy, take_whats_new

DATA = {'schema': 1, 'launcher': {'latest': '9.9.9', 'releases': [
    {'version': '9.9.9', 'summary': 'Patch: from the future.'},
    {'version': APP_VERSION, 'summary': 'Patch: this release.'},
    {'version': '0.3.0-preview.7', 'summary': 'Patch: game downloads.'},
    {'version': '0.3.0-preview.6', 'summary': 'Patch: new logo.'},
    {'version': '0.3.0-preview.5', 'summary': ''},
]}}


class WhatsNewTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.library = Library(self.temp.name)
        self.policy = Policy(DATA)

    def tearDown(self):
        self.temp.cleanup()

    def test_fresh_install_sees_nothing_then_marks_seen(self):
        self.assertEqual(take_whats_new(self.library, self.policy), [])
        self.assertEqual(self.library.settings['last_seen_version'], APP_VERSION)

    def test_update_shows_each_skipped_release_once(self):
        self.library.settings['last_seen_version'] = '0.3.0-preview.6'
        notes = take_whats_new(self.library, self.policy)
        self.assertEqual(notes, [(APP_VERSION, 'This release.'), ('0.3.0-preview.7', 'Game downloads.')])
        self.assertEqual(take_whats_new(self.library, self.policy), [])

    def test_existing_install_without_marker_sees_latest_notes(self):
        self.library.settings['last_account_email'] = 'player@example.com'
        self.assertEqual(take_whats_new(self.library, self.policy), [(APP_VERSION, 'This release.')])


if __name__ == '__main__':
    unittest.main()
