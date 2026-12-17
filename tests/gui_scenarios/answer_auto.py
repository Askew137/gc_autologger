"""Auto-send: first tick only arms it, the window stays open (and can be hidden) while answers go out, the counter is
shown, and un-ticking + ticking again sends the waiting answer at once."""
import threading

from _harness import EARTH_PAYLOAD, check, make_app, pump, run, wait_for

TOTAL = 5


def main(app):
    aw = app.answer_window
    app.is_running = True
    gates = [threading.Event() for _ in range(TOTAL)]
    results = {}

    def worker():
        for i in range(TOTAL):
            gates[i].wait()
            payload = dict(EARTH_PAYLOAD, gccode=f"GC{i}AAA", answer_number=i + 1, answers_total=TOTAL)
            results[i] = app._on_worker_ask_answer(payload, send_log=False)
        results["end"] = True

    threading.Thread(target=worker, daemon=True).start()

    # 1: auto off -> the window opens and shows the counter
    gates[0].set()
    wait_for(app, lambda: aw.pending, what="request 1")
    pump(app, 0.3)
    check(bool(aw.win.winfo_ismapped()), "request 1: window opens")
    check("1" in aw.lbl_status.cget("text") and str(TOTAL) in aw.lbl_status.cget("text"),
          f"request 1: counter in the window ({aw.lbl_status.cget('text')!r})")
    aw.btn_send.invoke()
    wait_for(app, lambda: 0 in results, what="result 1")

    # 2: the first tick of a run only arms auto-send -> this answer still waits for the click
    gates[1].set()
    wait_for(app, lambda: aw.pending, what="request 2")
    pump(app, 0.4)             # let the window finish showing the request before ticking
    aw.chk_auto.select(); aw._on_auto_toggled(); pump(app, 0.5)
    check(aw.pending and 1 not in results, "request 2: ticking auto-send for the first time does not send it")
    aw.btn_send.invoke()
    wait_for(app, lambda: 1 in results, what="result 2")

    # 3: arrives with auto-send on -> sent without a click, the window stays open, banner shows the counter
    gates[2].set()
    wait_for(app, lambda: 2 in results, what="request 3 sent automatically")
    pump(app, 0.4)
    check(bool(aw.win.winfo_ismapped()), "request 3: window stays open during auto-send")
    check(bool(app.banner_answers.winfo_ismapped()), "request 3: banner is shown during auto-send")
    banner = app.banner_answers.itemcget(app.banner_answers._text_id, "text")
    check("3" in banner and str(TOTAL) in banner, f"request 3: banner carries the counter ({banner!r})")
    check(aw.remaining() == TOTAL - 3, f"remaining answers counted ({aw.remaining()})")

    # 4: un-tick, the next answer waits; tick again -> it is sent at once
    aw.chk_auto.deselect(); aw._on_auto_toggled()
    gates[3].set()
    wait_for(app, lambda: aw.pending, what="request 4")
    pump(app, 0.6)
    check(aw.pending and 3 not in results, "request 4: with auto-send off it waits for the click")
    aw.chk_auto.select(); aw._on_auto_toggled()
    wait_for(app, lambda: 3 in results, what="request 4 sent after re-ticking")
    check(results[3][0] == "SEND", "request 4: ticking auto-send again sends the waiting answer")

    # 5: window hidden by the user during auto-send stays hidden while answers go out
    aw.btn_hide.invoke(); pump(app, 0.3)
    check(not aw.win.winfo_ismapped(), "Hide button hides the window")
    gates[4].set()
    wait_for(app, lambda: 4 in results, what="request 5 sent automatically")
    pump(app, 0.3)
    check(not aw.win.winfo_ismapped(), "request 5: hidden window is not forced back to the front")
    check(bool(app.btn_open_answers.winfo_ismapped()), "request 5: 'open answer window' button still available")
    app.btn_open_answers.invoke(); pump(app, 0.3)
    check(bool(aw.win.winfo_ismapped()), "the button brings the window back")

    wait_for(app, lambda: results.get("end"), what="worker end")
    app._reset_controls(); pump(app, 0.3)
    check(not aw.auto_send and not aw.win.winfo_ismapped() and not app.banner_answers.winfo_ismapped(),
          "run end: auto-send off, window and banner closed")


run(main)
