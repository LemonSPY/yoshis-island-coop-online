"""Background network check; no game window or ROM is needed."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid
from update_core import Installer, EXE, atomic_json, read_json

def run_diagnostics(root, *, install=None, version=None, title=None):
    root = Path(root)
    logs = root / 'logs'; logs.mkdir(parents=True, exist_ok=True)
    report = logs / 'online-diagnostics.json'
    current = Installer(root / 'installed').current()
    if not current: raise ValueError('Press Update to install the game first.')
    checker = current / 'YiOnlineDiagnostics.exe'
    if not checker.is_file(): raise ValueError('Press Update to install the background connection checker.')
    install = Path(install) if install else current
    url_file = install / 'saves' / 'netplay' / 'network settings'
    settings = dict(line.split('=', 1) for line in url_file.read_text('utf-8').splitlines() if '=' in line) if url_file.exists() else {}
    url = settings.get('lobby_url', 'ws://netplay.retcomm.net:8765').strip()
    pending_report = logs / ('online-diagnostics-' + uuid.uuid4().hex + '.pending.json')
    env = os.environ.copy()
    for key in ('RNET_LOBBY_GAME_VERSION', 'SNES_NET_GAME_VERSION'):
        env.pop(key, None)
    with (logs / 'online-diagnostics.log').open('w', encoding='utf-8') as log:
        args = [str(checker), '--install-dir', str(install), '--output', str(pending_report), '--server', url]
        if title: args.extend(['--title', title, '--version', version])
        result = subprocess.run(args,
            cwd=current, env=env, stdout=log, stderr=log, timeout=40,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    if not pending_report.exists(): raise RuntimeError('Checker exited without a report. See logs/online-diagnostics.log.')
    data = read_json(pending_report)
    data['exit_code'] = result.returncode
    data['installed_version'] = current.name
    data['game_sha256'] = hashlib.sha256((current / EXE).read_bytes()).hexdigest()
    atomic_json(report, data)
    pending_report.unlink()
    return data, report
