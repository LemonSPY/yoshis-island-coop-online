"""Local keyboard preferences, independent of installed game versions."""
import string

ACTIONS = [
    ('up', 'Look up'), ('down', 'Duck / swallow'),
    ('left', 'Move left'), ('right', 'Move right'),
    ('b', 'Jump / flutter'), ('y', 'Tongue / spit'),
    ('a', 'Aim / throw egg'), ('x', 'Lock aim'),
    ('l', 'Recover to teammate'), ('r', 'Look around'),
    ('select', 'Items'), ('start', 'Pause / confirm'),
]
DEFAULTS = dict(up='W', down='S', left='A', right='D', b='Space',
                y='Left Shift', a='E', x='Left Ctrl', l='Q', r='R',
                select='Tab', start='Return')
SPECIAL = {
    'space': 'Space', 'Return': 'Return', 'Tab': 'Tab',
    'Shift_L': 'Left Shift', 'Shift_R': 'Right Shift',
    'Control_L': 'Left Ctrl', 'Control_R': 'Right Ctrl',
    'Up': 'Up', 'Down': 'Down', 'Left': 'Left', 'Right': 'Right',
    'BackSpace': 'Backspace', 'Delete': 'Delete', 'Insert': 'Insert',
    'Home': 'Home', 'End': 'End', 'Prior': 'PageUp', 'Next': 'PageDown',
    'minus': '-', 'equal': '=', 'bracketleft': '[', 'bracketright': ']',
    'backslash': '\\', 'semicolon': ';', 'apostrophe': "'",
    'comma': ',', 'period': '.', 'slash': '/', 'grave': '`',
    'KP_Enter': 'Keypad Enter', 'KP_Add': 'Keypad +',
    'KP_Subtract': 'Keypad -', 'KP_Multiply': 'Keypad *',
    'KP_Divide': 'Keypad /', 'KP_Decimal': 'Keypad .',
}
SPECIAL.update({f'KP_{i}': f'Keypad {i}' for i in range(10)})
SPECIAL.update({f'F{i}': f'F{i}' for i in range(1, 13)})
ALLOWED = set(SPECIAL.values()) | set(string.ascii_uppercase + string.digits)

def key_name(keysym):
    if len(keysym) == 1 and keysym in string.ascii_letters + string.digits:
        return keysym.upper()
    return SPECIAL.get(keysym)

def validate(bindings):
    if not isinstance(bindings, dict) or set(bindings) != set(DEFAULTS):
        raise ValueError('Choose a key for every action.')
    seen = {}
    for action, label in ACTIONS:
        key = bindings[action]
        if not isinstance(key, str) or key not in ALLOWED:
            raise ValueError(f'Unsupported key for {label}.')
        if key in seen:
            raise ValueError(f'{key} is assigned to both {seen[key]} and {label}.')
        seen[key] = label
    return dict(bindings)

def ini_text(bindings):
    validate(bindings)
    return '[player1]\n' + ''.join(f'{action}={bindings[action]}\n' for action, _ in ACTIONS)
