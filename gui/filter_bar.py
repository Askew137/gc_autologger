"""
Cache type filter bar: one icon button per cache type group.

A LIT icon means "this type is processed", a dark icon means "caches of this type are skipped"
(logging, coordinate upload, copy user). "Select all" lights every icon, "Clear all" darkens them all.
The bar edits a core.config.FilterConfig object in place; the app keeps several bars in sync.

The icons are the Geocaching.com SVGs (assets/cache_types). On macOS they are shown through Tk's native "nsimage"
image type, which lets macOS render the SVG at the real screen resolution (an ordinary Tk bitmap is stretched 2x
on a retina display = blurry); elsewhere they are anti-aliased PIL bitmaps that CustomTkinter scales to the DPI. Eight icons fit in one row when there
is room, otherwise they wrap to 2 rows of 4.
"""

import os
import sys
import tkinter as tk
from typing import Callable, Dict, List, Optional

import customtkinter as ctk

from core.cache_types import CACHE_TYPE_GROUPS, CacheTypeGroup
from core.config import FilterConfig, get_bundle_dir
from gui import theme
from core.i18n import tr
from gui.help import help_button
from gui.svg_icon import Poly, dim_icon, load_svg, native_image, render_pil, split_icon, transform_icon

ICON_SIZE = 36            # icon edge in points
BTN_W, BTN_H = 44, 42     # button size in points
BTN_GAP = 4
PER_ROW_WRAPPED = 4
_LIT_BG = ("#dbeafe", "#1e3a5f")
_LIT_HOVER = ("#bfdbfe", "#274a78")
_LIT_BORDER = theme.ACCENT_BLUE
_DIM_BG = ("#e4e4e7", "#1b1b1b")
_DIM_HOVER = ("#d4d4d8", "#26262b")
_DIM_BORDER = ("#c4c4cc", "#2f2f33")
_IS_MAC = sys.platform == "darwin"


def _icon_polys(group: CacheTypeGroup) -> List[Poly]:
    """Polygons of a group's icon; a two-id group becomes one icon split by a thin diagonal line."""
    folder = os.path.join(get_bundle_dir(), "assets", "cache_types")
    parts = [load_svg(os.path.join(folder, f"{i}.svg")) for i in group.icon_ids]
    if len(parts) == 2:
        # keep the ring + coloured disc (first two polygons) in place, shift only each glyph towards "its" half
        def shifted(icon: List[Poly], d: float) -> List[Poly]:
            return icon[:2] + transform_icon(icon[2:], 0.78, d, d)
        return split_icon(shifted(parts[0], -5.0), shifted(parts[1], 5.0))
    return parts[0]


class _ImageToggle(ctk.CTkFrame):
    """
    Icon button: lit = type is processed, dark = skipped. A fixed-size frame (a CTkButton with an image grows by
    ~16 px of internal padding) holding the icon label.
    """

    def __init__(self, parent, lit: List[Poly], dim: List[Poly], command: Callable[[], None]):
        self._command = command
        self._excluded = False
        super().__init__(parent, width=BTN_W, height=BTN_H, corner_radius=8, border_width=1,
                         fg_color=_LIT_BG, border_color=_LIT_BORDER)
        self.pack_propagate(False)
        self._native = False
        if _IS_MAC:
            try:
                self._img_lit = native_image(self, lit, ICON_SIZE)
                self._img_dim = native_image(self, dim, ICON_SIZE)
                self._native = True
            except Exception:
                self._native = False       # Tk without nsimage: fall back to the bitmap below
        if self._native:
            self._label = tk.Label(self, image=self._img_lit, bg=theme.resolve(_LIT_BG), bd=0, highlightthickness=0)
        else:
            def image(polys):
                img = render_pil(polys, ICON_SIZE * 4)
                return ctk.CTkImage(light_image=img, dark_image=img, size=(ICON_SIZE, ICON_SIZE))
            self._img_lit, self._img_dim = image(lit), image(dim)
            self._label = ctk.CTkLabel(self, text="", image=self._img_lit, fg_color="transparent")
        self._label.place(relx=0.5, rely=0.5, anchor="center")
        cursor = "pointinghand" if _IS_MAC else "hand2"
        for w in (self, self._label):
            w.configure(cursor=cursor)
            w.bind("<Button-1>", lambda _e: self._command())
            w.bind("<Enter>", lambda _e: self._paint(True))
            w.bind("<Leave>", lambda _e: self._paint(False))

    def _paint(self, hover: bool) -> None:
        if self._excluded:
            fill, border = (_DIM_HOVER if hover else _DIM_BG), _DIM_BORDER
        else:
            fill, border = (_LIT_HOVER if hover else _LIT_BG), _LIT_BORDER
        self.configure(fg_color=fill, border_color=border)
        if self._native:
            self._label.configure(bg=theme.resolve(fill))

    def set_state(self, excluded: bool):
        self._excluded = excluded
        self._label.configure(image=self._img_dim if excluded else self._img_lit)
        self._paint(False)


class CacheTypeFilterBar(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        filters: FilterConfig,
        on_change: Optional[Callable[[], None]] = None,
        title: Optional[str] = None,
        force_columns: Optional[int] = None,
    ):
        super().__init__(parent, fg_color="transparent")
        self.filters = filters
        self.on_change = on_change
        self._buttons: Dict[str, tk.Widget] = {}
        self._columns = 0
        self._force_columns = force_columns
        self._relayout_job = None

        self._row = ctk.CTkFrame(self, fg_color="transparent")
        self._row.pack(anchor="w")
        for group in CACHE_TYPE_GROUPS:
            lit = _icon_polys(group)
            dim = dim_icon(lit, theme.resolve(_DIM_BG))
            self._buttons[group.key] = _ImageToggle(self._row, lit, dim, lambda k=group.key: self._toggle(k))

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.pack(anchor="w", fill="x", pady=(2, 0))
        if title:
            ctk.CTkLabel(controls, text=title, font=ctk.CTkFont(weight="bold", size=12)).pack(side="left", padx=(0, 8))
        self._locked = False
        self._all_buttons = [
            ctk.CTkButton(
                controls, text=tr("Select all"), width=68, height=24, font=ctk.CTkFont(size=11),
                fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, text_color_disabled=theme.TEXT_DISABLED,
                command=lambda: self._set_all(False)),
            ctk.CTkButton(
                controls, text=tr("Clear all"), width=62, height=24, font=ctk.CTkFont(size=11),
                fg_color=theme.CARD_BORDER, text_color=theme.TEXT_PRIMARY, text_color_disabled=theme.TEXT_DISABLED,
                command=lambda: self._set_all(True)),
        ]
        self._all_buttons[0].pack(side="left", padx=(0, 4))
        self._all_buttons[1].pack(side="left", padx=4)
        help_button(controls, "type_filter").pack(side="left", padx=(6, 0))

        self.refresh()
        self._layout(force_columns or len(CACHE_TYPE_GROUPS))
        if not force_columns:
            parent.bind("<Configure>", self._on_parent_resize, add="+")

    # ------------------------------------------------------------------ layout
    def _on_parent_resize(self, _event=None) -> None:
        # Many resize events arrive in a burst (window start-up, dragging the border): measure once, when Tk is idle.
        # Flushing the whole window synchronously here (update_idletasks) made every start take several seconds.
        if self._relayout_job is None:
            self._relayout_job = self.after_idle(self._relayout)

    def _relayout(self) -> None:
        self._relayout_job = None
        if self.winfo_exists():
            self._layout_for_width(self.master.winfo_width())

    def _layout_for_width(self, available: int) -> None:
        """One row if the real (measured) width of all buttons fits into what is left of the parent, else 4 + 4."""
        n = len(CACHE_TYPE_GROUPS)
        if available <= 1:
            self._layout(n)
            return
        one_row = sum(b.winfo_reqwidth() + BTN_GAP for b in self._buttons.values())
        room = available - max(self.winfo_x(), 0) - 16     # left offset of the bar + a right margin
        self._layout(n if one_row <= room else PER_ROW_WRAPPED)

    def _layout(self, columns: int) -> None:
        if columns == self._columns:
            return
        self._columns = columns
        for n, group in enumerate(CACHE_TYPE_GROUPS):
            btn = self._buttons[group.key]
            btn.grid(row=n // columns, column=n % columns, padx=(0, BTN_GAP), pady=(0, BTN_GAP))

    # ------------------------------------------------------------------ state
    def refresh(self) -> None:
        """Redraw all buttons from the shared FilterConfig."""
        for group in CACHE_TYPE_GROUPS:
            self._buttons[group.key].set_state(self.filters.excludes_group(group.key))

    def set_locked(self, locked: bool) -> None:
        """While a run uses the filter: the icons keep showing it but cannot be changed."""
        self._locked = locked
        for b in self._all_buttons:
            b.configure(state="disabled" if locked else "normal")
        cursor = "arrow" if locked else ("pointinghand" if _IS_MAC else "hand2")
        for btn in self._buttons.values():
            for w in (btn, btn._label):
                w.configure(cursor=cursor)

    def _toggle(self, key: str) -> None:
        if self._locked:
            return
        self.filters.set_group_excluded(key, not self.filters.excludes_group(key))
        self._changed()

    def _set_all(self, excluded: bool) -> None:
        if self._locked:
            return
        self.filters.set_all_excluded(excluded)
        self._changed()

    def _changed(self) -> None:
        self.refresh()
        if self.on_change:
            self.on_change()
