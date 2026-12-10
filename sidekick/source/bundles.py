"""Co-op Lab bug bundles (docs/coop-lab.md, section c).

A bundle is a zip (or an unpacked folder) holding bundle.json, inputs.jsonl, snapshots.jsonl and optionally
snapshots.peer2.jsonl and log.txt. It never holds a ROM, a save or a credential.
"""
import io
import json
from pathlib import Path
import re
import zipfile

FORMAT = 1
SUFFIX = '.coopbundle.zip'
ALLOWED = ('bundle.json', 'inputs.jsonl', 'snapshots.jsonl', 'snapshots.peer2.jsonl', 'log.txt')
FORBIDDEN_SUFFIXES = ('.sfc', '.smc', '.srm', '.sav', '.state', '.rom', '.exe', '.dll')
MAX_FILE = 64 * 1024 * 1024
HEX64 = re.compile(r'^[0-9a-f]{64}$')
SECRET = re.compile(r'(netplay_secret|bearer\s+[A-Za-z0-9._-]{12,}|password\s*[=:]\s*\S+|authorization:\s*\S+|credential\s*[=:]\s*\S{8,})', re.I)
REQUIRED = ('format', 'game', 'client_version', 'build_version', 'exe_sha256', 'state_abi', 'rom_fingerprint',
            'frame_start', 'frame_count', 'players', 'snapshot_interval')


class BundleError(ValueError):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__('; '.join(self.problems))


def _lines(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def read_files(path):
    """{name: bytes} from a bundle zip or folder, refusing anything that is not an allowed bundle file."""
    path = Path(path)
    files = {}
    if path.is_dir():
        for item in path.iterdir():
            if item.is_file():
                files[item.name] = item.read_bytes() if item.stat().st_size <= MAX_FILE else None
    else:
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    files[info.filename] = z.read(info) if info.file_size <= MAX_FILE else None
        except zipfile.BadZipFile as error:
            raise BundleError([f'not a zip file: {error}'])
    return files


def check_files(files):
    bad = []
    for name, data in files.items():
        if name.lower().endswith(FORBIDDEN_SUFFIXES):
            bad.append(f'forbidden file type: {name}')
        elif name not in ALLOWED:
            bad.append(f'unexpected file: {name}')
        elif data is None:
            bad.append(f'{name} is larger than {MAX_FILE >> 20} MB')
    return bad


class Bundle:
    def __init__(self, meta, inputs, snapshots, peer_snapshots=None, log=''):
        self.meta, self.inputs, self.snapshots, self.peer_snapshots, self.log = meta, inputs, snapshots, peer_snapshots, log

    @classmethod
    def open(cls, path):
        files = read_files(path)
        problems = check_files(files)
        if problems:
            raise BundleError(problems)
        for name in ('bundle.json', 'inputs.jsonl', 'snapshots.jsonl'):
            if name not in files:
                problems.append(f'missing {name}')
        if problems:
            raise BundleError(problems)
        try:
            meta = json.loads(files['bundle.json'].decode('utf-8'))
            inputs = _lines(files['inputs.jsonl'].decode('utf-8'))
            snapshots = _lines(files['snapshots.jsonl'].decode('utf-8'))
            peer = _lines(files['snapshots.peer2.jsonl'].decode('utf-8')) if 'snapshots.peer2.jsonl' in files else None
        except (ValueError, UnicodeDecodeError) as error:
            raise BundleError([f'unreadable bundle data: {error}'])
        log = files.get('log.txt', b'').decode('utf-8', 'replace')
        bundle = cls(meta, inputs, snapshots, peer, log)
        problems = bundle.problems()
        if problems:
            raise BundleError(problems)
        return bundle

    def problems(self):
        m, bad = self.meta, []
        if not isinstance(m, dict):
            return ['bundle.json is not an object']
        for key in REQUIRED:
            if key not in m:
                bad.append(f'bundle.json missing {key}')
        if bad:
            return bad
        if m['format'] != FORMAT:
            bad.append(f'unsupported bundle format {m["format"]!r}')
        for key in ('exe_sha256', 'rom_fingerprint'):
            if m[key] is not None and not (isinstance(m[key], str) and HEX64.match(m[key])):
                bad.append(f'{key} must be lowercase SHA-256 hex or null')
        for key in ('frame_start', 'frame_count', 'players', 'snapshot_interval'):
            if not isinstance(m[key], int) or isinstance(m[key], bool) or m[key] < (0 if key == 'frame_start' else 1):
                bad.append(f'{key} must be a positive integer')
        if bad:
            return bad
        if len(self.inputs) != m['frame_count']:
            bad.append(f'inputs.jsonl has {len(self.inputs)} frames, bundle.json says {m["frame_count"]}')
        for index, row in enumerate(self.inputs):
            expected = m['frame_start'] + index
            ok = isinstance(row, dict) and row.get('f') == expected and \
                all(isinstance(row.get(p), int) and 0 <= row[p] <= 0xffff for p in ('p1', 'p2'))
            if not ok:
                bad.append(f'inputs.jsonl line {index + 1}: expected frame {expected} with 16-bit p1/p2')
                break
        end = m['frame_start'] + m['frame_count']
        for name, stream in (('snapshots.jsonl', self.snapshots), ('snapshots.peer2.jsonl', self.peer_snapshots)):
            last = -1
            for index, snap in enumerate(stream or []):
                frame = snap.get('f') if isinstance(snap, dict) else None
                if not isinstance(frame, int) or not m['frame_start'] <= frame < end or frame <= last:
                    bad.append(f'{name} line {index + 1}: frame must be inside the bundle and increasing')
                    break
                last = frame
        if SECRET.search(self.log):
            bad.append('log.txt contains credential-like text; redact it before sharing')
        return bad

    def summary(self):
        m = self.meta
        return dict(game=m['game'], build=m['build_version'], frames=m['frame_count'],
                    snapshots=len(self.snapshots), peers=2 if self.peer_snapshots else 1, note=m.get('note', ''))


def write_bundle(path, meta, inputs, snapshots, peer_snapshots=None, log=''):
    """Write a bundle zip. Used by the future native-side exporter's Python half and by tests."""
    def jsonl(rows):
        return ''.join(json.dumps(row, separators=(',', ':')) + '\n' for row in rows)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('bundle.json', json.dumps(meta, indent=2))
        z.writestr('inputs.jsonl', jsonl(inputs))
        z.writestr('snapshots.jsonl', jsonl(snapshots))
        if peer_snapshots is not None:
            z.writestr('snapshots.peer2.jsonl', jsonl(peer_snapshots))
        if log:
            z.writestr('log.txt', log)


def list_bundles(folder):
    """[(path, summary or None, error or None)] for every bundle zip/folder directly inside folder."""
    out = []
    folder = Path(folder)
    if not folder.is_dir():
        return out
    for item in sorted(folder.iterdir()):
        if not (item.name.endswith(SUFFIX) or (item.is_dir() and (item/'bundle.json').exists())):
            continue
        try:
            out.append((item, Bundle.open(item).summary(), None))
        except BundleError as error:
            out.append((item, None, str(error)))
    return out
