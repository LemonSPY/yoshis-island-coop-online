"""Stage a verified client and replace the Windows executable after it exits."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
from update_core import download

def prepare_client_update(root, asset):
    if not getattr(sys, 'frozen', False):
        return None
    digest = asset.get('digest') or ''
    if not digest.startswith('sha256:') or len(digest) != 71:
        raise ValueError('GitHub did not provide a client SHA-256 digest')
    expected = digest[7:].lower()
    target = Path(sys.executable).resolve()
    if hashlib.sha256(target.read_bytes()).hexdigest() == expected:
        return None
    stage = root / '.client-updates' / uuid.uuid4().hex
    stage.mkdir(parents=True)
    candidate = stage / 'client.pending.exe'
    download(asset['browser_download_url'], candidate, 64 * 1024 * 1024)
    if hashlib.sha256(candidate.read_bytes()).hexdigest() != expected:
        raise ValueError('Client download checksum mismatch; original client kept')
    # A separate copy runs the updater, leaving candidate free to be renamed.
    helper = stage / 'updater.exe'
    shutil.copy2(candidate, helper)
    plan = stage / 'plan.json'
    plan.write_text(json.dumps({'target': str(target), 'sha256': expected}), encoding='utf-8')
    return helper, plan

def launch_client_update(prepared):
    helper, plan = prepared
    subprocess.Popen([str(helper), '--apply-client-update', str(plan)],
                     cwd=helper.parent, creationflags=subprocess.CREATE_NO_WINDOW)

def apply_client_update(plan_path):
    plan_path = Path(plan_path).resolve()
    plan = json.loads(plan_path.read_text('utf-8'))
    stage = plan_path.parent
    target = Path(plan['target']).resolve()
    candidate = stage / 'client.pending.exe'
    # Only replace the client above our private staging directory.
    if stage.parent.name != '.client-updates' or stage.parent.parent != target.parent:
        raise ValueError('Invalid client update location')
    if hashlib.sha256(candidate.read_bytes()).hexdigest() != plan['sha256']:
        raise ValueError('Staged client checksum mismatch')
    backup = target.with_suffix('.previous.exe')
    deadline = time.monotonic() + 90
    try:
        while True:
            try:
                shutil.copy2(target, backup)
                os.replace(candidate, target)
                break
            except OSError:
                if time.monotonic() >= deadline: raise
                time.sleep(.4)
        subprocess.Popen([str(target)], cwd=target.parent)
    except Exception as error:
        (target.parent / 'client-update-error.txt').write_text(str(error), encoding='utf-8')
        # Failed replacement leaves the original executable in place.
        subprocess.Popen([str(target)], cwd=target.parent)

