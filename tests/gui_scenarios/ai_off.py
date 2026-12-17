"""AI master switch: hides the AI settings and the AI button in the answer window, and is saved."""
import json

from _harness import EARTH_PAYLOAD, check, in_thread, make_app, pump, run, wait_for


def main(app):
    C, W = app.config, app.answer_window
    disk = lambda: json.load(open(app.config_mgr.config_file, encoding="utf-8"))
    app.tabview.set(app.TAB_SETTINGS); pump(app, 0.3)
    check(C.ai_features and bool(app.ai_body.winfo_ismapped()), "AI settings visible while the switch is on")

    app.var_ai_enabled.set(False); app._on_toggle_ai_features(); pump(app, 0.3)
    check(not app.ai_body.winfo_ismapped() and not C.ai_features and disk()["ai_features"] is False, "switch off hides the settings and is saved")
    check(not C.ai_ready, "AI is not ready when switched off")

    C.default_answer_source = "ai"
    app.is_running = True
    box, _ = in_thread(lambda: app._on_worker_ask_answer(dict(EARTH_PAYLOAD), True))
    wait_for(app, lambda: W.pending, what="answer window")
    pump(app, 0.3)
    check(not W.btn_fill_ai.winfo_ismapped(), "AI button is hidden in the answer window")
    check(W.txt_answers.get("1.0", "end").strip() == "1) 12 m\n2) Kalkstein", "answers come from the note instead of AI")
    check(not W._busy, "no AI request is running")
    W.btn_skip.invoke(); wait_for(app, lambda: box.get("done"), what="skip")

    app.var_ai_enabled.set(True); app._on_toggle_ai_features(); pump(app, 0.3)
    check(bool(app.ai_body.winfo_ismapped()) and C.ai_features, "switch on shows the settings again")


run(main)
