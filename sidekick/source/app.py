"""Entry point for the packaged Sidekick app. Opens the graphical launcher;
pass --terminal for the text interface."""
import sys

if __name__ == '__main__':
    if '--terminal' in sys.argv:
        sys.argv.remove('--terminal')
        from main import main
    else:
        from gui import main
    raise SystemExit(main())
