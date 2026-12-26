"""
Theme colors and visual styles for GC Autologger.

Every colour is a (light, dark) pair: CustomTkinter widgets accept such a tuple directly and pick the right half
for the current appearance mode. Native Tk / canvas / PIL code needs one plain colour: use resolve().
"""
import customtkinter as ctk


def is_dark() -> bool:
    return ctk.get_appearance_mode() != "Light"


def resolve(colour):
    """(light, dark) pair -> the colour for the current mode; plain strings pass through."""
    if isinstance(colour, (tuple, list)):
        return colour[1] if is_dark() else colour[0]
    return colour


# Palette: (light, dark); the light half is a warm "sand" with petrol buttons
DARK_BG = ("#f0e8dc", "#121212")
CARD_BG = ("#fffaf2", "#1e1e1e")
CARD_BORDER = ("#ece1d0", "#2a2a2a")
BG_TERTIARY = ("#ece1d0", "#2a2a2a")
HEADER_BG = ("#e6d9c6", "#181818")
ACCENT_GREEN = ("#42691f", "#1db954")
ACCENT_GREEN_HOVER = ("#3a5b1d", "#1aa34a")
ACCENT_BLUE = ("#2f5d62", "#3b82f6")
ACCENT_BLUE_HOVER = ("#23474b", "#2563eb")
ACCENT_RED = ("#a63725", "#ef4444")
ACCENT_RED_HOVER = ("#8f3021", "#dc2626")
ACCENT_YELLOW = ("#865000", "#f59e0b")
TEXT_PRIMARY = ("#2d241a", "#ffffff")
TEXT_MUTED = ("#635543", "#9ca3af")
INPUT_BG = ("#ffffff", "#262626")
INPUT_BORDER = ("#cdbb9f", "#3f3f46")

# Extra pairs used in several windows
NEUTRAL_BTN = ("#75664f", "#2f2f33")          # grey button (light text on it in both modes)
NEUTRAL_BTN_HOVER = ("#5e523f", "#3a3a40")
TEXT_DISABLED = ("#9f917c", "#6b7280")

HEADER_ICON = ("#635543", "#e5e7eb")
HEADER_ICON_BG = ("#fbe3b5", "#3b82f6")       # under the gear while the settings are open

# Status colors for logs (plain colours: used for Tk text tags, one per mode)
LOG_COLORS = {
    "info": ("#23474b", "#93c5fd"),
    "success": ("#3a5b1d", "#4ade80"),
    "warning": ("#865000", "#fde047"),
    "error": ("#8f3021", "#f87171"),
}


# Light colours of the CustomTkinter widgets themselves; its own light theme is a mix of greys and another blue.
_EDGE, _WHITE = "#86745a", "#ffffff"
_WIDGETS_LIGHT = {
    "CTk": {"fg_color": DARK_BG[0]},
    "CTkToplevel": {"fg_color": DARK_BG[0]},
    "CTkFrame": {"fg_color": CARD_BG[0], "top_fg_color": "#faf3e8", "border_color": INPUT_BORDER[0]},
    "CTkButton": {"fg_color": ACCENT_BLUE[0], "hover_color": ACCENT_BLUE_HOVER[0], "border_color": INPUT_BORDER[0],
                  "text_color": _WHITE, "text_color_disabled": "#c3d6d8"},
    "CTkLabel": {"text_color": TEXT_PRIMARY[0]},
    "CTkEntry": {"fg_color": INPUT_BG[0], "border_color": INPUT_BORDER[0], "text_color": TEXT_PRIMARY[0],
                 "placeholder_text_color": TEXT_MUTED[0]},
    "CTkCheckBox": {"fg_color": ACCENT_BLUE[0], "hover_color": ACCENT_BLUE_HOVER[0], "border_color": _EDGE,
                    "checkmark_color": _WHITE, "text_color": TEXT_PRIMARY[0], "text_color_disabled": TEXT_DISABLED[0]},
    "CTkRadioButton": {"fg_color": ACCENT_BLUE[0], "hover_color": ACCENT_BLUE_HOVER[0], "border_color": _EDGE,
                       "text_color": TEXT_PRIMARY[0], "text_color_disabled": TEXT_DISABLED[0]},
    "CTkSwitch": {"fg_color": _EDGE, "progress_color": ACCENT_BLUE[0], "button_color": _WHITE, "button_hover_color": _WHITE,
                  "text_color": TEXT_PRIMARY[0], "text_color_disabled": TEXT_DISABLED[0]},
    "CTkProgressBar": {"fg_color": CARD_BORDER[0], "progress_color": ACCENT_BLUE[0], "border_color": INPUT_BORDER[0]},
    "CTkSlider": {"fg_color": CARD_BORDER[0], "progress_color": ACCENT_BLUE[0], "button_color": ACCENT_BLUE[0],
                  "button_hover_color": ACCENT_BLUE_HOVER[0]},
    "CTkOptionMenu": {"fg_color": ACCENT_BLUE[0], "button_color": ACCENT_BLUE_HOVER[0], "button_hover_color": ACCENT_BLUE_HOVER[0],
                      "text_color": _WHITE, "text_color_disabled": "#c3d6d8"},
    "CTkComboBox": {"fg_color": INPUT_BG[0], "border_color": INPUT_BORDER[0], "button_color": INPUT_BORDER[0],
                    "button_hover_color": _EDGE, "text_color": TEXT_PRIMARY[0], "text_color_disabled": TEXT_DISABLED[0]},
    "CTkScrollbar": {"button_color": INPUT_BORDER[0], "button_hover_color": _EDGE},
    "CTkSegmentedButton": {"fg_color": "#e2d5c0", "selected_color": CARD_BG[0], "selected_hover_color": CARD_BG[0],
                           "unselected_color": "#e2d5c0", "unselected_hover_color": CARD_BORDER[0],
                           "text_color": TEXT_PRIMARY[0], "text_color_disabled": TEXT_DISABLED[0]},
    "CTkTextbox": {"fg_color": INPUT_BG[0], "border_color": INPUT_BORDER[0], "text_color": TEXT_PRIMARY[0],
                   "scrollbar_button_color": INPUT_BORDER[0], "scrollbar_button_hover_color": _EDGE},
    "CTkScrollableFrame": {"label_fg_color": CARD_BORDER[0]},
    "DropdownMenu": {"fg_color": CARD_BG[0], "hover_color": CARD_BORDER[0], "text_color": TEXT_PRIMARY[0]},
}


def apply_light_widget_colours() -> None:
    """Give the CustomTkinter widgets the light palette above (their dark colours stay). Call it after
    set_default_color_theme() and before the first widget is created."""
    theme = ctk.ThemeManager.theme
    for widget, colours in _WIDGETS_LIGHT.items():
        for name, light in colours.items():
            old = theme.get(widget, {}).get(name)
            if old is not None:
                theme[widget][name] = [light, old[1] if isinstance(old, (list, tuple)) else old]
    if not is_dark():
        theme["CTkTextbox"]["border_width"] = 2        # white on nearly white: without a border the boxes get lost


def install_button_autofit(pad: int = 26) -> None:
    """Widen buttons whose fixed width is too small for their (translated) label, so text is never cut off.
    Wraps CTkButton.__init__ once; needs a Tk root to exist before the first button is created."""
    if getattr(ctk.CTkButton, "_gc_autofit", False):
        return
    orig = ctk.CTkButton.__init__

    def init(self, *args, **kwargs):
        orig(self, *args, **kwargs)
        try:
            text = self.cget("text")
            if text and self.cget("image") in (None, ""):
                need = int(self.cget("font").measure(text)) + pad
                if need > int(self.cget("width")):
                    self.configure(width=need)
        except Exception:
            pass

    ctk.CTkButton.__init__ = init            # type: ignore[method-assign]
    ctk.CTkButton._gc_autofit = True         # type: ignore[attr-defined]
