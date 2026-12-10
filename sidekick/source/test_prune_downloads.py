import tempfile
import unittest
from pathlib import Path

from updater import prune_downloads


class PruneDownloads(unittest.TestCase):
    def test_keeps_only_the_current_installer(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for name in ('Sidekick-Setup-0.3.0-preview.11-windows-x64.exe',
                         'SplitSync-Setup-0.3.0-preview.15-windows-x64.exe',
                         'SplitSync-Setup-0.3.0-preview.15-windows-x64.exe.part'):
                (folder/name).write_bytes(b'x')
            (folder/'sub').mkdir()
            prune_downloads(folder, 'SplitSync-Setup-0.3.0-preview.15-windows-x64.exe')
            self.assertEqual(sorted(p.name for p in folder.iterdir()),
                             ['SplitSync-Setup-0.3.0-preview.15-windows-x64.exe',
                              'SplitSync-Setup-0.3.0-preview.15-windows-x64.exe.part', 'sub'])

    def test_missing_folder_is_fine(self):
        prune_downloads(Path(tempfile.gettempdir())/'splitsync-no-such-folder', 'x')


if __name__ == '__main__':
    unittest.main()
