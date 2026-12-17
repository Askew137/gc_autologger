import json
import os
import sys
import threading

import pytest

from conftest import write_config


def test_redact_hides_secrets():
    from core.applog import redact
    text = 'api_key=sk-SECRET123 password: "hunter2" Authorization: Bearer abc.def {"token": "tok123"}'
    out = redact(text)
    for secret in ("sk-SECRET123", "hunter2", "tok123"):
        assert secret not in out
    assert "api_key=***" in out


def test_log_file_written_and_errors_counted(home):
    from core import applog
    before = applog.error_count()
    applog.write("hello info", "info")
    applog.write("something failed password=abc", "error")
    text = open(applog.log_path(), encoding="utf-8").read()
    assert "hello info" in text and "something failed" in text and "abc" not in text
    assert applog.error_count() == before + 1
    assert os.path.dirname(applog.log_path()) == str(home)


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_uncaught_exceptions_are_logged(home):
    from core import applog
    old_hook, old_thread = sys.excepthook, threading.excepthook
    try:
        applog.install_excepthooks()
        t = threading.Thread(target=lambda: 1 / 0, name="boom-thread")
        t.start(); t.join()
        try:
            raise ValueError("main boom")
        except ValueError:
            sys.excepthook(*sys.exc_info())
    finally:
        sys.excepthook, threading.excepthook = old_hook, old_thread
    text = open(applog.log_path(), encoding="utf-8").read()
    assert "boom-thread" in text and "ZeroDivisionError" in text and "main boom" in text


def test_diagnostics_report_has_no_secrets(home):
    write_config(home, accounts=[{"id": "1", "username": "tester", "password": "hunter2-PASSWORD", "is_default": True}],
                 ai={"enabled": True, "provider": "openai", "api_key": "sk-SUPERSECRET", "model": "m", "base_url": "",
                     "thinking_budget": 0, "system_prompts": [], "system_prompt": ""})
    (home / "session_cookies.json").write_text(json.dumps({"tester": {"cookie": "COOKIEVALUE-XYZ"}}))
    from core import diagnostics
    text = diagnostics.collect(online=False, gui_check=False)
    for needle in ("hunter2-PASSWORD", "sk-SUPERSECRET", "COOKIEVALUE-XYZ"):
        assert needle not in text
    for section in ("== Application", "== System", "== Libraries", "== Folders and files", "== Settings"):
        assert section in text
    assert "Accounts: 1 (passwords saved: 1)" in text
    assert "session_cookies.json: exists" in text
    path = diagnostics.save_report(text)
    assert path and os.path.basename(path) == "diagnostics.txt"


def test_home_override(tmp_path, monkeypatch):
    import core.config as cc
    monkeypatch.setattr(cc, "_CACHED_BASE_DIR", None)
    monkeypatch.setenv("GC_AUTOLOGGER_HOME", str(tmp_path))
    assert cc.get_base_dir() == str(tmp_path)
    other = tmp_path / "other"
    monkeypatch.setenv("GC_AUTOLOGGER_HOME", str(other))      # created on demand, wins over the cached value
    assert cc.get_base_dir() == str(other) and other.is_dir()


def test_destroyed_ctk_widget_redraw_is_not_an_app_error(home):
    """Seen on CI: customtkinter redraws a widget that was just destroyed -> TclError 'invalid command name'."""
    import tkinter
    from core import applog
    applog.setup()
    fake_tb = None
    try:
        exec(compile("raise _tk.TclError('invalid command name \".!ctkcanvas\"')", "/x/customtkinter/draw.py", "exec"),
             {"_tk": tkinter})
    except tkinter.TclError as e:
        import sys
        fake_tb = sys.exc_info()
    applog.log_exception("Tk callback", *fake_tb)
    assert applog.error_count() == 0
    try:
        raise tkinter.TclError("invalid command name \".!x\"")      # same message but raised from app code
    except tkinter.TclError:
        import sys
        applog.log_exception("Tk callback", *sys.exc_info())
    assert applog.error_count() == 1
