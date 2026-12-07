"""Lapisan Windows (ctypes): cari/fokus jendela Roblox, gerakkan mouse, klik, hotkey.

Hanya stdlib. Semua pemanggilan Windows API ada di file ini supaya logika lain
(runner, script) bisa diuji dengan backend palsu.
"""

import ctypes
import sys
import threading
import time
from ctypes import wintypes

IS_WINDOWS = sys.platform == "win32"

# --- konstanta -------------------------------------------------------------
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_KEYUP = 0x0002
VK_MENU = 0x12

SW_RESTORE = 9

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


# --- struct SendInput (union lengkap supaya ukurannya benar di x64) ---------
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


def _require_windows():
    if not IS_WINDOWS:
        raise RuntimeError("Macro ini hanya jalan di Windows.")


def make_dpi_aware():
    """Wajib dipanggil sebelum membuat jendela Tk, supaya koordinat = piksel asli."""
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class WinIO:
    """Backend input nyata untuk Windows."""

    def __init__(self):
        _require_windows()
        self.user32 = ctypes.windll.user32
        self.user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        self.user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        self.user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32.IsIconic.argtypes = [wintypes.HWND]
        self.user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self._local = threading.local()

    # -- layar ---------------------------------------------------------------
    def screen_size(self):
        return self.user32.GetSystemMetrics(0), self.user32.GetSystemMetrics(1)

    def cursor_pos(self):
        pt = wintypes.POINT()
        self.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    def grab(self, left, top, width, height):
        """Screenshot area layar sebagai array BGR (numpy). Butuh mss + numpy.

        Instance mss terikat ke thread, jadi dibuat per-thread (thread runner).
        """
        import mss
        import numpy as np

        sct = getattr(self._local, "sct", None)
        if sct is None:
            sct = self._local.sct = mss.mss()
        shot = sct.grab({"left": left, "top": top, "width": width, "height": height})
        return np.array(shot)[:, :, :3]  # BGRA -> BGR

    # -- keyboard ------------------------------------------------------------
    def _send_key(self, vk, up):
        scan = self.user32.MapVirtualKeyW(vk, 0)  # MAPVK_VK_TO_VSC
        flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.ki = KEYBDINPUT(0, scan, flags, 0, None)
        self.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def key_down(self, vk):
        self._send_key(vk, False)

    def key_up(self, vk):
        self._send_key(vk, True)

    # -- jendela -------------------------------------------------------------
    def find_roblox(self):
        """Cari jendela dengan judul persis 'Roblox'. Return hwnd atau None."""
        found = []
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _lparam):
            if self.user32.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                self.user32.GetWindowTextW(hwnd, buf, 256)
                if buf.value == "Roblox":
                    found.append(hwnd)
            return True

        self.user32.EnumWindows(EnumProc(cb), 0)
        return found[0] if found else None

    def foreground(self):
        return self.user32.GetForegroundWindow()

    def focus(self, hwnd, timeout=1.5):
        """Bawa jendela ke depan. Return True kalau benar-benar jadi foreground."""
        if self.user32.IsIconic(hwnd):
            self.user32.ShowWindow(hwnd, SW_RESTORE)
        deadline = time.time() + timeout
        while time.time() < deadline:
            # Trik tekan-lepas Alt supaya Windows mengizinkan SetForegroundWindow.
            self.user32.keybd_event(VK_MENU, 0, 0, 0)
            self.user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
            self.user32.SetForegroundWindow(hwnd)
            time.sleep(0.05)
            if self.foreground() == hwnd:
                return True
            time.sleep(0.1)
        return self.foreground() == hwnd

    # -- mouse ---------------------------------------------------------------
    def _send_mouse(self, flags, x=0, y=0):
        inp = INPUT(type=INPUT_MOUSE)
        inp.mi = MOUSEINPUT(x, y, 0, flags, 0, None)
        self.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def move_abs(self, x, y):
        """Pindahkan kursor ke piksel layar (x, y) lewat event mouse sungguhan."""
        w, h = self.screen_size()
        nx = int(round(x * 65535 / max(w - 1, 1)))
        ny = int(round(y * 65535 / max(h - 1, 1)))
        self._send_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, nx, ny)

    def mouse_down(self):
        self._send_mouse(MOUSEEVENTF_LEFTDOWN)

    def mouse_up(self):
        self._send_mouse(MOUSEEVENTF_LEFTUP)


class HotkeyListener:
    """Global hotkey lewat RegisterHotKey, jalan di thread sendiri.

    Setiap tekan hotkey, `callback()` dipanggil dari thread listener -- jadi
    callback sebaiknya hanya memasukkan sesuatu ke queue.
    """

    def __init__(self, vk, modifiers, callback):
        _require_windows()
        self.vk = vk
        self.modifiers = modifiers | MOD_NOREPEAT
        self.callback = callback
        self.error = None
        self._thread_id = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._thread.start()
        self._ready.wait(2)
        return self.error is None

    def _loop(self):
        user32 = ctypes.windll.user32
        self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        if not user32.RegisterHotKey(None, 1, self.modifiers, self.vk):
            self.error = "Hotkey sudah dipakai aplikasi lain."
            self._ready.set()
            return
        self._ready.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                try:
                    self.callback()
                except Exception:
                    pass
        user32.UnregisterHotKey(None, 1)

    def stop(self):
        if self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
