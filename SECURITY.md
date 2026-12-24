# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :---: |
| `3.0.x` (PySide6) | ✅ |
| `< 3.0` (Legacy Tkinter) | ❌ |

---

## Security & Privacy Model

InkScribe Pro handles handwritten notes, global keyboard shortcuts, and optional cloud AI requests. Its security boundaries are designed as follows:

- **Offline-by-Default Cloud Consent:** No handwriting images are transmitted to Google Gemini servers until the user explicitly grants consent (`default = No`). Without an API key or consent, recognition runs 100% locally via Windows Ink (`winrt.windows.ui.input.inking`).
- **OS Credential Storage (`keyring` / DPAPI):** Gemini API keys entered through Settings are stored in **Windows Credential Manager** via `keyring` and are never persisted in plaintext inside `config.json`.
- **Foreground Window & UIPI Verification:** Before injecting recognized characters (`src/input.py`), InkScribe Pro verifies that the recorded target `HWND` is still valid, brings/checks foreground state, serializes keystrokes with a mutex lock, and detects elevated (Administrator / UIPI) target windows rather than failing silently.
- **Zero Plaintext Note Logging:** Log files (`not_alici.log`, capped at 128 KB `WARNING`/`ERROR`) never record user note contents or API keys.
- **No Clipboard Snooping or Overwrite:** Text delivery uses direct Unicode keystroke injection rather than overwriting the Windows clipboard or leaking notes into `Win + V` clipboard history.

---

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities (such as credential leakage, unintended command execution via auto-type, or arbitrary file write).

Instead, please report vulnerabilities privately through **[GitHub Private Vulnerability Reporting](https://github.com/radpy-v4/inkscribe-pro/security/advisories/new)** on this repository.

Please include:
1. Windows version (Windows 10 / 11 build) and running mode (source `.venv` vs standalone `TabletNotAlici.exe`).
2. Minimal steps to reproduce the issue.
3. Expected vs. actual impact.

We aim to acknowledge reports within **72 hours** and publish a fix and advisory as quickly as possible.
