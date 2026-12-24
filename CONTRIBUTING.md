# Contributing to InkScribe Pro

Thank you for your interest in contributing to **InkScribe Pro**! Contributions for bug fixes, tablet compatibility improvements, gesture tuning, and documentation are welcome.

---

## Development Setup

### Prerequisites
- **OS:** Windows 10 or Windows 11 (required for native WinRT `Windows.UI.Input.Inking` and Win32 `WS_EX_NOACTIVATE` / `RegisterHotKey` APIs)
- **Python:** 3.10+

### 1. Clone & Create Virtual Environment

```powershell
git clone https://github.com/radpy-v4/inkscribe-pro.git
cd inkscribe-pro
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
```

### 2. Run the Application

```powershell
.\.venv\Scripts\python.exe app.py
```

### 3. Run Automated Tests (Headless / Offscreen Qt)

All logic, safety, and PySide6 widget tests run without requiring a physical drawing tablet:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest tests/ -v
.\.venv\Scripts\python.exe -m compileall -q app.py src tests
```

### 4. Build & Self-Test Standalone `.exe`

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean TabletNotAlici.spec
$env:QT_QPA_PLATFORM = "offscreen"
.\dist\TabletNotAlici.exe --self-test
```

---

## Architecture & Guardrails

Please preserve these project invariants when submitting changes:

1. **Privacy & Explicit AI Consent:** Handwriting crops must **never** be sent to external APIs unless `config.ai_modu_aktif` and `config.ai_onay_verildi` are both `True`. Consent dialogs must always default to **No**.
2. **Secret Hygiene:** Never write newly entered API keys in plaintext to `config.json` or logs. Secrets are stored exclusively via `keyring` (Windows Credential Manager) or read from `GEMINI_API_KEY`.
3. **Note Content Privacy in Logs:** Never log recognized handwriting text; log only character counts or operation status.
4. **Non-Activating Mini Pad:** Mini Pad mode must preserve `WS_EX_NOACTIVATE` and `Qt.WindowDoesNotAcceptFocus` so typing focus in background apps (Word, Notion, VS Code) is never stolen.
5. **Clipboard Preservation:** Direct typing via `InputInjector` (`src/input.py`) must not overwrite or pollute the user's system clipboard.

---

## Pull Request Process

1. Create a descriptive feature or bugfix branch (`fix/tablet-eraser-offset`, `feat/custom-pen-width`).
2. Add or update unit tests in `tests/test_logic.py` or `tests/test_safety.py`.
3. Ensure `pytest tests/` and `python -m compileall app.py src tests` pass with zero errors.
4. Open a Pull Request filling out `.github/PULL_REQUEST_TEMPLATE.md` and noting any graphics tablet model tested (e.g., VEIKK, Wacom, XP-Pen, Huion, Surface Pen).
