"""Game profiles, schema rules and the library.GAMES compatibility shim."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import library
import profiles

GAMES_DIR = Path(__file__).resolve().parents[1]/'games'


class ShippedProfiles(unittest.TestCase):
    def setUp(self):
        self.profiles = profiles.load_profiles(GAMES_DIR)

    def test_both_games_load_in_library_order(self):
        self.assertEqual(list(self.profiles), ['yoshi', 'mario'])

    def test_shim_matches_legacy_games_exactly(self):
        self.assertEqual(profiles.games_from_profiles(self.profiles), library._LEGACY_GAMES)
        self.assertEqual(library.GAMES, library._LEGACY_GAMES)
        self.assertEqual(list(library.GAMES), ['yoshi', 'mario'])

    def test_rom_fingerprints_identify_games(self):
        self.assertEqual(profiles.identify_rom(self.profiles, self.profiles['yoshi']['rom']['sha256'][0]), 'yoshi')
        self.assertEqual(profiles.identify_rom(self.profiles, '0838e531fe22c077528febe14cb3ff7c492f1f5fa8de354192bdff7137c27f5b'), 'mario')
        self.assertIsNone(profiles.identify_rom(self.profiles, '00' * 32))

    def test_todo_entries_are_listed_and_never_readable(self):
        self.assertIn('level_id', profiles.todos(self.profiles['yoshi']))
        names = {e['name'] for e in profiles.readable_ram(self.profiles['yoshi'])}
        self.assertNotIn('level_id', names)
        self.assertIn('actor_frozen', names)
        for entry in profiles.readable_ram(self.profiles['yoshi']):
            self.assertIsInstance(entry['address'], int)

    def test_safe_anchor_words_are_in_the_yoshi_map(self):
        by_name = {e['name']: e['address'] for e in profiles.readable_ram(self.profiles['yoshi'])}
        self.assertEqual({by_name[n] for n in ('anchor_term_c0', 'actor_state', 'actor_frozen', 'anchor_term_102', 'anchor_term_ae')},
                         {0xc0, 0xac, 0x1ae, 0x102, 0xae})

    def test_mario_has_no_downloadable_build_yet(self):
        self.assertEqual(self.profiles['mario']['coop_build']['source']['kind'], 'manual')

    def test_schema_file_is_valid_json_listing_required_fields(self):
        schema = json.loads((GAMES_DIR/'profile.schema.json').read_text())
        self.assertEqual(set(schema['required']), set(profiles.REQUIRED))


class Validation(unittest.TestCase):
    def base(self):
        return copy.deepcopy(profiles.load_profiles(GAMES_DIR)['yoshi'])

    def test_valid(self):
        self.assertEqual(profiles.validate_profile(self.base()), [])

    def problems(self, mutate):
        data = self.base()
        mutate(data)
        return ' | '.join(profiles.validate_profile(data))

    def test_rejections(self):
        self.assertIn('bad id', self.problems(lambda d: d.update(id='Bad Id')))
        self.assertIn('missing rom', self.problems(lambda d: d.pop('rom')))
        self.assertIn('rom needs sha256', self.problems(lambda d: d['rom'].update(sha256=['xyz'])))
        self.assertIn('at least one sha256', self.problems(lambda d: d['rom'].update(sha256=[])))
        self.assertIn('players', self.problems(lambda d: d['players'].update(min=3)))
        self.assertIn('unknown OS', self.problems(lambda d: d['coop_build']['files'].update(beos=None)))
        self.assertIn('plain exe file name', self.problems(lambda d: d['coop_build']['files']['windows'].update(exe='../x.exe')))
        self.assertIn('duplicate host setting', self.problems(lambda d: d['host_settings'].append(dict(d['host_settings'][0]))))
        self.assertIn('valid integer in range', self.problems(lambda d: d['host_settings'][0].update(default=99)))
        self.assertIn('unknown kind', self.problems(lambda d: d['invariants'][0].update(kind='magic')))

    def test_watchdog_needs_evidence_or_todo(self):
        def no_evidence(d):
            d['watchdog']['ram'][0].pop('evidence')
        self.assertIn('needs evidence', self.problems(no_evidence))

        def bad_address(d):
            d['watchdog']['ram'][0]['address'] = '280'
        self.assertIn('hex address', self.problems(bad_address))

    def test_release_asset_needs_hashes(self):
        def mutate(d):
            d['coop_build']['source'] = {'kind': 'release-asset', 'repo': 'a/b', 'tag': 'v1', 'asset': 'x.zip'}
        self.assertIn('needs sha256 and exe_sha256', self.problems(mutate))

    def test_loader_checks_folder_name_and_reports_all_problems(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)/'other'
            folder.mkdir()
            (folder/'profile.json').write_text(json.dumps(self.base()))
            with self.assertRaises(profiles.ProfileError) as caught:
                profiles.load_profiles(temp)
            self.assertIn('does not match folder', str(caught.exception))
            (folder/'profile.json').write_text('{not json')
            with self.assertRaises(profiles.ProfileError):
                profiles.load_profile(folder/'profile.json')


if __name__ == '__main__':
    unittest.main()
