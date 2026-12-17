"""
Support report: everything needed to reproduce "it does not work on my machine" in one text block.

    python main.py --diagnose            # offline checks only
    python main.py --diagnose --online   # also checks geocaching.com / GitHub reachability and the saved session
    GC_Autologger.exe --diagnose         # the windowed exe has no console: the report is saved to diagnostics.txt
                                         # in the data folder, copied to the clipboard and its path is shown

The report never contains passwords, API keys or cookie values (only whether they exist).
"""

from __future__ import annotations

import os
import platform
import sys
import time
from typing import List, Optional

from core import applog
from core.version import __version__

REPORT_NAME = "diagnostics.txt"


def _section(out: List[str], title: str) -> None:
    out.append("")
    out.append(f"== {title}")


def _kv(out: List[str], key: str, value) -> None:
    out.append(f"{key}: {value}")


def _file_info(path: str) -> str:
    try:
        st = os.stat(path)
        return f"exists, {st.st_size} bytes, modified {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime))}"
    except FileNotFoundError:
        return "missing"
    except Exception as e:
        return f"unreadable ({e})"


def _pkg_version(name: str) -> str:
    try:
        from importlib import metadata
        return metadata.version(name)
    except Exception:
        try:
            __import__(name)
            return "installed (version unknown)"
        except Exception as e:
            return f"NOT AVAILABLE ({type(e).__name__}: {e})"


def _check_gui(out: List[str]) -> None:
    """Create (and immediately destroy) a hidden Tk window: catches a missing / broken Tk before the app does."""
    try:
        import tkinter
        _kv(out, "Tk / Tcl", f"{tkinter.TkVersion} / {tkinter.Tcl().eval('info patchlevel')}")
        root = tkinter.Tk()
        root.withdraw()
        try:
            _kv(out, "Hidden Tk window", "created OK")
            _kv(out, "Screen", f"{root.winfo_screenwidth()}x{root.winfo_screenheight()} px, "
                               f"{root.winfo_fpixels('1i'):.0f} dpi (scaling {root.winfo_fpixels('1i') / 96:.2f})")
            _kv(out, "Window system", root.tk.call("tk", "windowingsystem"))
        finally:
            root.destroy()
    except Exception as e:
        _kv(out, "Tk window", f"FAILED: {type(e).__name__}: {e}")


def _check_network(out: List[str]) -> None:
    try:
        import requests
    except Exception as e:
        _kv(out, "requests", f"NOT AVAILABLE ({e})")
        return
    for label, url in (("geocaching.com", "https://www.geocaching.com/"),
                       ("GitHub API (updates)", "https://api.github.com/")):
        t0 = time.time()
        try:
            r = requests.get(url, timeout=10, headers={"User-Agent": "GC-Autologger-diagnostics"})
            _kv(out, label, f"HTTP {r.status_code} in {time.time() - t0:.1f} s")
        except Exception as e:
            _kv(out, label, f"FAILED: {type(e).__name__}: {str(e)[:160]}")
    try:
        from core.client import GeocachingClient
        client = GeocachingClient(persist_cookies=False)      # read-only: never rewrites the saved cookies
        ok = client.is_logged_in()
        _kv(out, "Saved session", f"logged in as {client.logged_in_username}" if ok else "not logged in (no or expired cookies)")
    except Exception as e:
        _kv(out, "Saved session", f"check failed: {type(e).__name__}: {e}")


def collect(online: bool = False, gui_check: bool = True) -> str:
    """Build the report text."""
    from core.config import get_base_dir, get_bundle_dir, ConfigManager
    out: List[str] = [f"GC Autologger diagnostics  ({time.strftime('%Y-%m-%d %H:%M:%S')})"]

    _section(out, "Application")
    _kv(out, "Version", __version__)
    _kv(out, "Run mode", "packaged exe" if getattr(sys, "frozen", False) else "from source")
    _kv(out, "Executable", sys.executable)
    _kv(out, "Arguments", " ".join(sys.argv[1:]) or "(none)")

    _section(out, "System")
    _kv(out, "OS", platform.platform())
    _kv(out, "Machine", platform.machine())
    _kv(out, "Python", f"{platform.python_version()} ({platform.python_implementation()})")
    _kv(out, "Console attached", "yes" if sys.stdout is not None else "no (windowed exe)")
    try:
        import locale
        _kv(out, "Locale", locale.getlocale())
    except Exception:
        pass
    try:
        from core import i18n
        _kv(out, "System language (detected)", i18n.detect_system_language())
    except Exception as e:
        _kv(out, "System language (detected)", f"unknown ({e})")

    _section(out, "Libraries")
    for pkg in ("customtkinter", "requests", "urllib3", "Pillow", "playwright"):
        _kv(out, pkg, _pkg_version(pkg))
    try:
        from core.browser_support import browser_unavailable_reason
        reason = browser_unavailable_reason()
        _kv(out, "Browser fallback (Playwright)", "available" if reason is None else f"unavailable: {reason}")
    except Exception as e:
        _kv(out, "Browser fallback (Playwright)", f"check failed: {e}")

    _section(out, "Folders and files")
    base = get_base_dir()
    bundle = get_bundle_dir()
    _kv(out, "Data folder", base)
    _kv(out, "GC_AUTOLOGGER_HOME", os.environ.get("GC_AUTOLOGGER_HOME") or "(not set)")
    _kv(out, "Bundle folder", bundle)
    for name in ("config.json", "session_cookies.json", applog.LOG_NAME):
        _kv(out, name, _file_info(os.path.join(base, name)))
    runs = os.path.join(base, "runs")
    _kv(out, "runs/ (unfinished runs)", ", ".join(sorted(os.listdir(runs))) if os.path.isdir(runs) and os.listdir(runs) else "empty / missing")
    for rel in ("assets/icon.png", "assets/icon.ico", "config.example.json"):
        _kv(out, f"bundled {rel}", "OK" if os.path.exists(os.path.join(bundle, rel)) else "MISSING")

    _section(out, "Settings (secrets are not listed)")
    try:
        mgr = ConfigManager()
        cfg = mgr.config
        if mgr.load_error:
            _kv(out, "config.json problem", mgr.load_error)
        _kv(out, "Accounts", f"{len(cfg.accounts)} (passwords saved: {sum(1 for a in cfg.accounts if a.password)})")
        try:
            from core import i18n
            effective = i18n.normalize(cfg.gui.language) if cfg.gui.language else i18n.detect_system_language()
        except Exception:
            effective = "?"
        _kv(out, "Theme / language", f"{cfg.gui.theme} / {cfg.gui.language or 'system'} (UI uses: {effective})")
        _kv(out, "Answers to owners", f"mode={cfg.answer_mode}, default source={cfg.default_answer_source}, "
                                      f"{len(cfg.answer_templates)} template(s)")
        _kv(out, "AI", f"features={'on' if cfg.ai_features else 'off'}, {len(cfg.ai_profiles)} assistant(s), "
                       f"active key {'set' if cfg.ai.api_key else 'missing'}")
        _kv(out, "Excluded cache types", ", ".join(cfg.filters.excluded_types) or "none")
        _kv(out, "Pacing", f"{cfg.safety.min_delay_seconds}-{cfg.safety.max_delay_seconds} s, breather every "
                           f"{cfg.safety.breather_interval} items for {cfg.safety.breather_duration_seconds} s")
        _kv(out, "Auto update check", "on" if cfg.updates.auto_check else "off")
    except Exception as e:
        _kv(out, "Settings", f"could not be read: {type(e).__name__}: {e}")

    if gui_check:
        _section(out, "Graphics")
        _check_gui(out)

    if online:
        _section(out, "Network")
        _check_network(out)
    else:
        out.append("")
        out.append("(network checks skipped; add --online to test geocaching.com, GitHub and the saved session)")

    log_tail = applog.tail(60)
    if log_tail:
        _section(out, f"Last lines of {applog.LOG_NAME}")
        out.append(log_tail.rstrip())
    return "\n".join(out) + "\n"


def save_report(text: str) -> Optional[str]:
    """Write the report to <data folder>/diagnostics.txt. Returns the path (None if it could not be written)."""
    try:
        from core.config import get_base_dir
        path = os.path.join(get_base_dir(), REPORT_NAME)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path
    except Exception:
        return None


def run_command(online: bool = False, dialog: bool = True) -> int:
    """`--diagnose`: print (when there is a console), save, and on the windowed exe show where the report went."""
    applog.setup()
    text = collect(online=online)
    path = save_report(text)
    have_console = sys.stdout is not None
    if have_console:
        try:
            print(text)
            if path:
                print(f"(saved to {path})")
        except Exception:
            have_console = False
    if not have_console and dialog:           # windowed exe: the only way to tell the user something is a dialog
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            try:
                root.clipboard_clear()
                root.clipboard_append(text)
                root.update()
            except Exception:
                pass
            messagebox.showinfo(
                "GC Autologger - diagnostics",
                "The diagnostics report was copied to the clipboard"
                + (f" and saved to:\n\n{path}" if path else ".") + "\n\nPaste it into your message.")
            root.destroy()
        except Exception:
            pass
    return 0
