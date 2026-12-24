# 🖊️ InkScribe Pro (TabletNote AI)

> **Fast, hybrid handwriting-to-text note-taking app for graphics tablets and touch screens on Windows.**  
> Powered by **Windows Ink (Offline)** and **Google Gemini Vision (Online AI)**.

[🇹🇷 Türkçe Dokümantasyon](README_TR.md)

[![CI & Tests](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml/badge.svg)](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=flat&logo=windows&logoColor=white)](https://microsoft.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![UI: PySide6](https://img.shields.io/badge/UI-PySide6%20(Qt6)-41CD52?style=flat&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![AI Supported](https://img.shields.io/badge/AI-Google%20Gemini%20Vision-4285F4?style=flat&logo=google)](https://ai.google.dev/)

---

## 🌟 Highlights

- **⚡ Hybrid Recognition Engine:**
  - **Offline (Windows Ink):** Local handwriting recognition powered by native Windows Ink APIs (`winrt.windows.ui.input.inking`) with real pen-pressure `InkPoint` delivery.
  - **Online (Google Gemini Vision AI):** High-accuracy cloud AI recognition using **`gemini-2.5-flash-lite`** with automatic failover to **`gemini-2.5-flash`** (or any model selected via live API discovery).
  - **Resilient Fallback & Zero Data Loss:** Automatically drops to offline Windows Ink on network/quota failures; if recognition returns empty, strokes are preserved in `[↶]` Undo so handwriting is never lost.
- **✒️ PySide6 Stylus Pressure, Back-Eraser & Palm Rejection (`QTabletEvent`):**
  - Captures real pen pressure (`0.0–1.0`) for variable-width anti-aliased `#00ffcc` ink rendering, 2× supersampled Gemini crops, and micro ghost-touch filtering (`min_basinc_esigi`).
  - Supports flipping the stylus to its back-eraser (`PointerType.Eraser`) and ignores stray palm/touch input.
- **⚙️ Native Settings & Live Model Test Dialog:**
  - Manage your Gemini API key (stored in **Windows Credential Manager** via `keyring`), test & fetch available models live (`🔄 Modelleri Çek / Test Et`), pick your notes folder, and customize hotkeys directly from the `⚙️` dialog without editing `config.json`.
- **🛡️ Explicit Privacy Consent:**
  - Handwriting drawings are **never** transmitted to Google Cloud without explicit user confirmation via an interactive GUI dialog (`QMessageBox`, defaulting to **No**).
- **⌨️ Leak-Free Win32 Hotkeys & Direct Unicode Auto-Type:**
  - Registers global shortcuts via Win32 `RegisterHotKey` (`WM_HOTKEY`) so key combos do not leak into background IDEs, types directly without overwriting your Windows clipboard, and warns when an elevated Administrator (UIPI) window blocks input.
- **🎯 Smart Jitter & Tremor Reduction (Adaptive Low-Pass Filter):**
  - Eliminates digitizer sensor noise and hand jitter on budget drawing tablets (VEIKK, XP-Pen, Huion) using speed-adaptive dynamic low-pass filtering.
  - Filters small coordinate fluctuations during slow writing and applies less smoothing to faster strokes.
  - Aims to improve stroke appearance; recognition accuracy varies with hardware, handwriting, and language support.
- **💬 Live 2-Line Note Preview & Floating Toast Notifications:**
  - Displays the last 2 recognized notes directly on the pad's footer in real-time.
  - Automatically loads and displays the latest notes whenever you switch between notebooks.
  - Displays non-intrusive, temporary toast alerts (e.g., when undo is blocked) with distinct background shading.
- **🖥️ Dual Display Modes with Non-Activating Focus:**
  - **Floating Mini Pad:** Sleek dark-glass PIP (picture-in-picture) notepad that floats on top of your apps. Movable and resizable (DPI scaled). Equipped with Win32 `WS_EX_NOACTIVATE` so it never steals keyboard focus from Word, your browser, or code editor.
  - **Transparent Full-Screen Overlay:** Annotate and take notes directly over your entire screen.
- **↶ Smart Undo Buffer:**
  - Stylus-friendly **`[↶]`** top bar button and **`Ctrl + Z`** keyboard shortcut in Full-Screen mode.
  - Protects against accidental scratch-outs or clears without contaminating the restored canvas with scribble lines.
  - Simultaneously reconstructs both the PIL image and native Windows Ink stroke containers.
- **✍️ Intuitive In-Pad Gestures:**
  - **Scratch-out:** Scribble over your drawing to instantly wipe the canvas clean (protected by oscillation density checks against cursive words).
  - **Vertical Stroke / Enter Hook (↵):** Natural downward stroke creates a newline immediately (protected by Anti-S algorithms so letters like "S" or "s" never trigger false-positive newlines).
- **📚 Floating Card Multi-Notebook Management (`defterler/`):**
  - All notes are organized cleanly in the dedicated **`defterler/`** subfolder (existing root files are migrated automatically).
  - Single compact dropdown button **`[📝 Genel ▾]`** on the top bar switches between `Genel`, `Ders Notları`, `Yapılacaklar`, `Fikirler`, and any custom user notebooks created via **`➕ Yeni Defter Oluştur...`**.
  - Interactive popup card includes **`📂 Bu Defteri Aç (.txt)`** and **`📁 Defterler Klasörünü Aç`** to open files and folders in Windows Explorer instantly.
  - In **Yapılacaklar (To-Do)**, sequential handwritten words append to the current item with spacing; a new task item (`[ ] `) starts only upon drawing an Enter Hook (↵) or clicking `[↵ Gönder]`.
- **🛡️ Privacy-First Logging & No Idle Polling:**
  - Handwritten notes are never logged as plaintext; only length and status are tracked.
  - Built-in `RotatingFileHandler` (128 KB cap, WARNING and ERROR levels only) prevents disk bloat and eliminates unnecessary I/O.
  - No continuous drawing loop runs while the canvas is idle; actual CPU use depends on Windows and the system.

---

## ⌨️ Controls & Shortcuts

| Shortcut / Button | Supported Mode | Description |
| :--- | :--- | :--- |
| **`Ctrl+Alt+N`** | Global (Always) | Toggle Note Pad display (configurable in config.json) |
| **`Ctrl+Alt+M`** | Global (Always) | Switch between Floating Mini Pad and Full-Screen Mode |
| **`Ctrl+Alt+O`** | Global (Always) | Cycle Output Target: **Dual (Screen+TXT)** ➔ **Screen Only** ➔ **TXT Only** |
| **`[📓 Not Defteri ▾]`** | Mini Pad & Full-Screen | Open dropdown card: switch notebook, view active `.txt`, or open `defterler/` folder |
| **`[↵ Gönder]` Button** | Mini Pad & Full-Screen | Convert and transmit handwriting immediately without waiting (inserts newline if empty) |
| **`[⏱️ Timeout]` Button** | Mini Pad Bottom Bar | Cycle writing timeout with one tap (1.5s ➔ 2.5s ➔ 3.5s ➔ 5.0s ➔ Manual) |
| **`[🎯 Output]` Button** | Mini Pad Bottom Bar & Full-Screen | One-click toggle between output targets (Dual / Screen Only / TXT Only) |
| **`[↶]` Button** | Mini Pad & Full-Screen | Undo last cleared or scratched-out drawing |
| **`[Temizle]` Button** | Mini Pad & Full-Screen | Clear canvas (saved to undo buffer) |
| **`[Tab ⇥]` Button** | Mini Pad & Full-Screen | Send immediate Tab key to active target window (jump to next form field / cell) |
| **`Enter Hook (↵)`** | Stylus / Pen Gesture | Draw a downward stroke turning left (↵) or vertical flick to start a new line / to-do item (Anti-S protected) |
| **`Strike-left (←)`** | Stylus / Pen Gesture | Quick right-to-left stroke to undo last drawn stroke or restore cleared canvas |
| **`Flick-right (→)`** | Stylus / Pen Gesture | Quick left-to-right stroke to send Tab key to active app (pastes written text first if present) |
| **`Scratch-out`** | Stylus / Pen Gesture | Erase stroke and clear pad (recoverable via ↶ button) |
| **`Ctrl + Z`** | Full-Screen Mode | Undo last cleared drawing |
| **`Enter`** | Full-Screen Mode | Convert drawing to text immediately |
| **`Esc`** | Full-Screen Mode | Hide drawing pad |
| **`Shift + Esc`** | Full-Screen Mode | Exit application completely |

> **ℹ️ Keyboard Focus in Mini Pad Mode:**  
> The Floating Mini Pad utilizes Windows `WS_EX_NOACTIVATE` window styling so your background application (Word, Notion, VS Code, Browser, etc.) keeps its physical typing focus and text cursor untouched while you write notes with your stylus. Therefore, hardware keyboard strokes (`Esc`, `Enter`, `Ctrl+Z`) continue to route to your underlying app. In Floating Mini Pad mode, all interactions are performed directly via stylus/touch controls (`[↶]`, `[Temizle]`, `[✕]` buttons and gestures). Keyboard shortcuts are active in **Full-Screen** overlay mode.

---

## 🚀 Quick Start

### 1. Prerequisites
- **OS:** Windows 10 or Windows 11
- **Python:** 3.10 or higher
- **Graphics Tablet or Stylus:** Wacom, VEIKK, XP-Pen, Huion, or any Windows Pen/Touch compatible device.
  > 💡 **Recommended Tablet Driver Settings (VEIKK, XP-Pen, Huion, Wacom):**  
  > 1. **Windows Ink:** Ensure the **"Windows Ink"** checkbox is enabled in your tablet driver settings (essential for low-latency digitizer integration and smooth handwriting).  
  > 2. **Screen Mapping:**
  >    * **For Full-Screen Mode:** Set to **"Full Screen (Display 1)"**. *(If using dual/multi-monitors, select the specific active monitor rather than "All Displays" to prevent horizontal aspect ratio distortion).*  
  >    * ⭐ **Pro-Tip for Floating Mini Pad (1:1 Pad Mapping):** In your tablet driver's *Mapping* tab, map the active screen area directly to the Mini Pad's desktop bounding box (for 1080p: approx `X: 1009, Y: 607, W: 875, H: 406`), with Tablet Area set to **Full Tablet (100%)**. This dedicates your entire physical tablet surface solely to the writing canvas, providing a natural, pen-on-paper feel with maximum precision.  
  > 3. **Tablet Area & Mode:** Set cursor type to **"Pen / Absolute Mode"** (avoid Mouse/Relative mode). Enable **"Keep Aspect Ratio"** if available for 1:1 geometric drawing fidelity.
- *(Recommended)* Ensure your language handwriting pack is installed in Windows:
  > *Settings > Time & Language > Language & Region > Preferred Language > Options > **Handwriting**.*

### 2. Clone the Repository
```bash
git clone https://github.com/radpy-v4/inkscribe-pro.git
cd inkscribe-pro
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configuration (Optional Gemini Vision AI)
Launch the app and click **`⚙️`** on the top bar (or open **Settings / API Key** from the system tray) to paste your [Google AI Studio](https://aistudio.google.com/) API key — it is saved securely in **Windows Credential Manager** and you can click **`🔄 Modelleri Çek / Test Et`** to verify connectivity and fetch live models.

*(Alternatively, set the `GEMINI_API_KEY` environment variable. Without a key, InkScribe Pro runs 100% offline using Windows Ink.)*

---

## 🏃 Run Application

```bash
python app.py
```
*(For headless background execution without a console window, run `pythonw app.py`).*

Press **`Ctrl+Alt+N`** anywhere in Windows to bring up the notepad and start writing with your pen!

---

## 🧪 Running Unit Tests

Run the hardware-independent logic and algorithm test suite:
```bash
python -m pytest tests/ -v
```

---

## 📦 Build Standalone Executable (.exe)

You can package the application into a standalone Windows binary using the automated build script (which executes the test suite first and then compiles the single-file executable):

```cmd
:: Windows CMD / Double Click
build.bat
```

*(Or directly via PyInstaller: `pyinstaller TabletNotAlici.spec`)*

The compiled single-file executable will be located in `dist/TabletNotAlici.exe`. In standalone mode, user settings, notebooks, and logs are safely and persistently stored under `%APPDATA%\InkScribePro` to prevent temporary `_MEIPASS` data loss.

---

## 🏗️ Modular Architecture

The codebase is organized into clean, single-responsibility modules:

```text
inkscribe-pro/
├── src/
│   ├── __init__.py        # Package exports with lazy UI loading
│   ├── config.py          # ConfigManager, keyring secrets & persistent window geometry
│   ├── engine.py          # RecognitionEngine: Windows Ink (Offline) & Gemini Vision (Online)
│   ├── filter.py          # Pressure-aware TitremeFiltresi (Adaptive Low-Pass)
│   ├── gestures.py        # Scratch-out, Enter hook, Undo, and Tab gesture algorithms
│   ├── input.py           # Lock-protected foreground-validated Unicode injector
│   ├── session.py         # StrokePoint, UndoManager, PIL & WinRT InkPoint builders
│   ├── storage.py         # NotebookManager, multi-notebooks & text formatting
│   ├── window.py          # Win32 WS_EX_NOACTIVATE window style controller
│   ├── canvas.py          # InkCanvasWidget: PySide6 QTabletEvent pressure/eraser canvas
│   ├── settings_dialog.py # AyarlarDialog: Native Settings & API Key dialog
│   ├── tray.py            # TrayManager: Native Qt QSystemTrayIcon system tray
│   ├── ui.py              # ArkaPlanNotDonusturucu: PySide6 window & workflow controller
│   └── safe_ui.py         # Backwards-compatible entry point
├── app.py                 # Lightweight main entry point
├── tests/
│   ├── test_logic.py      # Gesture, recognition, and storage logic tests
│   └── test_safety.py     # Safety, PySide6 pressure/eraser, and regression tests
├── TabletNotAlici.spec    # Minimal PySide6 PyInstaller build specification
└── config.example.json    # Example user configuration
```

---

## 🤝 Contributing & Security

- Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md).
- For security and privacy details or vulnerability reporting, see [SECURITY.md](SECURITY.md).
- Release history is tracked in [CHANGELOG.md](CHANGELOG.md).

---

## 📄 License

This project is open-source and licensed under the [MIT License](LICENSE).
