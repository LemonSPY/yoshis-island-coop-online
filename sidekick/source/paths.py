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
