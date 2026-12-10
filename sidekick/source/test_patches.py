"""Code patches: signing, checks, loading, rollback, and the update plan. Disposable folders only."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import bootstrap
import updater
from updater import Policy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = '0.3.0-preview.15'
PATCH = '0.3.0-preview.16'


def keypair():
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    private = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption()).hex()
    return key, public, private


def make_zip(key, files, version=PATCH, base=BUILD, tamper=None):
    manifest = {'schema': 1, 'version': version, 'base': base,
                'files': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    manifest_bytes = json.dumps(manifest).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as package:
        package.writestr('patch.json', manifest_bytes)
        package.writestr('patch.sig', key.sign(manifest_bytes).hex())
        for name, data in files.items():
            package.writestr(name, tamper.get(name, data) if tamper else data)
    return buffer.getvalue()


PROBE = {'code/patchprobe.py': b"VALUE = 'patched'\n",
         'code/library_probe.py': b"from patchprobe import VALUE\n",
         'res/file-rules.json': b'{"blocked_extensions": [".sfc"]}'}


class PatchTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp, True)
        self.key, self.public, self.private = keypair()

    def install(self, data, version=PATCH, build=BUILD):
        def fake_download(url, destination, expected, *args, **kwargs):
            Path(destination).parent.mkdir(parents=True, exist_ok=True)
            Path(destination).write_bytes(data)
        with mock.patch.object(updater, 'download', fake_download):
            return updater.install_patch(version, self.temp, build=build, public_key=self.public)

    def test_signed_patch_installs_and_verifies(self):
        self.install(make_zip(self.key, PROBE))
        folder = self.temp/'patches'/PATCH
        manifest = bootstrap.verify_folder(folder, BUILD, self.public)
        self.assertEqual(manifest['version'], PATCH)
        self.assertEqual(bootstrap.read_state(self.temp)['version'], PATCH)
        self.assertFalse(list((self.temp/'downloads').rglob('*.zip')))          # download cleaned up

    def test_bad_patches_are_refused_and_change_nothing(self):
        _, other_public, _ = keypair()
        other = Ed25519PrivateKey.generate()
        cases = {
            'signature': make_zip(other, PROBE),
            'tampered': make_zip(self.key, PROBE, tamper={'code/patchprobe.py': b'VALUE = "evil"\n'}),
            'old base': None,
            'not newer': make_zip(self.key, PROBE, version=BUILD),
            'bootstrap': make_zip(self.key, {'code/bootstrap.py': b''}),
            'escape': make_zip(self.key, {'res/../../evil.py': b''}),
            'nested': make_zip(self.key, {'code/pkg/x.py': b''}),
        }
        cases['old base'] = make_zip(self.key, PROBE, base='0.3.0-preview.16', version='0.3.0-preview.17')
        for name, data in cases.items():
            with self.subTest(name), self.assertRaises(bootstrap.PatchError):
                self.install(data, version='0.3.0-preview.17' if name == 'old base' else
                             (BUILD if name == 'not newer' else PATCH))
            self.assertEqual(bootstrap.read_state(self.temp), {})
            patches = self.temp/'patches'
            self.assertFalse(patches.exists() and any(p.is_dir() for p in patches.iterdir()), name)

    def test_patch_that_failed_before_is_not_reinstalled(self):
        bootstrap.write_state({'bad': [PATCH]}, self.temp)
        with self.assertRaisesRegex(ValueError, 'failed to start'):
            self.install(make_zip(self.key, PROBE))

    def test_missing_patch_release_reads_as_not_published(self):
        import urllib.error
        def missing(*args, **kwargs):
            raise urllib.error.HTTPError('u', 404, 'Not Found', {}, None)
        with mock.patch.object(updater, 'download', missing), self.assertRaisesRegex(ValueError, 'published'):
            updater.install_patch(PATCH, self.temp, build=BUILD, public_key=self.public)

    def run_launcher(self, extra=''):
        """Start a 'packaged' launcher in a child process: bootstrap.install, then import modules."""
        meipass = self.temp/'meipass'
        meipass.mkdir(exist_ok=True)
        (meipass/'build.json').write_text(json.dumps({'version': BUILD}))
        script = textwrap.dedent(f'''
            import sys, json
            sys.frozen = True
            sys._MEIPASS = {str(meipass)!r}
            import bootstrap
            bootstrap.PUBLIC_KEY = {self.public!r}
            version = bootstrap.install()
            result = {{'version': version, 'note': getattr(sys, '_splitsync_patch_note', None)}}
            if version:
                import library_probe, paths
                result['value'] = library_probe.VALUE
                result['rules'] = str(paths.resource('file-rules.json'))
            {extra}
            print(json.dumps(result))
        ''')
        env = dict(os.environ, SIDEKICK_DATA_ROOT=str(self.temp), PYTHONPATH=str(HERE))
        output = subprocess.run([sys.executable, '-c', script], env=env, capture_output=True, text=True,
                                check=True, cwd=self.temp).stdout
        return json.loads(output.strip().splitlines()[-1])

    def test_patch_loads_ahead_of_the_build_and_survives_a_good_start(self):
        self.install(make_zip(self.key, PROBE))
        first = self.run_launcher('bootstrap.mark_good()')
        self.assertEqual(first['version'], PATCH)
        self.assertEqual(first['value'], 'patched')
        self.assertTrue(first['rules'].endswith(str(Path('patches')/PATCH/'res'/'file-rules.json')))
        for _ in range(3):                               # a good patch keeps loading
            self.assertEqual(self.run_launcher()['version'], PATCH)

    def test_patch_that_never_comes_up_is_rolled_back(self):
        self.install(make_zip(self.key, PROBE))
        self.assertEqual(self.run_launcher()['version'], PATCH)     # start 1: never reported good
        self.assertEqual(self.run_launcher()['version'], PATCH)     # start 2
        third = self.run_launcher()
        self.assertIsNone(third['version'])                         # back to the installed build
        self.assertIn('went back', third['note'])
        self.assertIn(PATCH, bootstrap.read_state(self.temp)['bad'])

    def test_rollback_returns_to_the_previous_good_patch(self):
        self.install(make_zip(self.key, PROBE))
        self.run_launcher('bootstrap.mark_good()')
        newer_files = dict(PROBE, **{'code/patchprobe.py': b"VALUE = 'newer'\n"})
        self.install(make_zip(self.key, newer_files, version='0.3.0-preview.17'), version='0.3.0-preview.17')
        self.assertEqual(self.run_launcher()['value'], 'newer')
        self.run_launcher()
        back = self.run_launcher()
        self.assertEqual((back['version'], back['value']), (PATCH, 'patched'))
        self.assertTrue((self.temp/'patches'/PATCH).is_dir())

    def test_damaged_patch_on_disk_is_skipped(self):
        self.install(make_zip(self.key, PROBE))
        (self.temp/'patches'/PATCH/'code'/'patchprobe.py').write_text("VALUE = 'changed on disk'\n")
        self.assertIsNone(self.run_launcher()['version'])

    def test_a_newer_full_build_ignores_an_older_patch(self):
        self.install(make_zip(self.key, PROBE))
        with mock.patch.object(bootstrap, 'build_version', return_value='0.3.0-preview.18'):
            self.assertIsNone(bootstrap.choose(self.temp, public_key=self.public)[0])

    def test_source_and_unkeyed_builds_never_load_patches(self):
        self.install(make_zip(self.key, PROBE))
        self.assertIsNone(bootstrap.install(self.temp))      # not frozen
        with mock.patch.object(sys, 'frozen', True, create=True), mock.patch.object(bootstrap, 'PUBLIC_KEY', None):
            self.assertIsNone(bootstrap.install(self.temp))


def policy_data(latest_patch=PATCH, base=BUILD):
    releases = [{'version': '0.3.0-preview.14'}, {'version': BUILD}]
    launcher = {'latest': BUILD, 'minimum': '0.3.0-preview.1', 'releases': releases}
    if latest_patch:
        launcher['latest_patch'] = latest_patch
        releases.insert(0, {'version': latest_patch, 'patch': True, 'base': base})
    return {'schema': 1, 'launcher': launcher}


class PlanTest(unittest.TestCase):
    def test_build_at_the_base_takes_the_patch(self):
        policy = Policy(policy_data(), BUILD, build=BUILD, patches=True)
        self.assertEqual(policy.plan(), ('patch', PATCH))
        self.assertEqual(policy.latest, PATCH)

    def test_older_build_takes_the_full_release_first(self):
        policy = Policy(policy_data(), '0.3.0-preview.14', build='0.3.0-preview.14', patches=True)
        self.assertEqual(policy.plan(), ('full', BUILD))

    def test_launchers_without_patches_only_see_full_releases(self):
        policy = Policy(policy_data(), '0.3.0-preview.14', build='0.3.0-preview.14', patches=False)
        self.assertEqual(policy.latest, BUILD)
        self.assertEqual(policy.plan(), ('full', BUILD))
        current = Policy(policy_data(), BUILD, build=BUILD, patches=False)
        self.assertFalse(current.update_available)
        self.assertIsNone(current.plan())

    def test_patched_launcher_is_up_to_date(self):
        policy = Policy(policy_data(), PATCH, build=BUILD, patches=True)
        self.assertFalse(policy.update_available)
        self.assertIsNone(policy.plan())

    def test_full_release_newer_than_the_patch_wins(self):
        data = policy_data()
        data['launcher']['latest'] = '0.3.0-preview.17'
        data['launcher']['releases'].insert(0, {'version': '0.3.0-preview.17'})
        policy = Policy(data, PATCH, build=BUILD, patches=True)
        self.assertEqual(policy.plan(), ('full', '0.3.0-preview.17'))


class MakePatchTest(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT/'tools'))
        self.addCleanup(sys.path.remove, str(ROOT/'tools'))
        import make_patch
        self.make_patch = make_patch
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp, True)

    def test_builds_a_patch_the_launcher_accepts(self):
        from library import APP_VERSION
        sidekick = self.temp/'sidekick'
        sidekick.mkdir()
        shutil.copy(ROOT/'sidekick'/'file-rules.json', sidekick)
        base = '0.3.0-preview.1'
        data = {'launcher': {'latest': base, 'latest_patch': APP_VERSION,
                             'releases': [{'version': APP_VERSION, 'patch': True, 'base': base}]}}
        (sidekick/'compatibility.json').write_text(json.dumps(data))
        key, public, private = keypair()
        with mock.patch.object(self.make_patch, 'SIDEKICK', sidekick):
            target, manifest = self.make_patch.build(self.temp/'out', private, public, check=False)
            with self.assertRaises(bootstrap.PatchError):                  # signed with a different key
                self.make_patch.build(self.temp/'out', keypair()[2], public, check=False)
        names = zipfile.ZipFile(target).namelist()
        self.assertIn('code/gui.py', names)
        self.assertIn('res/file-rules.json', names)
        self.assertFalse([n for n in names if 'test_' in n or n.endswith(('app.py', 'bootstrap.py'))])
        self.assertEqual(manifest['base'], base)

    def test_refuses_changes_only_a_full_release_can_carry(self):
        with mock.patch.object(self.make_patch, 'git', side_effect=lambda *a: 'sidekick/source/gui.py\n'
                               'sidekick/requirements-gui.txt\n' if a[0] == 'diff' else ''):
            with self.assertRaisesRegex(SystemExit, 'requirements-gui'):
                self.make_patch.check_changes('base')

    def test_refuses_imports_the_base_build_lacks(self):
        def fake_git(*args):
            if args[0] == 'diff':
                return 'sidekick/source/gui.py\n'
            if args[0] == 'ls-tree':
                return 'sidekick/source/library.py\n'
            return 'import json\n'
        with mock.patch.object(self.make_patch, 'git', side_effect=fake_git):
            with self.assertRaisesRegex(SystemExit, 'not in the base build'):
                self.make_patch.check_changes('base')

    def test_current_tree_passes_against_itself(self):
        self.make_patch.check_changes('HEAD')


if __name__ == '__main__':
    unittest.main()
