"""Every text shown in the UI is translated (cs / de): walks all tabs and modes and looks for English leftovers."""
import re

from _harness import check, make_app, pump, run

from core import i18n


def main(app):
    from gui.locale import cs, de
    lang = app.language
    cat = {"cs": cs, "de": de}.get(lang)
    if cat is None:
        check(True, "English UI: nothing to compare")
        return
    keys, seen = set(cat.CATALOG), set()

    def texts(w):
        out = []
        for attr in ("text", "placeholder_text"):
            try:
                v = w.cget(attr)
                if isinstance(v, str) and v.strip():
                    out.append(v)
            except Exception:
                pass
        try:
            v = w.cget("values")
            if isinstance(v, (list, tuple)):
                out += [x for x in v if isinstance(x, str)]
        except Exception:
            pass
        return out

    def walk(w):
        seen.update(texts(w))
        for c in w.winfo_children():
            walk(c)

    for tab in (app.TAB_LOGGER, app.TAB_COORDS, app.TAB_IGNORE):
        app.tabview.set(tab); pump(app, 0.2)
        if tab == app.TAB_LOGGER:
            for mode in ("Create logs", "Edit logs", "Send drafts", "Delete logs"):
                app._on_logger_mode_changed(i18n.tr(mode)); pump(app, 0.2); walk(app.root)
        walk(app.root)
    app._show_settings(True); pump(app, 0.3); walk(app.root); app._show_settings(False)
    leaked = sorted(t for t in seen if t in keys and cat.CATALOG[t] != t)
    check(len(seen) > 100, f"walked {len(seen)} distinct texts")
    check(not leaked, f"English texts shown in the {lang} UI: {leaked[:8]}")


run(main)
