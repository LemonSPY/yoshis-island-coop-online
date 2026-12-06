import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import urllib.request
from update_core import Installer, EXE, download, read_json, atomic_json
from controls import ACTIONS, DEFAULTS, key_name, validate, ini_text
from client_update import prepare_client_update, launch_client_update, apply_client_update
from diagnostics import run_diagnostics

REPOSITORY = 'LemonSPY/yoshis-island-coop-online'
ROM_HASH = '9b4957466798bbdb5b43a450bbb60b2591ae81d95b891430f62d53ca62e8bc7b'
ROOT = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent

class Client:
    def __init__(self):
        self.installer = Installer(ROOT / 'installed')
        self.process = None
        self.updating = False
        self.preferences_path = ROOT / 'userdata' / 'controls.json'
        preferences = read_json(self.preferences_path) or {}
        try: self.bindings = validate(preferences.get('bindings', DEFAULTS))
        except ValueError: self.bindings = dict(DEFAULTS)
        self.window = tk.Tk()
        self.window.report_callback_exception = self.callback_error
        self.window.title('Yoshi Co-op Online — Development Client')
        self.window.geometry('560x420')
        self.window.resizable(False, False)
        panel = ttk.Frame(self.window, padding=24); panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Yoshi Co-op Online', font=('Segoe UI', 20)).pack(anchor='w')
        ttk.Label(panel, text='Host or join from the game’s Online / Netplay lobby.').pack(anchor='w', pady=12)
        self.device = ttk.Combobox(panel, state='readonly', values=['Xbox controller', 'Keyboard'])
        self.device.current(1 if preferences.get('device') == 'Keyboard' else 0); self.device.pack(fill='x')
        self.device.bind('<<ComboboxSelected>>', lambda event: self.save_preferences())
        ttk.Button(panel, text='Keyboard controls…', command=self.controls).pack(anchor='w', pady=7)
        self.preview = tk.BooleanVar(value=True)
        ttk.Checkbutton(panel, text='Preview channel (testing builds)', variable=self.preview).pack(anchor='w', pady=5)
        self.network = ttk.Combobox(panel, state='readonly', values=['Delay sync (conservative)', 'Rollback (experimental)'])
        self.network.current(0); self.network.pack(fill='x')
        buttons = ttk.Frame(panel); buttons.pack(fill='x', pady=16)
        self.update_button = ttk.Button(buttons, text='Update', command=self.update)
        self.update_button.pack(side='left')
        ttk.Button(buttons, text='Choose my ROM', command=self.rom).pack(side='left', padx=10)
        ttk.Button(buttons, text='Play / Online rooms', command=self.play).pack(side='left')
        self.check_button = ttk.Button(panel, text='Check online connection', command=self.diagnose)
        self.check_button.pack(anchor='w', pady=(0, 12))
        self.status = tk.StringVar(value='Development build. No online release has been certified yet.')
        ttk.Label(panel, textvariable=self.status, wraplength=480).pack(anchor='w')

    def diagnose(self):
        if self.updating: self.status.set('Wait for Update to finish first.'); return
        self.check_button.state(['disabled'])
        self.status.set('Checking sign-in and the lobby server in the background…')
        def work():
            try:
                data, report = run_diagnostics(ROOT)
                text = (f'Signed in: {data["signed_in"]}\nServer connected: {data["connected"]}'
                        f'\nHandshake complete: {data["welcomed"]}\nBuild: {data["build"]}'
                        f'\nServer rooms: {len(data["rooms"])}'
                        f'\nCompatible co-op rooms: {sum(bool(row.get("compatible")) for row in data["rooms"])}'
                        f'\n{data.get("error", "")}\n\nReport: {report}')
            except Exception as error: text = str(error)
            self.window.after(0, lambda: finish(text))
        def finish(text):
            self.check_button.state(['!disabled'])
            self.status.set('Connection check finished. Report stays on this PC.')
            messagebox.showinfo('Online connection check', text)
        threading.Thread(target=work, daemon=True).start()

    def callback_error(self, kind, error, tb):
        logs = ROOT / 'logs'; logs.mkdir(parents=True, exist_ok=True)
        with (logs / 'client-errors.log').open('a', encoding='utf-8') as out:
            traceback.print_exception(kind, error, tb, file=out)
        detail = str(error)
        if isinstance(error, FileNotFoundError):
            detail += '\n\nThe game file may be missing or quarantined. Check Windows Security → Protection history for the exact detection.'
        elif isinstance(error, OSError) and getattr(error, 'winerror', None) in (5, 225, 226, 577, 1260):
            detail += '\n\nWindows denied the launch. Check Windows Security → Protection history. Keep protection enabled and report the exact blocked item.'
        self.status.set('Action failed. Details saved in logs/client-errors.log.')
        messagebox.showerror('Could not complete action', detail)

    def watch_launch(self, process, started):
        code = process.poll()
        if code is None:
            if started < 10: self.window.after(500, lambda: self.watch_launch(process, started + 1))
            return
        if code != 0:
            self.status.set('Game closed during startup. See logs/game-launch.log.')
            messagebox.showerror('Game could not start',
                f'The game exited with code {code} (0x{code & 0xffffffff:08X}).\n\nDetails: {ROOT / "logs" / "game-launch.log"}\n\nIf Windows reported a block, check Windows Security → Protection history and report the exact detection. Keep protection enabled.')

    def save_preferences(self):
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(self.preferences_path, {'device': self.device.get(), 'bindings': self.bindings})

    def controls(self):
        dialog = tk.Toplevel(self.window)
        dialog.title('Keyboard controls — this PC')
        dialog.transient(self.window); dialog.resizable(False, False)
        panel = ttk.Frame(dialog, padding=20); panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Keyboard controls', font=('Segoe UI', 16)).grid(row=0, column=0, columnspan=2, sticky='w')
        ttk.Label(panel, text='Click a key, then press its replacement. Esc cancels capture.\nEach PC controls its own Yoshi. Changes apply on the next launch.').grid(row=1, column=0, columnspan=2, sticky='w', pady=(8, 14))
        draft = dict(self.bindings)
        labels = {action: tk.StringVar(value=draft[action]) for action, _ in ACTIONS}
        pending = [None]
        hint = tk.StringVar(value='Single keys only. Left and right Ctrl / Shift are separate.')

        def stop_capture():
            if pending[0]: labels[pending[0]].set(draft[pending[0]])
            pending[0] = None

        def capture(action):
            stop_capture(); pending[0] = action
            labels[action].set('Press a key…'); dialog.focus_set()

        def pressed(event):
            action = pending[0]
            if action is None: return
            if event.keysym == 'Escape': stop_capture(); return 'break'
            key = key_name(event.keysym)
            if key is None:
                hint.set('Unsupported key. Try a letter, arrow, number, Ctrl or Shift.'); return 'break'
            draft[action] = key; stop_capture()
            hint.set('Key selected. Press Save controls when finished.')
            return 'break'

        for row, (action, title) in enumerate(ACTIONS, 2):
            ttk.Label(panel, text=title).grid(row=row, column=0, sticky='w', padx=(0, 40), pady=3)
            ttk.Button(panel, textvariable=labels[action], width=21, command=lambda a=action: capture(a)).grid(row=row, column=1, pady=3)

        def defaults():
            stop_capture(); draft.update(DEFAULTS)
            for action in labels: labels[action].set(draft[action])
            hint.set('Defaults selected. Save controls to keep them.')

        def save():
            stop_capture()
            try: bindings = validate(draft)
            except ValueError as error: hint.set(str(error)); return
            previous = self.bindings
            self.bindings = bindings
            try: self.save_preferences()
            except OSError as error:
                self.bindings = previous; hint.set('Could not save controls: ' + str(error)); return
            self.status.set('Keyboard controls saved. They apply the next time you launch the game.')
            dialog.destroy()

        ttk.Label(panel, textvariable=hint, wraplength=420).grid(row=14, column=0, columnspan=2, sticky='w', pady=12)
        buttons = ttk.Frame(panel); buttons.grid(row=15, column=0, columnspan=2, sticky='ew')
        ttk.Button(buttons, text='Reset defaults', command=defaults).pack(side='left')
        ttk.Button(buttons, text='Cancel', command=dialog.destroy).pack(side='right')
        ttk.Button(buttons, text='Save controls', command=save).pack(side='right', padx=8)
        dialog.bind('<KeyPress>', pressed)
        dialog.grab_set(); dialog.focus_set()

    def busy(self):
        if self.process is not None and self.process.poll() is None: return True
        state = read_json(ROOT / 'running.json')
        if not state or os.name != 'nt': return False
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, int(state['pid']))
        if not handle: return False
        try:
            path = ctypes.create_unicode_buffer(32768); size = wintypes.DWORD(len(path))
            if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)): return True
            return Path(path.value).resolve() == Path(state['exe']).resolve()
        finally: kernel.CloseHandle(handle)

    def rom(self):
        path = filedialog.askopenfilename(title='Your Yoshi’s Island USA ROM', filetypes=[('SNES ROM', '*.sfc *.smc')])
        if not path: return
        data = Path(path).read_bytes()
        if len(data) == 2097664: data = data[512:]
        if hashlib.sha256(data).hexdigest() != ROM_HASH:
            messagebox.showerror('ROM mismatch', 'This build requires the USA 1.0 ROM.'); return
        folder = ROOT / 'userdata'; folder.mkdir(exist_ok=True)
        (folder / 'game.sfc').write_bytes(data)
        self.status.set('ROM verified and stored locally. It is never uploaded.')

    def update(self):
        if self.updating: return
        if self.busy():
            messagebox.showinfo('Close the game first', 'Quit the game normally so its latest saves can be preserved.'); return
        self.updating = True
        preview = self.preview.get()
        self.update_button.state(['disabled']); self.status.set('Checking GitHub releases…')
        def work():
            client_update = None
            try:
                request = urllib.request.Request('https://api.github.com/repos/' + REPOSITORY + '/releases', headers={'User-Agent': 'YoshiCoopClient/0.1'})
                with urllib.request.urlopen(request, timeout=20) as response: releases = json.load(response)
                release = next(r for r in releases if not r['draft'] and (preview or not r['prerelease']))
                assets = {a['name']: a['browser_download_url'] for a in release['assets']}
                client_asset = next(a for a in release['assets'] if a['name'] == 'YoshiCoopClient.exe')
                client_update = prepare_client_update(ROOT, client_asset)
                with tempfile.TemporaryDirectory(dir=ROOT) as temp:
                    temp = Path(temp)
                    download(assets['manifest.json'], temp / 'manifest.json', 65536)
                    manifest = json.loads((temp / 'manifest.json').read_text('utf-8-sig'))
                    download(assets[manifest['asset']], temp / 'game.zip')
                    installed = self.installer.install(manifest, temp / 'game.zip')
                text = 'Ready: ' + installed.name
            except Exception as error:
                text = 'Update unavailable or rejected. Current installation kept. ' + str(error)
                client_update = None
            self.window.after(0, lambda: self.finish_update(text, client_update))
        threading.Thread(target=work, daemon=True).start()

    def finish_update(self, text, client_update=None):
        if client_update:
            try:
                self.save_preferences()
                launch_client_update(client_update)
            except Exception as error:
                text = 'Game updated; client restart failed: ' + str(error)
            else:
                self.window.destroy()
                return
        self.updating = False
        self.status.set(text); self.update_button.state(['!disabled'])

    def play(self):
        if self.updating: self.status.set('Wait for the update to finish before launching.'); return
        if self.busy():
            from game_window import show_game_window
            state = read_json(ROOT / 'running.json') or {}
            pid = self.process.pid if self.process is not None and self.process.poll() is None else state.get('pid')
            if pid and show_game_window(int(pid)):
                self.status.set('Returned to the open game / lobby window.')
            else:
                self.status.set('The game is running but has not opened its window yet. Wait a moment, then press Play again.')
            return
        current = self.installer.current()
        if not current:
            self.status.set('Install a published build using Update first.'); return
        if not (current / EXE).is_file():
            raise FileNotFoundError('The installed game executable is missing: ' + str(current / EXE))
        rom = ROOT / 'userdata' / 'game.sfc'
        if not rom.exists(): self.rom()
        if not rom.exists(): return
        (current / 'rom.cfg').write_text(str(rom.resolve()), encoding='utf-8')
        keyboard = self.device.get() == 'Keyboard'
        (current / 'config.ini').write_text('[General]\nAutosave=0\n[Graphics]\nWindowSize=1280x720\nNewRenderer=1\n[Sound]\nEnableAudio=1\nAudioSamples=1024\n[Controller]\nSourceP1=' + ('1' if keyboard else '2') + '\nSourceP2=0\n[KeyMap]\nTurbo=Ctrl+Tab\nToggleRenderer=Ctrl+t\nPauseDimmed=Ctrl+p\n', encoding='utf-8')
        self.save_preferences()
        (current / 'keybinds.ini').write_text(ini_text(self.bindings), encoding='utf-8')
        (current / 'update.ini').write_text('[Update]\nCheckOnStart=0\n', encoding='utf-8')
        env = os.environ.copy()
        # Rollback remains opt-in until the title-specific network soak passes.
        env['SNES_NET_MODE'] = 'rollback' if self.network.get().startswith('Rollback') else 'delay'
        env['SNES_NET_DELAY'] = '4' if env['SNES_NET_MODE'] == 'rollback' else '8'
        logs = ROOT / 'logs'; logs.mkdir(parents=True, exist_ok=True)
        with (logs / 'game-launch.log').open('w', encoding='utf-8') as log:
            self.process = subprocess.Popen([str(current / EXE), '--launcher'], cwd=current, env=env,
                                            stdout=log, stderr=log)
        self.window.after(500, lambda process=self.process: self.watch_launch(process, 0))
        atomic_json(ROOT / 'running.json', {'pid': self.process.pid, 'exe': str(current / EXE)})
        self.status.set('Game opened. Use its Online / Netplay lobby to host or join.')

if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--apply-client-update':
        apply_client_update(sys.argv[2])
    elif sys.argv[1:] == ['--diagnose']:
        try: run_diagnostics(ROOT)
        except Exception as error:
            atomic_json(ROOT / 'logs' / 'online-diagnostics.json', {'error': str(error)})
            sys.exit(1)
    else:
        Client().window.mainloop()
