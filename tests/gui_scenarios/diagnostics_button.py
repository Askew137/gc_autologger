"""Settings -> Copy diagnostics puts the report on the clipboard and saves diagnostics.txt (without secrets)."""
import os

from _harness import check, pump, run

from core.config import get_base_dir


def main(app):
    app.tabview.set(app.TAB_SETTINGS); pump(app, 0.3)
    app.btn_diagnostics.invoke(); pump(app, 0.5)
    clip = app.root.clipboard_get()
    check("== Application" in clip and "== Folders and files" in clip, "report is on the clipboard")
    check(os.path.exists(os.path.join(get_base_dir(), "diagnostics.txt")), "diagnostics.txt was saved")
    check("password" not in clip.lower().replace("passwords saved", ""), "no password in the report")
    check(app.btn_diagnostics.cget("text") != "", "button shows feedback")


run(main)
