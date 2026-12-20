"""Small dialog: choose one of your bookmark lists from a drop-down, or create a new one."""
from typing import Dict, List, Optional, Tuple

import customtkinter as ctk

from core.i18n import tr
from gui import theme


class ListPickerDialog:
    """result = ("existing", name) | ("new", name) | None (cancelled). Use ask() to show it modally."""

    def __init__(self, parent, lists: List[Dict], current: str = "", title: str = "", prompt: str = ""):
        self.result: Optional[Tuple[str, str]] = None
        self._new_label = tr("➕ New list...")
        self._names = [str(item.get("name", "")) for item in lists if item.get("name")]
        self.win = ctk.CTkToplevel(parent)
        self.win.title(title or tr("Copy to a list"))
        self.win.transient(parent)
        self.win.resizable(False, False)
        ctk.CTkLabel(self.win, text=prompt, wraplength=360, justify="left").pack(anchor="w", padx=18, pady=(16, 8))
        values = self._names + [self._new_label]
        self.combo = ctk.CTkComboBox(self.win, values=values, width=360, state="readonly", command=self._on_pick)
        self.combo.pack(padx=18, pady=4)
        self.entry = ctk.CTkEntry(self.win, width=360, placeholder_text=tr("Name of the new list"))
        start = current if current in self._names else (self._names[0] if self._names else self._new_label)
        self.combo.set(start)
        self.error = ctk.CTkLabel(self.win, text="", text_color=theme.ACCENT_RED, font=ctk.CTkFont(size=12))
        self.error.pack(anchor="w", padx=18)
        row = ctk.CTkFrame(self.win, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(4, 14))
        ctk.CTkButton(row, text=tr("Cancel"), width=90, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY,
                      command=self._cancel).pack(side="right", padx=(8, 0))
        ctk.CTkButton(row, text=tr("OK"), width=90, command=self._ok).pack(side="right")
        self.win.bind("<Escape>", lambda _e: self._cancel())
        self.win.bind("<Return>", lambda _e: self._ok())
        self._on_pick(start)

    def _on_pick(self, choice: str):
        if choice == self._new_label:
            self.entry.pack(padx=18, pady=(4, 0), before=self.error)
            self.entry.focus_set()
        else:
            self.entry.pack_forget()
        self.error.configure(text="")

    def _ok(self):
        choice = self.combo.get()
        if choice == self._new_label:
            name = self.entry.get().strip()
            if not name:
                self.error.configure(text=tr("Type a name for the new list."))
                return
            existing = next((n for n in self._names if n.casefold() == name.casefold()), None)
            self.result = ("existing", existing) if existing else ("new", name)
        else:
            self.result = ("existing", choice)
        self.win.destroy()

    def _cancel(self):
        self.result = None
        self.win.destroy()

    def ask(self) -> Optional[Tuple[str, str]]:
        self.win.update_idletasks()
        try:
            self.win.grab_set()
        except Exception:
            pass
        self.win.wait_window()
        return self.result
