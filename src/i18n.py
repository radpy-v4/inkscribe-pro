"""Lightweight, extensible JSON i18n manager with user-imported locale support."""

import json
import locale
import os
import re
import shutil

from .config import APP_DIR, logger
from .icons import get_assets_dir

_LANG_CODE_RE = re.compile(r"^[a-z]{2,5}(?:-[a-z0-9]{2,8})?$")


def _detect_system_lang():
    """Return 2-letter lowercase system language code (e.g. 'tr', 'en')."""
    try:
        from PySide6.QtCore import QLocale
        name = QLocale.system().name() or ""
        if name:
            return name.split("_")[0].split("-")[0].lower()
    except Exception:
        pass
    try:
        loc = locale.getlocale()[0] or ""
        if loc:
            return loc.split("_")[0].split("-")[0].lower()
    except Exception:
        pass
    return "en"


class LocalizationManager:
    """Loads built-in (assets/locales/) and user-imported (<app_dir>/locales/) JSON language packs."""

    def __init__(self, app_dir=None, lang="auto"):
        self.app_dir = app_dir or APP_DIR
        self.builtin_dir = os.path.join(get_assets_dir(), "locales")
        self.user_dir = os.path.join(self.app_dir, "locales")
        self._catalogs = {}   # code -> dict[str, str]
        self._meta = {}       # code -> {"code": ..., "name": ...}
        self._requested_lang = "auto"
        self._active_lang = "en"
        self.reload_catalogs()
        self.set_language(lang)

    def _load_dir(self, directory):
        if not directory or not os.path.isdir(directory):
            return
        for fname in sorted(os.listdir(directory)):
            if not fname.lower().endswith(".json"):
                continue
            path = os.path.join(directory, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    continue
                meta = data.get("_meta") if isinstance(data.get("_meta"), dict) else {}
                code = str(meta.get("code") or os.path.splitext(fname)[0]).strip().lower()
                if not _LANG_CODE_RE.match(code):
                    continue
                name = str(meta.get("name") or code.upper()).strip()
                strings = {k: str(v) for k, v in data.items() if k != "_meta" and isinstance(v, (str, int, float))}
                # Merge so user overrides extend built-in keys cleanly
                existing = self._catalogs.get(code, {})
                existing.update(strings)
                self._catalogs[code] = existing
                self._meta[code] = {"code": code, "name": name}
            except Exception as exc:
                logger.warning(f"[i18n] Dil dosyası okunamadı ({path}): {exc}")

    def reload_catalogs(self):
        self._catalogs = {}
        self._meta = {}
        self._load_dir(self.builtin_dir)
        self._load_dir(self.user_dir)

    def available_languages(self):
        """Return sorted list of (code, display_name) for all built-in and user-imported locales."""
        items = [(code, info["name"]) for code, info in self._meta.items()]
        items.sort(key=lambda pair: (0 if pair[0] == "tr" else (1 if pair[0] == "en" else 2), pair[1].lower()))
        return items

    def set_language(self, lang):
        req = str(lang or "auto").strip().lower()
        self._requested_lang = req
        if req == "auto":
            sys_lang = _detect_system_lang()
            if sys_lang in self._catalogs:
                self._active_lang = sys_lang
            elif "en" in self._catalogs:
                self._active_lang = "en"
            elif "tr" in self._catalogs:
                self._active_lang = "tr"
            else:
                self._active_lang = next(iter(self._catalogs), "en")
        elif req in self._catalogs:
            self._active_lang = req
        else:
            self._active_lang = "en" if "en" in self._catalogs else next(iter(self._catalogs), "en")
        return self._active_lang

    @property
    def active_language(self):
        return self._active_lang

    def import_language_file(self, source_path):
        """Validate and copy a user-provided .json language pack into <app_dir>/locales/."""
        if not source_path or not os.path.isfile(source_path):
            raise ValueError("File not found.")
        with open(source_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object.")
        meta = data.get("_meta") if isinstance(data.get("_meta"), dict) else {}
        raw_code = str(meta.get("code") or os.path.splitext(os.path.basename(source_path))[0]).strip().lower()
        if not _LANG_CODE_RE.match(raw_code):
            raise ValueError(f"Invalid language code '{raw_code}'. Use e.g. 'de', 'fr', 'es'.")
        string_count = sum(1 for k, v in data.items() if k != "_meta" and isinstance(v, str))
        if string_count == 0:
            raise ValueError("No translation keys found in JSON.")
        name = str(meta.get("name") or raw_code.upper()).strip()
        os.makedirs(self.user_dir, exist_ok=True)
        dest_path = os.path.join(self.user_dir, f"{raw_code}.json")
        if os.path.abspath(source_path) != os.path.abspath(dest_path):
            shutil.copyfile(source_path, dest_path)
        self.reload_catalogs()
        return raw_code, name

    def t(self, key, **kwargs):
        """Translate `key` with fallback active -> en -> tr -> key, formatting any kwargs."""
        val = (
            self._catalogs.get(self._active_lang, {}).get(key)
            or self._catalogs.get("en", {}).get(key)
            or self._catalogs.get("tr", {}).get(key)
            or key
        )
        if kwargs:
            try:
                return val.format(**kwargs)
            except Exception:
                return val
        return val


_GLOBAL_I18N = None


def get_i18n(app_dir=None, lang=None):
    global _GLOBAL_I18N
    if _GLOBAL_I18N is None or (
        app_dir is not None and os.path.abspath(app_dir) != os.path.abspath(_GLOBAL_I18N.app_dir)
    ):
        hedef_lang = lang if lang is not None else (_GLOBAL_I18N._requested_lang if _GLOBAL_I18N is not None else "auto")
        _GLOBAL_I18N = LocalizationManager(app_dir=app_dir, lang=hedef_lang)
    elif lang is not None:
        _GLOBAL_I18N.set_language(lang)
    return _GLOBAL_I18N


def set_global_language(lang, app_dir=None):
    mgr = get_i18n(app_dir=app_dir)
    return mgr.set_language(lang)


def t(key, **kwargs):
    return get_i18n().t(key, **kwargs)
