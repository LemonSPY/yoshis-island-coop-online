"""Synthetic bundles for tests and demos. No game data."""
import hashlib

import bundles

ROM_HASH = hashlib.sha256(b'synthetic rom').hexdigest()


def meta(frames=300, interval=30, exe=None, **extra):
    base = dict(format=1, game='yoshi', client_version='0.0.0-test', build_version='test-build',
                exe_sha256=exe, state_abi='yi-native-v2-exec1', rom_fingerprint=ROM_HASH,
                frame_start=0, frame_count=frames, players=2, snapshot_interval=interval)
    base.update(extra)
    return base


def inputs(frames=300):
    return [{'f': f, 'p1': (f * 7) & 0xffff, 'p2': (f * 3) & 0xffff} for f in range(frames)]


def snapshot(f, p1=None, p2=None, room=1, **flags):
    base = {'x': 100, 'y': 50, 'state': 0, 'recovering': False}
    return {'f': f, 'room': room, 'p1': {**base, **(p1 or {})}, 'p2': {**base, 'x': 130, **(p2 or {})},
            'camera': {'x': 0, 'y': 0}, 'flags': flags}


def healthy(frames=300, interval=30):
    return [snapshot(f) for f in range(0, frames, interval)]


def stuck_revive(frames=900, interval=30):
    """Player 2 stays down from frame 60 to the end: the boss-platform bug shape."""
    return [snapshot(f, p2={'recovering': f >= 60}) for f in range(0, frames, interval)]


def write(path, **kw):
    frames = kw.pop('frames', 300)
    interval = kw.pop('interval', 30)
    snaps = kw.pop('snapshots', None) or healthy(frames, interval)
    bundles.write_bundle(path, meta(frames, interval, **kw.pop('meta', {})), inputs(frames), snaps,
                         kw.pop('peer', None), kw.pop('log', ''))
