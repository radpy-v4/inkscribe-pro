"""Win32 window-style & Raw Input helpers for the PySide6 application window."""

import ctypes
from ctypes import wintypes

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

WM_INPUT = 0x00FF
RID_INPUT = 0x10000003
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


def classify_raw_input(dw_type, h_device, mouse_flags=0):
    """
    Classify a Win32 Raw Input packet as 'pen', 'mouse', or None (ignored synthetic).
    - HID Digitizer / Pen packets -> 'pen'
    - Absolute-coordinate mouse packets (tablets in mouse mode) -> 'pen'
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
        except Exception:
            pass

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
        try:
            ev_name = bytes(event_type).decode("ascii", errors="ignore") if not isinstance(event_type, str) else event_type
            if "windows" not in ev_name.lower():
                return None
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
            if header.dwType == RIM_TYPEMOUSE and written >= hdr_size + 2:
                mouse_flags = wintypes.USHORT.from_buffer(self._buf, hdr_size).value
            return classify_raw_input(header.dwType, header.hDevice, mouse_flags)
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
        self._click_through_aktif = aktif
        if not self.user32:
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
        except Exception:
            pass
