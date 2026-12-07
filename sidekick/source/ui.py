import json
import os
from pathlib import Path
import subprocess
import sys
import time
from PySide6.QtCore import Qt,QThread,Signal,QTimer,QRectF,QSize
from PySide6.QtGui import QPainter,QColor,QLinearGradient,QPen,QFont,QIcon,QKeySequence
from PySide6.QtWidgets import (QMainWindow,QWidget,QFrame,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,
    QStackedWidget,QFileDialog,QMessageBox,QComboBox,QCheckBox,QProgressBar,QTextEdit,QDialog,
    QGridLayout,QDialogButtonBox,QSystemTrayIcon,QMenu,QScrollArea,QSlider)
from controls import ACTIONS,DEFAULTS,validate
from library import GAMES,APP_VERSION,STATE_ABI
from session import Session
from paths import ASSETS,APP_DIR
from update_core import read_json,atomic_json
from client_update import prepare_client_update,launch_client_update

def label(text,kind=None):
    value=QLabel(text)
    if kind:value.setObjectName(kind)
    return value

class Worker(QThread):
    progress=Signal(str);done=Signal(object);failed=Signal(str)
    def __init__(self,fn):super().__init__();self.fn=fn
    def run(self):
        try:self.done.emit(self.fn(self.progress.emit))
        except Exception as error:self.failed.emit(str(error))

class Hero(QWidget):
    def __init__(self):super().__init__();self.game='yoshi';self.setMinimumHeight(270)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        r=self.rect();g=QLinearGradient(0,0,r.width(),r.height())
        g.setColorAt(0,QColor('#26352c' if self.game=='yoshi' else '#2c2843'));g.setColorAt(1,QColor('#17221f' if self.game=='yoshi' else '#171d2c'))
        p.setPen(Qt.NoPen);p.setBrush(g);p.drawRoundedRect(r,14,14)
        p.setPen(QColor('#bac8af'));p.setFont(QFont('Segoe UI',10,QFont.DemiBold));p.drawText(30,43,'PLAY TOGETHER')
        p.setPen(QColor('#f2f6ec'));p.setFont(QFont('Segoe UI',29,QFont.Bold));p.drawText(30,103,GAMES[self.game]['title'])
        p.setPen(QColor('#acbaaf'));p.setFont(QFont('Segoe UI',12));p.drawText(32,138,GAMES[self.game]['subtitle'])
        p.setPen(QColor('#b8f34b' if self.game=='yoshi' else '#b8aaff'));p.setFont(QFont('Segoe UI',9,QFont.DemiBold));p.drawText(32,213,GAMES[self.game]['tag']+'   /   YOUR LIBRARY')
        # Original vector landscape: paired player markers on a shared path.
        x=r.width()-250;y=135
        p.setPen(QPen(QColor('#40564a' if self.game=='yoshi' else '#484264'),1))
        for i in range(5):p.drawEllipse(QRectF(x-50-i*20,y-65-i*8,170+i*40,170+i*16))
        p.setPen(Qt.NoPen);p.setBrush(QColor('#344a36' if self.game=='yoshi' else '#393153'));p.drawRoundedRect(QRectF(x-28,y+59,210,39),16,16)
        for dx,color in [(0,'#b8f34b'),(90,'#d0c7ff')]:
            p.setBrush(QColor(color));p.drawRoundedRect(QRectF(x+dx,y-12,56,75),20,20);p.drawEllipse(QRectF(x+dx+4,y-41,48,48))
            p.setBrush(QColor('#1b2920'));p.drawRoundedRect(QRectF(x+dx+13,y-23,31,12),5,5)
            p.setBrush(QColor('#101913'));p.drawRoundedRect(QRectF(x+dx-4,y+48,28,17),6,6);p.drawRoundedRect(QRectF(x+dx+32,y+48,28,17),6,6)
        p.end()

class BindButton(QPushButton):
    captured=Signal(str)
    def __init__(self,key):super().__init__(key);self.waiting=False;self.clicked.connect(self.capture)
    def capture(self):self.waiting=True;self.setText('Press a key…');self.setFocus()
    def keyPressEvent(self,event):
        if not self.waiting:return super().keyPressEvent(event)
        if event.key()==Qt.Key_Escape:self.waiting=False;self.captured.emit('');return
        special={Qt.Key_Space:'Space',Qt.Key_Return:'Return',Qt.Key_Enter:'Keypad Enter',Qt.Key_Tab:'Tab',Qt.Key_Shift:'Left Shift',Qt.Key_Control:'Left Ctrl',Qt.Key_Up:'Up',Qt.Key_Down:'Down',Qt.Key_Left:'Left',Qt.Key_Right:'Right'}
        if event.key()==Qt.Key_Shift and event.nativeScanCode()==54:key='Right Shift'
        elif event.key()==Qt.Key_Control and event.nativeScanCode() in (285,57373):key='Right Ctrl'
        else:key=special.get(event.key(),QKeySequence(event.key()).toString())
        self.waiting=False;self.captured.emit(key)

class ControlsDialog(QDialog):
    def __init__(self,library,parent):
        super().__init__(parent);self.setWindowTitle('Keyboard controls');self.resize(480,600);self.library=library
        self.path=library.game_root('yoshi')/'userdata'/'controls.json';self.values=read_json(self.path,{}).get('bindings',dict(DEFAULTS)).copy()
        layout=QVBoxLayout(self);layout.addWidget(label('Make it yours.','title'));layout.addWidget(label('Click a key, then press its replacement. Changes apply next launch.','muted'))
        grid=QGridLayout();self.buttons={}
        for row,(action,title) in enumerate(ACTIONS):
            grid.addWidget(label(title),row,0);button=BindButton(self.values[action]);self.buttons[action]=button
            button.captured.connect(lambda key,a=action:self.bind(a,key));grid.addWidget(button,row,1)
        layout.addLayout(grid);self.hint=label('Each PC controls its own player.','muted');layout.addWidget(self.hint)
        defaults=QPushButton('Reset defaults');defaults.clicked.connect(self.reset);layout.addWidget(defaults)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);buttons.accepted.connect(self.save);buttons.rejected.connect(self.reject);layout.addWidget(buttons)
    def bind(self,action,key):
        if key:self.values[action]=key
        self.buttons[action].setText(self.values[action])
    def reset(self):
        self.values=dict(DEFAULTS)
        for action,button in self.buttons.items():button.setText(self.values[action])
    def save(self):
        try:validate(self.values)
        except ValueError as error:self.hint.setText(str(error));return
        atomic_json(self.path,{'bindings':self.values,'device':self.library.settings.get('device','Xbox controller')});self.accept()

class Launcher(QMainWindow):
    def __init__(self,library):
        super().__init__();self.library=library;self.selected='yoshi';self.session=Session.adopt(library);self.worker=None;self.staged=None;self.app_update=None;self.quitting=False
        self.setWindowTitle('Sidekick');self.setWindowIcon(QIcon(str(ASSETS/'sidekick.svg')));self.resize(1210,800);self.setMinimumSize(1020,700)
        root=QWidget();self.setCentralWidget(root);shell=QHBoxLayout(root);shell.setContentsMargins(0,0,0,0);shell.setSpacing(0)
        side=QFrame();side.setObjectName('sidebar');side.setFixedWidth(214);sl=QVBoxLayout(side);sl.setContentsMargins(18,28,18,24)
        brand=QHBoxLayout();logo=QLabel();logo.setPixmap(QIcon(str(ASSETS/'sidekick.svg')).pixmap(34,34));brand.addWidget(logo);brand.addWidget(label('Sidekick','brand'));brand.addStretch();sl.addLayout(brand);sl.addSpacing(40)
        self.nav=[]
        for i,text in enumerate(['Library','Activity','Settings']):
            b=QPushButton(text);b.setObjectName('nav');b.setCheckable(True);b.clicked.connect(lambda checked=False,n=i:self.page(n));sl.addWidget(b);self.nav.append(b)
        sl.addSpacing(32);sl.addWidget(label('YOUR GAMES','caption'));sl.addSpacing(8);self.game_buttons={}
        for game,info in GAMES.items():
            b=QPushButton(('◈  ' if game=='yoshi' else '◇  ')+info['title']);b.setObjectName('gameNav');b.setCheckable(True);b.clicked.connect(lambda checked=False,g=game:self.select_game(g));sl.addWidget(b);self.game_buttons[game]=b
        sl.addStretch();sl.addWidget(label('●  AUTOMATIC UPDATES','caption'));sl.addSpacing(6);sl.addWidget(label('Sidekick '+APP_VERSION,'muted'));shell.addWidget(side)
        self.stack=QStackedWidget();shell.addWidget(self.stack,1)
        self.build_library();self.build_activity();self.build_settings();self.build_play();self.page(0);self.select_game('yoshi')
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(500)
        self.auto_timer=QTimer(self);self.auto_timer.timeout.connect(lambda:self.check_updates(True));self.auto_timer.start(60000)
        self.tray=QSystemTrayIcon(self.windowIcon(),self);self.tray.setToolTip('Sidekick · keeping your team up to date')
        menu=QMenu();menu.addAction('Open Sidekick',self.show);menu.addAction('Quit Sidekick',self.quit_requested);self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.show() if reason==QSystemTrayIcon.Trigger else None);self.tray.show()
        QTimer.singleShot(1700,lambda:self.check_updates(True))
        if self.session and self.session.process.poll() is None:self.open_session()

    def build_play(self):
        from surface import GameSurface
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        bar=QHBoxLayout();bar.setContentsMargins(18,12,18,12)
        back=QPushButton('‹  Library');back.clicked.connect(lambda:self.page(0));bar.addWidget(back)
        self.play_state=label('Opening…','muted');self.play_state.setMaximumWidth(150);bar.addWidget(self.play_state);bar.addStretch()
        self.play_title=label('Play together');self.play_title.hide()
        states=QPushButton('Save / Load');states.clicked.connect(lambda:self.game_command('states'));bar.addWidget(states)
        online=QPushButton('Online');online.clicked.connect(self.online_panel);bar.addWidget(online)
        leave=QPushButton('Exit game');leave.clicked.connect(self.exit_game);bar.addWidget(leave)
        self.expand=QPushButton('Fullscreen');self.expand.clicked.connect(self.toggle_fullscreen);bar.addWidget(self.expand)
        layout.addLayout(bar);self.surface=GameSurface();layout.addWidget(self.surface,1);self.stack.addWidget(page)
        audio=QHBoxLayout();audio.setContentsMargins(18,6,18,8);audio.addStretch()
        self.mute=QCheckBox('Mute');self.mute.setChecked(self.library.settings.get('game_muted',False));audio.addWidget(self.mute)
        self.volume_slider=QSlider(Qt.Horizontal);self.volume_slider.setRange(0,100);self.volume_slider.setFixedWidth(160);self.volume_slider.setToolTip('Game volume')
        self.volume_slider.setValue(max(0,min(100,int(self.library.settings.get('game_volume',100)))));audio.addWidget(self.volume_slider)
        self.volume_label=label(str(self.volume_slider.value())+'%','muted');self.volume_label.setFixedWidth(42);audio.addWidget(self.volume_label);layout.addLayout(audio)
        self.volume_timer=QTimer(self);self.volume_timer.setSingleShot(True);self.volume_timer.timeout.connect(self.apply_volume)
        self.volume_slider.valueChanged.connect(lambda value:(self.volume_label.setText(str(value)+'%'),self.volume_timer.start(120)))
        self.mute.toggled.connect(lambda muted:self.apply_volume())

    def apply_volume(self):
        value=self.volume_slider.value();muted=self.mute.isChecked()
        self.library.settings.update(game_volume=value,game_muted=muted);self.library.save_settings()
        if self.session:self.session.set_volume(0 if muted else value)

    def toggle_fullscreen(self):
        if self.isFullScreen():self.showNormal();self.expand.setText('Fullscreen')
        else:self.showFullScreen();self.expand.setText('Windowed')

    def open_session(self):
        self.play_title.setText(GAMES[self.session.game]['title']);self.page(3)
        self.surface.bind(self.session.process.pid,self.session.game=='yoshi');self.surface.setFocus()

    def game_command(self,action):
        if not self.session:return
        try:self.session.command(action);self.log('Asking the game to '+{'states':'open save slots','exit':'save and exit','lobby':'save and return to online rooms'}[action]+'…')
        except Exception as error:self.error(str(error))

    def exit_game(self):
        if not self.session:return
        text='Close the game lobby?' if self.surface.in_launcher() else 'Save a resume checkpoint and exit the game? If you are online, this leaves the current match.'
        answer=QMessageBox.question(self,'Save and exit',text)
        if answer==QMessageBox.Yes:self.game_command('exit')

    def resume_saved(self):
        try:
            if self.session and self.session.process.poll() is None:self.open_session();return
            path=Path(self.library.settings.get('last_exit_checkpoint',''))
            if not path.is_file() or not path.resolve().is_relative_to((self.library.game_root('yoshi')/'checkpoints').resolve()):raise ValueError('No saved exit checkpoint is available.')
            self.session=Session(self.library,'yoshi');self.session.launch(local_resume=path);self.open_session();self.refresh()
        except Exception as error:self.error(str(error))

    def online_panel(self):
        self.online_dialog=QDialog(self);dialog=self.online_dialog;dialog.setWindowTitle('Sidekick · Online');dialog.resize(640,480)
        layout=QVBoxLayout(dialog);layout.addWidget(label('Online','title'))
        layout.addWidget(label('Browse rooms while your game keeps running.','muted'))
        self.room_report=QTextEdit();self.room_report.setReadOnly(True);self.room_report.setPlainText('Press Refresh rooms to check the online service.');layout.addWidget(self.room_report)
        row=QHBoxLayout();refresh=QPushButton('Refresh rooms');row.addWidget(refresh)
        lobby=QPushButton('Open online lobby');row.addWidget(lobby);close=QPushButton('Back to game');close.clicked.connect(dialog.accept);row.addWidget(close);layout.addLayout(row)
        def show_rooms(result):
            data=result[0];connection='Connected' if data.get('welcomed') else data.get('error') or 'Not connected'
            lines=['Connection: '+connection,'']
            rooms=[room for room in data.get('rooms',[]) if room.get('game_id')=='Yoshi Island Co-op']
            for room in rooms:lines.append(f"{room.get('name','Room')}  ·  {room.get('players',0)}/{room.get('capacity',2)}  ·  {room.get('build','?')}"+('  ✓' if room.get('compatible') else ''))
            if not rooms:lines.append('No rooms are listed. Your friend must leave their hosted waiting room open.')
            self.room_report.setPlainText('\n'.join(lines))
        def refresh_rooms():
            if self.busy():self.room_report.setPlainText('Finishing the current update or connection check…');return
            from diagnostics import run_diagnostics
            self.room_report.setPlainText('Checking rooms…');self.worker=Worker(lambda progress:run_diagnostics(self.library.game_root('yoshi')))
            self.worker.done.connect(show_rooms);self.worker.failed.connect(lambda error:self.room_report.setPlainText(error));self.worker.start()
        def open_lobby():
            if self.surface.in_launcher() or QMessageBox.question(dialog,'Open online lobby','Save a checkpoint and leave this game to host or join an online room? The host can carry this checkpoint into the new match.')==QMessageBox.Yes:
                self.game_command('lobby');dialog.accept()
        refresh.clicked.connect(refresh_rooms);lobby.clicked.connect(open_lobby);refresh_rooms();dialog.exec()
        if self.session:self.surface.setFocus()

    def page(self,index):
        self.stack.setCurrentIndex(index)
        for i,b in enumerate(self.nav):b.setChecked(i==index)
    def build_library(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(34,28,34,26);layout.setSpacing(18)
        top=QHBoxLayout();top.addWidget(label('Library','title'));top.addStretch();top.addWidget(label('YOUR SPACE TO PLAY','caption'));layout.addLayout(top)
        self.hero=Hero();layout.addWidget(self.hero)
        actions=QHBoxLayout();self.play_button=QPushButton('▶  Play together');self.play_button.setObjectName('primary');self.play_button.clicked.connect(self.play);actions.addWidget(self.play_button)
        self.rom_button=QPushButton('Add ROM');self.rom_button.clicked.connect(self.add_rom);actions.addWidget(self.rom_button)
        controls=QPushButton('Controls');controls.clicked.connect(lambda:ControlsDialog(self.library,self).exec());actions.addWidget(controls);actions.addStretch();layout.addLayout(actions)
        self.resume_button=QPushButton('Resume saved state');self.resume_button.clicked.connect(self.resume_saved);actions.insertWidget(2,self.resume_button)
        info=QHBoxLayout();self.version_label=self.info_card(info,'INSTALLED VERSION','—');self.session_label=self.info_card(info,'SESSION','Ready when you are');self.updates_label=self.info_card(info,'UPDATES','Automatic');layout.addLayout(info)
        activity=QFrame();activity.setObjectName('card');al=QVBoxLayout(activity);al.setContentsMargins(20,18,20,18);al.addWidget(label('Up next','caption'))
        self.status=label('Sidekick keeps your library and your team on the same version.');self.status.setWordWrap(True);al.addWidget(self.status);self.progress=QProgressBar();self.progress.setRange(0,1);self.progress.setValue(0);self.progress.setTextVisible(False);al.addWidget(self.progress)
        self.update_button=QPushButton('Check for updates');self.update_button.clicked.connect(lambda:self.check_updates(False));al.addWidget(self.update_button,0,Qt.AlignLeft);layout.addWidget(activity);layout.addStretch()
        self.stack.addWidget(page)
    def info_card(self,row,title,value):
        card=QFrame();card.setObjectName('card');cl=QVBoxLayout(card);cl.setContentsMargins(18,15,18,15);cl.addWidget(label(title,'caption'));item=label(value);cl.addWidget(item);row.addWidget(card);return item
    def build_activity(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(34,30,34,30);layout.addWidget(label('Activity','title'));layout.addWidget(label('Downloads, checkpoints and session recovery.','muted'));self.activity=QTextEdit();self.activity.setReadOnly(True);layout.addWidget(self.activity);self.stack.addWidget(page)
    def build_settings(self):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(34,30,34,30);layout.setSpacing(18);layout.addWidget(label('Settings','title'))
        layout.addWidget(label('Input device','caption'));self.device=QComboBox();self.device.addItems(['Xbox controller','Keyboard']);self.device.setCurrentText(self.library.settings.get('device','Xbox controller'));self.device.currentTextChanged.connect(lambda value:self.setting('device',value));layout.addWidget(self.device)
        for key,title,default in [('auto_updates','Automatically download and install updates',True),('live_updates','Coordinate compatible updates while playing',True),('preview','Receive preview builds',True)]:
            box=QCheckBox(title);box.setChecked(self.library.settings.get(key,default));box.toggled.connect(lambda value,k=key:self.setting(k,value));layout.addWidget(box)
        text=label('During a compatible online update, Sidekick waits for both players, secures a shared checkpoint, then reconnects the team. Incompatible updates wait until the game closes.');text.setWordWrap(True);layout.addWidget(text)
        diagnostics=QPushButton('Check online connection');diagnostics.clicked.connect(self.diagnose);layout.addWidget(diagnostics,0,Qt.AlignLeft)
        import_old=QPushButton('Import an existing Yoshi client folder');import_old.clicked.connect(self.import_legacy);layout.addWidget(import_old,0,Qt.AlignLeft)
        add_mario=QPushButton('Add Super Mario World');add_mario.clicked.connect(self.add_mario);layout.addWidget(add_mario,0,Qt.AlignLeft)
        open_data=QPushButton('Open saves and settings');open_data.clicked.connect(lambda:os.startfile(self.library.root));layout.addWidget(open_data,0,Qt.AlignLeft);layout.addStretch();self.stack.addWidget(page)
    def setting(self,key,value):self.library.settings[key]=value;self.library.save_settings()
    def log(self,text):self.activity.append(time.strftime('%H:%M')+'  '+text);self.status.setText(text)
    def refresh(self):
        self.resume_button.setVisible(self.selected=='yoshi' and bool(self.library.settings.get('last_exit_checkpoint')))
        current=self.library.current(self.selected);self.version_label.setText(current.name if current and self.selected=='yoshi' else ('Connected local build' if current else 'Not installed'))
        self.rom_button.setVisible(self.selected=='yoshi' and not self.library.rom('yoshi').exists())
        self.play_button.setText('Return to game' if self.session and self.session.process and self.session.process.poll() is None else ('▶  Play together' if self.selected=='yoshi' else '▶  Play local co-op'))
    def select_game(self,game):
        self.selected=game;self.hero.game=game;self.hero.update();self.page(0)
        for key,b in self.game_buttons.items():b.setChecked(key==game)
        self.refresh()
    def add_rom(self):
        path,_=QFileDialog.getOpenFileName(self,'Your USA 1.0 Yoshi’s Island ROM','','SNES ROM (*.sfc *.smc)')
        if path:
            try:self.library.import_rom('yoshi',path);self.log('ROM verified and stored on this PC.');self.refresh()
            except Exception as error:self.error(str(error))
    def add_mario(self):
        path,_=QFileDialog.getOpenFileName(self,'Choose your Mario co-op executable','','Windows game (*.exe)')
        if path:self.setting('mario_exe',path);self.select_game('mario');self.log('Super Mario World added as a local game. Online update support needs its own game adapter.')
    def import_legacy(self):
        path=QFileDialog.getExistingDirectory(self,'Choose the folder containing your old Yoshi client')
        if path:
            try:
                if not self.library.import_legacy(path):raise ValueError('No installed Yoshi client was found in that folder.')
                self.log('Imported your game, controls, saved sign-in and progress.');self.refresh()
            except Exception as error:self.error(str(error))
    def play(self):
        try:
            if self.busy():self.log('Finishing the current update check before launching.');return
            if self.session and self.session.process and self.session.process.poll() is None:
                self.open_session();return
            if not self.library.current(self.selected):
                if self.selected=='mario':self.add_mario()
                else:self.check_updates(False)
                return
            if self.selected=='yoshi' and not self.library.rom('yoshi').exists():self.add_rom();return
            self.session=Session(self.library,self.selected);self.session.launch();self.open_session();self.log('Opening '+GAMES[self.selected]['title']+'…');self.refresh()
        except Exception as error:self.error(str(error))
    def busy(self):return self.worker is not None and self.worker.isRunning()
    def check_updates(self,automatic=False):
        if self.busy() or (automatic and not self.library.settings.get('auto_updates',True)):return
        if self.library.settings.get('migration_pending'):
            self.log('Your existing game is still running. Sidekick will import it when you finish.');return
        def work(progress):
            progress('Checking for updates…');manifest=self.library.latest();current=self.library.current('yoshi')
            from library import newer
            app_asset=manifest['assets'].get('Sidekick.exe')
            prepared=prepare_client_update(APP_DIR,app_asset) if app_asset and newer(app_asset.get('version',APP_VERSION),APP_VERSION) else None
            archive=None if current and not newer(manifest['version'],current.name) else self.library.stage(manifest,progress)
            return manifest,archive,prepared
        self.progress.setRange(0,0);self.worker=Worker(work);self.worker.progress.connect(self.log);self.worker.done.connect(self.updated);self.worker.failed.connect(self.update_error);self.worker.start()
        self.play_button.setEnabled(False)
    def updated(self,result):
        self.play_button.setEnabled(True)
        self.progress.setRange(0,1);self.progress.setValue(1);manifest,archive,prepared=result;self.app_update=prepared
        try:
            if archive:
                running=self.session and self.session.process and self.session.process.poll() is None
                if running:
                    if self.library.settings.get('live_updates',True) and self.session.offer(manifest,archive):self.log('Update downloaded. Waiting for your team before securing a checkpoint…')
                    else:self.staged=(manifest,archive);self.log('Update downloaded. It will install after the game closes.')
                else:self.library.activate(manifest,archive);self.log('Your library is up to date. Ready to play.')
            else:self.log('You’re up to date.')
            self.refresh();self.maybe_restart_client()
        except Exception as error:self.error(str(error))
    def update_error(self,text):self.progress.setRange(0,1);self.play_button.setEnabled(True);self.log('Update could not finish. Your installed game is unchanged. '+text)
    def maybe_restart_client(self):
        if self.app_update:
            if self.busy() or (self.session and self.session.control_pending):QTimer.singleShot(300,self.maybe_restart_client);return
            if self.session:self.session.persist()
            self.surface.detach()
            launch_client_update(self.app_update);self.app_update=None;self.quitting=True;self.close()
    def tick(self):
        migration=self.library.settings.get('migration_pending')
        if migration and not self.busy():
            try:
                if self.library.import_legacy(migration):self.log('Your game, controls and saved progress have been imported.');self.refresh();self.check_updates(True)
            except Exception as error:self.log('Import waiting: '+str(error))
        if not self.session:return
        try:
            try:result=self.session.command_result()
            except Exception as error:self.log(str(error));result=None
            if result:
                messages={'states-open':'Choose a slot, then Save or Load in the game. Online saves are managed by the host.','host-only':'Only the host can manage shared online save states.','close-menu-first':'Close the current game menu before opening save slots.','update-busy':'The game is securing an update checkpoint. Try again when it finishes.','save-failed':'The resume checkpoint could not be saved. Your previous checkpoint is retained.','saved-exit':'Resume checkpoint saved. Closing the game…','saved-lobby':'Resume checkpoint saved. Opening online rooms…','online-open':'Online rooms opened.'}
                self.log(messages.get(result,result))
                if result=='states-open':self.surface.setFocus()
                elif result in ('host-only','close-menu-first','save-failed','update-busy'):QMessageBox.information(self,'Sidekick',messages[result])
            status=self.session.poll();phase=status.get('phase','playing')
            if self.session.process.poll() is None:self.surface.bind(self.session.process.pid,self.session.game=='yoshi')
            self.play_state.setText(self.session_label.text())
            if self.staged and phase=='playing' and self.library.settings.get('live_updates',True) and self.session.offer(*self.staged):
                self.staged=None;self.log('Update prepared. Waiting for both players before saving the team checkpoint…')
            self.session_label.setText({'playing':'Playing together','waiting-team':'Waiting for teammate','checkpoint':'Saving checkpoint','restart-approved':'Installing update','reconnecting':'Reconnecting team','resuming':'Restoring checkpoint','stopped':'Ready when you are'}.get(phase,phase.replace('-',' ').capitalize()))
            if phase=='stopped':
                action=read_json(self.session.folder/'control-result.json',{}).get('result')
                if read_json(self.session.folder/'lobby-return.json',{}).get('saved'):action='saved-lobby'
                checkpoint=self.session.exit_checkpoint() if action in ('saved-exit','saved-lobby') else None
                self.surface.detach();self.page(0)
                self.session=None
                if self.staged:self.library.activate(*self.staged);self.staged=None;self.log('Update installed. Ready for next time.')
                if action=='saved-lobby' and checkpoint:
                    self.session=Session(self.library,'yoshi');self.session.launch(online_checkpoint=checkpoint);self.open_session()
                self.maybe_restart_client();self.refresh()
            elif phase=='reconnecting':self.log(status['message'])
        except Exception as error:self.error(str(error));self.session=None
    def diagnose(self):
        if self.busy():return
        from diagnostics import run_diagnostics
        self.worker=Worker(lambda progress:run_diagnostics(self.library.game_root('yoshi')))
        self.worker.done.connect(lambda result:self.log('Connection report saved: '+str(result[1])));self.worker.failed.connect(self.error);self.worker.start();self.page(1)
    def error(self,text):self.log(text);QMessageBox.warning(self,'Sidekick',text)
    def quit_requested(self):
        if self.session and self.session.process and self.session.process.poll() is None:
            self.hide();self.tray.showMessage('Sidekick is still running','It stays in the tray while your game is open.');return
        self.quitting=True;self.close()
    def closeEvent(self,event):
        if not self.quitting and self.session and self.session.process and self.session.process.poll() is None:event.ignore();self.hide();return
        if self.busy():event.ignore();self.hide();return
        self.surface.detach();self.tray.hide();event.accept()
