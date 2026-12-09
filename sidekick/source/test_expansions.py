"""Encrypted packages against a local stand-in for the package repo and site."""
import binascii
import hashlib
import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import account
import expansions
from expansions import ExpansionError, Expansions, apply_bps, pack, validate
from library import Library

TOKEN = 'cd' * 32


class FakeAccount:
    signed_in = True
    info = {'id': 'player-1'}

    def _token(self):
        return TOKEN


class Site(BaseHTTPRequestHandler):
    repo = None          # folder served as the package repository
    keys = {}
    key_mode = 'ok'      # ok | missing | wrong

    def log_message(self, *args):
        pass

    def reply(self, status, body, raw=None):
        data = raw if raw is not None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = (Site.repo/self.path.split('?')[0].removeprefix('/repo/'))
        if self.path.startswith('/repo/') and path.is_file():
            return self.reply(200, None, path.read_bytes())
        self.reply(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.headers.get('Authorization') != 'Bearer ' + TOKEN:
            return self.reply(401, {'error': 'unauthorized'})
        if self.path == '/api/client/expansions/key':
            sha = body['cipherSha256']
            if Site.key_mode == 'missing' or sha not in Site.keys:
                return self.reply(503, {'error': 'key_unavailable'})
            key = Site.keys[sha] if Site.key_mode == 'ok' else '00' * 32
            return self.reply(200, {'cipherSha256': sha, 'algorithm': 'AES-256-GCM', 'keyHex': key})
        self.reply(404, {'error': 'not_found'})


def bps(source, target):
    """A minimal valid BPS patch: every byte as TargetRead."""
    def num(value):
        out = bytearray()
        while True:
            x = value & 0x7f
            value >>= 7
            if value == 0:
                out.append(0x80 | x)
                return bytes(out)
            out.append(x)
            value -= 1
    body = b'BPS1' + num(len(source)) + num(len(target)) + num(0)
    body += num(((len(target) - 1) << 2) | 1) + target
    body += binascii.crc32(source).to_bytes(4, 'little') + binascii.crc32(target).to_bytes(4, 'little')
    return body + binascii.crc32(body).to_bytes(4, 'little')


class ExpansionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.repo = root/'repo'
        self.repo.mkdir()
        (self.repo/'catalog.json').write_text('{"schemaVersion": 1, "packages": []}')
        Site.repo, Site.keys, Site.key_mode = self.repo, {}, 'ok'
        account.SITE = self.base
        expansions.RAW = self.base + '/repo'
        self.library = Library(root/'data')
        self.ex = Expansions(self.library, FakeAccount(), catalog_url=expansions.RAW + '/catalog.json')
        self.files = root/'files'
        self.files.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def publish(self, name, data, **options):
        source = self.files/name
        source.write_bytes(data)
        options.setdefault('version', '1.0.0')
        entry, key = pack(self.repo, source, 'yoshis-island', options.pop('package_id', 'test-mod'),
                          options.pop('version'), **options)
        Site.keys[entry['cipherSha256']] = key
        self.ex.refresh(force=True)
        return validate(entry)

    def zipped(self, files):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as z:
            for name, data in files.items():
                z.writestr(name, data)
        return buffer.getvalue()

    def test_copy_install_update_uninstall(self):
        p = self.publish('mod.dat', b'hello', target='mods/mod.dat', required=True)
        self.assertEqual([x['packageId'] for x in self.ex.needed('yoshi')], ['test-mod'])
        self.ex.install('yoshi', p)
        out = self.library.game_root('yoshi')/'expansions'/'mods'/'mod.dat'
        self.assertEqual(out.read_bytes(), b'hello')
        self.assertEqual(self.ex.needed('yoshi'), [])
        p2 = self.publish('mod2.dat', b'hello again', version='1.1.0', target='mods/mod.dat', required=True)
        self.assertEqual(self.ex.status('yoshi', p2), 'update')
        self.ex.install('yoshi', p2)
        self.assertEqual(out.read_bytes(), b'hello again')
        self.ex.uninstall('yoshi', 'test-mod')
        self.assertFalse(out.exists())

    def test_zip_into_game_files_with_backup(self):
        game = self.library.root/'mario-build'
        game.mkdir()
        exe = game/'SuperMarioWorldSNESRecomp.exe'
        exe.write_bytes(b'MZ')
        self.library.settings['mario_exe'] = str(exe)
        (game/'mods').mkdir()
        (game/'mods'/'a.txt').write_text('original')
        data = self.zipped({'pack/mods/a.txt': 'modded', 'pack/mods/b/c.txt': 'new'})
        p = validate(pack(self.repo, self._write('pack.zip', data), 'super-mario-world', 'zip-mod', '1.0.0',
                          install_root='game', strip_root=True)[0])
        Site.keys[p['cipherSha256']] = json.loads((self.repo/'keys.local.json').read_text())[p['cipherSha256']]
        self.ex.refresh(force=True)
        self.ex.install('mario', p)
        self.assertEqual((game/'mods'/'a.txt').read_text(), 'modded')
        self.assertEqual((game/'mods'/'b'/'c.txt').read_text(), 'new')
        self.ex.uninstall('mario', 'zip-mod')
        self.assertEqual((game/'mods'/'a.txt').read_text(), 'original')
        self.assertFalse((game/'mods'/'b').exists())

    def _write(self, name, data):
        path = self.files/name
        path.write_bytes(data)
        return path

    def test_wrong_key_and_missing_key(self):
        p = self.publish('mod.dat', b'secret', target='mod.dat')
        Site.key_mode = 'wrong'
        with self.assertRaisesRegex(ExpansionError, 'integrity'):
            self.ex.install('yoshi', p)
        Site.key_mode = 'missing'
        with self.assertRaisesRegex(ExpansionError, "isn't ready"):
            self.ex.install('yoshi', p)
        self.assertEqual(self.ex.state('yoshi'), {})

    def test_tampered_object_is_rejected(self):
        p = self.publish('mod.dat', b'secret', target='mod.dat')
        obj = self.repo/'objects'/p['cipherSha256'][:2]/(p['cipherSha256'] + '.enc')
        obj.write_bytes(b'x' + obj.read_bytes()[1:])
        with self.assertRaisesRegex(ExpansionError, 'download correctly'):
            self.ex.install('yoshi', p)

    def test_unsafe_catalog_entries(self):
        p = self.publish('mod.dat', b'x', target='mod.dat')
        for change in ({'target': '../evil.dll'}, {'target': 'C:/evil'}, {'target': 'saves/slot1'},
                       {'url': 'https://evil.example/x'}, {'installKind': 'shell'}, {'cipherBytes': 5}):
            with self.subTest(change):
                with self.assertRaises(ExpansionError):
                    validate({**p, **change})
        with self.assertRaises(ExpansionError):
            pack(self.repo, self._write('game.sfc', b'rom'), 'yoshis-island', 'rom', '1.0.0', target='x.dat')
        bad = self._write('bad.zip', self.zipped({'../escape.txt': 'x'}))
        with self.assertRaises(ExpansionError):
            pack(self.repo, bad, 'yoshis-island', 'bad', '1.0.0')

    def test_owner_only_packages_are_hidden(self):
        self.publish('mod.dat', b'x', target='mod.dat', audience='owner')
        self.assertEqual(self.ex.available('yoshi'), [])
        expansions.OWNERS.add(expansions.owner_hash('player-1'))
        try:
            self.assertEqual(len(self.ex.available('yoshi')), 1)
        finally:
            expansions.OWNERS.discard(expansions.owner_hash('player-1'))

    def test_bps_patch_needs_matching_rom(self):
        rom, patched = b'\x01\x02\x03\x04' * 64, b'\x09\x08' * 100
        self.assertEqual(apply_bps(bps(rom, patched), rom), patched)
        clean = self._write('clean.bin', rom)
        p = self.publish('mod.bps', bps(rom, patched), target='patched/game.sfc',
                         base_sha256=hashlib.sha256(rom).hexdigest())
        with self.assertRaisesRegex(ExpansionError, 'clean'):
            self.ex.install('yoshi', p, base_rom=self._write('other.bin', b'nope'))
        self.ex.install('yoshi', p, base_rom=clean)
        self.assertEqual((self.library.game_root('yoshi')/'expansions'/'patched'/'game.sfc').read_bytes(), patched)

    def test_failed_install_rolls_back(self):
        p = self.publish('a.zip', self.zipped({'one.txt': '1', 'two.txt': '2'}), target='pack')
        root = self.library.game_root('yoshi')/'expansions'/'pack'
        root.mkdir(parents=True)
        (root/'one.txt').write_text('mine')
        real = os.replace
        calls = []

        def flaky(src, dst):
            calls.append(dst)
            if str(dst).endswith('two.txt') and 'stage' not in str(dst) and 'aside' not in str(dst):
                raise OSError('disk full')
            return real(src, dst)
        expansions.os.replace = flaky
        try:
            with self.assertRaises(OSError):
                self.ex.install('yoshi', p)
        finally:
            expansions.os.replace = real
        self.assertEqual((root/'one.txt').read_text(), 'mine')
        self.assertFalse((root/'two.txt').exists())
        self.assertEqual(self.ex.state('yoshi'), {})


if __name__ == '__main__':
    unittest.main()
