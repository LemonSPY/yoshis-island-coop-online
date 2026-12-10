"""Launcher log: <data>/logs/launcher.log, rotated at 1 MB with 3 old copies kept.

Every player-facing report line, command, game launch, game phase change, file transfer step and
error is written here, so a bug report (send-logs) shows what the launcher did. Set SPLITSYNC_DEBUG=1
for debug detail, also echoed to stderr. Passwords and tokens are never passed to the log;
send-logs blanks emails, names and IPs before anything leaves the PC.
"""
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys

NAME = 'splitsync'
log = logging.getLogger(NAME)
_ready = set()


def debug_enabled():
    return os.environ.get('SPLITSYNC_DEBUG', '').strip().lower() not in ('', '0', 'false', 'off', 'no')


def setup(root):
    """Start logging to <root>/logs/launcher.log. Safe to call more than once per data folder."""
    folder = Path(root)/'logs'
    path = (folder/'launcher.log').resolve()
    if path in _ready:
        return path
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=1024 * 1024, backupCount=3, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)-5s %(name)s: %(message)s'))
    log.addHandler(handler)
    if debug_enabled() and not any(getattr(h, '_splitsync_echo', False) for h in log.handlers):
        echo = logging.StreamHandler(sys.stderr)
        echo.setFormatter(logging.Formatter('[debug] %(name)s: %(message)s'))
        echo._splitsync_echo = True
        log.addHandler(echo)
    log.setLevel(logging.DEBUG if debug_enabled() else logging.INFO)
    log.propagate = False
    _ready.add(path)
    return path


def close(root=None):
    """Release log files: those under <root>, or all. Windows cannot delete a folder while its log is open."""
    folder = (Path(root)/'logs').resolve() if root else None
    for handler in list(log.handlers):
        if isinstance(handler, RotatingFileHandler):
            path = Path(handler.baseFilename).resolve()
            if folder in (None, path.parent):
                log.removeHandler(handler)
                handler.close()
                _ready.discard(path)


def child(name):
    return log.getChild(name)
