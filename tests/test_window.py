"""Tests for Win32 focus protection (WM_MOUSEACTIVATE -> MA_NOACTIVATE)."""

import ctypes
from ctypes import wintypes

from src.config import ConfigManager

from src.window import (
    MA_NOACTIVATE,
    RIM_TYPEMOUSE,
    WM_INPUT,
    WM_MOUSEACTIVATE,
    RawInputPenDetector,
    classify_raw_input,
    handle_wm_mouseactivate,
    hold_to_draw_aktif_mi,
    is_tablet_device_name,
)


def test_handle_wm_mouseactivate_returns_ma_noactivate():
    msg = wintypes.MSG()
    msg.message = WM_MOUSEACTIVATE
    ptr = ctypes.addressof(msg)

    assert handle_wm_mouseactivate(b"windows_generic_MSG", ptr, noactivate=True) == (True, MA_NOACTIVATE)
    assert handle_wm_mouseactivate("windows_generic_MSG", ptr, noactivate=True) == (True, MA_NOACTIVATE)


def test_handle_wm_mouseactivate_ignored_when_disabled_or_other_msg():
    msg = wintypes.MSG()
    msg.message = WM_MOUSEACTIVATE
    ptr = ctypes.addressof(msg)

    assert handle_wm_mouseactivate(b"windows_generic_MSG", ptr, noactivate=False) is None
    assert handle_wm_mouseactivate(b"other_event", ptr, noactivate=True) is None
    assert handle_wm_mouseactivate(b"windows_generic_MSG", 0, noactivate=True) is None

    other = wintypes.MSG()
    other.message = WM_INPUT
    assert handle_wm_mouseactivate(b"windows_generic_MSG", ctypes.addressof(other), noactivate=True) is None


def test_is_tablet_device_name_and_relative_mouse_pen_classification():
    assert is_tablet_device_name(r"\\?\HID#VID_056A&PID_0374&MI_00#7&1234") is True  # Wacom VID
    assert is_tablet_device_name(r"\\?\HID#Digitizer_Stylus#1&2") is True
    assert is_tablet_device_name(r"\\?\HID#VID_046D&PID_C52B&MI_01#Mouse") is False  # Logitech mouse

    assert classify_raw_input(RIM_TYPEMOUSE, h_device=123, mouse_flags=0, device_is_tablet=True) == "pen"
    assert classify_raw_input(RIM_TYPEMOUSE, h_device=123, mouse_flags=0, device_is_tablet=False) == "mouse"


def test_raw_input_detector_caches_get_raw_input_device_info():
    class FakeUser32:
        def __init__(self):
            self.calls = 0

        class RegisterRawInputDevices:
            pass

        class GetRawInputData:
            pass

        def GetRawInputDeviceInfoW(self, h_dev, cmd, buf, size_ptr):
            self.calls += 1
            path = r"\\?\HID#Wacom_Digitizer#1"
            buf.value = path
            return len(path)

    u32 = FakeUser32()
    det = RawInputPenDetector(user32_module=u32)
    assert det.is_tablet_device(42) is True
    assert det.is_tablet_device(42) is True
    assert u32.calls == 1


def test_hold_to_draw_aktif_mi():
    class FakeUser32:
        def __init__(self, down_vks):
            self.down_vks = set(down_vks)

        def GetAsyncKeyState(self, vk):
            return 0x8000 if vk in self.down_vks else 0

    assert hold_to_draw_aktif_mi("ctrl+shift", FakeUser32({0x11, 0x10})) is True
    assert hold_to_draw_aktif_mi("ctrl+shift", FakeUser32({0x11})) is False
    assert hold_to_draw_aktif_mi("", FakeUser32({0x11, 0x10})) is False


def test_config_manager_persists_hold_to_draw_key(tmp_path):
    cfg = ConfigManager(app_dir=str(tmp_path))
    cfg.hold_to_draw_key = "alt+shift"
    cfg.kaydet()

    cfg2 = ConfigManager(app_dir=str(tmp_path))
    assert cfg2.hold_to_draw_key == "alt+shift"
