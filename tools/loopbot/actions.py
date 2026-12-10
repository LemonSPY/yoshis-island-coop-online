"""The server action plan: what Claude may ask the bot to do on Discord, and nothing else."""
import json
import re

MENUS = ('role_selector', 'feedback_button', 'info')
MAX_ACTIONS = 15

SCHEMA = """Reply with one fenced block and nothing else:
```server-actions
{"summary": "one sentence", "actions": [ ... ]}
```
Allowed actions (no others exist; nothing can be deleted or renamed):
- {"type":"create_category","name":"...","private":false}
- {"type":"create_channel","name":"...","category":"existing or new category name","topic":"...","private":false}
- {"type":"create_role","name":"...","self_assign":false}          (roles never get permissions)
- {"type":"post_menu","channel":"name","menu":"role_selector","title":"...","body":"...","roles":["Role name"]}
- {"type":"post_menu","channel":"name","menu":"feedback_button","title":"...","body":"..."}
- {"type":"post_menu","channel":"name","menu":"info","title":"...","body":"..."}
- {"type":"update_bot_feature","instruction":"what to change in the bot's Python code"}   (only if no action above can do it)
- {"type":"update_roadmap","phase":2,"add_tasks":["..."]}
"private" means only the owner and the bot can see it. A role_selector lists every role members may choose;
posting it again to the same channel replaces the old menu. If nothing should change, use "actions": []."""


def planner_prompt(layout, request):
    return ('You plan changes to the Discord server of SplitSync, a co-op game launcher.\n'
            f'Current layout (JSON):\n{json.dumps(layout, ensure_ascii=False)}\n\n'
            f'The server owner asks:\n{request}\n\n{SCHEMA}')


def channel_name(value):
    return re.sub(r'[^\w\-]', '', re.sub(r'\s+', '-', str(value).strip().lstrip('#').lower()))[:90]


def _text(action, key, limit, required=True):
    value = str(action.get(key) or '').strip()[:limit]
    if required and not value:
        raise ValueError(f'{action.get("type")}: "{key}" is missing')
    return value


def validate(action):
    """A cleaned copy holding only the known fields, or ValueError."""
    if not isinstance(action, dict):
        raise ValueError('An action is not an object')
    kind = action.get('type')
    if kind == 'create_category':
        return {'type': kind, 'name': _text(action, 'name', 90), 'private': bool(action.get('private'))}
    if kind == 'create_channel':
        name = channel_name(_text(action, 'name', 90))
        if not name:
            raise ValueError('create_channel: unusable name')
        return {'type': kind, 'name': name, 'category': _text(action, 'category', 90, False),
                'topic': _text(action, 'topic', 500, False), 'private': bool(action.get('private'))}
    if kind == 'create_role':
        name = _text(action, 'name', 90)
        if name.lstrip('@').lower() in ('everyone', 'here'):
            raise ValueError('create_role: reserved name')
        return {'type': kind, 'name': name, 'self_assign': bool(action.get('self_assign'))}
    if kind == 'post_menu':
        menu = action.get('menu')
        if menu not in MENUS:
            raise ValueError(f'post_menu: unknown menu "{menu}"')
        roles = [str(r).strip()[:90] for r in (action.get('roles') or []) if str(r).strip()][:25]
        return {'type': kind, 'menu': menu, 'channel': channel_name(_text(action, 'channel', 90)),
                'title': _text(action, 'title', 250), 'body': _text(action, 'body', 3500, False), 'roles': roles}
    if kind == 'update_bot_feature':
        return {'type': kind, 'instruction': _text(action, 'instruction', 2000)}
    if kind == 'update_roadmap':
        tasks = [str(t) for t in (action.get('add_tasks') or []) if str(t).strip()][:10]
        if not tasks:
            raise ValueError('update_roadmap: no tasks')
        return {'type': kind, 'phase': int(action.get('phase') or 0), 'add_tasks': tasks}
    raise ValueError(f'Unknown action "{kind}"')


def extract_plan(text):
    """(summary, actions, errors) from Claude's reply, or None when it holds no plan."""
    match = re.search(r'```server-actions\s*\n(.*?)\n\s*```', text, re.S)
    if not match:
        return None
    try:
        data = json.loads(match[1])
        raw = data['actions']
        assert isinstance(raw, list)
    except (ValueError, KeyError, TypeError, AssertionError):
        return '', [], ['The plan was not readable JSON.']
    actions, errors = [], []
    for item in raw[:MAX_ACTIONS]:
        try:
            actions.append(validate(item))
        except (ValueError, TypeError) as error:
            errors.append(str(error))
    return str(data.get('summary') or '')[:500], actions, errors


def strip_plan(text):
    return re.sub(r'```server-actions\s*\n.*?\n\s*```', '', text, flags=re.S).strip()
