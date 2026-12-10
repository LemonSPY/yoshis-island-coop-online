#!/usr/bin/env python3
"""Co-op Lab bundle tool: validate, list, check and replay bug bundles (docs/coop-lab.md).

  coop_replay.py validate BUNDLE
  coop_replay.py list [FOLDER]
  coop_replay.py check BUNDLE [--profiles DIR]
  coop_replay.py replay BUNDLE --build DIR --session DIR [--timeout S]

Exit codes: 0 ok (including a clear no-op), 1 problems or invariant violations, 2 refused (mismatch).
Replay needs a native build that understands the `replay` control command; without it nothing is driven.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'sidekick'/'source'))
import bundles          # noqa: E402
import invariants       # noqa: E402
import profiles         # noqa: E402

DEFAULT_PROFILES = Path(__file__).resolve().parents[1]/'sidekick'/'games'


def cmd_validate(args, out):
    try:
        bundle = bundles.Bundle.open(args.bundle)
    except bundles.BundleError as error:
        for problem in error.problems:
            print('PROBLEM:', problem, file=out)
        return 1
    print('OK:', json.dumps(bundle.summary()), file=out)
    return 0


def cmd_list(args, out):
    items = bundles.list_bundles(args.folder)
    if not items:
        print('No bundles found.', file=out)
    bad = 0
    for path, summary, error in items:
        if error:
            bad += 1
            print(f'{path.name}  INVALID: {error}', file=out)
        else:
            print(f"{path.name}  {summary['game']}  build {summary['build']}  {summary['frames']} frames  "
                  f"{summary['snapshots']} snapshots  {summary['note']}".rstrip(), file=out)
    return 1 if bad else 0


def cmd_check(args, out):
    try:
        bundle = bundles.Bundle.open(args.bundle)
        game = profiles.load_profiles(args.profiles)[bundle.meta['game']]
    except (bundles.BundleError, profiles.ProfileError, KeyError) as error:
        print('PROBLEM:', error, file=out)
        return 1
    report = invariants.evaluate(game['invariants'], bundle.snapshots, bundle.peer_snapshots)
    for rule in report['skipped']:
        print(f'SKIPPED: {rule} (needs the second peer\'s snapshots)', file=out)
    for v in report['violations']:
        print(f"VIOLATION: {v['rule']} frame {v['frame']} {v['player'] or ''} {v['message']} {json.dumps(v['values'])}", file=out)
    if not report['violations']:
        print('No invariant violations in the recorded snapshots.', file=out)
    return 1 if report['violations'] else 0


def build_matches(bundle, build_dir, game):
    """(ok, message). Compares the executable's SHA-256 with the bundle's recorded build."""
    names = []
    for info in game['coop_build']['files'].values():      # any OS entry: the build may be a Linux/macOS port
        if info:
            names += [info['exe'], info['exe'].removesuffix('.exe')]
    exe = next((Path(build_dir)/n for n in names if (Path(build_dir)/n).is_file()), None)
    if not exe:
        return None, f'No co-op build found in {build_dir}.'
    recorded = bundle.meta['exe_sha256']
    if recorded and hashlib.sha256(exe.read_bytes()).hexdigest() != recorded:
        return False, 'This build is not the build the bundle was recorded with. Refusing to replay across builds.'
    return True, ''


def cmd_replay(args, out):
    try:
        bundle = bundles.Bundle.open(args.bundle)
        game = profiles.load_profiles(args.profiles)[bundle.meta['game']]
    except (bundles.BundleError, profiles.ProfileError, KeyError) as error:
        print('PROBLEM:', error, file=out)
        return 1
    ok, message = build_matches(bundle, args.build, game) if args.build else (None, 'No --build given.')
    if ok is None:
        print(f'{message} Bundle is valid; replay not run.', file=out)
        return 0
    if not ok:
        print(message, file=out)
        return 2
    session = Path(args.session)
    status = {}
    try:
        status = json.loads((session/'status.json').read_text('utf-8'))
    except (OSError, ValueError):
        pass
    if bundle.meta['state_abi'] and status.get('abi') and status['abi'] != bundle.meta['state_abi']:
        print(f"State ABI mismatch (bundle {bundle.meta['state_abi']}, build {status['abi']}). Refusing to replay.", file=out)
        return 2
    if 'replay' not in status.get('commands', []):
        print('This build does not advertise native input playback (status.json commands lacks "replay"). '
              'Bundle is valid; nothing was driven. See docs/coop-lab.md (e).', file=out)
        return 0
    stage = session/'replay'
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    files = bundles.read_files(args.bundle)
    for name in ('bundle.json', 'inputs.jsonl'):
        (stage/name).write_bytes(files[name])
    token = uuid.uuid4().hex
    pending = session/'control.pending'
    pending.write_text(f'{token} replay\n', encoding='ascii')
    pending.replace(session/'control.txt')
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        try:
            result = json.loads((session/'control-result.json').read_text('utf-8'))
        except (OSError, ValueError):
            result = {}
        if result.get('id') == token:
            print('Replay result:', result.get('result'), file=out)
            return 0 if result.get('result') == 'ok' else 1
        time.sleep(0.05)
    print('The game did not acknowledge the replay command in time.', file=out)
    return 1


def main(argv=None, out=None):
    out = out or sys.stdout
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('validate').add_argument('bundle')
    sub.add_parser('list').add_argument('folder', nargs='?', default='.')
    for name in ('check', 'replay'):
        p = sub.add_parser(name)
        p.add_argument('bundle')
        p.add_argument('--profiles', default=str(DEFAULT_PROFILES))
        if name == 'replay':
            p.add_argument('--build')
            p.add_argument('--session', default='.')
            p.add_argument('--timeout', type=float, default=20)
    args = parser.parse_args(argv)
    return {'validate': cmd_validate, 'list': cmd_list, 'check': cmd_check, 'replay': cmd_replay}[args.command](args, out)


if __name__ == '__main__':
    sys.exit(main())
