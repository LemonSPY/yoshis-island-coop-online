"""Encrypted game expansions (mods) from the SplitSync package repository.

The package repository is public. It holds catalog.json (what each package is,
which game it belongs to, where it goes) and encrypted objects. The launcher
downloads an object, asks the SplitSync site for its key with the player's
sign-in, decrypts it (AES-256-GCM), checks every hash, and installs it where
the catalog says. Keys never live in the repository or in this launcher.

Full catalog reference: README.md in the package repository.
"""
import binascii
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

from account import AccountError, _request
from update_core import atomic_json, read_json, safe_extract

MODS_REPO = os.environ.get('SPLITSYNC_MODS_REPO', 'devinmarrazzo-dot/cybersecurityctf')
RAW = os.environ.get('SPLITSYNC_MODS_RAW', f'https://raw.githubusercontent.com/{MODS_REPO}/HEAD').rstrip('/')
CATALOG_URL = RAW + '/catalog.json'
SCHEMA = 1
MAX_PACKAGE = 2 * 1024**3          # encrypted or decrypted, per package
# Launcher game key -> catalog gameId.
GAME_IDS = {'yoshi': 'yoshis-island', 'mario': 'super-mario-world'}
CATALOG_GAMES = {v: k for k, v in GAME_IDS.items()}
# SHA-256 of the SplitSync account ids that may encrypt packages. The site
# checks again before it stores a key, so this only decides what the UI shows.
OWNERS = {'c27daafb7a8141e3a4c9c9fe5858c8f56cb59dd88367114558d82bcffd0637b5'}
ID = re.compile(r'^[a-z][a-z0-9-]{0,39}$')
VERSION = re.compile(r'^\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?$')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
SAVE_PARTS = {'saves', 'userdata', 'rom.cfg', 'config.ini', 'keybinds.ini', 'update.ini', 'netplay_secret'}
GAME_IMAGE = ('.sfc', '.smc', '.srm', '.sav', '.state')
URL_HOSTS = ('https://raw.githubusercontent.com/', 'https://github.com/',
             'https://objects.githubusercontent.com/')


class ExpansionError(Exception):
    """A package problem with a message the player can act on."""


class NeedsPackages(ValueError):
    """Launch stopped because required packages are missing or out of date."""

    def __init__(self, game, packages):
        names = ', '.join(p['name'] for p in packages)
        super().__init__(f'Required download: {names}. Installing it first…')
        self.game, self.packages = game, packages


def owner_hash(account_id):
    return hashlib.sha256(str(account_id or '').encode()).hexdigest()


def is_owner(account):
    return bool(account and account.signed_in and owner_hash(account.info.get('id')) in OWNERS)


def version_key(value):
    match = re.match(r'^(\d+)\.(\d+)\.(\d+)(?:-(.+))?$', value)
    major, minor, patch, pre = match.groups()
    return (int(major), int(minor), int(patch), pre is None, pre or '')


def safe_relative(value, what='target'):
    """A relative folder/file path that cannot leave its install root."""
    if not isinstance(value, str) or not value or '\\' in value or value.startswith('/') or ':' in value:
        raise ExpansionError(f'Package {what} must be a relative path.')
    parts = PurePosixPath(value).parts
    for part in parts:
        if part in ('.', '..') or part.rstrip(' .') != part or re.search(r'[<>:"|?*\x00-\x1f]', part):
            raise ExpansionError(f'Package {what} is not a safe path: {value}')
    if parts[0].casefold() in SAVE_PARTS:
        raise ExpansionError('Packages may not write over saves or game settings.')
    return value


def validate(entry):
    """Normalise one catalog entry. Everything in the catalog is untrusted."""
    if not isinstance(entry, dict):
        raise ExpansionError('Catalog entry is not an object.')
    p = dict(entry)
    for key in ('gameId', 'packageId'):
        if not isinstance(p.get(key), str) or not ID.match(p[key]):
            raise ExpansionError(f'Catalog entry has a bad {key}.')
    if not isinstance(p.get('version'), str) or not VERSION.match(p['version']):
        raise ExpansionError(f"{p['packageId']}: bad version.")
    p.setdefault('name', p['packageId'])
    p.setdefault('description', '')
    for key in ('name', 'description'):
        if not isinstance(p[key], str) or len(p[key]) > 600:
            raise ExpansionError(f"{p['packageId']}: bad {key}.")
    p.setdefault('installKind', 'copy')
    p.setdefault('installRoot', 'expansions')
    p.setdefault('launch', 'managed')
    p.setdefault('audience', 'everyone')
    p.setdefault('overwrite', 'replace')
    for key in ('required', 'stripRoot', 'enabled'):
        p.setdefault(key, key == 'enabled')
        if not isinstance(p[key], bool):
            raise ExpansionError(f"{p['packageId']}: {key} must be true or false.")
    choices = {'installKind': ('copy', 'zip', 'bps-patch'), 'installRoot': ('expansions', 'game'),
               'launch': ('managed', 'standalone'), 'audience': ('everyone', 'owner'),
               'overwrite': ('replace', 'keep')}
    for key, allowed in choices.items():
        if p[key] not in allowed:
            raise ExpansionError(f"{p['packageId']}: {key} must be one of {', '.join(allowed)}.")
    if p['installKind'] == 'zip' and p['launch'] == 'standalone':
        raise ExpansionError(f"{p['packageId']}: a zip package cannot be standalone.")
    if p['installKind'] == 'bps-patch':
        if not HEX64.match(str(p.get('baseSha256', ''))):
            raise ExpansionError(f"{p['packageId']}: BPS packages need baseSha256.")
        if p['installRoot'] != 'expansions':
            raise ExpansionError(f"{p['packageId']}: patched games install under expansions.")
    target = p.get('target', '' if p['installKind'] == 'zip' else None)
    p['target'] = safe_relative(target) if target else ''
    if p['installKind'] != 'zip' and not p['target']:
        raise ExpansionError(f"{p['packageId']}: target is required.")
    if p['installKind'] != 'zip' and p['target'].lower().endswith(GAME_IMAGE) and p['installKind'] == 'copy':
        raise ExpansionError(f"{p['packageId']}: full game images and saves are not packages.")
    for key in ('cipherSha256', 'plainSha256'):
        if not HEX64.match(str(p.get(key, ''))):
            raise ExpansionError(f"{p['packageId']}: bad {key}.")
    for key in ('cipherBytes', 'plainBytes'):
        if not isinstance(p.get(key), int) or not 0 < p[key] <= MAX_PACKAGE:
            raise ExpansionError(f"{p['packageId']}: bad {key}.")
    if p['cipherBytes'] != p['plainBytes']:
        raise ExpansionError(f"{p['packageId']}: sizes do not match.")
    if not re.fullmatch(r'[0-9a-f]{24}', str(p.get('nonce', ''))) or \
            not re.fullmatch(r'[0-9a-f]{32}', str(p.get('tag', ''))):
        raise ExpansionError(f"{p['packageId']}: bad nonce or tag.")
    default = f"{RAW}/objects/{p['cipherSha256'][:2]}/{p['cipherSha256']}.enc"
    p['url'] = p.get('url') or default
    if not isinstance(p['url'], str) or not (p['url'] == default or p['url'].startswith(URL_HOSTS)):
        raise ExpansionError(f"{p['packageId']}: download must come from GitHub.")
    if 'minLauncher' in p and (not isinstance(p['minLauncher'], str) or not VERSION.match(p['minLauncher'].lstrip('v'))):
        raise ExpansionError(f"{p['packageId']}: bad minLauncher.")
    return p


def parse_catalog(data):
    if not isinstance(data, dict) or data.get('schemaVersion') != SCHEMA or not isinstance(data.get('packages'), list):
        raise ExpansionError('The package catalog is a newer or unknown format. Update SplitSync.')
    packages, problems = [], []
    for entry in data['packages']:
        try:
            packages.append(validate(entry))
        except ExpansionError as error:
            problems.append(str(error))
    return packages, problems


def fetch_catalog(url=None, timeout=15):
    request = urllib.request.Request((url or CATALOG_URL) + f'?t={int(time.time()) // 30}',
                                     headers={'User-Agent': 'SplitSync', 'Cache-Control': 'no-cache'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return parse_catalog(json.loads(response.read(4 * 1024 * 1024)))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise ExpansionError("Can't reach the package list. Check your internet connection.") from error


# BPS (beat patch) ──────────────────────────────────────────────────────────

def apply_bps(patch, source):
    """Apply a BPS patch. Checks the patch, source and output CRC32s."""
    if len(patch) < 16 or patch[:4] != b'BPS1':
        raise ExpansionError('Not a BPS patch.')
    if binascii.crc32(patch[:-4]) != int.from_bytes(patch[-4:], 'little'):
        raise ExpansionError('The BPS patch is damaged.')
    pos = 4

    def number():
        nonlocal pos
        value, shift = 0, 1
        while True:
            byte = patch[pos]; pos += 1
            value += (byte & 0x7f) * shift
            if byte & 0x80:
                return value
            shift <<= 7
            value += shift

    source_size, target_size, meta = number(), number(), number()
    pos += meta
    if source_size != len(source) or binascii.crc32(source) != int.from_bytes(patch[-12:-8], 'little'):
        raise ExpansionError('This patch is for a different ROM.')
    if target_size > MAX_PACKAGE:
        raise ExpansionError('The patched game is too large.')
    out = bytearray(target_size)
    out_pos = source_rel = target_rel = 0
    end = len(patch) - 12
    while pos < end:
        data = number()
        action, length = data & 3, (data >> 2) + 1
        if out_pos + length > target_size:
            raise ExpansionError('The BPS patch is damaged.')
        if action == 0:
            out[out_pos:out_pos + length] = source[out_pos:out_pos + length]
        elif action == 1:
            out[out_pos:out_pos + length] = patch[pos:pos + length]; pos += length
        else:
            offset = number()
            offset = -(offset >> 1) if offset & 1 else offset >> 1
            if action == 2:
                source_rel += offset
                if source_rel < 0 or source_rel + length > len(source):
                    raise ExpansionError('The BPS patch is damaged.')
                out[out_pos:out_pos + length] = source[source_rel:source_rel + length]
                source_rel += length
            else:
                target_rel += offset
                if target_rel < 0:
                    raise ExpansionError('The BPS patch is damaged.')
                for _ in range(length):     # may overlap what it is writing
                    out[out_pos] = out[target_rel]; out_pos += 1; target_rel += 1
                continue
        out_pos += length
    if out_pos != target_size or binascii.crc32(out) != int.from_bytes(patch[-8:-4], 'little'):
        raise ExpansionError('The patched game did not come out right.')
    return bytes(out)


# crypto ────────────────────────────────────────────────────────────────────

def _aes():
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    return Cipher, algorithms, modes


def encrypt_stream(source, destination, key, nonce, progress=lambda done: None):
    """Encrypt source → destination; returns (tag, plain sha, plain bytes, cipher sha)."""
    Cipher, algorithms, modes = _aes()
    encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    plain, cipher, size = hashlib.sha256(), hashlib.sha256(), 0
    with open(source, 'rb') as src, open(destination, 'xb') as out:
        while chunk := src.read(1 << 20):
            plain.update(chunk); size += len(chunk)
            data = encryptor.update(chunk); cipher.update(data); out.write(data)
            progress(size)
        data = encryptor.finalize(); cipher.update(data); out.write(data)
    return encryptor.tag, plain.hexdigest(), size, cipher.hexdigest()


def decrypt_stream(source, destination, key, nonce, tag):
    """Decrypt and authenticate; the output is only trustworthy if this returns."""
    Cipher, algorithms, modes = _aes()
    from cryptography.exceptions import InvalidTag
    decryptor = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
    digest, size = hashlib.sha256(), 0
    try:
        with open(source, 'rb') as src, open(destination, 'wb') as out:
            while chunk := src.read(1 << 20):
                data = decryptor.update(chunk); digest.update(data); size += len(data); out.write(data)
            data = decryptor.finalize(); digest.update(data); size += len(data); out.write(data)
    except InvalidTag:
        raise ExpansionError('The package failed its integrity check (wrong key or damaged file).') from None
    return digest.hexdigest(), size


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


# install state ─────────────────────────────────────────────────────────────

class Expansions:
    """Install, update and remove packages for each game."""

    def __init__(self, library, account, catalog_url=None):
        self.library, self.account = library, account
        self.catalog_url = catalog_url
        self.packages, self.problems, self.fetched = [], [], 0
        cached = read_json(self.cache_path, None)
        if cached:                       # last good list, so offline launches still know requirements
            try:
                self.packages, self.problems = parse_catalog(cached)
            except ExpansionError:
                pass

    @property
    def cache_path(self):
        return self.library.root/'expansions-catalog.json'

    def state_path(self, game):
        return self.library.game_root(game)/'expansions.json'

    def state(self, game):
        return read_json(self.state_path(game), {}) or {}

    def refresh(self, force=False):
        if force or time.time() - self.fetched > 30:
            self.packages, self.problems = fetch_catalog(self.catalog_url)
            self.fetched = time.time()
            atomic_json(self.cache_path, {'schemaVersion': SCHEMA, 'packages': self.packages})
        return self.packages

    def base_rom(self, game):
        """The player's own verified clean ROM for BPS packages, if they added one."""
        if game == 'yoshi':
            rom = self.library.rom('yoshi')
            return rom if rom.exists() else None
        try:
            import mario_setup
            rom = mario_setup.rom_path(self.library.executable('mario').parent)
            return rom if rom and Path(rom).exists() else None
        except (OSError, ValueError, TypeError):
            return None

    def available(self, game, refresh=True):
        """Newest visible version of each package for a launcher game key."""
        if refresh:
            self.refresh()
        from library import APP_VERSION, newer
        owner = is_owner(self.account)
        best = {}
        for p in self.packages:
            if CATALOG_GAMES.get(p['gameId']) != game or not p['enabled']:
                continue
            if p['audience'] == 'owner' and not owner:
                continue
            if 'minLauncher' in p and newer(p['minLauncher'].lstrip('v'), APP_VERSION):
                continue
            if p['packageId'] not in best or version_key(p['version']) > version_key(best[p['packageId']]['version']):
                best[p['packageId']] = p
        return sorted(best.values(), key=lambda p: (not p['required'], p['name'].casefold()))

    def status(self, game, package):
        record = self.state(game).get(package['packageId'])
        if not record:
            return 'missing'
        try:
            root = self.install_root(game, package)
        except ExpansionError:
            return 'missing'
        if any(not (root/name).exists() for name in record.get('files', [])):
            return 'missing'
        if record.get('plainSha256') != package['plainSha256']:
            return 'update'
        return 'installed'

    def needed(self, game, refresh=True):
        """Required packages that are missing or out of date."""
        return [p for p in self.available(game, refresh) if p['required'] and self.status(game, p) != 'installed']

    def install_root(self, game, package):
        if package['installRoot'] == 'game':
            exe = self.library.executable(game)
            if not exe.exists():
                raise ExpansionError(f"Install {self.library_title(game)} first; this package goes into its game files.")
            return exe.parent.resolve()
        return (self.library.game_root(game)/'expansions').resolve()

    def library_title(self, game):
        from library import GAMES
        return GAMES[game]['title']

    def _key(self, package):
        if not self.account or not self.account.signed_in:
            raise ExpansionError('Sign in to install packages.')
        try:
            reply = _request('POST', '/api/client/expansions/key',
                             {'cipherSha256': package['cipherSha256']}, self.account._token())
        except AccountError as error:
            if error.code == 'key_unavailable' or error.status == 503:
                raise ExpansionError(f"{package['name']} isn't ready yet. Try again later.") from None
            if error.status == 404:
                raise ExpansionError(f"{package['name']} isn't published on SplitSync yet.") from None
            raise ExpansionError(str(error)) from None
        if reply.get('cipherSha256') != package['cipherSha256'] or reply.get('algorithm') != 'AES-256-GCM' \
                or not HEX64.match(str(reply.get('keyHex', ''))):
            raise ExpansionError('SplitSync sent a bad package key.')
        return bytes.fromhex(reply['keyHex'])

    def _download(self, package, destination, progress, cancelled):
        request = urllib.request.Request(package['url'], headers={'User-Agent': 'SplitSync'})
        digest, size = hashlib.sha256(), 0
        try:
            with urllib.request.urlopen(request, timeout=30) as response, open(destination, 'wb') as out:
                while chunk := response.read(1 << 16):
                    if cancelled():
                        raise ExpansionError('Download cancelled.')
                    size += len(chunk)
                    if size > package['cipherBytes']:
                        raise ExpansionError(f"{package['name']} is larger than the catalog says.")
                    digest.update(chunk); out.write(chunk)
                    progress(size, package['cipherBytes'])
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ExpansionError(f"Couldn't download {package['name']}. Check your connection.") from error
        if size != package['cipherBytes'] or digest.hexdigest() != package['cipherSha256']:
            raise ExpansionError(f"{package['name']} did not download correctly. Try again.")

    def install(self, game, package, progress=lambda done, total: None, cancelled=lambda: False,
                base_rom=None, status=lambda text: None):
        """Download, verify, decrypt and install one package; all or nothing."""
        if package['installKind'] == 'bps-patch' and base_rom is None:
            base_rom = self.base_rom(game)
        root = self.install_root(game, package)
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.splitsync-', dir=root) as work:
            work = Path(work)
            status(f"Downloading {package['name']}…")
            self._download(package, work/'object.enc', progress, cancelled)
            status(f"Unlocking {package['name']}…")
            key = self._key(package)
            plain_sha, plain_size = decrypt_stream(work/'object.enc', work/'plain', key,
                                                   bytes.fromhex(package['nonce']), bytes.fromhex(package['tag']))
            del key
            if plain_sha != package['plainSha256'] or plain_size != package['plainBytes']:
                raise ExpansionError(f"{package['name']} failed its integrity check.")
            (work/'object.enc').unlink()
            stage = work/'stage'
            stage.mkdir()
            status(f"Installing {package['name']}…")
            if package['installKind'] == 'zip':
                files = self._unzip(work/'plain', stage, package)
            elif package['installKind'] == 'bps-patch':
                if not base_rom:
                    raise ExpansionError(f"{package['name']} needs your own clean game ROM.")
                rom = Path(base_rom).read_bytes()
                if hashlib.sha256(rom).hexdigest() != package['baseSha256']:
                    raise ExpansionError("That ROM isn't the clean copy this patch needs.")
                out = stage/package['target']
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(apply_bps((work/'plain').read_bytes(), rom))
                files = [package['target']]
            else:
                out = stage/package['target']
                out.parent.mkdir(parents=True, exist_ok=True)
                os.replace(work/'plain', out)
                files = [package['target']]
            self._commit(game, package, root, stage, files, work)
        status(f"{package['name']} {package['version']} installed.")

    def _unzip(self, archive, stage, package):
        try:
            with zipfile.ZipFile(archive) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_PACKAGE:
                    raise ExpansionError(f"{package['name']} unpacks too large.")
        except zipfile.BadZipFile:
            raise ExpansionError(f"{package['name']} is not a valid zip.") from None
        raw = stage.parent/'unzipped'
        try:
            safe_extract(archive, raw)
        except ValueError as error:
            raise ExpansionError(f"{package['name']}: {error}.") from None
        top = raw
        entries = list(raw.iterdir())
        if package['stripRoot'] and len(entries) == 1 and entries[0].is_dir():
            top = entries[0]
        dest = stage/package['target'] if package['target'] else stage
        shutil.copytree(top, dest, dirs_exist_ok=True)
        files = sorted(p.relative_to(stage).as_posix() for p in stage.rglob('*') if p.is_file())
        for name in files:
            safe_relative(name, 'file')
        if not files:
            raise ExpansionError(f"{package['name']} is empty.")
        return files

    def _commit(self, game, package, root, stage, files, work):
        """Move staged files into place; on any failure put everything back."""
        state = self.state(game)
        previous = state.get(package['packageId'], {})
        old_files = set(previous.get('files', []))
        backups = dict(previous.get('backups', {}))
        backup_dir = root/'.splitsync-backups'/package['packageId']
        done, moved_aside, skipped = [], [], []
        try:
            for name in files:
                target = (root/name).resolve()
                if root not in target.parents:
                    raise ExpansionError('Package path leaves its folder.')
                if target.exists() and name not in old_files:
                    if package['overwrite'] == 'keep':
                        skipped.append(name); continue
                    if name not in backups:      # a file this package does not own: keep a copy
                        keep = backup_dir/name
                        keep.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(target, keep)
                        backups[name] = keep.relative_to(root).as_posix()
                if target.exists():
                    aside = work/'aside'/name
                    aside.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(target, aside); moved_aside.append((target, aside))
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage/name, target); done.append(target)
        except Exception:
            for target in done:
                target.unlink(missing_ok=True)
            for target, aside in moved_aside:
                os.replace(aside, target)
            raise
        installed = [f for f in files if f not in skipped]
        for stale in old_files - set(installed):     # files the old version had and this one doesn't
            self._remove_file(root, stale, backups)
        state[package['packageId']] = {
            'version': package['version'], 'name': package['name'], 'root': package['installRoot'],
            'plainSha256': package['plainSha256'], 'cipherSha256': package['cipherSha256'],
            'files': installed, 'backups': {k: v for k, v in backups.items() if k in installed},
            'installedAt': int(time.time()),
        }
        atomic_json(self.state_path(game), state)

    def _remove_file(self, root, name, backups):
        target = (root/name).resolve()
        if root in target.parents:
            target.unlink(missing_ok=True)
            if name in backups and (root/backups[name]).exists():
                os.replace(root/backups[name], target)
            parent = target.parent
            while parent != root and parent.exists() and not any(parent.iterdir()):
                parent.rmdir(); parent = parent.parent

    def uninstall(self, game, package_id):
        state = self.state(game)
        record = state.pop(package_id, None)
        if not record:
            raise ExpansionError('That package is not installed.')
        package = {'installRoot': record.get('root', 'expansions')}
        root = self.install_root(game, package)
        for name in record.get('files', []):
            self._remove_file(root, name, record.get('backups', {}))
        atomic_json(self.state_path(game), state)

    def launch_target(self, game, package):
        """A verified standalone package's file, if installed and unchanged."""
        record = self.state(game).get(package['packageId'])
        if package['launch'] != 'standalone' or not record:
            return None
        path = self.install_root(game, package)/package['target']
        return path if path.exists() and file_sha256(path) == package['plainSha256'] else None


# packing (owner only) ──────────────────────────────────────────────────────

def pack(repo, source, game_id, package_id, version, target='', install_kind=None, install_root='expansions',
         name=None, description='', required=False, launch='managed', audience='everyone', strip_root=False,
         overwrite='replace', base_sha256=None, progress=lambda done: None):
    """Encrypt a file into a local copy of the package repository.

    Writes objects/<xx>/<sha>.enc, adds the entry to catalog.json and keeps the
    key in keys.local.json (ignored by git). Returns (entry, key_hex).
    """
    repo, source = Path(repo).resolve(), Path(source).resolve()
    catalog_path = repo/'catalog.json'
    catalog = read_json(catalog_path, None)
    if not catalog or catalog.get('schemaVersion') != SCHEMA:
        raise ExpansionError('Choose the package repository folder (the one with catalog.json).')
    if not source.is_file():
        raise ExpansionError('Choose a file to encrypt.')
    if source.suffix.lower() in GAME_IMAGE + ('.nes', '.gba', '.gbc', '.gb', '.n64', '.z64', '.iso', '.cue', '.bin'):
        raise ExpansionError('Full game images and saves are not packages. Use a mod file or a BPS patch.')
    install_kind = install_kind or ('zip' if source.suffix.lower() == '.zip' else
                                    'bps-patch' if source.suffix.lower() == '.bps' else 'copy')
    if install_kind == 'zip':
        try:
            safe_extract_check(source)
        except ValueError as error:
            raise ExpansionError(f'That zip cannot be a package: {error}.') from None
    if any(p['gameId'] == game_id and p['packageId'] == package_id and p['version'] == version
           for p in catalog['packages']):
        raise ExpansionError('That package version already exists. Raise the version.')
    key, nonce = os.urandom(32), os.urandom(12)
    temp = repo/f'.pack-{os.getpid()}.tmp'
    try:
        tag, plain_sha, size, cipher_sha = encrypt_stream(source, temp, key, nonce, progress)
        entry = {'gameId': game_id, 'packageId': package_id, 'version': version,
                 'name': name or package_id, 'description': description, 'required': required,
                 'audience': audience, 'installKind': install_kind, 'installRoot': install_root,
                 'target': target, 'launch': launch}
        if install_kind == 'zip':
            entry.update(stripRoot=strip_root, overwrite=overwrite)
        if base_sha256:
            entry['baseSha256'] = base_sha256
        entry.update(cipherSha256=cipher_sha, cipherBytes=size, plainSha256=plain_sha, plainBytes=size,
                     nonce=nonce.hex(), tag=tag.hex())
        validate(entry)
        obj = repo/'objects'/cipher_sha[:2]/f'{cipher_sha}.enc'
        obj.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temp, obj)
    finally:
        if temp.exists():
            temp.unlink()
    catalog['packages'].append(entry)
    catalog['packages'].sort(key=lambda p: (p['gameId'], p['packageId'], version_key(p['version'])))
    atomic_json(catalog_path, catalog)
    keys_path = repo/'keys.local.json'
    keys = read_json(keys_path, {}) or {}
    keys[cipher_sha] = key.hex()
    atomic_json(keys_path, keys)
    return entry, key.hex()


def safe_extract_check(archive):
    """Run the same zip checks the installer will, without keeping the files."""
    with tempfile.TemporaryDirectory() as temp:
        safe_extract(archive, temp)


def upload_keys(repo, account):
    """Send keys in keys.local.json to the site. Returns (sent, pending, message)."""
    repo = Path(repo)
    keys = read_json(repo/'keys.local.json', {}) or {}
    done_path = repo/'keys-sent.local.json'
    done = set(read_json(done_path, []) or [])
    sent, pending, message = [], [], ''
    for cipher_sha, key_hex in keys.items():
        if cipher_sha in done:
            continue
        try:
            _request('POST', '/api/client/expansions/keys',
                     {'cipherSha256': cipher_sha, 'keyHex': key_hex}, account._token())
            sent.append(cipher_sha)
        except AccountError as error:
            pending.append(cipher_sha)
            message = ("SplitSync can't store package keys yet; they stay in keys.local.json."
                       if error.status in (404, 405) else str(error))
    if sent:
        atomic_json(done_path, sorted(done | set(sent)))
    return sent, pending, message
