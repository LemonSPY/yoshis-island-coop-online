"""Versioned installs. ROMs/configuration/saves are local, never release assets."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import urllib.request
import zipfile

EXE = 'SuperMarioWorld2YoshisIslandSNESRecomp.exe'
MAX_DOWNLOAD = 250 * 1024 * 1024
MAX_EXPANDED = 750 * 1024 * 1024
PROTECTED = {'saves', 'rom.cfg', 'config.ini', 'keybinds.ini', 'update.ini', 'netplay_secret'}

def read_json(path, default=None):
    return json.loads(path.read_text('utf-8')) if path.exists() else default

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.pending')
    with temp.open('w', encoding='utf-8') as out:
        json.dump(value, out, indent=2)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp, path)

def download(url, destination, limit=MAX_DOWNLOAD):
    if not url.startswith('https://'):
        raise ValueError('Updates require HTTPS')
    request = urllib.request.Request(url, headers={'User-Agent': 'YoshiCoopClient/0.1'})
    total = 0
    with urllib.request.urlopen(request, timeout=30) as response, destination.open('wb') as out:
        if not response.geturl().startswith('https://'):
            raise ValueError('Insecure download redirect')
        while block := response.read(1024 * 1024):
            total += len(block)
            if total > limit:
                raise ValueError('Update exceeds download limit')
            out.write(block)

def safe_extract(archive, destination):
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        if sum(i.file_size for i in entries) > MAX_EXPANDED:
            raise ValueError('Update expands beyond size limit')
        seen = set()
        for entry in entries:
            name = entry.filename.replace('\\', '/')
            parts = PurePosixPath(name).parts
            reserved = {'CON', 'PRN', 'AUX', 'NUL'} | {f'{p}{i}' for p in ('COM', 'LPT') for i in range(1,10)}
            if (not parts or name.startswith('/') or ':' in name or
                    any(p in ('..', '.') or p.rstrip(' .') != p or p.split('.')[0].upper() in reserved for p in parts) or
                    stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError('Unsafe update path')
            folded = name.rstrip('/').casefold()
            if folded in seen:
                raise ValueError('Duplicate update path')
            seen.add(folded)
            if parts[0].casefold() in PROTECTED or name.lower().endswith(('.sfc', '.smc', '.srm', '.sav')):
                raise ValueError('Release contains local game data')
        package.extractall(destination)

class Installer:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        # Older clients did not carry the device login into a game update.
        # Recover it locally after upgrading that client; never package/upload it.
        current = self.current()
        if current and current.is_dir() and not (current / 'netplay_secret').exists():
            sources = list((self.root / 'versions').glob('*/netplay_secret'))
            if sources:
                source = max(sources, key=lambda p: p.stat().st_mtime)
                shutil.copy2(source, current / 'netplay_secret')

    def current(self):
        value = read_json(self.root / 'installed.json')
        if not value:
            return None
        version = value['version']
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', version):
            raise ValueError('Invalid installed version')
        return self.root / 'versions' / version

    def install(self, manifest, archive, exe=EXE):
        version = manifest['version']
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', version):
            raise ValueError('Invalid release version')
        digest = hashlib.sha256(Path(archive).read_bytes()).hexdigest()
        if digest != manifest['sha256'].lower():
            raise ValueError('Update checksum mismatch; current version kept')
        versions = self.root / 'versions'
        versions.mkdir(exist_ok=True)
        final = versions / version
        current = self.current()
        if current == final:
            return current
        if final.exists():
            raise ValueError('Version directory already exists; refusing overwrite')
        # Stage everything before changing the active version. A failed update
        # leaves installed.json and all previous saves untouched.
        with tempfile.TemporaryDirectory(prefix='staging-', dir=versions) as temp:
            staged = Path(temp) / 'game'
            staged.mkdir()
            safe_extract(archive, staged)
            binary = staged / exe
            if not binary.is_file() or hashlib.sha256(binary.read_bytes()).hexdigest() != manifest['exe_sha256'].lower():
                raise ValueError('Game executable missing or checksum mismatch')
            if current:
                for name in PROTECTED:
                    source = current / name
                    if source.is_dir():
                        shutil.copytree(source, staged / name)
                    elif source.is_file():
                        shutil.copy2(source, staged / name)
            os.replace(staged, final)
        try:
            atomic_json(self.root / 'installed.json', {'version': version, 'sha256': digest})
        except Exception:
            # The complete version is retained, but never silently activated.
            raise
        return final
