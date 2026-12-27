# InkScribe Pro — User Guide

This guide covers everything you need to get the best handwriting-to-text experience with InkScribe Pro on graphics tablets (VEIKK, Wacom, Huion, XP-Pen, etc.) and Windows touch devices.

---

## 1. Quick Start

1. Launch the app (`python app.py` or `TabletNotAlici.exe`).
2. The **Floating Mini Pad** appears on screen and an InkScribe icon is placed in the Windows System Tray.
3. Click inside your target application (Word, browser, chat box, IDE, etc.) to place the text cursor.
4. Write on the Mini Pad with your stylus — after the auto-send delay (or when you click **Send**), your handwriting is converted to text and typed directly into the target app and/or saved to your active `.txt` notebook.

---

## 2. Toolbar & Footer Controls

| Control | Function |
| :--- | :--- |
| **Notebook Selector (`Genel ▾`)** | Switch active notebook, create a new notebook, open the active `.txt` file, or open the `defterler/` folder. |
| **Tab** | Send an immediate `Tab` key to the target app (move between form fields or cells). |
| **AI: On / Off** | Switch between 100% offline **Windows Ink** and online **Gemini Vision AI** hybrid mode. |
| **Send** | Immediately convert and send handwriting without waiting for the timer (sends `Enter` if canvas is empty). |
| **Sketch (Photo Icon)** | Save the current drawing as a tightly cropped PNG and insert a portable relative Markdown link (`![...](...)`). Uses the nearest `#` heading in local notebooks, or the active window title + timestamp in external apps. |
| **Undo (↶ / `Ctrl+Z`)** | Undoes the last stroke if drawing is active; if the canvas is empty, restores the last cleared/erased drawing (up to 20 snapshots). |
| **Clear** | Clears the canvas (saved to the undo stack). |
| **Ghost Canvas (Pointer Icon)** | **On:** Moving/clicking/scrolling with a physical mouse over the canvas passes straight through to the app underneath, while your stylus (including tablets in relative mouse mode) immediately captures ink. Hold **`Ctrl+Shift`** (**Hold-to-Draw**, indicated by a green badge in the footer) to temporarily draw with a regular mouse. Header and footer bars remain clickable. **Off:** Mouse can also draw on the canvas (manual override). |
| **Position Lock (Pin Icon)** | Locks the Mini Pad's position and size to prevent accidental dragging (ideal when using tablet-area driver mapping). |
| **Settings (Gear Icon)** | Opens the 4-tab Settings dialog. |
| **Fullscreen / Mini Pad** | Switches between Floating Mini Pad and Transparent Fullscreen Overlay (`Ctrl+Alt+M`). |
| **Minimize (`X`)** | Collapses the pad into a draggable **floating icon**. Clicking the floating icon restores the pad at its **exact original position and size** (preserving any unfinished strokes). Right-click the floating icon → **Hide Completely** to hide it. |
| **Opacity Slider (Footer)** | Live-adjusts canvas background opacity (Mini Pad `15%–100%`, Fullscreen `10%–100%`; remembered separately per mode). |
| **Auto-Send Delay (Footer)** | Cycles auto-send timeout (`1.5 s` → `2.5 s` → `3.5 s` → `5.0 s` → `Manual`). |
| **Output Target (Footer)** | Cycles between **Both (Screen+TXT)**, **Screen Only**, and **TXT Only** (`Ctrl+Alt+O`). |

---

## 3. Global Hotkeys & Stylus Gestures

### Hotkeys
- **`Ctrl + Alt + N`**: Show / hide the note pad (customizable in Settings).
- **`Ctrl + Alt + M`**: Toggle Mini Pad ↔ Fullscreen mode.
- **`Ctrl + Alt + O`**: Cycle output target (Both / Screen / TXT).
- **In-window (when focused / Fullscreen):** `Enter` (send immediately), `Ctrl + Z` (undo), `Esc` (hide), `Shift + Esc` (quit completely).

### Stylus Gestures
- **Back-Eraser:** Flip your stylus to erase strokes directly.
- **Scratch-out:** Scribble back and forth over a word to erase only the strokes underneath.
- **Navigation Gestures (optional, enable under Settings → Pen):**
  - **Enter Hook (`↵`) / Vertical Flick:** Insert a newline.
  - **Strike-Left (`←`):** Undo last stroke or restore cleared canvas.
  - **Flick-Right (`→`):** Send `Tab` key to active app.

---

## 4. Settings Dialog (4 Tabs)

1. **General:**
   - **Interface Language:** `Auto (System Language)`, `Türkçe`, `English`, or import any custom `.json` language pack via **`Import (.json)...`**.
   - **Handwriting Language:** `Auto (Multi-Language)` or any Windows Ink offline recognizer installed on your PC (dynamically populated via `GetRecognizers()`, with an inline note on installing missing Windows Handwriting packs).
   - **Notes Folder, Attachments Folder (Sketch PNG), Output Target, and Auto-Send Delay.**
2. **Appearance:** Mini Pad & Fullscreen opacity sliders, Ghost Canvas, and Position Lock.
3. **Pen:**
   - **Min. Pen Pressure Threshold:** Setting `0.07–0.10` filters accidental feather touches / stray commas and dots.
   - **Pressure Sensitivity, Jitter Stabilization (Adaptive Low-Pass), Palm Rejection, Navigation Gestures, and Turkish Diacritic Heuristic.**
4. **AI & Hotkeys:**
   - **Gemini API Key:** Stored securely in **Windows Credential Manager** (`keyring`), never written in plaintext to `config.json`.
   - **Fetch / Test Models:** Verifies your API key and populates available Gemini models live.
   - **Global Hotkeys & Hold-to-Draw Key** (default `ctrl+shift`).

---

## 5. Importing Custom UI Languages (`.json`)

You can add any language to InkScribe Pro without touching code:
1. Copy `assets/locales/en.json` and update `_meta`:
   ```json
   {
       "_meta": { "code": "de", "name": "Deutsch" },
       "btn.send": "Senden",
       "btn.clear": "Leeren"
   }
   ```
2. Open **Settings → General → Interface Language → `Import (.json)...`** and select your file.
3. Any untranslated keys automatically fall back to English.

---

## 6. Troubleshooting

- **Cannot type into Administrator windows:** Windows UIPI prevents standard-privilege apps from injecting keystrokes into elevated Admin windows; notes are still safely saved to your `.txt` notebook.
- **Stray dots/commas at the end of sentences:** Increase **Settings → Pen → Min. Pen Pressure Threshold** to `0.07–0.10`.
- **Mouse clicks don't reach the app underneath:** Make sure **Ghost Canvas** (pointer icon on the top bar) is enabled.
- **Using tablet-area driver mapping (VEIKK/Wacom/Huion):** Lock the pad with **Position Lock** (`📌`), and use `[X]` to collapse into the floating icon whenever you need the screen space — clicking the icon restores the pad to your exact mapped coordinates.
