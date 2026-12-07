import os
from pathlib import Path
import sys

LOCAL=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))
APP_DIR=Path(os.environ.get('SIDEKICK_APP_ROOT',LOCAL/'Programs'/'Sidekick'))
DATA_DIR=Path(os.environ.get('SIDEKICK_DATA_ROOT',LOCAL/'Sidekick'))
ASSETS=(Path(sys._MEIPASS)/'assets') if getattr(sys,'frozen',False) else Path(__file__).resolve().parent.parent/'assets'
