"""Drag-and-drop reordering of a list of row frames (accounts, templates, prompts)."""

from typing import Callable, List, Optional, Tuple

from gui import theme


class DragReorder:
    """
    Usage: call reset() when the list view is rebuilt, add_row(frame, index, *widgets) for every row
    (the widgets are the drag grips). A drop on another row calls on_move(from_index, to_index).
    """

    def __init__(self, get_count: Callable[[], int], on_move: Callable[[int, int], None]):
        self._get_count = get_count
        self._on_move = on_move
        self._rows: List[Tuple[object, int]] = []
        self._drag_idx: Optional[int] = None

    def reset(self) -> None:
        self._rows = []
        self._drag_idx = None

    def add_row(self, row_frame, idx: int, *grips) -> None:
        self._rows.append((row_frame, idx))
        for w in grips:
            w.bind("<Button-1>", lambda e, i=idx: self._start(i))
            w.bind("<B1-Motion>", self._motion)
            w.bind("<ButtonRelease-1>", self._release)

    # ------------------------------------------------------------------
    def _style(self, frame, color: str, width: int) -> None:
        try:
            frame.configure(border_color=color, border_width=width)
        except Exception:
            pass   # row was destroyed by a refresh

    def _start(self, idx: int) -> None:
        self._drag_idx = idx
        if 0 <= idx < len(self._rows):
            self._style(self._rows[idx][0], theme.ACCENT_BLUE, 2)

    def _target_at(self, y_root: int) -> Optional[int]:
        for frame, idx in self._rows:
            try:
                top = frame.winfo_rooty()
                if top <= y_root <= top + frame.winfo_height():
                    return idx
            except Exception:
                pass
        return None

    def _motion(self, event) -> None:
        if self._drag_idx is None:
            return
        target = self._target_at(event.y_root)
        for frame, idx in self._rows:
            if idx == self._drag_idx:
                self._style(frame, theme.ACCENT_BLUE, 2)
            elif idx == target:
                self._style(frame, theme.ACCENT_GREEN, 2)
            else:
                self._style(frame, theme.CARD_BORDER, 1)

    def _release(self, event) -> None:
        if self._drag_idx is None:
            return
        src = self._drag_idx
        self._drag_idx = None
        target = self._target_at(event.y_root)
        for frame, _ in self._rows:
            self._style(frame, theme.CARD_BORDER, 1)
        if target is not None and target != src and 0 <= target < self._get_count():
            self._on_move(src, target)
