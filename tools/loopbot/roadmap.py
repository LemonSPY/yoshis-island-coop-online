"""ROADMAP.md: parse the checklist, keep the "Projection & Metrics" block, add tasks.

    python tools/loopbot/roadmap.py update     # stamp newly finished items and recalculate
    python tools/loopbot/roadmap.py next       # print the highest-priority unblocked task
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
import re
import sys

ROADMAP = Path(__file__).resolve().parents[2]/'ROADMAP.md'
STATES = ('RUNNING', 'PAUSED', 'BLOCKED', 'COMPLETE')
WINDOW = 10                      # completions used for the rolling velocity
MAX_GAP = timedelta(hours=1)     # longer gaps are idle time (paused, asleep), not work
STAMP = '%Y-%m-%dT%H:%M'

TASK = re.compile(r'^- \[( |x|X)\] (.*?)(?:\s+✓(\S+))?\s*$')
PHASE = re.compile(r'^## Phase (\d+): (.+?)\s*$')
BLOCKED = re.compile(r'\(blocked:\s*([^)]*)\)', re.I)


@dataclass
class Task:
    text: str
    done: bool
    stamp: str | None
    line: int

    @property
    def blocked(self):
        return bool(BLOCKED.search(self.text)) and not self.done


@dataclass
class Phase:
    number: int
    name: str
    tasks: list = field(default_factory=list)

    @property
    def done(self):
        return sum(t.done for t in self.tasks)


def parse(text):
    """(phases, waiting): the phase checklists and the owner's "Waiting on you" items."""
    phases, waiting, current = [], [], None
    for number, line in enumerate(text.splitlines()):
        if line.startswith('## '):
            match = PHASE.match(line)
            if match:
                current = Phase(int(match[1]), match[2])
                phases.append(current)
            else:
                current = waiting if line.startswith('## Waiting on you') else None
            continue
        match = TASK.match(line)
        if match and current is not None:
            task = Task(match[2], match[1] != ' ', match[3], number)
            (current if isinstance(current, list) else current.tasks).append(task)
    return phases, waiting


def unblocked(phases):
    return [t for p in phases for t in p.tasks if not t.done and not t.blocked]


def active_phase(phases):
    """The first phase that still has something buildable, else the first unfinished one."""
    for phase in phases:
        if unblocked([phase]):
            return phase
    return next((p for p in phases if any(not t.done for t in p.tasks)), phases[-1] if phases else None)


def velocity(phases):
    """Tasks per working hour over the last WINDOW completions, or None until there are three."""
    times = []
    for phase in phases:
        for task in phase.tasks:
            try:
                times.append(datetime.strptime(task.stamp or '', STAMP))
            except ValueError:
                pass
    times = sorted(times)[-WINDOW:]
    if len(times) < 3:
        return None
    worked = sum((min(b - a, MAX_GAP) for a, b in zip(times, times[1:])), timedelta())
    hours = max(worked.total_seconds() / 3600, 0.05)
    return (len(times) - 1) / hours


def eta(remaining, rate):
    if not remaining:
        return 'done'
    if not rate:
        return 'n/a (needs 3 finished tasks)'
    hours = remaining / rate
    if hours < 1:
        return f'~{max(1, round(hours * 60))} min of loop time'
    return f'~{hours:.1f} h of loop time'


def metrics(text):
    phases, waiting = parse(text)
    tasks = [t for p in phases for t in p.tasks]
    current = active_phase(phases)
    rate = velocity(phases)
    blocked = sum(t.blocked for t in tasks)
    phase_left = len(unblocked([current])) if current else 0
    total_left = len(unblocked(phases))
    note = f' (+{blocked} blocked)' if blocked else ''
    return {
        'phases': phases, 'waiting': waiting, 'current': current, 'rate': rate,
        'done': sum(t.done for t in tasks), 'total': len(tasks), 'blocked': blocked,
        'velocity': f'{rate:.1f} tasks/hour' if rate else 'n/a',
        'phase_eta': eta(phase_left, rate), 'release_eta': eta(total_left, rate) + note,
    }


def header_value(text, key):
    match = re.search(rf'^{re.escape(key)}:[ \t]*(.*?)[ \t]*$', text, re.M)
    return match[1] if match else ''


def set_header(text, key, value):
    line = f'{key}: {value}'.rstrip()
    new, count = re.subn(rf'^{re.escape(key)}:.*$', lambda m: line, text, count=1, flags=re.M)
    if not count:
        raise ValueError(f'ROADMAP.md has no "{key}:" line')
    return new


def get_state(text):
    state = header_value(text, 'STATE').upper()
    return state if state in STATES else 'PAUSED'


def with_state(text, state, reason=''):
    if state not in STATES:
        raise ValueError('Unknown state ' + state)
    text = set_header(text, 'STATE', state)
    return set_header(text, 'BLOCKER_REASON', one_line(reason) if state == 'BLOCKED' else '')


def recalculate(text, now=None):
    now = now or datetime.now()
    lines = text.split('\n')
    phases, _ = parse(text)
    for phase in phases:
        for task in phase.tasks:
            if task.done and not task.stamp:
                lines[task.line] = f'{lines[task.line].rstrip()} ✓{now.strftime(STAMP)}'
    text = '\n'.join(lines)
    data = metrics(text)
    current = data['current']
    for key, value in (('Active phase', f'{current.number}. {current.name}' if current else 'none'),
                       ('Tasks', f"{data['done']} / {data['total']} done"),
                       ('Velocity', data['velocity']), ('Phase ETA', data['phase_eta']),
                       ('Release ETA', data['release_eta']), ('Updated', now.strftime('%Y-%m-%d %H:%M'))):
        text = set_header(text, key, value)
    if data['total'] and data['done'] == data['total']:
        text = with_state(text, 'COMPLETE')
    return text


def one_line(value, limit=200):
    return re.sub(r'\s+', ' ', str(value)).strip()[:limit]


def clean_task(value, limit=200):
    """A task line from outside text: one line, no markdown that could change the file's structure."""
    value = re.sub(r'[`✓#\[\]<>@]', '', one_line(value, 1000))
    value = re.sub(r'\((?=\s*(blocked|community)\b)', '[', value, flags=re.I)
    return value[:limit].strip(' -*')


def add_task(text, phase_number, task, community=False):
    """Append a task to a phase (at the end, so outside ideas never jump the queue)."""
    task = clean_task(task)
    if not task:
        raise ValueError('The task is empty')
    phases, _ = parse(text)
    phase = next((p for p in phases if p.number == int(phase_number)), None)
    if not phase:
        raise ValueError(f'No phase {phase_number}')
    lines = text.split('\n')
    if phase.tasks:
        at = phase.tasks[-1].line + 1
    else:
        at = next(i for i, l in enumerate(lines) if l.startswith(f'## Phase {phase.number}:')) + 1
    lines.insert(at, f'- [ ] {task}' + (' (community)' if community else ''))
    return '\n'.join(lines)


def read(path=ROADMAP):
    return Path(path).read_text(encoding='utf-8')


def write(text, path=ROADMAP):
    temp = Path(str(path) + '.tmp')
    temp.write_text(text, encoding='utf-8', newline='\n')
    temp.replace(path)


def main(argv):
    command = argv[0] if argv else 'update'
    if command == 'update':
        write(recalculate(read()))
        print(' | '.join(f'{k}: {header_value(read(), k)}' for k in ('STATE', 'Tasks', 'Velocity', 'Phase ETA')))
    elif command == 'next':
        items = unblocked(parse(read())[0])
        print(items[0].text if items else 'No unblocked tasks.')
    else:
        print(__doc__)
        return 2
    return 0



def bar(done, total, width=12):
    filled = round(width * done / total) if total else 0
    return '█' * filled + '░' * (width - filled)


def projection(text, budget=5200):
    """(summary, [(field name, field value)]) sized for one Discord embed (6000 characters, 1024 a field)."""
    data = metrics(text)
    state = get_state(text)
    summary = [f"**STATE: {state}**"]
    if state == 'BLOCKED':
        summary.append('Blocker: ' + header_value(text, 'BLOCKER_REASON')[:300])
    current = data['current']
    summary += [f"Active phase: {current.number}. {current.name}" if current else 'No phases',
                f"{bar(data['done'], data['total'])} {data['done']}/{data['total']} tasks",
                f"Velocity: {data['velocity']}", f"Phase ETA: {data['phase_eta']}",
                f"Release ETA: {data['release_eta']}"]
    sections = [(f'{p.number}. {p.name} ({p.done}/{len(p.tasks)})', p.tasks) for p in data['phases']]
    waiting = [t for t in data['waiting'] if not t.done]
    if waiting:
        sections.append((f'Waiting on you ({len(waiting)})', waiting))
    each = min(1024, budget // max(1, len(sections)))
    fields = []
    for name, tasks in sections:
        if all(t.done for t in tasks):
            fields.append((name, '✅ all done'))
            continue
        # Finished items collapse to a count so open ones stay visible.
        finished = sum(t.done for t in tasks)
        lines = [f'✅ {finished} done'] if finished else []
        todo = [t for t in tasks if not t.done]
        for index, task in enumerate(todo):
            label = BLOCKED.sub('', task.text).strip()
            label = label if len(label) <= 70 else label[:69] + '…'
            line = f"{'⛔' if task.blocked else '⬜'} {label}"
            if len('\n'.join(lines + [line])) > each - 20:
                lines.append(f'… +{len(todo) - index} more')
                break
            lines.append(line)
        fields.append((name, '\n'.join(lines)))
    return '\n'.join(summary), fields


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
