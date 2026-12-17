"""'Also for other accounts' row: the chosen accounts appear as rounded chips with a cross, and a "+ Add accounts" button
opens a small scrollable list with one checkbox per other account that has a stored password (works for 3 accounts as
well as for 15; the chips wrap to more lines when they do not fit). Never saved: every start of the app begins with
nothing chosen, so a run never touches a second account by accident."""

from typing import List

import customtkinter as ctk

from core.i18n import tr
import gui.theme as theme

MAX_LIST_HEIGHT = 260
ROW_HEIGHT = 34
_CHIP_BG = ("#dbeafe", "#1e3a5f")          # same blue as a lit cache type icon
_CHIP_OFF = ("#e4e4e7", "#1b1b1b")
_CROSS_HOVER = ("#fecaca", "#7f1d1d")


class AccountPicker(ctk.CTkFrame):
    def __init__(self, parent, label: str, hint: str = ""):
        super().__init__(parent, fg_color="transparent")
        self._label = label
        self._ticked = set()                       # usernames (lower case) the user ticked; survives refreshes
        self._vars = {}                            # username -> BooleanVar (kept while the popup is closed)
        self._accounts: List = []
        self._enabled = True
        self._popup = None
        self._chips: List[ctk.CTkFrame] = []         # the visible ones
        self._chip_widgets = {}                      # username -> chip, created once per account
        self._relayout_job = None
        self.grid_columnconfigure(1, weight=1)
        self._title = ctk.CTkLabel(self, text=label, font=ctk.CTkFont(weight="bold"))
        self._title.grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=(4, 0))
        self._flow = ctk.CTkFrame(self, fg_color="transparent")
        self._flow.grid(row=0, column=1, sticky="w")
        self._button = ctk.CTkButton(
            self._flow, text=tr("+ Add accounts"), width=130, height=28, fg_color="transparent", border_width=1,
            border_color=theme.ACCENT_BLUE, text_color=theme.TEXT_PRIMARY, text_color_disabled=theme.TEXT_DISABLED,
            hover_color=_CHIP_BG, command=self._toggle_popup)
        self._none = ctk.CTkLabel(self, text=tr("(add another account with a password in Config & accounts)"),
                                  text_color=theme.TEXT_MUTED, font=ctk.CTkFont(size=12))
        self.refresh([], "")
        parent.bind("<Configure>", self._schedule_relayout, add="+")

    # ------------------------------------------------------------------ data
    def refresh(self, accounts: List, active_username: str) -> None:
        """Rebuild for the current accounts; the active account is not offered (it always runs)."""
        self._discard_popup()
        active = (active_username or "").lower()
        self._accounts = [a for a in accounts if a.password and a.username.lower() != active]
        self._ticked &= {a.username.lower() for a in self._accounts}
        self._vars = {a.username: ctk.BooleanVar(value=a.username.lower() in self._ticked) for a in self._accounts}
        for chip in self._chip_widgets.values():        # the account list changed: start with fresh chips
            chip.destroy()
        self._chip_widgets = {}
        if self._accounts:
            self._none.grid_remove()
            self._flow.grid()
        else:
            self._flow.grid_remove()
            self._none.grid(row=0, column=1, sticky="w")
        self._rebuild_chips()

    def selected(self) -> List[str]:
        """Usernames ticked, in the order of the account list."""
        return [name for name, var in self._vars.items() if var.get()]

    def _on_tick(self, acc) -> None:
        (self._ticked.add if self._vars[acc.username].get() else self._ticked.discard)(acc.username.lower())
        self._rebuild_chips()

    def _untick(self, acc) -> None:
        """Cross on a chip. The chip (and the button that called us) is destroyed by the rebuild, so wait until the
        button has finished handling its own click."""
        def apply():
            if self._enabled and acc.username in self._vars:
                self._vars[acc.username].set(False)
                self._on_tick(acc)
        self.after(20, apply)

    def _set_all(self, value: bool) -> None:
        for acc in self._accounts:
            self._vars[acc.username].set(value)
            (self._ticked.add if value else self._ticked.discard)(acc.username.lower())
        self._rebuild_chips()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self._title.configure(text_color=theme.TEXT_PRIMARY if enabled else theme.TEXT_MUTED)
        self._button.configure(state="normal" if enabled else "disabled")
        if not enabled:
            self._close_popup()
        self._rebuild_chips()

    # ------------------------------------------------------------------ chips
    def _make_chip(self, acc) -> ctk.CTkFrame:
        chip = ctk.CTkFrame(self._flow, corner_radius=14, border_width=1, fg_color=_CHIP_BG, border_color=theme.ACCENT_BLUE)
        chip._name_label = ctk.CTkLabel(chip, text=acc.username, font=ctk.CTkFont(size=12), text_color=theme.TEXT_PRIMARY)
        chip._name_label.pack(side="left", padx=(12, 2), pady=3)
        chip._cross = ctk.CTkButton(
            chip, text="✕", width=22, height=22, corner_radius=11, fg_color="transparent", hover_color=_CROSS_HOVER,
            text_color=theme.TEXT_PRIMARY, text_color_disabled=theme.TEXT_DISABLED, font=ctk.CTkFont(size=11),
            command=lambda a=acc: self._untick(a))
        chip._cross.pack(side="left", padx=(0, 5), pady=2)
        return chip

    def _rebuild_chips(self) -> None:
        """Show a chip for every ticked account. Chips are created once per account and only shown / hidden afterwards
        (destroying and re-creating widgets all the time is what Tk on macOS dislikes most)."""
        wanted = set(self.selected())
        for acc in self._accounts:
            if acc.username not in self._chip_widgets:
                self._chip_widgets[acc.username] = self._make_chip(acc)
        self._chips = []
        for acc in self._accounts:
            chip = self._chip_widgets[acc.username]
            if acc.username in wanted:
                chip.configure(fg_color=_CHIP_BG if self._enabled else _CHIP_OFF,
                               border_color=theme.ACCENT_BLUE if self._enabled else theme.CARD_BORDER)
                chip._name_label.configure(text_color=theme.TEXT_PRIMARY if self._enabled else theme.TEXT_MUTED)
                chip._cross.configure(state="normal" if self._enabled else "disabled")
                self._chips.append(chip)
            else:
                chip.grid_forget()
        self._relayout()        # at once (not only when idle): the chips must be in place when this returns

    def _schedule_relayout(self, _event=None) -> None:
        if self._relayout_job is None:
            self._relayout_job = self.after_idle(self._relayout)

    def _relayout(self) -> None:
        """Chips and the add button flow into as many lines as the width of the tab needs."""
        if self._relayout_job is not None:
            self.after_cancel(self._relayout_job)
            self._relayout_job = None
        if not self.winfo_exists():
            return
        avail = max(320, self.master.winfo_width() - self._title.winfo_reqwidth() - 60)
        x = row = col = 0
        for w in self._chips + [self._button]:
            w.grid_forget()
            width = w.winfo_reqwidth() + 8
            if col and x + width > avail:
                row, col, x = row + 1, 0, 0
            w.grid(row=row, column=col, padx=(0, 8), pady=2, sticky="w")
            col, x = col + 1, x + width

    # ------------------------------------------------------------------ popup
    def _popup_visible(self) -> bool:
        return self._popup is not None and self._popup.winfo_exists() and bool(self._popup.winfo_viewable())

    def _toggle_popup(self) -> None:
        if self._popup_visible():
            self._close_popup()
            return
        if self._popup is None or not self._popup.winfo_exists():
            self._build_popup()
        pop = self._popup
        pop.update_idletasks()
        x = self._button.winfo_rootx()
        y = self._button.winfo_rooty() + self._button.winfo_height() + 4
        x = max(0, min(x, pop.winfo_screenwidth() - pop.winfo_reqwidth() - 10))
        y = max(25, min(y, pop.winfo_screenheight() - pop.winfo_reqheight() - 80))
        pop.geometry(f"+{x}+{y}")
        pop.deiconify()
        pop.lift()
        pop.focus_force()

    def _build_popup(self) -> None:
        """Built once per account list and then only hidden / shown (rebuilt in refresh())."""
        top = self.winfo_toplevel()
        pop = ctk.CTkToplevel(top)
        pop.withdraw()
        pop.title(self._label.rstrip(":"))
        pop.transient(top)
        pop.resizable(False, False)
        pop.configure(fg_color=theme.CARD_BG)
        pop.protocol("WM_DELETE_WINDOW", self._close_popup)
        pop.bind("<Escape>", lambda _e: self._close_popup())
        self._popup = pop

        height = min(MAX_LIST_HEIGHT, len(self._accounts) * ROW_HEIGHT + 8)
        box = ctk.CTkScrollableFrame(pop, width=280, height=height, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        for acc in self._accounts:
            ctk.CTkCheckBox(box, text=acc.username, variable=self._vars[acc.username],
                            command=lambda a=acc: self._on_tick(a)).pack(anchor="w", pady=4, padx=4)
        row = ctk.CTkFrame(pop, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=(4, 10))
        ctk.CTkButton(row, text=tr("Select all"), width=90, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY,
                      command=lambda: self._set_all(True)).pack(side="left")
        ctk.CTkButton(row, text=tr("Clear all"), width=90, fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY,
                      command=lambda: self._set_all(False)).pack(side="left", padx=6)
        ctk.CTkButton(row, text=tr("Done"), width=80, command=self._close_popup).pack(side="right")

    def _close_popup(self) -> None:
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.withdraw()

    def _discard_popup(self) -> None:
        """The account list changed: the list window has to be built again next time."""
        pop, self._popup = self._popup, None
        if pop is not None and pop.winfo_exists():
            pop.destroy()
