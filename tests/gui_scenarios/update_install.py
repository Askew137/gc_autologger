"""Update mode 'install automatically at startup': a newer release is installed BEFORE the window opens and the app
restarts (here: the install and restart calls are faked); the checkbox in the settings page saves the choice."""
import json
import os

from _harness import check, pump, run

import gui.app as ga
from core import updater
from core.updater import ReleaseInfo

path = os.path.join(os.environ["GC_AUTOLOGGER_HOME"], "config.json")
cfg = json.load(open(path, encoding="utf-8"))
cfg["updates"] = {"auto_check": True, "auto_install": True}
json.dump(cfg, open(path, "w", encoding="utf-8"))

calls = []
updater.check_for_updates = lambda current=None, timeout=8: (ReleaseInfo(
    tag_name="v9.9.9", version="9.9.9", title="t", body="", published_at="", html_url="", is_newer=True), None)
updater.perform_update = lambda info, progress_callback=None: (calls.append(("install", info.version)),
                                                                progress_callback and progress_callback(50, "x"), (True, "ok"))[-1]
updater.restart_application = lambda: calls.append(("restart",))


def main(app):
    check(calls == [("install", "9.9.9"), ("restart",)], f"a newer version is installed, then the app restarts ({calls})")
    check(app.config.updates.last_auto_target == "9.9.9", "the tried version is remembered (no restart loop)")
    check(app.var_auto_update.get() is True, "the settings page shows 'Update automatically' ticked")
    app.var_auto_update.set(False); app._on_update_mode_changed(); pump(app, 0.1)
    check(app.config.updates.auto_install is False, "unticked: no automatic install")
    app.var_auto_update.set(True); app._on_update_mode_changed(); pump(app, 0.1)
    check((app.config.updates.auto_check, app.config.updates.auto_install) == (True, True), "ticked: check + install at startup")
    saved = json.load(open(path, encoding="utf-8"))["updates"]
    check(saved["auto_check"] is True and saved["auto_install"] is True and saved["last_auto_target"] == "", "the choice is saved")


run(main)
