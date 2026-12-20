"""Language / theme switching and translated labels map back to the right internal values (run for en, cs, de)."""
from _harness import check, make_app, pump, run, wait_for, in_thread, EARTH_PAYLOAD

import gui.app as ga
from core.i18n import tr


def main(app):
    C = app.config
    lang = app.language
    check(lang in ("en", "cs", "de"), f"UI language is {lang}")

    wanted = {"Create logs": "CREATE", "Edit logs": "EDIT", "Send drafts": "DRAFTS", "Delete logs": "DELETE"}
    for en, mode in wanted.items():
        label = tr(en)
        app.logger_mode_seg.set(label); app._on_logger_mode_changed(label); pump(app, 0.1)
        check(app.logger_mode_var.get() == mode, f"mode label {label!r} -> {mode}")

    label = tr("Send & log"); app.seg_answers.set(label); app._on_answer_mode_selected(label)
    check(C.answer_mode == "log", f"answer mode {label!r} -> log")
    app._on_answer_mode_selected(tr("Off")); check(C.answer_mode == "off", "answer mode Off")

    app.combo_log_type.set(app.LOG_TYPE_DISPLAY["DNF"])
    shown = app.combo_log_type.get()
    check(next(k for k, v in app.LOG_TYPE_DISPLAY.items() if v == shown) == "DNF", f"log type {shown!r} -> DNF")
    app.ai_default_source_combo.set(tr("Blank")); app._on_default_source_changed(tr("Blank"))
    check(C.default_answer_source == "blank", "default answer source Blank")

    app._show_settings(True); pump(app, 0.2)
    other = {"cs": "Deutsch", "de": "English", "en": "Čeština"}[lang]
    code = {"Deutsch": "de", "English": "en", "Čeština": "cs"}[other]
    app.combo_language.set(other); app._on_appearance_changed(); pump(app, 0.2)
    check(C.gui.language == code and bool(app.restart_row.winfo_ismapped()), f"choosing {other} is saved and asks for a restart")
    app.seg_theme.set(tr("Light")); app._on_appearance_changed()
    check(C.gui.theme == "light", "theme Light is saved")
    app.combo_language.set({"cs": "Čeština", "de": "Deutsch", "en": "English"}[lang]); app.seg_theme.set(tr("Dark"))
    app._on_appearance_changed(); pump(app, 0.2)
    check(C.gui.language == lang and C.gui.theme == "dark", "switching back restores the saved values")

    app.combo_scale.set("150 %"); app._on_appearance_changed(); pump(app, 0.2)
    check(C.gui.ui_scale == 1.5 and bool(app.restart_row.winfo_ismapped()), "choosing a size is saved and asks for a restart")
    app.combo_scale.set(app._scale_label(app._applied_scale)); app._on_appearance_changed(); pump(app, 0.2)
    check(C.gui.ui_scale == app._applied_scale, "switching the size back restores the saved value")

    from gui import help as H
    H.show_help(app.combo_language, "send_answers"); pump(app, 0.3)
    check(H._open.get("win") is not None, "help window opens")
    H._close()

    app.is_running = True
    box, _ = in_thread(lambda: app._on_worker_ask_answer(dict(EARTH_PAYLOAD), True))
    wait_for(app, lambda: app.answer_window.pending, what="answer window")
    check(bool(app.answer_window.win.title()), "answer window has a title")
    app.answer_window.btn_skip.invoke(); wait_for(app, lambda: box.get("done"), what="skip")


run(main)
