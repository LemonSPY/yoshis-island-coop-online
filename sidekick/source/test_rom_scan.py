"""Folder scan on throwaway files with made-up fingerprints (no real ROM needed)."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import library
import logs
import main
import rom_scan

YOSHI = b'Y' * (64 * 1024)
MARIO = b'M' * (64 * 1024)


def profile(data):
    return {'systems': ['snes'], 'rom': {'sha256': [hashlib.sha256(data).hexdigest()]}}


PROFILES = {'yoshi': profile(YOSHI), 'mario': profile(MARIO)}


class ScanTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.games = self.root/'games'
        self.games.mkdir()

    def write(self, name, data):
        path = self.games/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def found(self, **kwargs):
        report = rom_scan.scan([self.games], PROFILES, **kwargs)
        return {item['game']: Path(item['path']).name for item in report['found']}, report

    def test_matches_by_content_in_subfolders_and_with_a_copier_header(self):
        self.write('a/b/whatever.SMC', bytes(512) + YOSHI)
        self.write('mario.sfc', MARIO)
        self.write('wrong name yoshi.sfc', b'Z' * (64 * 1024))
        found, report = self.found()
        self.assertEqual(found, {'yoshi': 'whatever.SMC', 'mario': 'mario.sfc'})
        self.assertEqual((report['checked'], report['complete']), (3, True))

    def test_ignores_other_files_hidden_folders_excluded_folders_and_odd_sizes(self):
        self.write('rom.txt', YOSHI)
        self.write('.hidden/rom.sfc', YOSHI)
        self.write('own-data/rom.sfc', YOSHI)
        self.write('tiny.sfc', b'x')
        with open(self.games/'huge.sfc', 'wb') as file:
            file.truncate(rom_scan.MAX_SIZE + 1)
        found, report = self.found(exclude=[self.games/'own-data'])
        self.assertEqual(found, {})
        self.assertEqual(report['checked'], 0)

    def test_one_entry_per_game(self):
        self.write('a.sfc', YOSHI)
        self.write('b.sfc', YOSHI)
        self.assertEqual(self.found()[0], {'yoshi': 'a.sfc'})

    def test_limits_cancel_and_missing_folders(self):
        self.write('a/b/c/rom.sfc', YOSHI)
        with mock.patch.object(rom_scan, 'MAX_DEPTH', 2):
            self.assertEqual(self.found()[0], {})
        with mock.patch.object(rom_scan, 'MAX_ENTRIES', 1):
            self.write('other.sfc', MARIO)
            self.assertFalse(self.found()[1]['complete'])
        self.assertFalse(self.found(cancelled=lambda: True)[1]['complete'])
        report = rom_scan.scan([self.root/'nope'], PROFILES)
        self.assertEqual(report['missing'], [str(self.root/'nope')])

    def test_terminal_scans_remembers_folders_and_adds_a_found_game(self):
        self.write('mine.sfc', YOSHI)
        data = self.root/'data'
        lines = []
        digest = hashlib.sha256(YOSHI).hexdigest()
        with mock.patch.object(library.profile_store, 'load_profiles', return_value=PROFILES), \
                mock.patch.dict(library.GAMES['yoshi'], rom_hash=digest), \
                mock.patch.object(main, 'fetch_policy', return_value=None):
            lib = library.Library(data)
            terminal = main.Terminal(lib, lambda *parts: lines.append(' '.join(map(str, parts))))
            self.addCleanup(logs.close, data)               # runs before the temp folder is removed
            self.addCleanup(terminal.pool.shutdown)
            with self.assertRaises(ValueError):
                terminal.execute('scan', [])
            with self.assertRaises(ValueError):
                terminal.execute('scan-add', ['yoshi'])
            terminal.execute('scan', [str(self.games)])
            self.assertEqual(library.Library(data).scan_folders(), [str(self.games)])
            self.assertIn('scan-add yoshi', '\n'.join(lines))
            self.assertFalse(lib.rom('yoshi').exists())       # scanning copies nothing
            with mock.patch.object(terminal, 'install_coop_build') as install:
                terminal.execute('scan-add', ['yoshi'])
            install.assert_called_once_with('yoshi')
            self.assertEqual(lib.rom('yoshi').read_bytes(), YOSHI)
            self.assertTrue(lib.scan()['found'][0]['added'])
            terminal.execute('scan-forget', [str(self.games)])
            self.assertEqual(lib.scan_folders(), [])
        self.assertEqual((self.games/'mine.sfc').read_bytes(), YOSHI)


if __name__ == '__main__':
    unittest.main()
