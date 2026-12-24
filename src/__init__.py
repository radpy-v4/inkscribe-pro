"""
TabletNotAlici / InkScribe Pro
Modüler El Yazısı Tanıma ve Not Alma Paketi (v3.0.0 - PySide6)
"""

__version__ = "3.0.0"

from .config import ConfigManager, logger, APP_DIR, setup_logging
from .storage import NotebookManager, metin_ekleme_bicimlendir
from .engine import RecognitionEngine, WindowsInkRecognizer, GeminiVisionRecognizer, gemini_metin_ayristir
from .gestures import karalama_jesti_mi, dikey_cizgi_jesti_mi
from .filter import TitremeFiltresi
from .session import (
    StrokePoint,
    UndoManager,
    render_strokes_to_pil,
    build_winrt_stroke_container,
    stroke_intersects_bbox,
    scale_strokes,
)
from .input import InputInjector
from .hotkeys import GlobalHotkeyManager, parse_win32_hotkey
from .window import WindowStyleController

_LAZY_UI_EXPORTS = {
    "TrayManager": (".tray", "TrayManager"),
    "InkCanvasWidget": (".canvas", "InkCanvasWidget"),
    "AyarlarDialog": (".settings_dialog", "AyarlarDialog"),
    "ArkaPlanNotDonusturucu": (".ui", "ArkaPlanNotDonusturucu"),
    "main": (".ui", "main"),
}


def __getattr__(name):
    if name in _LAZY_UI_EXPORTS:
        import importlib

        mod_name, attr_name = _LAZY_UI_EXPORTS[name]
        mod = importlib.import_module(mod_name, __name__)
        return getattr(mod, attr_name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ConfigManager", "logger", "APP_DIR", "setup_logging",
    "NotebookManager", "metin_ekleme_bicimlendir",
    "RecognitionEngine", "WindowsInkRecognizer", "GeminiVisionRecognizer", "gemini_metin_ayristir",
    "karalama_jesti_mi", "dikey_cizgi_jesti_mi", "TitremeFiltresi",
    "StrokePoint", "UndoManager", "render_strokes_to_pil",
    "build_winrt_stroke_container", "stroke_intersects_bbox", "scale_strokes",
    "InputInjector", "GlobalHotkeyManager", "parse_win32_hotkey", "WindowStyleController",
    "TrayManager", "InkCanvasWidget", "AyarlarDialog",
    "ArkaPlanNotDonusturucu", "main",
]
