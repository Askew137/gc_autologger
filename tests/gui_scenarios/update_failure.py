"""Automatic update that fails (no write permission, no network...): the app still starts and says why in the console."""
import json
import os

from _harness import check, pump, run

from core import updater
from core.updater import ReleaseInfo

path = os.path.join(os.environ["GC_AUTOLOGGER_HOME"], "config.json")
cfg = json.load(open(path, encoding="utf-8"))
cfg["updates"] = {"auto_check": True, "auto_install": True}
json.dump(cfg, open(path, "w", encoding="utf-8"))

calls = []
updater.check_for_updates = lambda current=None, timeout=8: (ReleaseInfo(
    tag_name="v9.9.9", version="9.9.9", title="t", body="", published_at="", html_url="", is_newer=True), None)
updater.perform_update = lambda info, progress_callback=None: (False, "disk is read-only")
updater.restart_application = lambda: calls.append("restart")


def main(app):
    pump(app, 0.3)
    console = app.txt_console.get("1.0", "end")
    check(not calls, "no restart after a failed update")
    check("Automatic update to v9.9.9 failed: disk is read-only" in console, "the reason is written to the console")
    check(app.root.winfo_viewable(), "the app is open anyway")


run(main)
