import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import urllib.request
from update_core import Installer, EXE, download, read_json, atomic_json

REPOSITORY = 'LemonSPY/yoshis-island-coop-online'
ROM_HASH = '9b4957466798bbdb5b43a450bbb60b2591ae81d95b891430f62d53ca62e8bc7b'
ROOT = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent

class Client:
    def __init__(self):
        self.installer = Installer(ROOT / 'installed')
        self.process = None
        self.updating = False
        self.window = tk.Tk()
        self.window.title('Yoshi Co-op Online — Development Client')
        self.window.geometry('540x390')
        self.window.resizable(False, False)
        panel = ttk.Frame(self.window, padding=24); panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Yoshi Co-op Online', font=('Segoe UI', 20)).pack(anchor='w')
        ttk.Label(panel, text='Host or join from the game’s Online / Netplay lobby.').pack(anchor='w', pady=12)
        self.device = ttk.Combobox(panel, state='readonly', values=['Xbox controller', 'Keyboard'])
        self.device.current(0); self.device.pack(fill='x')
        self.preview = tk.BooleanVar(value=True)
        ttk.Checkbutton(panel, text='Preview channel (testing builds)', variable=self.preview).pack(anchor='w', pady=5)
        self.network = ttk.Combobox(panel, state='readonly', values=['Delay sync (conservative)', 'Rollback (experimental)'])
        self.network.current(0); self.network.pack(fill='x')
        buttons = ttk.Frame(panel); buttons.pack(fill='x', pady=16)
        self.update_button = ttk.Button(buttons, text='Update', command=self.update)
        self.update_button.pack(side='left')
        ttk.Button(buttons, text='Choose my ROM', command=self.rom).pack(side='left', padx=10)
        ttk.Button(buttons, text='Play / Online rooms', command=self.play).pack(side='left')
        self.status = tk.StringVar(value='Development build. No online release has been certified yet.')
        ttk.Label(panel, textvariable=self.status, wraplength=480).pack(anchor='w')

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
        if self.busy():
            messagebox.showinfo('Close the game first', 'Quit the game normally so its latest saves can be preserved.'); return
        self.updating = True
        preview = self.preview.get()
        self.update_button.state(['disabled']); self.status.set('Checking GitHub releases…')
        def work():
            try:
                request = urllib.request.Request('https://api.github.com/repos/' + REPOSITORY + '/releases', headers={'User-Agent': 'YoshiCoopClient/0.1'})
                with urllib.request.urlopen(request, timeout=20) as response: releases = json.load(response)
                release = next(r for r in releases if not r['draft'] and (preview or not r['prerelease']))
                assets = {a['name']: a['browser_download_url'] for a in release['assets']}
                with tempfile.TemporaryDirectory(dir=ROOT) as temp:
                    temp = Path(temp)
                    download(assets['manifest.json'], temp / 'manifest.json', 65536)
                    manifest = json.loads((temp / 'manifest.json').read_text('utf-8'))
                    download(assets[manifest['asset']], temp / 'game.zip')
                    installed = self.installer.install(manifest, temp / 'game.zip')
                text = 'Ready: ' + installed.name
            except Exception as error:
                text = 'Update unavailable or rejected. Current installation kept. ' + str(error)
            self.window.after(0, lambda: self.finish_update(text))
        threading.Thread(target=work, daemon=True).start()

    def finish_update(self, text):
        self.updating = False
        self.status.set(text); self.update_button.state(['!disabled'])

    def play(self):
        if self.updating: self.status.set('Wait for the update to finish before launching.'); return
        if self.busy(): self.status.set('The game is already running.'); return
        current = self.installer.current()
        if not current:
            self.status.set('Install a published build using Update first.'); return
        rom = ROOT / 'userdata' / 'game.sfc'
        if not rom.exists(): self.rom()
        if not rom.exists(): return
        (current / 'rom.cfg').write_text(str(rom.resolve()), encoding='utf-8')
        keyboard = self.device.get() == 'Keyboard'
        (current / 'config.ini').write_text('[General]\nAutosave=0\n[Graphics]\nWindowSize=1280x720\nNewRenderer=1\n[Sound]\nEnableAudio=1\nAudioSamples=1024\n[Controller]\nSourceP1=' + ('1' if keyboard else '2') + '\nSourceP2=0\n[KeyMap]\nTurbo=Ctrl+Tab\nToggleRenderer=Ctrl+t\nPauseDimmed=Ctrl+p\n', encoding='utf-8')
        (current / 'keybinds.ini').write_text('[player1]\nup=W\ndown=S\nleft=A\nright=D\nb=Space\ny=Left Shift\na=E\nx=Left Ctrl\nl=Q\nr=R\nstart=Return\nselect=Tab\n', encoding='utf-8')
        (current / 'update.ini').write_text('[Update]\nCheckOnStart=0\n', encoding='utf-8')
        env = os.environ.copy()
        # Rollback remains opt-in until the title-specific network soak passes.
        env['SNES_NET_MODE'] = 'rollback' if self.network.get().startswith('Rollback') else 'delay'
        env['SNES_NET_DELAY'] = '4' if env['SNES_NET_MODE'] == 'rollback' else '8'
        self.process = subprocess.Popen([str(current / EXE), '--launcher'], cwd=current, env=env)
        atomic_json(ROOT / 'running.json', {'pid': self.process.pid, 'exe': str(current / EXE)})
        self.status.set('Game opened. Use its Online / Netplay lobby to host or join.')

if __name__ == '__main__':
    Client().window.mainloop()
