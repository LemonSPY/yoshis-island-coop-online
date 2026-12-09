import os
from pathlib import Path
import tempfile
import unittest

import saves
from saves import SaveVault


class FakeLibrary:
    def __init__(self, root):
        self.root = Path(root)
        self.install = self.root/'games'/'yoshi'/'installed'/'versions'/'1.0'
        (self.install/'saves'/'netplay').mkdir(parents=True)

    def current(self, game):
        return self.install if game == 'yoshi' else None

    def game_root(self, game):
        return self.root/'games'/game


class SaveVaultTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        os.environ['SPLITSYNC_DOCUMENTS'] = str(root/'Documents')
        self.library = FakeLibrary(root/'data')
        self.messages = []
        self.vault = SaveVault(self.library, self.messages.append)
        self.save = self.library.install/'saves'/'slot1.sav'
        saves.SCAN_SECONDS = 0
        saves.STABLE_SECONDS = 0

    def tearDown(self):
        os.environ.pop('SPLITSYNC_DOCUMENTS', None)
        self.temp.cleanup()

    def settle(self):
        for _ in range(3):
            self.vault.next_scan = 0
            self.vault.tick(['yoshi'])

    def test_change_is_captured_in_both_locations_without_netplay(self):
        self.save.write_bytes(b'progress-1')
        (self.library.install/'saves'/'netplay'/'network settings').write_text('secret-ish')
        self.settle()
        entries = self.vault.listing('yoshi')
        self.assertEqual(len(entries), 1)
        self.assertEqual(set(entries[0]['locations']), {'app', 'documents'})
        self.assertEqual(list(entries[0]['files']), ['saves/slot1.sav'])
        self.assertIn(Path(self.temp.name)/'Documents'/'SplitSync', entries[0]['locations']['documents'].parents)
        self.settle()
        self.assertEqual(len(self.vault.listing('yoshi')), 1, 'unchanged saves are not captured twice')

    def test_restore_uses_intact_copy_and_backs_up_current_first(self):
        self.save.write_bytes(b'good')
        self.settle()
        good = self.vault.latest('yoshi')
        (good['locations']['app']/'files'/'saves'/'slot1.sav').write_bytes(b'rot!')
        self.save.write_bytes(b'overwritten')
        self.vault.restore('yoshi', good['id'])
        self.assertEqual(self.save.read_bytes(), b'good')
        self.assertTrue(any(e['reason'] == 'pre-restore' for e in self.vault.listing('yoshi')))

    def test_save_that_turns_empty_is_not_captured(self):
        self.save.write_bytes(b'good')
        self.settle()
        self.save.write_bytes(b'')
        self.settle()
        self.assertEqual(len(self.vault.listing('yoshi')), 1)
        self.assertTrue(any('became empty' in m for m in self.messages))

    def test_old_snapshots_are_pruned(self):
        saves.KEEP = 3
        try:
            for i in range(5):
                self.save.write_bytes(f'state {i}'.encode())
                self.vault.snapshot('yoshi', f'manual{i}')
            self.assertEqual(len(self.vault.listing('yoshi')), 3)
        finally:
            saves.KEEP = 40


if __name__ == '__main__':
    unittest.main()
