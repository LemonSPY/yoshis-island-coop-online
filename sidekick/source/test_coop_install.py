"""Co-op build auto-install against a fake download server, with disposable data."""
import hashlib
import io
import os
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import coop_install
import profiles
from library import Library
from update_core import EXE, MAX_DOWNLOAD

ROM = b'fake rom bytes for tests only'
EXE_BYTES = b'MZ fake exe'


def build_zip(extra=None):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr(EXE, EXE_BYTES)
        z.writestr('readme.txt', 'hello')
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return out.getvalue()


class Server(BaseHTTPRequestHandler):
    files = {}
    hits = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Server.hits.append(self.path)
        data = Server.files.get(self.path)
        if data is None:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header('Content-Length', str(len(data))); self.end_headers()
        self.wfile.write(data)


def http_fetch(url, destination):
    """Test stand-in for update_core.download: same shape and limit, plain HTTP to localhost only."""
    assert url.startswith('http://127.0.0.1:'), url
    with urllib.request.urlopen(url, timeout=10) as response, destination.open('wb') as out:
        out.write(response.read(MAX_DOWNLOAD))


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Server)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        Server.files, Server.hits = {}, []
        self.library = Library(Path(self.temp.name)/'data')
        self.zip = build_zip()
        self.profiles = profiles.load_profiles(Path(__file__).resolve().parents[1]/'games')
        # Point the profile at disposable data: a fake ROM fingerprint.
        self.profiles['yoshi']['rom']['sha256'] = [hashlib.sha256(ROM).hexdigest()]
        self.manifest = dict(version='0.1.0-preview.9', sha256=hashlib.sha256(self.zip).hexdigest(),
                             exe_sha256=hashlib.sha256(EXE_BYTES).hexdigest(),
                             url=f'http://127.0.0.1:{self.port}/yoshi.zip')
        Server.files['/yoshi.zip'] = self.zip

    def installer(self, **kw):
        kw.setdefault('manifest_loader', lambda key: dict(self.manifest))
        return coop_install.CoopInstaller(self.library, self.profiles, fetch=http_fetch, platform='win32', **kw)

    def add_rom(self, data=ROM):
        rom = self.library.rom('yoshi')
        rom.parent.mkdir(parents=True, exist_ok=True)
        rom.write_bytes(data)

    def test_needs_verified_rom_first(self):
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.NEEDS_ROM)
        self.add_rom(b'wrong rom')
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.NEEDS_ROM)
        self.assertEqual(Server.hits, [])

    def test_installs_verified_build_and_is_idempotent(self):
        self.add_rom()
        shown = []
        outcome = self.installer().install('yoshi', shown.append)
        self.assertEqual(outcome['status'], coop_install.INSTALLED, outcome)
        current = self.library.current('yoshi')
        self.assertEqual(current.name, '0.1.0-preview.9')
        self.assertEqual((current/EXE).read_bytes(), EXE_BYTES)
        self.assertTrue(any('Downloading' in line for line in shown))
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.UP_TO_DATE)
        self.assertEqual(len(Server.hits), 1)

    def test_bad_checksum_keeps_previous_version(self):
        self.add_rom()
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.INSTALLED)
        saves = self.library.current('yoshi')/'saves'
        saves.mkdir()
        (saves/'slot1.sav').write_bytes(b'player progress')
        newer_zip = build_zip({'extra.txt': 'v10'})
        Server.files['/yoshi.zip'] = newer_zip
        self.manifest.update(version='0.1.0-preview.10', sha256='00' * 32, url=self.manifest['url'])
        outcome = self.installer().install('yoshi')
        self.assertEqual(outcome['status'], coop_install.FAILED)
        self.assertIn('kept', outcome['message'])
        self.assertEqual(self.library.current('yoshi').name, '0.1.0-preview.9')
        self.assertEqual((saves/'slot1.sav').read_bytes(), b'player progress')

    def test_wrong_exe_hash_fails_before_activation(self):
        self.add_rom()
        self.manifest['exe_sha256'] = '11' * 32
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.FAILED)
        self.assertIsNone(self.library.current('yoshi'))

    def test_update_carries_saves_forward_and_keeps_old_version(self):
        self.add_rom()
        self.installer().install('yoshi')
        old = self.library.current('yoshi')
        (old/'saves').mkdir()
        (old/'saves'/'a.sav').write_bytes(b'keep me')
        newer_zip = build_zip({'extra.txt': 'v10'})
        Server.files['/yoshi.zip'] = newer_zip
        self.manifest.update(version='0.1.0-preview.10', sha256=hashlib.sha256(newer_zip).hexdigest())
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.INSTALLED)
        self.assertEqual(self.library.current('yoshi').name, '0.1.0-preview.10')
        self.assertEqual((self.library.current('yoshi')/'saves'/'a.sav').read_bytes(), b'keep me')
        self.assertTrue(old.is_dir())          # rollback target retained

    def test_custom_native_build_overrides(self):
        self.add_rom()
        custom = Path(self.temp.name)/'mine'/(EXE if os.name == 'nt' else EXE.removesuffix('.exe'))
        custom.parent.mkdir()
        custom.write_bytes(b'x')
        custom.chmod(0o755)
        self.library.register_executable('yoshi', custom)
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.SKIPPED)
        self.assertEqual(Server.hits, [])

    def test_manual_source_and_missing_os_are_unavailable(self):
        mario = self.library.rom('mario')
        mario.parent.mkdir(parents=True, exist_ok=True)
        mario.write_bytes(b'rom')
        self.profiles['mario']['rom']['sha256'] = [hashlib.sha256(b'rom').hexdigest()]
        outcome = self.installer().install('mario')
        self.assertEqual(outcome['status'], coop_install.UNAVAILABLE)
        self.assertIn('game-path', outcome['message'])
        self.add_rom()
        linux = coop_install.CoopInstaller(self.library, self.profiles, fetch=http_fetch, platform='linux')
        self.assertEqual(linux.install('yoshi')['status'], coop_install.UNAVAILABLE)
        self.assertEqual(self.installer().install('nope')['status'], coop_install.UNAVAILABLE)

    def test_release_asset_source(self):
        self.add_rom()
        profile = self.profiles['yoshi']
        profile['coop_build']['source'] = {'kind': 'release-asset', 'repo': 'o/r', 'tag': 'v0.2.0', 'asset': 'y.zip'}
        profile['coop_build']['files']['windows'].update(
            sha256=self.manifest['sha256'], exe_sha256=self.manifest['exe_sha256'], url=self.manifest['url'])
        self.assertEqual(profiles.validate_profile(profile), [])
        outcome = self.installer().install('yoshi')
        self.assertEqual((outcome['status'], outcome['version']), (coop_install.INSTALLED, '0.2.0'))

    def test_catalog_package_delegates_to_expansions(self):
        self.add_rom()
        self.profiles['yoshi']['coop_build']['source'] = {'kind': 'catalog-package', 'package_id': 'coop-build', 'game_id': 'yoshis-island'}

        class Fake:
            installed = False
            calls = []

            def available(self, game):
                return [{'packageId': 'coop-build', 'name': 'Co-op build', 'version': '1.0.0'}]

            def status(self, game, package):
                return 'installed' if self.installed else 'missing'

            def install(self, game, package, progress, status=None):
                self.calls.append((game, package['packageId']))
                self.installed = True
        fake = Fake()
        installer = self.installer(expansions=fake)
        self.assertEqual(installer.install('yoshi')['status'], coop_install.INSTALLED)
        self.assertEqual(installer.install('yoshi')['status'], coop_install.UP_TO_DATE)
        self.assertEqual(fake.calls, [('yoshi', 'coop-build')])
        self.assertEqual(self.installer().install('yoshi')['status'], coop_install.UNAVAILABLE)   # signed out

    def test_production_download_refuses_plain_http(self):
        from update_core import download
        with self.assertRaises(ValueError):
            download(f'http://127.0.0.1:{self.port}/yoshi.zip', Path(self.temp.name)/'x')


class TerminalCommand(unittest.TestCase):
    def test_help_lists_command_and_bridge_function_exists(self):
        import main
        self.assertIn('install-build', main.HELP)
        self.assertTrue(callable(main.Terminal.install_coop_build))


if __name__ == '__main__':
    unittest.main()
