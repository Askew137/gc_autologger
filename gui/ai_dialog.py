"""Pop-up for adding / editing one saved AI assistant (provider, address, model, API key, thinking budget)."""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox
from typing import Callable, Dict, List, Optional

import customtkinter as ctk

import gui.theme as theme
from core.ai_service import AiService
from core.config import AiConfig, AiProfile

PROVIDERS = ["OpenAI / MetaCentrum / Custom", "Google Gemini"]
_GREY, _GREY_HOVER = "#2f2f33", "#3a3a40"


def _format_budget(val: float, o_series: bool = False) -> str:
    """Plain description of the slider value (no timing promises: the speed depends on the model and the question)."""
    tokens = int(round(val / 128.0) * 128)
    if o_series:                                       # how the value is passed to OpenAI o1/o3/o4 models
        return "reasoning effort: " + ("low" if tokens <= 0 else "high" if tokens > 2048 else "medium")
    if tokens <= 0:
        return "0 - thinking off"
    return f"{tokens:,} tokens".replace(",", " ")


class AiAssistantDialog:
    """Modal editor. `existing` is None for a new assistant. `on_save(values)` gets a dict with the new field values
    (name, provider, base_url, model, api_key, thinking_budget); `taken_names` are the names of the other assistants."""

    def __init__(self, app, existing: Optional[AiProfile], taken_names: List[str],
                 on_save: Callable[[Dict[str, object]], None]):
        self.app = app
        self._on_save = on_save
        self._taken = {n.lower() for n in taken_names}
        prof = existing or AiProfile(name=app.config.unique_ai_profile_name())

        win = self.win = ctk.CTkToplevel(app.root)
        win.title("Edit AI assistant" if existing else "Add AI assistant")
        win.resizable(False, False)
        win.transient(app.root)
        win.configure(fg_color=theme.CARD_BG)
        w, h = 620, 440
        app._center_toplevel(win, w, h)
        win.after(100, win.grab_set)

        ctk.CTkLabel(win, text=win.title(), font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=20, pady=(16, 6))

        grid = ctk.CTkFrame(win, fg_color="transparent")
        grid.pack(fill="x", padx=14)
        bold = ctk.CTkFont(weight="bold")

        def label(row, text):
            ctk.CTkLabel(grid, text=text, font=bold).grid(row=row, column=0, padx=6, pady=6, sticky="w")

        label(0, "Name:")
        self.name = ctk.CTkEntry(grid, width=300, placeholder_text="e.g. Groq")
        self.name.insert(0, prof.name)
        self.name.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        label(1, "Provider:")
        self.provider = ctk.CTkComboBox(grid, values=PROVIDERS, width=300, command=self._on_provider)
        self.provider.set(PROVIDERS[1] if prof.provider == "gemini" else PROVIDERS[0])
        self.provider.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        label(2, "Base URL (optional):")
        self.base_url = ctk.CTkEntry(grid, width=400, placeholder_text="e.g. https://api.groq.com/openai/v1 (empty = OpenAI)")
        self.base_url.insert(0, prof.base_url)
        self.base_url.grid(row=2, column=1, padx=6, pady=6, sticky="w")

        label(3, "Model name:")
        model_box = ctk.CTkFrame(grid, fg_color="transparent")
        model_box.grid(row=3, column=1, padx=6, pady=6, sticky="w")
        self.model = ctk.CTkEntry(model_box, width=300, placeholder_text="e.g. gpt-4o-mini or llama-3.3-70b-versatile")
        self.model.insert(0, prof.model or ("gemini-2.5-flash" if prof.provider == "gemini" else "gpt-4o-mini"))
        self.model.bind("<KeyRelease>", lambda _e: self._update_budget_limits())
        self.model.bind("<FocusOut>", lambda _e: self._update_budget_limits())
        self.model.pack(side="left")
        self.btn_models = ctk.CTkButton(model_box, text="Load list", width=90, height=28, fg_color=_GREY,
                                        hover_color=_GREY_HOVER, command=self._load_models)
        self.btn_models.pack(side="left", padx=6)

        label(4, "API key:")
        key_box = ctk.CTkFrame(grid, fg_color="transparent")
        key_box.grid(row=4, column=1, padx=6, pady=6, sticky="w")
        self.key = ctk.CTkEntry(key_box, width=330, show="*", placeholder_text="Paste the API key / token here")
        self.key.insert(0, prof.api_key)
        self.key.pack(side="left")
        self.btn_eye = ctk.CTkButton(key_box, text="", width=36, height=28, fg_color=_GREY, hover_color=_GREY_HOVER,
                                     command=self._toggle_key)
        self.btn_eye.pack(side="left", padx=6)
        app._set_button_svg(self.btn_eye, "eye")

        label(5, "Thinking budget:")
        tb = ctk.CTkFrame(grid, fg_color="transparent")
        tb.grid(row=5, column=1, padx=6, pady=6, sticky="w")
        self.budget = ctk.CTkSlider(tb, from_=0, to=8192, number_of_steps=64, width=220, command=self._on_budget)
        self.budget.set(prof.thinking_budget)
        self.budget.pack(side="left")
        self.lbl_budget = ctk.CTkLabel(tb, text=_format_budget(prof.thinking_budget), font=ctk.CTkFont(size=12))
        self.lbl_budget.pack(side="left", padx=10)
        self.lbl_budget_hint = ctk.CTkLabel(grid, text="", font=ctk.CTkFont(size=11), text_color=theme.TEXT_MUTED,
                                            wraplength=420, justify="left", anchor="w")
        self.lbl_budget_hint.grid(row=6, column=1, padx=6, pady=(0, 4), sticky="w")
        self._update_budget_limits()

        ctk.CTkLabel(
            win, text="The key is stored in config.json on this computer and sent only to the service above.",
            font=ctk.CTkFont(size=11), text_color=theme.TEXT_MUTED, wraplength=560, justify="left"
        ).pack(anchor="w", padx=20, pady=(6, 0))

        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=20, pady=16)
        ctk.CTkButton(buttons, text="Save", width=100, fg_color=theme.ACCENT_GREEN,
                      hover_color=theme.ACCENT_GREEN_HOVER, command=self._save).pack(side="left")
        ctk.CTkButton(buttons, text="Cancel", width=90, fg_color=_GREY, hover_color=_GREY_HOVER,
                      command=win.destroy).pack(side="left", padx=8)
        self.btn_test = ctk.CTkButton(buttons, text="Test connection", width=140, fg_color=_GREY,
                                      hover_color=_GREY_HOVER, command=self._test)
        self.btn_test.pack(side="right")
        self.lbl_status = ctk.CTkLabel(win, text="", font=ctk.CTkFont(size=12), text_color=theme.TEXT_MUTED,
                                       wraplength=560, justify="left")
        self.lbl_status.pack(side="bottom", anchor="w", padx=20)
        win.bind("<Escape>", lambda _e: win.destroy())
        self.name.focus_set()

    # ---- helpers ---------------------------------------------------------
    @property
    def _is_gemini(self) -> bool:
        return "gemini" in self.provider.get().lower()

    def _set(self, entry: ctk.CTkEntry, text: str) -> None:
        entry.delete(0, "end")
        entry.insert(0, text)

    def _on_provider(self, _choice: str) -> None:
        model = self.model.get().strip().lower()
        if self._is_gemini and (not model or "gpt" in model):
            self._set(self.model, "gemini-2.5-flash")
        elif not self._is_gemini and (not model or "gemini" in model):
            self._set(self.model, "gpt-4o-mini")
        self._update_budget_limits()

    def _toggle_key(self) -> None:
        hidden = self.key.cget("show") == "*"
        self.key.configure(show="" if hidden else "*")
        self.app._set_button_svg(self.btn_eye, "eye_off" if hidden else "eye")

    def _on_budget(self, val: float) -> None:
        self.lbl_budget.configure(text=_format_budget(val, self._is_o_series))

    @property
    def _is_o_series(self) -> bool:
        return not self._is_gemini and self.model.get().strip().lower().startswith(("o1", "o3", "o4"))

    def _update_budget_limits(self) -> None:
        """The slider only matters for Gemini (thinking token budget) and OpenAI o-series (reasoning effort);
        every other model ignores it, so it is disabled there instead of pretending to do something."""
        model = self.model.get().strip().lower()
        low, top, steps = 0, 8192, 64
        if self._is_gemini:
            if "pro" in model:
                low, top, steps = 128, 24576, 96            # Gemini Pro always thinks
            elif "1.5" in model:
                top = 0                                      # older Gemini models cannot think
        elif not self._is_o_series:
            top = 0
        if top == 0:
            self.budget.configure(state="disabled")
            self.lbl_budget.configure(text="Not used by this model" if not self._is_gemini else "Not supported by this model")
            self.lbl_budget_hint.configure(text="Only Gemini and OpenAI o-series models use this setting.")
            return
        self.budget.configure(state="normal", from_=low, to=top, number_of_steps=max(1, (top - low) // 128))
        cur = self.budget.get()
        self.budget.set(min(max(cur, low), top))
        self._on_budget(self.budget.get())
        if self._is_gemini:
            self.lbl_budget_hint.configure(
                text="How many tokens the model may spend thinking before it answers. More is slower and costs more "
                     "of the free quota; short answers from a listing need little." + (" This model always thinks." if low else ""))
        else:
            self.lbl_budget_hint.configure(text="Passed on as the reasoning effort (low / medium / high).")

    def _values(self) -> Dict[str, object]:
        return {
            "name": self.name.get().strip(),
            "provider": "gemini" if self._is_gemini else "openai",
            "base_url": self.base_url.get().strip(),
            "model": self.model.get().strip(),
            "api_key": self.key.get().strip(),
            "thinking_budget": max(0, int(round(self.budget.get() / 128.0) * 128)),
        }

    # ---- actions ---------------------------------------------------------
    def _config_from_form(self) -> AiConfig:
        v = self._values()
        return AiConfig(enabled=True, provider=str(v["provider"]), base_url=str(v["base_url"]), model=str(v["model"]),
                        api_key=str(v["api_key"]), thinking_budget=int(v["thinking_budget"]),
                        system_prompts=self.app.config.ai.system_prompts, system_prompt=self.app.config.ai.system_prompt)

    def _load_models(self) -> None:
        """Ask the service for the models the key can use and let the user pick one (no typing of names)."""
        cfg = self._config_from_form()
        if not cfg.api_key:
            messagebox.showwarning("AI models", "Paste the API key first, the list is read with it.", parent=self.win)
            return
        self.btn_models.configure(state="disabled", text="Loading...")
        self.lbl_status.configure(text="Asking the service for its models...", text_color=theme.TEXT_MUTED)

        def worker():
            ok, res = AiService.list_models(cfg)

            def done():
                if not self.win.winfo_exists():
                    return
                self.btn_models.configure(state="normal", text="Load list")
                if ok:
                    self.lbl_status.configure(text=f"{len(res)} models available.", text_color=theme.TEXT_MUTED)
                    self._pick_model(res)
                else:
                    self.lbl_status.configure(text=f"Failed: {res}"[:300], text_color=theme.ACCENT_RED)
            self.app.root.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _pick_model(self, ids: List[str]) -> None:
        """Small searchable list of model names; a click fills the Model field."""
        dlg = ctk.CTkToplevel(self.win)
        dlg.title("Choose a model")
        dlg.geometry("460x520")
        dlg.transient(self.win)
        dlg.grab_set()
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        search = ctk.CTkEntry(dlg, placeholder_text="Search…")
        search.pack(fill="x", padx=14, pady=(14, 8))
        holder = ctk.CTkFrame(dlg, fg_color="transparent")
        holder.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        # a plain Listbox scrolls natively (mouse wheel, trackpad, arrow keys), a stack of buttons did not
        lst = tk.Listbox(holder, bg="#1b1b1f", fg="#e4e4e7", selectbackground=theme.ACCENT_BLUE,
                         selectforeground="#ffffff", activestyle="none", borderwidth=0, highlightthickness=0,
                         font=("Menlo", 13), exportselection=False)
        bar = ctk.CTkScrollbar(holder, command=lst.yview)
        lst.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        lst.pack(side="left", fill="both", expand=True)
        shown: List[str] = []

        def choose(_e=None) -> None:
            sel = lst.curselection()
            if not sel:
                return
            self._set(self.model, shown[sel[0]])
            self._update_budget_limits()
            dlg.destroy()

        last_query: List[Optional[str]] = [None]

        def fill(_e=None) -> None:
            q = search.get().strip().lower()
            if q == last_query[0]:                    # arrow keys etc. did not change the text: keep the selection
                return
            last_query[0] = q
            shown[:] = [i for i in ids if q in i.lower()]
            lst.delete(0, "end")
            for name in shown:
                lst.insert("end", "  " + name)
            if shown:
                lst.selection_set(0)

        def move(step: int) -> str:
            sel = lst.curselection()
            idx = max(0, min(len(shown) - 1, (sel[0] if sel else -1) + step))
            lst.selection_clear(0, "end")
            lst.selection_set(idx)
            lst.see(idx)
            return "break"

        lst.bind("<ButtonRelease-1>", choose)
        lst.bind("<Return>", choose)
        search.bind("<Return>", choose)
        search.bind("<Down>", lambda _e: move(1))
        search.bind("<Up>", lambda _e: move(-1))
        search.bind("<KeyRelease>", fill)
        fill()
        search.focus_set()

    def _save(self) -> None:
        v = self._values()
        if not v["name"]:
            messagebox.showwarning("AI assistant", "Give the assistant a name.", parent=self.win)
            return
        if str(v["name"]).lower() in self._taken:
            messagebox.showwarning("AI assistant", f"There is already an assistant called '{v['name']}'.", parent=self.win)
            return
        self._on_save(v)
        self.win.destroy()

    def _test(self) -> None:
        cfg = self._config_from_form()
        if not cfg.api_key:
            messagebox.showwarning("AI test", "Enter an API key first.", parent=self.win)
            return
        self.btn_test.configure(state="disabled", text="Testing...")
        self.lbl_status.configure(text="Contacting the AI service...", text_color=theme.TEXT_MUTED)

        def worker():
            ok, msg = AiService.test_connection(cfg)

            def done():
                if not self.win.winfo_exists():
                    return
                self.btn_test.configure(state="normal", text="Test connection")
                self.lbl_status.configure(text=("Works: " if ok else "Failed: ") + msg[:300],
                                          text_color=theme.ACCENT_GREEN if ok else theme.ACCENT_RED)
            self.app.root.after(0, done)

        threading.Thread(target=worker, daemon=True).start()
