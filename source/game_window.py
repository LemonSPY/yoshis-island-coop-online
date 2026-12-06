"""Bring this client's existing game window forward without launching twice."""
import ctypes
from ctypes import wintypes

def show_game_window(pid):
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    user.SetForegroundWindow.argtypes = [wintypes.HWND]
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    matches = []
    @callback_type
    def visit(window, unused):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(window): matches.append(window)
        return True
    user.EnumWindows(visit, 0)
    if not matches: return False
    user.ShowWindowAsync(matches[0], 9)  # SW_RESTORE also restores a minimized launcher.
    user.SetForegroundWindow(matches[0])
    return True
