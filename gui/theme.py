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


# Palette: (light, dark)
DARK_BG = ("#f4f4f5", "#121212")
CARD_BG = ("#ffffff", "#1e1e1e")
CARD_BORDER = ("#d4d4d8", "#2a2a2a")
BG_TERTIARY = ("#e4e4e7", "#2a2a2a")
HEADER_BG = ("#e4e4e7", "#181818")
ACCENT_GREEN = ("#16a34a", "#1db954")
ACCENT_GREEN_HOVER = ("#15803d", "#1aa34a")
ACCENT_BLUE = ("#2563eb", "#3b82f6")
ACCENT_BLUE_HOVER = ("#1d4ed8", "#2563eb")
ACCENT_RED = ("#dc2626", "#ef4444")
ACCENT_RED_HOVER = ("#b91c1c", "#dc2626")
ACCENT_YELLOW = ("#b45309", "#f59e0b")
TEXT_PRIMARY = ("#18181b", "#ffffff")
TEXT_MUTED = ("#52525b", "#9ca3af")
INPUT_BG = ("#ffffff", "#262626")
INPUT_BORDER = ("#a1a1aa", "#3f3f46")

# Extra pairs used in several windows
NEUTRAL_BTN = ("#71717a", "#2f2f33")          # grey button (light text on it in both modes)
NEUTRAL_BTN_HOVER = ("#52525b", "#3a3a40")
TEXT_DISABLED = ("#9ca3af", "#6b7280")

# Status colors for logs (plain colours: used for Tk text tags, one per mode)
LOG_COLORS = {
    "info": ("#1d4ed8", "#93c5fd"),
    "success": ("#15803d", "#4ade80"),
    "warning": ("#a16207", "#fde047"),
    "error": ("#b91c1c", "#f87171"),
}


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
