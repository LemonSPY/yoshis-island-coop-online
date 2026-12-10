"""Sidekick's dependency-free terminal launcher."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
from queue import Empty, Queue
import shlex
import subprocess
from threading import Event, Thread
import time

from account import Account, AccountError, SIGNUP_URL
import logs
from diagnostics import run_diagnostics
from files import FileShelf, Transfers, default_export_folder, describe_size, is_program
from expansions import ExpansionError, Expansions, NeedsPackages, is_owner, pack, upload_keys
from library import GAMES, Library, newer
import mario_setup
from paths import DATA_DIR
from saves import SaveVault
from updater import fetch_policy, load_policy, take_whats_new
from session import Session
from update_core import read_json

# Testing period: check for launcher updates every 30 s (was 600). Raise again once releases settle.
POLICY_SECONDS = 30


HELP = r"""games | use yoshi/mario | mario-path "C:\path\SuperMarioWorldSNESRecomp.exe" | mario-rom "path" | mario-coop on/off | mario-check
game-path "path to the selected game's native executable"
play | sign-in | rooms | host "Room name" | join "Room name"
save | exit-game | resume | volume 0-100 | mute | unmute
rom "path" | install-build [yoshi/mario] | import "legacy folder" | device keyboard/xbox | bind action key | saves | log
favorite [yoshi/mario] | favorites | friends | friend-add "Name" "Room" ["email"] | friend-remove "Name" | friend-join "Name"
friend-email "Name" "their SplitSync email"  (needed to send them files)
files | file-add "path" | file-rename <id> "name" | file-remove <id> | file-export <id> ["folder"] | files-folder
file-send <id> "Friend or email" | transfers | file-accept <id> | file-decline <id> | file-cancel <id> | file-clear <id>
scan ["games folder"] | scan-add yoshi/mario | scan-forget "folder"  (finds your own games on this PC)
delay 2-16 | fps on/off | motion on/off (reduce motion) | auto-update on/off | live-update on/off | settings
login (opens your browser) | login-password [email] | logout | account (SplitSync account; required to play)
whats-new | send-logs [file.zip] | mods | mod-install <id> | mod-remove <id>  (downloads for the selected game)
mod-pack "file" | mod-keys  (package owner only: encrypt a mod into the package repo)
backup | backups | restore <backup id>
update | launcher-update | version | status | help | quit"""


class Terminal:
    def __init__(self, library, report=print):
        self.library = library
        logs.setup(library.root)
        self.log = logs.child('terminal')
        def logged(*parts):
            self.log.info('report: %s', ' '.join(map(str, parts)))
            report(*parts)
        self.report = logged
        self.last_phase = None
        self.game = library.settings.get('selected_game','yoshi')
        if self.game not in GAMES:
            self.game = 'yoshi'
        self.session = Session.adopt(library)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.update = None
        self.room_check = None
        self.staged = None
        self.next_check = time.monotonic() + 60
        self.restart = False
        self.last_log = self.session.folder / 'game.log' if self.session else None
        self.vault = SaveVault(library, report)
        self.manual_update = False
        self.last_update_error = None
        self.policy = load_policy(library.root)       # last known; works offline
        self.policy_check = self.pool.submit(fetch_policy, library.root)
        self.next_policy = time.monotonic() + POLICY_SECONDS
        self.account = Account(library)
        self.found_games = []                          # last `scan`, for `scan-add`
        self.account_check = self.pool.submit(self.account.verify) if self.account.signed_in else None
        self.expansions = Expansions(library, self.account)
        self.catalog_check = self.pool.submit(self.expansions.refresh, True)
        self.next_catalog = time.monotonic() + 60
        self.shelf = FileShelf(library)
        self.transfers = Transfers(self.shelf, self.account, report)
        if self.account.signed_in:
            self.transfers.start()       # resumes unfinished transfers; needs aioice
        self.install_inline = True        # the GUI turns this off and installs with progress itself
        from library import APP_VERSION
        self.log.info('launcher %s started; data %s; game %s; signed in %s; session adopted %s',
                      APP_VERSION, library.root, self.game, self.account.signed_in, bool(self.session))

    def require_account(self):
        if not self.account.signed_in:
            raise ValueError(f'Sign in to your SplitSync account first (login). No account yet? {SIGNUP_URL}')

    def idle(self):
        if self.session:
            raise ValueError('Close the running game first.')

    def install_coop_build(self, game=None, report=None):
        """Install the game's co-op build from its profile (docs/coop-lab.md b). Bridge-callable.

        Returns {'game','status','message','version'}; status is installed, up-to-date, skipped
        (custom build chosen), unavailable, needs-rom or failed. Never raises, never runs during play.
        """
        from coop_install import CoopInstaller, FAILED, result
        game = game or self.game
        report = report or self.report
        if self.session:
            outcome = result(game, FAILED, 'Close the running game before installing a co-op build.')
        else:
            outcome = CoopInstaller(self.library, expansions=self.expansions if self.account.signed_in else None).install(game, report)
        report(outcome['message'])
        return outcome

    def update_game(self):
        if os.name!='nt':
            self.report('Runtime downloads are for Windows. Use game-path to select a native Linux build.')
            return
        if self.update or self.staged or (self.session and self.session.pending):
            return
        def prepare():
            manifest = self.library.latest()
            current = self.library.current('yoshi')
            if current and not newer(manifest['version'], current.name):
                return None
            return manifest, self.library.stage(manifest, self.report)
        self.update = self.pool.submit(prepare)

    def tick(self):
        if self.account_check and self.account_check.done():
            future, self.account_check = self.account_check, None
            if not future.result():
                self.report('Your SplitSync sign-in has ended. Sign in again with: login')
        if self.policy_check and self.policy_check.done():
            future, self.policy_check = self.policy_check, None
            try:
                self.policy = future.result()
            except (OSError, ValueError):
                pass                       # offline: keep the cached policy
        if self.catalog_check and self.catalog_check.done():
            future, self.catalog_check = self.catalog_check, None
            try:
                future.result()
            except (ExpansionError, OSError):
                pass                       # offline: keep the last package list
        if self.account.signed_in and not self.transfers.thread:
            self.transfers.start()
        if time.monotonic() >= self.next_catalog and not self.catalog_check:
            self.next_catalog = time.monotonic() + 60
            self.catalog_check = self.pool.submit(self.expansions.refresh, True)
        if time.monotonic() >= self.next_policy and not self.policy_check:
            self.next_policy = time.monotonic() + POLICY_SECONDS
            self.policy_check = self.pool.submit(fetch_policy, self.library.root)
        try:
            self.vault.tick([key for key in GAMES if self.library.current(key)])
        except (OSError, ValueError) as error:
            self.report(f'Save backup check failed: {error}')
        if self.room_check and self.room_check.done():
            future, self.room_check = self.room_check, None
            self.show_rooms(future.result()[0])
        if time.monotonic() >= self.next_check:
            self.next_check = time.monotonic() + 60
            if os.name=='nt' and self.library.settings.get('auto_updates', True):
                self.update_game()
        if self.update and self.update.done():
            future, self.update = self.update, None
            manual, self.manual_update = self.manual_update, False
            try:
                self.staged = future.result()
            except (OSError, ValueError, KeyError) as error:
                # Background checks repeat every minute; only say something new.
                message = f'Game patch check failed: {error}'
                if manual or message != self.last_update_error:
                    self.report(message)
                self.last_update_error = message
            else:
                self.last_update_error = None
                if self.staged:
                    self.report('Game patch downloaded and verified. It installs as soon as the game is closed.')
                elif manual:
                    self.report('Yoshi is up to date.')
        if self.session:
            session = self.session
            try:
                result = session.command_result()
            except ValueError as error:
                self.report(error)
                result = None
            if result:
                self.report({
                    'states-open': 'Choose Save or Load in the game window.',
                    'host-only': 'The host manages shared online save slots.',
                    'saved-exit': 'Checkpoint saved.',
                    'save-failed': 'The game could not save a checkpoint.',
                }.get(result, result))
            # Back up the exit snapshot from its original version before poll
            # can activate any queued game update.
            if session.process.poll() is not None:
                action = read_json(session.folder/'control-result.json', {}).get('result')
                if action in ('saved-exit', 'saved-lobby') and session.game == 'yoshi':
                    session.exit_checkpoint()
            status = session.poll()
            phase = status.get('phase')
            if phase != self.last_phase:
                self.log.info('game %s phase %s -> %s (slot %s, sim %s)', session.game, self.last_phase, phase,
                              status.get('slot'), status.get('sim'))
                self.last_phase = phase
            if status.get('phase') == 'stopped':
                self.session = None
                self.report(f"Game closed ({status['exit_code']}).")
            elif status.get('phase') == 'reconnecting':
                self.report(status['message'])
            elif self.staged and self.library.settings.get('live_updates', True):
                if session.offer(*self.staged):
                    self.staged = None
                    self.report('Waiting for both players to finish preparing the update.')
        if self.staged and not self.session:
            self.vault.snapshot('yoshi', 'pre-update')
            current = self.library.activate(*self.staged)
            self.staged = None
            self.report(f'Game patch installed: Yoshi {current.name}.')

    def launch(self, **options):
        self.require_account()
        self.idle()
        blocked = self.policy.launch_block(self.game)
        if blocked:
            raise ValueError(blocked)
        current = self.library.current(self.game)
        if not current or not self.library.executable(self.game).is_file():
            raise ValueError('Run update to install Yoshi, or mario-path to add your existing Mario co-op build.')
        if self.game == 'mario':
            ready, problems = mario_setup.check(self.library.executable('mario'))
            if not ready:
                raise ValueError(problems[0])
        needed = self.expansions.needed(self.game, refresh=False)
        if needed:
            raise NeedsPackages(self.game, needed)
        session = Session(self.library, self.game)
        session.launch(**options)
        self.session = session
        self.last_log = session.folder/'game.log'
        self.report('Game started. Use status or log for connection progress.')

    def rooms(self):
        self.require_account()
        if os.name!='nt':
            raise ValueError('Open Game sign-in to browse rooms in your native port. The standalone room checker is for Windows.')
        if self.room_check:
            self.report('Room lookup is already running.')
            return
        current = self.library.current(self.game)
        if not current:
            raise ValueError('Set up this game first.')
        options = {}
        if self.game == 'mario':
            identity = mario_identity(current/GAMES['mario']['exe'])
            options = dict(install=current, title=identity[0], version=identity[1])
        self.room_check = self.pool.submit(run_diagnostics, self.library.game_root('yoshi'), **options)
        self.report('Checking the game service…')

    def show_rooms(self, result):
        if not result.get('welcomed'):
            raise ValueError(result.get('error') or 'Unable to connect to the lobby service.')
        rooms = [room for room in result['rooms'] if room['compatible']]
        for room in rooms:
            self.report(f"{room['name']}  ({room['players']}/{room['capacity']})")
        if not rooms:
            self.report('No compatible rooms. Host one, or check that both players use the same build.')

    def command(self, line):
        parts = shlex.split(line.replace('\\', '\\\\'))
        if not parts:
            return True
        cmd, *args = parts
        return self.execute(cmd,args)

    def scan_games(self):
        if not self.library.scan_folders():
            raise ValueError('Choose a games folder first: scan "folder"')
        report = self.library.scan()
        self.found_games = report['found']
        for folder in report['missing']:
            self.report(f'Folder not found: {folder}')
        for item in report['found']:
            state = 'already added' if item['added'] else f"add with: scan-add {item['game']}"
            self.report(f"{item['title']}: {item['path']} ({state})")
        if not report['complete']:
            self.report('Stopped early: that folder is very large. Choose a smaller games folder.')
        count = len(report['found'])
        self.report(f"Found {count} known game{'' if count == 1 else 's'} in {report['checked']} game files.")

    def mark_added(self, game):
        for item in self.found_games:
            if item['game'] == game:
                item['added'] = True

    def add_found(self, game):
        """Add a game the last scan found, through the same checks as adding the file by hand. No download."""
        item = next((i for i in self.found_games if i['game'] == game), None)
        if not item:
            raise ValueError('Run scan first; it has not found that game.')
        if game == 'mario':
            self._execute('mario-rom', [item['path']])
        else:
            self.idle()
            self.library.import_rom(game, item['path'])
            self.mark_added(game)

    def execute(self,cmd,args=()):
        self.log.info('command: %s (%d argument(s))', cmd, len(args))
        self.log.debug('command arguments: %r', list(args) if cmd != 'login-password' else '(hidden)')
        try:
            return self._execute(cmd, args)
        except Exception as error:
            self.log.warning('command %s failed: %s: %s', cmd, type(error).__name__, error,
                             exc_info=not isinstance(error, (ValueError, AccountError)))
            raise

    def _execute(self,cmd,args=()):
        value = ' '.join(args)
        if cmd == 'quit':
            self.idle()
            return False
        if cmd == 'help':
            self.report(HELP)
        elif cmd == 'login':
            def show(code, url):
                self.report(f'Approve code {code} in your browser. If it did not open, go to {url}')
            try:
                self.report('Signed in as ' + self.account.browser_login(show) + '.')
            except AccountError as error:
                raise ValueError(str(error)) from None
        elif cmd == 'login-password':
            import getpass
            email = value or input('Email: ').strip()
            password = getpass.getpass('Password: ')
            try:
                self.report('Signed in as ' + self.account.login(email, password) + '.')
            except AccountError as error:
                raise ValueError(str(error)) from None
        elif cmd == 'logout':
            self.account.logout()
            self.report('Signed out.')
        elif cmd == 'account':
            self.report(self.account.describe())
        elif cmd == 'games':
            for key, game in GAMES.items():
                current = self.library.current(key)
                self.report(f"{key}: {game['title']}  [{current or 'setup needed'}]")
        elif cmd == 'use' and value in GAMES:
            self.game = value
            self.setting('selected_game',value)
        elif cmd == 'favorite' and (not value or value in GAMES):
            game = value or self.game
            favorites = set(self.library.settings.get('favorites',[]))
            if game in favorites:
                favorites.remove(game)
                self.report(f'{GAMES[game]["title"]} removed from favorites.')
            else:
                favorites.add(game)
                self.report(f'{GAMES[game]["title"]} added to favorites.')
            self.setting('favorites',sorted(favorites))
        elif cmd == 'favorites':
            titles = [GAMES[key]['title'] for key in self.library.settings.get('favorites',[]) if key in GAMES]
            self.report(', '.join(titles) if titles else 'No favorites yet.')
        elif cmd == 'friends':
            friends = self.library.settings.get('friend_rooms',{})
            for name,room in friends.items():
                self.report(f'{name}: {room}')
            if not friends:
                self.report('No saved friends yet.')
        elif cmd == 'friend-add' and len(args) in (2, 3):
            name,room = (argument.strip() for argument in args[:2])
            if not name or len(name)>40 or not room or len(room.encode('utf-8'))>20:
                raise ValueError('Enter a friend name and a room name of up to 20 bytes.')
            friends = dict(self.library.settings.get('friend_rooms',{}))
            friends[name] = room
            self.setting('friend_rooms',friends)
            if len(args) == 3 and args[2].strip():
                self.execute('friend-email', [name, args[2]])
            self.report(f'Saved room for {name}.')
        elif cmd == 'friend-email' and len(args) in (1, 2):
            name = args[0].strip()
            if name not in self.library.settings.get('friend_rooms', {}):
                raise ValueError('Friend is not in your list.')
            accounts = dict(self.library.settings.get('friend_accounts', {}))
            email = args[1].strip() if len(args) == 2 else ''
            if email:
                from files import EMAIL
                if not EMAIL.match(email):
                    raise ValueError('Enter your friend\'s SplitSync account email.')
                accounts[name] = email
            else:
                accounts.pop(name, None)
            self.setting('friend_accounts', accounts)
        elif cmd in ('friend-remove','friend-join') and value:
            friends = dict(self.library.settings.get('friend_rooms',{}))
            if value not in friends:
                raise ValueError('Friend is not in your list.')
            if cmd == 'friend-join':
                return self.execute('join',[friends[value]])
            del friends[value]
            self.setting('friend_rooms',friends)
            accounts = dict(self.library.settings.get('friend_accounts', {}))
            if accounts.pop(value, None) is not None:
                self.setting('friend_accounts', accounts)
        elif cmd == 'delay' and value:
            frames = int(value)
            if not 2 <= frames <= 16:
                raise ValueError('Choose between 2 and 16 delay frames.')
            self.setting('delay_frames',frames)
        elif cmd in ('fps','auto-update','live-update','motion') and value in ('on','off'):
            key = {'fps':'show_fps','auto-update':'auto_updates','live-update':'live_updates','motion':'reduced_motion'}[cmd]
            self.setting(key,value=='on')
        elif cmd == 'settings':
            settings = self.library.settings
            self.report(f"Delay {settings.get('delay_frames',8)} frames · FPS {'on' if settings.get('show_fps') else 'off'} · {settings.get('device','Xbox controller')} · Volume {settings.get('game_volume',100)}%")
        elif cmd == 'mario-path':
            self.idle()
            file = Path(value).resolve()
            if file.name.lower() != GAMES['mario']['exe'].lower() or not file.is_file():
                raise ValueError('Choose SuperMarioWorldSNESRecomp.exe from your existing co-op folder.')
            mario_identity(file)
            self.setting('mario_exe', str(file))
            self.mario_report()
        elif cmd == 'game-path' and value:
            self.idle()
            self.library.register_executable(self.game,value)
            self.report(f"Added {GAMES[self.game]['title']}.")
            if self.game == 'mario':
                self.mario_report()
        elif cmd in ('mario-rom', 'mario-coop', 'mario-check'):
            self.idle()
            if not self.library.current('mario'):
                raise ValueError('Add your Mario co-op build first (mario-path).')
            folder = self.library.executable('mario').parent
            if cmd == 'mario-rom' and value:
                mario_setup.install_rom(folder, value)
                self.mark_added('mario')
                self.report('Super Mario World ROM verified and added to your co-op build.')
            elif cmd == 'mario-coop' and value in ('on', 'off'):
                mario_setup.enable_coop(folder, value == 'on')
                self.report(f"Two-player mode {'on' if value == 'on' else 'off'}.")
            self.mario_report()
        elif cmd == 'rom' and value:
            self.idle()
            self.library.import_rom('yoshi', value)
            self.mark_added('yoshi')
            self.install_coop_build('yoshi')          # verified ROM: fetch the co-op build (never fails the import)
        elif cmd == 'scan':
            if value:
                self.library.add_scan_folder(value)
            self.scan_games()
        elif cmd == 'scan-forget' and value:
            self.library.forget_scan_folder(value)
            gone = Path(value).expanduser().resolve()
            self.found_games = [i for i in self.found_games if not Path(i['path']).is_relative_to(gone)]
            self.report('Folder removed from the scan list. Your files were not touched.')
        elif cmd == 'scan-add' and value:
            self.add_found(value)
            if value != 'mario':
                self.install_coop_build(value)
        elif cmd == 'install-build':
            if args and args[0] not in GAMES:
                raise ValueError('Games: ' + ', '.join(GAMES))
            self.install_coop_build(args[0] if args else self.game)
        elif cmd == 'import' and value:
            self.idle()
            self.report('Imported.' if self.library.import_legacy(value) else 'No idle legacy installation found.')
        elif cmd == 'device' and value in ('keyboard', 'xbox'):
            self.setting('device', 'Keyboard' if value == 'keyboard' else 'Xbox controller')
        elif cmd == 'bind' and len(args) >= 2:
            from controls import DEFAULTS, validate
            path = self.library.game_root('yoshi')/'userdata'/'controls.json'
            data = read_json(path, {})
            bindings = {**DEFAULTS, **data.get('bindings', {})}
            if args[0] not in DEFAULTS:
                raise ValueError('Actions: ' + ', '.join(DEFAULTS))
            bindings[args[0]] = ' '.join(args[1:])
            validate(bindings)
            from update_core import atomic_json
            atomic_json(path, {**data, 'bindings': bindings})
        elif cmd in ('play', 'sign-in'):
            self.launch_with_packages(sign_in=cmd == 'sign-in')
        elif cmd in ('host', 'join') and value:
            self.idle()
            if len(value.encode('utf-8')) > 20:
                raise ValueError('Use a room name of up to 20 bytes.')
            if self.game == 'mario':
                current = self.library.current('mario')
                if not current:
                    raise ValueError('Add your Mario co-op build first.')
                mario_identity(self.library.executable('mario'))
            self.launch_with_packages(room=dict(role='host' if cmd == 'host' else 'guest', name=value))
        elif cmd == 'send-logs':
            import logbundle
            path, count = logbundle.save(self.library, value or logbundle.default_path())
            self.report(f'Saved {count} log file(s) to {path}. Emails, names, IPs and tokens are blanked out; '
                        'nothing was uploaded.')
        elif cmd == 'whats-new':
            notes = self.policy.notes_since(None)[:5]
            for version, summary in notes:
                self.report(f'{version}: {summary}')
            if not notes:
                self.report('No release notes yet.')
        elif cmd == 'mods':
            self.list_mods()
        elif cmd in ('mod-install', 'mod-remove') and value:
            self.idle()
            self.require_account()
            try:
                if cmd == 'mod-remove':
                    self.expansions.uninstall(self.game, value)
                    self.report('Removed.')
                else:
                    package = next((p for p in self.expansions.available(self.game) if p['packageId'] == value), None)
                    if not package:
                        raise ValueError('No package with that id for this game. Type mods.')
                    self.install_package(package)
            except ExpansionError as error:
                raise ValueError(str(error)) from None
        elif cmd == 'mod-pack' and value:
            self.pack_mod(value)
        elif cmd == 'mod-keys':
            if not is_owner(self.account):
                raise ValueError('Only the package owner can do that.')
            repo = self.library.settings.get('mods_repo') or input('Package repository folder: ').strip()
            sent, pending, message = upload_keys(repo, self.account)
            self.report(f'{len(sent)} key(s) sent to SplitSync.' + (f' {len(pending)} waiting: {message}' if pending else ''))
        elif cmd == 'rooms':
            self.rooms()
        elif cmd in ('files', 'files-folder', 'file-add', 'file-rename', 'file-remove', 'file-export',
                     'file-send', 'transfers', 'inbox', 'file-accept', 'file-decline', 'file-cancel', 'file-clear'):
            try:
                self.file_command(cmd, args, value)
            except AccountError as error:
                raise ValueError(str(error)) from None
        elif cmd == 'resume':
            if self.game != 'yoshi':
                raise ValueError('Use Mario’s native save slots.')
            path = Path(self.library.settings.get('last_exit_checkpoint', '')).resolve()
            if not path.is_file() or not path.is_relative_to(self.library.game_root('yoshi')/'checkpoints'):
                raise ValueError('No saved Yoshi exit checkpoint.')
            self.launch(local_resume=path)
        elif cmd in ('save', 'exit-game') and self.session:
            if self.session.game == 'mario' and cmd == 'exit-game':
                self.report('Close the Mario window to exit normally.')
            elif self.session.game == 'mario':
                self.report('Use Mario’s native save-state menu in the game window.')
            else:
                self.session.command('states' if cmd == 'save' else 'exit')
        elif cmd in ('volume', 'mute', 'unmute'):
            if cmd == 'volume':
                level = int(value)
                if not 0 <= level <= 100:
                    raise ValueError('Volume must be between 0 and 100.')
                self.setting('game_volume', level)
            else:
                self.setting('game_muted', cmd == 'mute')
            if self.session and self.session.game == 'yoshi':
                settings = self.library.settings
                self.session.set_volume(0 if settings.get('game_muted') else settings.get('game_volume', 100))
        elif cmd == 'saves':
            current = self.library.current(self.game)
            if current:
                self.report(current/'saves')
            self.report(self.library.game_root(self.game)/'checkpoints')
        elif cmd == 'backup':
            self.vault.snapshot(value if value in GAMES else self.game, 'manual')
        elif cmd == 'backups':
            game = value if value in GAMES else self.game
            entries = self.vault.listing(game)
            for entry in entries:
                self.report(self.vault.describe(entry))
            if not entries:
                self.report('No backups yet. They are made automatically whenever saves change.')
            self.report(f'App copies: {self.vault.local_root/game}')
            self.report(f'Documents copies: {self.vault.mirror_root/game}')
        elif cmd == 'restore' and value:
            self.idle()
            self.vault.restore(self.game, value)
        elif cmd == 'log' and self.last_log:
            self.report(self.last_log)
        elif cmd == 'update':
            if self.game == 'mario':
                self.report('Mario is installed locally. No Mario update is published on this channel.')
            else:
                self.manual_update = True
                self.update_game()
        elif cmd == 'launcher-update':
            self.idle()
            if self.update or self.staged:
                raise ValueError('Wait for the game update to finish.')
            import updater
            if updater.packaged():
                return self.packaged_update()
            checkout = Path(__file__).resolve().parents[2]
            branch = subprocess.check_output(['git', '-C', str(checkout), 'branch', '--show-current'], text=True).strip()
            if branch not in ('main', 'sidekick-terminal'):     # sidekick-terminal: clones from before the rename
                raise ValueError('Launcher updates require the main branch.')
            subprocess.run(['git', '-C', str(checkout), 'pull', '--ff-only', 'origin', 'main'], check=True)
            self.restart = True
            return False
        elif cmd == 'version':
            from library import APP_VERSION
            policy = self.policy
            state = 'required' if policy.required else ('available' if policy.update_available else 'up to date')
            self.report(f'Launcher {APP_VERSION} · latest {policy.latest} · minimum {policy.minimum} · update {state}')
        elif cmd == 'status':
            self.report(self.session.last_status.get('phase', 'starting') if self.session else 'Idle')
        else:
            raise ValueError('Unknown or incomplete command. Type help.')
        return True

    def launch_with_packages(self, **options):
        try:
            self.launch(**options)
        except NeedsPackages as needed:
            if not self.install_inline:
                raise
            self.report(str(needed))
            for package in needed.packages:
                self.install_package(package)
            self.launch(**options)

    def install_package(self, package):
        last = [0]

        def progress(done, total):
            percent = done * 100 // max(total, 1)
            if percent >= last[0] + 10:
                last[0] = percent
                self.report(f'{percent}%')
        try:
            self.expansions.install(self.game, package, progress, status=self.report)
        except ExpansionError as error:
            raise ValueError(str(error)) from None

    def list_mods(self):
        try:
            self.expansions.refresh()
        except ExpansionError as error:
            self.report(f'{error} Showing the last list.')
        packages = self.expansions.available(self.game, refresh=False)
        labels = {'installed': 'installed', 'update': 'update available', 'missing': 'not installed'}
        for p in packages:
            tag = 'required' if p['required'] else 'optional'
            self.report(f"{p['packageId']}  {p['name']} {p['version']}  [{tag}, "
                        f"{labels[self.expansions.status(self.game, p)]}]  {p['description']}")
        if not packages:
            self.report(f"No downloads for {GAMES[self.game]['title']} yet.")

    def pack_mod(self, source):
        """Owner only: encrypt a file into a local copy of the package repository."""
        if not is_owner(self.account):
            raise ValueError('Only the package owner can encrypt packages.')
        from expansions import GAME_IDS

        def ask(prompt, default=''):
            answer = input(f'{prompt}' + (f' [{default}]' if default else '') + ': ').strip()
            return answer or default
        repo = ask('Package repository folder', self.library.settings.get('mods_repo', ''))
        game = ask('Game (yoshi/mario)', self.game)
        if game not in GAME_IDS:
            raise ValueError('Choose yoshi or mario.')
        is_zip = source.lower().endswith('.zip')
        package_id = ask('Package id (lowercase-with-hyphens)')
        options = dict(version=ask('Version', '1.0.0'), name=ask('Name', package_id),
                       description=ask('What it does'),
                       install_root=ask('Install into (expansions/game)', 'expansions'),
                       target=ask('Folder to unpack into (blank = install root)' if is_zip
                                  else 'Path inside the install root, e.g. mods/my-mod.dat'),
                       required=ask('Required download? (y/n)', 'n').lower().startswith('y'),
                       audience='owner' if ask('Only visible to you while testing? (y/n)', 'n').lower().startswith('y')
                       else 'everyone')
        if is_zip:
            options.update(strip_root=ask('Drop the zip\'s single top folder? (y/n)', 'y').lower().startswith('y'),
                           overwrite=ask('Existing files (replace/keep)', 'replace'))
        if source.lower().endswith('.bps'):
            clean = GAMES['yoshi']['rom_hash'] if game == 'yoshi' else mario_setup.CLEAN_ROM_SHA256
            options['base_sha256'] = ask('SHA-256 of the clean ROM it patches', clean)
        try:
            entry, _ = pack(repo, source, GAME_IDS[game], package_id, **options)
        except (ExpansionError, ValueError) as error:
            raise ValueError(str(error)) from None
        self.setting('mods_repo', repo)
        self.report(f"Encrypted {entry['name']} {entry['version']} into {repo}. Commit catalog.json and objects/.")
        sent, pending, message = upload_keys(repo, self.account)
        self.report('Key sent to SplitSync.' if not pending else f'Key kept in keys.local.json: {message}')

    def packaged_update(self):
        """launcher-update in an installed build: a code patch, or the full installer."""
        import updater
        plan = self.policy.plan()
        if not plan:
            self.report('SplitSync is up to date.' if not self.policy.update_available
                        else 'There is no update this copy of SplitSync can install yet.')
            return True
        kind, version = plan
        self.report(f'Downloading SplitSync {version}...')
        if kind == 'patch':
            updater.install_patch(version, DATA_DIR)
            self.report(f'Update {version} installed. SplitSync will reopen.')
            self.restart = 'packaged'
            return False
        name = updater.asset_name(version)
        target = self.library.root/'downloads'/'launcher'/name
        updater.download(updater.RELEASE_URL.format(version=version, name=name), target,
                         updater.expected_digest(version, name))
        updater.apply(target)
        self.report('Installing the update. SplitSync will reopen.')
        return False

    def file_command(self, cmd, args, value):
        shelf, transfers = self.shelf, self.transfers
        if cmd == 'files':
            entries = shelf.entries()
            for entry in entries:
                origin = f" · from {entry['from']}" if entry.get('from') else ''
                self.report(f"{entry['id']}  {entry['name']}  ({describe_size(entry['size'])}{origin})")
            if not entries:
                self.report('Your file manager is empty. Add any file with: file-add "path"')
        elif cmd == 'files-folder':
            self.report(shelf.store)
        elif cmd == 'file-add' and value:
            entry = shelf.add(value)
            self.report(f"Added {entry['name']} ({describe_size(entry['size'])}) as {entry['id']}.")
        elif cmd == 'file-rename' and len(args) >= 2:
            self.report('Renamed to ' + shelf.rename(args[0], ' '.join(args[1:])) + '.')
        elif cmd == 'file-remove' and value:
            self.report(f"Removed {shelf.remove(value)['name']} from the file manager.")
        elif cmd == 'file-export' and args:
            target = shelf.export(args[0], ' '.join(args[1:]) or default_export_folder())
            self.report(f'Saved a copy to {target}')
        elif cmd == 'file-send' and len(args) >= 2:
            sent = transfers.send(args[0], ' '.join(args[1:]))
            self.report(f"Offering {sent['name']} to {transfers.friend_name(sent['to'])} (transfer {sent['id'][:8]}).")
        elif cmd in ('transfers', 'inbox'):
            lines = 0
            for item in transfers.incoming():
                done = f"{item.get('done', 0) * 100 // max(item['size'], 1)}%"
                warn = '  (a program: only open it if you trust the sender)' if is_program(item['name']) else ''
                self.report(f"{item['id'][:8]}  from {transfers.friend_name(item['from'])}: {item['name']} "
                            f"({describe_size(item['size'])}) {item['status']} {done} {item['note']}{warn}")
                lines += 1
            for item in transfers.outgoing():
                done = f"{item.get('done', 0) * 100 // max(item['size'], 1)}%" if item['status'] == 'sending' else ''
                self.report(f"{item['id'][:8]}  to {transfers.friend_name(item['to'])}: {item['name']} "
                            f"{item['status']} {done} {item['note']}")
                lines += 1
            if not lines:
                self.report('No transfers.')
            if transfers.unavailable:
                self.report("Sending files to friends isn't live on the SplitSync service yet.")
        elif cmd == 'file-accept' and value:
            item = transfers.accept(value)
            self.report(f"Accepted {item['name']}. It downloads directly from {transfers.friend_name(item['from'])} "
                        'and continues after interruptions.')
        elif cmd == 'file-decline' and value:
            self.report(f"Declined {transfers.decline(value)['name']}.")
        elif cmd == 'file-cancel' and value:
            self.report(f"Stopped sending {transfers.cancel(value)['name']}.")
        elif cmd == 'file-clear' and value:
            transfers.forget(value)
            self.report('Removed from the transfer list.')
        else:
            raise ValueError('Unknown or incomplete command. Type help.')

    def mario_report(self):
        ready, problems = mario_setup.check(self.library.executable('mario'))
        self.report('Super Mario World: two-player ready.' if ready else 'Super Mario World: ' + ' '.join(problems))

    def setting(self, key, value):
        self.library.settings[key] = value
        self.library.save_settings()


def mario_identity(exe):
    import re
    binary = exe.read_bytes()
    identity = re.search(rb'smw-native-netplay-1/[A-Za-z0-9._-]+', binary)
    if not identity or b'SMW_NET_AUTO_ROLE' not in binary:
        raise ValueError('Use the existing Mario native co-op build with online lobby support.')
    return GAMES['mario']['lobby'], identity.group().decode('ascii')


@contextmanager
def library_lock(library):
    with (library.root/'terminal.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('Close the other SplitSync window before opening this library.') from error
        yield


def main():
    import sys
    if sys.argv[1:2]==['--gui']:
        sys.argv.pop(1)
        try:
            from gui import main as launch_gui
        except ModuleNotFoundError as error:
            if error.name!='PySide6':
                raise
            print('Install the GUI dependency with: python -m pip install -r sidekick/requirements-gui.txt')
            return 1
        return launch_gui()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=DATA_DIR)
    args = parser.parse_args()
    library = Library(args.data)
    with library_lock(library):
        terminal = Terminal(library)
        commands = Queue()
        read_next = Event()
        def read_commands():
            while True:
                try:
                    commands.put(input())
                except EOFError:
                    commands.put(None)
                    return
                read_next.wait()
                read_next.clear()
        Thread(target=read_commands, daemon=True).start()
        print('SplitSync terminal. Type help for commands.')
        notes = take_whats_new(library, terminal.policy)
        if notes:
            print("What's new since you last played:")
            for version, summary in notes:
                print(f'  {version}: {summary}')
        print(terminal.account.describe() if terminal.account.signed_in
              else f'Sign in to play: login   (create an account at {SIGNUP_URL})')
        try:                                 # it started: keep the code patch it runs (bootstrap.py)
            import bootstrap
            bootstrap.mark_good()
            if getattr(sys, '_splitsync_patch_note', None):
                print(sys._splitsync_patch_note)
        except ImportError:
            pass
        try:
            while True:
                try:
                    terminal.tick()
                except (OSError, ValueError, RuntimeError) as error:
                    terminal.log.warning('tick: %s: %s', type(error).__name__, error)
                    print(error)
                try:
                    line = commands.get(timeout=.25)
                except Empty:
                    continue
                if line is None:
                    break
                try:
                    if not terminal.command(line):
                        break
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                    print(error)
                read_next.set()
        finally:
            terminal.transfers.stop()        # progress is already on disk; this just ends cleanly
            terminal.pool.shutdown(cancel_futures=True)
    if terminal.restart == 'packaged':
        from updater import restart_app
        restart_app(['--terminal'])
        return 0
    if terminal.restart:
        return subprocess.call([sys.executable, __file__, '--data', str(args.data)])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
