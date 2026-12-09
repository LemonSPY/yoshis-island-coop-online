"""Sidekick's graphical library, sharing the terminal's command controller."""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import sys

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QMessageBox,
    QPlainTextEdit, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from library import GAMES, Library
from main import Terminal, library_lock
from paths import DATA_DIR

ART = Path(__file__).resolve().parents[1]/'art'
DESCRIPTIONS = {
    'yoshi': 'Explore the island together. Two Yoshis share one adventure.',
    'mario': 'Take Mario and Luigi through the Mushroom Kingdom together using your existing native co-op build.',
}
PLAYTEST = {
    'yoshi': 'Online lobby and save/restore tested on one PC. Latency proxy tested.',
    'mario': 'Two native instances connected through a local latency proxy.',
}
STYLE = """
QWidget {color:#eaf5f1;font-family:'Segoe UI',sans-serif;font-size:14px;}
QDialog {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #263b3c,stop:1 #121b27);}
QFrame#header,QFrame#rail,QFrame#footer {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(125,164,169,102),stop:0.36 rgba(57,87,99,155),stop:1 rgba(15,25,39,214));
    border:1px solid rgba(206,243,250,104);border-top-color:rgba(236,255,255,160);border-radius:18px;
}
QFrame#rail {border-radius:22px;}
QFrame#footer {border-radius:14px;}
QLabel#brand {font-size:21px;font-weight:750;}
QLabel#section {color:#f0f8f4;font-size:18px;font-weight:700;}
QLabel#eyebrow {color:#a9f0cb;font-size:12px;font-weight:700;}
QLabel#heroTitle {font-size:50px;font-weight:750;color:#fffaf1;}
QLabel#description {font-size:16px;color:#d4e1dc;}
QLabel#muted {color:#a3b9b2;}
QPushButton {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(231,252,255,42),stop:1 rgba(88,122,136,39));
    border:1px solid rgba(208,241,249,77);border-top-color:rgba(234,252,255,111);border-radius:12px;padding:9px 14px;font-weight:600;
}
QPushButton:hover {background:rgba(142,210,210,83);border-color:#9fd5cf;}
QPushButton:focus {border:2px solid #b7f6d7;}
QPushButton:disabled {color:#82928b;background:#202a28;border-color:#34443e;}
QPushButton#primary {color:#12251d;background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #e3fff6,stop:1 #94ddc1);border-color:#c9f6e7;font-weight:750;padding:12px 23px;}
QPushButton#primary:hover {background:#cbffe2;}
QPushButton#game {text-align:left;padding:15px 14px;font-size:16px;background:rgba(14,27,40,102);}
QPushButton#game:checked {background:rgba(126,202,190,84);border:1px solid #a9e3d4;color:#effff8;}
QComboBox,QListWidget,QPlainTextEdit {background:rgba(12,24,36,142);border:1px solid rgba(202,238,241,75);border-radius:8px;padding:8px;}
QSlider::groove:horizontal {background:#34433d;height:7px;border-radius:3px;}
QSlider::sub-page:horizontal {background:#79c69c;border-radius:3px;}
QSlider::handle:horizontal {background:#c0f3d5;width:16px;margin:-5px 0;border-radius:8px;}
QToolTip {background:#22312d;color:#effcf3;border:1px solid #6b8d7b;}
"""


class Hero(QWidget):
    def __init__(self):
        super().__init__()
        self.art = QPixmap(str(ART/'island-gateway.png'))
        self.game = 'yoshi'
        self.setMinimumHeight(485)

    def paintEvent(self,event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        from PySide6.QtGui import QPainterPath
        from PySide6.QtCore import QRectF
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()),22,22)
        painter.setClipPath(clip)
        painter.fillRect(self.rect(),QColor('#23433c' if self.game=='yoshi' else '#474034'))
        if not self.art.isNull():
            pixmap = self.art.scaled(self.size(),Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
            painter.drawPixmap((self.width()-pixmap.width())//2,(self.height()-pixmap.height())//2,pixmap)
        if self.game=='mario':
            painter.fillRect(self.rect(),QColor(128,69,31,55))
        grad = QLinearGradient(0,0,0,self.height())
        grad.setColorAt(0,QColor(9,20,19,120))
        grad.setColorAt(.37,QColor(5,17,16,18))
        grad.setColorAt(.67,QColor(9,19,18,150))
        grad.setColorAt(1,QColor(11,22,21,255))
        painter.fillRect(self.rect(),grad)
        painter.end()


class Window(QWidget):
    reported = Signal(str)

    def __init__(self,library):
        super().__init__()
        self.library = library
        self.controller = Terminal(library,lambda *parts:self.reported.emit(' '.join(map(str,parts))))
        self.entries = []
        self.setWindowTitle('Sidekick · Co-op Library')
        self.resize(1210,760)
        self.setMinimumSize(920,660)
        self.setObjectName('window')
        # Downsample and scale with interpolation to make the washed-out
        # backdrop behind the translucent panels.
        self.frost = QPixmap(str(ART/'island-gateway.png')).scaled(44,26,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22,19,22,18)
        outer.setSpacing(13)
        header = QFrame();header.setObjectName('header')
        top = QHBoxLayout(header);top.setContentsMargins(17,10,14,10)
        top.addWidget(self.label('◈   Sidekick','brand'))
        top.addStretch()
        top.addWidget(self.button('Friends',self.friends))
        top.addWidget(self.button('Settings',self.settings))
        top.addWidget(self.button('Activity',self.activity))
        outer.addWidget(header)

        content = QHBoxLayout();content.setSpacing(14)
        self.hero = Hero()
        panel = QVBoxLayout(self.hero);panel.setContentsMargins(30,27,25,28);panel.setSpacing(10)
        panel.addWidget(self.label('CO-OP  /  TWO PLAYERS','eyebrow'))
        panel.addStretch()
        self.title = self.label('','heroTitle');panel.addWidget(self.title)
        self.description = self.label('','description')
        self.description.setMaximumWidth(460)
        panel.addWidget(self.description)
        panel.addSpacing(5)
        play = QHBoxLayout()
        self.play_button = self.button('▶  Play',lambda:self.run('play'),'primary')
        play.addWidget(self.play_button)
        play.addWidget(self.button('Host',lambda:self.room('host')))
        play.addWidget(self.button('Join',lambda:self.room('join')))
        self.favorite = self.button('☆  Favorite',lambda:self.run('favorite'))
        play.addWidget(self.favorite);play.addStretch();panel.addLayout(play)
        content.addWidget(self.hero,1)

        rail = QFrame();rail.setObjectName('rail');rail.setFixedWidth(242)
        cards = QVBoxLayout(rail);cards.setContentsMargins(15,17,15,15);cards.setSpacing(9)
        cards.addWidget(self.label('Game library','section'))
        self.cards = {}
        for key,details in GAMES.items():
            card = self.button(details['title'],lambda key=key:self.run('use',key),'game')
            card.setCheckable(True);cards.addWidget(card);self.cards[key]=card
        cards.addSpacing(10)
        cards.addWidget(self.label('Playtest status','eyebrow'))
        self.playtest = self.label('','muted');cards.addWidget(self.playtest)
        cards.addStretch()
        cards.addWidget(self.button('Browse online rooms',self.browse_rooms))
        cards.addWidget(self.button('Game setup',self.setup))
        content.addWidget(rail);outer.addLayout(content,1)

        footer = QFrame();footer.setObjectName('footer')
        bottom = QHBoxLayout(footer);bottom.setContentsMargins(13,7,8,7)
        self.status = self.label('Choose a game to get started.','muted')
        bottom.addWidget(self.status,1)
        for title,command in [('Resume','resume'),('Save slots','save'),('Save and exit','exit-game')]:
            bottom.addWidget(self.button(title,lambda command=command:self.run(command)))
        outer.addWidget(footer)
        self.reported.connect(self.report)
        self.timer = QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(350)
        self.refresh()

    def paintEvent(self,event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.fillRect(self.rect(),QColor('#152329'))
        if not self.frost.isNull():
            painter.drawPixmap(self.rect(),self.frost)
        shade = QLinearGradient(0,0,self.width(),self.height())
        shade.setColorAt(0,QColor(7,32,45,155))
        shade.setColorAt(.55,QColor(9,22,38,186))
        shade.setColorAt(1,QColor(20,15,45,202))
        painter.fillRect(self.rect(),shade)

    @staticmethod
    def label(text,role):
        widget = QLabel(text)
        widget.setObjectName(role)
        widget.setTextFormat(Qt.PlainText)
        widget.setWordWrap(True)
        return widget

    @staticmethod
    def button(text,action,role=''):
        widget = QPushButton(text)
        widget.setObjectName(role)
        widget.clicked.connect(lambda checked=False:action())
        return widget

    def run(self,command,*args):
        try:
            self.controller.execute(command,list(args))
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as error:
            self.report(str(error))
        self.refresh()

    def tick(self):
        try:
            self.controller.tick()
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as error:
            self.report(str(error))
        self.refresh()

    def report(self,text):
        self.status.setText(text)
        self.entries = (self.entries+[f'{datetime.now():%H:%M}  {text}'])[-250:]
        if getattr(self,'activity_box',None) is not None:
            self.activity_box.appendPlainText(self.entries[-1])

    def refresh(self):
        game = self.controller.game
        if self.hero.game != game:
            self.hero.game = game
            self.hero.update()
        self.title.setText(GAMES[game]['title'])
        self.description.setText(DESCRIPTIONS[game])
        self.playtest.setText(PLAYTEST[game])
        favorite = game in self.library.settings.get('favorites',[])
        self.favorite.setText('★  Favorited' if favorite else '☆  Favorite')
        for key,card in self.cards.items():
            card.setChecked(key==game)
        self.play_button.setEnabled(self.controller.session is None)

    def room(self,mode):
        name,accepted = QInputDialog.getText(self,'Host room' if mode=='host' else 'Join room','Room name')
        if accepted and name.strip():
            self.run(mode,name.strip())

    def browse_rooms(self):
        self.run('rooms')
        self.activity()

    def dialog(self,title):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(475)
        layout = QVBoxLayout(dialog);layout.setContentsMargins(20,19,20,19);layout.setSpacing(11)
        layout.addWidget(self.label(title,'section'))
        return dialog,layout

    def activity(self):
        dialog,layout = self.dialog('Activity')
        dialog.resize(610,400)
        self.activity_box = QPlainTextEdit('\n'.join(self.entries))
        self.activity_box.setReadOnly(True)
        layout.addWidget(self.activity_box)
        layout.addWidget(self.button('Close',dialog.accept))
        dialog.exec()
        self.activity_box = None

    def friends(self):
        dialog,layout = self.dialog('Friends')
        layout.addWidget(self.label('Saved room shortcuts on this device.','muted'))
        listing = QListWidget();layout.addWidget(listing)
        def reload():
            listing.clear()
            for name,room in self.library.settings.get('friend_rooms',{}).items():
                from PySide6.QtWidgets import QListWidgetItem
                item = QListWidgetItem(f'{name}  ·  {room}')
                item.setData(Qt.UserRole,name)
                listing.addItem(item)
        def add():
            name,ok = QInputDialog.getText(dialog,'Add friend','Name')
            if ok and name.strip():
                room,ok = QInputDialog.getText(dialog,'Add friend','Room name')
                if ok:
                    self.run('friend-add',name,room)
                    reload()
        def act(command):
            if item := listing.currentItem():
                self.run(command,item.data(Qt.UserRole))
                if command=='friend-join':
                    dialog.accept()
                else:
                    reload()
        row = QHBoxLayout()
        row.addWidget(self.button('Add friend',add))
        row.addWidget(self.button('Remove',lambda:act('friend-remove')))
        row.addWidget(self.button('Join room',lambda:act('friend-join'),'primary'))
        layout.addLayout(row)
        reload();dialog.exec()

    def setup(self):
        dialog,layout = self.dialog('Game setup')
        def path(command,title,folder=False):
            value = QFileDialog.getExistingDirectory(dialog,title) if folder else QFileDialog.getOpenFileName(dialog,title)[0]
            if value:
                self.run(command,value)
                dialog.accept()
        layout.addWidget(self.button('Choose native game build',lambda:path('game-path','Choose the selected game’s native executable')))
        layout.addWidget(self.button('Add Yoshi ROM',lambda:path('rom','Choose your USA 1.0 Yoshi ROM')))
        layout.addWidget(self.button('Import legacy launcher folder',lambda:path('import','Choose the old launcher folder',True)))
        layout.addWidget(self.button('Game service sign-in',lambda:(self.run('sign-in'),dialog.accept())))
        layout.addWidget(self.button('Check game updates',lambda:(self.run('update'),dialog.accept())))
        dialog.exec()

    def settings(self):
        dialog,layout = self.dialog('Settings')
        settings = self.library.settings
        form = QFormLayout();layout.addLayout(form)
        delay = QSlider(Qt.Horizontal);delay.setRange(2,16);delay.setValue(settings.get('delay_frames',8))
        frames = self.label(f'{delay.value()} frames','muted')
        def change_delay():
            frames.setText(f'{delay.value()} frames')
            self.run('delay',str(delay.value()))
        delay.valueChanged.connect(lambda _:change_delay())
        delay_row = QHBoxLayout();delay_row.addWidget(delay,1);delay_row.addWidget(frames)
        delay_row.addWidget(self.button('Recommended',lambda:delay.setValue(8)))
        form.addRow('Preferred online delay',delay_row)
        form.addRow('',self.label('The native lobby may negotiate session delay.','muted'))
        device = QComboBox();device.addItems(['Xbox controller','Keyboard'])
        device.setCurrentText(settings.get('device','Xbox controller'))
        device.currentIndexChanged.connect(lambda i:self.run('device','keyboard' if i else 'xbox'))
        form.addRow('Input for next launch',device)
        for title,command,key,default in [
            ('FPS display (Yoshi)','fps','show_fps',False),
            ('Check for game updates','auto-update','auto_updates',True),
            ('Coordinate compatible live updates','live-update','live_updates',True),
        ]:
            check = QCheckBox(title)
            check.setChecked(settings.get(key,default))
            check.toggled.connect(lambda on,command=command:self.run(command,'on' if on else 'off'))
            layout.addWidget(check)
        volume = QSlider(Qt.Horizontal);volume.setRange(0,100);volume.setValue(settings.get('game_volume',100))
        volume.valueChanged.connect(lambda value:self.run('volume',str(value)))
        form.addRow('Yoshi volume',volume)
        mute = QCheckBox('Mute Yoshi')
        mute.setChecked(settings.get('game_muted',False))
        mute.toggled.connect(lambda on:self.run('mute' if on else 'unmute'))
        layout.addWidget(mute)
        layout.addWidget(self.button('Keyboard mapping',self.bindings))
        layout.addWidget(self.button('Done',dialog.accept,'primary'))
        dialog.exec()

    def bindings(self):
        from controls import ACTIONS, DEFAULTS
        from update_core import read_json
        dialog,layout = self.dialog('Yoshi keyboard mapping')
        bindings = {**DEFAULTS,**read_json(self.library.game_root('yoshi')/'userdata'/'controls.json',{}).get('bindings',{})}
        form = QFormLayout();layout.addLayout(form)
        action = QComboBox()
        for key,title in ACTIONS:
            action.addItem(title,key)
        form.addRow('Action',action)
        from PySide6.QtWidgets import QLineEdit
        key = QLineEdit(bindings[action.currentData()])
        action.currentIndexChanged.connect(lambda _:key.setText(bindings[action.currentData()]))
        form.addRow('Key',key)
        def save():
            before = list(self.entries)
            self.run('bind',action.currentData(),key.text())
            if self.entries==before:
                dialog.accept()
        layout.addWidget(self.button('Save binding',save,'primary'))
        dialog.exec()

    def closeEvent(self,event):
        if self.controller.session:
            self.report('Close the game before quitting Sidekick.')
            event.ignore()
            return
        if any(future and not future.done() for future in [self.controller.update,self.controller.room_check]):
            self.report('Wait for the network check to finish before quitting.')
            event.ignore()
            return
        self.controller.pool.shutdown(cancel_futures=True)
        event.accept()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=DATA_DIR)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1]);app.setStyleSheet(STYLE)
    try:
        library = Library(args.data)
        with library_lock(library):
            window = Window(library);window.show()
            return app.exec()
    except (OSError,ValueError,RuntimeError) as error:
        QMessageBox.warning(None,'Sidekick',str(error))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
