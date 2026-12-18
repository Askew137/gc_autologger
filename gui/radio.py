"""Radio button that is drawn completely.

CustomTkinter draws the circle exactly as wide as its canvas; with a thick "checked" ring on a retina screen (macOS) the
last pixel column at the right edge is cut off, so the ring looks flat on one side. One extra pixel of canvas fixes it
(measured on macOS / Tk 9; on other systems it is just an invisible 1 px of space)."""

import customtkinter as ctk


class RadioButton(ctk.CTkRadioButton):
    def _draw(self, no_color_updates=False):
        super()._draw(no_color_updates)
        self._canvas.configure(width=self._apply_widget_scaling(self._radiobutton_width) + 1)
