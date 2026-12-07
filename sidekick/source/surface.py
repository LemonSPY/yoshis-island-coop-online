"""A native child surface: the lobby and renderer share Sidekick's window."""
import ctypes
from ctypes import wintypes
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QFrame

class GameSurface(QFrame):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_NativeWindow);self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.StrongFocus);self.setStyleSheet('background:#080a0b;border:0;')
        self.pid=None;self.handles={};self.sizes={};self.error=None;self.require_ready=True
        self.user=ctypes.WinDLL('user32',use_last_error=True)
        u=self.user
        u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
        u.SetParent.argtypes=[wintypes.HWND,wintypes.HWND];u.SetParent.restype=wintypes.HWND
        u.GetParent.argtypes=[wintypes.HWND];u.GetParent.restype=wintypes.HWND
        u.GetWindowLongPtrW.argtypes=[wintypes.HWND,ctypes.c_int];u.GetWindowLongPtrW.restype=ctypes.c_ssize_t
        u.SetWindowLongPtrW.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_ssize_t];u.SetWindowLongPtrW.restype=ctypes.c_ssize_t
        u.GetClientRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        u.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
        u.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int];u.IsWindow.argtypes=[wintypes.HWND]
        u.SetFocus.argtypes=[wintypes.HWND];u.IsWindowVisible.argtypes=[wintypes.HWND]
        u.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
        u.GetPropW.argtypes=[wintypes.HWND,wintypes.LPCWSTR];u.GetPropW.restype=wintypes.HANDLE
        u.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
        self.callback_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
        u.EnumWindows.argtypes=[self.callback_type,wintypes.LPARAM]
        u.EnumChildWindows.argtypes=[wintypes.HWND,self.callback_type,wintypes.LPARAM]
        self.timer=QTimer(self);self.timer.timeout.connect(self.scan);self.timer.start(100)

    def bind(self,pid,require_ready=True):
        self.require_ready=require_ready
        if self.pid!=pid:self.detach();self.pid=pid
        self.scan()

    def scan(self):
        if not self.pid:return
        u=self.user;parent=int(self.winId());found=[]
        @self.callback_type
        def visit(hwnd,unused):
            owner=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
            if owner.value==self.pid:
                name=ctypes.create_unicode_buffer(256);u.GetClassNameW(hwnd,name,len(name))
                rect=wintypes.RECT();u.GetClientRect(hwnd,ctypes.byref(rect))
                if name.value.startswith('SDL_app') and rect.right>64 and rect.bottom>64 and (not self.require_ready or u.GetPropW(hwnd,'SidekickReady')):found.append(hwnd)
            return True
        u.EnumWindows(visit,0);u.EnumChildWindows(parent,visit,0)
        for hwnd in list(self.handles):
            if not u.IsWindow(hwnd):self.handles.pop(hwnd,None);self.sizes.pop(hwnd,None)
        for hwnd in found:
            if hwnd in self.handles:continue
            style=u.GetWindowLongPtrW(hwnd,-16);extended=u.GetWindowLongPtrW(hwnd,-20)
            u.ShowWindow(hwnd,0)
            u.SetWindowLongPtrW(hwnd,-16,(style & ~0x80cf0000)|0x40000000) # child, no popup/caption/frame
            u.SetWindowLongPtrW(hwnd,-20,extended & ~0x00040000) # no independent taskbar button
            ctypes.set_last_error(0);u.SetParent(hwnd,parent)
            code=ctypes.get_last_error()
            if u.GetParent(hwnd)!=parent:
                if not u.IsWindow(hwnd):continue # SDL's temporary GL probe window disappeared.
                u.SetWindowLongPtrW(hwnd,-16,style);u.SetWindowLongPtrW(hwnd,-20,extended)
                self.error=f'Windows could not attach the game surface ({code}). Close the game and reopen Sidekick.'
                continue
            self.handles[hwnd]=(style,extended);self.resize_children();u.ShowWindow(hwnd,5)
        self.resize_children()

    def resize_children(self):
        rect=wintypes.RECT();self.user.GetClientRect(int(self.winId()),ctypes.byref(rect))
        for hwnd in self.handles:
            # Same physical client coordinates at every Windows display scale.
            size=(rect.right,rect.bottom)
            if self.sizes.get(hwnd)!=size:
                self.user.SetWindowPos(hwnd,None,0,0,rect.right,rect.bottom,0x0034)
                self.sizes[hwnd]=size

    def in_launcher(self):
        for hwnd in reversed(self.handles):
            if self.user.IsWindowVisible(hwnd):
                title=ctypes.create_unicode_buffer(512);self.user.GetWindowTextW(hwnd,title,len(title))
                return 'Launcher' in title.value
        return False

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'user'):self.resize_children()

    def focusInEvent(self,event):
        super().focusInEvent(event)
        for hwnd in reversed(self.handles):
            if self.user.IsWindowVisible(hwnd):self.user.SetFocus(hwnd);break

    def detach(self):
        for hwnd,(style,extended) in self.handles.items():
            if self.user.IsWindow(hwnd):
                self.user.ShowWindow(hwnd,0);self.user.SetParent(hwnd,None)
                self.user.SetWindowLongPtrW(hwnd,-16,style);self.user.SetWindowLongPtrW(hwnd,-20,extended)
        self.handles={};self.sizes={};self.pid=None
