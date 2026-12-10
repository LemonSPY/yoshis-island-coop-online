"""Entry point for the packaged Sidekick app. Opens the graphical launcher;
pass --terminal for the text interface.

Not patchable: code patches are loaded from here (bootstrap.py), so this file
changes only with a full release."""
import sys

import bootstrap

if __name__ == '__main__':
    if '--after-pid' in sys.argv:            # restarted by itself after an update
        index = sys.argv.index('--after-pid')
        pid = sys.argv[index + 1] if index + 1 < len(sys.argv) else ''
        del sys.argv[index:index + 2]
        bootstrap.wait_for_exit(pid)
    bootstrap.install()                      # a signed code patch, if one is installed
    if '--terminal' in sys.argv:
        sys.argv.remove('--terminal')
        from main import main
    elif '--new-ui' in sys.argv:             # web UI; the flag stays in argv so a restart keeps it
        from webui import cli as main
    else:
        from gui import main
    raise SystemExit(main())
