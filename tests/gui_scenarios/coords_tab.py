"""Coordinate upload tab: own cache type filter (independent of the Logging tab, saved) and a clear message when
another operation is still active (paused uploads used to make the other Start buttons do nothing)."""
import json
import os

from _harness import check, pump, run
import gui.app as ga


def main(app):
    # --- own filter
    bar = app.filter_bar_coords
    check(bool(bar.winfo_exists()) and bar is not app.filter_bar_logger, "coordinate tab has its own filter bar")
    before_logging = list(app.config.filters.excluded_types)
    bar._toggle("earth"); pump(app, 0.2)
    check(app.config.coords_filters.excludes_group("earth"), "toggling an icon on the coordinate tab changes its filter")
    check(app.config.filters.excluded_types == before_logging, "... and leaves the Logging tab filter alone")
    app.filter_bar_logger._toggle("events"); pump(app, 0.2)
    check(not app.config.coords_filters.excludes_group("events"), "toggling on the Logging tab leaves the coordinate filter alone")
    with open(os.path.join(os.environ["GC_AUTOLOGGER_HOME"], "config.json"), encoding="utf-8") as f:
        saved = json.load(f)
    check("earth" in saved["coords_filters"]["excluded_types"] and "events" in saved["filters"]["excluded_types"],
          "both filters are saved separately")

    # --- omit archived caches: the checkbox recounts the loaded list and is saved
    from core.gpx_parser import WaypointItem
    app._coords_parsed = [WaypointItem("GC1AAAA", 50.0, 14.0, cache_type="Traditional Cache"),
                          WaypointItem("GC2BBBB", 50.0, 14.0, cache_type="Traditional Cache", archived=True),
                          WaypointItem("GC3CCCC", 50.0, 14.0, cache_type="Traditional Cache", archived=True)]
    app._coords_src_label = "x.gpx"
    app.config.coords_filters.excluded_types = []
    app.config.show_archived_option = True; app._apply_archived_option_visibility()   # the choice is offered
    app.chk_coords_skip_archived.toggle(); pump(app, 0.2)
    check(app.config.coords_skip_archived and [w.gccode for w in app.loaded_waypoints] == ["GC1AAAA"]
          and "2 archived omitted" in app.lbl_coords_summary.cget("text"), "ticking 'Omit archived caches' drops them from the list")
    app.chk_coords_skip_archived.toggle(); pump(app, 0.2)
    check(not app.config.coords_skip_archived and len(app.loaded_waypoints) == 3, "un-ticking brings them back")
    with open(os.path.join(os.environ["GC_AUTOLOGGER_HOME"], "config.json"), encoding="utf-8") as f:
        check("coords_skip_archived" in json.load(f), "the setting is saved")

    # --- busy guard
    shown = []
    ga.messagebox.showinfo = lambda title, text, **k: shown.append((title, text))
    app._begin_run("Coordinates upload")
    # settings are greyed out while it runs; the code box stays usable to prepare the next run
    check(app.combo_log_type.cget("state") == "disabled" and app.txt_log_message.cget("state") == "disabled"
          and app.entry_date.cget("state") == "disabled" and app.logger_mode_seg.cget("state") == "disabled"
          and app.chk_upload_coords.cget("state") == "disabled" and app.chk_coords_skip_archived.cget("state") == "disabled",
          "settings are greyed out during a run")
    check(app.txt_gc_codes.cget("state") == "normal", "the code box stays editable during a run")
    from gui import theme
    muted = [w.cget("text_color") == theme.TEXT_MUTED for w in (
        app.lbl_logger_action, app.lbl_log_type, app.lbl_log_date, app.lbl_log_msg, app.lbl_cache_types, app.lbl_send_answers,
        app.lbl_coords_data, app.lbl_coords_mode, app.lbl_coords_types, app.picker_coords_accounts._title,
        app.picker_ignore_accounts._title)]
    check(all(muted), f"headings are greyed out too ({muted})")
    excluded_before = list(app.config.filters.excluded_types)
    app.filter_bar_logger._toggle("traditional"); app.filter_bar_coords._toggle("traditional")
    check(app.config.filters.excluded_types == excluded_before, "icons cannot be changed during a run")
    app.safety.pause()
    app.txt_gc_codes.insert("1.0", "GC1ABCD")
    app._start_bulk_logging(); pump(app, 0.2)
    check(len(shown) == 1 and "Coordinates upload" in shown[0][1] and app.running_op == "Coordinates upload",
          f"starting bulk logging while an upload is paused explains why it cannot start ({shown})")
    app.safety.resume()
    app._start_bulk_ignore(); pump(app, 0.2)
    check(len(shown) == 2, "the Ignore tab says the same while an operation is running")
    app._reset_controls()
    check(not app.is_running, "reset releases the busy flag")
    check(app.combo_log_type.cget("state") == "normal" and app.txt_log_message.cget("state") == "normal"
          and app.entry_date.cget("state") == "normal" and app.chk_upload_coords.cget("state") == "normal",
          "settings are usable again after the run")
    check(app.lbl_log_type.cget("text_color") == app._label_color, "log type heading has its original colour again")
    app.filter_bar_logger._toggle("traditional")
    check(app.config.filters.excluded_types != excluded_before, "icons work again after the run")
    check(all(w.cget("text_color") == theme.TEXT_PRIMARY for w in (
        app.lbl_logger_action, app.lbl_cache_types, app.lbl_send_answers, app.lbl_coords_data,
        app.lbl_coords_mode, app.lbl_coords_types, app.picker_coords_accounts._title)), f"headings are back to normal after the run ({[w.cget('text_color') for w in (app.lbl_logger_action, app.lbl_cache_types, app.lbl_send_answers, app.lbl_coords_data, app.lbl_coords_mode, app.lbl_coords_types, app.picker_coords_accounts._title)]})")

    # a lock from 'Send only' mode must survive a run
    app._answers_only = True; app._apply_field_lock()
    app._begin_run("Bulk logging"); app._reset_controls(); pump(app, 0.2)
    check(app.combo_log_type.cget("state") == "disabled", "'send only' lock is kept after the run lock is released")
    app._answers_only = False; app._apply_field_lock()


run(main)
