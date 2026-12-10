"""Releasing from Discord: version bump, release notes, tag, wait for the installers, then publish.

The order matters. Installed launchers read compatibility.json from main, so the tag is pushed first
and main only after the installers exist.
"""
import datetime
import json
from pathlib import Path
import re
import subprocess
import time

from . import engine

FILES = ('sidekick/source/library.py', 'sidekick/compatibility.json', 'CHANGELOG.md')
VOICE = ('Write like the owner types: casual, warm, short sentences, some lowercase, words like "yk", "kinda", '
         '"honestly". A thank-you to the people playing. No corporate phrases, no hype words, no emoji walls.')


class ReleaseError(RuntimeError):
    pass


def git(repo, *args):
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, encoding='utf-8',
                            errors='replace')
    if result.returncode:
        raise ReleaseError(f'git {args[0]} failed: {result.stderr.strip()[-400:]}')
    return result.stdout.strip()


def current_version(repo=engine.REPO):
    text = (Path(repo)/FILES[0]).read_text(encoding='utf-8')
    return re.search(r"APP_VERSION = '([^']+)'", text)[1]


def next_version(version):
    match = re.fullmatch(r'(\d+\.\d+\.\d+-preview\.)(\d+)', version)
    if match:
        return f'{match[1]}{int(match[2]) + 1}'
    major, minor, patch = version.split('.')
    return f'{major}.{minor}.{int(patch) + 1}'


def changes(repo=engine.REPO):
    """(commit subjects since the last release tag, whether game code or the save format moved)."""
    tag = 'sidekick-v' + current_version(repo)
    subjects = git(repo, 'log', '--format=%s', f'{tag}..HEAD').splitlines()
    names = git(repo, 'diff', '--name-only', f'{tag}..HEAD').splitlines()
    diff = git(repo, 'diff', f'{tag}..HEAD', '--', FILES[0])
    risky = any(n.startswith('native/') for n in names) or bool(re.search(r'^[+-]STATE_ABI', diff, re.M))
    return subjects, risky


def draft_prompt(subjects, version, winners, samples):
    return (f'SplitSync {version} is about to be released. SplitSync is a free launcher for playing games with '
            'friends. Using only these finished changes (do not invent features, and do not claim anything is '
            'stable or tested):\n' + '\n'.join(f'- {s}' for s in subjects[:80])
            + (f"\nPlayers voted for: {', '.join(winners)}. Mention it only if a change above delivers it." if winners else '')
            + f'\n\nReply with JSON only: {{"summary": "player-facing notes, under 500 characters", '
              f'"message": "a note to players from the owner, under 700 characters"}}\n{VOICE}'
            + (('\nHow the owner has typed lately:\n' + '\n'.join(samples[-6:])) if samples else ''))


def parse_json(text):
    match = re.search(r'\{.*\}', text, re.S)
    try:
        value = json.loads(match[0])
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _rewrite(path, change):
    raw = path.read_bytes().decode('utf-8')
    crlf = '\r\n' in raw
    text = change(raw.replace('\r\n', '\n'))
    path.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))


def apply(version, summary, message, repo=engine.REPO, today=None):
    """Write the release into the three files that must agree."""
    repo = Path(repo)
    today = (today or datetime.date.today()).isoformat()
    summary = ' '.join(summary.split())[:600]
    old = current_version(repo)

    def library(text):
        return text.replace(f"APP_VERSION = '{old}'", f"APP_VERSION = '{version}'", 1)

    def compatibility(text):
        data = json.loads(text)
        launcher = data['launcher']
        releases = launcher['releases']
        if any(r['version'] == version for r in releases):
            raise ReleaseError(f'{version} is already listed')
        compatible = list(releases[0]['compatible_with']) + [version]
        releases.insert(0, {'version': version, 'date': today, 'required': False, 'compatible_with': compatible,
                            'summary': summary, 'message': message.strip()[:900]})
        launcher['latest'] = version
        return json.dumps(data, indent=2, ensure_ascii=False) + '\n'

    def changelog(text):
        first = json.loads((repo/FILES[1]).read_text(encoding='utf-8'))['launcher']['releases'][0]['compatible_with'][0]
        row = f"| {version} | {today} | no | {first} – {version} | {summary.replace('|', '/')} |\n"
        marker = '|---|---|---|---|---|\n'
        if marker not in text:
            raise ReleaseError('CHANGELOG.md has no release table')
        return text.replace(marker, marker + row, 1)

    _rewrite(repo/FILES[0], library)
    _rewrite(repo/FILES[1], compatibility)
    _rewrite(repo/FILES[2], changelog)


def commit_and_tag(version, summary, message, repo=engine.REPO):
    """Step one, local plus the tag push. main on GitHub is not touched."""
    tag = 'sidekick-v' + version
    if git(repo, 'status', '--porcelain', '--', *FILES):
        raise ReleaseError('The release files have uncommitted changes')
    if git(repo, 'tag', '-l', tag):
        raise ReleaseError(f'Tag {tag} already exists')
    git(repo, 'fetch', '-q', 'origin')
    if git(repo, 'rev-list', '--count', 'HEAD..origin/main') != '0':
        raise ReleaseError('GitHub has commits this PC does not; pull first')
    try:
        apply(version, summary, message, repo)
        git(repo, 'add', '--', *FILES)
        git(repo, 'commit', '-q', '-m', f'Release {version}')
    except Exception:
        git(repo, 'checkout', 'HEAD', '--', *FILES)
        raise
    try:
        git(repo, 'tag', tag)
        git(repo, 'push', '-q', 'origin', tag)
    except ReleaseError:
        undo(version, repo)
        raise
    return git(repo, 'rev-parse', 'HEAD')


def wait_for_build(version, timeout=40 * 60):
    """True once the Release workflow for the tag succeeded and the release exists."""
    tag = 'sidekick-v' + version

    def gh(*args):
        return subprocess.run(['gh', *args], cwd=engine.REPO, capture_output=True, text=True, encoding='utf-8',
                              errors='replace')
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        run = gh('run', 'list', '--workflow', 'release.yml', '--branch', tag, '--limit', '1',
                 '--json', 'status,conclusion')
        rows = json.loads(run.stdout or '[]') if run.returncode == 0 else []
        if rows and rows[0]['status'] == 'completed':
            return rows[0]['conclusion'] == 'success' and gh('release', 'view', tag).returncode == 0
        time.sleep(30)
    return False


def publish_main(repo=engine.REPO):
    """Step two, after the installers exist: players' launchers can now see the release."""
    git(repo, 'push', '-q', 'origin', 'main')


def undo(version, repo=engine.REPO, commit=None):
    """A release that did not build: remove the unpublished tag and revert the version commit."""
    tag = 'sidekick-v' + version
    for args in (('push', '-q', 'origin', f':refs/tags/{tag}'), ('tag', '-d', tag)):
        try:
            git(repo, *args)
        except ReleaseError:
            pass
    commit = commit or git(repo, 'rev-parse', 'HEAD')
    if git(repo, 'log', '-1', '--format=%s', commit) == f'Release {version}':
        git(repo, 'revert', '--no-edit', commit)


def web_issue(version, summary):
    """AGENTS.md: every release tells the web agent what changed. Failing here never fails a release."""
    result = subprocess.run(
        ['gh', 'issue', 'create', '--label', 'for-web', '--title', f'Patch notes for {version}', '--body',
         f'{summary}\n\nRelease: https://github.com/LemonSPY/yoshis-island-coop-online/releases/tag/sidekick-v{version}\n\n'
         'Please update download text, patch notes and any screenshots that changed.'],
        cwd=engine.REPO, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return result.returncode == 0
