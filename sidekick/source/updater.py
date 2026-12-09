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


def fetch_policy(root, timeout=10):
    request = urllib.request.Request(POLICY_URL, headers={'User-Agent': USER_AGENT, 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read(262144).decode('utf-8-sig'))
    if data.get('schema') != 1 or 'launcher' not in data:
        raise ValueError('Unrecognised compatibility policy.')
    atomic_json(Path(root)/'compatibility.json', data)
    return Policy(data)


# packaged self-update ────────────────────────────────────────────────────

def packaged():
    """True when running from an installer build this module knows how to replace."""
    if not getattr(sys, 'frozen', False):
        return False
    return os.name == 'nt' or sys.platform == 'darwin' or bool(os.environ.get('APPIMAGE'))


def asset_name(version):
    arch = platform.machine().lower()
    if os.name == 'nt':
        return f'Sidekick-Setup-{version}-windows-x64.exe'
    if sys.platform == 'darwin':
        return f"Sidekick-{version}-macos-{'arm64' if arch in ('arm64', 'aarch64') else arch}.dmg"
    return f"Sidekick-{version}-linux-{'x86_64' if arch in ('x86_64', 'amd64') else arch}.AppImage"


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
        bundle = Path(sys.executable).resolve().parents[2]     # …/Sidekick.app
        script = f"""
set -u
while kill -0 {os.getpid()} 2>/dev/null; do sleep 0.3; done
mount=$(mktemp -d)
hdiutil attach -nobrowse -quiet -mountpoint "$mount" {shlex.quote(str(installer))} || exit 1
rm -rf {shlex.quote(str(bundle))}.new
if ditto "$mount/Sidekick.app" {shlex.quote(str(bundle))}.new; then
  mv {shlex.quote(str(bundle))} {shlex.quote(str(bundle))}.old &&
  mv {shlex.quote(str(bundle))}.new {shlex.quote(str(bundle))} &&
  rm -rf {shlex.quote(str(bundle))}.old ||
  {{ rm -rf {shlex.quote(str(bundle))}.new; [ -d {shlex.quote(str(bundle))}.old ] && mv {shlex.quote(str(bundle))}.old {shlex.quote(str(bundle))}; }}
fi
hdiutil detach -quiet "$mount"
open {shlex.quote(str(bundle))}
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
