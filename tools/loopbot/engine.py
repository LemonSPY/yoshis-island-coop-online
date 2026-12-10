"""Running `claude -p` and git for the loop. No Discord here, so it can be tested on its own."""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
LOG = REPO/'tools'/'loop.log'
PREVIEW = REPO/'tools'/'latest_preview.png'

LOOP_PROMPT = (
    'Read ROADMAP.md and CLAUDE.md. Execute the highest-priority unblocked task (using parallel Codex '
    'worktrees where optimal), verify build/tests, capture a screenshot to tools/latest_preview.png if UI '
    'changed, update ROADMAP.md checkboxes and projection velocity/ETA, and git commit. Set STATE: BLOCKED '
    'with BLOCKER_REASON if human input is strictly required.')

# Never handed to an agent: the bot's secrets, and variables a parent Claude session would leave behind.
STRIP_ENV = re.compile(r'^(DISCORD_|CLAUDECODE$|CLAUDE_CODE_(SESSION|CHILD|HOST|ENTRYPOINT|MESSAGING))')

LIMIT = re.compile(r'usage limit|rate[ _-]?limit|hit your (?:\w+ )?limit|too many requests|\b429\b|quota exceeded', re.I)
AUTH = re.compile(r'failed to authenticate|oauth (?:session|token)[^.\n]*expired|please run /login|not logged in', re.I)
DEFAULT_WAIT = timedelta(minutes=30)


def log(text):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.is_file() and LOG.stat().st_size > 2_000_000:
        LOG.replace(LOG.with_suffix('.log.1'))
    with open(LOG, 'a', encoding='utf-8') as handle:
        handle.write(f'{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n')


def reset_time(text, now=None):
    """When a rate-limit message says to come back; half an hour from now if it doesn't say."""
    now = now or datetime.now()
    match = re.search(r'\|\s*(\d{10})\b', text)
    if match:
        return datetime.fromtimestamp(int(match[1]))
    match = re.search(r'(?:in|after)\s+((?:\d+\s*(?:days?|hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b[\s,]*(?:and\s+)?)+)',
                      text, re.I)
    if match:
        seconds = sum(int(n) * {'d': 86400, 'h': 3600, 'm': 60, 's': 1}[unit[0].lower()]
                      for n, unit in re.findall(r'(\d+)\s*([a-z]+)', match[1], re.I) if unit[0].lower() in 'dhms')
        if seconds:
            return now + timedelta(seconds=seconds)
    match = re.search(r'(?:resets?|try again)(?:\s+at)?\s+(\d{1,2})(?::(\d{2}))?\s*([ap]m)?\b', text, re.I)
    if match and (match[2] or match[3]):
        hour, minute = int(match[1]), int(match[2] or 0)
        if match[3]:
            hour = hour % 12 + (12 if match[3].lower() == 'pm' else 0)
        if hour < 24 and minute < 60:
            when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            return when if when > now else when + timedelta(days=1)
    return now + DEFAULT_WAIT


def marker(name, text):
    """A line like `BUILD_FAILED: reason` that CLAUDE.md asks the agent to print."""
    match = re.search(rf'^[\s>*`]*{name}:\s*(.+?)[`*]*\s*$', text, re.M)
    return match[1] if match else None


@dataclass
class Turn:
    ok: bool
    text: str
    kind: str = 'ok'          # ok | rate_limit | auth | killed | timeout | max_turns | error
    session: str = ''

    @property
    def reset(self):
        return reset_time(self.text)


def classify(code, stdout, stderr):
    """Turn `claude -p --output-format json` output into a result. Limit words only count on a failure,
    so a task that merely mentions "rate limit" is not mistaken for one."""
    data = {}
    for line in reversed(stdout.strip().splitlines()):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and value.get('type') == 'result':
            data = value
            break
    text = str(data.get('result') or '') or (stderr.strip() or stdout.strip())[-3000:]
    session = str(data.get('session_id') or '')
    failed = code != 0 or bool(data.get('is_error')) or not data
    if data.get('subtype') == 'error_max_turns':
        return Turn(False, text or 'Reached the turn limit.', 'max_turns', session)
    if not failed:
        return Turn(True, text, 'ok', session)
    everything = f'{text}\n{stderr}'
    if AUTH.search(everything):
        return Turn(False, text, 'auth', session)
    if LIMIT.search(everything):
        return Turn(False, everything.strip(), 'rate_limit', session)
    return Turn(False, text or f'claude exited {code}', 'error', session)


def claude_command(model, max_turns, tools=None, permission_mode=None):
    exe = shutil.which('claude')
    if not exe:
        raise FileNotFoundError('The `claude` command is not on PATH. Install Claude Code first.')
    command = [exe, '-p', '--model', model, '--max-turns', str(max_turns), '--output-format', 'json']
    if tools is not None:
        command += ['--tools', tools]
    if permission_mode == 'bypassPermissions':
        command.append('--dangerously-skip-permissions')
    elif permission_mode:
        command += ['--permission-mode', permission_mode]
    return command


def kill_tree(process):
    if process.returncode is not None:
        return
    if sys.platform == 'win32':
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


class Agent:
    """One `claude -p` at a time that may edit the repository; Kill Turn stops it and its children."""

    def __init__(self):
        self.lock = asyncio.Lock()
        self.process = None
        self.killed = False

    @property
    def busy(self):
        return self.lock.locked()

    def kill(self):
        if self.process is None:
            return False
        self.killed = True
        kill_tree(self.process)
        return True

    async def run(self, prompt, model, max_turns, permission_mode, timeout):
        async with self.lock:
            self.killed = False
            try:
                return await self._run(claude_command(model, max_turns, permission_mode=permission_mode),
                                       prompt, timeout, track=True)
            finally:
                self.process = None

    async def plan(self, prompt, model):
        """A turn with no tools at all: it can only answer with text. Safe alongside the loop."""
        return await self._run(claude_command(model, 1, tools=''), prompt, 300, track=False)

    async def _run(self, command, prompt, timeout, track):
        env = {k: v for k, v in os.environ.items() if not STRIP_ENV.match(k)}
        options = {} if sys.platform == 'win32' else {'start_new_session': True}
        log(f'claude start (max-turns {command[command.index("--max-turns") + 1]}): {prompt[:200]!r}')
        process = await asyncio.create_subprocess_exec(
            *command, cwd=REPO, env=env, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, **options)
        if track:
            self.process = process
        try:
            out, err = await asyncio.wait_for(process.communicate(prompt.encode('utf-8')), timeout)
        except asyncio.TimeoutError:
            kill_tree(process)
            await process.wait()
            return Turn(False, f'No result after {timeout // 60} minutes; the turn was stopped.', 'timeout')
        except asyncio.CancelledError:
            kill_tree(process)
            raise
        out, err = out.decode('utf-8', 'replace'), err.decode('utf-8', 'replace')
        log(f'claude exit {process.returncode}: {out[-4000:]} {err[-1000:]}')
        if track and self.killed:
            return Turn(False, 'Turn killed from Discord.', 'killed')
        return classify(process.returncode, out, err)


# git and checks ───────────────────────────────────────────────────────────

def git(*args):
    return subprocess.run(['git', '-C', str(REPO), *args], capture_output=True, text=True, encoding='utf-8',
                          errors='replace', check=True).stdout.strip()


def dirty_files():
    """Uncommitted changes other than the two files the bot itself edits."""
    lines = git('status', '--porcelain').splitlines()
    return [line[2:].strip() for line in lines
            if line[2:].strip() not in ('ROADMAP.md', 'tools/game_progress.json')]


def head():
    return git('rev-parse', 'HEAD')


def branch():
    return git('rev-parse', '--abbrev-ref', 'HEAD')


def changed_since(commit):
    return git('diff', '--name-only', commit, 'HEAD').splitlines()


def run_checks(timeout=900):
    """The unit tests, run by the bot itself so a wrong "all passed" is caught. Returns (ok, tail)."""
    env = dict({k: v for k, v in os.environ.items() if not STRIP_ENV.match(k)},
               QT_QPA_PLATFORM='offscreen', PYTHONIOENCODING='utf-8')
    for folder in ('sidekick/source', 'tools'):
        try:
            result = subprocess.run([sys.executable, '-m', 'unittest', 'discover'], cwd=REPO/folder, env=env,
                                    capture_output=True, text=True, encoding='utf-8', errors='replace',
                                    timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, f'Tests in {folder} did not finish within {timeout // 60} minutes.'
        if result.returncode not in (0, 5):          # 5: no tests found
            return False, f'Tests in {folder} failed:\n{result.stderr[-1500:]}'
    return True, ''
