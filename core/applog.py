"""
Log file for support: <data folder>/autologger.log (rotated, three files of at most 512 kB).

The windowed Windows .exe has no console, so without this file an error is invisible. It records
  - one header line per start (version, OS, Python, paths),
  - the lines of the app's console panel (so a bug report shows what happened before it),
  - every uncaught exception (main thread, worker threads and Tk callbacks) with its traceback.
Nothing here may ever raise: logging problems must not break the app.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import platform
import re
import sys
import threading
import traceback
from typing import Optional

LOG_NAME = "autologger.log"
_LOGGER_NAME = "gc_autologger"
_lock = threading.Lock()
_ready = False
_error_count = 0
_last_error = ""


def log_path() -> str:
    from core.config import get_base_dir
    return os.path.join(get_base_dir(), LOG_NAME)


def setup() -> Optional[str]:
    """Create the rotating file handler (idempotent). Returns the log file path, or None if it cannot be written."""
    global _ready
    with _lock:
        if _ready:
            return log_path()
        try:
            path = log_path()
            logger = logging.getLogger(_LOGGER_NAME)
            logger.setLevel(logging.INFO)
            logger.propagate = False
            for h in list(logger.handlers):
                logger.removeHandler(h)
            handler = logging.handlers.RotatingFileHandler(
                path, maxBytes=512 * 1024, backupCount=2, encoding="utf-8", delay=True)
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
            logger.addHandler(handler)
            _ready = True
            _write_header(logger)
            return path
        except Exception:
            return None


def _write_header(logger: logging.Logger) -> None:
    try:
        from core.version import __version__
        from core.config import get_base_dir
        logger.info("=" * 60)
        logger.info("GC Autologger %s | %s | Python %s%s | data folder: %s",
                    __version__, platform.platform(), platform.python_version(),
                    " (frozen exe)" if getattr(sys, "frozen", False) else "", get_base_dir())
    except Exception:
        pass


# Secrets must never end up in a file the user is asked to send around.
_SECRET = re.compile(r"(?i)(api[_-]?key|password|passwd|token|authorization|bearer)(['\"]?\s*[:=]\s*['\"]?)([^\s'\",}]+)")


def redact(text: str) -> str:
    return _SECRET.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text or "")


def write(message: str, level: str = "info") -> None:
    """Append one line (level: info / success / warning / error) to the log file."""
    global _error_count, _last_error
    try:
        if not _ready and setup() is None:
            return
        lvl = {"error": logging.ERROR, "warning": logging.WARNING}.get(level, logging.INFO)
        if lvl == logging.ERROR:
            _error_count += 1
            _last_error = message.splitlines()[0][:200] if message else ""
        logging.getLogger(_LOGGER_NAME).log(lvl, redact(str(message)).replace("\n", "\n    "))
    except Exception:
        pass


def reset() -> None:
    """Forget the file handler and the error counter (tests switch the data folder between tests)."""
    global _ready, _error_count, _last_error
    with _lock:
        logger = logging.getLogger(_LOGGER_NAME)
        for h in list(logger.handlers):
            try:
                h.close()
            except Exception:
                pass
            logger.removeHandler(h)
        _ready, _error_count, _last_error = False, 0, ""


def error_count() -> int:
    """Number of error lines / uncaught exceptions logged in this run (the exe self-test fails when > 0)."""
    return _error_count


def last_error() -> str:
    return _last_error


def is_destroyed_widget_noise(exc_type, exc, tb) -> bool:
    """CustomTkinter redraws a widget from a <Configure> event that was queued before the widget was destroyed
    (e.g. while tabs are rebuilt): Tk then answers "invalid command name .!ctk...". Harmless, so not an app error."""
    if exc_type is None or exc_type.__name__ != "TclError" or "invalid command name" not in str(exc):
        return False
    frames = traceback.extract_tb(tb)
    return any("customtkinter" in (f.filename or "").replace("\\", "/") for f in frames)


def log_exception(where: str, exc_type, exc, tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    if is_destroyed_widget_noise(exc_type, exc, tb):
        write(f"Ignored redraw of a destroyed widget in {where}: {exc}", "info")
        return
    write(f"Uncaught exception in {where}:\n{text}", "error")


def install_excepthooks(tk_root=None) -> None:
    """Route uncaught exceptions (main thread, threads, Tk callbacks) into the log file; the default handler still runs."""
    setup()
    previous = sys.excepthook

    def hook(exc_type, exc, tb):
        log_exception("main thread", exc_type, exc, tb)
        try:
            previous(exc_type, exc, tb)
        except Exception:
            pass
    sys.excepthook = hook

    prev_thread = getattr(threading, "excepthook", None)

    def thread_hook(args):
        log_exception(f"thread {getattr(args.thread, 'name', '?')}", args.exc_type, args.exc_value, args.exc_traceback)
        if prev_thread:
            try:
                prev_thread(args)
            except Exception:
                pass
    if prev_thread:
        threading.excepthook = thread_hook

    if tk_root is not None:
        original = tk_root.report_callback_exception

        def tk_hook(exc_type, exc, tb):
            log_exception("Tk callback", exc_type, exc, tb)
            if is_destroyed_widget_noise(exc_type, exc, tb):
                return                      # nothing to show the user (no stderr traceback either)
            try:
                original(exc_type, exc, tb)
            except Exception:
                pass
        tk_root.report_callback_exception = tk_hook


def tail(lines: int = 60) -> str:
    """Last lines of the log file (for the diagnostics report)."""
    try:
        with open(log_path(), "r", encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except Exception:
        return ""
