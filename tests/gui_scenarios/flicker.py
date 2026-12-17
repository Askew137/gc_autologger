"""Clicking irrelevant cache type icons must not touch the answers row (no flicker); mode changes keep their locks."""
from _harness import check, make_app, pump, run

import gui.app as ga


def main(app):
    calls = []
    seg = app.seg_answers
    orig_cfg = seg.configure
    seg.configure = lambda *a, **k: (calls.append(("seg.configure", k)), orig_cfg(*a, **k))[1]
    orig_grid = app.answers_row.grid
    app.answers_row.grid = lambda *a, **k: (calls.append("grid"), orig_grid(*a, **k))[1]
    toggle = app.filter_bar_logger._toggle

    calls.clear()
    for key in ("traditional", "traditional", "multi"):
        toggle(key); pump(app, 0.1)
    check(calls == [], f"irrelevant type clicks do not touch the answers row ({calls})")

    toggle("earth"); toggle("virtual"); pump(app, 0.2)
    check(seg.cget("state") == "normal", "EarthCache + Virtual both excluded -> row stays usable")
    calls.clear()
    toggle("earth"); pump(app, 0.2)
    check(seg.cget("state") == "normal", "EarthCache back on -> row is usable")

    app.logger_mode_seg.set(ga.tr("Edit logs")); app._on_logger_mode_changed(ga.tr("Edit logs")); pump(app, 0.2)
    check(len(app._answers_seg_values) == 3, "edit mode: three answer choices")
    app._on_answer_mode_selected(ga.tr("Send only")); pump(app, 0.2)
    check(app.combo_log_type.cget("state") == "disabled", "'Send only' locks the log type")
    app.logger_mode_seg.set(ga.tr("Edit logs")); app._on_logger_mode_changed(ga.tr("Edit logs")); pump(app, 0.2)
    check(app.combo_log_type.cget("state") == "disabled", "re-clicking the same mode keeps the lock")


run(main)
