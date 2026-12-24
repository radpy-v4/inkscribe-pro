"""Windows foreground-window validation, UIPI admin detection, and keyboard input injection."""

import ctypes
from ctypes import wintypes
import threading
import time

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TOKEN_ELEVATION_CLASS = 20


class _TOKEN_ELEVATION(ctypes.Structure):
    _fields_ = [("TokenIsElevated", wintypes.DWORD)]


def _pid_is_elevated(pid, kernel32_mod, advapi32_mod):
    """Return True/False if process elevation can be queried, else None."""
    if not kernel32_mod or not advapi32_mod or not pid:
        return None
    h_proc = kernel32_mod.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h_proc:
        return None
    h_token = wintypes.HANDLE()
    try:
        if not advapi32_mod.OpenProcessToken(h_proc, TOKEN_QUERY, ctypes.byref(h_token)):
            return None
        try:
            elevation = _TOKEN_ELEVATION()
            ret_len = wintypes.DWORD()
            ok = advapi32_mod.GetTokenInformation(
                h_token,
                TOKEN_ELEVATION_CLASS,
                ctypes.byref(elevation),
                ctypes.sizeof(elevation),
                ctypes.byref(ret_len),
            )
            if not ok:
                return None
            return bool(elevation.TokenIsElevated)
        finally:
            kernel32_mod.CloseHandle(h_token)
    finally:
        kernel32_mod.CloseHandle(h_proc)


class InputInjector:
    """Thread-safe foreground-window validator and Unicode keystroke injector."""

    def __init__(self, keyboard_module, user32_module, kernel32_module=None, advapi32_module=None):
        self.keyboard = keyboard_module
        self.user32 = user32_module
        if kernel32_module is None and hasattr(ctypes, "windll") and isinstance(user32_module, ctypes.WinDLL):
            kernel32_module = getattr(ctypes.windll, "kernel32", None)
            advapi32_module = getattr(ctypes.windll, "advapi32", None)
        self.kernel32 = kernel32_module
        self.advapi32 = advapi32_module
        self._lock = threading.Lock()
        self.son_hata = ""

    def hedef_yonetici_engelli_mi(self, hwnd):
        """Return True when target window is elevated (Admin) while current process is not (UIPI block)."""
        if not self.user32 or not self.kernel32 or not self.advapi32 or not hwnd:
            return False
        try:
            target_pid = wintypes.DWORD()
            self.user32.GetWindowThreadProcessId(int(hwnd), ctypes.byref(target_pid))
            if not target_pid.value:
                return False
            self_pid = self.kernel32.GetCurrentProcessId()
            self_elevated = _pid_is_elevated(self_pid, self.kernel32, self.advapi32)
            if self_elevated is True:
                return False
            target_elevated = _pid_is_elevated(target_pid.value, self.kernel32, self.advapi32)
            if target_elevated is None and self_elevated is False:
                # Access denied to query limited process info or token often indicates higher privilege/protected process
                return False
            return bool(target_elevated and not self_elevated)
        except Exception:
            return False

    def hedef_etkin_mi(self, hwnd):
        if not self.user32 or not hwnd:
            return False
        try:
            if not self.user32.IsWindow(hwnd):
                return False
            if self.user32.GetForegroundWindow() != hwnd:
                self.user32.SetForegroundWindow(hwnd)
                time.sleep(0.08)
            return (
                self.user32.IsWindow(hwnd)
                and self.user32.GetForegroundWindow() == hwnd
            )
        except Exception:
            return False

    def yaz(self, text, target_hwnd, enter_count=0, tab_count=0):
        with self._lock:
            self.son_hata = ""
            if self.keyboard is None:
                self.son_hata = "klavye-yok"
                return False
            if self.hedef_yonetici_engelli_mi(target_hwnd):
                self.son_hata = "uipi_admin"
                return False
            if not self.hedef_etkin_mi(target_hwnd):
                self.son_hata = "hedef-yok"
                return False
            try:
                controller = self.keyboard.Controller()
                if text:
                    controller.type(text)
                for _ in range(enter_count):
                    controller.press(self.keyboard.Key.enter)
                    controller.release(self.keyboard.Key.enter)
                for _ in range(tab_count):
                    controller.press(self.keyboard.Key.tab)
                    controller.release(self.keyboard.Key.tab)
                return True
            except Exception:
                self.son_hata = "istisna"
                return False
