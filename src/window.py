"""Win32 window-style & Raw Input helpers for the PySide6 application window."""

import ctypes
from ctypes import wintypes
import re

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

WM_INPUT = 0x00FF
WM_MOUSEACTIVATE = 0x0021
MA_NOACTIVATE = 3
RID_INPUT = 0x10000003
RIDI_DEVICENAME = 0x20000007
RIDEV_INPUTSINK = 0x00000100
RIDEV_REMOVE = 0x00000001

RIM_TYPEMOUSE = 0
RIM_TYPEHID = 2

HID_USAGE_PAGE_GENERIC = 0x01
HID_USAGE_GENERIC_MOUSE = 0x02
HID_USAGE_PAGE_DIGITIZER = 0x0D
HID_USAGE_DIGITIZER_DIGITIZER = 0x01
HID_USAGE_DIGITIZER_PEN = 0x02

MOUSE_MOVE_ABSOLUTE = 0x0001


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [
        ("usUsagePage", wintypes.USHORT),
        ("usUsage", wintypes.USHORT),
        ("dwFlags", wintypes.DWORD),
        ("hwndTarget", wintypes.HWND),
    ]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD),
        ("dwSize", wintypes.DWORD),
        ("hDevice", wintypes.HANDLE),
        ("wParam", wintypes.WPARAM),
    ]


_TABLET_DEVICE_TOKENS = (
    "digitizer",
    "wacom",
    "vid_056a",
    "tablet",
    "stylus",
    "huion",
    "xp-pen",
    "xppen",
    "ugtablet",
    "gaomon",
    "veikk",
)


def is_tablet_device_name(device_name):
    """Return True if a Win32 Raw Input device path indicates a pen tablet / digitizer."""
    if not device_name:
        return False
    lower = str(device_name).lower()
    if any(tok in lower for tok in _TABLET_DEVICE_TOKENS):
        return True
    return bool(re.search(r"(?:^|[^a-z0-9])pen(?:[^a-z0-9]|$)", lower))


def classify_raw_input(dw_type, h_device, mouse_flags=0, device_is_tablet=False):
    """
    Classify a Win32 Raw Input packet as 'pen', 'mouse', or None (ignored synthetic).
    - HID Digitizer / Pen packets -> 'pen'
    - Absolute-coordinate mouse packets (tablets in mouse mode) -> 'pen'
    - Relative mouse packets from a tablet/digitizer device path -> 'pen'
    - Synthetic/injected mouse packets (hDevice == 0) -> None
    - Physical relative mouse packets -> 'mouse'
    """
    if dw_type == RIM_TYPEHID:
        return "pen"
    if dw_type == RIM_TYPEMOUSE:
        if int(mouse_flags) & MOUSE_MOVE_ABSOLUTE:
            return "pen"
        if not h_device:
            return None
        if device_is_tablet:
            return "pen"
        return "mouse"
    return None


class RawInputPenDetector:
    """
    Registers Win32 Raw Input (RIDEV_INPUTSINK) for HID Pen/Digitizer and Mouse
    so InkScribe can distinguish stylus vs physical mouse even while WS_EX_TRANSPARENT is active.
    """

    def __init__(self, user32_module=None, logger=None):
        self.user32 = user32_module
        self.logger = logger
        self._registered = False
        self._hwnd = None
        self._buf = ctypes.create_string_buffer(128)
        self._device_tablet_cache = {}
        self._configure_api()

    def _configure_api(self):
        if self.user32 is None:
            return
        try:
            self.user32.RegisterRawInputDevices.argtypes = [
                ctypes.POINTER(RAWINPUTDEVICE),
                wintypes.UINT,
                wintypes.UINT,
            ]
            self.user32.RegisterRawInputDevices.restype = wintypes.BOOL
            self.user32.GetRawInputData.argtypes = [
                wintypes.HANDLE,
                wintypes.UINT,
                wintypes.LPVOID,
                ctypes.POINTER(wintypes.UINT),
                wintypes.UINT,
            ]
            self.user32.GetRawInputData.restype = wintypes.UINT
            self.user32.GetRawInputDeviceInfoW.argtypes = [
                wintypes.HANDLE,
                wintypes.UINT,
                wintypes.LPVOID,
                ctypes.POINTER(wintypes.UINT),
            ]
            self.user32.GetRawInputDeviceInfoW.restype = wintypes.UINT
        except Exception:
            pass

    def is_tablet_device(self, h_device):
        """Query GetRawInputDeviceInfoW(RIDI_DEVICENAME) once per hDevice and cache tablet status."""
        if self.user32 is None or not h_device:
            return False
        key = int(h_device)
        if key in self._device_tablet_cache:
            return self._device_tablet_cache[key]
        is_tab = False
        try:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.UINT(512)
            res = self.user32.GetRawInputDeviceInfoW(
                wintypes.HANDLE(key), RIDI_DEVICENAME, buf, ctypes.byref(size)
            )
            if res != 0xFFFFFFFF and buf.value:
                is_tab = is_tablet_device_name(buf.value)
        except Exception:
            is_tab = False
        self._device_tablet_cache[key] = is_tab
        return is_tab

    def register(self, hwnd):
        if self.user32 is None or not hwnd:
            return False
        try:
            target = int(hwnd)
            devices = (RAWINPUTDEVICE * 3)(
                RAWINPUTDEVICE(HID_USAGE_PAGE_DIGITIZER, HID_USAGE_DIGITIZER_PEN, RIDEV_INPUTSINK, target),
                RAWINPUTDEVICE(HID_USAGE_PAGE_DIGITIZER, HID_USAGE_DIGITIZER_DIGITIZER, RIDEV_INPUTSINK, target),
                RAWINPUTDEVICE(HID_USAGE_PAGE_GENERIC, HID_USAGE_GENERIC_MOUSE, RIDEV_INPUTSINK, target),
            )
            ok = bool(self.user32.RegisterRawInputDevices(devices, 3, ctypes.sizeof(RAWINPUTDEVICE)))
            if ok:
                self._registered = True
                self._hwnd = target
            elif self.logger:
                self.logger.warning("[RawInput] Pen/Mouse dinleyici kaydı başarısız oldu.")
            return ok
        except Exception as exc:
            if self.logger:
                self.logger.warning(f"[RawInput] Kayıt hatası: {exc}")
            return False

    def unregister(self):
        if self.user32 is None or not self._registered:
            return
        try:
            devices = (RAWINPUTDEVICE * 3)(
                RAWINPUTDEVICE(HID_USAGE_PAGE_DIGITIZER, HID_USAGE_DIGITIZER_PEN, RIDEV_REMOVE, None),
                RAWINPUTDEVICE(HID_USAGE_PAGE_DIGITIZER, HID_USAGE_DIGITIZER_DIGITIZER, RIDEV_REMOVE, None),
                RAWINPUTDEVICE(HID_USAGE_PAGE_GENERIC, HID_USAGE_GENERIC_MOUSE, RIDEV_REMOVE, None),
            )
            self.user32.RegisterRawInputDevices(devices, 3, ctypes.sizeof(RAWINPUTDEVICE))
        except Exception:
            pass
        self._registered = False
        self._hwnd = None

    def parse_wm_input(self, event_type, message_ptr):
        """Extract 'pen', 'mouse', or None from a Qt nativeEvent WM_INPUT message."""
        if self.user32 is None or not self._registered:
            return None
        if event_type not in (b"windows_generic_MSG", "windows_generic_MSG"):
            return None
        try:
            addr = int(message_ptr)
            if not addr:
                return None
            msg = wintypes.MSG.from_address(addr)
            if msg.message != WM_INPUT:
                return None
            h_raw = wintypes.HANDLE(msg.lParam)
            hdr_size = ctypes.sizeof(RAWINPUTHEADER)
            size = wintypes.UINT(0)
            if self.user32.GetRawInputData(h_raw, RID_INPUT, None, ctypes.byref(size), hdr_size) != 0:
                return None
            if size.value < hdr_size:
                return None
            if len(self._buf) < size.value:
                self._buf = ctypes.create_string_buffer(size.value)
            written = self.user32.GetRawInputData(h_raw, RID_INPUT, self._buf, ctypes.byref(size), hdr_size)
            if written == 0xFFFFFFFF or written < hdr_size:
                return None
            header = RAWINPUTHEADER.from_buffer(self._buf)
            mouse_flags = 0
            device_is_tablet = False
            if header.dwType == RIM_TYPEMOUSE:
                if written >= hdr_size + 2:
                    mouse_flags = wintypes.USHORT.from_buffer(self._buf, hdr_size).value
                if not (int(mouse_flags) & MOUSE_MOVE_ABSOLUTE) and header.hDevice:
                    device_is_tablet = self.is_tablet_device(header.hDevice)
            return classify_raw_input(
                header.dwType,
                header.hDevice,
                mouse_flags,
                device_is_tablet=device_is_tablet,
            )
        except Exception:
            return None


class WindowStyleController:
    """Applies/removes Win32 WS_EX_NOACTIVATE and WS_EX_TRANSPARENT on Qt (or legacy) windows."""

    def __init__(self, window, user32_module):
        self.window = window
        self.root = window
        self.user32 = user32_module
        self._click_through_aktif = False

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

    def tiklama_gecirgen_ayarla(self, aktif, force=False):
        """Enable or disable Win32 WS_EX_TRANSPARENT so mouse clicks pass through to underlying apps."""
        aktif = bool(aktif)
        if not force and aktif == self._click_through_aktif:
            return
        if not self.user32:
            self._click_through_aktif = aktif
            return
        try:
            target = self._target_window()
            if not target:
                return
            style = self.user32.GetWindowLongW(target, GWL_EXSTYLE)
            if aktif:
                new_style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT
            else:
                new_style = style & ~WS_EX_TRANSPARENT
            if new_style != style:
                self.user32.SetWindowLongW(target, GWL_EXSTYLE, new_style)
            self._click_through_aktif = aktif
        except Exception:
            pass


def handle_wm_mouseactivate(event_type, message_ptr, noactivate=True):
    """Return (True, MA_NOACTIVATE) for Win32 WM_MOUSEACTIVATE when focus protection is active."""
    if not noactivate:
        return None
    if event_type not in (b"windows_generic_MSG", "windows_generic_MSG"):
        return None
    try:
        addr = int(message_ptr)
        if not addr:
            return None
        msg = wintypes.MSG.from_address(addr)
        if msg.message == WM_MOUSEACTIVATE:
            return True, MA_NOACTIVATE
    except Exception:
        return None
    return None


_HOLD_VK_MAP = {
    "ctrl": 0x11,
    "control": 0x11,
    "shift": 0x10,
    "alt": 0x12,
    "space": 0x20,
}


def hold_to_draw_aktif_mi(key_spec, user32_module):
    """Return True if all modifier/keys in `key_spec` (e.g. 'ctrl+shift') are currently held down."""
    if not key_spec or user32_module is None or not hasattr(user32_module, "GetAsyncKeyState"):
        return False
    tokens = [tok.strip().lower().strip("<>") for tok in str(key_spec).split("+") if tok.strip()]
    vks = [_HOLD_VK_MAP[tok] for tok in tokens if tok in _HOLD_VK_MAP]
    if not vks or len(vks) != len(tokens):
        return False
    try:
        return all(bool(int(user32_module.GetAsyncKeyState(vk)) & 0x8000) for vk in vks)
    except Exception:
        return False
