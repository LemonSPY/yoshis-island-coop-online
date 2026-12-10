"""Build a signed SplitSync code patch.

    python tools/make_patch.py --out dist

Reads the version from sidekick/source/library.py (APP_VERSION) and the build it
applies to from the matching sidekick/compatibility.json release entry ("base").
Signs with the Ed25519 private key in the SPLITSYNC_PATCH_KEY environment variable
(hex; see tools/patch_key.py), and checks the signature against
bootstrap.PUBLIC_KEY before writing anything.

Refuses, and says a full release is needed, when anything changed since the base
release that a patch cannot carry: Python packages, packaging, the web UI, app.py,
bootstrap.py, native code, or an import that the base build does not bundle.
"""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SIDEKICK = ROOT/'sidekick'
SOURCE = SIDEKICK/'source'
FULL_ONLY = ('sidekick/requirements-gui.txt', 'packaging/', 'native/', 'sidekick/ui/',
             'sidekick/source/app.py', 'sidekick/source/bootstrap.py')
NEVER_PATCHED = {'app.py', 'bootstrap.py'}


class PatchRefused(SystemExit):
    pass


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=True, capture_output=True, text=True, encoding='utf-8').stdout


def app_version(text):
    return re.search(r"APP_VERSION = '([^']+)'", text)[1]


def code_files():
    return sorted(path for path in SOURCE.glob('*.py')
                  if not path.name.startswith('test_') and path.name not in NEVER_PATCHED)


def top_imports(text):
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split('.')[0])
    return names


def check_changes(base_ref):
    """Refuse when something only a full release can deliver changed since the base build."""
    changed = git('diff', '--name-only', base_ref, 'HEAD', '--').split()
    blocked = [name for name in changed if name.startswith(FULL_ONLY)]
    if blocked:
        raise PatchRefused('These changes need a full release, not a patch:\n  ' + '\n  '.join(blocked))
    bundled = set()
    for name in git('ls-tree', '--name-only', base_ref, 'sidekick/source/').split():
        if name.endswith('.py') and not Path(name).name.startswith('test_'):
            bundled |= top_imports(git('show', f'{base_ref}:{name}'))
    ours = {path.stem for path in code_files()} | {Path(name).stem for name in NEVER_PATCHED}
    missing = {}
    for path in code_files():
        for module in top_imports(path.read_text('utf-8')) - bundled - ours:
            missing.setdefault(module, []).append(path.name)
    if missing:
        listed = ', '.join(f'{module} ({", ".join(files)})' for module, files in sorted(missing.items()))
        raise PatchRefused('These imports are not in the base build, so they need a full release: ' + listed)
    return changed


def build(out, key_hex, public_key, base_ref=None, check=True):
    version = app_version((SOURCE/'library.py').read_text('utf-8'))
    policy = json.loads((SIDEKICK/'compatibility.json').read_text('utf-8'))
    launcher = policy['launcher']
    release = next((r for r in launcher.get('releases', []) if r.get('version') == version), None)
    if not release or not release.get('patch') or not release.get('base'):
        raise PatchRefused(f'compatibility.json has no patch entry ("patch": true, "base") for {version}.')
    if launcher.get('latest_patch') != version:
        raise PatchRefused(f'compatibility.json launcher.latest_patch must be {version}.')
    base = release['base']
    changed = check_changes(base_ref or f'sidekick-v{base}') if check else []

    files = {}
    for path in code_files():
        files['code/' + path.name] = path.read_bytes()
    files['res/file-rules.json'] = (SIDEKICK/'file-rules.json').read_bytes()
    if any(name.startswith('sidekick/art/') for name in changed):       # art is a folder: ship all of it
        for path in sorted((SIDEKICK/'art').rglob('*')):
            if path.is_file():
                files['res/art/' + path.relative_to(SIDEKICK/'art').as_posix()] = path.read_bytes()
    manifest = {'schema': 1, 'version': version, 'base': base,
                'files': {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}}
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode('utf-8')

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sys.path.insert(0, str(SOURCE))
    import bootstrap
    private = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(key_hex.strip()))
    signature = private.sign(manifest_bytes).hex()
    bootstrap.verify_signature(manifest_bytes, signature, public_key or bootstrap.PUBLIC_KEY)
    bootstrap.check_manifest(manifest, base)

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out/f'splitsync-patch-{version}.zip'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as package:
        package.writestr('patch.json', manifest_bytes)
        package.writestr('patch.sig', signature)
        for name, data in sorted(files.items()):
            package.writestr(name, data)
    target.write_bytes(buffer.getvalue())
    return target, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', default='dist')
    parser.add_argument('--base-ref', help='git ref of the base build (default: tag sidekick-v<base>)')
    args = parser.parse_args()
    key = os.environ.get('SPLITSYNC_PATCH_KEY')
    if not key:
        raise PatchRefused('Set SPLITSYNC_PATCH_KEY to the patch signing key (see tools/patch_key.py).')
    target, manifest = build(args.out, key, None, args.base_ref)
    print(f'{target} ({target.stat().st_size // 1024} KB, {len(manifest["files"])} files, '
          f'for builds {manifest["base"]} and newer)')


if __name__ == '__main__':
    main()
