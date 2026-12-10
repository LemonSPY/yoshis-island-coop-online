"""Find the player's own games in folders they choose, by file fingerprint.

Local only: files are read and hashed on this PC, nothing is uploaded, copied or changed. A file counts only when
its SHA-256 matches a fingerprint in a game profile, whatever it is called.
"""
import os
from pathlib import Path

from mario_setup import rom_digest

EXTENSIONS = {'snes': ('.sfc', '.smc', '.swc', '.fig')}
MIN_SIZE, MAX_SIZE = 32 * 1024, 8 * 1024 * 1024 + 512      # SNES cartridges, with an optional copier header
MAX_ENTRIES = 50_000        # choosing a whole drive stops here instead of running for hours
MAX_DEPTH = 8               # also ends Windows junction loops, which os.walk follows
SKIPPED = {'$recycle.bin', 'system volume information', 'node_modules'}


def _digest(path):
    return rom_digest(path.read_bytes())[0]


def matches(path, profile):
    """True when this file is a known copy of the profile's game."""
    path = Path(path)
    try:
        return path.is_file() and path.stat().st_size <= MAX_SIZE and _digest(path) in profile['rom']['sha256']
    except OSError:
        return False


def scan(folders, profiles, exclude=(), progress=lambda count: None, cancelled=lambda: False):
    """{'found': [{'game', 'path'}], 'checked', 'unreadable', 'missing', 'complete'}. One entry per game."""
    wanted, extensions = {}, set()
    for key, profile in profiles.items():
        for digest in profile['rom']['sha256']:
            wanted[digest] = key
        for system in profile['systems']:
            extensions.update(EXTENSIONS.get(system, ()))
    excluded = {Path(p).resolve() for p in exclude}
    found, missing = {}, []
    checked = unreadable = entries = 0
    complete = True

    def failed(error):
        nonlocal unreadable
        unreadable += 1

    for folder in folders:
        root = Path(folder).resolve()
        if not root.is_dir():
            missing.append(str(folder))
            continue
        for current, directories, files in os.walk(root, onerror=failed):
            entries += len(directories) + len(files)
            if cancelled() or entries > MAX_ENTRIES:
                complete = False
                break
            here = Path(current)
            deep = len(here.relative_to(root).parts) >= MAX_DEPTH
            directories[:] = [] if deep else sorted(
                name for name in directories
                if not name.startswith('.') and name.casefold() not in SKIPPED and here/name not in excluded)
            for name in sorted(files):
                if cancelled():
                    complete = False
                    break
                path = here/name
                if path.suffix.lower() not in extensions:
                    continue
                try:
                    if not MIN_SIZE <= path.stat().st_size <= MAX_SIZE:
                        continue
                    game = wanted.get(_digest(path))
                except OSError:
                    unreadable += 1
                    continue
                checked += 1
                progress(checked)
                if game:
                    found.setdefault(game, str(path))
    return {'found': [{'game': key, 'path': found[key]} for key in profiles if key in found],
            'checked': checked, 'unreadable': unreadable, 'missing': missing, 'complete': complete}
