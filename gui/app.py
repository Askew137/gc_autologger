"""
Graphical User Interface for GC AutoLogger Ultimate using CustomTkinter.
Features modern dark styling, thread-safe asynchronous operations,
interactive config/accounts manager, real-time logging console, and progress tracking.
"""

from __future__ import annotations

import copy
import math
import os
import re
import sys
import threading
import time
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
import webbrowser
import urllib.parse

try:
    import customtkinter as ctk
    import tkinter as tk
    from tkinter import filedialog, messagebox
    CTK_AVAILABLE = True
except ImportError:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    ctk = None
    CTK_AVAILABLE = False

from core.config import (
    clamp_ui_scale, UI_SCALES,
    FilterConfig,
    AiProfile, DEFAULT_ANSWER_INTRO,
    ConfigManager, AccountConfig, AnswerTemplate, AiConfig,
    SystemPromptConfig, get_default_system_prompts, get_base_dir, get_bundle_dir
)
from core.client import GeocachingClient
from core.safety import SafetyManager
from core.checkpoint import RunCheckpointManager, RunSession, KINDS
from core.gpx_parser import (
    parse_file, parse_folder, extract_gc_codes_from_string, WaypointItem,
    has_date_headers, parse_dated_codes, format_dated_codes, omit_archived,
)
from core.ai_service import AiService
from operations.coordinate_uploader import CoordinateUploader
from gui.filter_bar import CacheTypeFilterBar
from gui.account_picker import AccountPicker
from gui.radio import RadioButton
from gui.answer_window import AnswerWindow
from gui.banner import HatchedBanner
from gui.ai_dialog import AiAssistantDialog
from gui.svg_icon import load_svg, native_image, render_pil
from gui.reorder import DragReorder
from gui.help import help_button, section_header
from gui.list_picker import ListPickerDialog
from gui.note_finals import NoteFinalsDialog
from operations.cache_logger import CacheLogger, LOG_TYPE_NAMES, format_answer_message
from operations.multi_account import run_on_accounts, open_account_client
from operations.user_copy import UserLogCopier
from core.version import __version__ as APP_VERSION
from core import i18n
from core.i18n import tr, src
from core import updater
from core import applog, diagnostics
from core import whats_new
from core import gpx_merge
from core.updater import ReleaseInfo
import gui.theme as theme

# Symbols instead of words on the run-control buttons (same in every language)
PAUSE_ICON, RESUME_ICON, STOP_ICON = "▮▮", "▶", "■"


class UltimateApp:
    """Main graphical application class."""

    def __init__(self, config_manager: Optional[ConfigManager] = None):
        if not CTK_AVAILABLE:
            self._show_missing_ctk_dialog()
            return

        self.config_mgr = config_manager or ConfigManager()
        self.config = self.config_mgr.config
        i18n.set_language(self.config.gui.language)            # before any widget is built
        self.language = i18n.current_language()
        # texts that are also compared in code: translated once here, mapped back with src() where needed
        self.KEEP_ORIGINAL = tr("[Keep original]")
        self.LOG_TYPE_DISPLAY = {k: tr(v) for k, v in LOG_TYPE_NAMES.items()}
        self.TAB_LOGGER = tr("Bulk log caches")
        self.TAB_COORDS = tr("Upload coordinates")
        self.TAB_IGNORE = tr("Ignore list")
        self.TAB_GPX = tr("Merge GPX")
        self.TAB_SETTINGS = tr("Config & accounts")

        # Setup CustomTkinter appearance
        ctk.set_appearance_mode(self.config.gui.theme)
        self._applied_theme = self.config.gui.theme
        ctk.set_default_color_theme(self.config.gui.color_theme)
        theme.apply_light_widget_colours()
        # interface size: GC_AUTOLOGGER_SCALE (e.g. 1.5, for scripted starts such as Termux) wins over the setting
        self._applied_scale = clamp_ui_scale(os.environ.get("GC_AUTOLOGGER_SCALE") or self.config.gui.ui_scale)
        if self._applied_scale != 1.0:
            ctk.set_widget_scaling(self._applied_scale)
            ctk.set_window_scaling(self._applied_scale)

        self.root = ctk.CTk()
        # Build the whole UI while the window is hidden: every forced redraw of a visible window is painted on screen
        # one widget at a time (about 7 s for the ~800 widgets), hidden it takes under a second. run() shows it.
        self.root.withdraw()
        applog.install_excepthooks(self.root)      # uncaught errors -> autologger.log (the exe has no console)
        theme.install_button_autofit()
        self.root.title(tr("GC Autologger v{APP_VERSION}", APP_VERSION=APP_VERSION))
        # window size in unscaled units; with a scale above 100 % it must still fit on the screen
        fit_w = int(self.root.winfo_screenwidth() / self._applied_scale) - 20
        fit_h = int(self.root.winfo_screenheight() / self._applied_scale) - 80
        self._fit_w, self._fit_h = fit_w, fit_h
        self.root.geometry(f"{min(1050, fit_w)}x{min(780, fit_h)}")
        self.console_collapsed = bool(self.config.gui.console_collapsed)
        self._console_before_settings: Optional[bool] = None     # console state to restore when the settings close

        # Auto-updater state
        updater.cleanup_update_artifacts()
        self._latest_release: Optional[ReleaseInfo] = None
        self._is_checking_updates = False
        self._is_installing_update = False
        self.var_auto_update = ctk.BooleanVar(value=bool(self.config.updates.auto_check and self.config.updates.auto_install))
        self._startup_notes: List[Tuple[str, str]] = []      # (message, level) from before the console exists

        # Core components
        self.client: Optional[GeocachingClient] = None
        self.safety = SafetyManager(
            min_delay=self.config.safety.min_delay_seconds,
            max_delay=self.config.safety.max_delay_seconds,
            breather_interval=self.config.safety.breather_interval,
            breather_duration=self.config.safety.breather_duration_seconds
        )
        self.checkpoint_mgr = RunCheckpointManager()

        self.loaded_waypoints: List[WaypointItem] = []
        self.selected_coords_files: List[str] = []
        self.selected_ignore_files: List[str] = []
        self.is_running = False
        self._run_locked = False          # settings of the tabs are greyed out while an operation runs
        self.running_op = ""
        self.ignore_source_list_code: Optional[str] = None
        self.var_empty_source_list = ctk.BooleanVar(value=bool(self.config.ignore_empty_source))

        # Console log buffering for high UI responsiveness
        self._log_buffer: List[str] = []
        self._log_lock = threading.Lock()
        self._log_flush_pending = False

        # Drag-and-drop state
        self._acc_drag = DragReorder(lambda: len(self.config.accounts), self._move_account)
        self._tmpl_drag = DragReorder(lambda: len(self.config.log_templates), self._move_template)
        self._ans_tmpl_drag = DragReorder(lambda: len(self.config.answer_templates), self._move_answer_template)
        self._ai_drag = DragReorder(lambda: len(self.config.ai_profiles), self._move_ai_profile)
        self._sys_prompt_drag = DragReorder(lambda: len(self.config.ai.system_prompts), self._move_system_prompt)

        # Send concepts & answers approval state
        self.answer_window = AnswerWindow(self, on_pending_changed=self._on_answer_pending)

        self._auto_update_on_startup()                # may replace this program by the newest version and restart
        self._init_ui()
        self._set_app_icon()
        self._init_client_session()
        self._check_active_checkpoint()
        for note, level in self._startup_notes:
            self.log(note, level)

        # Automatically check for updates on startup if enabled
        if (getattr(self.config, "updates", None) and self.config.updates.auto_check
                and not os.environ.get("GC_AUTOLOGGER_SELFTEST")):
            self.root.after(2000, lambda: self._start_background_update_check(silent=True))

        self.root.protocol("WM_DELETE_WINDOW", self._on_close_window)

    def _on_close_window(self):
        if self.is_running:
            if not messagebox.askyesno(tr("Exit"), tr("An operation is currently running. Stop and exit?"), parent=self.root):
                return
            self.safety.cancel()
        self.root.destroy()

    def _set_app_icon(self):
        """Set window icon and macOS Dock icon if assets exist."""
        bundle_dir = get_bundle_dir()
        base_dir = get_base_dir()

        png_path = ""
        ico_path = ""
        icns_path = ""

        for d in [bundle_dir, base_dir]:
            p = os.path.join(d, "assets", "icon.png")
            i = os.path.join(d, "assets", "icon.ico")
            c = os.path.join(d, "assets", "icon.icns")
            if os.path.exists(p) or os.path.exists(i) or os.path.exists(c):
                png_path = p
                ico_path = i
                icns_path = c
                break

        # 1. macOS Dock icon via AppKit / Cocoa (prefers native multi-res .icns)
        if sys.platform == "darwin":
            icon_file = icns_path if (icns_path and os.path.exists(icns_path)) else png_path
            if icon_file and os.path.exists(icon_file):
                try:
                    from AppKit import NSApplication, NSImage
                    app = NSApplication.sharedApplication()
                    icon = NSImage.alloc().initWithContentsOfFile_(icon_file)
                    if icon:
                        app.setApplicationIconImage_(icon)
                except Exception:
                    pass

        # 2. Window titlebar & taskbar icon (Windows / Linux)
        if ico_path and os.path.exists(ico_path) and sys.platform == "win32":
            try:
                self.root.iconbitmap(ico_path)
            except Exception:
                pass
        elif png_path and os.path.exists(png_path):
            try:
                from PIL import Image, ImageTk
                im = Image.open(png_path).resize((64, 64))
                self._icon_photo = ImageTk.PhotoImage(im)
                self.root.wm_iconphoto(True, self._icon_photo)
            except Exception:
                pass

    def _show_missing_ctk_dialog(self):
        """Fallback dialog when customtkinter is not yet installed."""
        root = tk.Tk()
        root.title(tr("GC Autologger - setup required"))
        root.geometry("520x240")
        root.configure(bg="#1a1a1a")

        lbl = tk.Label(
            root,
            text=tr("CustomTkinter is required for the modern GUI."),
            fg="#ffffff",
            bg="#1a1a1a",
            font=("Helvetica", 15, "bold"),
            pady=15
        )
        lbl.pack()

        lbl_info = tk.Label(
            root,
            text=tr("Please run the following command in your terminal:\n\npip install -r requirements.txt\n(or: pip install customtkinter requests Pillow)"),
            fg="#a0a0a0",
            bg="#1a1a1a",
            font=("Helvetica", 12),
            justify="center",
            pady=10
        )
        lbl_info.pack()

        btn = tk.Button(
            root,
            text=tr("OK / Exit"),
            command=root.destroy,
            width=15,
            bg="#2a2a2a",
            fg="#ffffff"
        )
        btn.pack(pady=15)
        root.mainloop()
        sys.exit(1)

    # --------------------------------------------------------------------------
    # UI Layout Construction
    # --------------------------------------------------------------------------

    def _init_ui(self):
        self._tab_icon_refs = []                                  # images must stay referenced
        # 1. Header Frame (Accounts & Connection status)
        self.header_frame = ctk.CTkFrame(self.root, height=65, corner_radius=0, fg_color=theme.HEADER_BG)
        self.header_frame.pack(fill="x", side="top")
        self._build_header()

        # 2. Console panel (packed below the tabs, after them: a small window squeezes the console, never the tab
        #    content - the minimum window size below keeps at least a few console lines visible)
        self.bottom_frame = ctk.CTkFrame(self.root, height=220, corner_radius=8, fg_color=theme.CARD_BG)

        # 3. Main Tab View
        self.tabview = ctk.CTkTabview(self.root, corner_radius=8, command=self._on_tab_changed)
        self.tabview.pack(fill="both", expand=True, padx=14, pady=(10, 5))
        self.bottom_frame.pack(fill="x", side="bottom", padx=14, pady=(5, 12))

        self.tab_logger = self.tabview.add(self.TAB_LOGGER)
        self.tab_ignore = self.tabview.add(self.TAB_IGNORE)
        self.tab_coords = self.tabview.add(self.TAB_COORDS)
        self.tab_gpx = self.tabview.add(self.TAB_GPX)
        # Config & accounts is not a tab: it is a page that the gear in the header opens in place of the tabs
        self.tab_settings = ctk.CTkFrame(self.root, corner_radius=8)
        self._settings_visible = False
        self._add_tab_icons({
            self.TAB_LOGGER: "tab_log", self.TAB_COORDS: "tab_coords", self.TAB_IGNORE: "tab_ignore",
            self.TAB_GPX: "tab_gpx",
        })

        self._build_tab_coords()
        self._build_tab_logger()
        self.root.after(400, self._poll_code_dates)
        self._build_tab_ignore()
        self._build_tab_gpx()
        self._build_tab_settings()
        self._refresh_account_pickers()

        # 4. Progress bar & console log (inside the bottom frame)
        self._build_bottom_panel()
        self._set_console_collapsed(self.console_collapsed, save=False)
        # the first window is at least as big as the minimum (the default 1050x780 is too small for tabs + console)
        need_w, need_h = self._min_size
        need_h -= self._BANNER_ROOM                      # no banner at the start: it needs no room yet
        self.root.geometry(f"{max(min(1050, self._fit_w), need_w)}x{max(min(780, self._fit_h), need_h)}")

    @staticmethod
    def _dated_codes_text(codes: List[str], code_dates: Optional[Dict[str, str]]) -> str:
        """Codes as a plain space separated string, or grouped under [DD-MM-YYYY] headers when they carry dates."""
        if not code_dates:
            return " ".join(codes)
        by_date: Dict[str, List[str]] = {}
        undated: List[str] = []
        for c in codes:
            (by_date.setdefault(code_dates[c], []) if c in code_dates else undated).append(c)
        text = format_dated_codes(sorted(by_date.items()))
        return (" ".join(undated) + "\n\n" + text) if undated else text

    def _poll_code_dates(self):
        """The GC codes box may be changed in many ways (typing, import, fetch, resume): check it periodically and
        lock the Log date while the list carries its own [DD-MM-YYYY] dates."""
        try:
            text = self.txt_gc_codes.get("1.0", "end")
            if text != self._codes_text_seen:
                self._codes_text_seen = text
                self._dates_from_list = has_date_headers(text) and self.logger_mode_var.get() in ("CREATE", "EDIT")
                self._refresh_date_lock()
        except Exception:
            pass
        self.root.after(400, self._poll_code_dates)

    def _set_log_date_locked(self, locked: bool):
        if locked == self._log_date_locked:
            return
        self._log_date_locked = locked
        muted = {"state": "disabled", "fg_color": theme.CARD_BORDER}
        if locked:
            self._entry_date_color = self.entry_date.cget("text_color")
            self.entry_date.configure(state="disabled", text_color=theme.TEXT_MUTED)
            for b in (self.btn_date_today, self.btn_date_down, self.btn_date_up):
                b.configure(**muted)
            self._lbl_date_color = self.lbl_log_date.cget("text_color")
            self.lbl_log_date.configure(text_color=theme.TEXT_MUTED)
        else:
            self.entry_date.configure(state="normal", text_color=self._entry_date_color)
            for b in (self.btn_date_today, self.btn_date_down):
                b.configure(state="normal", fg_color=self._date_arrow_color)
            self.lbl_log_date.configure(text_color=self._lbl_date_color)
            self._refresh_log_date_arrows()

    def _step_log_date(self, delta: int):
        """Log date arrows (delta 0 = Today)."""
        if delta == 0:
            self._set_date_today(self.entry_date)
        else:
            self._step_date(self.entry_date, delta)
        self._refresh_log_date_arrows()

    def _refresh_log_date_arrows(self):
        """Grey out ▲ once the log date is today (a log cannot be in the future)."""
        if getattr(self, "_log_date_locked", False):
            return
        iso = self._parse_to_iso_date(self.entry_date.get())
        try:
            at_limit = datetime.strptime(iso, "%Y-%m-%d").date() >= datetime.now().date()
        except ValueError:
            at_limit = False
        self.btn_date_up.configure(state="disabled" if at_limit else "normal",
                                   fg_color=theme.CARD_BORDER if at_limit else self._date_arrow_color)

    def _add_tab_icons(self, icons: Dict[str, str]):
        """Vector icons (assets/icons/*.svg) in front of the tab names instead of emoji, which look different on
        every system. macOS shows them through the native image loader (sharp on retina), elsewhere a PIL bitmap."""
        folder = os.path.join(get_bundle_dir(), "assets", "icons")
        size = 18
        self._tab_icon_refs = getattr(self, "_tab_icon_refs", [])    # keep the images alive
        for tab_name, file in icons.items():
            try:
                polys = load_svg(os.path.join(folder, f"{file}.svg"), theme.resolve(("#2d241a", "#e5e7eb")))
                pil = render_pil(polys, size * 4)
                img = ctk.CTkImage(light_image=pil, dark_image=pil, size=(size, size))
                btn = self.tabview._segmented_button._buttons_dict[tab_name]
                btn.configure(image=img, compound="left")
                self._tab_icon_refs.append(img)
                if sys.platform == "darwin":
                    try:
                        native = native_image(btn, polys, size)
                        btn._image_label.configure(image=native)
                        self._tab_icon_refs.append(native)
                    except Exception:
                        pass                                      # keep the bitmap
            except Exception:
                continue                                          # a missing icon must never break the UI

    def _on_tab_changed(self):
        self._check_active_checkpoint()

    def _toggle_settings(self):
        self._show_settings(not self._settings_visible)

    def _show_settings(self, show: bool):
        """Open (or close) the Config & accounts page that replaces the tabs while it is shown."""
        if show == self._settings_visible:
            return
        self._settings_visible = show
        if show:
            self.tabview.pack_forget()
            self.tab_settings.pack(fill="both", expand=True, padx=14, pady=(10, 5))
        else:
            self.tab_settings.pack_forget()
            self.tabview.pack(fill="both", expand=True, padx=14, pady=(10, 5))
        self.btn_settings.configure(fg_color=theme.HEADER_ICON_BG if show else "transparent")
        self._apply_console_for_settings(show)
        if not show:
            self._check_active_checkpoint()

    def _gear_image(self):
        """The gear for the header (the same vector icon as before on the tab)."""
        size = 22
        try:
            polys = load_svg(os.path.join(get_bundle_dir(), "assets", "icons", "tab_settings.svg"), theme.resolve(theme.HEADER_ICON))
            pil = render_pil(polys, size * 4)
            img = ctk.CTkImage(light_image=pil, dark_image=pil, size=(size, size))
            self._tab_icon_refs.append(img)
            return img, polys, size
        except Exception:
            return None, None, size

    def _build_header(self):
        # Logo / Title with version tag
        title_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        title_box.pack(side="left", padx=18, pady=12)

        ctk.CTkLabel(
            title_box,
            text=tr("GC Autologger"),
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(side="left")

        ctk.CTkLabel(
            title_box,
            text=f"v{APP_VERSION}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#635543", "#94a3b8")
        ).pack(side="left", padx=(6, 0), pady=(4, 0))

        # Gear: opens "Config & accounts" (rightmost in the bar)
        gear, polys, gsize = self._gear_image()
        self.btn_settings = ctk.CTkButton(
            self.header_frame, text="" if gear else "⚙", image=gear, width=38, height=34, corner_radius=8,
            fg_color="transparent", hover_color=theme.CARD_BORDER, command=self._toggle_settings)
        self.btn_settings.pack(side="right", padx=(0, 12))
        if gear and sys.platform == "darwin":
            try:
                native = native_image(self.btn_settings, polys, gsize)
                self.btn_settings._image_label.configure(image=native)
                self._tab_icon_refs.append(native)
            except Exception:
                pass

        # Connection status badge
        self.status_badge = ctk.CTkLabel(
            self.header_frame,
            text=tr("● Connecting..."),
            text_color=theme.ACCENT_YELLOW,
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.status_badge.pack(side="right", padx=18)

        # Login button
        self.btn_relogin = ctk.CTkButton(
            self.header_frame,
            text=tr("Login / re-auth"),
            width=110,
            height=30,
            command=self._on_click_login
        )
        self.btn_relogin.pack(side="right", padx=8)

        # Account selector
        acc_names = [a.username for a in self.config.accounts] or [tr("No accounts")]
        self.acc_combo = ctk.CTkComboBox(
            self.header_frame,
            values=acc_names,
            width=170,
            command=self._on_account_switched
        )
        self.acc_combo.pack(side="right", padx=8)

        acc_lbl = ctk.CTkLabel(self.header_frame, text=tr("Active account:"), text_color=theme.TEXT_MUTED)
        acc_lbl.pack(side="right", padx=4)

    # --------------------------------------------------------------------------
    # Tab 1: Coordinates Upload
    # --------------------------------------------------------------------------

    def _build_tab_coords(self):
        # File selection bar
        file_frame = ctk.CTkFrame(self.tab_coords, fg_color="transparent")
        file_frame.pack(fill="x", pady=8, padx=6)

        ctk.CTkLabel(file_frame, text=tr("GPX / LOC source:"), font=ctk.CTkFont(weight="bold")).pack(side="left", padx=5)

        self.coords_path_entry = ctk.CTkEntry(file_frame, placeholder_text=tr("Select GPX/LOC file(s)..."))
        self.coords_path_entry.pack(side="left", fill="x", expand=True, padx=8)

        ctk.CTkButton(file_frame, text=tr("Browse file(s)"), width=110, command=self._browse_coords_file).pack(side="left", padx=4)
        ctk.CTkButton(file_frame, text=tr("Load items"), width=90, fg_color=theme.ACCENT_BLUE, command=self._load_coords_items).pack(side="left", padx=4)

        # Resume banner frame (shown if an unfinished run is detected)
        self.frame_resume_coords = HatchedBanner(self.tab_coords)
        self.btn_resume_action = self.frame_resume_coords.add_button(
            tr("▶ Resume upload"), self._on_resume_coords_clicked, width=140)
        self.btn_discard_action = self.frame_resume_coords.add_button(
            tr("Discard"), self._on_discard_coords_clicked, width=80,
            fg_color=theme.ACCENT_RED, hover_color=theme.ACCENT_RED_HOVER)

        # Mode & options frame
        self.coords_opt_frame = ctk.CTkFrame(self.tab_coords)
        self.coords_opt_frame.pack(fill="x", pady=6, padx=6)

        # Row 0: Target data selection (Coordinates / Personal Notes)
        self.lbl_coords_data = ctk.CTkLabel(self.coords_opt_frame, text=tr("Upload data:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_coords_data.grid(row=0, column=0, padx=10, pady=(8, 4), sticky="w")

        self.var_upload_coords = ctk.BooleanVar(value=True)
        self.chk_upload_coords = ctk.CTkCheckBox(
            self.coords_opt_frame,
            text=tr("Upload coordinates"),
            variable=self.var_upload_coords,
            command=self._on_coords_options_changed
        )
        self.chk_upload_coords.grid(row=0, column=1, padx=10, pady=(8, 4), sticky="w")

        self.var_upload_notes = ctk.BooleanVar(value=True)
        self.chk_upload_notes = ctk.CTkCheckBox(
            self.coords_opt_frame,
            text=tr("Upload personal notes"),
            variable=self.var_upload_notes,
            command=self._on_coords_options_changed
        )
        self.chk_upload_notes.grid(row=0, column=2, padx=15, pady=(8, 4), sticky="w")
        help_button(self.coords_opt_frame, "coords_data").grid(row=0, column=3, padx=(0, 10), pady=(8, 4), sticky="w")

        # Row 1: Upload mode selector (Complete overwrite / Only unmodified)
        self.lbl_coords_mode = ctk.CTkLabel(self.coords_opt_frame, text=tr("Upload mode:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_coords_mode.grid(row=1, column=0, padx=10, pady=(4, 8), sticky="w")

        self.coords_mode_var = ctk.StringVar(value=CoordinateUploader.MODE_OVERWRITE_ALL)
        self.rad_coords_overwrite = RadioButton(
            self.coords_opt_frame,
            text=tr("Complete overwrite"),
            variable=self.coords_mode_var,
            value=CoordinateUploader.MODE_OVERWRITE_ALL
        )
        self.rad_coords_overwrite.grid(row=1, column=1, padx=10, pady=(4, 8), sticky="w")

        self.rad_coords_unmodified = RadioButton(
            self.coords_opt_frame,
            text=tr("Only unmodified"),
            variable=self.coords_mode_var,
            value=CoordinateUploader.MODE_UNMODIFIED_ONLY
        )
        self.rad_coords_unmodified.grid(row=1, column=2, padx=15, pady=(4, 8), sticky="w")
        help_button(self.coords_opt_frame, "coords_mode").grid(row=1, column=3, padx=(0, 10), pady=(4, 8), sticky="w")

        # Row 3: cache types to upload (own filter, independent of the Logging tab)
        self.lbl_coords_types = ctk.CTkLabel(self.coords_opt_frame, text=tr("Cache types:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_coords_types.grid(row=3, column=0, padx=10, pady=(4, 8), sticky="nw")
        self.filter_bar_coords = CacheTypeFilterBar(
            self.coords_opt_frame, self.config.coords_filters, on_change=self._on_coords_filter_changed)
        self.filter_bar_coords.grid(row=3, column=1, columnspan=3, padx=10, pady=(0, 8), sticky="w")

        # Row 4: archived caches (the GPX says which ones are) are left out before anything is sent
        self.var_coords_skip_archived = ctk.BooleanVar(value=self.config.coords_skip_archived)
        self.lbl_coords_status = ctk.CTkLabel(self.coords_opt_frame, text=tr("Cache status:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_coords_status.grid(row=4, column=0, padx=10, pady=(0, 8), sticky="w")
        self.chk_coords_skip_archived = ctk.CTkCheckBox(
            self.coords_opt_frame, text=tr("Omit archived"), variable=self.var_coords_skip_archived,
            command=self._on_coords_skip_archived_changed)
        self.chk_coords_skip_archived.grid(row=4, column=1, columnspan=3, padx=10, pady=(0, 8), sticky="w")
        self._apply_archived_option_visibility()

        # Row 5: the same upload for other saved accounts too, one after another
        self.picker_coords_accounts = AccountPicker(
            self.coords_opt_frame, tr("Also upload for accounts:"))
        self.picker_coords_accounts.grid(row=5, column=0, columnspan=4, padx=10, pady=(0, 10), sticky="w")


        # Summary / Queue label
        self.lbl_coords_summary = ctk.CTkLabel(
            self.tab_coords,
            text=tr("No GPX file loaded yet. Choose a file or folder above."),
            font=ctk.CTkFont(size=13),
            text_color=theme.TEXT_MUTED
        )
        self.lbl_coords_summary.pack(anchor="w", padx=10, pady=(6, 4))

        # Controls (Start / Pause / Cancel)
        ctrl_frame = ctk.CTkFrame(self.tab_coords, fg_color="transparent")
        ctrl_frame.pack(fill="x", pady=8, padx=6)

        self.btn_coords_start = ctk.CTkButton(
            ctrl_frame,
            text=tr("▶ Start upload"),
            font=ctk.CTkFont(weight="bold"),
            fg_color=theme.ACCENT_GREEN,
            hover_color=theme.ACCENT_GREEN_HOVER,
            height=36,
            command=self._start_coords_upload
        )
        self.btn_coords_start.pack(side="left", padx=6)

        self.btn_coords_pause = ctk.CTkButton(
            ctrl_frame,
            text=PAUSE_ICON,
            width=52,
            height=36,
            state="disabled",
            command=self._toggle_pause
        )
        self.btn_coords_pause.pack(side="left", padx=6)

        self.btn_coords_stop = ctk.CTkButton(
            ctrl_frame,
            text=STOP_ICON,
            width=52,
            height=36,
            fg_color=theme.ACCENT_RED,
            state="disabled",
            command=self._stop_operation
        )
        self.btn_coords_stop.pack(side="left", padx=6)

    def _on_coords_options_changed(self):
        upload_coords = self.var_upload_coords.get()
        upload_notes = self.var_upload_notes.get()
        has_any = upload_coords or upload_notes

        # Toggle upload mode radio buttons availability
        radio_state = "normal" if has_any else "disabled"
        self.rad_coords_overwrite.configure(state=radio_state)
        self.rad_coords_unmodified.configure(state=radio_state)
        self.lbl_coords_mode.configure(text_color=theme.TEXT_PRIMARY if has_any else theme.TEXT_MUTED)

        # Start button enabled only if at least one checkbox is selected
        if not has_any:
            self.btn_coords_start.configure(state="disabled")
        elif not self.is_running:
            self.btn_coords_start.configure(state="normal")

    # --------------------------------------------------------------------------
    # Tab 2: Bulk Log Caches
    # --------------------------------------------------------------------------

    def _build_tab_logger(self):
        # Action mode selector (Create logs / Edit logs / Delete logs)
        mode_frame = ctk.CTkFrame(self.tab_logger, fg_color="transparent")
        mode_frame.pack(fill="x", padx=14, pady=(8, 4))

        self.lbl_logger_action = ctk.CTkLabel(mode_frame, text=tr("Action:"), font=ctk.CTkFont(weight="bold", size=13))
        self.lbl_logger_action.pack(side="left", padx=(0, 10))

        self.logger_mode_var = ctk.StringVar(value="CREATE")
        self.logger_mode_seg = ctk.CTkSegmentedButton(
            mode_frame,
            values=[tr("Create logs"), tr("Edit logs"), tr("Send drafts"), tr("Delete logs")],
            command=self._on_logger_mode_changed
        )
        self.logger_mode_seg.set(tr("Create logs"))
        self.logger_mode_seg.pack(side="left")
        help_button(mode_frame, "action_mode").pack(side="left", padx=(10, 0))

        log_grid = ctk.CTkFrame(self.tab_logger, fg_color="transparent")
        log_grid.pack(fill="both", expand=True, padx=8, pady=4)
        log_grid.grid_columnconfigure(0, weight=1, uniform="col")
        log_grid.grid_columnconfigure(1, weight=1, uniform="col")
        log_grid.grid_rowconfigure(0, weight=1)

        # Left side: inputs & draft settings (locked to 50% width via uniform="col")
        self.logger_left_box = ctk.CTkFrame(log_grid)
        self.logger_left_box.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.logger_left_box.grid_columnconfigure(1, weight=1)

        # Delete mode informational frame (shown only in Delete mode, left-aligned)
        self.frame_delete_info = ctk.CTkFrame(
            self.logger_left_box,
            fg_color=("#f8e0d8", "#3b1d1d"),
            border_width=1,
            border_color=theme.ACCENT_RED,
            corner_radius=6
        )
        self.lbl_delete_info = ctk.CTkLabel(
            self.frame_delete_info,
            text=tr("Permanently deletes all your logs on the listed GC codes."),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#8f3021", "#fca5a5"),
            justify="left",
            anchor="w"
        )
        self.lbl_delete_info.pack(fill="x", padx=16, pady=16, anchor="w")
        self._fit_wrap(self.lbl_delete_info, margin=40)

        # Log Type
        self.lbl_log_type = ctk.CTkLabel(self.logger_left_box, text=tr("Log type:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_log_type.grid(row=0, column=0, padx=10, pady=8, sticky="w")
        type_options = list(self.LOG_TYPE_DISPLAY.values())
        self.combo_log_type = ctk.CTkComboBox(self.logger_left_box, values=type_options, width=200)
        self.combo_log_type.set(self.LOG_TYPE_DISPLAY["FOUND"])
        self.combo_log_type.grid(row=0, column=1, padx=10, pady=8, sticky="w")

        # Date
        self.lbl_log_date = ctk.CTkLabel(self.logger_left_box, text=tr("Log date:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_log_date.grid(row=1, column=0, padx=10, pady=8, sticky="w")
        self.date_box = ctk.CTkFrame(self.logger_left_box, fg_color="transparent")
        self.date_box.grid(row=1, column=1, padx=10, pady=8, sticky="w")
        self.entry_date = ctk.CTkEntry(self.date_box, width=max(104, int(ctk.CTkFont().measure(self.KEEP_ORIGINAL)) + 24), placeholder_text=tr("DD-MM-YYYY"))
        self.entry_date.insert(0, datetime.now().strftime("%d-%m-%Y"))
        self.entry_date.pack(side="left")
        self.btn_date_today = ctk.CTkButton(self.date_box, text=tr("Today"), width=50, text_color_disabled=theme.TEXT_DISABLED, command=lambda: self._step_log_date(0))
        self.btn_date_today.pack(side="left", padx=3)
        self.btn_date_down = ctk.CTkButton(self.date_box, text="▼", width=26, text_color_disabled=theme.TEXT_DISABLED, command=lambda: self._step_log_date(-1))
        self.btn_date_down.pack(side="left", padx=2)
        self.btn_date_up = ctk.CTkButton(self.date_box, text="▲", width=26, text_color_disabled=theme.TEXT_DISABLED, command=lambda: self._step_log_date(1))
        self.btn_date_up.pack(side="left", padx=2)
        self._date_arrow_color = self.btn_date_up.cget("fg_color")
        self.entry_date.bind("<KeyRelease>", lambda _e: self._refresh_log_date_arrows())
        self._refresh_log_date_arrows()
        self._log_date_locked = False
        self._codes_text_seen = None

        # Templates
        self.lbl_log_tmpl = ctk.CTkLabel(self.logger_left_box, text=tr("Template:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_log_tmpl.grid(row=2, column=0, padx=10, pady=8, sticky="w")
        templates = self.config.log_templates or ["TFTC."]
        self.combo_template = ctk.CTkComboBox(self.logger_left_box, values=templates, width=200, command=self._on_template_selected)
        self.combo_template.grid(row=2, column=1, padx=10, pady=8, sticky="ew")

        # Log Text Box (with wrap="word" so words remain whole; compact fixed height 120)
        self.lbl_log_msg = ctk.CTkLabel(self.logger_left_box, text=tr("Log text:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_log_msg.grid(row=3, column=0, padx=10, pady=4, sticky="nw")
        self.txt_log_message = ctk.CTkTextbox(self.logger_left_box, height=120, wrap="word")
        self.txt_log_message.grid(row=3, column=1, padx=10, pady=4, sticky="nsew")
        if templates:
            self.txt_log_message.insert("1.0", templates[0])

        # Cache type filter (icons under Log text; shared with Config -> Filters, only used when creating logs)
        self._filter_bars = []
        self.lbl_cache_types = ctk.CTkLabel(self.logger_left_box, text=tr("Cache types:"), font=ctk.CTkFont(weight="bold"))
        self.filter_bar_logger = self._new_filter_bar(self.logger_left_box)
        self._show_logger_filter_bar(True)

        # Send answers to EarthCache / Virtual Cache owners (greyed unless one of those types is switched on)
        self.lbl_send_answers = ctk.CTkLabel(self.logger_left_box, text=tr("Send answers:"), font=ctk.CTkFont(weight="bold"))
        self._label_color = self.lbl_log_type.cget("text_color")
        self._textbox_color = self.txt_log_message.cget("text_color")
        self.answers_row = ctk.CTkFrame(self.logger_left_box, fg_color="transparent")
        # Two identical controls stacked in one cell: the active one and a permanently greyed copy. Greying out is a
        # tkraise() of the other one, so it is instant (disabling the real control redraws every segment visibly).
        seg_cell = ctk.CTkFrame(self.answers_row, fg_color="transparent")
        seg_cell.pack(side="left")
        seg_values = self._answer_labels("CREATE")
        self.seg_answers_dim = ctk.CTkSegmentedButton(seg_cell, values=seg_values, state="disabled", font=ctk.CTkFont(size=11))
        self.seg_answers_dim.grid(row=0, column=0)
        self.seg_answers = ctk.CTkSegmentedButton(seg_cell, values=seg_values, command=self._on_answer_mode_selected, font=ctk.CTkFont(size=11))
        self.seg_answers.grid(row=0, column=0)
        help_button(self.answers_row, "send_answers").pack(side="left", padx=(8, 0))
        self._dates_from_list = False
        self._answers_only = False
        self._answers_ui_key = None
        self._answers_seg_values = None

        # Right side: Target GC codes & Answers approval (locked to 50% width via uniform="col")
        self.logger_right_box = ctk.CTkFrame(log_grid)
        self.logger_right_box.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

        # Standard GC codes input container (in logger_right_box)
        self.frame_gc_codes_input = ctk.CTkFrame(self.logger_right_box, fg_color="transparent")
        self.frame_gc_codes_input.pack(fill="both", expand=True)

        gc_hdr_frame = ctk.CTkFrame(self.frame_gc_codes_input, fg_color="transparent", height=48)
        gc_hdr_frame.pack(fill="x", padx=10, pady=(6, 4))
        gc_hdr_frame.pack_propagate(False)
        ctk.CTkLabel(
            gc_hdr_frame,
            text=tr("Target GC codes (from GPX or paste here):"),
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left", pady=10)

        # Caches of a user (own finds / another user) for a date range, loaded into the box below
        # bottom row: while ticked, the import / load buttons (red) REMOVE their codes from the box
        subtract_row = ctk.CTkFrame(self.frame_gc_codes_input, fg_color="transparent")
        subtract_row.pack(side="bottom", fill="x", padx=10, pady=(0, 6))
        self.var_subtract_codes = ctk.BooleanVar(value=False)
        self.chk_subtract_codes = ctk.CTkCheckBox(subtract_row, text=tr("Subtract imported codes"), variable=self.var_subtract_codes,
                                                  command=self._on_subtract_codes_changed)
        self.chk_subtract_codes.pack(side="left", padx=4)
        help_button(subtract_row, "subtract_codes").pack(side="left", padx=(6, 0))
        source_row = ctk.CTkFrame(self.frame_gc_codes_input, fg_color="transparent")
        source_row.pack(side="bottom", fill="x", padx=10, pady=(0, 4))
        self.btn_my_finds = ctk.CTkButton(source_row, text=tr("My finds"), width=120, height=34, command=lambda: self._open_user_finds_dialog(False))
        self.btn_my_finds.pack(side="left", padx=4)
        self.btn_copy_user = ctk.CTkButton(source_row, text=tr("Copy user"), width=120, height=34, command=lambda: self._open_user_finds_dialog(True))
        self.btn_copy_user.pack(side="left", padx=4)
        ctk.CTkButton(source_row, text=tr("Clear codes"), width=90, height=34, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=lambda: self.txt_gc_codes.delete("1.0", "end")).pack(side="left", padx=4)

        btn_row = ctk.CTkFrame(self.frame_gc_codes_input, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=10, pady=(4, 4))
        self.btn_import_gpx = ctk.CTkButton(btn_row, text=tr("Import from GPX"), width=120, height=34, command=self._import_codes_from_file)
        self.btn_import_gpx.pack(side="left", padx=4)
        self.btn_import_list = ctk.CTkButton(btn_row, text=tr("Import from List"), width=120, height=34, command=lambda: self._open_gc_list_import_dialog("bulk"))
        self.btn_import_list.pack(side="left", padx=4)
        self.btn_import_console = ctk.CTkButton(btn_row, text=tr("Import from console"), width=120, height=34, command=self._import_codes_from_console)
        self.btn_import_console.pack(side="left", padx=4)
        self._import_buttons = [(b, b.cget("fg_color"), b.cget("hover_color")) for b in (
            self.btn_import_gpx, self.btn_import_list, self.btn_import_console, self.btn_my_finds, self.btn_copy_user)]


        self.txt_gc_codes = ctk.CTkTextbox(self.frame_gc_codes_input, wrap="word")
        self.txt_gc_codes.pack(side="top", fill="both", expand=True, padx=10, pady=4)

        # Send drafts: the drafts come from the account, so the right half only says so
        self.frame_drafts_note = ctk.CTkFrame(self.logger_right_box, fg_color="transparent")
        drafts_box = ctk.CTkFrame(self.frame_drafts_note, fg_color="transparent")
        drafts_box.place(relx=0.5, rely=0.45, anchor="center")
        src_row = ctk.CTkFrame(drafts_box, fg_color="transparent")
        src_row.pack(pady=(0, 10))
        self.lbl_drafts_source = ctk.CTkLabel(src_row, text=tr("Drafts from account:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_drafts_source.pack(side="left", padx=(0, 8))
        self.combo_drafts_source = ctk.CTkComboBox(src_row, values=[tr("This account")], width=200, state="readonly",
                                                   command=lambda _v: (self.var_delete_drafts.set(False), self._update_drafts_source_hint()))
        self.combo_drafts_source.set(tr("This account"))
        self.combo_drafts_source.pack(side="left")
        help_button(src_row, "drafts_source").pack(side="left", padx=(8, 0))
        self.lbl_drafts_hint = ctk.CTkLabel(drafts_box, text="", font=ctk.CTkFont(size=13), text_color=theme.TEXT_MUTED,
                                            justify="center")
        self.lbl_drafts_hint.pack()
        self._fit_wrap(self.lbl_drafts_hint, margin=60)
        # only offered while another account is the source; never saved, always off at the start
        self.var_delete_drafts = ctk.BooleanVar(value=False)
        self.chk_delete_drafts = ctk.CTkCheckBox(drafts_box, text=tr("Delete the drafts after logging"),
                                                 variable=self.var_delete_drafts)
        self._update_drafts_source_hint()

        # Resume banner frame (shown if an unfinished logging run is detected)
        self.frame_resume_logging = HatchedBanner(self.tab_logger)
        self.btn_resume_logging_action = self.frame_resume_logging.add_button(
            tr("▶ Resume logging"), self._on_resume_logging_clicked, width=140)
        self.btn_discard_logging_action = self.frame_resume_logging.add_button(
            tr("Discard"), self._on_discard_logging_clicked, width=80,
            fg_color=theme.ACCENT_RED, hover_color=theme.ACCENT_RED_HOVER)

        # Control buttons (Start / Pause / Stop)
        ctrl_frame_log = ctk.CTkFrame(self.tab_logger, fg_color="transparent")
        ctrl_frame_log.pack(fill="x", padx=14, pady=8)

        self.btn_log_start = ctk.CTkButton(
            ctrl_frame_log,
            text=tr("▶ Start bulk logging"),
            font=ctk.CTkFont(weight="bold"),
            fg_color=theme.ACCENT_GREEN,
            hover_color=theme.ACCENT_GREEN_HOVER,
            height=36,
            width=180,
            command=self._start_bulk_logging
        )
        self.btn_log_start.pack(side="left", padx=(0, 6))

        self.btn_log_pause = ctk.CTkButton(
            ctrl_frame_log,
            text=PAUSE_ICON,
            width=52,
            height=36,
            state="disabled",
            command=self._toggle_pause
        )
        self.btn_log_pause.pack(side="left", padx=6)

        self.btn_log_stop = ctk.CTkButton(
            ctrl_frame_log,
            text=STOP_ICON,
            width=52,
            height=36,
            fg_color=theme.ACCENT_RED,
            state="disabled",
            command=self._stop_operation
        )
        self.btn_log_stop.pack(side="left", padx=6)

        # same look and place as the "unfinished run" banner: shown while an answer request waits (the window may
        # have been closed) or while auto-send is running
        self.banner_answers = HatchedBanner(self.tab_logger)
        self.btn_open_answers = self.banner_answers.add_button(tr("Open answer window"), self.answer_window.reopen, width=170)

        self._on_logger_mode_changed(tr("Create logs"))      # initial layout

    # modes: CREATE / EDIT / DRAFTS / DELETE
    _MODE_OF_LABEL = {"Create logs": "CREATE", "Edit logs": "EDIT", "Send drafts": "DRAFTS", "Send concepts": "DRAFTS",
                      "Delete logs": "DELETE"}
    _ANSWER_LABELS = {
        "CREATE": {"off": "Off", "log": "Send & log", "only": "Send only"},
        "EDIT": {"off": "Off", "log": "Send & edit", "only": "Send only"},
        "DRAFTS": {"off": "Off", "log": "Send & publish", "only": "Send only"},
    }

    def _answer_labels(self, mode: str) -> List[str]:
        return [tr(v) for v in self._ANSWER_LABELS[mode].values()]

    def _on_logger_mode_changed(self, mode_val: str):
        mode = self._MODE_OF_LABEL.get(src(mode_val), "CREATE")
        self.logger_mode_var.set(mode)
        keep_mode = mode in ("EDIT", "DRAFTS")             # fields may say "keep original"
        self._lock_log_fields(False)                        # unlock first: locked widgets cannot be changed
        self._answers_ui_key = None                         # force the Send answers row to be rebuilt for this mode

        # right half: GC codes (drafts come from the account instead)
        if mode == "DRAFTS":
            self.frame_gc_codes_input.pack_forget()
            self.frame_drafts_note.pack(fill="both", expand=True)
        else:
            self.frame_drafts_note.pack_forget()
            self.frame_gc_codes_input.pack(fill="both", expand=True)

        fields = (self.lbl_log_type, self.combo_log_type, self.lbl_log_date, self.date_box,
                  self.lbl_log_tmpl, self.combo_template, self.lbl_log_msg, self.txt_log_message)
        if mode == "DELETE":
            for w in fields:
                w.grid_remove()
            self.frame_delete_info.grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 6), sticky="ew")
            self.btn_log_start.configure(text=tr("▶ Delete logs"), fg_color=theme.ACCENT_RED, hover_color=theme.ACCENT_RED_HOVER)
        else:
            self.frame_delete_info.grid_remove()
            self.lbl_log_type.grid(row=0, column=0, padx=10, pady=8, sticky="w")
            self.combo_log_type.grid(row=0, column=1, padx=10, pady=8, sticky="w")
            self.lbl_log_date.grid(row=1, column=0, padx=10, pady=8, sticky="w")
            self.date_box.grid(row=1, column=1, padx=10, pady=8, sticky="w")
            self.lbl_log_tmpl.grid(row=2, column=0, padx=10, pady=8, sticky="w")
            self.combo_template.grid(row=2, column=1, padx=10, pady=8, sticky="ew")
            self.lbl_log_msg.grid(row=3, column=0, padx=10, pady=4, sticky="nw")
            self.txt_log_message.grid(row=3, column=1, padx=10, pady=4, sticky="nsew")

            type_options = list(self.LOG_TYPE_DISPLAY.values())
            templates = self.config.log_templates or ["TFTC."]
            if keep_mode:
                type_options = [self.KEEP_ORIGINAL] + type_options
                templates = [self.KEEP_ORIGINAL] + templates
            self.combo_log_type.configure(values=type_options)
            self.combo_log_type.set(self.KEEP_ORIGINAL if keep_mode else (
                self.combo_log_type.get() if self.combo_log_type.get() in type_options else self.LOG_TYPE_DISPLAY["FOUND"]))
            self.combo_template.configure(values=templates)
            self.combo_template.set(templates[0])
            self.txt_log_message.delete("1.0", "end")
            self.txt_log_message.insert("1.0", templates[0])

            # date: empty = keep the original date (Edit / Send drafts), otherwise today
            self._set_entry_text(self.entry_date, "" if keep_mode else
                                 (self.entry_date.get().strip() or datetime.now().strftime("%d-%m-%Y")))
            self.entry_date.configure(placeholder_text=tr("Keep original") if keep_mode else tr("DD-MM-YYYY"))
            self._refresh_log_date_arrows()

            if mode == "CREATE":
                self.btn_log_start.configure(text=tr("▶ Start bulk logging"), fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER)
            elif mode == "EDIT":
                self.btn_log_start.configure(text=tr("▶ Start editing logs"), fg_color=theme.ACCENT_BLUE, hover_color=theme.ACCENT_BLUE_HOVER)
            else:
                self.btn_log_start.configure(text=tr("▶ Start sending drafts"), fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER)

        self._codes_text_seen = None                        # re-check the code list for [date] headers
        self._update_answer_mode_ui()

    # ---- Send answers (EarthCache / Virtual Cache) -----------------------------------------------------------
    def _answers_applicable(self) -> bool:
        """Answers only make sense while EarthCaches or Virtual Caches are switched on in the type filter."""
        f = self.config.filters
        return not f.excludes_group("earth") or not f.excludes_group("virtual")

    def _effective_answer_mode(self) -> str:
        if self.logger_mode_var.get() == "DELETE" or not self._answers_applicable():
            return "off"
        return self.config.answer_mode if self.config.answer_mode in ("log", "only") else "off"

    def _on_answer_mode_selected(self, label: str):
        labels = self._ANSWER_LABELS.get(self.logger_mode_var.get(), self._ANSWER_LABELS["CREATE"])
        key = next((k for k, v in labels.items() if v == src(label)), "off")
        self.config.answer_mode = key
        self.config.send_answers = key != "off"
        self.config_mgr.save()
        self._update_answer_mode_ui()

    def _update_answer_mode_ui(self):
        """Show / grey the Send answers row and lock the log fields while only answers are sent.
        Only touches widgets whose state really changed, so clicking a cache type icon does not flicker."""
        mode = self.logger_mode_var.get()
        if mode == "DELETE":
            if self._answers_ui_key != "DELETE":
                self.lbl_send_answers.grid_remove()
                self.answers_row.grid_remove()
                self._answers_ui_key = "DELETE"
            return
        applicable = self._answers_applicable()
        key = (mode, applicable, self.config.answer_mode)
        if key == self._answers_ui_key:
            return
        self._answers_ui_key = key

        if not self.answers_row.winfo_manager():
            self.lbl_send_answers.grid(row=5, column=0, padx=10, pady=(4, 8), sticky="nw")
            self.answers_row.grid(row=5, column=1, padx=10, pady=(0, 8), sticky="w")
        labels = self._ANSWER_LABELS[mode]
        values = self._answer_labels(mode)
        wanted = tr(labels.get(self.config.answer_mode, labels["off"]))
        for seg in (self.seg_answers, self.seg_answers_dim):
            if values != self._answers_seg_values:       # re-creating the buttons only when the wording changes
                seg.configure(values=values)
            if seg.get() != wanted:
                seg.set(wanted)
        self._answers_seg_values = values
        (self.seg_answers if applicable else self.seg_answers_dim).tkraise()
        self._refresh_answers_label()
        self._lock_log_fields(self._effective_answer_mode() == "only")

    def _refresh_answers_label(self):
        active = self._answers_applicable() and not self._run_locked
        self.lbl_send_answers.configure(text_color=theme.TEXT_PRIMARY if active else theme.TEXT_MUTED)

    def _lock_log_fields(self, locked: bool):
        """'Send only' sends no log, so type, date, template and text are greyed out."""
        if locked == self._answers_only:
            return
        self._answers_only = locked
        self._apply_field_lock()

    def _apply_field_lock(self):
        """Log fields are greyed out while only answers are sent, and while any operation is running."""
        locked = self._answers_only or self._run_locked
        state = "disabled" if locked else "normal"
        for w in (self.combo_log_type, self.combo_template, self.txt_log_message):
            w.configure(state=state)
        self.txt_log_message.configure(text_color=theme.TEXT_MUTED if locked else self._textbox_color)
        for lbl in (self.lbl_log_type, self.lbl_log_tmpl, self.lbl_log_msg):
            lbl.configure(text_color=theme.TEXT_MUTED if locked else self._label_color)
        self._refresh_date_lock()

    def _refresh_date_lock(self):
        self._set_log_date_locked(self._dates_from_list or self._answers_only or self._run_locked)

    def _set_run_locked(self, locked: bool):
        """While an operation runs its settings cannot change (the run works on a copy taken at the start, so changing
        them would only mislead). Greyed out: log type / date / text, mode, filters, answer mode, upload options,
        account pickers. The code boxes and the import buttons stay usable to prepare the next run."""
        if locked == self._run_locked:
            return
        self._run_locked = locked
        state = "disabled" if locked else "normal"
        self.logger_mode_seg.configure(state=state)
        self.seg_answers.configure(state=state)
        # headings follow their controls (greyed while locked, like "Send only" does for the log fields)
        muted_or_normal = theme.TEXT_MUTED if locked else theme.TEXT_PRIMARY
        for lbl in (self.lbl_logger_action, self.lbl_cache_types, self.lbl_coords_data, self.lbl_coords_types, self.lbl_coords_status,
                    self.lbl_gpx_types):
            lbl.configure(text_color=muted_or_normal)
        self._refresh_answers_label()
        self.filter_bar_logger.set_locked(locked)
        self._apply_field_lock()
        # coordinate upload tab
        for w in (self.chk_upload_coords, self.chk_upload_notes, self.chk_coords_skip_archived):
            w.configure(state=state)
        self.filter_bar_coords.set_locked(locked)
        self.filter_bar_gpx.set_locked(locked)
        self.picker_coords_accounts.set_enabled(not locked)
        self.picker_ignore_accounts.set_enabled(not locked)
        self.combo_drafts_source.configure(state="disabled" if locked else "readonly")
        self.lbl_drafts_source.configure(text_color=muted_or_normal)
        self.chk_delete_drafts.configure(state=state)
        self.chk_ignore_empty_source.configure(state=state)
        if locked:
            self.lbl_coords_mode.configure(text_color=theme.TEXT_MUTED)
            self.rad_coords_overwrite.configure(state="disabled")
            self.rad_coords_unmodified.configure(state="disabled")
        else:
            self._on_coords_options_changed()          # radio buttons follow the two checkboxes again

    @staticmethod
    def _set_entry_text(entry, text: str):
        state = entry.cget("state")
        entry.configure(state="normal")
        entry.delete(0, "end")
        if text:
            entry.insert(0, text)
        entry.configure(state=state)

    # --------------------------------------------------------------------------
    # Tab 3: Copy User
    # --------------------------------------------------------------------------

    # --------------------------------------------------------------------------
    # Tab 4: Ignore List
    # --------------------------------------------------------------------------

    def _build_tab_ignore(self):
        box = ctk.CTkFrame(self.tab_ignore)
        box.pack(fill="both", expand=True, padx=14, pady=14)

        section_header(box, tr("Ignore list management (Add / Remove caches)"), "ignore", padx=14, pady=(12, 6))

        # "Unfinished run" bars (shown above the import row when a run was stopped or interrupted)
        for kind, what in (("ignore", "ignore"), ("unignore", "un-ignore")):
            banner = HatchedBanner(box)
            banner.add_button(tr("▶ Resume"), lambda k=kind: self._on_resume_ignore_clicked(k), width=110)
            banner.add_button(tr("Discard"), lambda k=kind: self._discard_run(k), width=80,
                              fg_color=theme.ACCENT_RED, hover_color=theme.ACCENT_RED_HOVER)
            setattr(self, f"frame_resume_{kind}", banner)

        # Import buttons row (matching Bulk Logging design)
        import_row = ctk.CTkFrame(box, fg_color="transparent")
        import_row.pack(fill="x", padx=14, pady=6)
        self._ignore_import_row = import_row

        ctk.CTkButton(import_row, text=tr("Import from GPX"), width=120, command=self._browse_ignore_file).pack(side="left", padx=4)
        ctk.CTkButton(import_row, text=tr("Import from List"), width=120, command=lambda: self._open_gc_list_import_dialog("ignore")).pack(side="left", padx=4)
        ctk.CTkButton(import_row, text=tr("Fetch ignored caches"), width=145, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=self._fetch_ignored_caches).pack(side="left", padx=4)
        ctk.CTkButton(import_row, text=tr("Clear codes"), width=90, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=lambda: self.txt_ignore_codes.delete("1.0", "end")).pack(side="left", padx=4)

        # Text input & review
        ctk.CTkLabel(box, text=tr("GC codes to process (from imported files or paste here):"), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=14, pady=(6, 2))

        self.txt_ignore_codes = ctk.CTkTextbox(box, height=160, wrap="word")
        self.txt_ignore_codes.pack(fill="both", expand=True, padx=14, pady=4)

        self.picker_ignore_accounts = AccountPicker(
            box, tr("Also for accounts:"))
        self.picker_ignore_accounts.pack(fill="x", padx=14, pady=(6, 0))

        btn_row = ctk.CTkFrame(box, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=8)

        ctk.CTkButton(
            btn_row,
            text=tr("Add to ignore list"),
            font=ctk.CTkFont(weight="bold"),
            fg_color=theme.ACCENT_RED,
            hover_color=theme.ACCENT_RED_HOVER,
            height=36,
            command=self._start_bulk_ignore
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_row,
            text=tr("Remove from ignore list"),
            font=ctk.CTkFont(weight="bold"),
            fg_color=theme.ACCENT_GREEN,
            hover_color=theme.ACCENT_GREEN_HOVER,
            height=36,
            command=self._start_bulk_unignore
        ).pack(side="left", padx=4)

        self.chk_ignore_empty_source = ctk.CTkCheckBox(
            btn_row,
            text=tr("Empty source list on ignore"),
            font=ctk.CTkFont(size=12),
            variable=self.var_empty_source_list,
            command=self._on_ignore_empty_source_changed
        )
        self.chk_ignore_empty_source.pack(side="left", padx=10)

        # Friend's idea: keep a copy of the caches in a list of the user's choice before they leave the source list
        self.var_ignore_copy = ctk.BooleanVar(value=bool(self.config.ignore_copy_enabled and self.config.ignore_copy_list_name))
        self.chk_ignore_copy = ctk.CTkCheckBox(
            btn_row, text=tr("Copy to a list first"), font=ctk.CTkFont(size=12),
            variable=self.var_ignore_copy, command=self._on_ignore_copy_toggled)
        self.chk_ignore_copy.pack(side="left", padx=10)
        self.btn_ignore_copy_list = ctk.CTkButton(btn_row, text="", width=120, height=26, fg_color=theme.ACCENT_BLUE,
                                                  font=ctk.CTkFont(size=12, weight="bold"), command=self._ask_ignore_copy_list)
        self._refresh_ignore_copy_widgets()

    # --------------------------------------------------------------------------
    # Tab: merge GPX files into one
    # --------------------------------------------------------------------------

    def _build_tab_gpx(self):
        self.gpx_merge_files: List[str] = []
        self._gpx_formats: Dict[str, str] = {}
        self._gpx_merging = False

        # Source bar (the same look as the coordinate upload tab)
        file_frame = ctk.CTkFrame(self.tab_gpx, fg_color="transparent")
        file_frame.pack(fill="x", pady=8, padx=6)
        ctk.CTkLabel(file_frame, text=tr("GPX files:"), font=ctk.CTkFont(weight="bold")).pack(side="left", padx=5)
        self.entry_gpx_source = ctk.CTkEntry(file_frame, placeholder_text=tr("Select GPX file(s) or a folder..."))
        self.entry_gpx_source.pack(side="left", fill="x", expand=True, padx=8)
        self.entry_gpx_source.bind("<Return>", lambda _e: self._gpx_read_entry())
        self.entry_gpx_source.bind("<FocusOut>", lambda _e: self._gpx_read_entry())
        ctk.CTkButton(file_frame, text=tr("Browse file(s)"), width=110, command=self._gpx_add_files).pack(side="left", padx=4)
        ctk.CTkButton(file_frame, text=tr("Clear list"), width=90, fg_color=theme.CARD_BORDER,
                      text_color=theme.TEXT_PRIMARY, command=self._gpx_clear).pack(side="left", padx=4)

        # Options
        opt = ctk.CTkFrame(self.tab_gpx)
        opt.pack(fill="x", pady=6, padx=6)
        opt.grid_columnconfigure(1, weight=1)
        self.gpx_opt_frame = opt

        ctk.CTkLabel(opt, text=tr("Final coordinates:"), font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=10, pady=(8, 4), sticky="nw")
        mode_box = ctk.CTkFrame(opt, fg_color="transparent")
        mode_box.grid(row=0, column=1, padx=10, pady=(8, 6), sticky="w")
        self.gpx_mode_var = ctk.StringVar(value=self.config.gpx_merge.mode)
        for col, (value, title) in enumerate((("corrected", tr("Single coordinates")), ("waypoint", tr("As a waypoint")))):
            RadioButton(mode_box, text=title, variable=self.gpx_mode_var, value=value,
                        command=self._on_gpx_options_changed).grid(row=0, column=col, padx=(0, 20), sticky="w")
        help_button(mode_box, "gpx_merge").grid(row=0, column=2, sticky="w")
        self.var_gpx_skip_no_final = ctk.BooleanVar(value=self.config.gpx_merge.skip_without_final)
        self.chk_gpx_skip_no_final = ctk.CTkCheckBox(
            mode_box, text=tr("Leave out caches without a final"), variable=self.var_gpx_skip_no_final,
            command=self._on_gpx_options_changed)
        self.chk_gpx_skip_no_final.grid(row=1, column=0, columnspan=3, pady=(8, 0), sticky="w")
        self._apply_gpx_mode()

        self.lbl_gpx_types = ctk.CTkLabel(opt, text=tr("Cache types:"), font=ctk.CTkFont(weight="bold"))
        self.lbl_gpx_types.grid(row=2, column=0, padx=10, pady=(4, 8), sticky="nw")
        self.filter_bar_gpx = CacheTypeFilterBar(opt, self.config.gpx_merge.filters, on_change=self._on_gpx_filter_changed)
        self.filter_bar_gpx.grid(row=2, column=1, columnspan=2, padx=10, pady=(0, 8), sticky="w")

        ctk.CTkLabel(opt, text=tr("Save as:"), font=ctk.CTkFont(weight="bold")).grid(
            row=3, column=0, padx=10, pady=(4, 10), sticky="w")
        out_row = ctk.CTkFrame(opt, fg_color="transparent")
        out_row.grid(row=3, column=1, columnspan=2, padx=10, pady=(4, 10), sticky="ew")
        self.entry_gpx_output = ctk.CTkEntry(out_row, placeholder_text=tr("Where the merged file is saved..."))
        self.entry_gpx_output.pack(side="left", fill="x", expand=True)
        if self.config.gpx_merge.output_path:
            self.entry_gpx_output.insert(0, self.config.gpx_merge.output_path)
        self.entry_gpx_output.bind("<FocusOut>", lambda _e: self._save_gpx_output_path())
        self.entry_gpx_output.bind("<Return>", lambda _e: self._save_gpx_output_path())
        ctk.CTkButton(out_row, text=tr("Browse"), width=90, command=self._gpx_browse_output).pack(side="left", padx=(8, 0))

        # Summary (what is loaded)
        self.lbl_gpx_files = ctk.CTkLabel(self.tab_gpx, text=tr("No files loaded."), font=ctk.CTkFont(size=13),
                                          text_color=theme.TEXT_MUTED)
        self.lbl_gpx_files.pack(anchor="w", padx=10, pady=(6, 4))

        # Controls
        act = ctk.CTkFrame(self.tab_gpx, fg_color="transparent")
        act.pack(fill="x", pady=8, padx=6)
        self.btn_gpx_merge = ctk.CTkButton(act, text=tr("Merge"), height=36, font=ctk.CTkFont(weight="bold"),
                                           fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER,
                                           command=self._gpx_run_merge)
        self.btn_gpx_merge.pack(side="left", padx=6)
        self.lbl_gpx_result = ctk.CTkLabel(act, text="", text_color=theme.TEXT_MUTED, anchor="w", justify="left")
        self.lbl_gpx_result.pack(side="left", padx=12)
        self._fit_wrap(self.lbl_gpx_result, margin=190)

    def _on_gpx_filter_changed(self):
        self.filter_bar_gpx.refresh()
        self.config_mgr.save()

    def _apply_gpx_mode(self):
        """Single coordinates: a cache without a final would look like a solved one, so those are always left out.
        The own choice is kept for the other option."""
        single = self.gpx_mode_var.get() == "corrected"
        self.var_gpx_skip_no_final.set(single or self.config.gpx_merge.skip_without_final)
        self.chk_gpx_skip_no_final.configure(state="disabled" if single else "normal")

    def _on_gpx_options_changed(self):
        if self.config.gpx_merge.mode == "waypoint":        # in the other mode the box is not the user's choice
            self.config.gpx_merge.skip_without_final = bool(self.var_gpx_skip_no_final.get())
        self.config.gpx_merge.mode = self.gpx_mode_var.get()
        self._apply_gpx_mode()
        self.config_mgr.save()

    def _gpx_add_paths(self, paths: List[str]):
        for path in paths:
            if path and path not in self.gpx_merge_files and os.path.isfile(path):
                self.gpx_merge_files.append(path)
                self._gpx_formats[path] = gpx_merge.detect_format(path)
        self._refresh_gpx_files()

    def _gpx_add_files(self):
        initial = self.config.last_browse_dir or self.config.folder_path or os.path.expanduser("~")
        files = filedialog.askopenfilenames(
            title=tr("Select GPX file(s)"), filetypes=[(tr("GPX files"), "*.gpx"), (tr("All files"), "*.*")],
            initialdir=initial if os.path.isdir(initial) else os.path.expanduser("~"))
        if files:
            self.config.last_browse_dir = os.path.dirname(files[0])
            self.config_mgr.save()
            self._gpx_add_paths(list(files))

    def _gpx_clear(self):
        self.gpx_merge_files.clear()
        self._gpx_formats.clear()
        self._refresh_gpx_files()

    def _refresh_gpx_files(self):
        n = len(self.gpx_merge_files)
        shown = ""
        if n == 1:
            shown = self.gpx_merge_files[0]
        elif n > 1:
            names = ", ".join(os.path.basename(f) for f in self.gpx_merge_files[:2])
            shown = f"[{n} files] {names}{'...' if n > 2 else ''}"
        self.entry_gpx_source.delete(0, "end")
        if shown:
            self.entry_gpx_source.insert(0, shown)
        if n:
            counts: Dict[str, int] = {}
            for path in self.gpx_merge_files:
                label = gpx_merge.FORMAT_LABELS[self._gpx_formats.get(path, "full")]
                counts[label] = counts.get(label, 0) + 1
            text = tr("{count} file(s) loaded.", count=n) + " " + ", ".join(f"{k} ×{v}" for k, v in counts.items())
        else:
            text = tr("No files loaded.")
        self.lbl_gpx_files.configure(text=text)

    def _gpx_read_entry(self):
        """Paths typed or pasted into the source box (files or folders, separated by ';') replace the list."""
        raw = self.entry_gpx_source.get().strip()
        if not raw or raw.startswith("[") or raw in self.gpx_merge_files:
            return
        paths: List[str] = []
        for part in (p.strip().strip('"') for p in raw.split(";")):
            if os.path.isdir(part):
                paths += sorted(os.path.join(part, n) for n in os.listdir(part) if n.lower().endswith(".gpx"))
            elif os.path.isfile(part):
                paths.append(part)
        if not paths:
            self.lbl_gpx_files.configure(text=tr("No files selected or path not found."), text_color=theme.ACCENT_RED)
            return
        self.lbl_gpx_files.configure(text_color=theme.TEXT_MUTED)
        self._gpx_clear()
        self._gpx_add_paths(paths)

    def _save_gpx_output_path(self):
        path = self.entry_gpx_output.get().strip()
        if path != self.config.gpx_merge.output_path:
            self.config.gpx_merge.output_path = path
            self.config_mgr.save()

    def _gpx_suggested_name(self) -> str:
        """Name offered in the 'Save as' dialog: <name of the last output>_FINAL / _WAYPOINT, without the extension (the dialog adds
        .gpx itself - with the extension here macOS showed it twice)."""
        stem = os.path.splitext(os.path.basename(self.entry_gpx_output.get().strip()))[0] or "merged"
        for suffix in ["_FINAL", "_WAYPOINT"] + ["_" + gpx_merge.FORMAT_LABELS[f].upper() for f in gpx_merge.FORMATS]:
            if stem.upper().endswith(suffix) and len(stem) > len(suffix):
                stem = stem[:-len(suffix)]
                break
        return stem + ("_WAYPOINT" if self.config.gpx_merge.mode == "waypoint" else "_FINAL")

    def _gpx_browse_output(self):
        current = self.entry_gpx_output.get().strip()
        start_dir = os.path.dirname(current) if current else (self.config.last_browse_dir or os.path.expanduser("~"))
        path = filedialog.asksaveasfilename(
            title=tr("Save the merged file as"), defaultextension=".gpx", filetypes=[(tr("GPX files"), "*.gpx")],
            initialdir=start_dir if os.path.isdir(start_dir) else os.path.expanduser("~"),
            initialfile=self._gpx_suggested_name())
        if path:
            self.entry_gpx_output.delete(0, "end")
            self.entry_gpx_output.insert(0, path)
            self._save_gpx_output_path()

    def _gpx_run_merge(self):
        if self._gpx_merging:
            return
        self._gpx_read_entry()
        self._save_gpx_output_path()
        output = self.entry_gpx_output.get().strip()
        if not self.gpx_merge_files:
            messagebox.showwarning(tr("Merge GPX"), tr("Add the GPX files to merge first."), parent=self.root)
            return
        if not output:
            messagebox.showwarning(tr("Merge GPX"), tr("Choose where to save the merged file."), parent=self.root)
            return
        if os.path.exists(output) and not messagebox.askyesno(
                tr("Merge GPX"), tr("The file already exists:\n{path}\nOverwrite it?", path=output), parent=self.root):
            return
        fmt, files = self.config.gpx_merge.mode, list(self.gpx_merge_files)
        skip_no_final = fmt == "corrected" or self.config.gpx_merge.skip_without_final
        excluded = list(self.config.gpx_merge.filters.excluded_types)   # snapshot for this run
        self._gpx_merging = True
        self.btn_gpx_merge.configure(state="disabled")
        self.lbl_gpx_result.configure(text=tr("Merging..."), text_color=theme.TEXT_MUTED)

        def in_main_thread(ask, default):
            """The merge runs in a worker thread; a dialog has to run in the main one and the merge waits for the answer."""
            answer, done = [default], threading.Event()

            def show():
                try:
                    answer[0] = ask()
                finally:
                    done.set()
            self.root.after(0, show)
            done.wait()
            return answer[0]

        def pick_from_notes(found):
            return in_main_thread(lambda: NoteFinalsDialog(self.root, found).ask(), [])

        def confirm_listings(n):
            minutes = max(1, round(n / 60))                 # about a second per cache
            text = tr(
                "The files have only the final of {n} caches, not their default coordinates. To write the final as a waypoint, the default coordinates have to be looked up on Geocaching.com (about {minutes} min).\n\nLook them up?\n\nNo - the merge is cancelled. Without looking up, choose \"Single coordinates\".",
                n=n, minutes=minutes)
            return in_main_thread(lambda: messagebox.askyesno(tr("Merge GPX"), text, parent=self.root), False)

        note_mark = tr("Final coordinates taken from the text of this note.")
        account = self.config_mgr.get_account_by_username(self.acc_combo.get()) or self.config_mgr.get_default_account()

        def listings(codes):
            """Called by the merge only when some positions cannot be decided from the files: logs in when necessary."""
            client = getattr(self, "client", None)
            if client is None:
                return None
            if not client.is_logged_in():
                if self.is_running or not account:
                    return None
                self.log(f"Logging in as {account.username}...", "info")
                ok, msg = client.switch_account(account.username, account.password)
                self.root.after(0, lambda: self._update_status_badge(
                    ok, tr("● Connected as {username}", username=account.username) if ok else tr("● Not connected")))
                if not ok:
                    self.log(f"Login failed: {msg}", "warning")
                    return None
            stop = threading.Event()

            def stop_button(on: bool):
                self.btn_gpx_merge.configure(**({"text": tr("Stop looking up"), "state": "normal", "command": stop.set} if on else
                                                {"text": tr("Merge"), "state": "disabled", "command": self._gpx_run_merge}))

            def on_progress(done, total):
                self.root.after(0, lambda: self.lbl_gpx_result.configure(
                    text=tr("Looking up the default coordinates: {done} of {total}", done=done, total=total)))
            self.root.after(0, lambda: stop_button(True))
            try:
                return gpx_merge.listing_coordinates(client, codes, on_progress, stop.is_set)
            finally:
                self.root.after(0, lambda: stop_button(False))

        def worker():
            try:
                res = gpx_merge.merge_gpx_files(files, output, fmt, log=self.log, excluded_types=excluded,
                                                skip_without_final=skip_no_final,
                                                pick_from_notes=pick_from_notes, note_mark=note_mark,
                                                listings=listings, confirm_listings=confirm_listings)
                self.root.after(0, lambda: self._gpx_merge_done(res, None))
            except gpx_merge.MergeCancelled:
                self.root.after(0, lambda: self._gpx_merge_done(None, tr("The merge was cancelled, nothing was written.")))
            except Exception as exc:
                self.root.after(0, lambda e=str(exc): self._gpx_merge_done(None, e))

        threading.Thread(target=worker, daemon=True).start()

    def _gpx_merge_done(self, res, error: Optional[str]):
        self._gpx_merging = False
        self.btn_gpx_merge.configure(state="normal")
        if error or res is None:
            self.lbl_gpx_result.configure(text=error or "", text_color=theme.ACCENT_RED)
            self.log(f"GPX merge: {error}", "warning")
            return
        text = tr("Saved {count} caches from {files} file(s) to {path}.", count=res.waypoints_written, files=res.files,
                  path=res.output_path)
        if res.duplicates:
            text += " " + tr("{count} duplicate(s) merged.", count=res.duplicates)
        if res.filtered_out:
            text += " " + tr("{count} omitted by the cache type filter.", count=res.filtered_out)
        if res.from_note:
            text += " " + tr("Final taken from the note: {count}.", count=len(res.from_note))
        if res.no_final:
            text += " " + tr("{count} without a final left out.", count=len(res.no_final))
        if res.skipped_files:
            text += " " + tr("{count} file(s) could not be read.", count=len(res.skipped_files))
        self.lbl_gpx_result.configure(text=text, text_color=theme.ACCENT_GREEN)
        self.log(f"GPX merge: {text}", "success")
        notes = [tr(text, **values) for text, values in res.warning_data]
        if res.no_final_in_note:
            notes.insert(0, tr("{n} of the caches left out have some coordinates in the text of their note - maybe the final. "
                               "Their codes are in the console.", n=len(res.no_final_in_note)))
        if notes:
            messagebox.showinfo(tr("Merge GPX"), tr("Saved. Good to know:") + "\n\n" + "\n".join(f"• {n}" for n in notes),
                                parent=self.root)

    def _resolve_copy_list(self, name: str) -> Optional[Tuple[str, str]]:
        """(reference code, name) of the bookmark list to copy to; offers to create it when it does not exist yet.
        None = do not start (not found and not created)."""
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            found = self.client.find_list_by_name(name)
            if found:
                return found["referenceCode"], found["name"]
        finally:
            self.root.config(cursor="")
        if not messagebox.askyesno(
                tr("Copy to a list"),
                tr("You have no bookmark list named '{name}'. Create it now?", name=name), parent=self.root):
            return None
        ok, msg, ref = self.client.create_list(name)
        self.log(msg, "success" if ok else "error")
        if not ok or not ref:
            messagebox.showerror(tr("Copy to a list"), msg, parent=self.root)
            return None
        return ref, name

    def _refresh_ignore_copy_widgets(self):
        """The list button (named after the chosen list) is shown only while the copy option is ticked."""
        if self.var_ignore_copy.get() and self.config.ignore_copy_list_name:
            self.btn_ignore_copy_list.configure(text=self.config.ignore_copy_list_name)
            if not self.btn_ignore_copy_list.winfo_manager():
                self.btn_ignore_copy_list.pack(side="left", padx=(0, 6))
        else:
            self.btn_ignore_copy_list.pack_forget()

    def _on_ignore_empty_source_changed(self):
        self.config.ignore_empty_source = bool(self.var_empty_source_list.get())
        self.config_mgr.save()

    def _window_alive(self) -> bool:
        try:
            return bool(self.root.winfo_exists())
        except Exception:
            return False

    def _on_ignore_copy_toggled(self):
        if self.var_ignore_copy.get() and not self.config.ignore_copy_list_name and not self._ask_ignore_copy_list():
            if not self._window_alive():          # the window was closed while the question was open
                return
            self.var_ignore_copy.set(False)
        self.config.ignore_copy_enabled = bool(self.var_ignore_copy.get())
        self.config_mgr.save()
        self._refresh_ignore_copy_widgets()

    def _ask_ignore_copy_list(self) -> bool:
        """Choose one of your bookmark lists (drop-down) or create a new one; the name is remembered.
        False when the question was cancelled."""
        lists: List[Dict[str, Any]] = []
        if self.client is not None:
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            try:
                lists = self.client.get_user_lists()
            except Exception:
                lists = []
            finally:
                self.root.config(cursor="")
        dialog = ListPickerDialog(
            self.root, lists, current=self.config.ignore_copy_list_name,
            prompt=tr("Bookmark list to copy the caches to before they leave the source list:"))
        picked = dialog.ask()
        if not picked or not self._window_alive():
            return False
        kind, name = picked
        if kind == "new":
            ok, msg, _ref = self.client.create_list(name) if self.client is not None else (False, "Not logged in.", None)
            self.log(msg, "success" if ok else "error")
            if not ok:
                messagebox.showerror(tr("Copy to a list"), msg, parent=self.root)
                return False
        self.config.ignore_copy_list_name = name
        self.config_mgr.save()
        self._refresh_ignore_copy_widgets()
        return True

    # --------------------------------------------------------------------------
    # Tab 5: Config & Accounts (Visual Settings Editor)
    # --------------------------------------------------------------------------

    def _build_tab_settings(self):
        top = ctk.CTkFrame(self.tab_settings, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(8, 0))
        ctk.CTkButton(top, text=tr("← Back"), width=90, height=30, fg_color=theme.CARD_BORDER,
                      text_color=theme.TEXT_PRIMARY, command=lambda: self._show_settings(False)).pack(side="left")
        ctk.CTkLabel(top, text=self.TAB_SETTINGS, font=ctk.CTkFont(size=16, weight="bold")).pack(side="left", padx=14)
        scroll = ctk.CTkScrollableFrame(self.tab_settings)
        scroll.pack(fill="both", expand=True, padx=6, pady=6)

        # Configure 1 unit = 1 pixel for smooth trackpad scrolling
        scroll._parent_canvas.configure(yscrollincrement=1)
        # Suppress CustomTkinter's default scroll handler to avoid conflicts
        scroll._check_if_valid_scroll = lambda w: False

        def _can_scroll_settings(event):
            try:
                if self.root.grab_current() is not None:
                    return False
                if not getattr(self, "_settings_visible", False):
                    return False
                w = getattr(event, "widget", None)
                if w is not None and hasattr(self, "txt_console"):
                    console_box = getattr(self.txt_console, "_textbox", self.txt_console)
                    if str(w).startswith(str(console_box)):
                        return False
                return True
            except Exception:
                return False

        def _on_touchpad_scroll(event):
            if not _can_scroll_settings(event):
                return
            raw_delta = getattr(event, "delta", 0)
            if not raw_delta:
                return
            try:
                raw = int(raw_delta) & 0xFFFFFFFF
                delta_y = raw & 0xFFFF
                if delta_y >= 0x8000:
                    delta_y -= 0x10000
                if delta_y != 0:
                    scroll._parent_canvas.yview_scroll(-delta_y, "units")
            except Exception:
                pass

        def _on_mouse_wheel(event):
            if not _can_scroll_settings(event):
                return
            raw_delta = getattr(event, "delta", 0)
            if not raw_delta:
                return
            try:
                val = int(raw_delta)
                # If delta is packed 32-bit (Tk 9 trackpad routed to mousewheel)
                if abs(val) > 1000:
                    raw = val & 0xFFFFFFFF
                    delta_y = raw & 0xFFFF
                    if delta_y >= 0x8000:
                        delta_y -= 0x10000
                    if delta_y != 0:
                        scroll._parent_canvas.yview_scroll(-delta_y, "units")
                    return

                # Physical mouse wheel: normalize 120-based or 1-based deltas
                if abs(val) >= 60:
                    notches = val / 120.0
                else:
                    notches = float(val)

                # Clamp max notches per single event to prevent sudden huge jumps
                notches = max(-5.0, min(5.0, notches))
                scroll_pixels = -int(round(notches * 40))

                if scroll_pixels != 0:
                    scroll._parent_canvas.yview_scroll(scroll_pixels, "units")
            except Exception:
                pass

        def _on_btn4(event):
            if _can_scroll_settings(event):
                try:
                    scroll._parent_canvas.yview_scroll(-30, "units")
                except Exception:
                    pass

        def _on_btn5(event):
            if _can_scroll_settings(event):
                try:
                    scroll._parent_canvas.yview_scroll(30, "units")
                except Exception:
                    pass

        try:
            self.root.bind_all("<TouchpadScroll>", _on_touchpad_scroll, add=True)
        except Exception:
            pass
        self.root.bind_all("<MouseWheel>", _on_mouse_wheel, add=True)
        self.root.bind_all("<Button-4>", _on_btn4, add=True)
        self.root.bind_all("<Button-5>", _on_btn5, add=True)

        # 00. Appearance & language (first thing in Settings)
        self._build_appearance_section(scroll)
        self._build_features_section(scroll)

        # 0. Application Updates Section
        self.updates_sec = ctk.CTkFrame(scroll)
        self.updates_sec.pack(fill="x", pady=6, padx=6)

        hdr_frame = ctk.CTkFrame(self.updates_sec, fg_color="transparent")
        hdr_frame.pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            hdr_frame,
            text=tr("Application updates"),
            font=ctk.CTkFont(weight="bold", size=14)
        ).pack(side="left")
        help_button(hdr_frame, "updates").pack(side="left", padx=(8, 0))

        self.lbl_current_version_badge = ctk.CTkLabel(
            hdr_frame,
            text=tr("Current version: v{APP_VERSION}", APP_VERSION=APP_VERSION),
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#ece1d0", "#1e293b"),
            text_color=("#635543", "#94a3b8"),
            corner_radius=4,
            padx=8,
            pady=2
        )
        self.lbl_current_version_badge.pack(side="right")

        updates_content = ctk.CTkFrame(self.updates_sec, fg_color="transparent")
        updates_content.pack(fill="x", padx=12, pady=(4, 12))

        # One box: ticked = a newer version is installed automatically at startup (before the window opens)
        self.chk_auto_update = ctk.CTkCheckBox(
            updates_content, text=tr("Update automatically"), font=ctk.CTkFont(size=13),
            variable=self.var_auto_update, command=self._on_update_mode_changed)
        self.chk_auto_update.pack(anchor="w", padx=4, pady=(2, 6))

        # Action row: Manual check button + status
        check_row = ctk.CTkFrame(updates_content, fg_color="transparent")
        check_row.pack(fill="x", padx=4, pady=4)

        self.btn_check_updates = ctk.CTkButton(
            check_row,
            text=tr("Check for updates now"),
            width=190,
            height=32,
            command=self._on_check_updates_clicked
        )
        self.btn_check_updates.pack(side="left", padx=(0, 10))

        self.lbl_update_status = ctk.CTkLabel(
            check_row,
            text=tr("Status: Not checked yet"),
            font=ctk.CTkFont(size=12),
            text_color=theme.TEXT_MUTED
        )
        self.lbl_update_status.pack(side="left", fill="x", expand=True, anchor="w")

        # Dynamic Card for Available Update (hidden initially)
        self.frame_update_available = ctk.CTkFrame(
            updates_content,
            fg_color=("#e3ecea", "#132338"),
            border_width=1,
            border_color=("#2f5d62", "#0284c7"),
            corner_radius=6
        )

        up_card_pad = ctk.CTkFrame(self.frame_update_available, fg_color="transparent")
        up_card_pad.pack(fill="x", padx=14, pady=12)

        self.lbl_update_title = ctk.CTkLabel(
            up_card_pad,
            text=tr("New version available!"),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#23474b", "#38bdf8"),
            anchor="w"
        )
        self.lbl_update_title.pack(anchor="w", pady=(0, 4))

        self.lbl_update_details = ctk.CTkLabel(
            up_card_pad,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("#23474b", "#bae6fd"),
            anchor="w",
            justify="left"
        )
        self.lbl_update_details.pack(anchor="w", pady=(0, 8))

        # Action buttons inside update card
        btn_action_row = ctk.CTkFrame(up_card_pad, fg_color="transparent")
        btn_action_row.pack(fill="x", pady=(2, 6))

        self.btn_install_update = ctk.CTkButton(
            btn_action_row,
            text=tr("Download and install update"),
            font=ctk.CTkFont(weight="bold"),
            height=34,
            fg_color=theme.ACCENT_GREEN,
            hover_color=theme.ACCENT_GREEN_HOVER,
            command=self._on_install_update_clicked
        )
        self.btn_install_update.pack(side="left", padx=(0, 8))

        self.btn_view_release_web = ctk.CTkButton(
            btn_action_row,
            text=tr("Release notes on GitHub"),
            height=34,
            fg_color=("#75664f", "#475569"),
            hover_color=("#5e523f", "#334155"),
            command=self._open_release_notes_url
        )
        self.btn_view_release_web.pack(side="left", padx=(0, 8))

        self.btn_restart_app = ctk.CTkButton(
            btn_action_row,
            text=tr("Restart application now"),
            font=ctk.CTkFont(weight="bold"),
            height=34,
            fg_color=("#2f5d62", "#0284c7"),
            hover_color=("#23474b", "#0369a1"),
            command=self._on_restart_app_clicked
        )
        # Not packed yet, packed when install finishes

        # Download Progress Bar & Status (hidden until download starts)
        self.frame_update_progress = ctk.CTkFrame(up_card_pad, fg_color="transparent")

        self.lbl_update_progress = ctk.CTkLabel(
            self.frame_update_progress,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("#2d241a", "#e2e8f0"),
            anchor="w"
        )
        self.lbl_update_progress.pack(anchor="w", pady=(2, 4))

        self.progress_bar_update = ctk.CTkProgressBar(self.frame_update_progress, height=10)
        self.progress_bar_update.set(0)
        self.progress_bar_update.pack(fill="x", pady=2)

        # 1. Accounts Section
        acc_sec = ctk.CTkFrame(scroll)
        acc_sec.pack(fill="x", pady=6, padx=6)
        section_header(acc_sec, tr("Geocaching accounts"), "accounts")

        # Accounts Listbox/View
        self.acc_display_frame = ctk.CTkFrame(acc_sec, fg_color="transparent")
        self.acc_display_frame.pack(fill="x", padx=12, pady=4)
        self._refresh_accounts_view()

        # Add Account Controls
        add_frame = ctk.CTkFrame(acc_sec, fg_color="transparent")
        add_frame.pack(fill="x", padx=12, pady=(8, 12))

        self.new_acc_user = ctk.CTkEntry(add_frame, placeholder_text=tr("Username"), width=160)
        self.new_acc_user.pack(side="left", padx=4)

        self.new_acc_pwd = ctk.CTkEntry(add_frame, placeholder_text=tr("Password (optional)"), show="*", width=160)
        self.new_acc_pwd.pack(side="left", padx=4)

        ctk.CTkButton(add_frame, text=tr("+ Add account"), width=110, command=self._on_add_account).pack(side="left", padx=4)

        # 2. Log Templates Section
        tmpl_sec = ctk.CTkFrame(scroll)
        tmpl_sec.pack(fill="x", pady=6, padx=6)
        section_header(tmpl_sec, tr("Log templates"), "log_templates")

        self.tmpl_display_frame = ctk.CTkFrame(tmpl_sec, fg_color="transparent")
        self.tmpl_display_frame.pack(fill="x", padx=12, pady=4)
        self._refresh_templates_view()

        add_tmpl_frame = ctk.CTkFrame(tmpl_sec, fg_color="transparent")
        add_tmpl_frame.pack(fill="x", padx=12, pady=(8, 12))

        self.new_tmpl_entry = ctk.CTkEntry(add_tmpl_frame, placeholder_text=tr("New log template text..."), width=360)
        self.new_tmpl_entry.pack(side="left", padx=4)

        ctk.CTkButton(add_tmpl_frame, text=tr("+ Add log template"), width=140, command=self._on_add_template).pack(side="left", padx=4)

        # 3. Answer Templates Section
        ans_tmpl_sec = ctk.CTkFrame(scroll)
        ans_tmpl_sec.pack(fill="x", pady=6, padx=6)
        section_header(ans_tmpl_sec, tr("Answer templates (EarthCache / Virtual)"), "answer_templates", pady=(10, 2))
        lbl_ans_desc = ctk.CTkLabel(
            ans_tmpl_sec,
            text=tr("Templates for sending answers to cache owners. Use [...] where answers will be inserted, and {username} for your username."),
            font=ctk.CTkFont(size=12),
            text_color=theme.TEXT_MUTED, justify="left", anchor="w"
        )
        lbl_ans_desc.pack(anchor="w", padx=12, pady=(0, 4))
        self._fit_wrap(lbl_ans_desc)

        self.ans_tmpl_display_frame = ctk.CTkFrame(ans_tmpl_sec, fg_color="transparent")
        self.ans_tmpl_display_frame.pack(fill="x", padx=12, pady=4)
        self._refresh_answer_templates_view()

        add_ans_tmpl_frame = ctk.CTkFrame(ans_tmpl_sec, fg_color="transparent")
        add_ans_tmpl_frame.pack(fill="x", padx=12, pady=(8, 12))

        ctk.CTkButton(add_ans_tmpl_frame, text=tr("+ Add answer template"), width=170, command=self._on_add_answer_template).pack(side="left", padx=4)

        # 4. AI Assistant Settings Section
        ai_sec = ctk.CTkFrame(scroll)
        ai_sec.pack(fill="x", pady=6, padx=6)
        section_header(ai_sec, tr("AI Assistant (EarthCache / Virtual Answers)"), "ai", pady=(10, 2))
        self.lbl_ai_off = ctk.CTkLabel(ai_sec, text=tr("AI functions are switched off (see Features above)."),
                                       text_color=theme.TEXT_MUTED, font=ctk.CTkFont(size=12))
        self.ai_body = ctk.CTkFrame(ai_sec, fg_color="transparent")
        if self.config.ai_features:
            self.ai_body.pack(fill="x")
        else:
            self.lbl_ai_off.pack(anchor="w", padx=14, pady=(2, 10))

        lbl_ai_intro = ctk.CTkLabel(
            self.ai_body,
            text=tr("Save several AI assistants and choose the default one. Works with Google Gemini and any OpenAI-compatible "
                 "service (OpenAI, Groq, OpenRouter, MetaCentrum, xAI Grok ...). Drag to reorder."),
            font=ctk.CTkFont(size=12),
            text_color=theme.TEXT_MUTED, wraplength=760, justify="left", anchor="w"
        )
        lbl_ai_intro.pack(anchor="w", padx=12, pady=(0, 6))
        self._fit_wrap(lbl_ai_intro)

        # Saved assistants: Set default picks the one used for AI answers, Edit opens a pop-up, drag the handle to reorder
        self.ai_profiles_frame = ctk.CTkFrame(self.ai_body, fg_color="transparent")
        self.ai_profiles_frame.pack(fill="x", padx=12, pady=(0, 2))
        ai_add_row = ctk.CTkFrame(self.ai_body, fg_color="transparent")
        ai_add_row.pack(fill="x", padx=12, pady=(2, 4))
        ctk.CTkButton(ai_add_row, text=tr("+ Add assistant"), width=140, command=self._add_ai_profile).pack(side="left", padx=4)
        self.lbl_ai_hint = ctk.CTkLabel(
            self.ai_body, text="", font=ctk.CTkFont(size=12), text_color=theme.ACCENT_YELLOW, wraplength=760, justify="left")
        self._fit_wrap(self.lbl_ai_hint)
        self.ai_hint_anchor = ctk.CTkFrame(self.ai_body, fg_color="transparent", height=1)
        self.ai_hint_anchor.pack(fill="x")

        ai_grid = ctk.CTkFrame(self.ai_body, fg_color="transparent")
        ai_grid.pack(fill="x", padx=12, pady=4)

        # Default Answer Source
        ctk.CTkLabel(ai_grid, text=tr("Default source:"), font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, padx=6, pady=4, sticky="w")
        self.ai_default_source_combo = ctk.CTkComboBox(ai_grid, values=[tr("Note"), tr("AI"), tr("Blank")], width=160,
                                                       command=self._on_default_source_changed)
        source_val = (self.config.default_answer_source or "note").capitalize()
        if source_val not in ["Note", "AI", "Blank"]:
            source_val = "Note"
        self.ai_default_source_combo.set(tr(source_val))
        self.ai_default_source_combo.grid(row=0, column=1, padx=6, pady=4, sticky="w")

        # System Prompts management
        ctk.CTkLabel(self.ai_body, text=tr("AI System Prompts (Multilingual / Custom):"), font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=12, pady=(12, 4))
        ctk.CTkLabel(
            self.ai_body,
            text=tr("Manage system prompts for different languages. You can assign a specific prompt to each Answer Template."),
            font=ctk.CTkFont(size=12),
            text_color=theme.TEXT_MUTED
        ).pack(anchor="w", padx=12, pady=(0, 6))

        self.sys_prompt_display_frame = ctk.CTkFrame(self.ai_body, fg_color="transparent")
        self.sys_prompt_display_frame.pack(fill="x", padx=12, pady=4)
        self._refresh_sys_prompts_view()

        add_sys_prompt_frame = ctk.CTkFrame(self.ai_body, fg_color="transparent")
        add_sys_prompt_frame.pack(fill="x", padx=12, pady=(4, 10))

        ctk.CTkButton(add_sys_prompt_frame, text=tr("+ Add system prompt"), width=160, command=self._on_add_system_prompt).pack(side="left", padx=4)
        ctk.CTkButton(add_sys_prompt_frame, text=tr("↺ Reset default prompts"), width=160, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, hover_color=theme.CARD_BG, command=self._on_reset_system_prompts).pack(side="left", padx=4)

        # 5. Geodeep Notes Section
        geodeep_sec = ctk.CTkFrame(scroll)
        geodeep_sec.pack(fill="x", pady=6, padx=6)
        section_header(geodeep_sec, tr("Geodeep notes"), "geodeep")

        ctk.CTkLabel(
            geodeep_sec,
            text=tr("Select which fields from Geodeep notes to include in personal notes uploaded to the web.\n"
                 "Leaving all options unchecked copies notes as-is without any modifications."),
            font=ctk.CTkFont(size=11),
            text_color=theme.TEXT_MUTED,
            justify="left"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        gd_content = ctk.CTkFrame(geodeep_sec, fg_color="transparent")
        gd_content.pack(fill="x", padx=12, pady=(4, 12))

        self.var_geodeep_date = ctk.BooleanVar(value=self.config.geodeep_notes.include_date)
        self.chk_geodeep_date = ctk.CTkCheckBox(
            gd_content,
            text=tr("Date added"),
            font=ctk.CTkFont(size=13),
            variable=self.var_geodeep_date,
            command=self._on_toggle_geodeep_notes
        )
        self.chk_geodeep_date.pack(anchor="w", padx=4, pady=3)

        self.var_geodeep_drive_in = ctk.BooleanVar(value=self.config.geodeep_notes.include_drive_in)
        self.chk_geodeep_drive_in = ctk.CTkCheckBox(
            gd_content,
            text=tr("Drive in"),
            font=ctk.CTkFont(size=13),
            variable=self.var_geodeep_drive_in,
            command=self._on_toggle_geodeep_notes
        )
        self.chk_geodeep_drive_in.pack(anchor="w", padx=4, pady=3)

        self.var_geodeep_verified = ctk.BooleanVar(value=self.config.geodeep_notes.include_verified)
        self.chk_geodeep_verified = ctk.CTkCheckBox(
            gd_content,
            text=tr("Verified"),
            font=ctk.CTkFont(size=13),
            variable=self.var_geodeep_verified,
            command=self._on_toggle_geodeep_notes
        )
        self.chk_geodeep_verified.pack(anchor="w", padx=4, pady=3)

        self.var_geodeep_notes = ctk.BooleanVar(value=self.config.geodeep_notes.include_notes)
        self.chk_geodeep_notes = ctk.CTkCheckBox(
            gd_content,
            text=tr("Notes"),
            font=ctk.CTkFont(size=13),
            variable=self.var_geodeep_notes,
            command=self._on_toggle_geodeep_notes
        )
        self.chk_geodeep_notes.pack(anchor="w", padx=4, pady=3)

        # 6. Safety & Delays Section (last in the list)
        safety_sec = ctk.CTkFrame(scroll)
        safety_sec.pack(fill="x", pady=6, padx=6)
        section_header(safety_sec, tr("Safety & anti-detection pacing"), "safety")

        lbl_safety_tip = ctk.CTkLabel(
            safety_sec,
            text=tr("Tip: If you are not sure what you are doing, do not modify these values. The default timings are carefully tuned to prevent rate limits and bot challenges."),
            font=ctk.CTkFont(size=11),
            text_color=theme.TEXT_MUTED, justify="left", anchor="w"
        )
        lbl_safety_tip.pack(anchor="w", padx=12, pady=(0, 6))
        self._fit_wrap(lbl_safety_tip)

        s_grid = ctk.CTkFrame(safety_sec, fg_color="transparent")
        s_grid.pack(anchor="w", padx=12, pady=6)

        ctk.CTkLabel(s_grid, text=tr("Min delay (sec):")).grid(row=0, column=0, padx=6, pady=4, sticky="w")
        self.entry_min_delay = ctk.CTkEntry(s_grid, width=80)
        self.entry_min_delay.insert(0, str(self.config.safety.min_delay_seconds))
        self.entry_min_delay.grid(row=0, column=1, padx=6, pady=4)

        ctk.CTkLabel(s_grid, text=tr("Max delay (sec):")).grid(row=0, column=2, padx=12, pady=4, sticky="w")
        self.entry_max_delay = ctk.CTkEntry(s_grid, width=80)
        self.entry_max_delay.insert(0, str(self.config.safety.max_delay_seconds))
        self.entry_max_delay.grid(row=0, column=3, padx=6, pady=4)

        ctk.CTkLabel(s_grid, text=tr("Breather interval (every N caches):")).grid(row=1, column=0, padx=6, pady=4, sticky="w")
        self.entry_breather_interval = ctk.CTkEntry(s_grid, width=80)
        self.entry_breather_interval.insert(0, str(self.config.safety.breather_interval))
        self.entry_breather_interval.grid(row=1, column=1, padx=6, pady=4)

        ctk.CTkLabel(s_grid, text=tr("Breather duration (sec):")).grid(row=1, column=2, padx=12, pady=4, sticky="w")
        self.entry_breather_dur = ctk.CTkEntry(s_grid, width=80)
        self.entry_breather_dur.insert(0, str(self.config.safety.breather_duration_seconds))
        self.entry_breather_dur.grid(row=1, column=3, padx=6, pady=4)
        for entry in self._safety_entries():
            entry.bind("<FocusOut>", self._apply_safety)
            entry.bind("<Return>", self._apply_safety)

        ctk.CTkButton(
            safety_sec,
            text=tr("Set defaults"),
            width=110,
            height=28,
            fg_color=theme.ACCENT_BLUE,
            command=self._on_set_safety_defaults
        ).pack(anchor="w", padx=18, pady=(4, 12))

        # 7. Where the settings live (last in the list)
        file_sec = ctk.CTkFrame(scroll)
        file_sec.pack(fill="x", pady=6, padx=6)
        section_header(file_sec, tr("Configuration file"), None)
        lbl_cfg_path = ctk.CTkLabel(
            file_sec, text=self.config_mgr.config_file, font=ctk.CTkFont(size=11),
            text_color=theme.TEXT_MUTED, justify="left", anchor="w",
        )
        lbl_cfg_path.pack(anchor="w", padx=12, pady=(0, 6))
        self._fit_wrap(lbl_cfg_path)
        self.btn_copy_cfg_path = ctk.CTkButton(
            file_sec, text=tr("Copy config file path"), width=160, height=28,
            fg_color=theme.ACCENT_BLUE, command=self._copy_config_path,
        )
        self.btn_copy_cfg_path.pack(anchor="w", padx=18, pady=(0, 6))
        self.btn_diagnostics = ctk.CTkButton(
            file_sec, text=tr("Copy diagnostics"), width=160, height=28,
            fg_color=theme.ACCENT_BLUE, command=self._copy_diagnostics,
        )
        self.btn_diagnostics.pack(anchor="w", padx=18, pady=(0, 12))

        self._refresh_ai_profiles_view()
        self._update_ai_hint()

    def _copy_config_path(self):
        """Put the full path of config.json on the clipboard (it may be next to the exe or in AppData)."""
        path = self.config_mgr.config_file
        self.root.clipboard_clear()
        self.root.clipboard_append(path)
        self.root.update_idletasks()      # macOS/Windows keep the text after the app is closed only if flushed
        self.btn_copy_cfg_path.configure(text=tr("Copied ✓"))
        self.root.after(1500, lambda: self.btn_copy_cfg_path.winfo_exists()
                        and self.btn_copy_cfg_path.configure(text=tr("Copy config file path")))

    def _copy_diagnostics(self):
        """Support report (versions, paths, settings without secrets, last log lines) on the clipboard and in
        diagnostics.txt - paste it into a bug report."""
        try:
            text = diagnostics.collect(online=False, gui_check=False)
        except Exception as exc:                       # the report itself must never crash the app
            text = f"Diagnostics failed: {type(exc).__name__}: {exc}"
        path = diagnostics.save_report(text)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        self.btn_diagnostics.configure(text=tr("Copied ✓"))
        self.root.after(1500, lambda: self.btn_diagnostics.winfo_exists()
                        and self.btn_diagnostics.configure(text=tr("Copy diagnostics")))
        self.log(f"Diagnostics copied to the clipboard" + (f" and saved to {path}." if path else "."), "info")

    # ------------------------------------------------------------------ appearance & language
    _THEME_CHOICES = (("dark", "Dark"), ("light", "Light"), ("system", "System"))

    def _build_appearance_section(self, parent):
        sec = ctk.CTkFrame(parent)
        sec.pack(fill="x", pady=6, padx=6)
        section_header(sec, tr("Appearance & language"), "appearance")

        grid = ctk.CTkFrame(sec, fg_color="transparent")
        grid.pack(anchor="w", padx=12, pady=(0, 4))

        ctk.CTkLabel(grid, text=tr("Language:"), font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self._lang_names = dict(i18n.LANGUAGES)                       # code -> native name (never translated)
        self.combo_language = ctk.CTkComboBox(
            grid, values=list(self._lang_names.values()), width=180, state="readonly",
            command=self._on_appearance_changed)
        self.combo_language.set(self._lang_names.get(self.language, "English"))
        self.combo_language.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        ctk.CTkLabel(grid, text=tr("Theme:"), font=ctk.CTkFont(weight="bold")).grid(row=1, column=0, padx=6, pady=6, sticky="w")
        self.seg_theme = ctk.CTkSegmentedButton(
            grid, values=[tr(label) for _code, label in self._THEME_CHOICES], command=self._on_appearance_changed)
        current_theme = self.config.gui.theme if self.config.gui.theme in dict(self._THEME_CHOICES) else "dark"
        self.seg_theme.set(tr(dict(self._THEME_CHOICES)[current_theme]))
        self.seg_theme.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        ctk.CTkLabel(grid, text=tr("Interface size:"), font=ctk.CTkFont(weight="bold")).grid(row=2, column=0, padx=6, pady=6, sticky="w")
        self.combo_scale = ctk.CTkComboBox(grid, values=[self._scale_label(v) for v in UI_SCALES], width=110, state="readonly",
                                           command=self._on_appearance_changed)
        self.combo_scale.set(self._scale_label(self._applied_scale))
        self.combo_scale.grid(row=2, column=1, padx=6, pady=6, sticky="w")

        # shown only after something was changed
        self.restart_row = ctk.CTkFrame(sec, fg_color="transparent")
        ctk.CTkLabel(self.restart_row, text=tr("The change is applied after restarting the app."),
                     text_color=theme.ACCENT_YELLOW, font=ctk.CTkFont(size=12)).pack(side="left", padx=(6, 10))
        ctk.CTkButton(self.restart_row, text=tr("Restart now"), width=110, height=28, fg_color=theme.ACCENT_BLUE,
                      command=self._restart_now).pack(side="left")
        ctk.CTkFrame(sec, height=6, fg_color="transparent").pack()

    def _build_features_section(self, parent):
        """Switches that hide parts of the app nobody needs every day."""
        sec = ctk.CTkFrame(parent)
        sec.pack(fill="x", pady=6, padx=6)
        section_header(sec, tr("Features"), "features")
        self.var_ai_enabled = ctk.BooleanVar(value=self.config.ai_features)
        ctk.CTkCheckBox(sec, text=tr("Enable AI (answer drafting with an AI assistant)"), variable=self.var_ai_enabled,
                        command=self._on_toggle_ai_features).pack(anchor="w", padx=14, pady=(2, 6))
        self.var_show_archived_option = ctk.BooleanVar(value=self.config.show_archived_option)
        ctk.CTkCheckBox(sec, text=tr("Offer the choice to upload coordinates of archived caches too"),
                        variable=self.var_show_archived_option,
                        command=self._on_show_archived_option_changed).pack(anchor="w", padx=14, pady=6)
        self.var_console_auto_hide = ctk.BooleanVar(value=self.config.gui.console_auto_hide_in_settings)
        ctk.CTkCheckBox(sec, text=tr("Hide the console automatically while the settings are open"),
                        variable=self.var_console_auto_hide,
                        command=self._on_console_auto_hide_changed).pack(anchor="w", padx=14, pady=(6, 12))

    def _on_show_archived_option_changed(self):
        self.config.show_archived_option = bool(self.var_show_archived_option.get())
        self.config_mgr.save()
        self._apply_archived_option_visibility()
        self._apply_coords_filters()

    def _apply_archived_option_visibility(self):
        """The "Omit archived" row of the coordinate upload exists only when the user asked for the choice."""
        if self.config.show_archived_option:
            self.lbl_coords_status.grid()
            self.chk_coords_skip_archived.grid()
            self.var_coords_skip_archived.set(self.config.coords_skip_archived)
        else:
            self.lbl_coords_status.grid_remove()
            self.chk_coords_skip_archived.grid_remove()

    def _on_console_auto_hide_changed(self):
        self.config.gui.console_auto_hide_in_settings = bool(self.var_console_auto_hide.get())
        self.config_mgr.save()
        if self._settings_visible:
            self._apply_console_for_settings(True)

    @staticmethod
    def _scale_label(value: float) -> str:
        return f"{round(value * 100)} %"

    def _on_appearance_changed(self, _choice=None):
        lang_code = next((c for c, n in self._lang_names.items() if n == self.combo_language.get()), self.language)
        picked = src(self.seg_theme.get())
        theme_code = next((c for c, label in self._THEME_CHOICES if label == picked), "dark")
        scale = clamp_ui_scale(self.combo_scale.get())
        self.config.gui.language = lang_code
        self.config.gui.theme = theme_code
        self.config.gui.ui_scale = scale
        self.config_mgr.save()
        changed = lang_code != self.language or theme_code != self._applied_theme or scale != self._applied_scale
        if changed:
            self.restart_row.pack(anchor="w", padx=12, pady=(0, 4), before=self.restart_row.master.winfo_children()[-1])
        else:
            self.restart_row.pack_forget()

    def _restart_now(self):
        if self.is_running and not messagebox.askyesno(
                tr("Restart"), tr("An operation is currently running. Stop it and restart?"), parent=self.root):
            return
        try:
            self.safety.cancel()
        except Exception:
            pass
        updater.restart_application()

    def _refresh_accounts_view(self):
        for widget in self.acc_display_frame.winfo_children():
            widget.destroy()

        self._acc_drag.reset()

        if not self.config.accounts:
            ctk.CTkLabel(self.acc_display_frame, text=tr("No accounts registered. Add one below."), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=4)
            return

        total = len(self.config.accounts)
        for idx, acc in enumerate(self.config.accounts):
            row = ctk.CTkFrame(self.acc_display_frame, fg_color=theme.CARD_BG, corner_radius=6, border_width=1, border_color=theme.CARD_BORDER)
            row.pack(fill="x", pady=2)

            # Drag handle
            drag_handle = ctk.CTkLabel(row, text=" ☰ ", font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT_MUTED, cursor="fleur")
            drag_handle.pack(side="left", padx=(8, 4))

            def_tag = " " + tr("(DEFAULT)") if acc.is_default else ""
            pwd_tag = "" if acc.password else " " + tr("[Copy only / no pwd]")
            lbl = ctk.CTkLabel(row, text=f"{acc.username}{pwd_tag}{def_tag}", font=ctk.CTkFont(weight="bold"))
            lbl.pack(side="left", padx=6, pady=6)

            self._acc_drag.add_row(row, idx, drag_handle, lbl)

            del_btn = ctk.CTkButton(
                row,
                text=tr("Delete"),
                width=65,
                height=26,
                fg_color=theme.ACCENT_RED,
                hover_color=theme.ACCENT_RED_HOVER,
                command=lambda a_id=acc.id: self._on_delete_account(a_id)
            )
            del_btn.pack(side="right", padx=4)

            edit_btn = ctk.CTkButton(
                row,
                text=tr("Edit"),
                width=55,
                height=26,
                fg_color=theme.ACCENT_BLUE,
                hover_color=theme.ACCENT_BLUE_HOVER,
                command=lambda a_id=acc.id: self._on_edit_account(a_id)
            )
            edit_btn.pack(side="right", padx=4)

            if not acc.is_default:
                set_def_btn = ctk.CTkButton(
                    row,
                    text=tr("Set default"),
                    width=85,
                    height=26,
                    command=lambda a_id=acc.id: self._on_set_default_account(a_id)
                )
                set_def_btn.pack(side="right", padx=4)

    def _move_account(self, src_idx: int, target_idx: int):
        acc = self.config.accounts.pop(src_idx)
        self.config.accounts.insert(target_idx, acc)
        self.config_mgr.renumber_accounts()
        self._refresh_accounts_view()
        self._refresh_header_combo()
        self.log(f"Moved account '{acc.username}'.", "info")

    def _center_toplevel(self, toplevel, width: int, height: int):
        self.root.update_idletasks()
        rx = self.root.winfo_x()
        ry = self.root.winfo_y()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        x = max(0, rx + (rw - width) // 2)
        y = max(0, ry + (rh - height) // 2)
        toplevel.geometry(f"{width}x{height}+{x}+{y}")

    def _on_edit_account(self, acc_id: str):
        target_acc = next((a for a in self.config.accounts if a.id == acc_id), None)
        if not target_acc:
            return

        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Edit account"))
        dialog.geometry("380x280")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        self._center_toplevel(dialog, 380, 280)

        ctk.CTkLabel(dialog, text=tr("Edit account '{username}'", username=target_acc.username), font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(16, 12))

        form = ctk.CTkFrame(dialog, fg_color="transparent")
        form.pack(fill="x", padx=24, pady=4)

        ctk.CTkLabel(form, text=tr("Username:")).grid(row=0, column=0, sticky="w", pady=6)
        entry_user = ctk.CTkEntry(form, width=200)
        entry_user.insert(0, target_acc.username)
        entry_user.grid(row=0, column=1, pady=6, padx=(8, 0))

        ctk.CTkLabel(form, text=tr("Password:")).grid(row=1, column=0, sticky="w", pady=6)
        entry_pwd = ctk.CTkEntry(form, width=200, show="*")
        if target_acc.password:
            entry_pwd.insert(0, target_acc.password)
        entry_pwd.grid(row=1, column=1, pady=6, padx=(8, 0))

        var_default = ctk.BooleanVar(value=target_acc.is_default)
        chk_def = ctk.CTkCheckBox(form, text=tr("Default account"), variable=var_default)
        chk_def.grid(row=2, column=1, sticky="w", pady=10, padx=(8, 0))

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=16)

        def save():
            new_user = entry_user.get().strip()
            if not new_user:
                messagebox.showwarning(tr("Account"), tr("Username cannot be empty."), parent=dialog)
                return
            new_pwd = entry_pwd.get().strip()
            old_user = target_acc.username
            target_acc.username = new_user
            target_acc.password = new_pwd

            if var_default.get():
                for a in self.config.accounts:
                    a.is_default = (a.id == target_acc.id)
            elif target_acc.is_default:
                if len(self.config.accounts) == 1:
                    target_acc.is_default = True

            self.config_mgr.save()
            self._refresh_accounts_view()
            self._refresh_header_combo()
            self.log(f"Account '{old_user}' updated to '{new_user}'.", "success")
            dialog.destroy()

        ctk.CTkButton(btn_box, text=tr("Save"), width=100, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=save).pack(side="left", padx=6)
        ctk.CTkButton(btn_box, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=6)

    # --------------------------------------------------------------------------
    # Bottom Panel: Progress & Real-time Console Log
    # --------------------------------------------------------------------------

    def _build_bottom_panel(self):
        # Fold / unfold arrow along the very top of the console panel (▼ = open, click to fold it away; ▲ = folded)
        self.console_toggle = ctk.CTkButton(
            self.bottom_frame, text="▼", height=18, corner_radius=6, fg_color="transparent", hover_color=theme.CARD_BORDER,
            text_color=theme.TEXT_MUTED, font=ctk.CTkFont(size=11), command=self._toggle_console)
        self.console_toggle.pack(fill="x", padx=10, pady=(2, 0))
        # The progress line and bar always stay (a running task is visible even with the log folded away); the log
        # itself (header + text box) is console_body.
        top = self.bottom_frame

        # Progress status line
        prog_info_frame = ctk.CTkFrame(top, fg_color="transparent")
        prog_info_frame.pack(fill="x", padx=10, pady=(2, 2))

        self.lbl_progress_text = ctk.CTkLabel(prog_info_frame, text=tr("Ready"), font=ctk.CTkFont(weight="bold"))
        self.lbl_progress_text.pack(side="left")

        self.lbl_eta = ctk.CTkLabel(prog_info_frame, text=tr("ETA: --:--"), text_color=theme.TEXT_MUTED)
        self.lbl_eta.pack(side="right")

        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(top, height=12)
        self.progress_bar.pack(fill="x", padx=10, pady=4)
        self.progress_bar.set(0)

        body = self.console_body = ctk.CTkFrame(self.bottom_frame, fg_color="transparent")
        body.pack(fill="both", expand=True)

        # Log Header
        log_header = ctk.CTkFrame(body, fg_color="transparent")
        log_header.pack(fill="x", padx=10, pady=(4, 0))

        ctk.CTkLabel(log_header, text=tr("Live output console:"), font=ctk.CTkFont(size=12, weight="bold")).pack(side="left")
        ctk.CTkButton(log_header, text=tr("Clear"), width=55, height=20, command=self._clear_console).pack(side="right", padx=4)
        ctk.CTkButton(log_header, text=tr("Export log"), width=75, height=20, command=self._export_console).pack(side="right", padx=4)

        # Text Console
        self.txt_console = ctk.CTkTextbox(body, height=90, font=("Courier", 12), wrap="word")
        self.txt_console.pack(fill="both", expand=True, padx=10, pady=(4, 8))

    def _toggle_console(self):
        self._set_console_collapsed(not self.console_collapsed)

    def _set_console_collapsed(self, collapsed: bool, save: bool = True):
        """Fold the console away (only the arrow stays) or unfold it; the window keeps room for what is shown."""
        self.console_collapsed = collapsed
        if collapsed:
            self.console_body.pack_forget()
            self.console_toggle.configure(text="▲")
        else:
            self.console_body.pack(fill="both", expand=True)
            self.console_toggle.configure(text="▼")
        if save and self.config.gui.console_collapsed != collapsed:
            self.config.gui.console_collapsed = collapsed
            self.config_mgr.save()
        self._apply_min_size(grow=not collapsed)

    def _window_scale(self) -> float:
        try:
            return float(self.root._get_window_scaling())
        except Exception:
            return 1.0

    # window paddings around the tabs and the console: tabs (10 + 5), console (5 + 12), unscaled
    _WINDOW_PADDING_H = 10 + 5 + 5 + 12 + 56      # + room for the banner that appears above Start (resume / answers)
    _WINDOW_PADDING_W = 14 * 2
    _CONSOLE_SQUEEZE = 40            # px the log box may shrink below its natural height (90 -> 50)
    _BANNER_ROOM = 56

    def _needed_window_size(self) -> Tuple[int, int]:
        """Smallest window (unscaled units) that shows the header, the tabs and - unless folded - the console in full."""
        self.root.update_idletasks()
        s = self._window_scale()
        console = self.bottom_frame.winfo_reqheight()
        if not self.console_collapsed:
            console -= int(self._CONSOLE_SQUEEZE * s)        # the log box may be squeezed, but not the lines below
        h = (self.header_frame.winfo_reqheight() + self.tabview.winfo_reqheight() + console) / s
        w = self.tabview.winfo_reqwidth() / s + self._WINDOW_PADDING_W
        return int(w), int(h + self._WINDOW_PADDING_H)

    def _settle_layout_after_reveal(self):
        """Measure again now that the window is laid out; on a screen too small for the tabs plus the log the log is
        folded away (not saved as the user's choice) so that nothing is cut off - the arrow unfolds it."""
        self._apply_min_size(grow=True)
        self._fold_console_on_small_screen()

    def _fold_console_on_small_screen(self) -> bool:
        if not self.console_collapsed and self._needed_window_size()[1] > self._fit_h:
            self._set_console_collapsed(True, save=False)
            return True
        return False

    def _apply_min_size(self, grow: bool = False):
        """Minimum window size for the console state (never smaller than what the tabs and the console need, but also
        never bigger than the screen); with grow, a window that is too small is enlarged at once - the console was
        just unfolded, so it must fit."""
        w, h = self._needed_window_size()
        w, h = min(w, self._fit_w), min(h, self._fit_h)
        self._min_size = (w, h)
        self.root.minsize(w, h)
        if grow:
            self._grow_to_min()
            self.root.after(60, self._grow_to_min)       # the layout settles after the console was packed

    def _grow_to_min(self):
        if not self.root.winfo_ismapped():
            return
        try:
            w, h = self._min_size
            s = self._window_scale()
            cur_w, cur_h = self.root.winfo_width() / s, self.root.winfo_height() / s
            if cur_w < w - 1 or cur_h < h - 1:
                self.root.geometry(f"{int(max(cur_w, w))}x{int(max(cur_h, h))}")
        except Exception:
            pass

    def _apply_console_for_settings(self, settings_open: bool):
        """"Hide the console while the settings are open" - folds it for the settings page and restores it afterwards."""
        if settings_open and self.config.gui.console_auto_hide_in_settings:
            if self._console_before_settings is None:
                self._console_before_settings = self.console_collapsed
            if not self.console_collapsed:
                self._set_console_collapsed(True, save=False)
        elif self._console_before_settings is not None:
            was_collapsed, self._console_before_settings = self._console_before_settings, None
            if self.console_collapsed != was_collapsed:
                self._set_console_collapsed(was_collapsed, save=False)

    # --------------------------------------------------------------------------
    # Logging & Console Helpers
    # --------------------------------------------------------------------------

    def log(self, message: str, level: str = "info"):
        """Thread-safe batched logging into console with timestamps (and into autologger.log for support)."""
        applog.write(message, level)
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}\n"
        with self._log_lock:
            self._log_buffer.append(line)
            if not self._log_flush_pending:
                self._log_flush_pending = True
                try:
                    self.root.after(35, self._flush_log_buffer)
                except Exception:
                    self._log_flush_pending = False

    def _flush_log_buffer(self):
        with self._log_lock:
            lines = self._log_buffer[:]
            self._log_buffer.clear()
            self._log_flush_pending = False
        if not lines:
            return
        chunk = "".join(lines)
        try:
            # follow the output only while the view is at the end: someone who scrolled up to read keeps the place
            at_end = self.txt_console.yview()[1] >= 0.999
            self.txt_console.insert("end", chunk)
            line_count = int(self.txt_console.index('end-1c').split('.')[0])
            if line_count > 2500:
                self.txt_console.delete("1.0", f"{line_count - 2000}.0")
            if at_end:
                self.txt_console.see("end")
        except Exception:
            pass

    def _clear_console(self):
        with self._log_lock:
            self._log_buffer.clear()
        self.txt_console.delete("1.0", "end")

    def _export_console(self):
        content = self.txt_console.get("1.0", "end").strip()
        if not content:
            messagebox.showinfo(tr("Export"), tr("Log is currently empty."), parent=self.root)
            return
        filename = f"log_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=filename)
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            messagebox.showinfo(tr("Export"), tr("Log successfully exported to:\n{path}", path=path), parent=self.root)

    # --------------------------------------------------------------------------
    # Client Session Management
    # --------------------------------------------------------------------------

    def _init_client_session(self):
        """Asynchronously initialize client and test connection."""
        def worker():
            try:
                self.client = GeocachingClient()
                # HTTP 429 -> cancellable exponential backoff (30/60/120 s), then the request is repeated
                self.client.rate_limit_handler = lambda attempt, retry_after: self.safety.rate_limit_wait(
                    attempt, retry_after, lambda m: self.log(m, "warning")
                )
                default_acc = self.config_mgr.get_default_account()
                target_user = default_acc.username if default_acc else None

                if target_user:
                    success, msg = self.client.switch_account(target_user, default_acc.password if default_acc else None)
                    if success:
                        self.root.after(0, lambda: self._update_status_badge(True, tr("● Connected as {username}", username=target_user)))
                        self.log(f"Session active for user '{target_user}'.", "success")
                    elif default_acc and default_acc.password:
                        self.root.after(0, lambda: self._update_status_badge(False, tr("● Not connected")))
                        self.log(f"Auto-login failed for '{target_user}': {msg}", "warning")
                    else:
                        self.root.after(0, lambda: self._update_status_badge(False, tr("● Not connected")))
                        self.log(f"Account '{target_user}' has no session and no password configured.", "warning")
                else:
                    if self.client.is_logged_in():
                        user = self.client.logged_in_username or "User"
                        self.root.after(0, lambda: self._update_status_badge(True, tr("● Connected as {username}", username=user)))
                        self.log(f"Session restored from saved cookies for user '{user}'.", "success")
                    else:
                        self.root.after(0, lambda: self._update_status_badge(False, tr("● No account")))
            except Exception as e:
                self.root.after(0, lambda: self._update_status_badge(False, tr("● Error")))
                self.log(f"Client init error: {e}", "error")

        threading.Thread(target=worker, daemon=True).start()

    def _update_status_badge(self, connected: Optional[bool], text: str):
        if connected is True:
            self.status_badge.configure(text=text, text_color=theme.ACCENT_GREEN)
        elif connected is False:
            self.status_badge.configure(text=text, text_color=theme.ACCENT_RED)
        else:
            self.status_badge.configure(text=text, text_color=theme.ACCENT_YELLOW)

    def _on_click_login(self):
        """Manual login / re-auth trigger."""
        current_user = self.acc_combo.get()
        acc = self.config_mgr.get_account_by_username(current_user)
        if not acc:
            messagebox.showwarning(tr("Login"), tr("Please select or add an account first."), parent=self.root)
            return
        if not acc.password:
            messagebox.showwarning(tr("Login"), tr("Account '{username}' has no password configured. Passwordless accounts can only be used as copy targets.", username=acc.username), parent=self.root)
            return

        def worker():
            self.root.after(0, lambda: self._update_status_badge(None, tr("● Authenticating...")))
            self.log(f"Logging in as {acc.username}...", "info")
            success, msg = self.client.login(acc.username, acc.password)
            if success:
                self.root.after(0, lambda: self._update_status_badge(True, tr("● Connected as {username}", username=acc.username)))
                self.log(f"Login successful: {msg}", "success")
            else:
                self.root.after(0, lambda: self._update_status_badge(False, tr("● Login failed")))
                self.log(f"Login failed: {msg}", "error")
                self.root.after(0, lambda: messagebox.showerror(tr("Login failed"), msg, parent=self.root))

        threading.Thread(target=worker, daemon=True).start()

    def _on_account_switched(self, choice: str):
        acc = self.config_mgr.get_account_by_username(choice)
        if not acc:
            return
        self.log(f"Switched account to '{acc.username}'.", "info")
        self._refresh_account_pickers(acc.username)

        def worker():
            self.root.after(0, lambda: self._update_status_badge(None, tr("● Connecting as {username}...", username=acc.username)))
            success, msg = self.client.switch_account(acc.username, acc.password)
            if success:
                self.root.after(0, lambda: self._update_status_badge(True, tr("● Connected as {username}", username=acc.username)))
                self.log(f"Connected as '{acc.username}': {msg}", "success")
            else:
                self.root.after(0, lambda: self._update_status_badge(False, tr("● Not connected")))
                self.log(f"Could not connect as '{acc.username}': {msg}", "error" if acc.password else "info")
                if acc.password:
                    self.root.after(0, lambda: messagebox.showerror(tr("Login failed"), tr("Could not authenticate as '{username}':\n\n{msg}", username=acc.username, msg=msg), parent=self.root))

        threading.Thread(target=worker, daemon=True).start()

    # --------------------------------------------------------------------------
    # Handlers: Coordinates Upload
    # --------------------------------------------------------------------------

    def _browse_coords_file(self):
        initial_dir = getattr(self.config, "last_browse_dir", "") or getattr(self.config, "folder_path", "") or os.path.expanduser("~")
        if not os.path.isdir(initial_dir):
            initial_dir = os.path.expanduser("~")

        files = filedialog.askopenfilenames(
            title=tr("Select GPX / LOC file(s)"),
            filetypes=[(tr("GPX & LOC files"), "*.gpx *.loc"), (tr("All files"), "*.*")],
            initialdir=initial_dir
        )
        if files:
            chosen_dir = os.path.dirname(files[0])
            self.config.last_browse_dir = chosen_dir
            self.config.folder_path = chosen_dir
            self.config_mgr.save()

            self.selected_coords_files = list(files)
            self.coords_path_entry.delete(0, "end")
            if len(files) == 1:
                self.coords_path_entry.insert(0, files[0])
            else:
                summary = f"[{len(files)} files selected] {', '.join(os.path.basename(f) for f in files[:2])}{'...' if len(files) > 2 else ''}"
                self.coords_path_entry.insert(0, summary)

            self._load_coords_items()

    def _load_coords_from_path(self, path: str):
        if not path:
            return
        self.selected_coords_files = [path]
        self._load_coords_items()

    def _coords_source_files(self) -> List[str]:
        """Files (or folders) named by the source box / the browse dialog."""
        files_to_load = list(getattr(self, "selected_coords_files", []))
        raw = self.coords_path_entry.get().strip()

        # If user manually typed/pasted a path into entry
        if not files_to_load or (raw and not raw.startswith("[") and (not files_to_load or raw != files_to_load[0])):
            if ";" in raw:
                files_to_load = [f.strip() for f in raw.split(";") if f.strip() and os.path.exists(f.strip())]
            elif raw and os.path.exists(raw):
                files_to_load = [raw]
        return files_to_load

    @staticmethod
    def _read_waypoints(files_to_load: List[str]):
        """Waypoints of the given GPX / LOC files and folders (one per cache) and the names of the sources read."""
        all_waypoints_map = {}
        loaded_sources = []
        for f_path in files_to_load:
            if not os.path.exists(f_path):
                continue
            loaded_sources.append(os.path.basename(f_path))
            if os.path.isfile(f_path):
                file_items = parse_file(f_path)
            elif os.path.isdir(f_path):
                file_items = parse_folder(f_path)
            else:
                continue

            for it in file_items:
                # If cache already present, prefer the one with modified coordinates hint
                if it.gccode not in all_waypoints_map or it.is_modified_hint:
                    all_waypoints_map[it.gccode] = it
        return list(all_waypoints_map.values()), loaded_sources

    def _load_coords_items(self):
        files_to_load = self._coords_source_files()
        if not files_to_load:
            self.lbl_coords_summary.configure(text=tr("No files selected or path not found."), text_color=theme.ACCENT_RED)
            return

        self._coords_parsed, loaded_sources = self._read_waypoints(files_to_load)
        self._coords_src_label = loaded_sources[0] if len(loaded_sources) == 1 else f"{len(loaded_sources)} files"
        self._apply_coords_filters(log_it=True)

    def _apply_coords_filters(self, log_it: bool = False):
        """loaded_waypoints = what was read from the files minus the cache types turned off and (when ticked) the
        archived caches; the summary line says what was left out."""
        parsed = list(getattr(self, "_coords_parsed", []) or [])
        if not parsed:
            return
        waypoints = parsed
        f_cfg = self.config.coords_filters
        by_type = 0
        if f_cfg.has_any_enabled:
            waypoints = [w for w in waypoints if not f_cfg.is_excluded(w.cache_type)]
            by_type = len(parsed) - len(waypoints)
        archived = 0
        if self.config.skip_archived:
            waypoints, archived = omit_archived(waypoints)
        self.loaded_waypoints = waypoints

        parts = []
        if by_type:
            parts.append(f"{by_type} omitted by filter")
        if archived:
            parts.append(f"{archived} archived omitted")
        several_finals = sum(1 for w in waypoints if getattr(w, "extra_finals", None))
        if several_finals:
            parts.append(f"{several_finals} with several finals: the others go into the note")
        filter_msg = f" ({', '.join(parts)})" if parts else ""

        count = len(waypoints)
        notes_count = sum(1 for w in waypoints if getattr(w, "note", ""))
        self.lbl_coords_summary.configure(
            text=tr("Loaded {count} caches ({with_coords} with coords, {notes_count} with notes){filter_msg}.", count=count, with_coords=count, notes_count=notes_count, filter_msg=filter_msg),
            text_color=theme.ACCENT_GREEN if count > 0 else theme.TEXT_MUTED
        )
        if log_it:
            self.log(f"Loaded {count} waypoints from {self._coords_src_label} ({notes_count} with notes){filter_msg}.", "info")

    def _on_coords_skip_archived_changed(self):
        self.config.coords_skip_archived = bool(self.var_coords_skip_archived.get())
        self.config_mgr.save()
        self._apply_coords_filters()

    # --------------------------------------------------------------------------
    # Unfinished runs (stopped with Stop, or interrupted): one per kind, offered on the tab of that kind
    # --------------------------------------------------------------------------

    def _resume_anchor(self, kind: str):
        """Widget the 'unfinished run' bar of a tab is packed above."""
        return {"coords": lambda: self.coords_opt_frame, "logging": lambda: self.btn_log_start.master,
                "ignore": lambda: self._ignore_import_row, "unignore": lambda: self._ignore_import_row}[kind]()

    @staticmethod
    def _run_what(kind: str) -> str:
        return {"coords": tr("coordinate upload"), "logging": tr("bulk logging"), "ignore": tr("ignore run"),
                "unignore": tr("un-ignore run")}[kind]

    def _resume_text(self, kind: str, state) -> str:
        head = tr("Unfinished {what}: {done} of {total} done.", what=self._run_what(kind),
                  done=state.done_count, total=state.total_count)
        if len(state.accounts) > 1:
            head += "  " + tr("Accounts: {names}", names=", ".join(state.accounts))
        return head

    def _check_active_checkpoint(self):
        """Show / hide the 'Unfinished ... Resume / Discard' bar of every kind of run."""
        for kind in KINDS:
            banner = getattr(self, f"frame_resume_{kind}", None)
            if banner is None:
                continue
            state = self.checkpoint_mgr.load_run(kind)
            if state and state.unfinished and not self.is_running:
                banner.set_text(self._resume_text(kind, state))
                banner.pack(fill="x", pady=6, padx=6, before=self._resume_anchor(kind))
            else:
                banner.pack_forget()

    def _resolve_unfinished(self, kind: str) -> str:
        """Before a NEW run of this kind: when an unfinished one exists, ask what to do with it.
        Returns "" (nothing unfinished), "new" (it was discarded), "resume" (it is being resumed instead) or "cancel"."""
        state = self.checkpoint_mgr.load_run(kind)
        if not (state and state.unfinished):
            return ""
        answer = messagebox.askyesnocancel(
            tr("Unfinished run"),
            tr("There is an unfinished {what}: {done} of {total} done.", what=self._run_what(kind),
               done=state.done_count, total=state.total_count)
            + "\n\n" + tr("Yes - continue it\nNo - discard it and start the new run\nCancel - do nothing"),
            parent=self.root)
        if answer is None:
            return "cancel"
        if answer:
            self._resume_run(kind)
            return "resume"
        self.checkpoint_mgr.discard_run(kind)
        self._check_active_checkpoint()
        self.log(f"Discarded the unfinished {kind} run.", "info")
        return "new"

    def _resume_run(self, kind: str):
        {"coords": self._on_resume_coords_clicked, "logging": self._on_resume_logging_clicked,
         "ignore": lambda: self._on_resume_ignore_clicked("ignore"),
         "unignore": lambda: self._on_resume_ignore_clicked("unignore")}[kind]()

    def _discard_run(self, kind: str):
        if messagebox.askyesno(tr("Discard checkpoint"), tr("Discard progress from the unfinished {what}?", what=self._run_what(kind)), parent=self.root):
            self.checkpoint_mgr.discard_run(kind)
            self._check_active_checkpoint()
            self.log(f"Discarded the unfinished {kind} run.", "info")

    def _accounts_for_resume(self, state) -> Optional[list]:
        """The extra accounts (AccountConfig) of a saved run; None - after a message - when the run cannot go on with
        the account that is active now (it belongs to another one)."""
        active = self._active_username()
        if state.accounts and state.accounts[0].lower() != active.lower():
            messagebox.showwarning(
                tr("Resume"), tr("This run belongs to the account '{account}'. Switch to that account first.", account=state.accounts[0]),
                parent=self.root)
            return None
        extras = []
        for name in state.accounts[1:]:
            acc = self.config_mgr.get_account_by_username(name)
            if acc and acc.password:
                extras.append(acc)
            else:
                self.log(f"Account '{name}' of the unfinished run is no longer available and is skipped.", "warning")
        return extras

    def _restore_saved_log(self, kind: str):
        saved = self.checkpoint_mgr.read_logs(kind, 25)
        if saved:
            self.log("--- Restoring recent log from the previous run ---", "info")
            for line in saved:
                self.txt_console.insert("end", f"{line}\n")
            self.txt_console.see("end")

    def _on_resume_coords_clicked(self):
        if not self.checkpoint_mgr.load_run("coords"):
            self.frame_resume_coords.pack_forget()
            return
        self._restore_saved_log("coords")
        self._start_coords_upload(resume=True)

    def _on_discard_coords_clicked(self):
        self._discard_run("coords")

    def _on_resume_logging_clicked(self):
        if not self.checkpoint_mgr.load_run("logging"):
            self.frame_resume_logging.pack_forget()
            return
        self._restore_saved_log("logging")
        self._start_bulk_logging(resume=True)

    def _on_discard_logging_clicked(self):
        self._discard_run("logging")

    def _on_resume_ignore_clicked(self, kind: str):
        if not self.checkpoint_mgr.load_run(kind):
            getattr(self, f"frame_resume_{kind}").pack_forget()
            return
        self._restore_saved_log(kind)
        self._start_ignore_run(kind, resume=True)

    def _start_coords_upload(self, resume: bool = False):
        if self._refuse_start():
            return
        active = self._active_username()
        if resume:
            # continue a saved run: everything comes from what it was started with, not from the form
            state = self.checkpoint_mgr.load_run("coords")
            if not state:
                return
            saved = state.settings
            extras = self._accounts_for_resume(state)
            if extras is None:
                return
            files = [f for f in (saved.get("files") or [saved.get("file_path", "")]) if f and os.path.exists(f)]
            if not files:
                messagebox.showwarning(tr("Resume upload"), tr("Source file was moved or deleted:\n{file_path}\nPlease re-select the file.", file_path=saved.get("file_path", "")), parent=self.root)
                return
            upload_coords = bool(saved.get("upload_coords", self.var_upload_coords.get()))
            upload_notes = bool(saved.get("upload_notes", self.var_upload_notes.get()))
            mode = saved.get("mode") or CoordinateUploader.MODE_OVERWRITE_ALL
            f_cfg = FilterConfig(excluded_types=list(saved.get("excluded_types", self.config.coords_filters.excluded_types)))
            skip_archived = bool(saved.get("skip_archived"))
            waypoints = [w for w in self._read_waypoints(files)[0] if not f_cfg.is_excluded(w.cache_type)]
            if skip_archived:
                waypoints = omit_archived(waypoints)[0]
            source_path = saved.get("file_path", "")
            if not waypoints:
                messagebox.showwarning(tr("Upload"), tr("No waypoints loaded. Choose a GPX file first."), parent=self.root)
                return
            if state.all_gccodes and {w.gccode for w in waypoints} != set(state.all_gccodes):
                self.log("The source file has changed since the run started; caches that are no longer in it are not uploaded.", "warning")
            self.log(f"Resuming the upload: {state.done_count} of {state.total_count} already done.", "info")
        else:
            if not self.loaded_waypoints:
                messagebox.showwarning(tr("Upload"), tr("No waypoints loaded. Choose a GPX file first."), parent=self.root)
                return
            upload_coords = self.var_upload_coords.get()
            upload_notes = self.var_upload_notes.get()
            if not upload_coords and not upload_notes:
                messagebox.showwarning(tr("Upload"), tr("Please select at least one item to upload (Coordinates or Personal notes)."), parent=self.root)
                return
            choice = self._resolve_unfinished("coords")
            if choice in ("cancel", "resume"):
                return
            extras = self._extra_accounts(self.picker_coords_accounts)
            if extras and not messagebox.askyesno(
                    tr("Upload"), tr("Upload data of {count} caches?", count=len(self.loaded_waypoints)) + self._accounts_confirm_text(extras),
                    parent=self.root):
                return
            mode = self.coords_mode_var.get()
            source_path = self.coords_path_entry.get().strip()
            skip_archived = bool(self.config.skip_archived)
            waypoints = list(self.loaded_waypoints)      # snapshot: loading another file meanwhile must not change this run
            if skip_archived:
                waypoints = omit_archived(waypoints)[0]
            f_cfg = copy.deepcopy(self.config.coords_filters)  # snapshot: toggling icons mid-run must not change this run
            unknown = sum(w.original is None and not w.no_final and not f_cfg.is_excluded(w.cache_type) for w in waypoints)
            if upload_coords and unknown and not messagebox.askokcancel(tr("Upload"), tr(
                    "The file has only one position of {n} caches (e.g. the Garmin format), so it cannot be told whether it is the final. The coordinates of all of them will be uploaded, even where they are just the default ones.\n\nContinue?", n=unknown),
                    icon="warning", parent=self.root):
                return

        session = RunSession(
            self.checkpoint_mgr, "coords", [w.gccode for w in waypoints], [active] + [a.username for a in extras],
            {"files": self._coords_source_files() if not resume else saved.get("files", []), "file_path": source_path,
             "mode": mode, "upload_coords": upload_coords, "upload_notes": upload_notes,
             "excluded_types": list(f_cfg.excluded_types), "skip_archived": skip_archived}, resume=resume)

        self._begin_run("Coordinates upload")
        self.btn_coords_start.configure(state="disabled")
        self.btn_coords_pause.configure(state="normal", text=PAUSE_ICON)
        self.btn_coords_stop.configure(state="normal")
        self.progress_bar.set(0)
        self.frame_resume_coords.pack_forget()

        def worker():
            try:
                def run_one(client, username, is_primary, handle):
                    label = f"[{username}] " if extras else ""

                    def on_progress(idx, total, pct, eta, item):
                        self.root.after(0, lambda: self._update_progress_ui(idx, total, pct, eta, f"{label}Uploading {item.gccode}"))
                    # other accounts: their own throw-away client
                    return CoordinateUploader(
                        client if not is_primary else self.client, self.safety, geodeep_config=self.config.geodeep_notes).run(
                        waypoints,
                        mode=mode,
                        upload_coords=upload_coords,
                        upload_notes=upload_notes,
                        on_progress=on_progress,
                        on_log=self.log,
                        source_file_path=source_path,
                        checkpoint=handle,
                        filters=f_cfg,
                        geodeep_config=self.config.geodeep_notes,
                        skip_archived=skip_archived
                    )

                res = run_on_accounts(self.client, active, extras, self.safety, run_one, self.log,
                                      item_count=len(waypoints), session=session)
                self.root.after(0, self._reset_controls)
                self.root.after(0, lambda: self._on_operation_done("Coordinates upload", res))
            except Exception as e:
                err_msg = str(e)
                self.log(f"Error during coordinate upload: {err_msg}", "error")
                self.root.after(0, self._reset_controls)
                self.root.after(0, lambda m=err_msg: self._on_operation_error("Coordinates upload", m))
            finally:
                self.root.after(0, self._reset_controls)
                self.root.after(0, self._check_active_checkpoint)
                self.root.after(0, self.answer_window.reset)

        threading.Thread(target=worker, daemon=True).start()

    # --------------------------------------------------------------------------
    # Handlers: Bulk Logging
    # --------------------------------------------------------------------------

    def _on_template_selected(self, val: str):
        self.txt_log_message.delete("1.0", "end")
        self.txt_log_message.insert("1.0", val)

    def _import_codes_from_file(self):
        initial_dir = getattr(self.config, "last_browse_dir", None) or os.path.expanduser("~")
        files = filedialog.askopenfilenames(
            initialdir=initial_dir,
            filetypes=[(tr("GPX & LOC files"), "*.gpx *.loc"), (tr("Text files"), "*.txt"), (tr("All files"), "*.*")],
            parent=self.root
        )
        if files:
            self.config.last_browse_dir = os.path.dirname(files[0])
            self.config_mgr.save()
            all_codes = []
            total_omitted = 0
            subtract = self.var_subtract_codes.get()
            f_cfg = self.config.filters
            for f in files:
                items = parse_file(f)
                orig_c = len(items)
                if f_cfg.has_any_enabled and not subtract:          # subtracting ignores the type filter
                    items = [
                        it for it in items
                        if not f_cfg.is_excluded(it.cache_type)
                    ]
                    total_omitted += (orig_c - len(items))
                codes = [it.gccode for it in items if it.gccode]
                all_codes.extend(codes)

            if subtract:
                self._subtract_codes(all_codes, f"{len(files)} file(s)")
            elif all_codes:
                self.txt_gc_codes.insert("end", " ".join(all_codes) + "\n")
                omitted_msg = f" ({total_omitted} omitted by filter)" if total_omitted else ""
                self.log(f"Imported {len(all_codes)} GC codes from {len(files)} file(s){omitted_msg}.", "info")

    def _on_subtract_codes_changed(self):
        """Ticked: the three import buttons turn red because they now remove codes instead of adding them."""
        on = self.var_subtract_codes.get()
        for btn, fg, hover in self._import_buttons:
            btn.configure(fg_color=theme.ACCENT_RED if on else fg, hover_color=theme.ACCENT_RED_HOVER if on else hover)

    def _remove_codes_from_box(self, codes: List[str]) -> int:
        """Delete the given GC codes from the code box (keeps the other codes, lines and [date] headers). Returns how many were in it."""
        wanted = {c.upper() for c in codes}
        removed = set()

        def drop(match):
            if match.group(0).upper() in wanted:
                removed.add(match.group(0).upper())
                return ""
            return match.group(0)

        lines = []
        for line in self.txt_gc_codes.get("1.0", "end-1c").split("\n"):
            new = re.sub(r"\bGC[A-Z0-9]+\b", drop, line, flags=re.IGNORECASE)
            if new != line:
                new = re.sub(r"(\s*,)+", ",", new)
                new = re.sub(r"[ \t]{2,}", " ", new).strip(" \t,;")
                if not new:
                    continue                                   # the line only held removed codes
            lines.append(new)
        if removed:
            self.txt_gc_codes.delete("1.0", "end")
            body = "\n".join(lines).rstrip()
            self.txt_gc_codes.insert("1.0", body + "\n" if body else "")
        return len(removed)

    def _subtract_codes(self, codes: List[str], source: str):
        codes = list(dict.fromkeys(codes))
        n = self._remove_codes_from_box(codes)
        if n:
            self.log(f"Removed {n} of {len(codes)} GC codes from the box (codes of {source}).", "info")
        else:
            self.log(f"None of the {len(codes)} GC codes of {source} is in the box, nothing removed.", "info")
        self.var_subtract_codes.set(False)                  # one import at a time: the buttons go back to adding
        self._on_subtract_codes_changed()

    _CONSOLE_CODE = re.compile(r"\bGC(?=[A-Z0-9]*\d)[A-Z0-9]+\b")
    _CONSOLE_PROBLEM = ("❌", "⚠️", "Failed", "failed")

    def _import_codes_from_console(self):
        """GC codes mentioned in the output console are added to the code box (e.g. to retry the ones that failed)."""
        lines = self.txt_console.get("1.0", "end").splitlines()
        every = list(dict.fromkeys(c for ln in lines for c in self._CONSOLE_CODE.findall(ln)))
        problems = list(dict.fromkeys(c for ln in lines if any(m in ln for m in self._CONSOLE_PROBLEM)
                                      for c in self._CONSOLE_CODE.findall(ln)))
        if not every:
            messagebox.showinfo(tr("Import from console"), tr("No GC codes found in the console."), parent=self.root)
            return
        chosen = every
        if problems and len(problems) < len(every):
            answer = messagebox.askyesnocancel(
                tr("Import from console"),
                tr("The console mentions {total} GC codes, {bad} of them with an error or warning.\n\n"
                   "Yes = only those {bad}\nNo = all {total}\nCancel = import nothing", total=len(every), bad=len(problems)),
                parent=self.root)
            if answer is None:
                return
            chosen = problems if answer else every
        elif problems:
            chosen = problems
        if self.var_subtract_codes.get():
            self._subtract_codes(chosen, "the console")
            return
        present = set(extract_gc_codes_from_string(self.txt_gc_codes.get("1.0", "end")))
        new = [c for c in chosen if c not in present]
        if new:
            self.txt_gc_codes.insert("end", " ".join(new) + "\n")
        self.log(f"Imported {len(new)} GC codes from the console" +
                 (f" ({len(chosen) - len(new)} already in the box)." if len(new) < len(chosen) else "."), "info")

    def _open_gc_list_import_dialog(self, target: str = "bulk"):
        """
        Open dialog to import caches from a Geocaching Bookmark list (by URL, code, or user profile lists).
        target: 'bulk' (inserts to txt_gc_codes with type filtering) or 'ignore' (inserts to txt_ignore_codes).
        """
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Import caches from Geocaching List"))
        dialog.geometry("540x360")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        try:
            x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 270
            y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 180
            dialog.geometry(f"+{x}+{y}")
        except Exception:
            pass

        pad_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        pad_frame.pack(fill="both", expand=True, padx=20, pady=16)

        ctk.CTkLabel(
            pad_frame,
            text=tr("Import caches from Geocaching List"),
            font=ctk.CTkFont(size=15, weight="bold")
        ).pack(anchor="w", pady=(0, 12))

        # 1. URL or Code Entry (TOP - FIRST with immediate focus)
        ctk.CTkLabel(
            pad_frame,
            text=tr("URL or list code:"),
            font=ctk.CTkFont(weight="bold")
        ).pack(anchor="w", pady=(4, 2))

        entry_list_ref = ctk.CTkEntry(
            pad_frame,
            placeholder_text=tr("https://www.geocaching.com/plan/lists/BMDQMZP or BMDQMZP"),
            height=34
        )
        entry_list_ref.pack(fill="x", pady=(0, 10))
        entry_list_ref.focus_set()

        # 2. Profile Lists Dropdown (SECOND - BELOW entry)
        ctk.CTkLabel(
            pad_frame,
            text=tr("Or select from your profile lists:"),
            font=ctk.CTkFont(weight="bold")
        ).pack(anchor="w", pady=(4, 2))

        list_row = ctk.CTkFrame(pad_frame, fg_color="transparent")
        list_row.pack(fill="x", pady=(0, 8))

        user_lists_data: List[Dict[str, Any]] = []
        combo_user_lists = ctk.CTkComboBox(
            list_row,
            values=[tr("-- Select from profile lists --")],
            height=32,
            state="readonly"
        )
        combo_user_lists.pack(side="left", fill="x", expand=True, padx=(0, 6))

        def on_list_selected(choice: str):
            if not choice or choice.startswith("--"):
                return
            for item in user_lists_data:
                label = f"{item['name']} ({item['count']}) - {item['referenceCode']}"
                if choice == label:
                    entry_list_ref.delete(0, "end")
                    entry_list_ref.insert(0, item['referenceCode'])
                    break

        combo_user_lists.configure(command=on_list_selected)

        btn_refresh = ctk.CTkButton(list_row, text=tr("Refresh"), width=75, height=32)
        btn_refresh.pack(side="left")

        # Status label
        lbl_status = ctk.CTkLabel(
            pad_frame,
            text=tr("Ready"),
            text_color=theme.TEXT_MUTED,
            font=ctk.CTkFont(size=12)
        )
        lbl_status.pack(anchor="w", pady=(4, 8))

        def load_lists_worker():
            try:
                lists = self.client.get_user_lists()
                user_lists_data.clear()
                user_lists_data.extend(lists)
                if lists:
                    selected_val = tr("-- Select from profile lists --")
                    if target == "ignore":
                        ignore_lists = [it for it in lists if "ignore" in it.get("name", "").lower()]
                        other_lists = [it for it in lists if "ignore" not in it.get("name", "").lower()]
                        lists = ignore_lists + other_lists
                        user_lists_data.clear()
                        user_lists_data.extend(lists)
                        if ignore_lists:
                            first_ignore = ignore_lists[0]
                            selected_val = f"{first_ignore['name']} ({first_ignore['count']}) - {first_ignore['referenceCode']}"

                    display_vals = [tr("-- Select from profile lists --")] + [
                        f"{it['name']} ({it['count']}) - {it['referenceCode']}" for it in lists
                    ]
                    def update_combo():
                        combo_user_lists.configure(values=display_vals)
                        combo_user_lists.set(selected_val)
                        if selected_val != tr("-- Select from profile lists --"):
                            for item in user_lists_data:
                                label = f"{item['name']} ({item['count']}) - {item['referenceCode']}"
                                if selected_val == label:
                                    entry_list_ref.delete(0, "end")
                                    entry_list_ref.insert(0, item['referenceCode'])
                                    lbl_status.configure(text=tr("Loaded {count} list(s). Pre-selected '{item}'.", count=len(lists), item=item['name']), text_color=theme.TEXT_MUTED)
                                    break
                        else:
                            lbl_status.configure(text=tr("Loaded {count} list(s) from profile.", count=len(lists)), text_color=theme.TEXT_MUTED)
                        btn_refresh.configure(state="normal")
                    dialog.after(0, update_combo)
                else:
                    def update_empty():
                        lbl_status.configure(text=tr("No lists found or not logged in."), text_color=theme.TEXT_MUTED)
                        btn_refresh.configure(state="normal")
                    dialog.after(0, update_empty)
            except Exception as e:
                err_msg = str(e)
                def update_err(msg=err_msg):
                    lbl_status.configure(text=tr("Error loading lists: {msg}", msg=msg), text_color=theme.TEXT_MUTED)
                    btn_refresh.configure(state="normal")
                dialog.after(0, update_err)

        def trigger_refresh():
            btn_refresh.configure(state="disabled")
            lbl_status.configure(text=tr("Loading lists from profile..."), text_color=theme.TEXT_MUTED)
            threading.Thread(target=load_lists_worker, daemon=True).start()

        btn_refresh.configure(command=trigger_refresh)

        # Action buttons
        btn_box = ctk.CTkFrame(pad_frame, fg_color="transparent")
        btn_box.pack(fill="x", side="bottom", pady=(8, 0))

        def do_fetch():
            raw_input = entry_list_ref.get().strip()
            ref_code = self.client.extract_list_reference_code(raw_input)
            if not ref_code:
                lbl_status.configure(text=tr("Please enter a valid list URL or code (e.g. BMDQMZP)."), text_color=theme.ACCENT_RED)
                return

            btn_fetch.configure(state="disabled")
            btn_cancel.configure(state="disabled")
            lbl_status.configure(text=tr("Fetching geocaches from list {ref_code}...", ref_code=ref_code), text_color=theme.ACCENT_BLUE)

            def fetch_worker():
                try:
                    caches, list_name = self.client.get_list_geocaches(ref_code)
                    if not caches:
                        def on_empty():
                            lbl_status.configure(text=tr("No caches found in list {ref_code}.", ref_code=ref_code), text_color=theme.ACCENT_RED)
                            btn_fetch.configure(state="normal")
                            btn_cancel.configure(state="normal")
                        dialog.after(0, on_empty)
                        return

                    f_cfg = self.config.filters
                    total_count = len(caches)
                    omitted = 0

                    if target == "bulk":
                        subtract = self.var_subtract_codes.get()
                        # Filter by active types (not when subtracting: every code of the list is removed)
                        if f_cfg.has_any_enabled and not subtract:
                            caches = f_cfg.filter_list_items(caches)
                            omitted = total_count - len(caches)

                        codes = [c["referenceCode"] for c in caches if c.get("referenceCode")]
                        def apply_bulk():
                            if subtract:
                                self._subtract_codes(codes, f"list '{list_name}'" if list_name else f"list {ref_code}")
                            elif codes:
                                self.txt_gc_codes.insert("end", " ".join(codes) + "\n")
                                list_disp = f" '{list_name}'" if list_name else f" {ref_code}"
                                omit_str = f" ({omitted} omitted by filter)" if omitted else ""
                                self.log(f"Imported {len(codes)} GC codes from list{list_disp}{omit_str}.", "info")
                            dialog.destroy()
                        dialog.after(0, apply_bulk)
                    else:
                        # Target: ignore list
                        codes = [c["referenceCode"] for c in caches if c.get("referenceCode")]
                        def apply_ignore():
                            if codes:
                                self.ignore_source_list_code = ref_code
                                self.txt_ignore_codes.insert("end", " ".join(codes) + "\n")
                                list_disp = f" '{list_name}'" if list_name else f" {ref_code}"
                                empty_msg = " (will empty from list on ignore)" if self.var_empty_source_list.get() else ""
                                self.log(f"Imported {len(codes)} GC codes from list{list_disp}{empty_msg}.", "info")
                            dialog.destroy()
                        dialog.after(0, apply_ignore)

                except Exception as e:
                    err_msg = str(e)
                    def on_err(msg=err_msg):
                        lbl_status.configure(text=tr("Error fetching caches: {msg}", msg=msg), text_color=theme.ACCENT_RED)
                        btn_fetch.configure(state="normal")
                        btn_cancel.configure(state="normal")
                    dialog.after(0, on_err)

            threading.Thread(target=fetch_worker, daemon=True).start()

        btn_fetch = ctk.CTkButton(
            btn_box,
            text=tr("Fetch caches"),
            font=ctk.CTkFont(weight="bold"),
            fg_color=theme.ACCENT_GREEN,
            hover_color=theme.ACCENT_GREEN_HOVER,
            height=34,
            command=do_fetch
        )
        btn_fetch.pack(side="left", padx=(0, 6))

        btn_cancel = ctk.CTkButton(
            btn_box,
            text=tr("Cancel"),
            width=90,
            height=34,
            fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY,
            command=dialog.destroy
        )
        btn_cancel.pack(side="left")

        # Trigger initial background load of profile lists
        trigger_refresh()

    def _answer_kwargs(self) -> Dict[str, Any]:
        """Arguments that switch on sending answers to EarthCache / Virtual Cache owners for a run."""
        mode = self._effective_answer_mode()
        return {
            "answer_mode": mode,
            "answer_templates": self.config.answer_templates,
            "selected_template_name": self.config.selected_answer_template,
            "default_answer_source": self.config.default_answer_source,
            "on_ask_answer": (lambda payload: self._on_worker_ask_answer(payload, send_log=(mode == "log"))) if mode != "off" else None,
        }

    def _read_edit_fields(self) -> Optional[Dict[str, Any]]:
        """Type / date / text for Edit logs and Send drafts ('[Keep original]' / empty date = leave unchanged).
        Returns None (after a warning) when the date is not valid."""
        display_name = self.combo_log_type.get()
        keep_type = display_name == self.KEEP_ORIGINAL
        type_key = None
        if not keep_type:
            type_key = next((k for k, v in self.LOG_TYPE_DISPLAY.items() if v == display_name), None)
        log_text = self.txt_log_message.get("1.0", "end").strip()
        keep_text = log_text == self.KEEP_ORIGINAL or log_text.startswith("[Keep") or not log_text

        date_text = self.entry_date.get().strip()
        keep_date = not date_text
        date_str = None
        if date_text:
            date_str = self._parse_to_iso_date(date_text)
            try:
                parsed = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                messagebox.showwarning(tr("Log date"), tr("Enter the log date as DD-MM-YYYY (or leave it empty to keep the original)."), parent=self.root)
                return None
            if parsed > datetime.now().date():
                messagebox.showwarning(tr("Log date"), tr("A log cannot be dated in the future."), parent=self.root)
                return None
        if self._effective_answer_mode() == "only":      # nothing is logged or changed
            keep_type = keep_text = keep_date = True
        return {"type_key": type_key, "log_text": log_text, "date_str": date_str,
                "keep_type": keep_type, "keep_text": keep_text, "keep_date": keep_date}

    def _start_bulk_logging(self, resume: bool = False):
        if self._refuse_start():
            return

        mode = self.logger_mode_var.get() if hasattr(self, "logger_mode_var") else "CREATE"
        resume_state = None
        if resume:
            resume_state = self.checkpoint_mgr.load_run("logging")
            if not resume_state:
                self.frame_resume_logging.pack_forget()
                return
            mode = "CREATE"                      # only creating logs can be resumed

        # 0. DRAFTS Mode (Send drafts): publishes the drafts of the account, optionally changing type / date / text
        if mode in ("DRAFTS", "CONCEPTS"):
            fields = self._read_edit_fields()
            if fields is None:
                return
            src_acc = self._drafts_source_account()
            delete_drafts = bool(src_acc and self.var_delete_drafts.get())
            if src_acc and not messagebox.askyesno(
                    tr("Send drafts"),
                    tr("Log the drafts of {source} as {active}?\n\nThe logs are made by {active} (public, with the drafts' photos). "
                       "The drafts themselves stay in {source}.", source=src_acc.username, active=self._active_username())
                    if not delete_drafts else
                    tr("Log the drafts of {source} as {active} and DELETE them from {source} afterwards?\n\n"
                       "The logs are made by {active} (public, with the drafts' photos). A draft is deleted only after its log "
                       "and all its photos are in.", source=src_acc.username, active=self._active_username()),
                    parent=self.root):
                return
            self._begin_run("Send drafts")
            self.btn_log_start.configure(state="disabled")
            self.btn_log_pause.configure(state="normal", text=PAUSE_ICON)
            self.btn_log_stop.configure(state="normal")
            self.progress_bar.set(0)

            logger = CacheLogger(self.client, self.safety)
            answers = self._answer_kwargs()
            f_cfg = copy.deepcopy(self.config.filters)   # snapshot: toggling icons mid-run must not change this run

            def on_progress_drafts(idx, total, pct, eta, gc_code):
                self.root.after(0, lambda: self._update_progress_ui(idx, total, pct, eta, f"Sending draft {gc_code}"))

            def worker_drafts():
                try:
                    source_client = None
                    if src_acc:
                        self.log(f"Logging in as {src_acc.username} to read its drafts...", "info")
                        source_client, msg = open_account_client(src_acc, getattr(self.client, "rate_limit_handler", None))
                        if source_client is None:
                            self.log(f"Could not log in as '{src_acc.username}': {msg}", "error")
                            res = {"total": 0, "success": 0, "failed": 0, "failed_items": [], "cancelled": False,
                                   "elapsed_seconds": 0.0}
                            self.root.after(0, self._reset_controls)
                            self.root.after(0, lambda: self._on_operation_done("Send drafts", res))
                            return
                    res = logger.run_send_concepts(
                        on_progress=on_progress_drafts,
                        on_log=self.log,
                        ai_config=self.config.ai,
                        filters=f_cfg,
                        log_type_key=fields["type_key"],
                        date_str=fields["date_str"],
                        log_text=fields["log_text"],
                        keep_original_type=fields["keep_type"],
                        keep_original_date=fields["keep_date"],
                        keep_original_text=fields["keep_text"],
                        source_client=source_client,
                        source_name=src_acc.username if src_acc else "",
                        delete_source_drafts=delete_drafts,
                        **answers
                    )
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, lambda: self._on_operation_done("Send drafts", res))
                except Exception as e:
                    err_msg = str(e)
                    self.log(f"Error during sending drafts: {err_msg}", "error")
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, lambda m=err_msg: self._on_operation_error("Send drafts", m))
                finally:
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, self.answer_window.reset)

            threading.Thread(target=worker_drafts, daemon=True).start()
            return

        raw_text = self.txt_gc_codes.get("1.0", "end").strip()
        codes, code_dates = parse_dated_codes(raw_text)   # code_dates: per-code log date from [DD-MM-YYYY] headers
        if resume_state:                                   # a saved run goes on with ITS caches, date, type and text
            codes, code_dates = list(resume_state.all_gccodes), dict(resume_state.settings.get("code_dates") or {})
        if not codes:
            messagebox.showwarning(tr("Log caches"), tr("No valid GC codes found. Please paste GC codes or import a GPX."), parent=self.root)
            return
        if mode not in ("CREATE", "EDIT"):
            code_dates = {}
        elif code_dates:
            future = sorted({d for d in code_dates.values() if d > datetime.now().strftime("%Y-%m-%d")})
            if future:
                messagebox.showwarning(tr("Log caches"), "The code list contains a date in the future: "
                                       + ", ".join(datetime.strptime(d, "%Y-%m-%d").strftime("%d-%m-%Y") for d in future)
                                       + ".\nA log cannot be dated in the future.", parent=self.root)
                return

        # 1. DELETE Mode
        if mode == "DELETE":
            if not messagebox.askyesno(
                tr("Confirm delete logs"),
                tr("Are you sure you want to permanently delete your log(s) for {count} cache(s)?\n\nThis cannot be undone. Continue?", count=len(codes)),
                parent=self.root
            ):
                return

            self._begin_run("Delete logs")
            self.btn_log_start.configure(state="disabled")
            self.progress_bar.set(0)

            logger = CacheLogger(self.client, self.safety)

            def on_progress_del(idx, total, pct, eta, gc_code):
                self.root.after(0, lambda: self._update_progress_ui(idx, total, pct, eta, f"Deleting {gc_code}"))

            f_cfg = copy.deepcopy(self.config.filters)   # snapshot: toggling icons mid-run must not change this run

            def worker_delete():
                try:
                    res = logger.run_delete_log(
                        codes,
                        filters=f_cfg,
                        on_progress=on_progress_del,
                        on_log=self.log
                    )
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, lambda: self._on_operation_done("Bulk delete logs", res))
                except Exception as e:
                    err_msg = str(e)
                    self.log(f"Error during bulk delete logs: {err_msg}", "error")
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, lambda m=err_msg: self._on_operation_error("Bulk delete logs", m))
                finally:
                    self.root.after(0, self._reset_controls)

            threading.Thread(target=worker_delete, daemon=True).start()
            return

        # 2. EDIT Mode
        if mode == "EDIT":
            fields = self._read_edit_fields()
            if fields is None:
                return
            type_key, date_str, log_text = fields["type_key"], fields["date_str"], fields["log_text"]
            keep_type, keep_text, keep_date = fields["keep_type"], fields["keep_text"], fields["keep_date"]

            self._begin_run("Edit logs")
            self.btn_log_start.configure(state="disabled")
            self.progress_bar.set(0)

            logger = CacheLogger(self.client, self.safety)

            def on_progress_edit(idx, total, pct, eta, gc_code):
                self.root.after(0, lambda: self._update_progress_ui(idx, total, pct, eta, f"Editing {gc_code}"))

            f_cfg = copy.deepcopy(self.config.filters)   # snapshot: toggling icons mid-run must not change this run
            answers = self._answer_kwargs()

            def worker_edit():
                try:
                    res = logger.run_edit_log(
                        codes,
                        log_type_key=type_key,
                        date_str=date_str,
                        log_text=log_text,
                        keep_original_text=keep_text,
                        keep_original_type=keep_type,
                        keep_original_date=keep_date,
                        filters=f_cfg,
                        code_dates=code_dates,
                        on_progress=on_progress_edit,
                        **answers,
                        on_log=self.log
                    )
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, lambda: self._on_operation_done("Bulk edit logs", res))
                except Exception as e:
                    err_msg = str(e)
                    self.log(f"Error during bulk edit logs: {err_msg}", "error")
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, lambda m=err_msg: self._on_operation_error("Bulk edit logs", m))
                finally:
                    self.root.after(0, self._reset_controls)
                    self.root.after(0, self.answer_window.reset)

            threading.Thread(target=worker_edit, daemon=True).start()
            return

        # 3. CREATE Mode
        if resume_state:
            saved = resume_state.settings
            type_key, date_str, log_text = saved.get("log_type_key", "FOUND"), saved.get("date_str", ""), saved.get("log_text", "")
            self.log(f"Resuming bulk logging: {resume_state.done_count} of {resume_state.total_count} already done.", "info")
        else:
            display_name = self.combo_log_type.get()
            type_key = "FOUND"
            for k, v in self.LOG_TYPE_DISPLAY.items():
                if v == display_name:
                    type_key = k
                    break

            if type_key == "NEEDS_REVIEWER_ATTENTION":
                if not messagebox.askyesno(tr("Warning"), tr("You selected 'Needs archive'. This alerts reviewers to ALL listed caches. Continue?"), parent=self.root):
                    return

            date_str = self._parse_to_iso_date(self.entry_date.get())
            log_text = self.txt_log_message.get("1.0", "end").strip()
            choice = self._resolve_unfinished("logging")
            if choice in ("cancel", "resume"):
                return

        active = self._active_username()
        session = RunSession(
            self.checkpoint_mgr, "logging", codes, [active],
            {"log_type_key": type_key, "date_str": date_str, "log_text": log_text, "code_dates": code_dates,
             "excluded_types": list(self.config.filters.excluded_types)}, resume=resume)
        if hasattr(self, "frame_resume_logging"):
            self.frame_resume_logging.pack_forget()

        self._begin_run("Bulk logging")
        self.btn_log_start.configure(state="disabled")
        self.btn_log_pause.configure(state="normal", text=PAUSE_ICON)
        self.btn_log_stop.configure(state="normal")
        self.progress_bar.set(0)

        logger = CacheLogger(self.client, self.safety)

        def on_progress(idx, total, pct, eta, gc_code):
            self.root.after(0, lambda: self._update_progress_ui(idx, total, pct, eta, f"Logging {gc_code}"))

        answers = self._answer_kwargs()

        def worker():
            try:
                f_cfg = (FilterConfig(excluded_types=list(resume_state.settings["excluded_types"]))
                         if resume_state and "excluded_types" in resume_state.settings
                         else copy.deepcopy(self.config.filters))  # snapshot: toggling icons mid-run must not change this run
                def run_one(client, username, is_primary, handle):
                    return logger.run_log(
                        codes,
                        log_type_key=type_key,
                        date_str=date_str,
                        log_text=log_text,
                        skip_already_found=True,
                        filters=f_cfg,
                        code_dates=code_dates,
                        **answers,
                        checkpoint=handle,
                        on_progress=on_progress,
                        on_log=self.log
                    )
                res = run_on_accounts(self.client, active, [], self.safety, run_one, self.log,
                                      item_count=len(codes), session=session)
                self.root.after(0, self._reset_controls)
                self.root.after(0, lambda: self._on_operation_done("Bulk logging", res))
            except Exception as e:
                err_msg = str(e)
                self.log(f"Error during bulk logging: {err_msg}", "error")
                self.root.after(0, self._reset_controls)
                self.root.after(0, lambda m=err_msg: self._on_operation_error("Bulk logging", m))
            finally:
                self.root.after(0, self._reset_controls)
                self.root.after(0, self._check_active_checkpoint)

        threading.Thread(target=worker, daemon=True).start()

    # --------------------------------------------------------------------------
    # Handlers: Copy User & Ignore
    # --------------------------------------------------------------------------

    def _open_user_finds_dialog(self, copy_mode: bool):
        """
        Pop-up that loads the caches a user logged within a date range into the GC codes box.
        copy_mode False = "My finds" (the active account, public search); True = "Copy user" (another user, optional
        password mode).
        """
        title = tr("Copy user") if copy_mode else tr("My finds")
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(title)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.configure(fg_color=theme.CARD_BG)
        dialog.bind("<Escape>", lambda _e: dialog.destroy())

        pad = ctk.CTkFrame(dialog, fg_color="transparent")
        pad.pack(fill="both", expand=True, padx=22, pady=16)
        section_header(pad, tr("Log the same caches as another user") if copy_mode else tr("Load my finds from a date range"),
                       "copy_user" if copy_mode else "my_finds", padx=0, pady=(0, 10))

        grid = ctk.CTkFrame(pad, fg_color="transparent")
        grid.pack(anchor="w", fill="x")
        row = 0
        active_user = self.acc_combo.get().strip() if hasattr(self, "acc_combo") else ""

        entry_user = entry_pwd = var_pwd_mode = None
        if copy_mode:
            ctk.CTkLabel(grid, text=tr("Select account:")).grid(row=row, column=0, padx=(0, 10), pady=6, sticky="w")
            others = [tr("[Custom user...]")] + [a.username for a in self.config.accounts if a.username != active_user]
            combo_account = ctk.CTkComboBox(grid, values=others, width=220)
            combo_account.set(tr("[Custom user...]"))
            combo_account.grid(row=row, column=1, columnspan=2, pady=6, sticky="w")
            row += 1

            var_pwd_mode = ctk.BooleanVar(value=False)
            chk = ctk.CTkCheckBox(grid, text=tr("Password mode"), variable=var_pwd_mode)
            chk.grid(row=row, column=1, columnspan=2, pady=(2, 0), sticky="w")
            row += 1
            ctk.CTkLabel(
                grid, text=tr("Needed for non-public accounts, or to copy premium caches as a non-premium member."),
                font=ctk.CTkFont(size=11), text_color=theme.TEXT_MUTED
            ).grid(row=row, column=1, columnspan=2, pady=(0, 6), sticky="w")
            row += 1

            ctk.CTkLabel(grid, text=tr("Target username:")).grid(row=row, column=0, padx=(0, 10), pady=6, sticky="w")
            entry_user = ctk.CTkEntry(grid, width=220, placeholder_text=tr("Username to copy from"))
            entry_user.grid(row=row, column=1, columnspan=2, pady=6, sticky="w")
            row += 1

            lbl_pwd = ctk.CTkLabel(grid, text=tr("Target password:"))
            entry_pwd = ctk.CTkEntry(grid, width=220, show="*", placeholder_text=tr("(Account password)"))
            pwd_row = row
            row += 1

            def on_pwd_mode():
                if var_pwd_mode.get():
                    lbl_pwd.grid(row=pwd_row, column=0, padx=(0, 10), pady=6, sticky="w")
                    entry_pwd.grid(row=pwd_row, column=1, columnspan=2, pady=6, sticky="w")
                    acc = self.config_mgr.get_account_by_username(combo_account.get())
                    if acc and acc.password:
                        entry_pwd.delete(0, "end")
                        entry_pwd.insert(0, acc.password)
                else:
                    lbl_pwd.grid_remove()
                    entry_pwd.grid_remove()
                    entry_pwd.delete(0, "end")

            def on_account(choice: str):
                acc = self.config_mgr.get_account_by_username(choice)
                entry_user.delete(0, "end")
                entry_pwd.delete(0, "end")
                if acc:
                    entry_user.insert(0, acc.username)
                    if var_pwd_mode.get():
                        entry_pwd.insert(0, acc.password or "")

            chk.configure(command=on_pwd_mode)
            combo_account.configure(command=on_account)
        else:
            ctk.CTkLabel(grid, text=tr("Account:")).grid(row=row, column=0, padx=(0, 10), pady=6, sticky="w")
            ctk.CTkLabel(grid, text=active_user or tr("(not logged in)"), font=ctk.CTkFont(weight="bold")).grid(
                row=row, column=1, columnspan=2, pady=6, sticky="w")
            row += 1

        # One day by default; "Enter date range" adds the end date next to the start date
        dates = ctk.CTkFrame(pad, fg_color="transparent")
        dates.pack(anchor="w", pady=(8, 0))
        today = datetime.now().strftime("%d-%m-%Y")
        var_range = ctk.BooleanVar(value=False)

        def date_field(label_text: str):
            box = ctk.CTkFrame(dates, fg_color="transparent")
            label = ctk.CTkLabel(box, text=label_text, font=ctk.CTkFont(weight="bold"))
            label.pack(anchor="w")
            line = ctk.CTkFrame(box, fg_color="transparent")
            line.pack(anchor="w", pady=(2, 0))
            entry = ctk.CTkEntry(line, width=104, placeholder_text=tr("DD-MM-YYYY"))
            entry.insert(0, today)
            entry.pack(side="left")
            return box, label, line, entry

        start_box, lbl_start, start_line, entry_start = date_field(tr("Date"))
        end_box, _lbl_end, end_line, entry_end = date_field(tr("End date"))

        def as_date(entry):
            iso = self._parse_to_iso_date(entry.get())
            try:
                return datetime.strptime(iso, "%Y-%m-%d").date()
            except ValueError:
                return None

        arrows = {}          # (entry, delta) -> button

        def refresh_arrows(_event=None):
            """Grey out the arrows that could not change the date any more (future dates, end before start)."""
            today_d = datetime.now().date()
            d_start, d_end = as_date(entry_start), as_date(entry_end)
            ranged = var_range.get()
            can = {
                (entry_start, -1): True,
                (entry_start, 1): d_start is None or (d_start < today_d and not (ranged and d_end and d_start >= d_end)),
                (entry_end, -1): d_end is None or d_start is None or d_end > d_start,
                (entry_end, 1): d_end is None or d_end < today_d,
            }
            for key, btn_ in arrows.items():
                on = can[key]
                btn_.configure(state="normal" if on else "disabled",
                               fg_color=arrow_color if on else theme.CARD_BORDER)

        def step(entry, delta: int):
            """Move a date by `delta` days; in range mode the end date can never be earlier than the start date."""
            before = entry.get()
            self._step_date(entry, delta)
            if var_range.get():
                d_start, d_end = as_date(entry_start), as_date(entry_end)
                if d_start and d_end and d_end < d_start:
                    entry.delete(0, "end")
                    entry.insert(0, before)
            refresh_arrows()

        arrow_color = None
        for line, entry in ((start_line, entry_start), (end_line, entry_end)):
            for delta, symbol, padx in ((-1, "▼", (4, 2)), (1, "▲", 2)):
                b = ctk.CTkButton(line, text=symbol, width=26, text_color_disabled=theme.TEXT_DISABLED,
                                  command=lambda e=entry, d=delta: step(e, d))
                b.pack(side="left", padx=padx)
                arrows[(entry, delta)] = b
                arrow_color = arrow_color or b.cget("fg_color")
            entry.bind("<KeyRelease>", refresh_arrows)

        def set_today():
            for e in (entry_start, entry_end):
                self._set_date_today(e)
            refresh_arrows()

        btn_today = ctk.CTkButton(dates, text=tr("Today"), width=56, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=set_today)
        start_box.pack(side="left", padx=(0, 18))
        btn_today.pack(side="left", pady=(20, 0))

        def on_range():
            if var_range.get():
                lbl_start.configure(text=tr("Start date"))
                end_box.pack(side="left", padx=(0, 18), before=btn_today)
                d_end = as_date(entry_end) or datetime.now().date()
                entry_start.delete(0, "end")
                entry_start.insert(0, (d_end - timedelta(days=1)).strftime("%d-%m-%Y"))
            else:
                lbl_start.configure(text=tr("Date"))
                end_box.pack_forget()
            refresh_arrows()

        ctk.CTkCheckBox(pad, text=tr("Enter date range"), variable=var_range, command=on_range).pack(anchor="w", pady=(10, 0))
        var_dates = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(pad, text=tr("Extract codes with dates"), variable=var_dates).pack(anchor="w", pady=(8, 0))
        refresh_arrows()

        def parse(entry) -> Optional[str]:
            iso = self._parse_to_iso_date(entry.get())
            try:
                datetime.strptime(iso, "%Y-%m-%d")
                return iso
            except ValueError:
                return None

        def fetch():
            if copy_mode:
                user = entry_user.get().strip()
                pwd = entry_pwd.get().strip() if var_pwd_mode.get() else None
                if not user:
                    messagebox.showwarning(title, tr("Enter a target username."), parent=dialog)
                    return
                if var_pwd_mode.get() and not pwd:
                    messagebox.showwarning(title, tr("Password mode is enabled, but no password was entered.\nPlease enter a password or uncheck Password mode."), parent=dialog)
                    return
            else:
                user, pwd = active_user, None
                if not user:
                    messagebox.showwarning(title, tr("Select or log in to an account first."), parent=dialog)
                    return
            start_iso = parse(entry_start)
            end_iso = parse(entry_end) if var_range.get() else start_iso
            if not start_iso or not end_iso:
                messagebox.showwarning(title, tr("Enter the dates as DD-MM-YYYY."), parent=dialog)
                return
            if end_iso < start_iso:
                messagebox.showwarning(title, tr("The end date cannot be earlier than the start date."), parent=dialog)
                return
            dialog.destroy()
            self._start_user_finds_fetch(user, pwd, start_iso, end_iso, var_dates.get())

        buttons = ctk.CTkFrame(pad, fg_color="transparent")
        buttons.pack(fill="x", pady=(16, 0))
        ctk.CTkButton(buttons, text=tr("Fetch & load") if not copy_mode else tr("Fetch & prepare logs"),
                      fg_color=theme.ACCENT_BLUE, command=fetch).pack(side="left")
        ctk.CTkButton(buttons, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=8)

        dialog.update_idletasks()
        try:
            x = self.root.winfo_x() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
            y = self.root.winfo_y() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 3
            dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        except Exception:
            pass
        dialog.after(150, lambda: dialog.winfo_exists() and (dialog.lift(), (entry_user or entry_start).focus_set()))

    def _start_user_finds_fetch(self, user: str, password: Optional[str], start_iso: str, end_iso: str, with_dates: bool = False):
        """Background fetch of the caches `user` logged between start_iso and end_iso (inclusive) into the codes box
        (or, with 'Subtract imported codes' ticked when it starts, out of it)."""
        subtract = self.var_subtract_codes.get()

        def worker():
            copier = UserLogCopier(self.client, self.safety)
            f_cfg = copy.deepcopy(self.config.filters)  # snapshot: toggling icons mid-run must not change this run
            codes = copier.fetch_user_logged_caches(
                user, password, start_iso, on_log=self.log, end_date_str=end_iso,
                filters=None if subtract else f_cfg          # subtracting removes every code, whatever its type
            )
            if codes and subtract:
                self.root.after(0, lambda: self._subtract_codes(codes, f"the logs of {user}"))
            elif codes:
                text = self._dated_codes_text(codes, copier.found_dates) if with_dates else None
                self.root.after(0, lambda: self._insert_copied_codes(codes, text))
            else:
                range_txt = start_iso if start_iso == end_iso else f"{start_iso} to {end_iso}"
                self.log(f"No caches found for '{user}' on {range_txt}.", "warning")

        threading.Thread(target=worker, daemon=True).start()

    def _browse_ignore_file(self):
        initial_dir = getattr(self.config, "last_browse_dir", "") or getattr(self.config, "folder_path", "") or os.path.expanduser("~")
        if not os.path.isdir(initial_dir):
            initial_dir = os.path.expanduser("~")

        files = filedialog.askopenfilenames(
            title=tr("Select GPX / LOC file(s) to import"),
            filetypes=[(tr("GPX & LOC files"), "*.gpx *.loc"), (tr("All files"), "*.*")],
            initialdir=initial_dir
        )
        if files:
            chosen_dir = os.path.dirname(files[0])
            self.config.last_browse_dir = chosen_dir
            self.config.folder_path = chosen_dir
            self.config_mgr.save()

            all_codes = []
            for path in files:
                if os.path.isfile(path):
                    items = parse_file(path)
                    all_codes.extend([it.gccode for it in items if it.gccode])
                elif os.path.isdir(path):
                    items = parse_folder(path)
                    all_codes.extend([it.gccode for it in items if it.gccode])

            # Deduplicate while preserving order
            seen = set()
            unique_codes = [c for c in all_codes if not (c in seen or seen.add(c))]

            if unique_codes:
                self.txt_ignore_codes.insert("end", " ".join(unique_codes) + "\n")
                self.log(f"Imported {len(unique_codes)} unique GC codes from {len(files)} file(s).", "info")
            else:
                messagebox.showinfo(tr("Import"), tr("No GC codes found in selected file(s)."), parent=self.root)

    def _insert_copied_codes(self, codes: List[str], text: Optional[str] = None):
        """Put fetched codes into the GC codes box (`text` = the ready made list with [DD-MM-YYYY] headers)."""
        self._show_settings(False)
        self.tabview.set(self.TAB_LOGGER)
        self.txt_gc_codes.delete("1.0", "end")
        self.txt_gc_codes.insert("1.0", text if text is not None else " ".join(codes))
        messagebox.showinfo(tr("Caches loaded"), tr("Loaded {count} caches into the GC codes box.", count=len(codes)), parent=self.root)

    def _start_bulk_ignore(self):
        self._start_ignore_run("ignore")

    def _start_bulk_unignore(self):
        self._start_ignore_run("unignore")

    def _start_ignore_run(self, kind: str, resume: bool = False):
        """Add the caches of the box to the Ignore list ("ignore") or remove them ("unignore"), for the active account
        and the ticked extra accounts; or - with resume - go on with the saved run."""
        if self._refuse_start():
            return
        ignoring = kind == "ignore"
        active = self._active_username()
        if resume:
            state = self.checkpoint_mgr.load_run(kind)
            if not state:
                return
            extras = self._accounts_for_resume(state)
            if extras is None:
                return
            codes = list(state.all_gccodes)
            source_list = state.settings.get("source_list") or None
            remove_from_list = bool(state.settings.get("remove_from_source_list"))
            copy_list_name = str(state.settings.get("copy_to_list") or "")
            self.log(f"Resuming: {state.done_count} of {state.total_count} already done.", "info")
        else:
            raw = self.txt_ignore_codes.get("1.0", "end").strip()
            codes = extract_gc_codes_from_string(raw)
            if not codes:
                if ignoring:
                    messagebox.showwarning(tr("Ignore"), tr("No GC codes found to ignore."), parent=self.root)
                else:
                    messagebox.showwarning(tr("Un-ignore"), tr("No GC codes found to un-ignore."), parent=self.root)
                return
            choice = self._resolve_unfinished(kind)
            if choice in ("cancel", "resume"):
                return
            extras = self._extra_accounts(self.picker_ignore_accounts)
            remove_from_list = self.var_empty_source_list.get() if ignoring else False
            source_list = self.ignore_source_list_code if ignoring else None
            copy_list_name = (self.config.ignore_copy_list_name
                              if ignoring and self.var_ignore_copy.get() else "")
            if ignoring:
                confirm_extra = f"\n(Items will also be removed from list {source_list})" if remove_from_list and source_list else ""
                if copy_list_name:
                    confirm_extra += f"\n(and copied to your list '{copy_list_name}'" + (" first)" if remove_from_list and source_list else ")")
                confirm_extra += self._accounts_confirm_text(extras)
                question = tr("Add {count} caches to Ignore list?{confirm_extra}", count=len(codes), confirm_extra=confirm_extra)
            else:
                question = tr("Remove {count} caches from Ignore list (un-ignore)?", count=len(codes)) + self._accounts_confirm_text(extras)
            if not messagebox.askyesno(tr("Confirm"), question, parent=self.root):
                return

        copy_list_info = None            # (reference code, name) of the list the caches are copied to
        if copy_list_name:
            copy_list_info = self._resolve_copy_list(copy_list_name)
            if copy_list_info is None:
                return

        title = "Ignore list" if ignoring else "Un-ignore list"
        session = RunSession(
            self.checkpoint_mgr, kind, codes, [active] + [a.username for a in extras],
            {"source_list": source_list, "remove_from_source_list": remove_from_list, "copy_to_list": copy_list_name},
            resume=resume)
        self._begin_run(title)
        getattr(self, f"frame_resume_{kind}").pack_forget()
        logger = CacheLogger(self.client, self.safety)

        def worker():
            try:
                copy_list_ref = copy_list_info[0] if copy_list_info else None
                if copy_list_info:
                    self.log(f"Caches are copied to your list '{copy_list_info[1]}' ({copy_list_ref}) before anything else is done with them.", "info")

                def run_one(client, username, is_primary, handle):
                    lg = logger if is_primary else CacheLogger(client, self.safety)
                    if not ignoring:
                        return lg.run_unignore(codes, on_log=self.log, checkpoint=handle)
                    # the source list is a list of the active account: it is only emptied there
                    return lg.run_ignore(
                        codes,
                        on_log=self.log,
                        source_list_code=source_list if is_primary else None,
                        remove_from_source_list=remove_from_list and is_primary,
                        checkpoint=handle,
                        copy_to_list_code=copy_list_ref if is_primary else None
                    )
                res = run_on_accounts(self.client, active, extras, self.safety, run_one, self.log,
                                      item_count=len(codes), session=session)
                self.root.after(0, self._reset_controls)
                self.root.after(0, lambda: self._on_operation_done(title, res))
            except Exception as e:
                err_msg = str(e)
                self.log(f"Error during {'ignore' if ignoring else 'un-ignore'} update: {err_msg}", "error")
                self.root.after(0, self._reset_controls)
                self.root.after(0, lambda m=err_msg: self._on_operation_error(title, m))
            finally:
                self.root.after(0, self._reset_controls)
                self.root.after(0, self._check_active_checkpoint)

        threading.Thread(target=worker, daemon=True).start()

    def _fetch_ignored_caches(self):
        if not self.client.ensure_valid_session():
            messagebox.showwarning(tr("Session invalid"), tr("Please log in first to fetch ignored caches."), parent=self.root)
            return

        self.log("Fetching ignored cache list from Geocaching.com...", "info")

        def worker():
            try:
                codes = self.client.get_ignored_cache_codes()
                if codes:
                    def update_ui():
                        self.txt_ignore_codes.delete("1.0", "end")
                        self.txt_ignore_codes.insert("1.0", " ".join(sorted(codes)))
                        self.log(f"Loaded {len(codes)} ignored cache(s) into editor.", "success")
                    self.root.after(0, update_ui)
                else:
                    self.root.after(0, lambda: self.log("No ignored caches found on your account.", "warning"))
            except Exception as e:
                err_msg = str(e)
                self.root.after(0, lambda m=err_msg: self.log(f"Error fetching ignored caches: {m}", "error"))

        threading.Thread(target=worker, daemon=True).start()

    # --------------------------------------------------------------------------
    # Application Auto-Updater Handlers
    # --------------------------------------------------------------------------

    def _on_update_mode_changed(self):
        on = bool(self.var_auto_update.get())
        if on:
            self.config.updates.auto_check = True          # installing needs the check at startup
        self.config.updates.auto_install = on
        self.config.updates.last_auto_target = ""            # a new choice gets a fresh try
        self.config_mgr.save()

    def _auto_update_on_startup(self):
        """Update mode 'install': look for a newer release BEFORE the window opens and, when there is one, install it
        and restart, so the program that opens is already the newest. Any problem (no network, no write permission,
        download error) only leaves a note in the console and the app starts as it is. A version is tried once only, so
        a failing update can never restart the app in a loop."""
        upd = self.config.updates
        if not (upd.auto_check and upd.auto_install) or os.environ.get("GC_AUTOLOGGER_SELFTEST"):
            return
        splash = ctk.CTkToplevel(self.root)
        splash.title(tr("GC Autologger"))
        splash.geometry("380x110")
        splash.resizable(False, False)
        lbl = ctk.CTkLabel(splash, text=tr("Checking for updates..."), font=ctk.CTkFont(size=14, weight="bold"))
        lbl.pack(pady=(20, 8))
        bar = ctk.CTkProgressBar(splash, width=300, mode="indeterminate")
        bar.pack()
        bar.start()
        try:
            splash.update_idletasks()
            x = (splash.winfo_screenwidth() - 380) // 2
            y = (splash.winfo_screenheight() - 110) // 3
            splash.geometry(f"+{x}+{y}")
        except Exception:
            pass

        def pump_until(box: dict, limit: float) -> bool:
            end = time.time() + limit
            while "done" not in box and time.time() < end:
                try:
                    splash.update()
                except Exception:
                    return False
                time.sleep(0.02)
            return "done" in box

        def close():
            try:
                splash.destroy()
            except Exception:
                pass

        found: dict = {}
        def check():
            found["info"], found["err"] = updater.check_for_updates(APP_VERSION, timeout=6)
            found["done"] = True
        threading.Thread(target=check, daemon=True).start()
        info = found.get("info") if pump_until(found, 9) else None
        if not info or not info.is_newer:
            close()
            if found.get("err"):
                self._startup_notes.append((f"Automatic update: could not check for a new version ({found['err']}).", "warning"))
            return
        if upd.last_auto_target == info.version:
            close()
            self._startup_notes.append((f"Automatic update to v{info.version} was already tried and did not take effect; "
                                        f"update it by hand in 'Config & accounts'.", "warning"))
            return
        upd.last_auto_target = info.version
        self.config_mgr.save()

        lbl.configure(text=tr("Installing version {version}...", version=info.version))
        bar.stop()
        bar.configure(mode="determinate")
        bar.set(0)
        state = {"pct": 0.0}
        result: dict = {}
        def install():
            ok, msg = updater.perform_update(info, progress_callback=lambda pct, m: state.update(pct=pct))
            result["ok"], result["msg"], result["done"] = ok, msg, True
        threading.Thread(target=install, daemon=True).start()
        end = time.time() + 600
        while "done" not in result and time.time() < end:
            try:
                bar.set(max(0.0, min(1.0, state["pct"] / 100.0)))
                splash.update()
            except Exception:
                break
            time.sleep(0.03)
        close()
        if result.get("ok"):
            updater.restart_application()                  # exits this process; the newest version starts
            return
        self._startup_notes.append((f"Automatic update to v{info.version} failed: {result.get('msg', 'no answer')}", "warning"))

    def _start_background_update_check(self, silent: bool = True):
        if self._is_checking_updates or self._is_installing_update:
            return
        self._is_checking_updates = True
        if not silent and hasattr(self, "btn_check_updates"):
            self.btn_check_updates.configure(state="disabled", text=tr("Checking GitHub..."))
            self.lbl_update_status.configure(text=tr("Connecting to GitHub..."), text_color=theme.TEXT_MUTED)

        def _worker():
            info, err = updater.check_for_updates(APP_VERSION)
            if hasattr(self, "root") and self.root:
                self.root.after(0, lambda: self._handle_update_check_result(info, err, silent))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_check_updates_clicked(self):
        self._start_background_update_check(silent=False)

    def _handle_update_check_result(self, info: Optional[ReleaseInfo], err: Optional[str], silent: bool):
        self._is_checking_updates = False
        if hasattr(self, "btn_check_updates"):
            self.btn_check_updates.configure(state="normal", text=tr("Check for updates now"))

        if err:
            if not silent and hasattr(self, "lbl_update_status"):
                self.lbl_update_status.configure(text=f"{err}", text_color=theme.ACCENT_RED)
            return

        if not info:
            if not silent and hasattr(self, "lbl_update_status"):
                self.lbl_update_status.configure(text=tr("No release info found on GitHub."), text_color=theme.ACCENT_RED)
            return

        self._latest_release = info

        if info.is_newer:
            if hasattr(self, "lbl_update_status"):
                self.lbl_update_status.configure(
                    text=tr("Update available: v{version} (released {published_at})", version=info.version, published_at=info.published_at),
                    text_color=("#23474b", "#38bdf8")
                )

            if hasattr(self, "frame_update_available"):
                self.lbl_update_title.configure(text=tr("New version available: v{version} ({title})", version=info.version, title=info.title))
                details_text = tr("Released on: {date}", date=info.published_at) + "\n\n"
                if info.body:
                    preview_lines = info.body.strip().split("\n")[:4]
                    details_text += "\n".join(preview_lines)
                    if len(info.body.strip().split("\n")) > 4:
                        details_text += "\n..."
                self.lbl_update_details.configure(text=details_text)

                self.btn_install_update.pack(side="left", padx=(0, 8))
                self.btn_install_update.configure(state="normal", text=tr("Download and install update"))
                self.btn_restart_app.pack_forget()
                self.frame_update_progress.pack_forget()
                self.frame_update_available.pack(fill="x", padx=4, pady=(8, 4))

            self.log(f"A newer version of GC Autologger (v{info.version}) is available. Check 'Config & accounts' to update.", "info")
        else:
            if hasattr(self, "lbl_update_status"):
                self.lbl_update_status.configure(
                    text=tr("Application is up to date (v{APP_VERSION}).", APP_VERSION=APP_VERSION),
                    text_color=theme.ACCENT_GREEN
                )
            if hasattr(self, "frame_update_available"):
                self.frame_update_available.pack_forget()

    def _open_release_notes_url(self):
        if self._latest_release and self._latest_release.html_url:
            webbrowser.open(self._latest_release.html_url)
        else:
            webbrowser.open(f"https://github.com/{updater.GITHUB_REPO}/releases")

    def _on_install_update_clicked(self):
        if not self._latest_release or self._is_installing_update:
            return
        self._is_installing_update = True
        self.btn_install_update.configure(state="disabled", text=tr("Preparing..."))
        self.frame_update_progress.pack(fill="x", pady=(8, 2))
        self.progress_bar_update.set(0)
        self.lbl_update_progress.configure(text=tr("Starting download from GitHub..."), text_color=("#2d241a", "#e2e8f0"))

        def _progress_cb(pct: float, msg: str):
            if hasattr(self, "root") and self.root:
                self.root.after(0, lambda: self._update_install_progress(pct, msg))

        def _worker():
            success, msg = updater.perform_update(self._latest_release, progress_callback=_progress_cb)
            if hasattr(self, "root") and self.root:
                self.root.after(0, lambda: self._handle_install_complete(success, msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _update_install_progress(self, pct: float, msg: str):
        if hasattr(self, "progress_bar_update"):
            self.progress_bar_update.set(max(0.0, min(1.0, pct / 100.0)))
        if hasattr(self, "lbl_update_progress"):
            self.lbl_update_progress.configure(text=msg)

    def _handle_install_complete(self, success: bool, msg: str):
        self._is_installing_update = False
        if success:
            if hasattr(self, "lbl_update_progress"):
                self.lbl_update_progress.configure(text=f"{msg}", text_color=("#3a5b1d", "#4ade80"))
            if hasattr(self, "progress_bar_update"):
                self.progress_bar_update.set(1.0)
            if hasattr(self, "btn_install_update"):
                self.btn_install_update.pack_forget()
            if hasattr(self, "btn_restart_app"):
                self.btn_restart_app.pack(side="left", padx=(0, 8))
            self.log(f"{msg}", "success")
        else:
            if hasattr(self, "lbl_update_progress"):
                self.lbl_update_progress.configure(text=f"{msg}", text_color=theme.ACCENT_RED)
            if hasattr(self, "btn_install_update"):
                self.btn_install_update.configure(state="normal", text=tr("Retry update"))
            self.log(f"{msg}", "error")

    def _on_restart_app_clicked(self):
        updater.restart_application()

    # --------------------------------------------------------------------------
    # Settings / Config Tab Handlers
    # --------------------------------------------------------------------------

    def _on_add_account(self):
        u = self.new_acc_user.get().strip()
        p = self.new_acc_pwd.get().strip()
        if not u:
            messagebox.showwarning(tr("Account"), tr("Username is required."), parent=self.root)
            return
        is_first = len(self.config.accounts) == 0
        self.config_mgr.add_or_update_account(u, p, is_default=is_first)
        self.new_acc_user.delete(0, "end")
        self.new_acc_pwd.delete(0, "end")
        self._refresh_accounts_view()
        self._refresh_header_combo()
        self.log(f"Account '{u}' added to config.", "success")

    def _on_delete_account(self, acc_id: str):
        if messagebox.askyesno(tr("Delete account"), tr("Remove this account from configuration?"), parent=self.root):
            acc = self.config_mgr.get_account_by_id(acc_id)
            if acc and hasattr(self, "client"):
                self.client.clear_cookies(acc.username)
            self.config_mgr.remove_account(acc_id)
            self._refresh_accounts_view()
            self._refresh_header_combo()

    def _on_set_default_account(self, acc_id: str):
        for a in self.config.accounts:
            a.is_default = (a.id == acc_id)
        self.config_mgr.save()
        self._refresh_accounts_view()
        self._refresh_header_combo()

    def _active_username(self) -> str:
        """Account the app is working as (header combo), used to leave it out of the 'also for accounts' pickers."""
        user = getattr(self.client, "logged_in_username", "") if getattr(self, "client", None) else ""
        return user or (self.acc_combo.get() if hasattr(self, "acc_combo") else "")

    def _drafts_source_account(self):
        """The account whose drafts are sent (None = the active account's own drafts). Never saved."""
        label = self.combo_drafts_source.get() if hasattr(self, "combo_drafts_source") else ""
        if not label or label == tr("This account"):
            return None
        acc = self.config_mgr.get_account_by_username(label)
        return acc if acc and acc.password and acc.username.lower() != self._active_username().lower() else None

    def _update_drafts_source_hint(self):
        src_acc = self._drafts_source_account()
        if src_acc:
            text = tr("The drafts of {source} are logged by {active}, with their photos. "
                      "The drafts stay in {source}; nothing is deleted there.",
                      source=src_acc.username, active=self._active_username())
        else:
            text = tr("Drafts are loaded from your Geocaching.com account.")
        self.lbl_drafts_hint.configure(text=text)
        if src_acc:
            if not self.chk_delete_drafts.winfo_manager():
                self.chk_delete_drafts.pack(pady=(10, 0))
        else:
            self.var_delete_drafts.set(False)
            self.chk_delete_drafts.pack_forget()

    def _refresh_drafts_source(self, active: str):
        others = [a.username for a in self.config.accounts if a.password and a.username.lower() != (active or "").lower()]
        own = tr("This account")
        cur = self.combo_drafts_source.get()
        self.combo_drafts_source.configure(values=[own] + others)
        self.combo_drafts_source.set(cur if cur in others else own)
        self._update_drafts_source_hint()

    def _refresh_account_pickers(self, active: Optional[str] = None):
        active = active if active is not None else self._active_username()
        if hasattr(self, "combo_drafts_source"):
            self._refresh_drafts_source(active)
        for name in ("picker_coords_accounts", "picker_ignore_accounts"):
            picker = getattr(self, name, None)
            if picker is not None:
                picker.refresh(self.config.accounts, active)

    def _extra_accounts(self, picker: "AccountPicker") -> list:
        """Accounts ticked in a picker (never the active one)."""
        active = self._active_username().lower()
        accounts = [self.config_mgr.get_account_by_username(n) for n in picker.selected()]
        return [a for a in accounts if a and a.username.lower() != active]

    def _accounts_confirm_text(self, extras: list) -> str:
        if not extras:
            return ""
        names = ", ".join([self._active_username()] + [a.username for a in extras])
        return "\n\n" + tr("Accounts: {names}", names=names)

    def _refresh_header_combo(self):
        accs_with_pwd = [a for a in self.config.accounts if a.password]
        if accs_with_pwd:
            names = [a.username for a in accs_with_pwd]
        else:
            names = [a.username for a in self.config.accounts] or [tr("No accounts")]
        cur = self.acc_combo.get() if hasattr(self, "acc_combo") else ""
        self.acc_combo.configure(values=names)
        if cur in names:
            self.acc_combo.set(cur)
        else:
            def_acc = self.config_mgr.get_default_account()
            if def_acc and def_acc.username in names:
                self.acc_combo.set(def_acc.username)
            elif names:
                self.acc_combo.set(names[0])
        self._refresh_account_pickers(self.acc_combo.get())

    def _refresh_templates_view(self):
        for widget in self.tmpl_display_frame.winfo_children():
            widget.destroy()

        self._tmpl_drag.reset()

        if not self.config.log_templates:
            ctk.CTkLabel(self.tmpl_display_frame, text=tr("No templates configured. Add one below."), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=4)
            return

        total = len(self.config.log_templates)
        for idx, tmpl in enumerate(self.config.log_templates):
            row = ctk.CTkFrame(self.tmpl_display_frame, fg_color=theme.CARD_BG, corner_radius=6, border_width=1, border_color=theme.CARD_BORDER)
            row.pack(fill="x", pady=2)

            # Drag handle
            drag_handle = ctk.CTkLabel(row, text=" ☰ ", font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT_MUTED, cursor="fleur")
            drag_handle.pack(side="left", padx=(8, 4))

            display_snip = tmpl.replace("\n", " ").strip()
            if len(display_snip) > 55:
                display_snip = display_snip[:52] + "..."

            lbl = ctk.CTkLabel(row, text=display_snip, font=ctk.CTkFont(weight="bold"))
            lbl.pack(side="left", padx=6, pady=6)

            self._tmpl_drag.add_row(row, idx, drag_handle, lbl)

            del_btn = ctk.CTkButton(
                row,
                text=tr("Delete"),
                width=65,
                height=26,
                fg_color=theme.ACCENT_RED,
                hover_color=theme.ACCENT_RED_HOVER,
                command=lambda t_idx=idx: self._on_delete_template(t_idx)
            )
            del_btn.pack(side="right", padx=4)

            edit_btn = ctk.CTkButton(
                row,
                text=tr("Edit"),
                width=55,
                height=26,
                fg_color=theme.ACCENT_BLUE,
                hover_color=theme.ACCENT_BLUE_HOVER,
                command=lambda t_idx=idx: self._on_edit_template(t_idx)
            )
            edit_btn.pack(side="right", padx=4)

    def _move_template(self, src_idx: int, target_idx: int):
        tmpl = self.config.log_templates.pop(src_idx)
        self.config.log_templates.insert(target_idx, tmpl)
        self.config_mgr.save()
        self._refresh_templates_view()
        self._update_combo_template_values()
        self.log("Moved template.", "info")

    def _update_combo_template_values(self):
        if hasattr(self, "combo_template"):
            mode = self.logger_mode_var.get() if hasattr(self, "logger_mode_var") else "CREATE"
            if mode in ("EDIT", "DRAFTS"):
                self.combo_template.configure(values=[self.KEEP_ORIGINAL] + self.config.log_templates)
            else:
                self.combo_template.configure(values=self.config.log_templates)

    def _on_edit_template(self, index: int):
        if not (0 <= index < len(self.config.log_templates)):
            return

        current_val = self.config.log_templates[index]

        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Edit template"))
        dialog.geometry("450x300")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        self._center_toplevel(dialog, 450, 300)

        ctk.CTkLabel(dialog, text=tr("Edit template"), font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(14, 8))

        txt_tmpl = ctk.CTkTextbox(dialog, height=150, wrap="word")
        txt_tmpl.pack(fill="both", expand=True, padx=20, pady=4)
        txt_tmpl.insert("1.0", current_val)

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=12)

        def save():
            new_text = txt_tmpl.get("1.0", "end").strip()
            if not new_text:
                messagebox.showwarning(tr("Log template"), tr("Template text cannot be empty."), parent=dialog)
                return
            self.config.log_templates[index] = new_text
            self.config_mgr.save()
            self._refresh_templates_view()
            self._update_combo_template_values()
            self.log("Updated template.", "success")
            dialog.destroy()

        ctk.CTkButton(btn_box, text=tr("Save"), width=100, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=save).pack(side="left", padx=6)
        ctk.CTkButton(btn_box, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=6)

    def _on_add_template(self):
        t = self.new_tmpl_entry.get().strip()
        if not t:
            messagebox.showwarning(tr("Log template"), tr("Template text cannot be empty."), parent=self.root)
            return
        if t in self.config.log_templates:
            messagebox.showwarning(tr("Log template"), tr("This template already exists."), parent=self.root)
            return
        self.config.log_templates.append(t)
        self.config_mgr.save()
        self.new_tmpl_entry.delete(0, "end")
        self._refresh_templates_view()
        self._update_combo_template_values()
        self.log("Added log template.", "success")

    def _on_delete_template(self, index: int):
        if 0 <= index < len(self.config.log_templates):
            tmpl_text = self.config.log_templates[index]
            display_snip = (tmpl_text[:40] + "...") if len(tmpl_text) > 40 else tmpl_text
            if messagebox.askyesno(tr("Delete template"), tr("Remove this template?\n\"{display_snip}\"", display_snip=display_snip), parent=self.root):
                self.config.log_templates.pop(index)
                if not self.config.log_templates:
                    self.config.log_templates = ["TFTC."]
                self.config_mgr.save()
                self._refresh_templates_view()
                self._update_combo_template_values()
                self.log("Removed template.", "info")

    # --------------------------------------------------------------------------
    # Answer Templates Management
    # --------------------------------------------------------------------------

    def _refresh_answer_templates_view(self):
        if not hasattr(self, "ans_tmpl_display_frame"):
            return
        for widget in self.ans_tmpl_display_frame.winfo_children():
            widget.destroy()

        self._ans_tmpl_drag.reset()

        if not self.config.answer_templates:
            ctk.CTkLabel(self.ans_tmpl_display_frame, text=tr("No answer templates configured. Add one below."), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=4)
            return

        for idx, tmpl in enumerate(self.config.answer_templates):
            row = ctk.CTkFrame(self.ans_tmpl_display_frame, fg_color=theme.CARD_BG, corner_radius=6, border_width=1, border_color=theme.CARD_BORDER)
            row.pack(fill="x", pady=2)

            # Drag handle
            drag_handle = ctk.CTkLabel(row, text=" ☰ ", font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT_MUTED, cursor="fleur")
            drag_handle.pack(side="left", padx=(8, 4))

            display_snip = tmpl.text.replace("\n", " ").strip()
            if len(display_snip) > 42:
                display_snip = display_snip[:39] + "..."

            lbl_name = ctk.CTkLabel(row, text=tmpl.name, font=ctk.CTkFont(weight="bold"))
            lbl_name.pack(side="left", padx=(4, 4), pady=6)

            if self.config.ai_features and getattr(tmpl, "ai_prompt", ""):
                lbl_badge = ctk.CTkLabel(row, text=f"[{tmpl.ai_prompt}]", font=ctk.CTkFont(size=11, weight="bold"), text_color=theme.ACCENT_BLUE)
                lbl_badge.pack(side="left", padx=4, pady=6)

            lbl_preview = ctk.CTkLabel(row, text=f"({display_snip})", font=ctk.CTkFont(size=11), text_color=theme.TEXT_MUTED)
            lbl_preview.pack(side="left", padx=4, pady=6)

            self._ans_tmpl_drag.add_row(row, idx, drag_handle, lbl_name)

            del_btn = ctk.CTkButton(
                row,
                text=tr("Delete"),
                width=65,
                height=26,
                fg_color=theme.ACCENT_RED,
                hover_color=theme.ACCENT_RED_HOVER,
                command=lambda t_idx=idx: self._on_delete_answer_template(t_idx)
            )
            del_btn.pack(side="right", padx=4)

            edit_btn = ctk.CTkButton(
                row,
                text=tr("Edit"),
                width=55,
                height=26,
                fg_color=theme.ACCENT_BLUE,
                hover_color=theme.ACCENT_BLUE_HOVER,
                command=lambda t_idx=idx: self._on_edit_answer_template(t_idx)
            )
            edit_btn.pack(side="right", padx=4)

    def _move_answer_template(self, src_idx: int, target_idx: int):
        tmpl = self.config.answer_templates.pop(src_idx)
        self.config.answer_templates.insert(target_idx, tmpl)
        self.config_mgr.save()
        self._refresh_answer_templates_view()
        self.log(f"Moved answer template '{tmpl.name}'.", "info")

    def _on_add_answer_template(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Add Answer Template"))
        dialog.geometry("520x500")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_toplevel(dialog, 520, 500)

        ctk.CTkLabel(dialog, text=tr("Add Answer Template"), font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(14, 8))

        ctk.CTkLabel(dialog, text=tr("Template Name (e.g. Solo, S partou, Deutsch):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        entry_name = ctk.CTkEntry(dialog, placeholder_text=tr("e.g. S partou"))
        entry_name.pack(fill="x", padx=20, pady=(0, 6))

        combo_ai_prompt = None
        if self.config.ai_features:
            ctk.CTkLabel(dialog, text=tr("Assigned AI System Prompt (optional):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
            sp_names = [tr("(Default / First prompt)")] + [sp.name for sp in self.config.ai.system_prompts]
            combo_ai_prompt = ctk.CTkComboBox(dialog, values=sp_names, width=280)
            combo_ai_prompt.set(sp_names[0])
            combo_ai_prompt.pack(anchor="w", padx=20, pady=(0, 6))

        ctk.CTkLabel(dialog, text=tr("Opening of the message ({gccode}, {cachename}; empty = none):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        entry_intro = ctk.CTkEntry(dialog)
        entry_intro.insert(0, DEFAULT_ANSWER_INTRO)
        entry_intro.pack(fill="x", padx=20, pady=(0, 6))

        ctk.CTkLabel(dialog, text=tr("Template Text (use [...] for answers, {username} for username):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        txt_tmpl = ctk.CTkTextbox(dialog, height=120, wrap="word")
        txt_tmpl.pack(fill="both", expand=True, padx=20, pady=2)
        default_tmpl_text = "Ahoj, zasílám odpovědi na otázky z listingu:\n[...]\n\nDíky za keš!\n{username}"
        txt_tmpl.insert("1.0", default_tmpl_text)

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=12)

        def save():
            name = entry_name.get().strip()
            text = txt_tmpl.get("1.0", "end").strip()
            if not name:
                messagebox.showwarning(tr("Answer Template"), tr("Template name cannot be empty."), parent=dialog)
                return
            if not text:
                messagebox.showwarning(tr("Answer Template"), tr("Template text cannot be empty."), parent=dialog)
                return
            if any(t.name.lower() == name.lower() for t in self.config.answer_templates):
                messagebox.showwarning(tr("Answer Template"), tr("A template named '{name}' already exists.", name=name), parent=dialog)
                return

            if "[...]" not in text and "{answers}" not in text:
                text = f"{text}\n\n[...]"

            sel_sp = combo_ai_prompt.get().strip() if combo_ai_prompt is not None else ""
            assigned_sp = "" if sel_sp.startswith("(") else sel_sp

            new_tmpl = AnswerTemplate(name=name, text=text, ai_prompt=assigned_sp, intro=entry_intro.get())
            self.config.answer_templates.append(new_tmpl)
            self.config_mgr.save()
            self._refresh_answer_templates_view()
            self.log(f"Added answer template '{name}'.", "success")
            dialog.destroy()

        ctk.CTkButton(btn_box, text=tr("Save"), width=100, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=save).pack(side="left", padx=6)
        ctk.CTkButton(btn_box, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=6)

    def _on_edit_answer_template(self, index: int):
        if not (0 <= index < len(self.config.answer_templates)):
            return

        tmpl = self.config.answer_templates[index]

        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Edit Answer Template"))
        dialog.geometry("520x500")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_toplevel(dialog, 520, 500)

        ctk.CTkLabel(dialog, text=tr("Edit Template '{name}'", name=tmpl.name), font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(14, 8))

        ctk.CTkLabel(dialog, text=tr("Template Name:"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        entry_name = ctk.CTkEntry(dialog)
        entry_name.insert(0, tmpl.name)
        entry_name.pack(fill="x", padx=20, pady=(0, 6))

        combo_ai_prompt = None
        if self.config.ai_features:
            ctk.CTkLabel(dialog, text=tr("Assigned AI System Prompt (optional):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
            sp_names = [tr("(Default / First prompt)")] + [sp.name for sp in self.config.ai.system_prompts]
            combo_ai_prompt = ctk.CTkComboBox(dialog, values=sp_names, width=280)
            curr_p = tmpl.ai_prompt if tmpl.ai_prompt in [sp.name for sp in self.config.ai.system_prompts] else sp_names[0]
            combo_ai_prompt.set(curr_p)
            combo_ai_prompt.pack(anchor="w", padx=20, pady=(0, 6))

        ctk.CTkLabel(dialog, text=tr("Opening of the message ({gccode}, {cachename}; empty = none):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        entry_intro = ctk.CTkEntry(dialog)
        entry_intro.insert(0, tmpl.intro)
        entry_intro.pack(fill="x", padx=20, pady=(0, 6))

        ctk.CTkLabel(dialog, text=tr("Template Text (use [...] for answers, {username} for username):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        txt_tmpl = ctk.CTkTextbox(dialog, height=120, wrap="word")
        txt_tmpl.pack(fill="both", expand=True, padx=20, pady=2)
        txt_tmpl.insert("1.0", tmpl.text)

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=12)

        def save():
            name = entry_name.get().strip()
            text = txt_tmpl.get("1.0", "end").strip()
            if not name:
                messagebox.showwarning(tr("Answer Template"), tr("Template name cannot be empty."), parent=dialog)
                return
            if not text:
                messagebox.showwarning(tr("Answer Template"), tr("Template text cannot be empty."), parent=dialog)
                return

            if "[...]" not in text and "{answers}" not in text:
                text = f"{text}\n\n[...]"

            # with AI switched off the selector is hidden: keep the prompt that was assigned before
            sel_sp = combo_ai_prompt.get().strip() if combo_ai_prompt is not None else tmpl.ai_prompt
            assigned_sp = "" if sel_sp.startswith("(") else sel_sp

            self.config.answer_templates[index].name = name
            self.config.answer_templates[index].text = text
            self.config.answer_templates[index].ai_prompt = assigned_sp
            self.config.answer_templates[index].intro = entry_intro.get()
            self.config_mgr.save()
            self._refresh_answer_templates_view()
            self.log(f"Updated answer template '{name}'.", "success")
            dialog.destroy()

        ctk.CTkButton(btn_box, text=tr("Save"), width=100, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=save).pack(side="left", padx=6)
        ctk.CTkButton(btn_box, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=6)

    def _on_delete_answer_template(self, index: int):
        if 0 <= index < len(self.config.answer_templates):
            if len(self.config.answer_templates) <= 1:
                messagebox.showwarning(tr("Answer Template"), tr("You must keep at least one answer template configured."), parent=self.root)
                return
            tmpl = self.config.answer_templates[index]
            if messagebox.askyesno(tr("Delete template"), tr("Remove answer template '{name}'?", name=tmpl.name), parent=self.root):
                self.config.answer_templates.pop(index)
                self.config_mgr.save()
                self._refresh_answer_templates_view()
                self.log(f"Removed answer template '{tmpl.name}'.", "info")

    # --------------------------------------------------------------------------
    # AI System Prompts Management
    # --------------------------------------------------------------------------

    def _refresh_sys_prompts_view(self):
        if not hasattr(self, "sys_prompt_display_frame"):
            return
        for widget in self.sys_prompt_display_frame.winfo_children():
            widget.destroy()

        self._sys_prompt_drag.reset()

        if not self.config.ai.system_prompts:
            ctk.CTkLabel(self.sys_prompt_display_frame, text=tr("No system prompts configured. Click 'Reset to defaults'."), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=4)
            return

        for idx, sp in enumerate(self.config.ai.system_prompts):
            row = ctk.CTkFrame(self.sys_prompt_display_frame, fg_color=theme.CARD_BG, corner_radius=6, border_width=1, border_color=theme.CARD_BORDER)
            row.pack(fill="x", pady=2)

            # Drag handle
            drag_handle = ctk.CTkLabel(row, text=" ☰ ", font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT_MUTED, cursor="fleur")
            drag_handle.pack(side="left", padx=(8, 4))

            display_snip = sp.prompt.replace("\n", " ").strip()
            if len(display_snip) > 55:
                display_snip = display_snip[:52] + "..."

            lbl_name = ctk.CTkLabel(row, text=sp.name, font=ctk.CTkFont(weight="bold"))
            lbl_name.pack(side="left", padx=(4, 4), pady=6)

            lbl_preview = ctk.CTkLabel(row, text=f"({display_snip})", font=ctk.CTkFont(size=11), text_color=theme.TEXT_MUTED)
            lbl_preview.pack(side="left", padx=4, pady=6)

            self._sys_prompt_drag.add_row(row, idx, drag_handle, lbl_name)

            del_btn = ctk.CTkButton(
                row,
                text=tr("Delete"),
                width=65,
                height=26,
                fg_color=theme.ACCENT_RED,
                hover_color=theme.ACCENT_RED_HOVER,
                command=lambda p_idx=idx: self._on_delete_system_prompt(p_idx)
            )
            del_btn.pack(side="right", padx=4)

            edit_btn = ctk.CTkButton(
                row,
                text=tr("Edit"),
                width=55,
                height=26,
                fg_color=theme.ACCENT_BLUE,
                hover_color=theme.ACCENT_BLUE_HOVER,
                command=lambda p_idx=idx: self._on_edit_system_prompt(p_idx)
            )
            edit_btn.pack(side="right", padx=4)

    def _move_system_prompt(self, src_idx: int, target_idx: int):
        sp = self.config.ai.system_prompts.pop(src_idx)
        self.config.ai.system_prompts.insert(target_idx, sp)
        self.config_mgr.save()
        self._refresh_sys_prompts_view()
        self.log(f"Moved system prompt '{sp.name}'.", "info")

    def _on_add_system_prompt(self):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Add AI System Prompt"))
        dialog.geometry("540x440")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_toplevel(dialog, 540, 440)

        ctk.CTkLabel(dialog, text=tr("Add AI System Prompt"), font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(14, 8))

        ctk.CTkLabel(dialog, text=tr("Prompt Name (e.g. 🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch, Custom):"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        entry_name = ctk.CTkEntry(dialog, placeholder_text=tr("e.g. 🇫🇷 Français"))
        entry_name.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkLabel(dialog, text=tr("System Prompt Text:"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        txt_prompt = ctk.CTkTextbox(dialog, height=180, wrap="word")
        txt_prompt.pack(fill="both", expand=True, padx=20, pady=2)

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=12)

        def save():
            name = entry_name.get().strip()
            prompt = txt_prompt.get("1.0", "end").strip()
            if not name:
                messagebox.showwarning(tr("System Prompt"), tr("Prompt name cannot be empty."), parent=dialog)
                return
            if not prompt:
                messagebox.showwarning(tr("System Prompt"), tr("Prompt text cannot be empty."), parent=dialog)
                return
            if any(p.name.lower() == name.lower() for p in self.config.ai.system_prompts):
                messagebox.showwarning(tr("System Prompt"), tr("A prompt named '{name}' already exists.", name=name), parent=dialog)
                return

            new_sp = SystemPromptConfig(name=name, prompt=prompt)
            self.config.ai.system_prompts.append(new_sp)
            self.config_mgr.save()
            self._refresh_sys_prompts_view()
            self.log(f"Added system prompt '{name}'.", "success")
            dialog.destroy()

        ctk.CTkButton(btn_box, text=tr("Save"), width=100, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=save).pack(side="left", padx=6)
        ctk.CTkButton(btn_box, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=6)

    def _on_edit_system_prompt(self, index: int):
        if not (0 <= index < len(self.config.ai.system_prompts)):
            return
        sp = self.config.ai.system_prompts[index]

        dialog = ctk.CTkToplevel(self.root)
        dialog.title(tr("Edit System Prompt"))
        dialog.geometry("540x440")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_toplevel(dialog, 540, 440)

        ctk.CTkLabel(dialog, text=tr("Edit Prompt '{name}'", name=sp.name), font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(14, 8))

        ctk.CTkLabel(dialog, text=tr("Prompt Name:"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        entry_name = ctk.CTkEntry(dialog)
        entry_name.insert(0, sp.name)
        entry_name.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkLabel(dialog, text=tr("System Prompt Text:"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(4, 2))
        txt_prompt = ctk.CTkTextbox(dialog, height=180, wrap="word")
        txt_prompt.pack(fill="both", expand=True, padx=20, pady=2)
        txt_prompt.insert("1.0", sp.prompt)

        btn_box = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_box.pack(pady=12)

        def save():
            name = entry_name.get().strip()
            prompt = txt_prompt.get("1.0", "end").strip()
            if not name:
                messagebox.showwarning(tr("System Prompt"), tr("Prompt name cannot be empty."), parent=dialog)
                return
            if not prompt:
                messagebox.showwarning(tr("System Prompt"), tr("Prompt text cannot be empty."), parent=dialog)
                return

            self.config.ai.system_prompts[index].name = name
            self.config.ai.system_prompts[index].prompt = prompt
            self.config_mgr.save()
            self._refresh_sys_prompts_view()
            self.log(f"Updated system prompt '{name}'.", "success")
            dialog.destroy()

        ctk.CTkButton(btn_box, text=tr("Save"), width=100, fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=save).pack(side="left", padx=6)
        ctk.CTkButton(btn_box, text=tr("Cancel"), width=80, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, command=dialog.destroy).pack(side="left", padx=6)

    def _on_delete_system_prompt(self, index: int):
        if 0 <= index < len(self.config.ai.system_prompts):
            if len(self.config.ai.system_prompts) <= 1:
                messagebox.showwarning(tr("System Prompt"), tr("You must keep at least one system prompt configured."), parent=self.root)
                return
            sp = self.config.ai.system_prompts[index]
            if messagebox.askyesno(tr("Delete prompt"), tr("Remove system prompt '{name}'?", name=sp.name), parent=self.root):
                self.config.ai.system_prompts.pop(index)
                self.config_mgr.save()
                self._refresh_sys_prompts_view()
                self.log(f"Removed system prompt '{sp.name}'.", "info")

    def _on_reset_system_prompts(self):
        if messagebox.askyesno(tr("Reset prompts"), tr("Reset all system prompts to default (🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch)?"), parent=self.root):
            self.config.ai.system_prompts = get_default_system_prompts()
            self.config_mgr.save()
            self._refresh_sys_prompts_view()
            self.log("Reset system prompts to defaults.", "info")

    def _set_button_svg(self, btn, name: str, size: int = 18, colour: str = "#e5e7eb"):
        """Vector icon (assets/icons/<name>.svg) on a button; sharp on retina through the native loader on macOS."""
        try:
            polys = load_svg(os.path.join(get_bundle_dir(), "assets", "icons", f"{name}.svg"), colour)
            pil = render_pil(polys, size * 4)
            img = ctk.CTkImage(light_image=pil, dark_image=pil, size=(size, size))
            btn.configure(image=img, compound="left")
            refs = self.__dict__.setdefault("_btn_icon_refs", [])      # keep the images alive
            refs.append(img)
            if sys.platform == "darwin":
                try:
                    native = native_image(btn, polys, size)
                    btn._image_label.configure(image=native)
                    refs.append(native)
                except Exception:
                    pass
        except Exception:
            btn.configure(text=tr("Show") if name == "eye" else tr("Hide"), width=56)    # never leave the button without a label

    # ---- saved AI assistants -------------------------------------------------
    def _update_ai_hint(self):
        if not hasattr(self, "lbl_ai_hint"):
            return
        if self.config.active_profile().is_configured:
            self.lbl_ai_hint.pack_forget()
        else:
            self.lbl_ai_hint.configure(
                text=tr("The default assistant has no API key yet, so AI answers are off (the cache note is used instead). "
                     "Press Edit, choose the provider and paste Base URL, model and key (free keys: Groq, OpenRouter, "
                     "Google AI Studio). Press ? for step-by-step help."))
            self.lbl_ai_hint.pack(anchor="w", padx=12, pady=(0, 4), before=self.ai_hint_anchor)

    def _refresh_ai_profiles_view(self):
        if not hasattr(self, "ai_profiles_frame"):
            return
        for w in self.ai_profiles_frame.winfo_children():
            w.destroy()
        self._ai_drag.reset()
        active = self.config.active_profile().name
        for idx, prof in enumerate(self.config.ai_profiles):
            is_active = prof.name == active
            row = ctk.CTkFrame(self.ai_profiles_frame, fg_color=theme.CARD_BG, corner_radius=6,
                               border_width=1, border_color=theme.CARD_BORDER)
            row.pack(fill="x", pady=2)
            handle = ctk.CTkLabel(row, text=" ☰ ", font=ctk.CTkFont(size=14, weight="bold"),
                                  text_color=theme.TEXT_MUTED, cursor="fleur")
            handle.pack(side="left", padx=(8, 4))
            name = ctk.CTkLabel(row, text=tr("{name} (DEFAULT)", name=prof.name) if is_active else prof.name,
                                font=ctk.CTkFont(weight="bold"))
            name.pack(side="left", padx=(4, 4), pady=6)
            summary = ctk.CTkLabel(row, text=prof.model or tr("default model"),
                                   font=ctk.CTkFont(size=11), text_color=theme.TEXT_MUTED)
            summary.pack(side="left", padx=4, pady=6)
            if not prof.is_configured:
                ctk.CTkLabel(row, text=tr("no API key"), font=ctk.CTkFont(size=11),
                             text_color=theme.ACCENT_YELLOW).pack(side="left", padx=6)
            self._ai_drag.add_row(row, idx, handle)
            ctk.CTkButton(
                row, text=tr("Delete"), width=65, height=26, fg_color=theme.ACCENT_RED, hover_color=theme.ACCENT_RED_HOVER,
                state="normal" if len(self.config.ai_profiles) > 1 else "disabled",
                command=lambda i=idx: self._delete_ai_profile(i)).pack(side="right", padx=4)
            ctk.CTkButton(
                row, text=tr("Edit"), width=55, height=26, fg_color=theme.ACCENT_BLUE, hover_color=theme.ACCENT_BLUE_HOVER,
                command=lambda i=idx: self._edit_ai_profile(i)).pack(side="right", padx=4)
            if not is_active:
                ctk.CTkButton(
                    row, text=tr("Set default"), width=85, height=26,
                    command=lambda i=idx: self._select_ai_profile(i)).pack(side="right", padx=4)

    def _select_ai_profile(self, idx: int):
        """Use this assistant for AI answers."""
        if not (0 <= idx < len(self.config.ai_profiles)):
            return
        if self.config.ai_profiles[idx].name == self.config.active_profile().name:
            return
        self.config.sync_ai_to_profile()
        self.config.activate_ai_profile(self.config.ai_profiles[idx].name)
        self._refresh_ai_profiles_view()
        self._update_ai_hint()
        self.config_mgr.save()

    def _add_ai_profile(self):
        AiAssistantDialog(self, None, [p.name for p in self.config.ai_profiles],
                          lambda values: self._save_ai_profile(None, values))

    def _edit_ai_profile(self, idx: int):
        if not (0 <= idx < len(self.config.ai_profiles)):
            return
        others = [p.name for i, p in enumerate(self.config.ai_profiles) if i != idx]
        AiAssistantDialog(self, self.config.ai_profiles[idx], others,
                          lambda values: self._save_ai_profile(idx, values))

    def _save_ai_profile(self, idx: Optional[int], v: Dict[str, Any]):
        """Store the pop-up's values. A new assistant becomes the active one; edits keep the selection."""
        self.config.sync_ai_to_profile()
        if idx is None:
            prof = AiProfile()
            self.config.ai_profiles.append(prof)
        else:
            prof = self.config.ai_profiles[idx]
        was_active = idx is not None and prof.name == self.config.active_profile().name
        prof.name, prof.provider, prof.base_url = str(v["name"]), str(v["provider"]), str(v["base_url"])
        prof.model, prof.api_key, prof.thinking_budget = str(v["model"]), str(v["api_key"]), int(v["thinking_budget"])
        if idx is None or was_active:
            self.config.activate_ai_profile(prof.name)
        self._refresh_ai_profiles_view()
        self._update_ai_hint()
        self.config_mgr.save()
        self.log(f"AI assistant '{prof.name}' saved.", "success")

    def _delete_ai_profile(self, idx: int):
        if len(self.config.ai_profiles) <= 1 or not (0 <= idx < len(self.config.ai_profiles)):
            return
        prof = self.config.ai_profiles[idx]
        if not messagebox.askyesno(tr("Delete assistant"), tr("Delete the AI assistant '{name}' including its API key?", name=prof.name),
                                   parent=self.root):
            return
        was_active = prof.name == self.config.active_profile().name
        self.config.sync_ai_to_profile()
        self.config.ai_profiles.pop(idx)
        if was_active:
            self.config.activate_ai_profile(self.config.ai_profiles[0].name)
        self._refresh_ai_profiles_view()
        self._update_ai_hint()
        self.config_mgr.save()
        self.log(f"Deleted AI assistant '{prof.name}'.", "info")

    def _move_ai_profile(self, src_idx: int, target_idx: int):
        prof = self.config.ai_profiles.pop(src_idx)
        self.config.ai_profiles.insert(target_idx, prof)
        self._refresh_ai_profiles_view()
        self.config_mgr.save()
        self.log(f"Moved AI assistant '{prof.name}'.", "info")

    # --------------------------------------------------------------------------
    # Send Concepts & Answer Approval UI Actions
    # --------------------------------------------------------------------------

    def _on_worker_ask_answer(self, payload: Dict[str, Any], send_log: bool = True) -> Tuple[str, str, str]:
        """Worker thread: block until the answer window returns Send / Skip / Stop."""
        return self.answer_window.ask(payload, send_log)

    def _on_answer_pending(self, show: bool):
        """Banner above Start / Stop (like the resume banner): reopens the answer window while a request waits."""
        if show:
            aw = self.answer_window
            gc = aw.data.get("gccode", "")
            waiting_for_you = aw.pending and not aw.auto_running
            text = tr("Answer to owner pending: {gc}", gc=gc) if waiting_for_you else tr("Auto-sending answers to cache owners...")
            counter = aw.progress_text()
            left = aw.remaining()
            if counter and left is not None:
                counter += f" ({tr('{left} more to come', left=left)})"
            self.banner_answers.set_text(f"{text}   {counter}" if counter else text)
            if not self.banner_answers.winfo_ismapped():
                self.banner_answers.pack(fill="x", pady=6, padx=6, before=self.btn_log_start.master)
        else:
            self.banner_answers.pack_forget()

    def _show_logger_filter_bar(self, visible: bool):
        """Cache type icons under 'Log text' (label in column 0, icons start where the log text box starts)."""
        if visible:
            self.lbl_cache_types.grid(row=4, column=0, padx=10, pady=(10, 4), sticky="nw")
            self.filter_bar_logger.grid(row=4, column=1, padx=10, pady=(6, 8), sticky="w")
        else:
            self.lbl_cache_types.grid_remove()
            self.filter_bar_logger.grid_remove()

    def _new_filter_bar(self, parent, title: Optional[str] = None) -> CacheTypeFilterBar:
        """Create a type filter bar bound to the shared config.filters; all bars stay in sync."""
        bar = CacheTypeFilterBar(parent, self.config.filters, on_change=self._on_filter_bar_changed, title=title)
        self._filter_bars.append(bar)
        return bar

    def _on_filter_bar_changed(self):
        for bar in self._filter_bars:
            bar.refresh()
        self.config_mgr.save()
        if hasattr(self, "seg_answers"):
            self._update_answer_mode_ui()         # the Send answers row follows the EarthCache / Virtual icons

    def _on_coords_filter_changed(self):
        self.filter_bar_coords.refresh()
        self.config_mgr.save()
        self._apply_coords_filters()

    def _on_toggle_geodeep_notes(self):
        self.config.geodeep_notes.include_date = self.var_geodeep_date.get()
        self.config.geodeep_notes.include_drive_in = self.var_geodeep_drive_in.get()
        self.config.geodeep_notes.include_verified = self.var_geodeep_verified.get()
        self.config.geodeep_notes.include_notes = self.var_geodeep_notes.get()
        self.config_mgr.save()
        self.log(
            f"Geodeep notes settings updated: Date={self.config.geodeep_notes.include_date}, "
            f"DriveIn={self.config.geodeep_notes.include_drive_in}, "
            f"Verified={self.config.geodeep_notes.include_verified}, "
            f"Notes={self.config.geodeep_notes.include_notes}.",
            "info"
        )

    def _safety_entries(self):
        return (self.entry_min_delay, self.entry_max_delay, self.entry_breather_interval, self.entry_breather_dur)

    def _show_safety_values(self, values):
        for entry, value in zip(self._safety_entries(), values):
            entry.delete(0, "end")
            entry.insert(0, str(value))

    @staticmethod
    def _fit_wrap(label, margin: int = 44) -> None:
        """Wrap a description label at the width of its container, so narrow windows never clip the text."""
        parent = label.master

        def fit(_e=None) -> None:
            width = parent.winfo_width()
            if width > 1:
                label.configure(wraplength=max(200, width - margin))
        parent.bind("<Configure>", fit, add="+")
        fit()

    def _on_set_safety_defaults(self):
        self._show_safety_values(("0.7", "1.2", "50", "4.0"))
        self._apply_safety()
        self.log("Restored default safety pacing values.", "info")

    def _apply_safety(self, _event=None):
        """Safety pacing is saved as soon as a field is left (Tab / click away / Enter); an invalid entry is undone."""
        cfg = self.config.safety
        try:
            lo = float(self.entry_min_delay.get().strip().replace(",", "."))
            hi = float(self.entry_max_delay.get().strip().replace(",", "."))
            interval = int(self.entry_breather_interval.get().strip())
            duration = float(self.entry_breather_dur.get().strip().replace(",", "."))
            if lo < 0 or hi < lo or interval < 1 or duration < 0:
                raise ValueError("min <= max delay, interval >= 1, no negative numbers")
        except ValueError as exc:
            self._show_safety_values((cfg.min_delay_seconds, cfg.max_delay_seconds,
                                      cfg.breather_interval, cfg.breather_duration_seconds))
            self.log(f"Safety pacing not changed: invalid value ({exc}).", "warning")
            return
        if (lo, hi, interval, duration) == (cfg.min_delay_seconds, cfg.max_delay_seconds,
                                            cfg.breather_interval, cfg.breather_duration_seconds):
            return
        cfg.min_delay_seconds, cfg.max_delay_seconds = lo, hi
        cfg.breather_interval, cfg.breather_duration_seconds = interval, duration
        self.safety.min_delay, self.safety.max_delay = lo, hi
        self.safety.breather_interval, self.safety.breather_duration = interval, duration
        self.config_mgr.save()
        self.log("Safety pacing saved.", "success")

    def _on_toggle_ai_features(self):
        """Master switch: hides the AI settings, the AI prompt choice in answer templates and the AI button of the
        answer window. The assistants stay saved."""
        self.config.ai_features = bool(self.var_ai_enabled.get())
        if self.config.ai_features:
            self.lbl_ai_off.pack_forget()
            self.ai_body.pack(fill="x")
            self._refresh_ai_profiles_view()
            self._update_ai_hint()
        else:
            self.ai_body.pack_forget()
            self.lbl_ai_off.pack(anchor="w", padx=14, pady=(2, 10))
        self._refresh_answer_templates_view()
        self.config_mgr.save()
        self.log("AI functions enabled." if self.config.ai_features else "AI functions disabled.", "info")

    def _on_default_source_changed(self, choice: str):
        source = src(choice.strip()).lower()
        if source == "ai" and not self.config.ai_ready:
            # nothing to ask without an API key: use the cache note until an assistant is set up
            self.ai_default_source_combo.set(tr("Note"))
            messagebox.showinfo(
                tr("AI assistant"), tr("The default AI assistant has no API key yet, so the cache note stays the default "
                "source. Add a key (Edit on the assistant) and choose AI again."), parent=self.root)
            source = "note"
        self.config.default_answer_source = source
        self.config_mgr.save()

    @staticmethod
    def _parse_to_iso_date(text: str) -> str:
        clean = text.strip()
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(clean, fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                pass
        return clean

    @staticmethod
    def _set_date_today(entry: Any):
        entry.delete(0, "end")
        entry.insert(0, datetime.now().strftime("%d-%m-%Y"))

    @staticmethod
    def _step_date(entry: Any, delta_days: int):
        clean = entry.get().strip()
        d = None
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
            try:
                d = datetime.strptime(clean, fmt).date()
                break
            except ValueError:
                pass
        if not d:
            d = datetime.now().date()

        new_d = d + timedelta(days=delta_days)
        today = datetime.now().date()
        if new_d > today:
            new_d = today
        entry.delete(0, "end")
        entry.insert(0, new_d.strftime("%d-%m-%Y"))

    # --------------------------------------------------------------------------
    # Progress & Operation Controls
    # --------------------------------------------------------------------------

    def _begin_run(self, name: str) -> None:
        self.is_running = True
        self.running_op = name
        self._set_run_locked(True)

    def _refuse_start(self) -> bool:
        """Only one operation runs at a time. When one is already active (even paused), say so instead of ignoring the
        click: the start buttons of the other tabs look clickable."""
        if not self.is_running:
            return False
        op = tr(self.running_op) if self.running_op else tr("Another operation")
        if self.safety.is_paused:
            text = tr("Operation paused: {op}. Stop it first (the red stop button), then start this one.", op=op)
        else:
            text = tr("Operation in progress: {op}. Wait for it to finish or stop it first (the red stop button).", op=op)
        messagebox.showinfo(tr("Another operation is active"), text, parent=self.root)
        return True

    def _toggle_pause(self):
        if self.safety.is_paused:
            self.safety.resume()
            if hasattr(self, "btn_coords_pause"):
                self.btn_coords_pause.configure(text=PAUSE_ICON)
            if hasattr(self, "btn_log_pause"):
                self.btn_log_pause.configure(text=PAUSE_ICON)
            self.log("Operation resumed.", "info")
        else:
            self.safety.pause()
            if hasattr(self, "btn_coords_pause"):
                self.btn_coords_pause.configure(text=RESUME_ICON)
            if hasattr(self, "btn_log_pause"):
                self.btn_log_pause.configure(text=RESUME_ICON)
            self.log("Operation paused by user.", "warning")

    def _stop_operation(self):
        if not self.is_running:
            return
        self.safety.cancel()
        self.answer_window.stop()
        self.log("Stopping operation...", "warning")
        if hasattr(self, "btn_coords_stop"):
            self.btn_coords_stop.configure(state="disabled")
        if hasattr(self, "btn_coords_pause"):
            self.btn_coords_pause.configure(state="disabled")
        if hasattr(self, "btn_log_stop"):
            self.btn_log_stop.configure(state="disabled")
        if hasattr(self, "btn_log_pause"):
            self.btn_log_pause.configure(state="disabled")

    def _update_progress_ui(self, current: int, total: int, percent: float, eta_seconds: Optional[float], text: str):
        self.progress_bar.set(percent / 100.0)
        self.lbl_progress_text.configure(text=f"[{current}/{total}] ({percent:.1f}%) - {text}")
        if eta_seconds is not None:
            m, s = divmod(int(eta_seconds), 60)
            self.lbl_eta.configure(text=tr("ETA: {m:02d}m {s:02d}s", m=m, s=s))

    def _on_operation_done(self, title: str, res: Dict[str, Any]):
        self._flush_log_buffer()
        self._reset_controls()
        if hasattr(self, "_check_active_checkpoint"):
            self._check_active_checkpoint()

        cancelled = res.get("cancelled", False) or getattr(self.safety, "is_cancelled", False)
        success = res.get("success", 0)
        failed = res.get("failed", 0)
        skipped = res.get("skipped", 0)
        elapsed = res.get("elapsed_seconds", 0.0)

        if hasattr(self, "progress_bar"):
            if not cancelled:
                self.progress_bar.set(1.0)
        if hasattr(self, "lbl_progress_text"):
            status_word = tr("Stopped") if cancelled else tr("Done")
            summary_short = tr("{status}: {success} OK, {failed} failed", status=status_word, success=success, failed=failed)
            if skipped:
                summary_short += f", {skipped} skipped"
            summary_short += f" ({elapsed:.1f}s)"
            self.lbl_progress_text.configure(text=summary_short)
        if hasattr(self, "lbl_eta"):
            self.lbl_eta.configure(text=tr("ETA: --:--") if cancelled else tr("ETA: 00:00"))

        if not cancelled:
            self._show_completion_dialog(title, res)
        else:
            self.log(f"{title} stopped by user.", "warning")
            if res.get("resumable"):
                self.log("It is saved: continue it later with the 'Resume' bar on its tab (or discard it there).", "info")

    def _on_operation_error(self, title: str, error_msg: str):
        self._flush_log_buffer()
        self._reset_controls()
        if hasattr(self, "_check_active_checkpoint"):
            self._check_active_checkpoint()
        if hasattr(self, "lbl_progress_text"):
            self.lbl_progress_text.configure(text=tr("Error: {item}", item=error_msg[:40]))
        messagebox.showerror(tr("{title} Error", title=tr(title)), tr("An unexpected error occurred during {title}:\n\n{error_msg}", title=tr(title), error_msg=error_msg), parent=self.root)

    def _show_completion_dialog(self, title: str, res: Dict[str, Any]):
        if not CTK_AVAILABLE or not hasattr(self, "root") or not self.root.winfo_exists():
            return

        success = res.get("success", 0)
        failed = res.get("failed", 0)
        skipped = res.get("skipped", 0)
        elapsed = res.get("elapsed_seconds", 0.0)

        try:
            dialog = ctk.CTkToplevel(self.root)
            dialog.title(tr("Operation complete"))
            dialog.resizable(False, False)
            dialog.transient(self.root)
            dialog.attributes("-topmost", True)

            card = ctk.CTkFrame(dialog, fg_color=theme.CARD_BG, corner_radius=8)
            card.pack(fill="both", expand=True, padx=16, pady=16)

            header_color = theme.ACCENT_GREEN if failed == 0 else theme.ACCENT_RED
            header_text = tr("{title} complete!", title=tr(title)) if failed == 0 else tr("{title} completed with errors", title=tr(title))
            ctk.CTkLabel(
                card,
                text=header_text,
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=header_color
            ).pack(pady=(12, 10))

            stats_frame = ctk.CTkFrame(card, fg_color="transparent")
            stats_frame.pack(fill="x", padx=16, pady=4)

            ctk.CTkLabel(stats_frame, text=tr("• Succeeded: {success}", success=success), font=ctk.CTkFont(size=13), text_color=theme.ACCENT_GREEN).pack(anchor="w", pady=2)
            if skipped:
                ctk.CTkLabel(stats_frame, text=tr("• Skipped (Already modified): {skipped}", skipped=skipped), font=ctk.CTkFont(size=13), text_color=theme.ACCENT_BLUE).pack(anchor="w", pady=2)
            fail_color = theme.ACCENT_RED if failed > 0 else theme.TEXT_MUTED
            ctk.CTkLabel(stats_frame, text=tr("• Failed: {failed}", failed=failed), font=ctk.CTkFont(size=13), text_color=fail_color).pack(anchor="w", pady=2)
            ctk.CTkLabel(stats_frame, text=tr("• Elapsed time: {elapsed:.1f}s", elapsed=elapsed), font=ctk.CTkFont(size=13), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=2)

            btn_ok = ctk.CTkButton(
                card,
                text=tr("OK"),
                width=100,
                fg_color=theme.ACCENT_GREEN,
                hover_color=theme.ACCENT_GREEN_HOVER,
                command=dialog.destroy
            )
            btn_ok.pack(pady=(12, 10))

            # as big as its content: a fixed height squeezed the button when the 'Skipped' line was there
            dialog.update_idletasks()
            scale = self._window_scale()
            self._center_toplevel(dialog, max(380, math.ceil(dialog.winfo_reqwidth() / scale)),
                                  max(230, math.ceil(dialog.winfo_reqheight() / scale)))

            dialog.bind("<Return>", lambda e: dialog.destroy())
            dialog.bind("<Escape>", lambda e: dialog.destroy())
            dialog.bind("<space>", lambda e: dialog.destroy())

            btn_ok.focus_set()
        except Exception:
            pass

    def _reset_controls(self):
        self.is_running = False
        self._set_run_locked(False)
        self._flush_log_buffer()
        if hasattr(self, "btn_coords_start"):
            self.btn_coords_start.configure(state="normal")
        if hasattr(self, "btn_coords_pause"):
            self.btn_coords_pause.configure(state="disabled", text=PAUSE_ICON)
        if hasattr(self, "btn_coords_stop"):
            self.btn_coords_stop.configure(state="disabled")
        if hasattr(self, "btn_log_start"):
            self.btn_log_start.configure(state="normal")
        if hasattr(self, "btn_log_pause"):
            self.btn_log_pause.configure(state="disabled", text=PAUSE_ICON)
        if hasattr(self, "btn_log_stop"):
            self.btn_log_stop.configure(state="disabled")
        if hasattr(self, "lbl_eta"):
            self.lbl_eta.configure(text=tr("ETA: --:--"))
        self.answer_window.reset()

    def run(self):
        """Start the GUI main loop."""
        load_error = getattr(self.config_mgr, "load_error", None)
        if load_error:
            self.root.after(
                600,
                lambda: messagebox.showwarning(tr("GC Autologger - config.json"), load_error, parent=self.root),
            )
        self.root.update_idletasks()      # lay everything out while still hidden, then show the finished window at once
        # Do NOT deiconify() here: on Windows CustomTkinter's mainloop() withdraws the window again (it re-applies the
        # dark title bar) and, because we withdrew it ourselves, never shows it -> process runs, no window.
        # Reveal it from inside the running loop instead, and re-check once in case the first attempt lost the race.
        self.root.after(10, self._reveal_window)
        self.root.after(1500, self._reveal_window)
        # the first size estimate was made while the window was hidden: measure again once it is laid out
        self.root.after(250, self._settle_layout_after_reveal)
        self.selftest_exit_code: Optional[int] = None
        if os.environ.get("GC_AUTOLOGGER_SELFTEST"):
            self.root.after(3000, self._selftest)
        else:
            self.root.after(900, self._maybe_show_whats_new)
        self.root.mainloop()
        if self.selftest_exit_code is not None:
            sys.exit(self.selftest_exit_code)

    def _maybe_show_whats_new(self):
        """After an update (the version differs from the one seen last) show what is new, once."""
        try:
            last = self.config.last_seen_version
            if last == APP_VERSION:
                return
            self.config.last_seen_version = APP_VERSION
            self.config_mgr.save()
            if not last and not self.config.accounts:
                return                                   # a fresh install has nothing new to read
            notes = whats_new.notes_since(last, APP_VERSION, self.language)
            if notes:
                self._show_whats_new(notes)
        except Exception as exc:                         # the news window must never get in the way of the app
            self.log(f"Could not show the news window: {exc}", "warning")

    def _show_whats_new(self, notes: List[Tuple[str, List[str]]]):
        win = ctk.CTkToplevel(self.root)
        win.title(tr("What's new"))
        win.geometry("560x460")
        win.transient(self.root)
        self.whats_new_window = win
        ctk.CTkLabel(win, text=tr("Updated to version {version}", version=APP_VERSION),
                     font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=18, pady=(16, 6))
        box = ctk.CTkTextbox(win, wrap="word", font=ctk.CTkFont(size=13))
        box.pack(fill="both", expand=True, padx=18, pady=6)
        for idx, (version, bullets) in enumerate(notes):
            if len(notes) > 1:
                box.insert("end", ("\n" if idx else "") + f"v{version}\n")
            for line in bullets:
                box.insert("end", f"•  {line}\n")
        box.configure(state="disabled")
        ctk.CTkButton(win, text=tr("Got it"), width=110, command=win.destroy).pack(pady=(6, 14))
        win.bind("<Escape>", lambda _e: win.destroy())
        win.after(150, lambda: win.winfo_exists() and win.lift())

    def _selftest(self):
        """CI smoke test of the built exe (GC_AUTOLOGGER_SELFTEST=<result file> or 1): the window must really be on screen,
        every tab must open, and nothing may have raised. Writes a JSON result and closes the app (exit code 0 = ok)."""
        import json
        checks: Dict[str, Any] = {}
        problems: List[str] = []
        try:
            self.root.update()
            checks["state"] = self.root.state()
            checks["viewable"] = bool(self.root.winfo_viewable())
            checks["size"] = f"{self.root.winfo_width()}x{self.root.winfo_height()}"
            if checks["state"] == "withdrawn" or not checks["viewable"]:
                problems.append("main window is not visible (withdrawn)")
            if self.root.winfo_width() < 400 or self.root.winfo_height() < 300:
                problems.append(f"main window has a strange size {checks['size']}")
            tabs = (self.TAB_LOGGER, self.TAB_IGNORE, self.TAB_COORDS, self.TAB_GPX)
            for tab in tabs:
                self.tabview.set(tab)
                self.root.update()
            self._show_settings(True)
            self.root.update()
            checks["settings_page_visible"] = bool(self.tab_settings.winfo_viewable())
            if not checks["settings_page_visible"]:
                problems.append("the settings page (gear) does not open")
            self._show_settings(False)
            self.root.update()
            checks["tabs"] = list(tabs) + [self.TAB_SETTINGS]
            for mode in ("Create logs", "Edit logs", "Send drafts", "Delete logs"):
                label = tr(mode)
                self.tabview.set(self.TAB_LOGGER)
                self.logger_mode_seg.set(label)
                self._on_logger_mode_changed(label)
                self.root.update()
            checks["language"] = self.language
            checks["errors_logged"] = applog.error_count()
            if applog.error_count():
                problems.append(f"{applog.error_count()} error(s) were logged: {applog.last_error()}")
        except Exception as exc:
            import traceback
            problems.append(f"self-test crashed: {type(exc).__name__}: {exc}")
            applog.write("Self-test crashed:\n" + traceback.format_exc(), "error")
        result = {"ok": not problems, "problems": problems, "version": APP_VERSION, "checks": checks}
        target = os.environ.get("GC_AUTOLOGGER_SELFTEST", "")
        if not target or target == "1":
            target = os.path.join(get_base_dir(), "selftest.json")
        try:
            with open(target, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
        self.selftest_exit_code = 0 if result["ok"] else 1
        self.root.destroy()

    def _reveal_window(self):
        try:
            if self.root.state() == "withdrawn":
                self.root.deiconify()
                self.root.lift()
        except Exception:
            pass


if __name__ == "__main__":
    app = UltimateApp()
    app.run()
