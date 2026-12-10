"""Load a signed code patch before the launcher's own modules (packaged builds only).

A full release ships an installer. A code patch ships only the launcher's own
Python modules and data files (a few hundred KB) for an installed build. Patches
are downloaded by updater.install_patch into <data>/patches/<version>/ and
activated on the next start, here.

Before any patched module is used, this checks:
- the Ed25519 signature of patch.json against PUBLIC_KEY (the private key is a
  GitHub Actions secret; with no PUBLIC_KEY set, patches are switched off);
- that the patch is newer than this installed build and made for it (`base`);
- the SHA-256 of every file listed in patch.json.

Rollback: each start counts as a try until the launcher reports it is up
(mark_good). A patch that fails to come up twice is set aside and the previous
good patch, or the installed build, is used instead.

This file and app.py are never patched; they change only with a full release.
Nothing here may import a patchable module (library, paths, ...) before the
patch is in place, or the installed copy would be cached instead.
"""
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time

# Ed25519 public key (hex) for patch signatures. None: patches are not used.
PUBLIC_KEY = None
SCHEMA = 1
MAX_TRIES = 2


def newer(candidate, installed):
    """Same ordering as library.newer, kept here so nothing patchable is imported early."""
    def key(value):
        match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-preview\.(\d+))?', value)
        if not match:
            raise ValueError('Unrecognized release version: ' + value)
        return tuple(map(int, match.group(1, 2, 3))) + (1 if match[4] is None else 0, int(match[4] or 0))
    return key(candidate) > key(installed)


def build_version():
    """The installed build's version (written into packaged builds as build.json); None from source."""
    base = getattr(sys, '_MEIPASS', None)
    if not base:
        return None
    try:
        return json.loads((Path(base)/'build.json').read_text('utf-8'))['version']
    except (OSError, ValueError, KeyError):
        return None


def data_root():
    """Same as paths.DATA_DIR (paths is patchable, so it is not imported here)."""
    if os.name == 'nt':
        local = Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData'/'Local'))
    elif sys.platform == 'darwin':
        local = Path.home()/'Library'/'Application Support'
    else:
        local = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local'/'share'))
    return Path(os.environ.get('SIDEKICK_DATA_ROOT', local/'Sidekick'))


def patches_root(root=None):
    return Path(root or data_root())/'patches'


class PatchError(ValueError):
    """The patch is unsigned, damaged, or not for this build."""


def verify_signature(manifest_bytes, signature_hex, public_key=None):
    public_key = public_key if public_key is not None else PUBLIC_KEY
    if not public_key:
        raise PatchError('Patches are not enabled in this build.')
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(bytes.fromhex(signature_hex.strip()),
                                                                              manifest_bytes)
    except (InvalidSignature, ValueError):
        raise PatchError('The patch signature is not valid.') from None


def check_manifest(manifest, build):
    if manifest.get('schema') != SCHEMA:
        raise PatchError('Unknown patch format.')
    version, base = manifest.get('version', ''), manifest.get('base', '')
    if not build:
        raise PatchError('Patches only apply to installed builds.')
    if not newer(version, build):
        raise PatchError(f'Patch {version} is not newer than this build ({build}).')
    if newer(base, build):
        raise PatchError(f'Patch {version} needs build {base} or newer; this is {build}.')
    for name, digest in manifest.get('files', {}).items():
        parts = Path(name).parts
        if (not parts or parts[0] not in ('code', 'res') or '..' in parts or Path(name).is_absolute()
                or '\\' in name or not re.fullmatch(r'[0-9a-f]{64}', str(digest))):
            raise PatchError('The patch lists a file it may not contain.')
        if parts[0] == 'code' and (len(parts) != 2 or not parts[1].endswith('.py')
                                   or parts[1] in ('bootstrap.py', 'app.py')):
            raise PatchError('The patch lists a file it may not contain.')
    return manifest


def verify_folder(folder, build, public_key=None):
    """Check a patch folder completely. Returns its manifest."""
    folder = Path(folder)
    try:
        manifest_bytes = (folder/'patch.json').read_bytes()
        signature = (folder/'patch.sig').read_text('ascii')
    except OSError:
        raise PatchError('The patch is incomplete.') from None
    verify_signature(manifest_bytes, signature, public_key)
    manifest = check_manifest(json.loads(manifest_bytes), build)
    if folder.name != manifest['version']:
        raise PatchError('The patch folder does not match its version.')
    for name, digest in manifest['files'].items():
        path = folder/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise PatchError(f'Patch file {name} is missing or damaged.')
    return manifest


def read_state(root=None):
    try:
        return json.loads((patches_root(root)/'active.json').read_text('utf-8'))
    except (OSError, ValueError):
        return {}


def write_state(state, root=None):
    folder = patches_root(root)
    folder.mkdir(parents=True, exist_ok=True)
    temp = folder/'active.json.partial'
    temp.write_text(json.dumps(state, indent=2), encoding='utf-8')
    os.replace(temp, folder/'active.json')


def log(text, root=None):
    try:
        with (patches_root(root)/'patch.log').open('a', encoding='utf-8') as out:
            out.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")}  {text}\n')
    except OSError:
        pass


class PatchFinder(importlib.abc.MetaPathFinder):
    """Serve the patch's top-level modules ahead of the copies inside the build."""

    def __init__(self, folder, names):
        self.folder, self.names = Path(folder), set(names)

    def find_spec(self, name, path=None, target=None):
        if path is None and name in self.names:
            return importlib.util.spec_from_file_location(name, self.folder/'code'/(name + '.py'))
        return None


def choose(root=None, build=None, public_key=None):
    """Pick the patch to run (version, folder, manifest) or None, applying the rollback rule.
    Also returns a note for the player when a patch was set aside."""
    build = build if build is not None else build_version()
    state = read_state(root)
    note = None
    version = state.get('version')
    if version and not state.get('good') and state.get('tries', 0) >= MAX_TRIES:
        note = f'The update to {version} did not start, so SplitSync went back to the previous version.'
        log(f'set aside {version} after {state.get("tries")} failed starts', root)
        state = {'version': state.get('previous'), 'previous': None, 'tries': 0, 'good': True,
                 'bad': sorted(set(state.get('bad', [])) | {version})}
        write_state(state, root)
    for candidate in (state.get('version'), state.get('previous')):
        if not candidate:
            continue
        folder = patches_root(root)/candidate
        try:
            manifest = verify_folder(folder, build, public_key)
        except (PatchError, ValueError) as error:
            log(f'not using {candidate}: {error}', root)
            continue
        if candidate != state.get('version'):
            state = {'version': candidate, 'previous': None, 'tries': 0, 'good': True, 'bad': state.get('bad', [])}
        return candidate, folder, manifest, state, note
    return None, None, None, state, note


def install(root=None):
    """Called by app.py first thing. Puts a verified patch in front of the build's modules."""
    if not getattr(sys, 'frozen', False) or not PUBLIC_KEY:
        return None
    try:
        version, folder, manifest, state, note = choose(root)
    except Exception as error:          # never stop the launcher from opening
        log(f'patch check failed: {error}', root)
        return None
    sys._splitsync_patch_note = note
    if not version:
        return None
    state['tries'] = state.get('tries', 0) + 1
    if not state.get('good'):
        write_state(state, root)
    names = [Path(name).stem for name in manifest['files'] if name.startswith('code/')]
    sys.meta_path.insert(0, PatchFinder(folder, names))
    sys._splitsync_patch = {'version': version, 'folder': str(folder)}
    return version


def mark_good(root=None):
    """The launcher is up: keep this patch, and the one before it as the fallback."""
    current = getattr(sys, '_splitsync_patch', None)
    if not current:
        return
    state = read_state(root)
    if state.get('version') == current['version'] and not state.get('good'):
        state.update(tries=0, good=True)
        write_state(state, root)
        log(f'{current["version"]} started fine', root)


def wait_for_exit(pid, timeout=30):
    """Used when the launcher restarts itself: let the old copy release the library first."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            if os.name == 'nt':
                import ctypes
                handle = ctypes.windll.kernel32.OpenProcess(0x00100000, False, int(pid))   # SYNCHRONIZE
                if not handle:
                    return
                result = ctypes.windll.kernel32.WaitForSingleObject(handle, 500)
                ctypes.windll.kernel32.CloseHandle(handle)
                if result == 0:
                    return
            else:
                os.kill(int(pid), 0)
                time.sleep(0.25)
        except (OSError, ValueError):
            return
