"""Unfinished runs: a bar on the tab of every kind (coordinates, logging, ignore, un-ignore), Resume goes on with the
saved run and its accounts, a new run of the same kind asks first, a run of another account cannot be resumed."""
from _harness import check, pump, run
import gui.app as ga
from core.config import AccountConfig

CODES = ["GC1AAAA", "GC2BBBB", "GC3CCCC", "GC4DDDD"]


def main(app):
    app.config.accounts = [AccountConfig(id="1", username="main", password="pw", is_default=True),
                           AccountConfig(id="2", username="second", password="pw")]
    app._refresh_header_combo(); app.acc_combo.set("main"); app._refresh_account_pickers("main")
    app.client = type("C", (), {"logged_in_username": "main", "rate_limit_handler": None})()
    mgr = app.checkpoint_mgr

    # a stopped ignore run for two accounts, a stopped logging run, an unfinished un-ignore run of another account
    mgr.begin_run("ignore", CODES, ["main", "second"], {"source_list": "BM1", "remove_from_source_list": True})
    mgr.record("ignore", "main", "GC1AAAA", True); mgr.record("ignore", "main", "GC2BBBB", True)
    mgr.mark_stopped("ignore")
    mgr.begin_run("logging", CODES, ["main"], {"log_type_key": "DNF", "date_str": "2026-01-02", "log_text": "hello",
                                               "code_dates": {}})
    mgr.begin_run("unignore", CODES, ["someone_else"], {})
    app._check_active_checkpoint(); pump(app, 0.4)
    check(bool(app.frame_resume_ignore.winfo_manager()) and bool(app.frame_resume_logging.winfo_manager())
          and bool(app.frame_resume_unignore.winfo_manager()), "a bar is shown for every kind with an unfinished run")
    check(not app.frame_resume_coords.winfo_manager(), "no bar for a kind without one")
    text = app.frame_resume_ignore.itemcget(app.frame_resume_ignore._text_id, "text")
    check("2 of 8" in text and "main" in text and "second" in text, f"the bar says how far it is and for which accounts ({text!r})")

    started = {}

    def fake(primary, name, extras, safety, run_one, log, item_count=0, open_client=None, session=None):
        started.update(name=name, extras=[a.username for a in extras], codes=list(session.state.all_gccodes),
                       resumed=session.resumed, done=sorted(session.handle("main").done()))
        session.end(keep_open=False)
        return {"total": 4, "success": 4, "failed": 0, "skipped": 0, "elapsed_seconds": 0.1}
    ga.run_on_accounts = fake
    shown = []
    ga.messagebox.showwarning = lambda title, text, **k: shown.append(text)

    # Resume: the saved codes, the saved extra account, what was done
    app._on_resume_ignore_clicked("ignore")
    for _ in range(50):
        if started:
            break
        pump(app, 0.1)
    check(started.get("extras") == ["second"] and started.get("codes") == CODES and started.get("done") == ["GC1AAAA", "GC2BBBB"]
          and started.get("resumed"), f"Resume goes on with the saved run ({started})")
    pump(app, 0.6)
    check(not mgr.has_unfinished("ignore") and not app.frame_resume_ignore.winfo_manager(), "a finished resume removes the bar")

    # a run that belongs to another account cannot be resumed
    started.clear()
    app._on_resume_ignore_clicked("unignore"); pump(app, 0.4)
    check(not started and shown and "someone_else" in shown[-1], "a run of another account is refused with a message")
    check(mgr.has_unfinished("unignore"), "... and stays saved")

    # starting a NEW run of a kind with an unfinished one asks first (the test dialog answers Cancel)
    app.txt_ignore_codes.insert("1.0", "GC9ZZZZ")
    app._start_ignore_run("unignore"); pump(app, 0.4)
    check(not app.is_running and mgr.has_unfinished("unignore"), "Cancel in the question starts nothing and keeps the saved run")
    ga.messagebox.askyesnocancel = lambda *a, **k: False            # "No": discard it, start the new run
    app._start_ignore_run("unignore")
    for _ in range(50):
        if started:
            break
        pump(app, 0.1)
    check(started.get("codes") == ["GC9ZZZZ"] and not started.get("resumed"), f"'No' discards the old run and starts the new one ({started})")

    # the logging bar resumes with ITS type, date and text, not with the form
    started.clear()
    ga.run_on_accounts = lambda *a, **k: (started.update(settings=dict(k["session"].state.settings), codes=list(k["session"].state.all_gccodes)),
                                          k["session"].end(keep_open=False), {"total": 4, "success": 4})[2]
    app.txt_gc_codes.delete("1.0", "end"); app.txt_gc_codes.insert("1.0", "GC8NEWCODE")
    app._on_resume_logging_clicked()
    for _ in range(50):
        if started:
            break
        pump(app, 0.1)
    check(started.get("settings", {}).get("log_type_key") == "DNF" and started.get("codes") == CODES
          and app.txt_gc_codes.get("1.0", "end").strip() == "GC8NEWCODE",
          f"logging resumes with the saved settings and leaves the code box alone ({started})")
    pump(app, 0.5)


run(main)
