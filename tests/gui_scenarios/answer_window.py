"""Answer window: pending request, close/reopen keeps the worker waiting, Send returns the edited text, Stop cancels."""
from _harness import EARTH_PAYLOAD, check, in_thread, make_app, pump, run, wait_for


def main(app):
    aw = app.answer_window
    app.is_running = True
    box, t = in_thread(lambda: app._on_worker_ask_answer(dict(EARTH_PAYLOAD), send_log=True))
    wait_for(app, lambda: aw.pending, what="pending answer")
    pump(app, 0.3)
    check(bool(aw.win.winfo_ismapped()), "window opens for the request")
    wait_for(app, lambda: app.btn_open_answers.winfo_ismapped(), timeout=3, what="'open answer window' button")
    check(bool(app.btn_open_answers.winfo_ismapped()), "'open answer window' button is shown")

    aw._hide(); pump(app, 0.3)
    check(not aw.win.winfo_ismapped() and aw.pending and t.is_alive(), "closing the window keeps the request pending and the worker waiting")
    app.btn_open_answers.invoke(); pump(app, 0.3)
    check(bool(aw.win.winfo_ismapped()), "button reopens the window")

    aw.txt_answers.insert("end", "\n3) edited"); aw._update_preview()
    aw.btn_send.invoke()
    wait_for(app, lambda: box.get("done"), what="worker result")
    action, text, _tmpl = box["result"]
    check(action == "SEND" and "3) edited" in text and "Kalkstein" in text, f"Send returns the edited answers ({action})")
    pump(app, 0.3)
    check(not aw.pending and not aw.win.winfo_ismapped() and not app.btn_open_answers.winfo_ismapped(), "everything is closed after Send")

    box, t = in_thread(lambda: app._on_worker_ask_answer(dict(EARTH_PAYLOAD), send_log=True))
    wait_for(app, lambda: aw.pending, what="second request")
    app._stop_operation()
    wait_for(app, lambda: box.get("done"), what="stop result")
    check(box["result"][0] == "STOP", "Stop cancels the waiting request")


run(main)
