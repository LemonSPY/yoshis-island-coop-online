import os
from pathlib import Path

LOCAL=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))
DATA_DIR=Path(os.environ.get('SIDEKICK_DATA_ROOT',LOCAL/'Sidekick'))
