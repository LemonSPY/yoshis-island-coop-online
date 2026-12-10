"""Invariant watchdog rules over snapshot streams (docs/coop-lab.md, section d).

Rules come from a game profile's `invariants`. A snapshot is the dict from snapshots.jsonl:
{"f": frame, "room": ..., "p1": {...}, "p2": {...}, "camera": {...}, "flags": {...}}.
Pure and deterministic; no game access.
"""


def get_path(snapshot, path):
    value = snapshot
    for part in path.split('.'):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _expand(paths, player):
    return [p.replace('{p}', player) for p in paths]


def _truthy(snapshot, paths):
    return all(bool(get_path(snapshot, p)) for p in paths)


def _violation(rule, frame, player, message, **values):
    return dict(rule=rule['id'], frame=frame, player=player, message=rule.get('message', message), values=values)


def _stuck(rule, snaps):
    out = []
    for player in rule.get('players') or [None]:
        paths = _expand(rule['paths'], player) if player else rule['paths']
        start = None
        flagged = False
        for snap in snaps:
            if _truthy(snap, paths):
                start = snap['f'] if start is None else start
                if not flagged and snap['f'] - start > rule['frames']:
                    out.append(_violation(rule, snap['f'], player, 'condition held too long',
                                          since=start, frames=snap['f'] - start, limit=rule['frames']))
                    flagged = True
            else:
                start, flagged = None, False
    return out


def _never(rule, snaps):
    out, active = [], False
    for snap in snaps:
        hit = _truthy(snap, rule['all']) and not any(bool(get_path(snap, p)) for p in rule.get('unless', []))
        if hit and not active:
            out.append(_violation(rule, snap['f'], None, 'forbidden combination', paths=rule['all']))
        active = hit
    return out


def _distance(rule, snaps):
    out, start, flagged = [], None, False
    for snap in snaps:
        a, b = get_path(snap, rule['a']), get_path(snap, rule['b'])
        skip = any(bool(get_path(snap, p)) for p in rule.get('skip_when_any', []))
        if skip or not isinstance(a, dict) or not isinstance(b, dict) or None in (a.get('x'), a.get('y'), b.get('x'), b.get('y')):
            start, flagged = None, False
            continue
        dx, dy = abs(a['x'] - b['x']), abs(a['y'] - b['y'])
        if dx > rule['max_dx'] or dy > rule['max_dy']:
            start = snap['f'] if start is None else start
            if not flagged and snap['f'] - start > rule.get('grace_frames', 0):
                out.append(_violation(rule, snap['f'], None, 'players too far apart', dx=dx, dy=dy, since=start))
                flagged = True
        else:
            start, flagged = None, False
    return out


def _monotonic(rule, snaps):
    out, last, room = [], None, object()
    for snap in snaps:
        current_room = get_path(snap, rule.get('within', 'room'))
        value = get_path(snap, rule['path'])
        if current_room != room:
            room, last = current_room, None
        if isinstance(value, (int, float)):
            if last is not None and value < last:
                out.append(_violation(rule, snap['f'], None, 'value decreased inside a room', before=last, after=value))
            last = value
    return out


def _peers(rule, snaps, peer):
    other = {s['f']: s for s in peer}
    out = []
    for snap in snaps:
        match = other.get(snap['f'])
        if match is None:
            continue
        diff = {p: [get_path(snap, p), get_path(match, p)] for p in rule['paths'] if get_path(snap, p) != get_path(match, p)}
        if diff:
            out.append(_violation(rule, snap['f'], None, 'peers disagree', differences=diff))
            break               # the first divergent frame is what matters; later ones follow from it
    return out


def evaluate(rules, snapshots, peer_snapshots=None):
    """Return {'violations': [...], 'skipped': [rule ids that could not run]}."""
    snaps = sorted(snapshots, key=lambda s: s['f'])
    violations, skipped = [], []
    for rule in rules:
        kind = rule['kind']
        if kind == 'equals_across_peers':
            if peer_snapshots is None:
                skipped.append(rule['id'])
            else:
                violations += _peers(rule, snaps, sorted(peer_snapshots, key=lambda s: s['f']))
        elif kind == 'max_stuck_frames':
            violations += _stuck(rule, snaps)
        elif kind == 'never':
            violations += _never(rule, snaps)
        elif kind == 'max_distance':
            violations += _distance(rule, snaps)
        elif kind == 'monotonic':
            violations += _monotonic(rule, snaps)
        else:
            skipped.append(rule['id'])
    violations.sort(key=lambda v: (v['frame'], v['rule']))
    return {'violations': violations, 'skipped': skipped}
