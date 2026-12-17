"""
Answer window: the pop-up where the answers to an EarthCache / Virtual Cache owner are reviewed and sent.

The worker thread (bulk logging, editing or sending drafts) calls AnswerWindow.ask(), which blocks until the user
sends or skips the answer. The window can be closed at any time without losing the request: the request stays
pending, `on_pending_changed(True)` lets the main window show an "Answer pending" button, and reopen() brings the
window back. Only Send / Skip (or Stop of the whole run) finishes a request.

Auto-send (checkbox, always off at the start of a run): ticking it the first time only arms it. The current answer
is still sent by your own click on Send; every following answer is then sent without a click, but only after the
answers are filled in (for AI: after the AI has produced them). While auto-send is on the window stays open and shows
each answer as it goes by, with "answer N of M"; "Hide" (or closing it) tucks it away, the main window keeps a banner
with the counter and a button that brings it back. Unticking and ticking again later in the run sends the answer that
is waiting right away. If there is nothing to send, or the AI fails, auto-send switches itself off and the window
waits for the user.
"""

from __future__ import annotations

import sys
import threading
import urllib.parse
import webbrowser
from typing import Any, Callable, Dict, List, Optional, Tuple

import customtkinter as ctk
from tkinter import messagebox

import gui.theme as theme
from core.i18n import tr
from core.ai_service import AiService
from core.config import AiConfig
from gui.help import help_button
from operations.cache_logger import format_answer_message

# One quiet palette: dark panels, one accent (blue links), green = send, grey = everything else.
_PANEL = ("#f4f4f5", "#181818")
_FIELD = ("#ffffff", "#141414")
_LINK = ("#2563eb", "#60a5fa")
_LINK_HOVER = ("#1d4ed8", "#93c5fd")
_GREY_BTN = theme.NEUTRAL_BTN
_GREY_BTN_HOVER = theme.NEUTRAL_BTN_HOVER
_HAND = "pointinghand" if sys.platform == "darwin" else "hand2"


class AnswerWindow:
    def __init__(self, app, on_pending_changed: Optional[Callable[[bool], None]] = None):
        self.app = app
        self._on_pending_changed = on_pending_changed or (lambda _p: None)
        self.win: Optional[ctk.CTkToplevel] = None
        self.data: Dict[str, Any] = {}
        self.pending = False
        self._send_log = True            # True: "... & log", False: answers only
        self.auto_send = False
        self.source: Optional[str] = None                 # note / ai / blank picked here; the next cache starts with it
        self._placed = False                              # centred over the main window at least once
        self.assistant_override: Optional[str] = None     # AI assistant picked here; lasts until the run ends
        self._busy = False
        self._auto_used = False          # auto-send has already sent an answer in this run
        self.answer_number = 0           # position of the current request in the run (1-based)
        self.answers_total: Optional[int] = None
        self._auto_var: Optional[ctk.BooleanVar] = None
        self._event = threading.Event()
        self._result: Tuple[str, str, str] = ("SKIP", "", "")

    # ------------------------------------------------------------------ worker side
    def ask(self, payload: Dict[str, Any], send_log: bool = True) -> Tuple[str, str, str]:
        """Called from the worker thread: show the request and wait for Send / Skip / Stop."""
        self._event.clear()
        self._result = ("SKIP", "", "")
        self.app.root.after(0, lambda: self._present(payload, send_log))
        self._event.wait()
        return self._result

    def stop(self) -> None:
        """The run was stopped: release a waiting worker and hide the window."""
        if self.pending:
            self._finish(("STOP", "", ""))

    def reset(self) -> None:
        """Run finished: hide the window, forget the request and switch auto-send off for the next run."""
        self.pending = False
        self.auto_send = False
        self._auto_used = False
        self.answer_number = 0
        self.answers_total = None
        self.assistant_override = None                 # the next run starts with the default assistant again
        self.source = None                             # ... and with the default answer source
        if self._auto_var is not None:
            self._auto_var.set(False)
        self.data = {}
        self._notify()
        if self.win is not None and self.win.winfo_exists():
            self.win.withdraw()

    @property
    def auto_running(self) -> bool:
        """Auto-send is on and has already sent an answer by itself (not merely armed)."""
        return self.auto_send and self._auto_used

    def progress_text(self) -> str:
        """'Answer 3 of 12' (the total is an upper bound: caches skipped by the type filter are counted)."""
        if not self.answer_number:
            return ""
        total = self.answers_total
        if total and total >= self.answer_number:
            return tr("Answer {n} of {total}", n=self.answer_number, total=total)
        return tr("Answer {n}", n=self.answer_number)

    def remaining(self) -> Optional[int]:
        """How many answers are still to come after the current one (None when that is not known)."""
        if self.answers_total is None or not self.answer_number:
            return None
        return max(0, self.answers_total - self.answer_number)

    def _update_status(self) -> None:
        """Counter line in the window header."""
        if self.win is None or not self.win.winfo_exists():
            return
        parts = [self.progress_text()]
        left = self.remaining()
        if left is not None and self.answer_number:
            parts.append(tr("{left} more to come", left=left))
        if self.auto_send:
            parts.append(tr("auto-sending") if self.pending else tr("auto-sending, waiting for the next cache..."))
        elif not self.pending:
            parts.append(tr("waiting for the next cache..."))
        self.lbl_status.configure(text="  ·  ".join(p for p in parts if p))

    def _notify(self) -> None:
        """Tell the main window whether it should show the 'answer pending / auto-send' button."""
        self._update_status()
        self._on_pending_changed(self.pending or self.auto_send)

    # ------------------------------------------------------------------ window
    def _show(self, focus: bool = True) -> None:
        """Bring the window up; when it was hidden it appears centred over the main window (never off-screen, and
        never larger than the screen)."""
        win, root = self.win, self.app.root
        if not win.winfo_viewable() or not self._placed:
            self._placed = True
            root.update_idletasks()
            win.update_idletasks()
            width = min(win.winfo_width() if win.winfo_width() > 1 else 1120, win.winfo_screenwidth() - 60)
            height = min(win.winfo_height() if win.winfo_height() > 1 else 780, win.winfo_screenheight() - 120)
            bar = max(0, root.winfo_rooty() - root.winfo_y())            # height of the title bar
            x = root.winfo_x() + (root.winfo_width() - width) // 2
            y = root.winfo_y() + (root.winfo_height() + bar - (height + bar)) // 2
            x = max(0, min(x, win.winfo_screenwidth() - width))
            y = max(25, min(y, win.winfo_screenheight() - height - bar - 30))
            geo = f"{width}x{height}+{x}+{y}"
            win.geometry(geo)
            # the first time the window manager may place it itself: set the position again once it is mapped
            win.after(60, lambda: win.winfo_exists() and win.geometry(geo))
        win.deiconify()
        win.lift()
        if focus:
            win.focus_force()

    def reopen(self) -> None:
        if self.win is not None and self.win.winfo_exists() and (self.pending or self.auto_send):
            self._show()

    def _build(self) -> None:
        root = self.app.root
        win = ctk.CTkToplevel(root)
        win.title(tr("Answer to the cache owner"))
        win.geometry("1120x780")
        win.minsize(820, 580)
        win.configure(fg_color=theme.CARD_BG)
        win.protocol("WM_DELETE_WINDOW", self._hide)     # closing only hides it; the request stays pending
        win.bind("<Escape>", lambda _e: self._hide())
        self.win = win

        # --- header: what are we answering?
        header = ctk.CTkFrame(win, fg_color=_PANEL, corner_radius=0)
        header.pack(fill="x")
        row1 = ctk.CTkFrame(header, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=(14, 0))
        self.lbl_type = ctk.CTkLabel(row1, text="", font=ctk.CTkFont(size=12), text_color=theme.TEXT_MUTED)
        self.lbl_type.pack(side="left", padx=(0, 10))
        self.lbl_gc = self._link(row1, size=15)
        self.lbl_gc.pack(side="left")
        self.lbl_name = ctk.CTkLabel(row1, text="", font=ctk.CTkFont(size=15, weight="bold"), anchor="w")
        self.lbl_name.pack(side="left", padx=(10, 0), fill="x", expand=True)
        row2 = ctk.CTkFrame(header, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=(2, 14))
        ctk.CTkLabel(row2, text=tr("Owner"), font=ctk.CTkFont(size=12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(0, 8))
        self.lbl_owner = self._link(row2, size=12)
        self.lbl_owner.pack(side="left")
        self.lbl_status = ctk.CTkLabel(row2, text="", font=ctk.CTkFont(size=12), text_color=theme.TEXT_MUTED, anchor="e")
        self.lbl_status.pack(side="right")

        # --- footer first (pack order: bottom parts before the expanding body)
        footer = ctk.CTkFrame(win, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=20, pady=(8, 16))
        self.btn_listing = ctk.CTkButton(
            footer, text=tr("Listing and notes"), width=130, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER,
            command=self._open_listing)
        self.btn_listing.pack(side="left")
        self.btn_copy = ctk.CTkButton(
            footer, text=tr("Copy listing"), width=110, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER,
            command=self._copy_listing)
        self.btn_copy.pack(side="left", padx=(8, 0))
        self.btn_hide = ctk.CTkButton(
            footer, text=tr("Hide"), width=80, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER, command=self._hide)
        self.btn_hide.pack(side="left", padx=(8, 0))
        self._auto_var = ctk.BooleanVar(value=False)
        self.chk_auto = ctk.CTkCheckBox(
            footer, text=tr("Auto-send"), variable=self._auto_var, command=self._on_auto_toggled,
            checkbox_width=20, checkbox_height=20)
        self.chk_auto.pack(side="left", padx=(24, 0))
        self.btn_send = ctk.CTkButton(
            footer, text=tr("Send answer"), width=170, height=36, font=ctk.CTkFont(weight="bold"),
            fg_color=theme.ACCENT_GREEN, hover_color=theme.ACCENT_GREEN_HOVER, command=self._send)
        self.btn_send.pack(side="right")
        self.btn_skip = ctk.CTkButton(
            footer, text=tr("Skip"), width=140, height=36, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER,
            command=self._skip)
        self.btn_skip.pack(side="right", padx=(0, 8))

        # --- body: answers (left) and message preview (right)
        body = ctk.CTkFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(14, 0))
        body.grid_columnconfigure(0, weight=1, uniform="cols")
        body.grid_columnconfigure(1, weight=1, uniform="cols")
        body.grid_rowconfigure(1, weight=1)

        # left column
        left_head = ctk.CTkFrame(body, fg_color="transparent")
        left_head.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        ctk.CTkLabel(left_head, text=tr("Your answers"), font=ctk.CTkFont(weight="bold")).pack(side="left")
        help_button(left_head, "answer_templates").pack(side="left", padx=(8, 0))
        names = [t.name for t in self.app.config.answer_templates] or ["Default"]
        self.combo_tmpl = ctk.CTkComboBox(left_head, values=names, width=200, command=self._on_template)
        current = self.app.config.selected_answer_template
        self.combo_tmpl.set(current if current in names else names[0])
        self.combo_tmpl.pack(side="right")
        ctk.CTkLabel(left_head, text=tr("Template"), text_color=theme.TEXT_MUTED, font=ctk.CTkFont(size=12)).pack(side="right", padx=(0, 8))

        # both boxes sit in the same grid row, the strips below them in the next one: equal heights
        body.grid_rowconfigure(2, weight=0)
        self.txt_answers = ctk.CTkTextbox(body, wrap="word", fg_color=_FIELD)
        self.txt_answers.grid(row=1, column=0, sticky="nsew", padx=(0, 10), pady=(8, 0))
        self.txt_answers.bind("<KeyRelease>", lambda _e: self._update_preview())

        src = ctk.CTkFrame(body, fg_color="transparent", height=36)
        src.grid(row=2, column=0, sticky="ew", padx=(0, 10), pady=(8, 0))
        ctk.CTkLabel(src, text=tr("Fill from"), text_color=theme.TEXT_MUTED, font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 8))
        for key, text, cmd in (("note", tr("Note"), self._pick_note), ("ai", tr("AI"), self._pick_ai),
                               ("blank", tr("Blank"), self._pick_blank)):
            b = ctk.CTkButton(src, text=text, width=64, height=28, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER, command=cmd)
            b.pack(side="left", padx=(0, 6))
            setattr(self, f"btn_fill_{key}", b)
        # which AI assistant answers here (only while AI is on and more than one is saved)
        self.assistant_box = ctk.CTkFrame(src, fg_color="transparent")
        ctk.CTkLabel(self.assistant_box, text=tr("Assistant"), text_color=theme.TEXT_MUTED,
                     font=ctk.CTkFont(size=12)).pack(side="left", padx=(10, 6))
        self.combo_assistant = ctk.CTkComboBox(self.assistant_box, values=[""], width=190, height=28,
                                               command=self._on_assistant_chosen)
        self.combo_assistant.pack(side="left")

        # right column
        ctk.CTkLabel(body, text=tr("Message preview"), font=ctk.CTkFont(weight="bold")).grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.txt_preview = ctk.CTkTextbox(body, wrap="word", fg_color=_PANEL, text_color=("#27272a", "#d4d4d8"))
        self.txt_preview.grid(row=1, column=1, sticky="nsew", padx=(10, 0), pady=(8, 0))
        self.txt_preview.configure(state="disabled")
        self.lbl_sendto = ctk.CTkLabel(body, text="", text_color=theme.TEXT_MUTED, font=ctk.CTkFont(size=12), anchor="w", height=36)
        self.lbl_sendto.grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=(8, 0))

    # ------------------------------------------------------------------ AI assistant used in this window
    _DEFAULT_TAG = " (default)"

    def _assistant_names(self) -> List[str]:
        return [p.name for p in self.app.config.ai_profiles]

    def _refresh_assistant_choice(self) -> None:
        """Show the assistant picker when AI is on and there is a choice; it starts on the default assistant."""
        cfg = self.app.config
        names = self._assistant_names()
        if self.assistant_override not in names:
            self.assistant_override = None
        if not (cfg.ai_features and len(names) > 1):
            self.assistant_box.pack_forget()
            return
        default = cfg.active_profile().name
        self.combo_assistant.configure(values=[n + (self._DEFAULT_TAG if n == default else "") for n in names])
        shown = self.assistant_override or default
        self.combo_assistant.set(shown + (self._DEFAULT_TAG if shown == default else ""))
        if not self.assistant_box.winfo_manager():
            self.assistant_box.pack(side="left")

    def _on_assistant_chosen(self, choice: str) -> None:
        name = choice[:-len(self._DEFAULT_TAG)] if choice.endswith(self._DEFAULT_TAG) else choice
        default = self.app.config.active_profile().name
        self.assistant_override = None if name == default else name

    def _effective_ai(self) -> AiConfig:
        """AI settings used for generating answers: the assistant picked in this window, else the default one."""
        cfg = self.app.config
        prof = next((p for p in cfg.ai_profiles if p.name == self.assistant_override), None)
        if prof is None:
            return cfg.ai
        return AiConfig(enabled=prof.is_configured, provider=prof.provider, api_key=prof.api_key, model=prof.model,
                        base_url=prof.base_url, thinking_budget=prof.thinking_budget,
                        system_prompts=cfg.ai.system_prompts, system_prompt=cfg.ai.system_prompt)

    def _ai_ready(self) -> bool:
        return self.app.config.ai_features and bool(self._effective_ai().api_key.strip())

    @staticmethod
    def _link(parent, size: int) -> ctk.CTkLabel:
        lbl = ctk.CTkLabel(parent, text="", font=ctk.CTkFont(size=size, weight="bold"), text_color=_LINK, cursor=_HAND)
        lbl.bind("<Enter>", lambda _e: lbl.configure(text_color=_LINK_HOVER))
        lbl.bind("<Leave>", lambda _e: lbl.configure(text_color=_LINK))
        return lbl

    # ------------------------------------------------------------------ presenting a request
    def _present(self, payload: Dict[str, Any], send_log: bool) -> None:
        if self.win is None or not self.win.winfo_exists():
            self._build()
        self.data = payload
        self._send_log = send_log
        self.answer_number = int(payload.get("answer_number") or (self.answer_number + 1))
        self.answers_total = payload.get("answers_total")
        gc = payload.get("gccode", "")
        owner = payload.get("owner_name", "")
        owner_guid = payload.get("owner_guid", "")

        self.lbl_type.configure(text=payload.get("cache_type", ""))
        self.lbl_gc.configure(text=gc)
        self.lbl_gc.bind("<Button-1>", lambda _e: webbrowser.open(f"https://coord.info/{gc}") if gc else None)
        self.lbl_name.configure(text=payload.get("name", ""))
        self.lbl_owner.configure(text=owner or "Unknown")
        if owner_guid:
            url = f"https://www.geocaching.com/p/?guid={owner_guid}"
        elif owner:
            url = f"https://www.geocaching.com/p/?u={urllib.parse.quote(owner)}"
        else:
            url = ""
        self.lbl_owner.bind("<Button-1>", lambda _e: webbrowser.open(url) if url else None)

        self.btn_send.configure(text=tr("Send answer & log") if send_log else tr("Send answer"))
        self.btn_skip.configure(text=tr("Skip answer & log") if send_log else tr("Skip"))
        self._set_busy(False)

        names = [t.name for t in self.app.config.answer_templates] or ["Default"]
        self.combo_tmpl.configure(values=names)
        preferred = payload.get("default_template_name") or self.app.config.selected_answer_template
        self.combo_tmpl.set(preferred if preferred in names else names[0])

        self.txt_answers.configure(state="normal")
        self.txt_answers.delete("1.0", "end")
        source = (self.source or self.app.config.default_answer_source or "note").lower()
        self._refresh_assistant_choice()
        self.lbl_sendto.configure(text=tr("Sent to {owner} through the Geocaching message center.", owner=owner) if owner else "")
        pending_ai = source == "ai" and self._ai_ready()      # AI switched off / no key: use the note
        if self.app.config.ai_features:
            if not self.btn_fill_ai.winfo_manager():
                self.btn_fill_ai.pack(side="left", padx=(0, 6), before=self.btn_fill_blank)
        else:
            self.btn_fill_ai.pack_forget()
        if source != "blank" and not pending_ai:
            self.txt_answers.insert("1.0", payload.get("extracted_answers", ""))
        self._mark_source("ai" if pending_ai else ("blank" if source == "blank" else "note"))
        self._update_preview()

        self.pending = True
        self._notify()
        if not self.auto_send:                 # during auto-send the window is not forced to the front
            self._show()
        if pending_ai:
            self._fill_ai()
        else:
            self._schedule_auto()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        for b in (self.btn_send, self.btn_skip, self.btn_fill_note, self.btn_fill_ai, self.btn_fill_blank):
            b.configure(state=state)

    # ------------------------------------------------------------------ editor actions
    def _template(self):
        name = self.combo_tmpl.get()
        for t in self.app.config.answer_templates:
            if t.name == name:
                return t
        return self.app.config.answer_templates[0] if self.app.config.answer_templates else None

    def _template_text(self) -> str:
        t = self._template()
        return t.text if t else "[...]"

    def _update_preview(self) -> None:
        full = format_answer_message(
            template_text=self._template_text() or "[...]",
            answers=self.txt_answers.get("1.0", "end").strip(),
            username=(self.app.client.logged_in_username if self.app.client else "") or "",
            gccode=self.data.get("gccode", ""),
            cache_name=self.data.get("name", ""),
            intro=(self._template().intro if self._template() else ""),
        )
        self.txt_preview.configure(state="normal")
        self.txt_preview.delete("1.0", "end")
        self.txt_preview.insert("1.0", full)
        self.txt_preview.configure(state="disabled")

    def _on_template(self, choice: str) -> None:
        self.app.config.selected_answer_template = choice
        self.app.config_mgr.save()
        self._update_preview()

    _SOURCE_ON = theme.ACCENT_BLUE
    _SOURCE_ON_HOVER = theme.ACCENT_BLUE_HOVER

    def _mark_source(self, which: str) -> None:
        """Light up the answer source that is in use (it is also where the next cache starts)."""
        for name in ("note", "ai", "blank"):
            btn = getattr(self, f"btn_fill_{name}")
            if name == which:
                btn.configure(fg_color=self._SOURCE_ON, hover_color=self._SOURCE_ON_HOVER)
            else:
                btn.configure(fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER)

    def _pick_note(self) -> None:
        self.source = "note"
        self._fill_note()

    def _pick_ai(self) -> None:
        if self._ai_ready():
            self.source = "ai"
        self._fill_ai()

    def _pick_blank(self) -> None:
        self.source = "blank"
        self._fill_blank()

    def _fill_blank(self) -> None:
        self._mark_source("blank")
        self.txt_answers.delete("1.0", "end")
        self._update_preview()

    def _fill_note(self) -> None:
        self._mark_source("note")
        self.txt_answers.delete("1.0", "end")
        self.txt_answers.insert("1.0", self.data.get("extracted_answers", ""))
        self._update_preview()

    def _fill_ai(self) -> None:
        cfg = self.app.config
        ai_cfg = self._effective_ai()
        if not self._ai_ready():
            messagebox.showinfo(
                tr("No AI assistant set up"),
                tr("AI answers need an AI assistant with an API key.\n\nOpen Config & accounts -> AI Assistant, add a key "
                "(free ones: Groq, OpenRouter, Google AI Studio) and press Test AI Connection. Until then use the "
                "cache note or write the answers yourself."), parent=self.win)
            self._auto_abort("no AI key is set")
            return
        self._mark_source("ai")
        data = self.data
        matched = next((t for t in cfg.answer_templates if t.name == self.combo_tmpl.get()), None)
        prompt_name = matched.ai_prompt if (matched and matched.ai_prompt) else None

        self.txt_answers.delete("1.0", "end")
        self.txt_answers.insert("1.0", tr("Generating answers with AI…"))
        self.txt_answers.configure(state="disabled")
        self._set_busy(True)

        def worker():
            ok, res = AiService.generate_answers(
                config=ai_cfg, listing=data.get("listing", ""), note=data.get("note", ""),
                gc_code=data.get("gccode", ""), cache_name=data.get("name", ""), prompt_name=prompt_name)

            def done():
                if data is not self.data:        # another request arrived meanwhile
                    return
                self.txt_answers.configure(state="normal")
                self.txt_answers.delete("1.0", "end")
                if ok:
                    self.txt_answers.insert("1.0", res)
                    self.app.log(f"AI generated answers for {data.get('gccode', '')}.", "success")
                else:
                    self.txt_answers.insert("1.0", data.get("extracted_answers", ""))
                    self._mark_source("note")                 # what is shown now; the next cache tries the AI again
                    self.app.log(f"AI generation failed: {res}", "warning")
                    messagebox.showwarning(
                        tr("AI generation"), tr("Failed to generate answers with AI:\n\n{res}\n\nReverted to the cache note.", res=res),
                        parent=self.win)
                self._set_busy(False)
                self._update_preview()
                if not ok:
                    self._auto_abort("the AI could not generate the answers")
                else:
                    self._schedule_auto()      # only now, after the AI produced something
            self.app.root.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------ finishing a request
    def _send(self) -> None:
        if not self.pending:
            return
        self._finish(("SEND", self.txt_answers.get("1.0", "end").strip(), self.combo_tmpl.get()))

    def _skip(self) -> None:
        if not self.pending:
            return
        self._finish(("SKIP", "", ""))

    def _finish(self, result: Tuple[str, str, str]) -> None:
        self._result = result
        self.pending = False
        self._notify()
        if self.win is not None and self.win.winfo_exists():
            for b in (self.btn_send, self.btn_skip):      # nothing to answer until the next request arrives
                b.configure(state="disabled")
            if not self.auto_send:                        # during auto-send the window stays (until you hide it)
                self.win.withdraw()
        self._update_status()
        self._event.set()

    # ------------------------------------------------------------------ auto-send
    def _on_auto_toggled(self) -> None:
        self.auto_send = bool(self._auto_var.get())
        self._notify()          # the first tick of a run only arms it: that answer still waits for your click on Send
        if self.auto_send and self._auto_used:
            self._schedule_auto()      # ... but after auto-send has been running, ticking it again carries on at once

    def _schedule_auto(self) -> None:
        """If auto-send is on and the answer is ready (not while the AI is still generating), send it right away."""
        if not (self.pending and self.auto_send) or self._busy:
            return
        if not self.txt_answers.get("1.0", "end").strip():
            self._auto_abort("there are no answers to send")
            return
        self._auto_used = True
        self._send()

    def _auto_abort(self, reason: str) -> None:
        """Nothing safe to send automatically: switch auto-send off and let the user decide."""
        if not self.auto_send:
            return
        self.auto_send = False
        self._auto_var.set(False)
        self._notify()
        self.app.log(f"Auto-send switched off: {reason}.", "warning")
        if self.pending and self.win is not None and self.win.winfo_exists():
            self._show(focus=False)

    def _hide(self) -> None:
        """Window closed: keep the request pending so it can be reopened."""
        if self.win is not None and self.win.winfo_exists():
            self.win.withdraw()

    # ------------------------------------------------------------------ listing & notes
    def _copy_listing(self) -> None:
        d = self.data
        note = d.get("note", "")
        text = (
            f"=== LISTING: {d.get('gccode', '')} - {d.get('name', '')} ===\n\n{d.get('listing', '')}\n\n"
            f"=== NOTE ===\n{note if note.strip() else '(no note)'}"
        )
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(text)
        self.app.log(f"Listing and note for {d.get('gccode', '')} copied to clipboard.", "info")

    def _open_listing(self) -> None:
        d = self.data
        if not d:
            return
        gc, name = d.get("gccode", ""), d.get("name", "")
        note = (d.get("note") or "").strip()
        listing = (d.get("listing") or "").strip()

        dlg = ctk.CTkToplevel(self.win or self.app.root)
        dlg.title(tr("Listing and notes: {gc} - {name}", gc=gc, name=name))
        dlg.geometry("820x680")
        dlg.minsize(600, 450)
        dlg.configure(fg_color=theme.CARD_BG)
        dlg.lift()
        dlg.focus_force()

        head = ctk.CTkFrame(dlg, fg_color=_PANEL, corner_radius=0)
        head.pack(fill="x")
        ctk.CTkLabel(head, text=f"{gc}  {name}", font=ctk.CTkFont(size=15, weight="bold"), anchor="w").pack(
            fill="x", padx=20, pady=(12, 12))

        content = ctk.CTkFrame(dlg, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=14)
        ctk.CTkLabel(content, text=tr("Personal note"), font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        txt_note = ctk.CTkTextbox(content, height=100, wrap="word", fg_color=_FIELD)
        txt_note.pack(fill="x", pady=(4, 12))
        txt_note.insert("1.0", note or tr("(no personal note)"))
        txt_note.configure(state="disabled")
        ctk.CTkLabel(content, text=tr("Listing"), font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        txt_listing = ctk.CTkTextbox(content, wrap="word", fg_color=_FIELD)
        txt_listing.pack(fill="both", expand=True, pady=(4, 0))
        txt_listing.insert("1.0", listing or tr("(no listing text available)"))
        txt_listing.configure(state="disabled")

        row = ctk.CTkFrame(dlg, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 16))

        def copy_all():
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(f"=== {gc}: {name} ===\n\n[Personal note]:\n{note}\n\n[Listing]:\n{listing}")
            self.app.log(f"Copied listing and note for {gc} to clipboard.", "info")

        ctk.CTkButton(row, text=tr("Copy all"), width=100, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER, command=copy_all).pack(side="left")
        ctk.CTkButton(row, text=tr("Close"), width=90, fg_color=_GREY_BTN, hover_color=_GREY_BTN_HOVER, command=dlg.destroy).pack(side="right")
