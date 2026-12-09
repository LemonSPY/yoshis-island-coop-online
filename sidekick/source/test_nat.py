"""Direct transfer across two simulated home routers (Linux, root, opt-in).

    SPLITSYNC_NAT_TEST=1 sudo python -m unittest test_nat -v

Builds network namespaces:

    pcA 10.1.0.2 ── routerA (NAT, drops unsolicited inbound) ──┐
                                                                ├── "internet" 198.51.100.0/24:
    pcB 10.2.0.2 ── routerB (NAT, drops unsolicited inbound) ──┘     STUN + mailbox stand-in at .1

Neither PC has an open or forwarded port. Each runs a real launcher transfer
engine in its own process. The internet link is slowed with netem so that
interruptions land mid-transfer. Also checks that no file data goes through the
mailbox, that pulling the network cable or closing either launcher resumes, and
that two "symmetric" NATs fail with a clear message instead of hanging.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = Path(__file__).resolve().parent
WAN = '198.51.100'
NS = ['ss-wan', 'ss-ra', 'ss-rb', 'ss-pa', 'ss-pb']
SENDER, RECEIVER = 'a1' * 32, 'b2' * 32


def sh(*commands, check=True):
    for command in commands:
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        if check and result.returncode:
            raise RuntimeError(f'{command}: {result.stderr.strip()}')


def ns(name, command, check=True):
    sh(f'ip netns exec {name} {command}', check=check)


def build(symmetric=False):
    teardown()
    for name in NS:
        sh(f'ip netns add {name}')
        ns(name, 'ip link set lo up')
    ns('ss-wan', 'ip link add br0 type bridge')
    ns('ss-wan', f'ip addr add {WAN}.1/24 dev br0')
    ns('ss-wan', 'ip link set br0 up')
    for side, last, lan in (('a', 10, '10.1.0'), ('b', 20, '10.2.0')):
        router, pc = f'ss-r{side}', f'ss-p{side}'
        sh(f'ip link add w{side} netns {router} type veth peer name wp{side} netns ss-wan',
           f'ip link add l{side} netns {router} type veth peer name eth0 netns {pc}')
        ns('ss-wan', f'ip link set wp{side} master br0')
        ns('ss-wan', f'ip link set wp{side} up')
        ns(router, f'ip addr add {WAN}.{last}/24 dev w{side}')
        ns(router, f'ip addr add {lan}.1/24 dev l{side}')
        ns(router, f'ip link set w{side} up')
        ns(router, f'ip link set l{side} up')
        ns(router, 'sysctl -qw net.ipv4.ip_forward=1')
        ns(pc, f'ip addr add {lan}.2/24 dev eth0')
        ns(pc, 'ip link set eth0 up')
        ns(pc, f'ip route add default via {lan}.1')
        masquerade = 'MASQUERADE --random-fully' if symmetric else 'MASQUERADE'
        ns(router, f'iptables -t nat -A POSTROUTING -o w{side} -j {masquerade}')
        # No open ports: only replies to connections the PC started get in.
        ns(router, f'iptables -A FORWARD -i w{side} -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT')
        ns(router, f'iptables -A FORWARD -i w{side} -j DROP')
        ns(router, f'iptables -A INPUT -i w{side} -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT')
        ns(router, f'iptables -A INPUT -i w{side} -j DROP')
        # A home connection: 40 Mbit/s, 15 ms each way, a little loss.
        ns(router, f'tc qdisc add dev w{side} root netem rate 40mbit delay 15ms loss 0.3%', check=False)


def teardown():
    for name in NS:
        sh(f'ip netns pids {name} 2>/dev/null | xargs -r kill -9', check=False)
        sh(f'ip netns del {name}', check=False)


def cable(side, up):
    ns(f'ss-r{side}', f'ip link set w{side} {"up" if up else "down"}')


# processes run inside the namespaces ──────────────────────────────────────

def serve_internet(port_file):
    """STUN binding responder on :3478 and the mailbox stand-in on :8080."""
    from http.server import ThreadingHTTPServer
    from aioice import stun
    import test_files

    class Counting(test_files.FakeMailbox):
        received = 0

        def do_POST(self):
            Counting.received += int(self.headers.get('Content-Length') or 0)
            Path(port_file).write_text(str(Counting.received))
            super().do_POST()

    server = ThreadingHTTPServer((f'{WAN}.1', 8080), Counting)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    class Stun(asyncio.DatagramProtocol):
        def connection_made(self, transport):
            self.transport = transport

        def datagram_received(self, data, addr):
            try:
                request = stun.parse_message(data)
            except ValueError:
                return
            response = stun.Message(message_method=stun.Method.BINDING, message_class=stun.Class.RESPONSE,
                                    transaction_id=request.transaction_id)
            response.attributes['XOR-MAPPED-ADDRESS'] = addr
            self.transport.sendto(bytes(response), addr)

    async def run():
        await asyncio.get_running_loop().create_datagram_endpoint(Stun, local_addr=(f'{WAN}.1', 3478))
        await asyncio.Event().wait()
    asyncio.run(run())


def run_peer(role, data_dir, source, status_file):
    """One launcher: the sender offers `source` to the friend; the receiver accepts it."""
    import account
    import files
    from test_files import Person, fast
    from library import Library
    account.SITE = f'http://{WAN}.1:8080'
    os.environ['SPLITSYNC_STUN'] = f'{WAN}.1:3478'
    library = Library(data_dir)
    library.settings['friend_rooms'] = {'Sam': 'sams island'}
    library.settings['friend_accounts'] = {'Sam': 'friend@example.com'}
    shelf = files.FileShelf(library)
    engine = fast(files.Transfers(shelf, Person(SENDER if role == 'sender' else RECEIVER), print))
    engine.RETRY = 2
    engine.start()
    if role == 'sender' and not engine.outgoing():
        engine.send(shelf.add(source)['id'], 'Sam')
    while True:
        items = engine.outgoing() if role == 'sender' else engine.incoming()
        if role == 'receiver':
            for item in items:
                if item['status'] == 'offered':
                    engine.accept(item['id'])
        state = [{k: v for k, v in item.items() if k in ('status', 'note', 'have', 'done', 'entry', 'name')}
                 for item in items]
        temp = Path(status_file + '.tmp')
        temp.write_text(json.dumps({'items': state, 'store': str(shelf.store)}))
        os.replace(temp, status_file)
        time.sleep(0.2)


# the test ─────────────────────────────────────────────────────────────────

def can_run():
    return (os.environ.get('SPLITSYNC_NAT_TEST') == '1' and hasattr(os, 'geteuid') and os.geteuid() == 0
            and shutil.which('ip') and shutil.which('iptables'))


@unittest.skipUnless(can_run(), 'needs root, iproute2, iptables and SPLITSYNC_NAT_TEST=1')
class NatTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.mkdtemp()
        self.procs = {}
        self.data = os.urandom(24 * 1024 * 1024 + 4321)
        self.source = Path(self.temp, 'map pack.zip')
        self.source.write_bytes(self.data)
        self.mail_bytes = Path(self.temp, 'mailbox-bytes')

    def tearDown(self):
        for proc in self.procs.values():
            proc.kill()
            proc.wait()
        teardown()
        shutil.rmtree(self.temp, ignore_errors=True)

    def start(self, name, namespace, *args):
        env = {k: v for k, v in os.environ.items() if 'proxy' not in k.lower()}
        env['PYTHONPATH'] = str(HERE)
        with open(Path(self.temp, name + '.log'), 'a') as log:
            self.procs[name] = subprocess.Popen(['ip', 'netns', 'exec', namespace, sys.executable,
                                                 str(HERE/'test_nat.py'), *args],
                                                env=env, stdout=log, stderr=subprocess.STDOUT)

    def peer(self, role):
        side = 'a' if role == 'sender' else 'b'
        self.start(role, f'ss-p{side}', role, str(Path(self.temp, role)), str(self.source),
                   str(Path(self.temp, role + '.json')))

    def kill(self, role):
        proc = self.procs.pop(role)
        proc.kill()
        proc.wait()

    def state(self, role):
        try:
            return json.loads(Path(self.temp, role + '.json').read_text())
        except (OSError, ValueError):
            return {'items': []}

    def item(self, role):
        items = self.state(role)['items']
        return items[0] if items else {}

    def wait(self, condition, timeout, what):
        end = time.time() + timeout
        while time.time() < end:
            if condition():
                return
            time.sleep(0.25)
        logs = {name: Path(self.temp, name + '.log').read_text()[-1500:] for name in ('sender', 'receiver')
                if Path(self.temp, name + '.log').exists()}
        self.fail(f'timed out waiting for {what}; sender {self.item("sender")} receiver '
                  f'{ {k: v for k, v in self.item("receiver").items() if k != "have"} } logs {logs}')

    def pieces(self):
        return len(self.item('receiver').get('have', []))

    def check_file(self):
        received = self.item('receiver')
        store = Path(self.state('receiver')['store'])
        got = store/received['entry']/'map pack.zip'
        self.assertEqual(hashlib.sha256(got.read_bytes()).digest(), hashlib.sha256(self.data).digest())
        self.wait(lambda: self.item('sender').get('status') == 'done', 30, 'the sender to see it finish')
        # The mailbox carried only small messages, never the file.
        self.assertLess(int(self.mail_bytes.read_text()), 100 * 1024)

    def test_through_two_routers_with_interruptions(self):
        build()
        self.start('internet', 'ss-wan', 'internet', str(self.mail_bytes))
        time.sleep(1)
        self.peer('sender')
        self.peer('receiver')
        started = time.time()
        self.wait(lambda: self.pieces() >= 2, 90, 'the first pieces')
        print(f'\n  connected through both routers after {time.time() - started:.1f}s; '
              f"note: {self.item('receiver').get('note')}")

        cable('b', False)                                    # receiver's Wi-Fi drops
        time.sleep(8)
        before = self.pieces()
        cable('b', True)
        self.wait(lambda: self.pieces() > before + 1, 120, 'progress after the network came back')
        print(f'  resumed after the receiver lost its network at {before} pieces')

        self.kill('receiver')                                # receiver closes the launcher
        before = self.pieces()
        time.sleep(2)
        self.peer('receiver')
        self.wait(lambda: self.pieces() > before + 1, 120, 'progress after the receiver reopened')
        print(f'  resumed after the receiver reopened at {before} pieces')

        self.kill('sender')                                  # sender closes the launcher
        before = self.pieces()
        time.sleep(5)
        self.peer('sender')
        self.wait(lambda: self.item('receiver').get('status') == 'done', 240, 'the finished file')
        print(f'  finished after the sender reopened (sender had closed at {before} pieces); '
              f'total {time.time() - started:.1f}s')
        self.check_file()

    def test_symmetric_nat_reports_it_cannot_connect(self):
        build(symmetric=True)
        self.start('internet', 'ss-wan', 'internet', str(self.mail_bytes))
        time.sleep(1)
        self.peer('sender')
        self.peer('receiver')
        self.wait(lambda: "Can't connect directly" in self.item('receiver').get('note', ''), 300, 'the clear failure')
        self.assertEqual(self.item('receiver').get('status'), 'accepted')    # keeps retrying, nothing lost
        print(f"\n  symmetric NAT on both sides: {self.item('receiver')['note']}")


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'internet':
        serve_internet(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] in ('sender', 'receiver'):
        run_peer(*sys.argv[1:5])
    else:
        unittest.main()
