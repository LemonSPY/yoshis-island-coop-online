# PyInstaller spec for the packaged SplitSync launcher (all platforms).
# Build: pyinstaller packaging/sidekick.spec --noconfirm
import json
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
SRC = ROOT/'sidekick'/'source'
VERSION = re.search(r"APP_VERSION = '([^']+)'", (SRC/'library.py').read_text('utf-8'))[1]
NUMERIC = re.match(r'\d+\.\d+\.\d+', VERSION)[0]
UI_DIST = ROOT/'sidekick'/'ui'/'dist'
if not (UI_DIST/'index.html').is_file():
    raise SystemExit('Build the UI first: npm ci && npm run build in sidekick/ui')
# build.json tells bootstrap.py which build is installed, so it can check code patches against it.
BUILD_JSON = Path(workpath)/'build.json'
BUILD_JSON.parent.mkdir(parents=True, exist_ok=True)
BUILD_JSON.write_text(json.dumps({'version': VERSION}), encoding='utf-8')

a = Analysis(
    [str(SRC/'app.py')],
    pathex=[str(SRC)],
    datas=[(str(ROOT/'sidekick'/'art'), 'art'), (str(ROOT/'sidekick'/'file-rules.json'), '.'),
           (str(ROOT/'sidekick'/'games'), 'games'), (str(UI_DIST), 'ui/dist'),
           (str(BUILD_JSON), '.')],
    hiddenimports=['bootstrap', 'gui', 'main', 'library', 'session', 'controls', 'diagnostics',
                   'update_core', 'mario_input', 'paths', 'expansions', 'account',
                   'brand', 'mario_setup', 'logbundle', 'files', 'p2p', 'aioice', 'profiles', 'coop_install', 'bundles', 'invariants', 'webui', 'bridge',
                   'cryptography.hazmat.primitives.ciphers.aead',
                   'cryptography.hazmat.primitives.asymmetric.x25519', 'cryptography.hazmat.primitives.kdf.hkdf',
                   'cryptography.hazmat.primitives.asymmetric.ed25519'],
    excludes=['tkinter', 'test_session', 'test_expansions', 'test_logbundle', 'test_whats_new', 'test_files', 'test_nat',
              'test_patches', 'test_prune_downloads', 'test_profiles', 'test_coop_install', 'test_bundles', 'test_invariants',
              'test_bridge', 'test_webui'],
)
# Qt WebEngine's debug resource files (about 80 MB) are never loaded by release builds.
a.datas = [entry for entry in a.datas if not entry[0].endswith('.debug.pak')]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='SplitSync',
    console=False,
    upx=False,
    icon=str(ROOT/'packaging'/('icon.ico' if sys.platform == 'win32' else 'icon.png')),
)
coll = COLLECT(exe, a.binaries, a.datas, name='SplitSync', upx=False)

if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='SplitSync.app',
        icon=str(ROOT/'packaging'/'icon.png'),
        bundle_identifier='io.github.lemonspy.sidekick',
        version=NUMERIC,
        info_plist={
            'CFBundleDisplayName': 'SplitSync',
            'CFBundleName': 'SplitSync',
            'CFBundleShortVersionString': NUMERIC,
            'CFBundleVersion': VERSION,
            'NSHighResolutionCapable': True,
            'LSMinimumSystemVersion': '11.0',
        },
    )
