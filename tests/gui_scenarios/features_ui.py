"""Settings > Features, console fold arrow + minimum window size, ignore 'copy to a list', GPX merge tab, news window."""
import os

from _harness import check, make_app, pump, run, wait_for

import gui.app as ga
from core import gpx_merge


def main(app):
    C, root = app.config, app.root
    # --- console fold arrow
    check(app.console_toggle.cget("text") == "▼" and app.console_body.winfo_manager() == "pack", "console starts unfolded")
    app._toggle_console(); pump(app, 0.2)
    check(app.console_collapsed and app.console_toggle.cget("text") == "▲" and not app.console_body.winfo_manager()
          and C.gui.console_collapsed, "arrow folds the console away and remembers it")
    folded_min = app._min_size
    app._toggle_console(); pump(app, 0.2)
    # a small screen (CI runners) caps both minimums at the screen height: then they cannot differ
    fits = app._needed_window_size()[1] <= app._fit_h
    check(not app.console_collapsed and (app._min_size[1] > folded_min[1] or not fits),
          "unfolding raises the minimum window height (unless the screen is too small for it)")
    s = app._window_scale()
    check(root.winfo_height() / s >= app._min_size[1] - 1 or root.winfo_height() >= app._min_size[1] - 1,
          "the window is at least as tall as its minimum")
    check(app.bottom_frame.winfo_ismapped(), "the console panel is on screen")
    # the progress line / bar belong to the panel, only the log is in the foldable body (what is visible depends on the screen)
    check(str(app.progress_bar.master) == str(app.bottom_frame) and str(app.txt_console.master) == str(app.console_body),
          "progress bar is in the panel, the log text box in the foldable body")
    app._toggle_console(); pump(app, 0.2)
    check(not app.txt_console.winfo_ismapped() and (not fits or (app.lbl_progress_text.winfo_ismapped() and app.progress_bar.winfo_ismapped())),
          "folding hides only the log: the progress line and bar stay")
    app._toggle_console(); pump(app, 0.2)
    saved_h, saved_flag = app._fit_h, C.gui.console_collapsed
    app._fit_h = 300                                       # pretend the screen is far too small
    check(app._fold_console_on_small_screen() and app.console_collapsed, "a screen too small for the log folds it")
    check(C.gui.console_collapsed == saved_flag, "...without saving that as the user's choice")
    app._fit_h = saved_h
    app._set_console_collapsed(False, save=False); pump(app, 0.2)
    # at the smallest allowed window the Start button must still be whole and some console lines visible
    root.geometry(f"{app._min_size[0]}x{app._min_size[1]}"); pump(app, 0.4)
    check(app.btn_log_start.winfo_height() >= app.btn_log_start.winfo_reqheight() - 1,
          f"Start button is not squeezed ({app.btn_log_start.winfo_height()} of {app.btn_log_start.winfo_reqheight()})")
    check(not fits or (app.txt_console.winfo_height() >= 40 and app.lbl_progress_text.winfo_ismapped()),
          f"console stays visible at the smallest window ({app.txt_console.winfo_height()} px; screen big enough: {fits})")
    if not fits:                                   # the screen cannot hold the console: give it room for the next checks
        app._set_console_collapsed(False, save=False)

    # --- console follows the output only while it is scrolled to the end
    if not fits:
        root.geometry(f"{app._fit_w}x{app._fit_h}"); pump(app, 0.3)
    roomy = app.txt_console.winfo_height() >= 40           # a tiny screen leaves the log box no room to scroll in
    check(True, f"console follow checks {'run' if roomy else 'skipped: the screen is too small'}")
    if roomy:
        app.txt_console.delete("1.0", "end")
        def emit(n, tag):
            with app._log_lock:
                app._log_buffer.extend(f"{tag} line {i}\n" for i in range(n))
            app._flush_log_buffer(); pump(app, 0.1)
        emit(200, "a")
        check(app.txt_console.yview()[1] > 0.99, "a console at its end follows new output")
        app.txt_console.yview_moveto(0.0); pump(app, 0.1)
        emit(50, "b")
        check(app.txt_console.yview()[0] < 0.01, "a console scrolled up stays where the user put it")
        app.txt_console.yview_moveto(1.0); pump(app, 0.1)
        emit(50, "c")
        check(app.txt_console.yview()[1] > 0.99, "scrolling back to the end resumes following")


    # --- auto-hide while the settings are open
    app.var_console_auto_hide.set(True); app._on_console_auto_hide_changed()
    app._show_settings(True); pump(app, 0.2)
    check(app.console_collapsed and not C.gui.console_collapsed, "settings page folds the console (not saved as the user's choice)")
    app._show_settings(False); pump(app, 0.2)
    check(not app.console_collapsed, "leaving the settings brings the console back")
    app.var_console_auto_hide.set(False); app._on_console_auto_hide_changed()
    app._show_settings(True); pump(app, 0.2)
    check(not app.console_collapsed, "without the option the console stays")
    app._show_settings(False)

    # --- archived option
    check(not C.show_archived_option and not app.chk_coords_skip_archived.winfo_ismapped() and C.skip_archived,
          "archived choice hidden by default, archived caches always left out")
    app.var_show_archived_option.set(True); app._on_show_archived_option_changed()
    app.tabview.set(app.TAB_COORDS); pump(app, 0.2)
    check(C.show_archived_option and app.chk_coords_skip_archived.winfo_ismapped() and not C.skip_archived,
          "the checkbox appears after switching the option on (and then the saved choice counts)")
    app.var_show_archived_option.set(False); app._on_show_archived_option_changed(); pump(app, 0.1)
    check(not app.chk_coords_skip_archived.winfo_ismapped() and C.skip_archived, "hidden again")

    # --- ignore: copy to a list
    from gui import list_picker
    app.client = type("C", (), {"get_user_lists": lambda s: [{"name": "Bin 1", "referenceCode": "BM1"},
                                                              {"name": "Trash 4", "referenceCode": "BM2"}]})()
    asked = []

    def pick_trash(self):                      # the real dialog of the real method, answered without a human
        asked.append(list(self.combo.cget("values")))
        self.combo.set("Trash 4"); self._ok(); return self.result
    list_picker.ListPickerDialog.ask = pick_trash
    app.tabview.set(app.TAB_IGNORE); pump(app, 0.1)
    check(not app.btn_ignore_copy_list.winfo_manager() and not app.var_ignore_copy.get(), "copy option is only a checkbox at first")
    app.var_ignore_copy.set(True); app._on_ignore_copy_toggled(); pump(app, 0.1)
    check(asked and C.ignore_copy_enabled and app.btn_ignore_copy_list.cget("text") == "Trash 4", "ticking asks for the list, then shows it")
    app.var_ignore_copy.set(False); app._on_ignore_copy_toggled()
    app.var_empty_source_list.set(True); app._on_ignore_empty_source_changed()
    check(C.ignore_empty_source is True, "the 'empty the source list' tick is remembered")
    app.var_empty_source_list.set(False); app._on_ignore_empty_source_changed()
    check(not app.btn_ignore_copy_list.winfo_manager(), "unticking hides the list button")

    from gui.list_picker import ListPickerDialog
    lists = [{"name": "Bin 1", "referenceCode": "BM1"}, {"name": "Trash 4", "referenceCode": "BM2"}]
    dlg = ListPickerDialog(root, lists, current="Trash 4", prompt="x"); pump(app, 0.1)
    check(dlg.combo.get() == "Trash 4" and not dlg.entry.winfo_manager(), "list picker starts on the remembered list")
    dlg._ok(); check(dlg.result == ("existing", "Trash 4"), "picking an existing list")
    dlg = ListPickerDialog(root, lists, prompt="x"); dlg.combo.set(dlg._new_label); dlg._on_pick(dlg._new_label); pump(app, 0.1)
    check(bool(dlg.entry.winfo_manager()), "'new list' shows the name field")
    dlg._ok(); check(dlg.result is None and dlg.error.cget("text"), "an empty name is refused")
    dlg.entry.insert(0, "bin 1"); dlg._ok()
    check(dlg.result == ("existing", "Bin 1"), "a typed name of an existing list is not created twice")
    dlg = ListPickerDialog(root, lists, prompt="x"); dlg.combo.set(dlg._new_label); dlg._on_pick(dlg._new_label)
    dlg.entry.insert(0, "Fresh"); dlg._ok()
    check(dlg.result == ("new", "Fresh"), "a new name asks for creation")

    # --- GPX merge tab
    d = app.config_mgr.config_file and os.path.dirname(app.config_mgr.config_file)
    def gpx(name, body):
        p = os.path.join(d, name); open(p, "w", encoding="utf-8").write(body); return p
    plain = ('<?xml version="1.0"?><gpx version="1.1" creator="x" xmlns="http://www.topografix.com/GPX/1/1">'
             '<wpt lat="50.1" lon="14.2"><name>GC1AAA</name><desc>One</desc></wpt></gpx>')
    a, b = gpx("a.gpx", plain), gpx("b.gpx", plain.replace("GC1AAA", "GC2BBB"))
    app.tabview.set(app.TAB_GPX); pump(app, 0.1)
    app._gpx_add_paths([a, b, a]); pump(app, 0.1)
    check("2" in app.entry_gpx_source.get() and "×" in app.lbl_gpx_files.cget("text"), "the source box and the summary describe the files")
    app._gpx_clear(); app.entry_gpx_source.delete(0, "end"); app.entry_gpx_source.insert(0, a + ";" + b)
    app._gpx_read_entry(); pump(app, 0.1)
    check(app.gpx_merge_files == [a, b], "pasted paths (separated by ;) are loaded")
    names = [app.tabview._segmented_button._buttons_dict.get(n) for n in (app.TAB_LOGGER, app.TAB_IGNORE, app.TAB_COORDS, app.TAB_GPX)]
    xs = [w.winfo_x() for w in names if w is not None]
    check(len(xs) == 4 and xs == sorted(xs), f"tab order is log, ignore, coordinates, GPX ({xs})")
    check(app.filter_bar_gpx.winfo_ismapped(), "the GPX tab has the cache type filter")
    app.filter_bar_gpx._toggle("events"); pump(app, 0.1)
    check(C.gpx_merge.filters.excludes_group("events"), "a switched-off type is remembered for the merge")
    app.filter_bar_gpx._toggle("events")
    check(len(app.gpx_merge_files) == 2 and "2" in app.lbl_gpx_files.cget("text"), "files are listed once")
    auto = app.combo_gpx_format.get()
    check(auto == gpx_merge.FORMAT_LABELS[gpx_merge.most_common_format([a, b])], "format defaults to the most common one")
    app._on_gpx_format_picked(gpx_merge.FORMAT_LABELS["garmin"]); pump(app, 0.1)
    check(app.combo_gpx_format.get() == gpx_merge.FORMAT_LABELS["garmin"] and not C.gpx_merge.default_format, "picking a format applies once")
    app.var_gpx_default.set(True); app._on_gpx_default_toggled()
    check(C.gpx_merge.default_format == "garmin", "'set as default' remembers the format")
    app._gpx_clear(); app._gpx_add_paths([a]); pump(app, 0.1)
    check(app.combo_gpx_format.get() == gpx_merge.FORMAT_LABELS["garmin"], "the saved default beats the majority")
    app.entry_gpx_output.delete(0, "end")
    check(app._gpx_suggested_name() == "merged_Garmin".replace("Garmin", "GARMIN"), f"suggested name: {app._gpx_suggested_name()}")
    app.entry_gpx_output.insert(0, "/x/trip_FULL.gpx")
    check(app._gpx_suggested_name() == "trip_GARMIN", f"a format suffix is replaced, not stacked: {app._gpx_suggested_name()}")
    app.entry_gpx_output.delete(0, "end")
    out = os.path.join(d, "out", "merged.gpx")
    app.entry_gpx_output.delete(0, "end"); app.entry_gpx_output.insert(0, out); app._save_gpx_output_path()
    check(C.gpx_merge.output_path == out, "the output path is remembered")
    app._gpx_add_paths([b])
    app._gpx_run_merge()
    wait_for(app, lambda: not app._gpx_merging, what="the merge")
    check(os.path.isfile(out) and "GC2BBB" in open(out, encoding="utf-8").read(), "merged file written")
    check("2" in app.lbl_gpx_result.cget("text"), "result summary shown")

    # --- news window
    app.config.last_seen_version = "0.0.1"
    app.config.accounts = app.config.accounts or []
    app._maybe_show_whats_new(); pump(app, 0.3)
    win = getattr(app, "whats_new_window", None)
    check(win is not None and win.winfo_exists() and C.last_seen_version == ga.APP_VERSION, "news window shown after an update")
    win.destroy()
    app.whats_new_window = None
    app._maybe_show_whats_new(); pump(app, 0.2)
    check(app.whats_new_window is None, "and only once")


if __name__ == "__main__":
    run(main)
