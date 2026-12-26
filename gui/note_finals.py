"""Dialog of the GPX merge: caches whose final is only in the text of the note - which of them to use."""
import webbrowser
from typing import List

import customtkinter as ctk

from core.gpx_merge import NoteFinal
from core.gpx_parser import format_coords_dm
from core.i18n import tr
from gui import theme


class NoteFinalsDialog:
    """result = the ticked GC codes ([] when nothing is to be used or the window was closed)."""

    def __init__(self, parent, found: List[NoteFinal]):
        self.result: List[str] = []
        self.vars = {}
        reasons = {"bad": tr("the note calls the coordinates wrong"), "far": tr("suspiciously far away"),
                   "several": tr("several coordinates in the note")}
        self.win = ctk.CTkToplevel(parent)
        self.win.title(tr("Finals from notes"))
        self.win.transient(parent)
        self.win.geometry("820x600")
        self.win.minsize(560, 360)
        ctk.CTkLabel(self.win, justify="left", wraplength=770, text=tr(
            "{n} caches have no final in the files, only coordinates in the text of the note. Tick those whose coordinates are "
            "the final. The doubtful ones are at the top and not ticked. Clicking a note opens the cache on the web.",
            n=len(found))).pack(anchor="w", padx=18, pady=(14, 8))

        # the buttons first, so that the list and not they give way in a small window
        row = ctk.CTkFrame(self.win, fg_color="transparent")
        row.pack(side="bottom", fill="x", padx=18, pady=(8, 14))
        plain = {"fg_color": theme.CARD_BORDER, "text_color": theme.TEXT_PRIMARY}
        ctk.CTkButton(row, text=tr("Select all"), width=100, command=lambda: self._set_all(True), **plain).pack(side="left")
        ctk.CTkButton(row, text=tr("Clear all"), width=100, command=lambda: self._set_all(False), **plain).pack(side="left", padx=8)
        self.btn_ok = ctk.CTkButton(row, text="", width=150, command=self._ok)
        self.btn_ok.pack(side="right")
        ctk.CTkButton(row, text=tr("Use none"), width=110, command=self.win.destroy, **plain).pack(side="right", padx=8)

        box = ctk.CTkScrollableFrame(self.win)
        box.pack(fill="both", expand=True, padx=18)
        for f in sorted(found, key=lambda f: not f.doubt):
            var = self.vars[f.code] = ctk.BooleanVar(value=not f.doubt)
            where = format_coords_dm(*f.point) + (f"  ({f.distance:,.0f} m)".replace(",", " ") if f.distance is not None else "")
            ctk.CTkCheckBox(box, text=f"{f.code}  {where}  {f.name}", variable=var, command=self._count).pack(anchor="w", pady=(8, 0))
            note = " / ".join(part.strip() for part in f.note.splitlines() if part.strip())
            text = (reasons[f.doubt].capitalize() + ": " if f.doubt else "") + note
            lbl = ctk.CTkLabel(box, text=text, justify="left", anchor="w", wraplength=700, font=ctk.CTkFont(size=12), cursor="hand2",
                               text_color=theme.ACCENT_YELLOW if f.doubt else theme.TEXT_MUTED)
            lbl.pack(anchor="w", padx=(32, 0))
            lbl.bind("<Button-1>", lambda _e, code=f.code: webbrowser.open(f"https://coord.info/{code}"))
        self.win.bind("<Escape>", lambda _e: self.win.destroy())
        self._count()

    def _count(self):
        self.btn_ok.configure(text=tr("Use selected ({n})", n=sum(v.get() for v in self.vars.values())))

    def _set_all(self, on: bool):
        for var in self.vars.values():
            var.set(on)
        self._count()

    def _ok(self):
        self.result = [code for code, var in self.vars.items() if var.get()]
        self.win.destroy()

    def ask(self) -> List[str]:
        self.win.update_idletasks()
        try:
            self.win.grab_set()
        except Exception:
            pass
        self.win.wait_window()
        return self.result
