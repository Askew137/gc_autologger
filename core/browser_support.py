"""
Detects whether the optional Playwright browser fallback can work on this machine.

The fallback (CAPTCHA login, Copy user with password when direct HTTP fails) needs the `playwright`
package AND a downloaded Chromium (`playwright install chromium`). The Windows exe does not bundle
either, so these features report a clear reason instead of a raw Playwright traceback.
"""

import os
import sys
from typing import Optional

_cached_reason: Optional[str] = None
_checked = False


def browser_unavailable_reason(force: bool = False) -> Optional[str]:
    """None if a Playwright Chromium can be launched, otherwise a human readable explanation."""
    global _cached_reason, _checked
    if _checked and not force:
        return _cached_reason
    _checked = True
    _cached_reason = _detect()
    return _cached_reason


def _detect() -> Optional[str]:
    frozen = getattr(sys, "frozen", False)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        if frozen:
            return ("The browser fallback is not included in the Windows .exe. "
                    "Run the app from source (python main.py) for this feature, or log in with the password "
                    "directly (the normal HTTP login does not need a browser).")
        return "The 'playwright' package is not installed. Run: pip install playwright && playwright install chromium"

    try:
        with sync_playwright() as p:
            exe = p.chromium.executable_path
            if exe and os.path.exists(exe):
                return None
    except Exception as e:
        return f"Playwright could not start: {e}"
    return "Chromium for Playwright is not installed. Run: playwright install chromium"
