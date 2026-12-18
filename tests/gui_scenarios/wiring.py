"""What the Start button passes to the operations in every mode (type / date / text / answers / filters)."""
from _harness import check, make_app, pump, run, wait_for

import gui.app as ga

seen = {}


class FakeLogger:
    def __init__(self, *a): pass
    def _done(self, key, kw): seen[key] = kw; return {"total": 0, "success": 0, "failed": 0, "failed_items": []}
    def run_send_concepts(self, **kw): return self._done("drafts", kw)
    def run_edit_log(self, codes, **kw): return self._done("edit", kw)
    def run_log(self, codes, **kw): return self._done("create", kw)


def main(app):
    app.config.answer_mode = "log"

    def go(label):
        app.logger_mode_seg.set(ga.tr(label))
        app._on_logger_mode_changed(ga.tr(label))
        pump(app, 0.1)

    def start(label, key, prepare=None):
        seen.pop(key, None)
        go(label)
        app.txt_gc_codes.delete("1.0", "end")
        app.txt_gc_codes.insert("1.0", "GC1AAA")
        if prepare:
            prepare()
        app.is_running = False
        app._start_bulk_logging()
        wait_for(app, lambda: key in seen, what=f"{key} call")
        # the UI thread unlocks the widgets one after another (slower on CI): wait for the last ones
        wait_for(app, lambda: not app._run_locked and app.combo_drafts_source.cget("state") != "disabled",
                 what="the finished run to unlock the settings")
        return seen[key]

    kw = start("Send drafts", "drafts")
    check((kw["answer_mode"], kw["log_type_key"], kw["date_str"]) == ("log", None, None), "drafts: nothing given -> nothing changed")
    check(kw["keep_original_type"] and kw["keep_original_date"] and kw["keep_original_text"], "drafts: keep type/date/text")
    check(bool(kw["on_ask_answer"]), "drafts: answers handler is passed")

    def fill():
        app.combo_log_type.set(app.LOG_TYPE_DISPLAY["FOUND"])
        app._set_entry_text(app.entry_date, "05-12-2026")
        app.txt_log_message.delete("1.0", "end")
        app.txt_log_message.insert("1.0", "Hello")
    kw = start("Send drafts", "drafts", fill)
    check(kw["log_type_key"] == "FOUND" and kw["date_str"] == "2026-12-05" and kw["log_text"] == "Hello", "drafts: given values are passed")
    check(not (kw["keep_original_type"] or kw["keep_original_date"] or kw["keep_original_text"]), "drafts: keep flags off when values are given")

    # drafts of another account: offered from the stored accounts, never the active one, never saved
    from core.config import AccountConfig
    app.config.accounts = [AccountConfig(id="1", username="main", password="pw", is_default=True),
                           AccountConfig(id="2", username="second", password="pw"),
                           AccountConfig(id="3", username="nopass", password="")]
    app._refresh_header_combo(); app.acc_combo.set("main"); app.client.logged_in_username = "main"
    app._refresh_account_pickers("main"); pump(app, 0.2)
    check(list(app.combo_drafts_source.cget("values")) == [ga.tr("This account"), "second"],
          f"drafts source offers the other accounts with a password ({app.combo_drafts_source.cget('values')})")
    check(app.combo_drafts_source.get() == ga.tr("This account"), "drafts source starts on this account")
    kw = start("Send drafts", "drafts")
    check(kw["source_client"] is None and kw["source_name"] == "", "drafts: own account -> no source client")

    opened = []
    ga.open_account_client = lambda acc, handler=None: (opened.append(acc.username) or object(), "ok")
    def pick_second():
        app.combo_drafts_source.set("second"); app._update_drafts_source_hint()
    kw = start("Send drafts", "drafts", pick_second)
    check(opened == ["second"] and kw["source_client"] is not None and kw["source_name"] == "second",
          "drafts: the chosen account's client is passed")
    check(app.chk_delete_drafts.winfo_manager() == "pack", "delete-after-logging tick is offered for another account")
    kw = start("Send drafts", "drafts", lambda: (pick_second(), app.var_delete_drafts.set(True)))
    check(kw["delete_source_drafts"] is True, "drafts: delete_source_drafts is passed when ticked")
    app.combo_drafts_source.set(ga.tr("This account")); app._update_drafts_source_hint()
    check(not app.chk_delete_drafts.winfo_manager() and not app.var_delete_drafts.get(),
          f"tick disappears and resets for own account (manager={app.chk_delete_drafts.winfo_manager()!r}, value={app.var_delete_drafts.get()})")
    pick_second()
    check("second" in app.lbl_drafts_hint.cget("text") and "main" in app.lbl_drafts_hint.cget("text"), "the hint names both accounts")
    app._refresh_account_pickers("second"); pump(app, 0.2)
    check(app.combo_drafts_source.get() == ga.tr("This account"), "switching the active account resets a source that became the active one")
    app.combo_drafts_source.set(ga.tr("This account")); app._update_drafts_source_hint()

    # Import from console: codes mentioned in the console, optionally only the ones with a problem
    app.txt_console.delete("1.0", "end")
    app.txt_console.insert("end", "[1/3] GC1AAA ✅ done\n[2/3] GC2BBB ❌ Failed to log\nGCs and GC codes are words\n[3/3] GC3CCC (LD1) ⚠️ kept\n")
    app.txt_gc_codes.delete("1.0", "end")
    ga.messagebox.askyesnocancel = lambda *a, **k: True
    app._import_codes_from_console()
    check(sorted(app.txt_gc_codes.get("1.0", "end").split()) == ["GC2BBB", "GC3CCC"], "console import: only the codes with a problem")
    app.txt_gc_codes.delete("1.0", "end")
    ga.messagebox.askyesnocancel = lambda *a, **k: False
    app._import_codes_from_console()
    check(sorted(app.txt_gc_codes.get("1.0", "end").split()) == ["GC1AAA", "GC2BBB", "GC3CCC"], "console import: all codes (no GCs/GC words)")
    app._import_codes_from_console()
    check(len(app.txt_gc_codes.get("1.0", "end").split()) == 3, "console import: codes already in the box are not added twice")
    ga.messagebox.askyesnocancel = lambda *a, **k: None
    app.txt_gc_codes.delete("1.0", "end")
    app._import_codes_from_console()
    check(not app.txt_gc_codes.get("1.0", "end").strip(), "console import: Cancel imports nothing")

    # Subtract imported codes: the import buttons turn red and remove codes from the box
    red = ga.theme.ACCENT_RED
    normal = app.btn_import_gpx.cget("fg_color")
    app.txt_gc_codes.delete("1.0", "end")
    app.txt_gc_codes.insert("1.0", "[05-12-2026]\nGC1AAA, GC2BBB GC3CCC\nGC4DDD\n\n[06-12-2026]\ngc5eee GC6FFF\n")
    app.var_subtract_codes.set(True); app._on_subtract_codes_changed()
    check(all(b.cget("fg_color") == red for b, _, _ in app._import_buttons), "subtract: all five import / load buttons are red")
    check(app.btn_my_finds.cget("fg_color") == red and app.btn_copy_user.cget("fg_color") == red, "subtract: My finds / Copy user are red too")
    check(app.btn_import_console.cget("fg_color") == red and app.chk_subtract_codes.cget("fg_color") != red, "subtract: only the import buttons")
    ga.messagebox.askyesnocancel = lambda *a, **k: False
    app._import_codes_from_console()                               # codes of the console: GC1AAA GC2BBB GC3CCC (GC9ZZZ is not in the box)
    text = app.txt_gc_codes.get("1.0", "end")
    check(text.split() == ["[05-12-2026]", "GC4DDD", "[06-12-2026]", "gc5eee", "GC6FFF"], f"subtract: console codes removed, rest kept ({text!r})")
    check(not app.var_subtract_codes.get() and app.btn_import_gpx.cget("fg_color") == normal, "subtract: the tick clears itself after the import")
    n = app._remove_codes_from_box(["GC5EEE", "GC9ZZZ"])
    check(n == 1 and "gc5eee" not in app.txt_gc_codes.get("1.0", "end") and "GC6FFF" in app.txt_gc_codes.get("1.0", "end"), "subtract: case-insensitive, unknown code ignored")
    # My finds / Copy user: the fetched codes are removed instead of replacing the box
    class FakeCopier:
        found_dates = {}
        def __init__(self, *a): pass
        def fetch_user_logged_caches(self, user, pw, start, on_log=None, end_date_str=None, filters=None):
            FakeCopier.filters = filters
            return ["GC4DDD"]
    ga.UserLogCopier = FakeCopier
    app.var_subtract_codes.set(True); app._on_subtract_codes_changed()
    app.txt_gc_codes.delete("1.0", "end"); app.txt_gc_codes.insert("1.0", "GC4DDD GC6FFF\n")
    app._start_user_finds_fetch("someone", None, "2026-12-01", "2026-12-01")
    wait_for(app, lambda: "GC4DDD" not in app.txt_gc_codes.get("1.0", "end"), what="user finds subtracted")
    check(app.txt_gc_codes.get("1.0", "end").split() == ["GC6FFF"] and FakeCopier.filters is None and not app.var_subtract_codes.get(),
          "subtract: the codes of a user's logs are removed (no type filter), tick clears")
    app.var_subtract_codes.set(False); app._on_subtract_codes_changed()
    check(all(b.cget("fg_color") == normal for b, _, _ in app._import_buttons), "subtract off: buttons look normal again")

    kw = start("Edit logs", "edit")
    check(kw["keep_original_type"] and kw["keep_original_date"] and kw["keep_original_text"] and kw["log_type_key"] is None,
          "edit: untouched fields keep the original")

    kw = start("Create logs", "create")
    check(kw["log_type_key"] == "FOUND" and kw["answer_mode"] == "log", "create: Found it + answers 'log'")
    check(len(kw["date_str"]) == 10, "create: date is today")

    app._on_answer_mode_selected(ga.tr("Send only"))
    kw = start("Create logs", "create")
    check(kw["answer_mode"] == "only", "create: 'Send only' passes answer_mode=only")


ga.CacheLogger = FakeLogger
run(main)
