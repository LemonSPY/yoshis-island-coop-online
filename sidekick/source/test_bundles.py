import hashlib
import io
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

import bundles
import synthetic as syn

TOOL = Path(__file__).resolve().parents[2]/'tools'/'coop_replay.py'
sys.path.insert(0, str(TOOL.parent))
import coop_replay      # noqa: E402


class BundleFormat(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def path(self, name='a.coopbundle.zip'):
        return self.dir/name

    def test_round_trip_and_summary(self):
        syn.write(self.path(), meta={'note': 'boss'})
        bundle = bundles.Bundle.open(self.path())
        self.assertEqual(bundle.summary()['frames'], 300)
        self.assertEqual(len(bundle.snapshots), 10)
        self.assertEqual(bundle.inputs[5], {'f': 5, 'p1': 35, 'p2': 15})

    def test_unpacked_folder_is_accepted(self):
        zipped = self.path()
        syn.write(zipped)
        folder = self.dir/'unpacked'
        with zipfile.ZipFile(zipped) as z:
            z.extractall(folder)
        self.assertEqual(bundles.Bundle.open(folder).summary()['game'], 'yoshi')

    def rejects(self, text, **kw):
        syn.write(self.path(), **kw)
        with self.assertRaises(bundles.BundleError) as caught:
            bundles.Bundle.open(self.path())
        self.assertIn(text, str(caught.exception))

    def test_rejections(self):
        self.rejects('bundle.json says', frames=300, meta={'frame_count': 999})
        self.rejects('lowercase SHA-256', meta={'exe_sha256': 'XYZ'})
        self.rejects('credential-like', log='Authorization: Bearer abcdefghijklmnop')
        self.rejects('credential-like', log='netplay_secret=1')
        self.rejects('increasing', snapshots=[syn.snapshot(30), syn.snapshot(0)])
        self.rejects('inside the bundle', snapshots=[syn.snapshot(9999)])

    def test_forbidden_and_unexpected_files(self):
        for name, text in (('game.sfc', 'forbidden'), ('slot1.sav', 'forbidden'), ('notes.txt', 'unexpected')):
            path = self.path(name + '.coopbundle.zip')
            syn.write(path)
            with zipfile.ZipFile(path, 'a') as z:
                z.writestr(name, b'x')
            with self.assertRaises(bundles.BundleError) as caught:
                bundles.Bundle.open(path)
            self.assertIn(text, str(caught.exception))

    def test_not_a_zip(self):
        self.path().write_bytes(b'nope')
        with self.assertRaises(bundles.BundleError):
            bundles.Bundle.open(self.path())

    def test_list_reports_valid_and_invalid(self):
        syn.write(self.path('good.coopbundle.zip'))
        self.path('bad.coopbundle.zip').write_bytes(b'x')
        found = {p.name: (s, e) for p, s, e in bundles.list_bundles(self.dir)}
        self.assertIsNotNone(found['good.coopbundle.zip'][0])
        self.assertIsNotNone(found['bad.coopbundle.zip'][1])


class Cli(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.bundle = self.dir/'a.coopbundle.zip'

    def run_cli(self, *argv):
        out = io.StringIO()
        code = coop_replay.main([str(a) for a in argv], out)
        return code, out.getvalue()

    def test_validate_list_check(self):
        syn.write(self.bundle)
        code, text = self.run_cli('validate', self.bundle)
        self.assertEqual(code, 0)
        self.assertIn('"frames": 300', text)
        code, text = self.run_cli('list', self.dir)
        self.assertEqual((code, 'yoshi' in text), (0, True))
        code, text = self.run_cli('check', self.bundle)
        self.assertEqual(code, 0)
        self.assertIn('SKIPPED: peers_agree', text)

    def test_check_flags_stuck_revive(self):
        syn.write(self.bundle, frames=900, snapshots=syn.stuck_revive())
        code, text = self.run_cli('check', self.bundle)
        self.assertEqual(code, 1)
        self.assertIn('VIOLATION: recover_not_stuck frame', text)

    def test_validate_invalid_bundle_fails(self):
        self.bundle.write_bytes(b'x')
        self.assertEqual(self.run_cli('validate', self.bundle)[0], 1)

    def exe(self, data=b'game'):
        build = self.dir/'build'
        build.mkdir(exist_ok=True)
        name = 'SuperMarioWorld2YoshisIslandSNESRecomp' + ('.exe' if sys.platform == 'win32' else '')
        (build/name).write_bytes(data)
        return build

    def test_replay_without_build_is_a_clear_noop(self):
        syn.write(self.bundle)
        code, text = self.run_cli('replay', self.bundle, '--build', self.dir/'missing', '--session', self.dir)
        self.assertEqual(code, 0)
        self.assertIn('replay not run', text)
        code, text = self.run_cli('replay', self.bundle)
        self.assertEqual(code, 0)
        self.assertIn('No --build given', text)

    def test_replay_refuses_a_different_build(self):
        syn.write(self.bundle, meta={'exe_sha256': hashlib.sha256(b'other').hexdigest()})
        code, text = self.run_cli('replay', self.bundle, '--build', self.exe(), '--session', self.dir)
        self.assertEqual(code, 2)
        self.assertIn('Refusing', text)

    def test_replay_without_native_playback_drives_nothing(self):
        syn.write(self.bundle, meta={'exe_sha256': hashlib.sha256(b'game').hexdigest()})
        session = self.dir/'session'
        session.mkdir()
        (session/'status.json').write_text(json.dumps({'abi': 'yi-native-v2-exec1', 'commands': ['states', 'exit', 'lobby']}))
        code, text = self.run_cli('replay', self.bundle, '--build', self.exe(), '--session', session)
        self.assertEqual(code, 0)
        self.assertIn('does not advertise native input playback', text)
        self.assertFalse((session/'control.txt').exists())

    def test_replay_refuses_abi_mismatch(self):
        syn.write(self.bundle)
        session = self.dir/'session'
        session.mkdir()
        (session/'status.json').write_text(json.dumps({'abi': 'other', 'commands': ['replay']}))
        code, text = self.run_cli('replay', self.bundle, '--build', self.exe(), '--session', session)
        self.assertEqual(code, 2)
        self.assertIn('ABI mismatch', text)

    def test_replay_drives_control_inbox_when_native_supports_it(self):
        syn.write(self.bundle, meta={'exe_sha256': hashlib.sha256(b'game').hexdigest()})
        session = self.dir/'session'
        session.mkdir()
        (session/'status.json').write_text(json.dumps({'abi': 'yi-native-v2-exec1', 'commands': ['replay']}))

        def fake_native():                       # stands in for the C control inbox
            for _ in range(200):
                inbox = session/'control.txt'
                if inbox.exists():
                    token, action = inbox.read_text().split()
                    (session/'control-result.json').write_text(json.dumps({'id': token, 'result': 'ok' if action == 'replay' else 'bad'}))
                    return
                time.sleep(0.02)
        thread = threading.Thread(target=fake_native)
        thread.start()
        code, text = self.run_cli('replay', self.bundle, '--build', self.exe(), '--session', session)
        thread.join()
        self.assertEqual((code, 'Replay result: ok' in text), (0, True), text)
        self.assertTrue((session/'replay'/'inputs.jsonl').is_file())
        self.assertFalse((session/'replay'/'log.txt').exists())

    def test_script_runs_as_a_process(self):
        syn.write(self.bundle)
        done = subprocess.run([sys.executable, str(TOOL), 'validate', str(self.bundle)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == '__main__':
    unittest.main()
