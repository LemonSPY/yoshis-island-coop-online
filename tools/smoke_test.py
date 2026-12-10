"""SplitSync client smoke test. Prints nothing when everything works; prints FAIL / ISSUE lines otherwise.

    python tools/smoke_test.py                 # everything (about a minute; two game windows open briefly)
    python tools/smoke_test.py -v              # also say what it is doing
    python tools/smoke_test.py --skip-game     # windows and file transfer only
    python tools/smoke_test.py --keep          # keep the test data folders (kept anyway when something fails)

What it does, on this PC, with throwaway data folders (your real library is only read):
  1. Opens the Qt launcher (--smoke-test) and the new web UI (--new-ui) and checks they render without errors.
  2. Starts two launcher clients, each with its own data folder, signed in to your account.
     The host client hosts a room and the guest client joins it: two real game processes connect through the
     SplitSync lobby, play for a few seconds, and both simulations must advance.
  3. While they play, the host sends a file to the guest: a real peer-to-peer transfer between the two clients.
     The account mailbox that carries the offer is a local stand-in, because one account cannot send to itself.
  4. Reads every client log (launcher.log, game.log) for errors and desync reports.

Needs: Yoshi installed and a ROM added in your launcher, and a signed-in account (the token file is copied; it is
encrypted to your Windows user, so it only works on this PC). Exit code 0 = pass, 1 = failure, 2 = could not run.
"""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO/'sidekick'/'source'
sys.path.insert(0, str(SOURCE))

problems = []          # (kind, text)
verbose = False


def fail(text):
    problems.append(('FAIL', text))
    print('FAIL: ' + text, flush=True)


def issue(text):
    problems.append(('ISSUE', text))
    print('ISSUE: ' + text, flush=True)


def say(text):
    if verbose:
        print('  .. ' + text, flush=True)


def tail(path, lines=15):
    try:
        return '\n'.join('      ' + line for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines()[-lines:])
    except OSError:
        return '      (no log)'


# Lines in client logs that mean something went wrong. Checked case-insensitively; NOISE lines are ignored.
SUSPECT = re.compile(r'desync|mismatch|diverg|traceback|exception|assert|fatal|crash|segfault|access violation|'
                     r'\berror\b|failed|timed out|disconnect', re.I)
NOISE = re.compile(r'no joysticks detected|sdl reports 0 joystick|plug controller in|gamepad|\[netplay selftest\].* error=\s*$', re.I)


def scan_log(label, path):
    try:
        text = Path(path).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return
    seen = set()
    for line in text.splitlines():
        if SUSPECT.search(line) and not NOISE.search(line):
            key = re.sub(r'[\d.]+', '#', line)[:120]
            if key not in seen:
                seen.add(key)
                issue(f'{label}: {line.strip()[:220]}')
            if len(seen) >= 8:
                issue(f'{label}: more suspicious lines; see {path}')
                return


# --- 1. windows ---------------------------------------------------------------------------------------------------

def run_app(args, root, env_extra=None, timeout=90):
    env = dict(os.environ, SIDEKICK_DATA_ROOT=str(root), PYTHONIOENCODING='utf-8', **(env_extra or {}))
    try:
        result = subprocess.run([sys.executable, 'app.py', *args], cwd=SOURCE, env=env, capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    return result


def check_windows(work, seed_account):
    root = work/'gui-qt'
    seed_account(root)
    say('Qt launcher: --smoke-test')
    result = run_app(['--smoke-test', '--data', str(root)], root)
    if result is None:
        fail('Qt launcher smoke test did not finish within 90 s')
    elif result.returncode != 0 or 'smoke test passed' not in result.stdout:
        fail(f'Qt launcher smoke test exited {result.returncode}:\n{(result.stdout + result.stderr)[-1500:]}')
    elif result.stderr.strip():
        issue('Qt launcher wrote to stderr: ' + result.stderr.strip()[-600:])

    root = work/'gui-web'
    seed_account(root)
    if not (REPO/'sidekick'/'ui'/'dist'/'index.html').is_file():
        fail('new UI is not built (sidekick/ui/dist missing): run npm ci && npm run build in sidekick/ui')
        return
    say('new web UI: --new-ui with a self check after 8 s')
    result = run_app(['--new-ui'], root, {'SPLITSYNC_SELF_CHECK': '8'})
    if result is None:
        fail('new UI did not report within 90 s (window hung?)')
        return
    line = next((l for l in result.stdout.splitlines() if l.startswith('SELF_CHECK ')), None)
    if result.returncode != 0 or not line:
        fail(f'new UI exited {result.returncode} without a self check:\n{(result.stdout + result.stderr)[-1500:]}')
        return
    data = json.loads(line[len('SELF_CHECK '):])
    say(f"new UI rendered {data.get('nodes')} elements; nav {data.get('nav')}")
    if not data.get('bridge'):
        fail('new UI: the Qt bridge (qt.webChannelTransport) is missing, so buttons cannot reach the launcher')
    if (data.get('nodes') or 0) < 30:
        fail(f"new UI looks blank ({data.get('nodes')} elements). Text: {data.get('text')!r}")
    for error in data.get('console_errors') or []:
        issue('new UI console error: ' + error[:300])
    log = root/'logs'/'launcher.log'
    if not log.is_file():
        issue('new UI wrote no launcher.log')
    else:
        scan_log('new UI launcher.log', log)


# --- 2/3. two clients ---------------------------------------------------------------------------------------------

HOST_EMAIL, GUEST_EMAIL = 'host@smoke.test', 'guest@smoke.test'
TOKENS = {'smoke-host-' + 'h' * 40: HOST_EMAIL, 'smoke-guest-' + 'g' * 40: GUEST_EMAIL}


class Mailbox(BaseHTTPRequestHandler):
    """Local stand-in for /api/client/mailbox, so the two clients act as two accounts."""
    messages, counter, lock = [], itertools.count(1), threading.Lock()

    def log_message(self, *args):
        pass

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def user(self):
        value = self.headers.get('Authorization', '')
        user = TOKENS.get(value[7:]) if value.startswith('Bearer ') else None
        if not user:
            self.reply(401, {'error': 'unauthorized'})
        return user

    def do_POST(self):
        user = self.user()
        if not user:
            return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        with Mailbox.lock:
            if self.path == '/api/client/mailbox':
                if body['to'] not in TOKENS.values():
                    return self.reply(404, {'error': 'recipient_not_found'})
                Mailbox.messages.append({'id': str(next(Mailbox.counter)), 'to': body['to'], 'from': user,
                                         'kind': body['kind'], 'body': body['body'],
                                         'expires': time.time() + body['ttlSeconds']})
                return self.reply(201, {'ok': True})
            if self.path == '/api/client/mailbox/ack':
                Mailbox.messages = [m for m in Mailbox.messages if not (m['to'] == user and m['id'] in body['ids'])]
                return self.reply(200, {'ok': True})
        self.reply(404, {'error': 'not_found'})

    def do_GET(self):
        user = self.user()
        if not user:
            return
        with Mailbox.lock:
            mine = [{'id': m['id'], 'from': {'email': m['from']}, 'kind': m['kind'], 'body': m['body']}
                    for m in Mailbox.messages if m['to'] == user and m['expires'] > time.time()]
        self.reply(200, {'messages': mine})


class Stand:
    """The account a client's file transfers use: a stand-in identity for the local mailbox."""
    signed_in = True

    def __init__(self, token):
        self.token, self.email = token, TOKENS[token]

    def _token(self):
        return self.token


class Client:
    def __init__(self, name, root, token):
        from main import Terminal
        from library import Library
        import files
        self.name, self.root, self.lines = name, root, []
        self.terminal = Terminal(Library(root), self.report)
        self.terminal.transfers.stop()
        engine = files.Transfers(self.terminal.shelf, Stand(token), self.report)
        engine.FAST = engine.ACTIVE = engine.PENDING = 0.3
        engine.IDLE = 0.6
        self.terminal.transfers = engine
        engine.start()

    def report(self, *parts):
        text = ' '.join(map(str, parts))
        self.lines.append(text)
        say(f'{self.name}: {text}')

    def run(self, *command):
        self.terminal.execute(command[0], list(command[1:]))

    def tick(self):
        try:
            self.terminal.tick()
        except (OSError, ValueError, RuntimeError) as error:
            issue(f'{self.name} client tick: {error}')

    @property
    def session(self):
        return self.terminal.session

    def status(self):
        return self.session.last_status if self.session else {}

    def close(self):
        session = self.session
        if session and session.process and session.process.poll() is None:
            session.process.terminate()
            try:
                session.process.wait(10)
            except subprocess.TimeoutExpired:
                session.process.kill()
        for _ in range(8):
            self.tick()
            if not self.session:
                break
            time.sleep(0.25)
        self.terminal.transfers.stop()
        self.terminal.pool.shutdown(cancel_futures=True)


def make_client_folder(root, real, build):
    """A data folder with its own copy of the game build and ROM, signed in to the same account."""
    from library import Library
    library = Library(root)
    game = root/'games'/'yoshi'/'build'
    shutil.copytree(build, game, ignore=shutil.ignore_patterns('saves', '*.log', 'last_run_report.json'))
    (game/'saves').mkdir(exist_ok=True)
    library.register_executable('yoshi', game/build_exe(real).name)
    library.rom('yoshi').parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(real.rom('yoshi'), library.rom('yoshi'))
    shutil.copy2(real.root/'games'/'yoshi'/'userdata'/'controls.json', library.rom('yoshi').parent/'controls.json') \
        if (real.root/'games'/'yoshi'/'userdata'/'controls.json').is_file() else None
    library.settings.update(selected_game='yoshi', auto_updates=False, live_updates=False, game_muted=True,
                            delay_frames=real.settings.get('delay_frames', 4))
    library.save_settings()


def build_exe(real):
    return real.executable('yoshi')


def check_clients(work, seed_account, seconds):
    import files
    from library import Library
    from paths import DATA_DIR
    real = Library(DATA_DIR)
    try:
        exe = build_exe(real)
    except (TypeError, OSError):
        exe = None
    if not exe or not exe.is_file():
        fail(f'Yoshi is not installed in {DATA_DIR}; install it in the launcher first (two-client test skipped)')
        return
    if not real.rom('yoshi').is_file():
        fail('No Yoshi ROM in your launcher; add it first (two-client test skipped)')
        return

    server = ThreadingHTTPServer(('127.0.0.1', 0), Mailbox)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    files.Mailbox.site = f'http://127.0.0.1:{server.server_port}'   # every client in this process uses it

    clients = []
    try:
        for name, token in zip(('host', 'guest'), TOKENS):
            root = work/name
            seed_account(root)
            make_client_folder(root, real, exe.parent)
            clients.append(Client(name, root, token))
        host, guest = clients
        if not host.terminal.account.signed_in:
            fail('the copied sign-in did not load; sign in to the launcher on this PC first')
            return
        host.run('friend-add', 'Smoke guest', 'smoke', GUEST_EMAIL)
        guest.run('friend-add', 'Smoke host', 'smoke', HOST_EMAIL)

        room = 'smoke-' + ''.join(random.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(8))
        say(f'host hosts {room}; guest joins')
        try:
            host.run('host', room)
            time.sleep(1.5)                     # let the host create the room before the guest looks for it
            guest.run('join', room)
        except (OSError, ValueError, RuntimeError) as error:
            fail(f'could not start the game: {error}')
            return

        payload = os.urandom(3 * 1024 * 1024 + 123)
        source = work/'smoke level pack.zip'
        source.write_bytes(payload)
        digest = hashlib.sha256(payload).hexdigest()
        host.run('file-add', str(source))
        entry = host.terminal.shelf.entries()[-1]
        host.run('file-send', entry['id'], 'Smoke guest')

        started = time.monotonic()
        playing_since = None
        sims = {}
        accepted = received = False
        while time.monotonic() - started < 120:
            for client in clients:
                client.tick()
            for client in clients:
                if not client.session:
                    fail(f'{client.name} game closed early. Last lines of its game.log:\n'
                         f'{tail(client.terminal.last_log)}')
                    return
            if not accepted:
                offer = next((t for t in guest.terminal.transfers.incoming() if t.get('status') == 'offered'), None)
                if offer:
                    say('guest accepts the file')
                    guest.run('file-accept', offer['id'])
                    accepted = True
            if accepted and not received:
                received = any(e.get('sha256') == digest for e in guest.terminal.shelf.entries())
                if received:
                    say(f'file arrived after {time.monotonic() - started:.1f} s, checksum matches')
            statuses = [c.status() for c in clients]
            if playing_since is None and all(s.get('phase') == 'playing' and s.get('protocol') == 1 for s in statuses):
                playing_since = time.monotonic()
                sims = {c.name: s.get('sim', 0) for c, s in zip(clients, statuses)}
                say(f'both games connected and playing after {playing_since - started:.1f} s (sim {sims})')
            if playing_since and time.monotonic() - playing_since >= seconds and (received or
                                                                                 time.monotonic() - started > 90):
                break
            time.sleep(0.25)

        statuses = {c.name: c.status() for c in clients}
        if playing_since is None:
            fail('the two games never both reached "playing" within 120 s. Phases: '
                 + ', '.join(f"{n} {s.get('phase', 'no status')}" for n, s in statuses.items())
                 + ''.join(f'\n    {c.name} game.log:\n{tail(c.terminal.last_log)}' for c in clients))
        else:
            for name, status in statuses.items():
                if status.get('sim', 0) <= sims.get(name, 0):
                    fail(f'{name} game stopped advancing while playing (sim {sims.get(name)} -> {status.get("sim")})')
            if statuses['host'].get('session') != statuses['guest'].get('session'):
                fail(f"host and guest are in different sessions ({statuses['host'].get('session')} vs "
                     f"{statuses['guest'].get('session')})")
            if {statuses['host'].get('slot'), statuses['guest'].get('slot')} != {0, 1}:
                fail(f"player slots are wrong: host {statuses['host'].get('slot')}, guest {statuses['guest'].get('slot')}")
        if not accepted:
            fail('the guest never got the file offer. Host transfer notes: ' + json.dumps(host.terminal.transfers.notes))
        elif not received:
            fail('the file did not arrive at the guest. Notes: host ' + json.dumps(host.terminal.transfers.notes)
                 + ' guest ' + json.dumps(guest.terminal.transfers.notes))
    finally:
        for client in clients:
            client.close()
        files.Mailbox.site = None
        server.shutdown()

    for client in clients:
        for line in client.lines:
            if re.search(r"failed|can't|cannot|could not|error|not live|ended", line, re.I):
                issue(f'{client.name} client said: {line[:240]}')
        log = client.root/'logs'/'launcher.log'
        if not log.is_file():
            issue(f'{client.name} client wrote no launcher.log')
        else:
            text = log.read_text(encoding='utf-8', errors='replace')
            if 'phase' not in text:
                issue(f'{client.name} launcher.log has no game phase lines')
            scan_log(f'{client.name} launcher.log', log)
        if client.terminal.last_log:
            scan_log(f'{client.name} game.log', client.terminal.last_log)


# --- main ---------------------------------------------------------------------------------------------------------

def main():
    global verbose
    parser = argparse.ArgumentParser(description='SplitSync client smoke test (silent when it passes).')
    parser.add_argument('-v', '--verbose', action='store_true', help='say what it is doing')
    parser.add_argument('--keep', action='store_true', help='keep the test data folders')
    parser.add_argument('--skip-gui', action='store_true', help='skip the two launcher windows')
    parser.add_argument('--skip-game', action='store_true', help='skip the two-client game and file test')
    parser.add_argument('--seconds', type=float, default=3, help='how long the two games play (default 3)')
    args = parser.parse_args()
    verbose = args.verbose
    os.environ.setdefault('SPLITSYNC_DEBUG', '1' if verbose else '')

    from paths import DATA_DIR
    from update_core import read_json
    token = DATA_DIR/'account.token'
    real_settings = read_json(DATA_DIR/'settings.json', {})
    if not token.is_file() or not real_settings.get('account'):
        print(f'SKIP: no signed-in account in {DATA_DIR}. Sign in to the launcher on this PC, then run this again.')
        return 2

    def seed_account(root):
        root.mkdir(parents=True, exist_ok=True)
        shutil.copy2(token, root/'account.token')
        (root/'settings.json').write_text(json.dumps({
            'account': real_settings['account'], 'last_account_email': real_settings.get('last_account_email'),
            'last_seen_version': real_settings.get('last_seen_version'), 'auto_updates': False}), encoding='utf-8')

    work = Path(tempfile.mkdtemp(prefix='splitsync-smoke-'))
    say(f'test data in {work}')
    started = time.monotonic()
    try:
        if not args.skip_gui:
            check_windows(work, seed_account)
        if not args.skip_game:
            check_clients(work, seed_account, args.seconds)
    except Exception as error:   # the test itself broke: still say so on one line, with where
        import traceback
        fail(f'smoke test crashed: {type(error).__name__}: {error}\n{traceback.format_exc()[-1500:]}')
    failed = any(kind == 'FAIL' for kind, _ in problems)
    if problems or args.keep:
        print(f'Logs and test data kept in {work}')
    else:
        shutil.rmtree(work, ignore_errors=True)
    say(f'done in {time.monotonic() - started:.0f} s: {len(problems)} problem(s)')
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
