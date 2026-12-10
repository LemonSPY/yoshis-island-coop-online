import os
from pathlib import Path
import sys

if os.name == 'nt':
    LOCAL = Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData'/'Local'))
elif sys.platform == 'darwin':
    LOCAL = Path.home()/'Library'/'Application Support'
else:
    LOCAL = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local'/'share'))
DATA_DIR = Path(os.environ.get('SIDEKICK_DATA_ROOT', LOCAL/'Sidekick'))


def resource(name):
    """A data file shipped with the launcher (art, file-rules.json). A code patch's copy wins."""
    patch = getattr(sys, '_splitsync_patch', None)
    if patch:
        candidate = Path(patch['folder'])/'res'/name
        if candidate.exists():
            return candidate
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))/name
