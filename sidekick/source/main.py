import hashlib
import json
import os
from pathlib import Path
import sys
from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer,QLocalSocket
from PySide6.QtWidgets import QApplication,QMessageBox
from paths import APP_DIR,DATA_DIR
from library import Library
from theme import STYLE

def main():
    if len(sys.argv)==3 and sys.argv[1]=='--remove-installed':
        from setup import remove_installed
        remove_installed(sys.argv[2]);return 0
    if len(sys.argv)==3 and sys.argv[1]=='--apply-client-update':
        from client_update import apply_client_update
        apply_client_update(sys.argv[2]);return 0
    library=Library(DATA_DIR)
    if '--diagnose' in sys.argv:
        from diagnostics import run_diagnostics
        run_diagnostics(library.game_root('yoshi'));return 0
    app=QApplication(sys.argv);app.setApplicationName('Sidekick');app.setStyle('Fusion');app.setStyleSheet(STYLE)
    if '--uninstall' in sys.argv:
        from setup import uninstall
        return uninstall(library)
    setup='--setup' in sys.argv or (getattr(sys,'frozen',False) and '--installed' not in sys.argv and Path(sys.executable).parent.resolve()!=APP_DIR.resolve())
    if setup:
        from setup import Setup
        return 0 if Setup(library).exec() else 1
    identity='Sidekick-'+hashlib.sha256(str(DATA_DIR).encode()).hexdigest()[:20]
    peer=QLocalSocket();peer.connectToServer(identity)
    if peer.waitForConnected(300):peer.write(b'show');peer.waitForBytesWritten(300);return 0
    QLocalServer.removeServer(identity);server=QLocalServer();server.listen(identity)
    from ui import Launcher
    window=Launcher(library)
    def incoming():
        socket=server.nextPendingConnection()
        if socket:socket.disconnectFromServer()
        window.showNormal();window.raise_();window.activateWindow()
    server.newConnection.connect(incoming)
    window.show()
    return app.exec()

if __name__=='__main__':
    try:sys.exit(main())
    except Exception:
        import traceback
        DATA_DIR.mkdir(parents=True,exist_ok=True)
        (DATA_DIR/'launcher-error.log').write_text(traceback.format_exc(),encoding='utf-8')
        raise
