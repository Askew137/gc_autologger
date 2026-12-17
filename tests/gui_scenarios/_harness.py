"""Helpers for GUI scenarios. A scenario is a plain script run in its own process by tests/test_gui.py:
it builds the real UltimateApp (data folder from GC_AUTOLOGGER_HOME, language from the config), drives it through
`pump()` (no mainloop) and reports with check(); a failed check makes the process exit with 1."""
import os
import sys
import threading
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

_failures = []


def check(cond, message):
    print(("ok    " if cond else "FAIL  ") + message, flush=True)
    if not cond:
        _failures.append(message)


def finish():
    sys.exit(1 if _failures else 0)


def run(main):
    """Build the real app, run `main(app)` in a helper thread while the main thread runs the Tk mainloop (Tk only accepts
    calls from other threads - e.g. the answer-window worker - while the mainloop runs). Any exception is a failure.
    The process ends with os._exit(): tearing Tk down while helper threads still talk to it can hang or crash."""
    app = make_app()

    def leave(code):
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)

    def body():
        try:
            time.sleep(0.4)
            app._reveal_window()
            app.root.geometry("1050x860+40+40")
            time.sleep(0.4)
            main(app)
            from core import applog
            check(applog.error_count() == 0, f"no uncaught exceptions / errors logged ({applog.last_error()})")
        except SystemExit:
            pass
        except BaseException:
            traceback.print_exc()
            _failures.append("scenario crashed")
        leave(1 if _failures else 0)

    threading.Thread(target=body, daemon=True).start()
    watchdog = threading.Timer(150, lambda: (print("FAIL  scenario timed out", flush=True), leave(2)))
    watchdog.daemon = True
    watchdog.start()
    app.root.mainloop()
    leave(1 if _failures else 0)


def pump(app, seconds=0.2):
    """Let the UI (running in the main thread) handle events for a while."""
    time.sleep(seconds)


def wait_for(app, condition, timeout=8.0, what="condition"):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if condition():
                return True
        except Exception:
            pass
        time.sleep(0.02)
    check(False, f"timed out waiting for {what}")
    return False


def make_app():
    """The real app, message boxes answered automatically (a modal dialog would hang the test)."""
    import gui.app as ga
    for name in ("showinfo", "showwarning", "showerror"):
        setattr(ga.messagebox, name, lambda *a, **k: None)
    for name in ("askyesno", "askokcancel", "askretrycancel"):
        setattr(ga.messagebox, name, lambda *a, **k: True)
    ga.messagebox.askyesnocancel = lambda *a, **k: None
    return ga.UltimateApp()


def in_thread(fn):
    box = {}

    def target():
        box["result"] = fn()
        box["done"] = True
    t = threading.Thread(target=target, daemon=True)
    t.start()
    return box, t


EARTH_PAYLOAD = {"gccode": "GC845QZ", "name": "Taschen aus Stein", "cache_type": "EarthCache", "owner_name": "geoowner",
                 "owner_guid": "abc", "note": "Poznámka: 1) 12 m 2) Kalkstein",
                 "extracted_answers": "1) 12 m\n2) Kalkstein", "listing": "Listing text\nQuestion 1...",
                 "default_template_name": "", "default_source": "note"}
