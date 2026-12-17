"""
Tiny translation layer for the GUI.

Source language is English: the English text itself is the lookup key, so a missing translation simply
shows the English text and nothing can break. Catalogs live in gui/locale/<code>.py (a dict CATALOG).

    tr("Start bulk logging")                 -> "Spustit hromadné logování" (cs)
    tr("Done: {n} caches", n=5)              -> "Hotovo: 5 keší"             (placeholders use str.format)
    src("Spustit hromadné logování")         -> "Start bulk logging"        (reverse lookup for widgets whose
                                                                              displayed value is compared in code)

The language is chosen once at start (Settings > Language, applied after a restart), so UI code may call tr()
while building widgets and while running.
"""
from __future__ import annotations

import locale
import os
import sys
from typing import Dict

LANGUAGES: Dict[str, str] = {"en": "English", "cs": "Čeština", "de": "Deutsch"}

_lang = "en"
_catalog: Dict[str, str] = {}
_reverse: Dict[str, str] = {}
_help: Dict[str, tuple] = {}


def detect_system_language() -> str:
    """Best guess from the OS/user locale; falls back to English."""
    forced = os.environ.get("GC_AUTOLOGGER_LANG", "")      # override for tests / support
    if normalize(forced):
        return normalize(forced)
    candidates = []
    if sys.platform.startswith("win"):
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
                candidates.append(buf.value)
        except Exception:
            pass
    try:
        candidates.append(locale.getlocale()[0] or "")
    except Exception:
        pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        candidates.append(os.environ.get(var, ""))
    for cand in candidates:
        code = (cand or "").replace("-", "_").split("_")[0].lower()
        if code in LANGUAGES:
            return code
    return "en"


def normalize(code: str) -> str:
    code = (code or "").strip().lower()
    return code if code in LANGUAGES else ""


def set_language(code: str) -> str:
    """Select the UI language (unknown / empty = system language). Returns the code in use."""
    global _lang, _catalog, _reverse, _help
    code = normalize(code) or detect_system_language()
    catalog: Dict[str, str] = {}
    help_texts: Dict[str, tuple] = {}
    if code == "cs":
        from gui.locale import cs
        catalog, help_texts = cs.CATALOG, cs.HELP
    elif code == "de":
        from gui.locale import de
        catalog, help_texts = de.CATALOG, de.HELP
    _lang, _catalog, _help = code, catalog, help_texts
    _reverse = {}
    for en, tr_text in catalog.items():
        _reverse.setdefault(tr_text, en)
    return code


def help_text(key: str):
    """(title, body) of a help topic in the current language, or None when it is not translated."""
    return _help.get(key)


def current_language() -> str:
    return _lang


def tr(text: str, **fmt) -> str:
    """Translate an English UI text; extra keyword arguments fill {placeholders}."""
    out = _catalog.get(text, text)
    if fmt:
        try:
            return out.format(**fmt)
        except (KeyError, IndexError, ValueError):
            try:
                return text.format(**fmt)
            except Exception:
                return out
    return out


def src(displayed: str) -> str:
    """Map a displayed (possibly translated) text back to its English source; unknown texts pass through."""
    return _reverse.get(displayed, displayed)
