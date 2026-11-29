"""Win32 window-style helpers for the Tkinter application window."""

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000


class WindowStyleController:
    def __init__(self, root, user32_module):
        self.root = root
        self.user32 = user32_module

    def _target_window(self):
        hwnd = self.root.winfo_id()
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
