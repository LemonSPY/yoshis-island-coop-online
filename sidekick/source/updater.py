"""Launcher compatibility policy and self-update for packaged builds.

Policy lives in sidekick/compatibility.json on the default branch. The last
copy fetched is cached in the data folder so the launch gate still works
offline; with no copy at all nothing is blocked.

Updates download the platform's release asset beside the data folder as a
.partial file, verify it against the release's SHA256SUMS.txt and only then
hand over to the platform installer. Until that point the running install is
untouched, so a dropped connection or bad download just means "retry or skip".
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
import time
import urllib.request

from library import APP_VERSION, REPO, STATE_ABI, newer
from update_core import atomic_json, read_json

POLICY_URL = f'https://raw.githubusercontent.com/{REPO}/HEAD/sidekick/compatibility.json'
RELEASE_URL = f'https://github.com/{REPO}/releases/download/sidekick-v{{version}}/{{name}}'
USER_AGENT = 'SplitSync/' + APP_VERSION


class Policy:
    def __init__(self, data, version=APP_VERSION):
        self.data = data or {}
        self.version = version
        launcher = self.data.get('launcher', {})
        self.latest = launcher.get('latest', version)
        self.minimum = launcher.get('minimum', version)

    def notes_since(self, last_seen):
        """(version, summary) for releases after last_seen up to this launcher, newest first."""
        notes = []
        for release in self.data.get('launcher', {}).get('releases', []):
            version, summary = release.get('version'), (release.get('summary') or '').strip()
            if not version or not summary or self._newer(version, self.version):
                continue
            if last_seen and not self._newer(version, last_seen):
                continue
            text = summary.removeprefix('Patch:').strip()
            notes.append((version, text[:1].upper() + text[1:]))
        return notes

    def _newer(self, a, b):
        try:
            return newer(a, b)
        except ValueError:
            return False

    @property
    def update_available(self):
        return self._newer(self.latest, self.version)

    @property
    def required(self):
        return self._newer(self.minimum, self.version)

    def release(self, version=None):
        version = version or self.latest
        return next((r for r in self.data.get('launcher', {}).get('releases', []) if r.get('version') == version), {})

    def launch_block(self, game):
        """Why this client may not start `game`, or None. Lobbies stay open either way."""
        if self.required:
            return (f'This launcher ({self.version}) can no longer start games. Update to {self.latest} to play; '
                    'you can still browse lobbies.')
        rules = self.data.get('games', {}).get(game, {})
        if rules.get('launcher_minimum') and self._newer(rules['launcher_minimum'], self.version):
            return f"Starting this game needs launcher {rules['launcher_minimum']} or newer. Update to play."
        if game == 'yoshi' and rules.get('state_abi') and rules['state_abi'] != STATE_ABI:
            return 'This launcher uses an older Yoshi save-state format than other players. Update to play.'
        return None


def load_policy(root):
    return Policy(read_json(Path(root)/'compatibility.json'))


def policy_urls():
    """The SplitSync site feed first (15 s cache), GitHub raw as the fallback (5 min cache)."""
    from account import SITE
    return [SITE + '/api/releases', f'{POLICY_URL}?t={int(time.time())//30}']


def fetch_policy(root, timeout=10):
    error = None
    for url in policy_urls():
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Cache-Control': 'no-cache'})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read(262144).decode('utf-8-sig'))
            if not isinstance(data, dict) or data.get('schema') != 1 or 'launcher' not in data:
                raise ValueError('Unrecognised compatibility policy.')
        except (OSError, ValueError) as failure:     # site down or odd reply: try GitHub
            error = failure
            continue
        atomic_json(Path(root)/'compatibility.json', data)
        return Policy(data)
    raise error


# packaged self-update ────────────────────────────────────────────────────

def packaged():
    """True when running from an installer build this module knows how to replace."""
    if not getattr(sys, 'frozen', False):
        return False
    return os.name == 'nt' or sys.platform == 'darwin' or bool(os.environ.get('APPIMAGE'))


def asset_name(version):
    arch = platform.machine().lower()
    if os.name == 'nt':
        return f'SplitSync-Setup-{version}-windows-x64.exe'
    if sys.platform == 'darwin':
        return f"SplitSync-{version}-macos-{'arm64' if arch in ('arm64', 'aarch64') else arch}.dmg"
    return f"SplitSync-{version}-linux-{'x86_64' if arch in ('x86_64', 'amd64') else arch}.AppImage"


def prune_downloads(folder, keep):
    """Delete earlier downloaded installers in `folder`; files for `keep` (including a partial) stay."""
    folder = Path(folder)
    if not folder.is_dir():
        return
    for item in folder.iterdir():
        if item.is_file() and not item.name.startswith(keep):
            try:
                item.unlink()
            except OSError:
                pass


def expected_digest(version, name, timeout=20):
    url = RELEASE_URL.format(version=version, name='SHA256SUMS.txt')
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        for line in response.read(65536).decode('utf-8').splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip('*') == name:
                return parts[0].lower()
    raise ValueError('The release has no checksum for this download.')


def download(url, destination, expected, progress=lambda done, total: None, cancelled=lambda: False, timeout=30,
             allowed=('https://',)):
    """Stream to destination.partial, verify, then rename. Raises on any failure."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + '.partial')
    hasher = hashlib.sha256()
    try:
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as response, partial.open('wb') as out:
            if not response.geturl().startswith(allowed):
                raise ValueError('Insecure download redirect.')
            total = int(response.headers.get('Content-Length') or 0)
            done = 0
            progress(0, total)
            while block := response.read(256 * 1024):
                if cancelled():
                    raise InterruptedError('Update cancelled.')
                out.write(block)
                hasher.update(block)
                done += len(block)
                progress(done, total)
            out.flush()
            os.fsync(out.fileno())
        if hasher.hexdigest() != expected:
            raise ValueError('The download was damaged (checksum mismatch). Nothing was changed.')
        os.replace(partial, destination)
        return destination
    finally:
        if partial.exists():
            partial.unlink()


def apply(installer):
    """Start replacing this install with `installer`; the caller should quit right after."""
    installer = Path(installer)
    if os.name == 'nt':
        # Inno Setup rolls back on failure and relaunches SplitSync when run silently.
        flags = getattr(subprocess, 'DETACHED_PROCESS', 0) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
        subprocess.Popen([str(installer), '/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS'],
                         creationflags=flags, close_fds=True)
        return
    if sys.platform == 'darwin':
        # Installs before 0.3.0-preview.14 are called Sidekick.app; move them to SplitSync.app.
        bundle = Path(sys.executable).resolve().parents[2]     # …/Sidekick.app or …/SplitSync.app
        target = bundle.with_name('SplitSync.app')
        b, t = shlex.quote(str(bundle)), shlex.quote(str(target))
        script = f"""
set -u
while kill -0 {os.getpid()} 2>/dev/null; do sleep 0.3; done
mount=$(mktemp -d)
hdiutil attach -nobrowse -quiet -mountpoint "$mount" {shlex.quote(str(installer))} || exit 1
rm -rf {t}.new
if ditto "$mount/SplitSync.app" {t}.new; then
  rm -rf {b}.old
  if mv {b} {b}.old && rm -rf {t} && mv {t}.new {t}; then
    rm -rf {b}.old
  else
    rm -rf {t}.new; [ -d {b}.old ] && mv {b}.old {b}
  fi
fi
hdiutil detach -quiet "$mount"
if [ -d {t} ]; then open {t}; else open {b}; fi
"""
        subprocess.Popen(['/bin/sh', '-c', script], start_new_session=True, close_fds=True)
        return
    target = Path(os.environ['APPIMAGE'])
    previous = target.with_name(target.name + '.previous')
    installer.chmod(0o755)
    os.replace(target, previous)          # the running image keeps its inode
    try:
        os.replace(installer, target)
    except OSError:
        os.replace(previous, target)
        raise
    subprocess.Popen([str(target)], start_new_session=True, close_fds=True)


# source checkouts ─────────────────────────────────────────────────────────

SOURCE_ROOT = Path(__file__).resolve().parents[2]
ZIP_URL = f'https://codeload.github.com/{REPO}/zip/refs/tags/sidekick-v{{version}}'
KEEP_LOCAL = {'.git', '.sidekick-env', '.sidekick-update-backup', 'installed', 'userdata', 'build', 'dist'}


def source_update(version, progress=lambda done, total: None, cancelled=lambda: False):
    """Update a source copy in place. Git checkouts fast-forward; ZIP copies are
    replaced from the release's source archive, keeping a backup to roll back to."""
    root = SOURCE_ROOT
    if (root/'.git').exists():
        def git(*args):
            return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True, timeout=120)
        if git('status', '--porcelain', '--untracked-files=no').stdout.strip():
            raise ValueError('This source copy has local changes; commit or discard them, then update.')
        progress(0, 0)
        result = git('pull', '--ff-only')
        if result.returncode:
            raise ValueError('git pull failed: ' + (result.stderr.strip().splitlines() or ['unknown error'])[-1])
        progress(1, 1)
        return
    import shutil
    import tempfile
    import zipfile
    with tempfile.TemporaryDirectory(prefix='splitsync-update-') as temp:
        archive = Path(temp)/'source.zip'
        request = urllib.request.Request(ZIP_URL.format(version=version), headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(request, timeout=30) as response, archive.open('wb') as out:
            if not response.geturl().startswith('https://'):
                raise ValueError('Insecure download redirect.')
            total, done = int(response.headers.get('Content-Length') or 0), 0
            while block := response.read(256 * 1024):
                if cancelled():
                    raise InterruptedError('Update cancelled.')
                out.write(block)
                done += len(block)
                progress(done, total)
        staged = Path(temp)/'staged'
        with zipfile.ZipFile(archive) as package:
            for entry in package.infolist():
                parts = Path(entry.filename).parts[1:]          # drop "<repo>-<tag>/"
                if not parts or any(part in ('..', '') for part in parts) or Path(entry.filename).is_absolute():
                    continue
                target = staged.joinpath(*parts)
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(package.read(entry))
        if not (staged/'sidekick'/'source'/'main.py').is_file():
            raise ValueError('The downloaded source archive is incomplete. Nothing was changed.')
        backup = root/'.sidekick-update-backup'
        shutil.rmtree(backup, ignore_errors=True)
        moved = []
        try:
            for item in staged.iterdir():
                if item.name in KEEP_LOCAL:
                    continue
                current = root/item.name
                if current.exists():
                    backup.mkdir(exist_ok=True)
                    os.replace(current, backup/item.name)
                    moved.append(item.name)
                shutil.move(str(item), str(current))
        except OSError:
            for name in moved:                                  # roll back
                shutil.rmtree(root/name, ignore_errors=True) if (root/name).is_dir() else (root/name).unlink(missing_ok=True)
                os.replace(backup/name, root/name)
            raise


def restart_source():
    """Start this source copy again once the current process has exited."""
    script = Path(sys.argv[0]).resolve()
    command = [sys.executable, str(script)]
    if script.name == 'main.py':
        command.append('--gui')
    command += [arg for arg in sys.argv[1:] if arg != '--gui']
    waiter = 'import subprocess,sys,time;time.sleep(2);subprocess.Popen(sys.argv[1:])'
    flags = getattr(subprocess, 'DETACHED_PROCESS', 0) if os.name == 'nt' else 0
    subprocess.Popen([sys.executable, '-c', waiter, *command], creationflags=flags,
                     start_new_session=os.name != 'nt', close_fds=True)


def take_whats_new(library, policy):
    """Patch notes the player hasn't seen yet. A fresh install sees none. Marks them seen."""
    settings = library.settings
    last = settings.get('last_seen_version')
    if last is None and (settings.get('account') or settings.get('last_account_email')):
        # Existing install from before this feature: treat the previous release as last seen.
        older = [r.get('version') for r in policy.data.get('launcher', {}).get('releases', [])
                 if r.get('version') and policy._newer(APP_VERSION, r['version'])]
        last = older[0] if older else None
    notes = policy.notes_since(last) if last and last != APP_VERSION else []
    if last != APP_VERSION:
        settings['last_seen_version'] = APP_VERSION
        library.save_settings()
    return notes
