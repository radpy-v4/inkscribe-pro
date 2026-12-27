# Changelog

All notable changes to **InkScribe Pro** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [3.2.0] - 2026-12-27

### Added

- **One-Click Cropped PNG Sketch Export (`src/session.py`, `src/storage.py`, `src/ui.py`, `src/settings_dialog.py`):** Added the **Sketch** (`btn_eskiz`) toolbar button to render tightly cropped PNGs and insert portable relative Markdown links (`![...](...)`). Uses the nearest `#` heading in local notebooks or the active window title + timestamp in external apps, sanitizes invalid Windows filename characters and whitespace to `-` before length truncation, and supports a configurable **Attachments Folder** (`attachments_dir`) in Settings → General.
- **`WM_MOUSEACTIVATE` → `MA_NOACTIVATE` Focus Protection (`src/window.py`, `src/ui.py`):** Handled `WM_MOUSEACTIVATE` in Mini Pad and Floating Bubble `nativeEvent` so pen taps and mouse clicks (even with Ghost Canvas off) never pull the caret out of the background editor.
- **Dynamic Windows Ink Language List (`src/engine.py`, `src/settings_dialog.py`):** Populated the Handwriting Language dropdown directly from installed `InkRecognizerContainer.get_recognizers()` packs (with static fallback when none are detected) and added an inline note explaining how to install missing Windows Handwriting packs.
- **Relative-Mouse Tablet Detection & Hold-to-Draw (`src/window.py`, `src/config.py`, `src/ui.py`, `src/settings_dialog.py`):** Used `GetRawInputDeviceInfoW(RIDI_DEVICENAME)` (cached per `hDevice`) to classify tablet/digitizer devices (`digitizer`, `Wacom`, `Huion`, `XP-Pen`, etc.) as pens even in relative mouse mode while keeping Ghost Canvas as a manual override, and added a configurable **Hold-to-Draw** shortcut (`hold_to_draw_key`, default `ctrl+shift`) with a live footer status badge.

### Changed

- Unified `NotebookManager` append/date-header logic into `_deftere_yaz`, scoped `hold_timer` polling to active writing mode, simplified `TrayManager.icon_gorseli_uret`, and removed legacy `src/safe_ui.py` and `panoya_ve_dosyaya_aktar` shims.

---

## [3.1.1] - 2026-12-25

### Added

- **Icon Loader Unit Tests (`tests/test_icons.py`):** Added full test coverage for `src/icons.py` (dev/frozen path resolution, 2× HiDPI SVG rendering & cache, corrupt/missing SVG fallbacks, PNG fallback, and all bundled SVG icons), bringing hub test coverage to 100%.

### Fixed

- **i18n Singleton & Localized Controls (`src/i18n.py`, `src/ui.py`):** `get_i18n(app_dir=...)` now refreshes catalogs when `app_dir` changes while preserving the selected language; opacity slider tooltip and Ghost Canvas / Position Lock toasts now use active i18n keys.
- **Windows Ink Auto-Language Restore (`src/engine.py`):** `WindowsInkRecognizer.set_language("auto")` now preserves and restores Windows' initial default recognizer instead of forcing Turkish.
- **Ghost Canvas Performance & Safety (`src/window.py`, `src/ui.py`):** Added zero-allocation `windows_generic_MSG` guard in `parse_wm_input`, 8 ms mouse hit-test throttling for high-polling mice, verified `SetWindowLongW` before updating `_click_through_aktif`, and re-registered global hotkeys when `setWindowFlags` recreates the native HWND.
- **Floating Icon Collapse (`src/ui.py`):** `yuzer_simgeye_katla` now cancels active debounce timers to prevent background typing while collapsed, resuming on restore when unfinished strokes remain.

---

## [3.1.0] - 2026-12-25

### Added

- **Ghost Canvas (Mouse Pass-Through, Pen Capture):** Brand-agnostic Win32 Raw Input (`WM_INPUT`) + `WS_EX_TRANSPARENT` controller (`src/window.py`) that routes physical mouse clicks/scrolling straight through the canvas to underlying apps while immediately capturing stylus input on hover/touch.
- **Live Canvas Opacity Slider:** Adjustable background opacity right on the footer bar and in Settings, persisted separately for Mini Pad (`15%–100%`) and Fullscreen (`10%–100%`).
- **Position Lock (`Pin`) & Floating Icon Collapse (`[X]`):** Lock Mini Pad geometry for 1:1 tablet-area mapping, or collapse the pad via `[X]` into a draggable floating icon (`_FloatingBubble`) that restores to its exact original position and size on click.
- **Tabler SVG Icon Set & Custom App Icon:** Replaced toolbar, footer, and menu emojis with 29 HiDPI-rendered Tabler outline SVGs (`src/icons.py`, `assets/icons/`) and a custom InkScribe Pro vector/PNG/ICO app icon (`assets/app_icon.*`, bundled into `TabletNotAlici.spec`).
- **Multi-Language UI & Handwriting Recognition:**
  - Extensible JSON localization manager (`src/i18n.py`) with built-in Turkish (`tr.json`) and English (`en.json`), system-language auto-detection, live UI refresh, and one-click custom `.json` language pack import from Settings.
  - Dynamic handwriting recognition language selector (`tanima_dili`) supporting Windows Ink installed recognizers and multi-language Gemini Vision prompts (`src/engine.py`).
- **4-Tab Compact Settings Dialog:** Reorganized Settings into **General**, **Appearance**, **Pen**, and **AI & Hotkeys** tabs with custom-styled dark `QComboBox` and `QDoubleSpinBox` SVG controls (`src/settings_dialog.py`).
- **Dedicated Bilingual User Guides:** Added `docs/USER_GUIDE.md` and `docs/USER_GUIDE_TR.md` and refreshed both `README.md` and `README_TR.md`.

### Fixed

- Enabled `WA_AlwaysShowToolTips` and styled `QToolTip` so button tooltips always appear on non-activating (`WS_EX_NOACTIVATE`) windows.
- Improved `QMenu` minimum width and item padding so long localized menu items never clip.
- Escaped `&` in the `AI & Hotkeys` / `AI & Kısayollar` tab label.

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
