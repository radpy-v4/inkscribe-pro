"""Windows foreground-window validation and keyboard input injection."""

import threading
import time


class InputInjector:
    def __init__(self, keyboard_module, user32_module):
        self.keyboard = keyboard_module
        self.user32 = user32_module
        self._lock = threading.Lock()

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
            if self.keyboard is None or not self.hedef_etkin_mi(target_hwnd):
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
                return False
