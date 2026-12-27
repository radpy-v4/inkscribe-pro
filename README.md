<p align="center">
  <img src="assets/app_icon.png" alt="InkScribe Pro" width="96" height="96">
</p>

# InkScribe Pro

> **Fast, hybrid handwriting-to-text note-taking studio for graphics tablets and touch screens on Windows.**  
> Powered by **Windows Ink (Offline)** and **Google Gemini Vision (Online AI)** — built with **PySide6 (Qt6)**.

[🇹🇷 Türkçe README](README_TR.md) · [📖 User Guide (EN)](docs/USER_GUIDE.md) · [📖 Kullanım Talimatı (TR)](docs/USER_GUIDE_TR.md)

[![CI & Tests](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml/badge.svg)](https://github.com/radpy-v4/inkscribe-pro/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=flat&logo=windows&logoColor=white)](https://microsoft.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![UI: PySide6](https://img.shields.io/badge/UI-PySide6%20(Qt6)-41CD52?style=flat&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![AI Supported](https://img.shields.io/badge/AI-Google%20Gemini%20Vision-4285F4?style=flat&logo=google)](https://ai.google.dev/)

---

## ✨ Highlights

- **⚡ Hybrid Multi-Language Recognition:**
  - **Offline (Windows Ink):** Local, hardware-accelerated handwriting recognition (`winrt.windows.ui.input.inking`) with real pen-pressure `InkPoint` delivery and a dynamic list of installed Windows Ink language packs.
  - **Online (Google Gemini Vision AI):** High-accuracy cloud recognition (`gemini-2.5-flash-lite` / `gemini-2.5-flash` or any live-discovered model) with multi-language prompt support and automatic offline fallback.
  - **Zero Data Loss & Explicit Privacy Consent:** Drawings are never sent to Google Cloud without explicit confirmation; failed recognitions automatically restore strokes to the 20-step Undo stack.
- **🖱️ Ghost Canvas (Mouse Pass-Through, Pen Capture) & Hold-to-Draw:**
  - Uses Win32 Raw Input (`WM_INPUT`) + `GetRawInputDeviceInfo` + `WS_EX_TRANSPARENT` to distinguish physical mouse vs. stylus (including tablets in relative mouse mode) across all brands (VEIKK, Wacom, Huion, XP-Pen, Surface).
  - Click, scroll, and read the app underneath with your mouse while the transparent pad stays in place — bring your stylus near the tablet, or hold **`Ctrl + Shift`** (**Hold-to-Draw**, with a live footer badge), to draw immediately.
- **🖼️ One-Click Cropped PNG Sketches (`Sketch`):**
  - Save diagrams/sketches as tightly cropped PNGs and insert portable relative Markdown links (`![...](...)`) using the nearest `#` heading in local notebooks or the active window title + timestamp in external apps (with a configurable **Attachments Folder** in Settings).
- **🎨 Pro Dark Studio UI & Floating Workflow:**
  - Crisp **Tabler SVG** icon set, custom vector app icon, and **live canvas opacity slider** (remembered separately for Mini Pad and Fullscreen).
  - **Position Lock (`Pin`)** keeps the pad anchored for 1:1 tablet-area mapping; **`[X]`** collapses the pad into a draggable **floating icon** that restores to its exact original position and size in one click.
  - Non-activating Win32 focus (`WS_EX_NOACTIVATE` + `WM_MOUSEACTIVATE` → `MA_NOACTIVATE`) so your editor, browser, or chat box never loses caret/keyboard focus.
- **🌍 Extensible Localization (TR / EN + Custom `.json`):**
  - Built-in **English** and **Turkish** UI with auto system-language detection, plus one-click **`.json` language pack import** directly from Settings.
- **✒️ True Stylus Fidelity (`QTabletEvent`):**
  - Real pressure-sensitive variable-width `#00ffcc` ink, back-eraser support (`PointerType.Eraser`), palm rejection, micro-touch pressure threshold (`min_basinc_esigi`), and speed-adaptive jitter smoothing (Adaptive Low-Pass Filter).
- **⚙️ 4-Tab Native Settings & Secure Secrets:**
  - Clean tabbed Settings (**General**, **Appearance**, **Pen**, **AI & Hotkeys**) with **Windows Credential Manager** (`keyring`) API key storage and live Gemini model discovery.
- **📚 Multi-Notebook Management (`defterler/`) & Smart Gestures:**
  - Switch between `Genel`, `Ders Notları`, `Yapılacaklar`, `Fikirler`, or custom notebooks; scratch-out to erase, optional Enter/Tab/Undo gestures, leak-free Win32 `RegisterHotKey` shortcuts, and clipboard-safe direct Unicode auto-type.

---

## ⌨️ Core Shortcuts

| Shortcut | Scope | Action |
| :--- | :--- | :--- |
| **`Ctrl + Alt + N`** | Global | Show / hide the note pad |
| **`Ctrl + Alt + M`** | Global | Toggle Floating Mini Pad ↔ Transparent Fullscreen |
| **`Ctrl + Alt + O`** | Global | Cycle Output Target: **Both (Screen+TXT)** → **Screen Only** → **TXT Only** |
| **`Enter` / `Ctrl + Z` / `Esc`** | In-Window (Fullscreen) | Send immediately / Undo / Hide (`Shift + Esc` to quit) |

> 📖 For full toolbar explanations, stylus gestures, custom `.json` language packs, and troubleshooting, see the **[User Guide (docs/USER_GUIDE.md)](docs/USER_GUIDE.md)**.

---

## 🚀 Quick Start

### 1. Prerequisites
- **OS:** Windows 10 or Windows 11
- **Python:** 3.10+
- **Tablet / Stylus:** Wacom, VEIKK, XP-Pen, Huion, or any Windows Ink / Pen compatible device (enable **Windows Ink** in your tablet driver for best results).
- *(Optional)* Install your language's Windows Handwriting pack under *Settings → Time & Language → Language & Region → Options → Handwriting*.

### 2. Install & Run
```bash
git clone https://github.com/radpy-v4/inkscribe-pro.git
cd inkscribe-pro
pip install -r requirements.txt
python app.py
```
*(Run `pythonw app.py` for background execution without a console window.)*

### 3. Optional Gemini Vision AI Setup
Click the **Settings** (gear) icon on the pad or in the system tray → **AI & Hotkeys**, paste your [Google AI Studio](https://aistudio.google.com/) API key (stored securely in **Windows Credential Manager**), and click **Fetch / Test Models**. Without a key, InkScribe Pro runs 100% offline with Windows Ink.

---

## 🧪 Tests & Standalone Build

```bash
# Run unit & safety test suite
python -m pytest tests/ -v

# Build single-file Windows executable (runs tests first)
build.bat
```
*(The compiled binary is written to `dist/TabletNotAlici.exe`; standalone user data is stored persistently under `%APPDATA%\InkScribePro`.)*

---

## 🏗️ Architecture

```text
inkscribe-pro/
├── app.py                   # Entry point (auto-selects .venv when present)
├── src/
│   ├── ui.py                # Main PySide6 window, floating bubble & workflow controller
│   ├── canvas.py            # QTabletEvent pressure-sensitive & eraser drawing canvas
│   ├── settings_dialog.py   # 4-tab Settings, language import & live API test dialog
│   ├── tray.py              # Native QSystemTrayIcon & SVG-themed context menu
│   ├── engine.py            # Hybrid RecognitionEngine (Windows Ink + Gemini Vision)
│   ├── window.py            # Win32 WS_EX_NOACTIVATE, WS_EX_TRANSPARENT & Raw Input detector
│   ├── hotkeys.py           # Leak-free Win32 RegisterHotKey manager (with pynput fallback)
│   ├── input.py             # Foreground-validated Unicode auto-type injector
│   ├── filter.py            # Speed-adaptive jitter stabilization filter
│   ├── gestures.py          # Scratch-out, Enter hook, Undo & Tab gesture detectors
│   ├── session.py           # StrokePoint, UndoManager, PIL & WinRT InkPoint builders
│   ├── storage.py           # Multi-notebook manager (defterler/)
│   ├── config.py            # ConfigManager, keyring secrets & persistent state
│   ├── i18n.py              # Extensible JSON localization manager
│   └── icons.py             # HiDPI Tabler SVG & custom app icon renderer
├── assets/
│   ├── app_icon.svg/.png/.ico  # Custom InkScribe Pro vector/raster/EXE icon
│   ├── icons/               # Bundled Tabler outline SVG icons
│   └── locales/             # Built-in tr.json & en.json language packs
├── docs/
│   ├── USER_GUIDE.md        # Detailed English User Guide
│   └── USER_GUIDE_TR.md     # Detailed Turkish User Guide
├── tests/                   # Hardware-independent logic & safety test suite
├── TabletNotAlici.spec      # PyInstaller standalone build spec
└── config.example.json      # Example configuration
```

---

## 🤝 Contributing, Security & License

- Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Security & privacy details: [SECURITY.md](SECURITY.md) · Release notes: [CHANGELOG.md](CHANGELOG.md).
- Licensed under the [MIT License](LICENSE).
