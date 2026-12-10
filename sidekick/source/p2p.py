"""Direct PC-to-PC file transfer without port forwarding.

Both launchers learn their public address from a STUN server and swap it (with
a one-time key) through the SplitSync mailbox. ICE then has both sides send to
each other at the same time, which opens a path through ordinary home routers
(UDP hole punching). No file data ever goes through a server.

Over that path every datagram is encrypted with AES-256-GCM using a key from an
X25519 exchange. The receiver asks for 1 KB blocks of the file, keeps a window
of requests in flight (grows while blocks arrive, halves on loss), and checks
every piece against its SHA-256 before writing it. Pieces already on disk are
never asked for again, so a transfer continues where it stopped.

Networks that allow no direct path at all (both sides behind strict or
"symmetric" NAT, or UDP blocked) cannot connect; there is no relay.
"""
import asyncio
import hashlib
import os
import struct
import time

BLOCK = 1024                      # file bytes per datagram
BATCH = 120                       # block requests per datagram
DEFAULT_STUN = 'stun.l.google.com:19302'
CONNECT_TIMEOUT = 25
IDLE_TIMEOUT = 30                 # no data from the peer for this long ends the link
CLOSE_TIMEOUT = 2.0


async def close_ice(ice):
    """Close a connection without letting it hold up the transfer: on Windows, asyncio can fail to
    report a UDP socket as closed, and aioice then waits for that forever."""
    await asyncio.wait_for(ice.close(), CLOSE_TIMEOUT)


class LinkError(ConnectionError):
    """The direct connection could not be made or was lost."""


class Quiet(LinkError):
    """Nothing arrived within the wait; the connection may still be fine."""


def stun_server():
    value = os.environ.get('SPLITSYNC_STUN', DEFAULT_STUN).strip()
    if not value or value == 'none':
        return None
    host, _, port = value.rpartition(':')
    return host, int(port)


def _crypto():
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return hashes, serialization, X25519PrivateKey, X25519PublicKey, AESGCM, HKDF


def available():
    try:
        import aioice  # noqa: F401
        _crypto()
        return True
    except ImportError:
        return False


class Endpoint:
    """One side of a connection attempt: an ICE agent plus a one-time key."""

    def __init__(self, controlling):
        import aioice
        import aioice.stun
        aioice.stun.RETRY_MAX = 4      # give up on an unreachable STUN server after ~8 s, not ~30 s
        hashes, serialization, X25519PrivateKey, *_ = _crypto()
        self.controlling = controlling
        self.ice = aioice.Connection(ice_controlling=controlling, stun_server=stun_server())
        self.private = X25519PrivateKey.generate()
        self.public = self.private.public_key().public_bytes(serialization.Encoding.Raw,
                                                             serialization.PublicFormat.Raw)

    async def gather(self):
        await asyncio.wait_for(self.ice.gather_candidates(), 20)
        return {'ufrag': self.ice.local_username, 'pwd': self.ice.local_password,
                'candidates': [c.to_sdp() for c in self.ice.local_candidates][:32],
                'key': self.public.hex()}

    async def connect(self, remote, context):
        """Punch through to the peer described by `remote`. Returns an encrypted Link."""
        from aioice import Candidate
        hashes, serialization, _, X25519PublicKey, AESGCM, HKDF = _crypto()
        try:
            peer_key = bytes.fromhex(remote['key'])
            self.ice.remote_username = str(remote['ufrag'])
            self.ice.remote_password = str(remote['pwd'])
            for sdp in list(remote['candidates'])[:32]:
                try:
                    await self.ice.add_remote_candidate(Candidate.from_sdp(str(sdp)))
                except ValueError:
                    continue
            await self.ice.add_remote_candidate(None)
            await asyncio.wait_for(self.ice.connect(), CONNECT_TIMEOUT)
        except (asyncio.TimeoutError, ConnectionError, KeyError, TypeError, ValueError) as error:
            await self.close()
            raise LinkError(f'No direct path to the other PC ({error or "timed out"}).') from None
        shared = self.private.exchange(X25519PublicKey.from_public_bytes(peer_key))
        keys = sorted([self.public, peer_key])
        key = HKDF(hashes.SHA256(), 32, None, b'splitsync-file-v1' + keys[0] + keys[1] + context.encode()).derive(shared)
        return Link(self.ice, AESGCM(key), self.controlling)

    async def close(self):
        try:
            await close_ice(self.ice)
        except Exception:     # closing a half-open agent must never mask the real error
            pass


class Link:
    """Encrypted datagrams over a connected ICE pair."""

    def __init__(self, ice, aead, controlling):
        self.ice, self.aead = ice, aead
        self.mine, self.theirs = (b'\1\0\0\0', b'\2\0\0\0') if controlling else (b'\2\0\0\0', b'\1\0\0\0')
        self.counter = 0

    async def send(self, payload):
        self.counter += 1
        count = struct.pack('>Q', self.counter)
        await self.ice.send(count + self.aead.encrypt(self.mine + count, payload, None))

    async def recv(self, timeout):
        while True:
            try:
                data = await asyncio.wait_for(self.ice.recv(), timeout)
            except asyncio.TimeoutError:
                raise Quiet('The other PC stopped answering.') from None
            except ConnectionError:
                raise LinkError('The direct connection closed.') from None
            try:
                return self.aead.decrypt(self.theirs + data[:8], data[8:], None)
            except Exception:
                continue                  # not ours or damaged: ignore

    async def close(self):
        try:
            await close_ice(self.ice)
        except Exception:
            pass


# file pieces ──────────────────────────────────────────────────────────────

def piece_size_for(size):
    """1 MB pieces, larger for big files so a manifest stays at most 512 pieces."""
    piece = 1024 * 1024
    while size > piece * 512:
        piece *= 2
    return piece


def manifest(path, size):
    """Piece size, piece hashes (first 16 bytes of SHA-256) and whole-file SHA-256."""
    piece = piece_size_for(size)
    whole = hashlib.sha256()
    pieces = []
    with open(path, 'rb') as source:
        while True:
            data = source.read(piece)
            if not data:
                break
            whole.update(data)
            pieces.append(hashlib.sha256(data).hexdigest()[:32])
    return {'pieceSize': piece, 'pieces': pieces, 'sha256': whole.hexdigest(), 'size': size}


def piece_length(info, index):
    return min(info['pieceSize'], info['size'] - index * info['pieceSize'])


async def serve(link, path, info, on_progress=lambda sent: None):
    """Sender: answer block requests until the receiver says it is finished."""
    cache = {}
    sent = 0
    with open(path, 'rb') as source:
        while True:
            message = await link.recv(IDLE_TIMEOUT)
            kind = message[:1]
            if kind == b'F':
                return True
            if kind == b'H':
                await link.send(b'H')
            elif kind == b'R':
                count = struct.unpack_from('>H', message, 1)[0]
                for i in range(min(count, BATCH)):
                    piece, block = struct.unpack_from('>II', message, 3 + i * 8)
                    if piece >= len(info['pieces']) or block * BLOCK >= piece_length(info, piece):
                        continue
                    if piece not in cache:
                        if len(cache) >= 4:
                            cache.pop(next(iter(cache)))
                        source.seek(piece * info['pieceSize'])
                        cache[piece] = source.read(piece_length(info, piece))
                    data = cache[piece][block * BLOCK:(block + 1) * BLOCK]
                    await link.send(b'D' + struct.pack('>II', piece, block) + data)
                    sent += len(data)
                on_progress(sent)


async def fetch(link, info, have, write_piece, on_progress=lambda done: None, cancelled=lambda: False):
    """Receiver: request every missing block, verify and store each piece."""
    total = len(info['pieces'])
    todo = [p for p in range(total) if p not in have]
    buffers = {}                       # piece -> [bytearray, missing block set]
    queue = []                         # (piece, block) not yet requested
    outstanding = {}                   # (piece, block) -> time requested
    window, srtt = 32.0, 0.25
    last_data = time.monotonic()
    last_loss = 0.0
    done_bytes = sum(piece_length(info, p) for p in have)

    def open_piece():
        while todo and len(buffers) < 3:
            piece = todo.pop(0)
            length = piece_length(info, piece)
            blocks = (length + BLOCK - 1) // BLOCK
            buffers[piece] = [bytearray(length), set(range(blocks))]
            queue.extend((piece, b) for b in range(blocks))

    open_piece()
    await link.send(b'H')
    while buffers:
        if cancelled():
            raise LinkError('Paused.')
        batch = []
        while queue and len(outstanding) + len(batch) < int(window):
            item = queue.pop(0)
            if item[0] in buffers and item[1] in buffers[item[0]][1]:
                batch.append(item)
        now = time.monotonic()
        for start in range(0, len(batch), BATCH):
            part = batch[start:start + BATCH]
            await link.send(b'R' + struct.pack('>H', len(part)) + b''.join(struct.pack('>II', *i) for i in part))
            for item in part:
                outstanding[item] = now
        rto = min(2.0, max(0.15, srtt * 2.5))
        try:
            message = await link.recv(rto)
        except Quiet:
            message = b''
        now = time.monotonic()
        if message[:1] == b'D':
            piece, block = struct.unpack_from('>II', message, 1)
            sent_at = outstanding.pop((piece, block), None)
            if sent_at is not None:
                srtt = srtt * .875 + (now - sent_at) * .125
                window = min(512.0, window + 1.0 / max(window, 1.0) * 4)
            last_data = now
            entry = buffers.get(piece)
            if entry and block in entry[1]:
                data = message[9:]
                entry[0][block * BLOCK:block * BLOCK + len(data)] = data
                entry[1].discard(block)
                if not entry[1]:
                    del buffers[piece]
                    if hashlib.sha256(entry[0]).hexdigest()[:32] == info['pieces'][piece]:
                        write_piece(piece, bytes(entry[0]))
                        have.add(piece)
                        done_bytes += len(entry[0])
                        on_progress(done_bytes)
                    else:
                        todo.insert(0, piece)      # damaged on the way: fetch it again
                    open_piece()
        elif message[:1] == b'H':
            last_data = now
        # Requests that took too long are asked again; treat that as congestion.
        late = [item for item, sent_at in outstanding.items() if now - sent_at > rto]
        if late:
            for item in late:
                del outstanding[item]
            queue[:0] = late
            if now - last_loss > srtt:
                window = max(8.0, window / 2)
                last_loss = now
        if now - last_data > IDLE_TIMEOUT:
            raise LinkError('The other PC stopped sending.')
    for _ in range(3):
        await link.send(b'F')
    return True
