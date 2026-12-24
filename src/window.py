"""Win32 window-style helpers for the PySide6 application window."""

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000


class WindowStyleController:
    """Applies/removes Win32 WS_EX_NOACTIVATE on Qt (or legacy) windows."""

    def __init__(self, window, user32_module):
        self.window = window
        self.root = window
        self.user32 = user32_module

    def _target_window(self):
        if self.window is None:
            return None
        hwnd = None
        if hasattr(self.window, "winId"):
            hwnd = int(self.window.winId())
        elif hasattr(self.window, "winfo_id"):
            hwnd = int(self.window.winfo_id())
        if not hwnd:
            return None
        parent = self.user32.GetParent(hwnd)
        return parent if parent else hwnd

    def noactivate_ayarla(self):
        if not self.user32:
            return
        try:
            target = self._target_window()
            if target:
                style = self.user32.GetWindowLongW(target, GWL_EXSTYLE)
                self.user32.SetWindowLongW(
                    target, GWL_EXSTYLE, style | WS_EX_NOACTIVATE
                )
        except Exception:
            pass

    def noactivate_kaldir(self):
        if not self.user32:
            return
        try:
            target = self._target_window()
            if target:
                style = self.user32.GetWindowLongW(target, GWL_EXSTYLE)
                self.user32.SetWindowLongW(
                    target, GWL_EXSTYLE, style & ~WS_EX_NOACTIVATE
                )
        except Exception:
            pass
