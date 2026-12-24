# Changelog

All notable changes to **InkScribe Pro** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [3.0.0] - 2026-12-24

### Added

- **PySide6 UI Architecture:** Migrated the entire interface from Tkinter/`pystray` to minimal `PySide6-Essentials` (`QtCore`, `QtGui`, `QtWidgets`) with crisp Per-Monitor HiDPI rendering and a ~46.8 MB standalone `.exe`.
- **Real Stylus Pressure, Back-Eraser & Palm Rejection (`QTabletEvent`):**
  - Variable-width anti-aliased `#00ffcc` ink rendering via `QPainter` (`src/canvas.py`).
  - Pressure-aware 2× supersampled PIL rendering for Gemini Vision and native WinRT `InkPoint` + `create_stroke_from_ink_points` pressure delivery for Windows Ink (`src/session.py`).
  - Stylus back-eraser (`PointerType.Eraser`) support and `min_basinc_esigi` ghost-touch filtering.
- **Native Settings & API Key Dialog (`⚙️`):** Configure Gemini API key (saved to Windows Credential Manager), live model list (`🔄 Modelleri Çek / Test Et` via `models.list`), notes directory, debounce timer, hotkeys, and pen pressure options without editing `config.json` (`src/settings_dialog.py`).
- **Custom User Notebooks (`➕ Yeni Defter Oluştur...`):** Create and persist custom `.txt` notebooks alongside the 4 built-in notebooks (`src/storage.py`).
- **Leak-Free Win32 `RegisterHotKey` & Admin (UIPI) Detection:** OS-level global shortcut registration via Qt `nativeEvent` (`WM_HOTKEY`) with `pynput` fallback (`src/hotkeys.py`), plus explicit warning toast when the target window runs elevated as Administrator (`src/input.py`).
- **Zero Data Loss on Failed Recognition & Live Status:** Unrecognized handwriting is automatically preserved in `UndoManager` (`[↶]`), and the footer displays `"⏳ El yazısı tanınıyor..."` during background recognition.
- **Persistent Mini Pad Geometry & Executable `--self-test`:** Window position and size are remembered across restarts; CI now runs `TabletNotAlici.exe --self-test` after PyInstaller packaging.

### Fixed

- Unified `↶` button, `Ctrl+Z`, and `←` gesture so active strokes undo stroke-by-stroke without overwriting saved canvas snapshots.
- Bounding-box intersection scratch-out gesture now erases only scribbled strokes when other strokes remain on the canvas.
- Fixed background image crop race condition when switching between Full-Screen and Mini Pad during recognition.
- Serialized concurrent background keystroke threads with `threading.Lock` in `InputInjector`.
- Eliminated circular package imports via PEP 562 lazy exports in `src/__init__.py`.

---

## [2.1.0] - 2026-11-15

### Added

- Hybrid recognition engine combining offline **Windows Ink** (`winrt`) and online **Google Gemini Vision** with time-budgeted model fallback.
- Windows Credential Manager (`keyring`) integration, explicit AI privacy consent dialog, and direct Unicode character typing without clipboard overwrite.
- Adaptive low-pass jitter/tremor filter (`TitremeFiltresi`) for budget graphics tablets.
- Multi-notebook manager (`defterler/`) with smart `[ ]` todo formatting and bounded 64 KB tail preview.
