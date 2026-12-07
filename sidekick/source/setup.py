import base64
import os
from pathlib import Path
import shutil
import subprocess
import sys
import winreg
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QCheckBox,QProgressBar,QMessageBox
from library import APP_VERSION
from paths import APP_DIR,ASSETS

UNINSTALL_KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\Sidekick'

def register_install(target):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,UNINSTALL_KEY) as key:
        values={'DisplayName':'Sidekick','DisplayVersion':APP_VERSION,'Publisher':'Sidekick Community',
                'InstallLocation':str(APP_DIR),'DisplayIcon':str(target),
                'UninstallString':'"'+str(target)+'" --uninstall'}
        for name,value in values.items():winreg.SetValueEx(key,name,0,winreg.REG_SZ,value)
        for name in ['NoModify','NoRepair']:winreg.SetValueEx(key,name,0,winreg.REG_DWORD,1)

def uninstall(library):
    if QMessageBox.question(None,'Uninstall Sidekick','Remove Sidekick and its shortcuts? Your games, ROMs and saves will be kept.')!=QMessageBox.Yes:return 1
    from session import Session
    existing=Session.adopt(library)
    if existing and existing.process.poll() is None:
        QMessageBox.information(None,'Sidekick','Close the game and Sidekick before uninstalling.');return 1
    import tempfile
    helper=Path(tempfile.mkdtemp(prefix='Sidekick-uninstall-'))/'remove.exe'
    shutil.copy2(sys.executable,helper)
    subprocess.Popen([str(helper),'--remove-installed',str(APP_DIR)],creationflags=subprocess.CREATE_NO_WINDOW)
    return 0

def remove_installed(path):
    # The helper removes only known application files in the per-user install.
    # Game data and unrelated files are never recursively removed.
    import time
    target=Path(path).resolve()
    if target!=APP_DIR.resolve():raise ValueError('Invalid uninstall location')
    for name in ['Sidekick.exe','Sidekick.previous.exe','Sidekick.pending.exe']:
        deadline=time.monotonic()+30
        while True:
            try:(target/name).unlink(missing_ok=True);break
            except PermissionError:
                if time.monotonic()>deadline:raise
                time.sleep(.3)
    for link in [Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Sidekick.lnk',Path.home()/'Desktop/Sidekick.lnk']:
        link.unlink(missing_ok=True)
    for name in [UNINSTALL_KEY,r'Software\Sidekick']:
        try:winreg.DeleteKey(winreg.HKEY_CURRENT_USER,name)
        except FileNotFoundError:pass
    try:target.rmdir()
    except OSError:pass

def shortcuts(target):
    locations=[Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Sidekick.lnk']
    desktop=Path.home()/'Desktop'
    if desktop.is_dir():locations.append(desktop/'Sidekick.lnk')
    def quote(value):return "'"+str(value).replace("'","''")+"'"
    script="$links=New-Object -ComObject WScript.Shell\n"
    for location in locations:
        location.parent.mkdir(parents=True,exist_ok=True)
        script+=f'$link=$links.CreateShortcut({quote(location)})\n$link.TargetPath={quote(target)}\n$link.WorkingDirectory={quote(target.parent)}\n$link.Save()\n'
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(script.encode('utf-16le')).decode()],check=True,creationflags=subprocess.CREATE_NO_WINDOW)

class Setup(QDialog):
    def __init__(self,library):
        super().__init__();self.library=library;self.setWindowTitle('Install Sidekick');self.setWindowIcon(QIcon(str(ASSETS/'sidekick.svg')));self.setFixedSize(650,560)
        layout=QVBoxLayout(self);layout.setContentsMargins(40,36,40,32);layout.setSpacing(18)
        icon=QLabel();icon.setPixmap(QIcon(str(ASSETS/'sidekick.svg')).pixmap(64,64));layout.addWidget(icon)
        title=QLabel('Meet your Sidekick.');title.setObjectName('title');layout.addWidget(title)
        text=QLabel('Your co-op games, one library.\nAutomatic updates. A team that stays together.');text.setStyleSheet('font-size:17px;color:#aab4bf;');layout.addWidget(text)
        self.details=QLabel('Installs for your Windows account.\n'+str(APP_DIR));self.details.setWordWrap(True);self.details.setObjectName('muted');layout.addWidget(self.details)
        self.migrate=QCheckBox('Bring over my existing Yoshi game and saves');self.migrate.setChecked(True);layout.addWidget(self.migrate)
        note=QLabel('Your ROMs and saves stay on this PC. No ROMs are included.');note.setObjectName('muted');layout.addWidget(note);layout.addStretch()
        self.bar=QProgressBar();self.bar.setRange(0,1);self.bar.setTextVisible(False);layout.addWidget(self.bar)
        row=QHBoxLayout();cancel=QPushButton('Not now');cancel.clicked.connect(self.reject);row.addWidget(cancel);row.addStretch();self.install=QPushButton('Install Sidekick');self.install.setObjectName('primary');self.install.clicked.connect(self.perform);row.addWidget(self.install);layout.addLayout(row)
    def perform(self):
        try:
            if not getattr(sys,'frozen',False):raise ValueError('Run the packaged Sidekick Setup executable to install.')
            APP_DIR.mkdir(parents=True,exist_ok=True);target=APP_DIR/'Sidekick.exe'
            if Path(sys.executable).resolve()!=target.resolve():
                staged=APP_DIR/'Sidekick.pending.exe';shutil.copy2(sys.executable,staged);os.replace(staged,target)
            self.bar.setValue(1);shortcuts(target);register_install(target)
            if self.migrate.isChecked():
                candidates=[Path(sys.executable).parent,Path.home()/'Downloads']
                for candidate in candidates:
                    if self.library.import_legacy(candidate):break
            self.library.settings.update(installed=True,auto_updates=True,live_updates=True);self.library.save_settings()
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Sidekick') as key:winreg.SetValueEx(key,'InstallPath',0,winreg.REG_SZ,str(APP_DIR))
            subprocess.Popen([str(target),'--installed'],cwd=APP_DIR)
            self.accept()
        except Exception as error:self.details.setText('Installation could not finish: '+str(error))
