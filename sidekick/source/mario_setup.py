"""Super Mario World co-op build checks.

SplitSync does not apply the co-op mod to a plain ROM. A player needs a compiled
native co-op build (SuperMarioWorldSNESRecomp) plus their own clean USA ROM.
Two-player mode is the build's `simultaneous` feature of the native co-op mod,
which is off by default; the build reads it from mods/state.toml, falling back
to mods/preloaded/state.toml and then the mod's own default.
"""
import hashlib
import os
import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:          # Python < 3.11
    tomllib = None

COOP_PACKAGE = 'super-mario-world.gameplay.native-coop'
COOP_FEATURE = 'simultaneous'
CLEAN_ROM_SHA256 = '0838e531fe22c077528febe14cb3ff7c492f1f5fa8de354192bdff7137c27f5b'
DEFAULT_ROM = 'smw-clean.sfc'


def _state(path):
    if not path.is_file() or tomllib is None:
        return None
    try:
        data = tomllib.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    for feature in data.get('feature', []):
        if feature.get('package_id') == COOP_PACKAGE and feature.get('id') == COOP_FEATURE:
            return bool(feature.get('enabled'))
    return None


def coop_enabled(folder):
    """True/False from the build's mod state; False when only the default applies."""
    mods = Path(folder)/'mods'
    for state in (mods/'state.toml', mods/'preloaded'/'state.toml'):
        value = _state(state)
        if value is not None:
            return value
    return False


def has_coop_mod(folder):
    packages = Path(folder)/'mods'/'preloaded'/'packages'/COOP_PACKAGE
    return packages.is_dir() and any(packages.glob('*/manifest.toml'))


def rom_path(folder):
    folder = Path(folder)
    config = folder/'rom.cfg'
    name = DEFAULT_ROM
    if config.is_file():
        line = next((line.strip() for line in config.read_text(encoding='utf-8', errors='replace').splitlines()
                     if line.strip() and not line.lstrip().startswith(('#', ';'))), '')
        if line and not Path(line).is_absolute() and '..' not in Path(line).parts:
            name = line
    return folder/name


def rom_digest(data):
    if len(data) % 1024 == 512:       # copier header
        data = data[512:]
    return hashlib.sha256(data).hexdigest(), data


def check(exe):
    """Return (ready, problems) for a registered Mario co-op executable."""
    folder = Path(exe).parent
    problems = []
    if not has_coop_mod(folder):
        problems.append('This Mario build has no native co-op mod. Use a SplitSync-compatible co-op build.')
    elif not coop_enabled(folder):
        problems.append('Two-player mode is off in this build. Turn it on in Game setup (or: mario-coop on).')
    rom = rom_path(folder)
    if not rom.is_file():
        problems.append('Add your own Super Mario World (USA) ROM in Game setup (or: mario-rom "path").')
    elif rom_digest(rom.read_bytes())[0] != CLEAN_ROM_SHA256:
        problems.append('The ROM in this build is not a clean Super Mario World (USA) ROM.')
    return not problems, problems


def enable_coop(folder, enabled=True):
    """Set the simultaneous feature in the build's user mod state, keeping other entries."""
    state = Path(folder)/'mods'/'state.toml'
    text = state.read_text(encoding='utf-8') if state.is_file() else 'format_version = 1\n'
    block = re.compile(r'\[\[feature\]\]\s*\npackage_id\s*=\s*"' + re.escape(COOP_PACKAGE) +
                       r'"\s*\nid\s*=\s*"' + COOP_FEATURE + r'"\s*\nenabled\s*=\s*(true|false)')
    entry = (f'[[feature]]\npackage_id = "{COOP_PACKAGE}"\nid = "{COOP_FEATURE}"\n'
             f'enabled = {"true" if enabled else "false"}')
    if block.search(text):
        text = block.sub(entry, text, count=1)
    else:
        if f'id = "{COOP_PACKAGE}"' not in text:
            version = next((p.name for p in sorted((Path(folder)/'mods'/'preloaded'/'packages'/COOP_PACKAGE).glob('*'))), '0.1.0')
            text = text.rstrip() + f'\n\n[[package]]\nid = "{COOP_PACKAGE}"\nversion = "{version}"\n'
        text = text.rstrip() + '\n\n' + entry + '\n'
    state.parent.mkdir(parents=True, exist_ok=True)
    if state.is_file():
        backup = state.with_name('state.toml.splitsync-backup')
        if not backup.exists():
            backup.write_bytes(state.read_bytes())
    temp = state.with_suffix('.partial')
    temp.write_text(text, encoding='utf-8')
    os.replace(temp, state)
    if coop_enabled(folder) != enabled:
        raise ValueError('Could not change two-player mode in this build.')


def install_rom(folder, source):
    digest, data = rom_digest(Path(source).read_bytes())
    if digest != CLEAN_ROM_SHA256:
        raise ValueError('That is not a clean Super Mario World (USA) ROM. Nothing was copied.')
    target = rom_path(folder)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix('.partial')
    temp.write_bytes(data)
    os.replace(temp, target)
    return target
