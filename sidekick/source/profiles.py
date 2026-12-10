"""Game profiles: sidekick/games/<id>/profile.json (format: sidekick/games/profile.schema.json).

Loading validates with the standard library only and reports every problem at once.
`games_from_profiles` is the compatibility shim for `library.GAMES`.
"""
import json
from pathlib import Path
import re

SCHEMA = 1
ID = re.compile(r'^[a-z][a-z0-9-]{0,39}$')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
ADDRESS = re.compile(r'^0x[0-9a-fA-F]+$')
SOURCE_KINDS = ('channel', 'release-asset', 'catalog-package', 'manual')
OS_KEYS = ('windows', 'linux', 'macos')
SETTING_TYPES = ('bool', 'int', 'choice')
SETTING_SCOPES = ('host-only', 'broadcast', 'local')
SPACES = ('wram', 'cartram')
RULE_KINDS = ('max_stuck_frames', 'max_distance', 'never', 'monotonic', 'equals_across_peers')
ORDER = ('yoshi', 'mario')
REQUIRED = ('schema', 'id', 'title', 'lobby', 'systems', 'rom', 'coop_build', 'players',
            'host_settings', 'watchdog', 'invariants', 'metadata')


class ProfileError(ValueError):
    def __init__(self, problems, where=''):
        self.problems = list(problems)
        super().__init__((where + ': ' if where else '') + '; '.join(self.problems))


def default_root():
    from paths import resource
    return resource('games')


def validate_profile(data):
    """Return a list of problems (empty when valid)."""
    bad = []
    if not isinstance(data, dict):
        return ['profile is not an object']
    for key in REQUIRED:
        if key not in data:
            bad.append(f'missing {key}')
    if bad:
        return bad
    if data['schema'] != SCHEMA:
        bad.append(f'unsupported schema {data["schema"]!r}')
    if not isinstance(data['id'], str) or not ID.match(data['id']):
        bad.append('bad id')
    for key in ('title', 'lobby'):
        if not isinstance(data[key], str) or not data[key]:
            bad.append(f'bad {key}')
    if not isinstance(data['systems'], list) or not data['systems'] or \
            not all(isinstance(s, str) and s for s in data['systems']):
        bad.append('systems must be a non-empty list of names')
    rom = data['rom']
    if not isinstance(rom, dict) or not isinstance(rom.get('enforce_on_import'), bool) or \
            not isinstance(rom.get('sha256'), list) or \
            not all(isinstance(h, str) and HEX64.match(h) for h in rom['sha256']):
        bad.append('rom needs sha256 (list of lowercase hex) and enforce_on_import (bool)')
    elif rom['enforce_on_import'] and not rom['sha256']:
        bad.append('rom.enforce_on_import needs at least one sha256')
    bad += _validate_build(data['coop_build'])
    players = data['players']
    if not isinstance(players, dict) or not all(isinstance(players.get(k), int) and players[k] >= 1 for k in ('min', 'max')) \
            or players['min'] > players['max']:
        bad.append('players needs integers 1 <= min <= max')
    bad += _validate_settings(data['host_settings'])
    bad += _validate_ram(data['watchdog'])
    bad += _validate_rules(data['invariants'])
    if not isinstance(data['metadata'], dict):
        bad.append('metadata must be an object')
    return bad


def _validate_build(build):
    bad = []
    if not isinstance(build, dict) or not isinstance(build.get('source'), dict) or not isinstance(build.get('files'), dict):
        return ['coop_build needs source and files']
    source = build['source']
    kind = source.get('kind')
    if kind not in SOURCE_KINDS:
        bad.append(f'coop_build.source.kind must be one of {", ".join(SOURCE_KINDS)}')
    elif kind == 'channel' and not source.get('game_key'):
        bad.append('channel source needs game_key')
    elif kind == 'release-asset' and not all(source.get(k) for k in ('repo', 'tag', 'asset')):
        bad.append('release-asset source needs repo, tag and asset')
    elif kind == 'catalog-package' and not all(source.get(k) for k in ('package_id', 'game_id')):
        bad.append('catalog-package source needs package_id and game_id')
    for os_key, info in build['files'].items():
        if os_key not in OS_KEYS:
            bad.append(f'unknown OS {os_key!r}')
        elif info is None:
            continue
        elif not isinstance(info, dict) or not isinstance(info.get('exe'), str) or '/' in info['exe'] or '\\' in info['exe']:
            bad.append(f'coop_build.files.{os_key} needs a plain exe file name')
        else:
            for key in ('sha256', 'exe_sha256'):
                value = info.get(key)
                if value is not None and not (isinstance(value, str) and HEX64.match(value)):
                    bad.append(f'coop_build.files.{os_key}.{key} must be lowercase hex or null')
            if kind == 'release-asset' and not (info.get('sha256') and info.get('exe_sha256')):
                bad.append(f'release-asset needs sha256 and exe_sha256 for {os_key}')
    return bad


def _validate_settings(settings):
    if not isinstance(settings, list):
        return ['host_settings must be a list']
    bad, seen = [], set()
    for item in settings:
        if not isinstance(item, dict) or not isinstance(item.get('key'), str):
            bad.append('host setting needs a key')
            continue
        key = item['key']
        if key in seen:
            bad.append(f'duplicate host setting {key}')
        seen.add(key)
        if item.get('type') not in SETTING_TYPES or item.get('scope') not in SETTING_SCOPES or not item.get('label') \
                or 'default' not in item:
            bad.append(f'host setting {key} needs label, default, type and scope')
        elif item['type'] == 'bool' and not isinstance(item['default'], bool):
            bad.append(f'host setting {key} default must be true/false')
        elif item['type'] == 'int':
            low, high = item.get('min'), item.get('max')
            if not isinstance(item['default'], int) or isinstance(item['default'], bool) or \
                    (low is not None and item['default'] < low) or (high is not None and item['default'] > high):
                bad.append(f'host setting {key} default is not a valid integer in range')
        elif item['type'] == 'choice' and item['default'] not in item.get('choices', []):
            bad.append(f'host setting {key} default must be one of its choices')
    return bad


def parse_address(value):
    return int(value, 16) if isinstance(value, str) else None


def _validate_ram(watchdog):
    if not isinstance(watchdog, dict) or not isinstance(watchdog.get('ram'), list):
        return ['watchdog.ram must be a list']
    bad, seen = [], set()
    for entry in watchdog['ram']:
        if not isinstance(entry, dict) or not isinstance(entry.get('name'), str) or not entry.get('semantics'):
            bad.append('watchdog entry needs name and semantics')
            continue
        name = entry['name']
        if name in seen:
            bad.append(f'duplicate watchdog name {name}')
        seen.add(name)
        if entry.get('todo'):
            continue            # TODO entries may omit everything but a description
        if entry.get('space') not in SPACES or not isinstance(entry.get('address'), str) or \
                not ADDRESS.match(entry['address']) or not isinstance(entry.get('size'), int) or entry['size'] < 1:
            bad.append(f'watchdog {name} needs space, hex address and size, or todo: true')
        elif not entry.get('evidence'):
            bad.append(f'watchdog {name} needs evidence (only evidenced addresses are allowed; else mark todo)')
    return bad


def _validate_rules(rules):
    if not isinstance(rules, list):
        return ['invariants must be a list']
    bad, seen = [], set()
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get('id'), str):
            bad.append('invariant needs an id')
            continue
        if rule['id'] in seen:
            bad.append(f'duplicate invariant {rule["id"]}')
        seen.add(rule['id'])
        if rule.get('kind') not in RULE_KINDS:
            bad.append(f'invariant {rule["id"]} has unknown kind')
    return bad


def load_profile(path):
    path = Path(path)
    try:
        data = json.loads(path.read_text('utf-8-sig'))
    except (OSError, ValueError) as error:
        raise ProfileError([f'cannot read: {error}'], str(path))
    problems = validate_profile(data)
    if not problems and data['id'] != path.parent.name:
        problems.append(f'id {data["id"]!r} does not match folder {path.parent.name!r}')
    if problems:
        raise ProfileError(problems, str(path))
    return data


def load_profiles(root=None):
    """{id: profile} for every sidekick/games/<id>/profile.json. Any bad profile raises."""
    root = Path(root) if root else default_root()
    loaded = [load_profile(path) for path in root.glob('*/profile.json')]
    # Stable UI order: the original games first (library.GAMES order), then the rest by id.
    loaded.sort(key=lambda p: (ORDER.index(p['id']) if p['id'] in ORDER else len(ORDER), p['id']))
    return {profile['id']: profile for profile in loaded}


def games_from_profiles(profiles, exe_os='windows'):
    """Compatibility shim: the legacy library.GAMES mapping."""
    games = {}
    for key, profile in profiles.items():
        info = profile['coop_build']['files'].get(exe_os) or {}
        rom = profile['rom']
        games[key] = dict(title=profile['title'], lobby=profile['lobby'], exe=info.get('exe'),
                          rom_hash=rom['sha256'][0] if rom['enforce_on_import'] else None)
    return games


def todos(profile):
    """Names of watchdog entries still marked TODO, so gaps stay visible."""
    return [e['name'] for e in profile['watchdog']['ram'] if e.get('todo')]


def readable_ram(profile):
    """Watchdog entries that may be read: evidenced, with a real address. Never TODO ones."""
    out = []
    for entry in profile['watchdog']['ram']:
        if entry.get('todo'):
            continue
        out.append(dict(entry, address=parse_address(entry['address'])))
    return out


def identify_rom(profiles, sha256):
    """The profile id whose fingerprint list contains this ROM hash, else None."""
    digest = (sha256 or '').lower()
    for key, profile in profiles.items():
        if digest in profile['rom']['sha256']:
            return key
    return None


def os_key(platform):
    if platform.startswith('win'):
        return 'windows'
    return 'macos' if platform == 'darwin' else 'linux'
