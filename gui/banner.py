"""Hatched "needs your attention" banner: diagonal stripes behind a message and its buttons.

Used for things that wait for the user: an answer to a cache owner that was left pending, or a run that was
interrupted and can be resumed. One look for all of them, so they are recognised at a glance.
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable, List, Optional, Tuple

import customtkinter as ctk

import gui.theme as theme

BG = ("#fef3c7", "#241f10")          # warm dark base
STRIPE = ("#fde68a", "#352d14")      # slightly lighter diagonal stripes
BORDER = ("#d97706", "#8a6a1c")
TEXT = ("#92400e", "#f5c056")
HEIGHT = 46
STRIPE_GAP = 9


class HatchedBanner(tk.Canvas):
    """Canvas with a hatched background, a left-aligned message and right-aligned buttons."""

    def __init__(self, master, text: str = "", **kw):
        super().__init__(master, height=HEIGHT, bg=theme.resolve(BG), highlightthickness=0, bd=0, **kw)
        self._text_id = self.create_text(14, HEIGHT // 2, anchor="w", text=text, fill=theme.resolve(TEXT),
                                         font=ctk.CTkFont(size=12, weight="bold"))
        self._buttons: List[Tuple[ctk.CTkButton, int]] = []
        self.bind("<Configure>", lambda _e: self._layout())

    def set_text(self, text: str) -> None:
        self.itemconfigure(self._text_id, text=text)

    def add_button(self, text: str, command: Callable[[], None], *, width: int = 120,
                   fg_color: Optional[str] = None, hover_color: Optional[str] = None) -> ctk.CTkButton:
        """Buttons are added right to left (the first one added ends up right-most)."""
        btn = ctk.CTkButton(self, text=text, width=width, height=30, command=command, bg_color=theme.resolve(BG),
                            fg_color=fg_color or theme.ACCENT_GREEN,
                            hover_color=hover_color or theme.ACCENT_GREEN_HOVER)
        self._buttons.append((btn, int(btn.cget("width"))))        # width may have been widened to fit the label
        wid = self.create_window(0, HEIGHT // 2, anchor="e", window=btn)
        btn._banner_item = wid                                    # type: ignore[attr-defined]
        self._layout()
        return btn

    def _layout(self) -> None:
        w, h = max(self.winfo_width(), 2), HEIGHT
        self.delete("hatch")
        for x in range(-h, w, STRIPE_GAP):
            self.create_line(x, h, x + h, 0, fill=theme.resolve(STRIPE), width=1, tags="hatch")
        self.delete("frame")
        self.create_rectangle(0, 0, w - 1, h - 1, outline=theme.resolve(BORDER), tags="frame")
        self.tag_lower("hatch")
        right = w - 10
        for btn, bw in self._buttons:
            self.coords(btn._banner_item, right, h // 2)          # type: ignore[attr-defined]
            right -= bw + 8
        self.itemconfigure(self._text_id, width=max(right - 14, 60))
