"""Text for the live dashboard, the game testing board and the community poll. No Discord here."""
import json
from pathlib import Path
import re
import statistics

from . import engine, roadmap

PROGRESS = engine.REPO/'tools'/'game_progress.json'
OPTION_LIMIT = 55          # Discord's limit for a poll answer


def span(seconds):
    minutes = max(0, round(seconds / 60))
    return f'{minutes // 60} h {minutes % 60} min' if minutes >= 60 else f'{minutes} min'


def typical(durations):
    """Median length of recent turns, in seconds, or None before the first one."""
    return statistics.median(durations[-10:]) if durations else None


def dashboard(text, mode, task, started, last, workers, busy, durations, now):
    """[(field, value)] for the pinned message. `started` and `now` are epoch seconds."""
    data = roadmap.metrics(text)
    usual = typical(durations)
    working = mode == 'working' and started
    elapsed = now - started if working else 0
    if not working:
        task_eta = '—'
    elif not usual:
        task_eta = 'learning (first task)'
    elif elapsed > usual:
        task_eta = f'longer than usual ({span(usual)})'
    else:
        task_eta = f'~{span(usual - elapsed)}'
    left = len(roadmap.unblocked([data['current']])) if data['current'] else 0
    release_eta = '—' if not left else ('learning' if not usual else
                                        f'~{span(max(usual * left - elapsed, 0))} of loop time ({left} tasks)')
    agents = (1 if busy else 0) + workers
    return [('Current task', task[:900] if working else '—'),
            ('Running for', f'{span(elapsed)} (started <t:{int(started)}:R>)' if working else '—'),
            ('Agents running', f'{agents}' + (f' (Claude + {workers} Codex)' if workers and busy else '')),
            ('Task done in', task_eta),
            ('Next release in', release_eta),
            ('Last completed', last[:900] or '—'),
            ('Progress', f"{roadmap.bar(data['done'], data['total'])} {data['done']}/{data['total']}")]


def codex_workers(repo=engine.REPO):
    """Worktrees under .claude/worktrees that a Codex worker is using (named wt/<task>)."""
    try:
        listing = engine.git('worktree', 'list', '--porcelain')
    except Exception:
        return 0
    return len(re.findall(r'^branch refs/heads/wt/', listing, re.M))


def load_progress(path=PROGRESS):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def game_fields(data):
    fields = []
    for game in data['games']:
        verified, runs, total = len(game['verified']), len(game['runs']), game['total']
        lines = [f"{roadmap.bar(verified, total)} {verified}/{total} {game['unit']} verified "
                 f"({round(100 * verified / total) if total else 0}%)",
                 f"Running but unproven: {runs}"]
        lines += [f"⚠️ {i[:150]}" for i in game['issues'][-5:]]
        fields.append((game['title'], '\n'.join(lines)[:1024]))
    return fields


def mark(data, game_id, levels, verified=True):
    """Record owner playtest results. Level ids are short tokens such as 1-4."""
    game = next((g for g in data['games'] if g['id'] == game_id), None)
    if not game:
        raise ValueError('Unknown game. Use: ' + ', '.join(g['id'] for g in data['games']))
    names = [n for n in levels if re.fullmatch(r'[\w\-]{1,12}', n)]
    if not names:
        raise ValueError('Name the levels, for example: !played yoshi 1-1 1-2')
    target, other = ('verified', 'runs') if verified else ('runs', 'verified')
    game[target] = sorted(set(game[target]) | set(names))[:game['total']]
    game[other] = [n for n in game[other] if n not in names]
    return game


def add_issue(data, game_id, text):
    game = next((g for g in data['games'] if g['id'] == game_id), None)
    if not game or not text.strip():
        raise ValueError('Use: !issue yoshi what went wrong')
    game['issues'] = (game['issues'] + [roadmap.one_line(text, 150)])[-20:]
    return game


def poll_prompt(vision, current, upcoming, ideas):
    return ('You help the owner of SplitSync ask players what to build next. The product vision:\n'
            f'{vision[:6000]}\n\nBeing released now: {current}\n'
            'Planned afterwards:\n' + '\n'.join(f'- {t}' for t in upcoming[:30])
            + '\nIdeas players sent that the owner already approved:\n' + '\n'.join(f'- {t}' for t in ideas[:20])
            + '\n\nReply with JSON only: {"debrief": "what is shipping and where we are going, under 900 characters, '
              'casual", "question": "under 250 characters", "options": ["2 to 5 features, each under 55 characters, '
              'each fitting the vision and not already done"]}')


def clean_poll(value):
    """A usable poll from Claude's reply, or None."""
    if not isinstance(value, dict):
        return None
    options = []
    for option in value.get('options') or []:
        option = roadmap.clean_task(option, OPTION_LIMIT)
        if option and option not in options:
            options.append(option)
    question = roadmap.one_line(value.get('question') or '', 300)
    if len(options) < 2 or not question:
        return None
    return {'debrief': str(value.get('debrief') or '').strip()[:1500], 'question': question, 'options': options[:5]}


def winners(counts, slots=2):
    """The most voted options, at most `slots`, ignoring ones nobody picked."""
    return [text for text, votes in sorted(counts, key=lambda c: -c[1]) if votes > 0][:slots]
