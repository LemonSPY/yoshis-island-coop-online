"""Sidekick library and immutable downloads. User data lives outside binaries."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import tempfile
import sys
import urllib.request
import urllib.error
import time
import mario_setup
import profiles as profile_store
import rom_scan
from update_core import Installer, EXE, atomic_json, download, read_json, safe_extract

REPO = 'LemonSPY/yoshis-island-coop-online'
APP_VERSION = '0.3.0-preview.15'
STATE_ABI = 'yi-native-v2-exec1'
def newer(candidate, installed):
    """Compare our numeric release tags, including numbered preview builds."""
    def key(value):
        match=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-preview\.(\d+))?',value)
        if not match: raise ValueError('Unrecognized release version: '+value)
        return tuple(map(int,match.group(1,2,3)))+(1 if match[4] is None else 0,int(match[4] or 0))
    return key(candidate)>key(installed)
# Fallback if the shipped profiles cannot be read; kept identical to the profiles' shim output (tested).
_LEGACY_GAMES = {
    'yoshi': dict(title="Yoshi's Island", lobby='Yoshi Island Co-op',
                  exe=EXE, rom_hash='9b4957466798bbdb5b43a450bbb60b2591ae81d95b891430f62d53ca62e8bc7b'),
    'mario': dict(title='Super Mario World', lobby='Super Mario World',
                  exe='SuperMarioWorldSNESRecomp.exe', rom_hash=None),
}

def _load_games():
    """GAMES comes from sidekick/games/<id>/profile.json (docs/coop-lab.md)."""
    try:
        import profiles
        return profiles.games_from_profiles(profiles.load_profiles())
    except Exception:
        return {key: dict(value) for key, value in _LEGACY_GAMES.items()}

GAMES = _load_games()

class Library:
    def __init__(self, root):
        self.root = Path(root).resolve(); self.root.mkdir(parents=True, exist_ok=True)
        self.settings = read_json(self.root/'settings.json', {})

    def save_settings(self): atomic_json(self.root/'settings.json', self.settings)
    def game_root(self, game): return self.root/'games'/game
    def installer(self, game='yoshi'): return Installer(self.game_root(game)/'installed')
    def current(self, game):
        custom = self.custom_executable(game)
        if custom:
            return custom.parent if custom.is_file() else None
        if game == 'mario':
            value = self.settings.get('mario_exe')
            return Path(value).parent if value and Path(value).is_file() else None
        return self.installer(game).current()

    def custom_executable(self, game):
        value = self.settings.get('native_paths',{}).get(sys.platform,{}).get(game)
        return Path(value) if value else None

    def executable(self, game):
        custom = self.custom_executable(game)
        return custom or self.current(game)/GAMES[game]['exe']

    def register_executable(self, game, path):
        file = Path(path).resolve(strict=True)
        if not file.is_file() or not os.access(file,os.X_OK):
            raise ValueError('Choose an executable game build.')
        expected = GAMES[game]['exe']
        expected = expected if os.name=='nt' else expected.removesuffix('.exe')
        if file.name.casefold()!=expected.casefold():
            raise ValueError(f'Choose {expected} from your installed native co-op build.')
        self.settings.setdefault('native_paths',{}).setdefault(sys.platform,{})[game] = str(file)
        self.save_settings()
    def rom(self, game): return self.game_root(game)/'userdata'/'game.sfc'
    def import_rom(self, game, path):
        data = Path(path).read_bytes()
        if len(data) == 2097664: data = data[512:]
        if GAMES[game]['rom_hash'] and hashlib.sha256(data).hexdigest() != GAMES[game]['rom_hash']:
            raise ValueError('Choose the USA 1.0 Yoshi’s Island ROM.')
        dest = self.rom(game); dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(data)

    def scan_folders(self): return list(self.settings.get('scan_folders', []))
    def add_scan_folder(self, folder):
        path = Path(folder).expanduser().resolve()
        if not path.is_dir(): raise ValueError('Choose a folder that exists.')
        if str(path) not in self.scan_folders():
            self.settings['scan_folders'] = self.scan_folders()+[str(path)]; self.save_settings()
    def forget_scan_folder(self, folder):
        gone = {str(folder), str(Path(folder).expanduser().resolve())}
        kept = [f for f in self.scan_folders() if f not in gone]
        if len(kept) == len(self.scan_folders()): raise ValueError('That folder is not in your list.')
        self.settings['scan_folders'] = kept; self.save_settings()

    def scan(self, progress=lambda count: None, cancelled=lambda: False):
        """Known games in the chosen folders (rom_scan). 'added' marks the ones already set up here."""
        profiles = profile_store.load_profiles()
        # SplitSync's own copies are not "new games found".
        report = rom_scan.scan(self.scan_folders(), profiles, [self.root], progress, cancelled)
        for item in report['found']:
            item['title'] = GAMES[item['game']]['title']
            item['added'] = self.has_rom(item['game'], profiles[item['game']])
        return report

    def has_rom(self, game, profile):
        if game != 'mario': return rom_scan.matches(self.rom(game), profile)
        # Mario's ROM lives inside the player's co-op build.
        return bool(self.current(game)) and rom_scan.matches(mario_setup.rom_path(self.executable(game).parent), profile)

    def import_legacy(self, legacy_root):
        legacy_root = Path(legacy_root)
        old = legacy_root/'installed'
        if not (old/'installed.json').exists(): return False
        running=read_json(legacy_root/'running.json',{})
        if running.get('pid') and process_matches(running['pid'],running.get('exe','')):
            self.settings['migration_pending']=str(legacy_root);self.save_settings();return False
        dest = self.game_root('yoshi')
        # Migration is a copy. The original installation stays usable.
        if not (dest/'installed'/'installed.json').exists():
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copytree(old, dest/'installed', dirs_exist_ok=True)
        if (legacy_root/'userdata').is_dir() and not (dest/'userdata').exists():
            shutil.copytree(legacy_root/'userdata', dest/'userdata')
        self.settings.pop('migration_pending',None)
        self.settings['legacy_imported'] = str(legacy_root); self.save_settings()
        return True

    def releases(self):
        request = urllib.request.Request(f'https://api.github.com/repos/{REPO}/releases', headers={'User-Agent':'Sidekick/'+APP_VERSION})
        with urllib.request.urlopen(request, timeout=20) as response: return json.load(response)

    def latest(self, game='yoshi'):
        channel='preview' if self.settings.get('preview',True) else 'stable'
        url=f'https://raw.githubusercontent.com/{REPO}/HEAD/sidekick/channel-{channel}.json?check={int(time.time())//60}'
        request=urllib.request.Request(url,headers={'User-Agent':'Sidekick/'+APP_VERSION})
        try:
            with urllib.request.urlopen(request,timeout=20) as response:
                catalog=json.loads(response.read(131072).decode('utf-8-sig'))
            manifest=dict(catalog['games'][game])
            manifest['assets']={}
            return manifest
        except urllib.error.HTTPError as error:
            if error.code!=404:raise
        # Compatibility fallback until this channel has its first catalog.
        preview = self.settings.get('preview', True)
        for release in self.releases():
            if release['draft'] or (release['prerelease'] and not preview): continue
            assets = {a['name']:a for a in release['assets']}
            if 'manifest.json' not in assets: continue
            with urllib.request.urlopen(assets['manifest.json']['browser_download_url'], timeout=20) as response:
                manifest = json.loads(response.read().decode('utf-8-sig'))
            manifest['url'] = assets[manifest['asset']]['browser_download_url']
            manifest['assets'] = assets
            return manifest
        raise ValueError('No compatible release is available in this channel.')

    def stage(self, manifest, progress=lambda text: None, fetch=download, exe=EXE, game='yoshi'):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',manifest['version']):raise ValueError('Invalid release version.')
        # Yoshi keeps its original cache folder; other games are prefixed so versions cannot collide.
        cache = self.root/'downloads'/(manifest['version'] if game=='yoshi' else f'{game}-{manifest["version"]}')
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache/'game.zip'
        if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != manifest['sha256']:
            progress('Downloading '+manifest['version']); fetch(manifest['url'], archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != manifest['sha256']: raise ValueError('Download checksum failed.')
        # Validate the actual payload before allowing any live update request.
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            safe_extract(archive, Path(temp))
            if hashlib.sha256((Path(temp)/exe).read_bytes()).hexdigest() != manifest['exe_sha256']:
                raise ValueError('Game checksum failed.')
        atomic_json(cache/'manifest.json', {k:v for k,v in manifest.items() if k != 'assets'})
        return archive

    def activate(self, manifest, archive): return self.installer().install(manifest, archive)

def fingerprint(version):
    return int.from_bytes(hashlib.sha256(version.encode()).digest()[:4], 'big') & 0x0fffffff

def process_matches(pid,expected):
    if sys.platform.startswith('linux'):
        try:return Path(f'/proc/{int(pid)}/exe').resolve(strict=True)==Path(expected).resolve()
        except (OSError,ValueError):return False
    if os.name!='nt':return False
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,int(pid))
    if not handle:return False
    try:
        code=wintypes.DWORD()
        if kernel.GetExitCodeProcess(handle,ctypes.byref(code)) and code.value!=259:return False
        name=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(name))
        if not kernel.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(size)):return True
        return Path(name.value).resolve()==Path(expected).resolve()
    finally:kernel.CloseHandle(handle)
