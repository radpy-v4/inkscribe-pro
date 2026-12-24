"""Leak-free Win32 RegisterHotKey manager with automatic pynput fallback."""

import ctypes
from ctypes import wintypes

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODIFIER_TOKENS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "cmd": MOD_WIN,
    "super": MOD_WIN,
}

_SPECIAL_VKS = {
    "space": 0x20,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "backspace": 0x08,
    "delete": 0x2E,
    "insert": 0x2D,
    "home": 0x24,
    "end": 0x23,
    "page_up": 0x21,
    "page_down": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
}
for _i in range(1, 25):
    _SPECIAL_VKS[f"f{_i}"] = 0x70 + (_i - 1)


def parse_win32_hotkey(spec):
    """
    Parse a hotkey string such as '<ctrl>+<alt>+n' or 'ctrl+shift+f8'
    into (win32_modifiers, vk_code), or return None if unsupported.
    """
    if not spec or not isinstance(spec, str):
        return None
    parts = [p.strip().lower().strip("<>") for p in spec.split("+") if p.strip()]
    if not parts:
        return None

    mods = 0
    vk = None
    for token in parts:
        if token in _MODIFIER_TOKENS:
            mods |= _MODIFIER_TOKENS[token]
        elif vk is not None:
            return None
        elif token in _SPECIAL_VKS:
            vk = _SPECIAL_VKS[token]
        elif len(token) == 1 and ("a" <= token <= "z" or "0" <= token <= "9"):
            vk = ord(token.upper())
        else:
            return None

    if vk is None:
        return None
    return (mods | MOD_NOREPEAT), vk


def extract_wm_hotkey_id(event_type, message_ptr):
    """Extract hotkey ID from a Qt nativeEvent (WM_HOTKEY) message pointer, or None."""
    try:
        ev_name = bytes(event_type).decode("ascii", errors="ignore") if not isinstance(event_type, str) else event_type
        if "windows" not in ev_name.lower():
            return None
        addr = int(message_ptr)
        if not addr:
            return None
        msg = wintypes.MSG.from_address(addr)
        if msg.message == WM_HOTKEY:
            return int(msg.wParam)
    except Exception:
        return None
    return None


class GlobalHotkeyManager:
    """
    Registers global shortcuts via Win32 RegisterHotKey (suppressing key leakage
    into background IDEs/apps) and falls back to pynput when Win32 registration fails.
    """

    def __init__(self, user32_module=None, keyboard_module=None, logger=None):
        self.user32 = user32_module
        self.keyboard = keyboard_module
        self.logger = logger
        self._hwnd = None
        self._callbacks = {}
        self._registered_ids = []
        self._pynput_listener = None

    def register(self, hwnd, hotkey_map):
        """
        Register {hotkey_str: callback}. Returns True if at least one backend succeeded.
        """
        self.stop()
        if not hotkey_map:
            return False

        if self.user32 is not None and hwnd:
            if self._try_register_win32(int(hwnd), hotkey_map):
                return True

        return self._try_register_pynput(hotkey_map)

    def _try_register_win32(self, hwnd, hotkey_map):
        parsed_entries = []
        for idx, (spec, cb) in enumerate(hotkey_map.items(), start=1):
            parsed = parse_win32_hotkey(spec)
            if parsed is None:
                return False
            parsed_entries.append((idx, spec, parsed[0], parsed[1], cb))

        registered = []
        callbacks = {}
        for hk_id, spec, mods, vk, cb in parsed_entries:
            try:
                ok = bool(self.user32.RegisterHotKey(hwnd, hk_id, mods, vk))
            except Exception:
                ok = False
            if not ok:
                for prev_id in registered:
                    try:
                        self.user32.UnregisterHotKey(hwnd, prev_id)
                    except Exception:
                        pass
                if self.logger:
                    self.logger.warning(f"[Hotkey] Win32 RegisterHotKey '{spec}' kaydedilemedi; pynput yedeği denenecek.")
                return False
            registered.append(hk_id)
            callbacks[hk_id] = cb

        self._hwnd = hwnd
        self._registered_ids = registered
        self._callbacks = callbacks
        return True

    def _try_register_pynput(self, hotkey_map):
        if self.keyboard is None:
            return False
        try:
            self._pynput_listener = self.keyboard.GlobalHotKeys(hotkey_map)
            self._pynput_listener.start()
            return True
        except Exception as exc:
            if self.logger:
                self.logger.warning(f"[Hotkey] pynput kısayol dinleyicisi başlatılamadı: {exc}")
            self._pynput_listener = None
            return False

    def handle_hotkey_id(self, hk_id):
        cb = self._callbacks.get(hk_id)
        if cb is not None:
            cb()
            return True
        return False

    def stop(self):
        if self.user32 is not None and self._hwnd and self._registered_ids:
            for hk_id in self._registered_ids:
                try:
                    self.user32.UnregisterHotKey(self._hwnd, hk_id)
                except Exception:
                    pass
        self._registered_ids = []
        self._callbacks = {}
        self._hwnd = None

        if self._pynput_listener is not None:
            try:
                self._pynput_listener.stop()
            except Exception:
                pass
            self._pynput_listener = None
