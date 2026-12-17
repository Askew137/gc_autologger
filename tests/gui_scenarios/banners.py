"""The answers banner appears when the window is closed during a request and reopens it."""
import threading

from _harness import EARTH_PAYLOAD, check, in_thread, make_app, pump, run, wait_for


def main(app):
    aw = app.answer_window
    app.is_running = True
    box, t = in_thread(lambda: app._on_worker_ask_answer(dict(EARTH_PAYLOAD), True))
    wait_for(app, lambda: aw.pending, what="pending answer")
    aw._hide(); pump(app, 0.3)
    check(bool(app.banner_answers.winfo_ismapped()) and app.banner_answers.winfo_width() > 100, "banner is shown above Start")
    aw.reopen(); pump(app, 0.3)
    check(bool(aw.win.winfo_ismapped()), "banner click reopens the window")
    aw.btn_skip.invoke()
    wait_for(app, lambda: box.get("done"), what="skip result")
    pump(app, 0.3)
    check(not app.banner_answers.winfo_ismapped(), "banner disappears after Skip")
    check(box["result"][0] == "SKIP", "Skip returns SKIP")

    app.frame_resume_logging.set_text("Unfinished bulk logging detected: 3/10 caches logged (FOUND).")
    app.frame_resume_logging.pack(fill="x", pady=6, padx=6, before=app.btn_log_start.master)
    pump(app, 0.3)
    check(bool(app.frame_resume_logging.winfo_ismapped()), "resume banner can be shown")


run(main)
