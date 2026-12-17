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
