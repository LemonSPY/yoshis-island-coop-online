# PyInstaller spec for the packaged SplitSync launcher (all platforms).
# Build: pyinstaller packaging/sidekick.spec --noconfirm
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
SRC = ROOT/'sidekick'/'source'
VERSION = re.search(r"APP_VERSION = '([^']+)'", (SRC/'library.py').read_text('utf-8'))[1]
NUMERIC = re.match(r'\d+\.\d+\.\d+', VERSION)[0]

a = Analysis(
    [str(SRC/'app.py')],
    pathex=[str(SRC)],
    datas=[(str(ROOT/'sidekick'/'art'), 'art')],
    hiddenimports=['gui', 'main', 'library', 'session', 'controls', 'diagnostics',
                   'update_core', 'mario_input', 'paths', 'expansions', 'account',
                   'brand', 'mario_setup', 'logbundle', 'cryptography.hazmat.primitives.ciphers.aead'],
    excludes=['tkinter', 'test_session', 'test_expansions', 'test_logbundle', 'test_whats_new', 'test_prune_downloads'],
)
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
