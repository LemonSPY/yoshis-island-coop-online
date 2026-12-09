"""Generate an online-only Mario config without changing the user's copy."""
import configparser
import io
import re


def online_config(source, device):
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.optionxform = str
    config.read_string(source)
    config.remove_section('Controller')  # This Mario build uses GamepadMap.
    if not config.has_section('GamepadMap'):
        config.add_section('GamepadMap')
    keyboard = device == 'Keyboard'
    seat = 1 if keyboard else 0
    config['GamepadMap'].update(
        KeyboardPlayers=str(2 if keyboard else 0),
        EnableGamepad1='false' if keyboard else 'true',
        EnableGamepad2='false',
    )
    out = io.StringIO()
    config.write(out)
    return out.getvalue(), seat


def supports_online(binary):
    return b'SMW_NET_AUTO_ROLE' in binary and re.search(
        rb'smw-(?:native-netplay-1/|coop-netplay-1)', binary
    ) is not None
