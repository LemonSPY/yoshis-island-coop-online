"""Mario co-op build checks on a throwaway build folder (no real ROM needed)."""
import hashlib
import tempfile
import unittest
from pathlib import Path

import mario_setup

PRELOADED = '''format_version = 1

[[package]]
id = "super-mario-world.enhancement.widescreen"
version = "1.0.0"

[[package]]
id = "super-mario-world.gameplay.native-coop"
version = "0.1.0"

[[feature]]
package_id = "super-mario-world.enhancement.widescreen"
id = "widescreen"
enabled = true
'''


class MarioSetupTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.exe = self.folder/'SuperMarioWorldSNESRecomp.exe'
        self.exe.write_bytes(b'')
        self.rom = b'\x42' * 4096
        self.original = mario_setup.CLEAN_ROM_SHA256
        mario_setup.CLEAN_ROM_SHA256 = hashlib.sha256(self.rom).hexdigest()

    def tearDown(self):
        mario_setup.CLEAN_ROM_SHA256 = self.original
        self.temp.cleanup()

    def add_mod(self):
        packages = self.folder/'mods'/'preloaded'/'packages'/mario_setup.COOP_PACKAGE/'0.1.0'
        packages.mkdir(parents=True)
        (packages/'manifest.toml').write_text('id = "x"\n')
        (self.folder/'mods'/'preloaded'/'state.toml').write_text(PRELOADED)

    def test_build_without_coop_mod_is_not_ready(self):
        ready, problems = mario_setup.check(self.exe)
        self.assertFalse(ready)
        self.assertIn('no native co-op mod', problems[0])

    def test_two_player_mode_off_by_default_then_enabled(self):
        self.add_mod()
        self.assertFalse(mario_setup.coop_enabled(self.folder))
        self.assertIn('Two-player mode is off', mario_setup.check(self.exe)[1][0])
        mario_setup.enable_coop(self.folder)
        self.assertTrue(mario_setup.coop_enabled(self.folder))
        mario_setup.enable_coop(self.folder, False)
        self.assertFalse(mario_setup.coop_enabled(self.folder))
        mario_setup.enable_coop(self.folder, True)
        text = (self.folder/'mods'/'state.toml').read_text()
        self.assertEqual(text.count('id = "simultaneous"'), 1)
        self.assertEqual((self.folder/'mods'/'preloaded'/'state.toml').read_text(), PRELOADED)   # untouched

    def test_user_state_keeps_other_features(self):
        self.add_mod()
        user = self.folder/'mods'/'state.toml'
        user.write_text('format_version = 1\n\n[[feature]]\npackage_id = "a"\nid = "b"\nenabled = true\n')
        mario_setup.enable_coop(self.folder)
        self.assertIn('package_id = "a"', user.read_text())
        self.assertTrue((self.folder/'mods'/'state.toml.splitsync-backup').is_file())

    def test_rom_checked_and_installed_where_the_build_expects_it(self):
        self.add_mod()
        mario_setup.enable_coop(self.folder)
        (self.folder/'rom.cfg').write_text('rom/smw-clean.sfc\n')
        self.assertIn('ROM', mario_setup.check(self.exe)[1][0])
        wrong = self.folder/'wrong.sfc'
        wrong.write_bytes(b'\x00' * 4096)
        with self.assertRaisesRegex(ValueError, 'not a clean'):
            mario_setup.install_rom(self.folder, wrong)
        headered = self.folder/'mine.smc'
        headered.write_bytes(b'\x00' * 512 + self.rom)
        target = mario_setup.install_rom(self.folder, headered)
        self.assertEqual(target, self.folder/'rom'/'smw-clean.sfc')
        self.assertEqual(target.read_bytes(), self.rom)
        self.assertEqual(mario_setup.check(self.exe), (True, []))

    def test_rom_cfg_cannot_point_outside_the_build(self):
        (self.folder/'rom.cfg').write_text('../../elsewhere.sfc\n')
        self.assertEqual(mario_setup.rom_path(self.folder), self.folder/mario_setup.DEFAULT_ROM)


if __name__ == '__main__':
    unittest.main()
