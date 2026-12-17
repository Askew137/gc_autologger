"""'Also for accounts' rows (coordinate upload and ignore tab): offer only other accounts with a password, remember ticks
while the account list changes, and hand the ticked accounts to the run (the active account always runs first)."""
from _harness import check, pump, run, wait_for
import gui.app as ga
from core.config import AccountConfig


def main(app):
    app.config.accounts = [AccountConfig(id="1", username="main", password="pw", is_default=True),
                           AccountConfig(id="2", username="second", password="pw"),
                           AccountConfig(id="3", username="third", password="pw"),
                           AccountConfig(id="4", username="nopass", password="")]
    app._refresh_header_combo(); app.acc_combo.set("main"); app._refresh_account_pickers("main"); pump(app, 0.3)
    for name in ("picker_coords_accounts", "picker_ignore_accounts"):
        p = getattr(app, name)
        check(sorted(p._vars) == ["second", "third"], f"{name} offers the other accounts with a password ({sorted(p._vars)})")

    p = app.picker_ignore_accounts
    p._vars["third"].set(True); p._on_tick(next(a for a in app.config.accounts if a.username == "third"))
    check(p.selected() == ["third"], "ticking is remembered")
    app._refresh_account_pickers("main"); pump(app, 0.2)
    check(p.selected() == ["third"], "ticks survive a refresh")
    app._refresh_account_pickers("third"); pump(app, 0.2)
    check(sorted(p._vars) == ["main", "second"] and p.selected() == [], "the active account is not offered; switching clears its tick")

    # many accounts: the list scrolls inside a popup instead of stretching the row
    many = [AccountConfig(id="1", username="main", password="pw", is_default=True)] + [
        AccountConfig(id=str(n), username=f"friend{n:02d}", password="pw") for n in range(2, 14)]
    saved = app.config.accounts
    app.config.accounts = many
    app._refresh_account_pickers("main"); pump(app, 0.2)
    p._button.invoke(); pump(app, 0.5)
    check(p._popup_visible(), "the button opens the account list")
    check(p._popup.winfo_height() < 420, f"the list is capped in height ({p._popup.winfo_height()} px for 12 accounts)")
    p._set_all(True); pump(app, 0.2)
    pump(app, 0.3)
    check(len(p.selected()) == 12 and len(p._chips) == 12, f"select all ticks every account and shows a chip for each ({len(p._chips)})")
    wait_for(app, lambda: all(c.grid_info() for c in p._chips), timeout=5,
             what=f"chips laid out (job={p._relayout_job}, mapped={[bool(c.grid_info()) for c in p._chips]}, "
                  f"master width={p.master.winfo_width()}, flow={p._flow.winfo_manager()!r})")
    rows = {c.grid_info()["row"] for c in p._chips}
    check(len(rows) > 1, f"many chips wrap onto several lines ({len(rows)} lines)")
    p._chips[0].winfo_children()[1].invoke(); pump(app, 0.5)
    check(len(p.selected()) == 11 and len(p._chips) == 11, "the cross on a chip removes that account")
    p._set_all(False)
    p.set_enabled(False); pump(app, 0.2)
    check(not p._popup_visible() and p._button.cget("state") == "disabled", "locking the picker closes the list and disables the button")
    p.set_enabled(True)
    app.config.accounts = saved
    app._refresh_account_pickers("main"); pump(app, 0.2)

    # a run receives the ticked accounts
    app._refresh_account_pickers("main"); app.client = type("C", (), {"logged_in_username": "main"})()
    p._vars["second"].set(True); p._on_tick(next(a for a in app.config.accounts if a.username == "second"))
    seen = {}
    ga.run_on_accounts = lambda primary, name, extras, safety, run_one, log, item_count=0, open_client=None, session=None: (
        seen.update(name=name, extras=[a.username for a in extras], n=item_count)
        or {"total": 1, "success": 1, "failed": 0, "skipped": 0, "elapsed_seconds": 0.1})
    ga.messagebox.askyesno = lambda *a, **k: (seen.setdefault("confirm", a[1]), True)[1]
    app.txt_ignore_codes.insert("1.0", "GC1ABCD GC2EFGH")
    app._start_bulk_ignore()
    for _ in range(50):
        if "name" in seen:
            break
        pump(app, 0.1)
    check(seen.get("name") == "main" and seen.get("extras") == ["second"] and seen.get("n") == 2,
          f"ignore run gets the active account and the ticked one ({seen})")
    check("second" in seen.get("confirm", ""), "the confirmation names the accounts")
    pump(app, 0.5)
    check(not app.is_running, "run finished, controls released")


run(main)
