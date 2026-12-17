#!/usr/bin/env python3
"""
GC Autologger
Main application entry point.

Usage:
    python3 main.py                  # Launches modern CustomTkinter GUI
    python3 main.py --cli            # Runs interactive Command-Line Interface (menu)
    python3 main.py COMMAND ...      # Non-interactive commands: status, parse, log, edit, delete, ignore, unignore,
                                     # drafts, coords, lists, diagnose   (python3 main.py COMMAND --help)
    python3 main.py --diagnose       # Support report (add --online for network checks)
"""

import sys
import os

# Ensure project root is in Python module search path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# Enable Windows DPI awareness to eliminate UI blurriness and hover lag
if sys.platform.startswith("win"):
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


from core.version import __version__ as APP_VERSION


def _attach_parent_console():
    """The windowed Windows exe has no console, so print() goes nowhere. When started from cmd / PowerShell,
    attach to that console so commands like `GC_Autologger.exe status` can show their output."""
    if not sys.platform.startswith("win") or sys.stdout is not None:
        return
    try:
        import ctypes
        if ctypes.windll.kernel32.AttachConsole(-1):          # ATTACH_PARENT_PROCESS
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
            sys.stderr = sys.stdout
            sys.stdin = open("CONIN$", "r", encoding="utf-8")
    except Exception:
        pass


def main():
    argv = sys.argv[1:]
    if "--version" in argv or "-v" in argv:
        _attach_parent_console()
        print(f"GC Autologger v{APP_VERSION}")
        return

    if "--diagnose" in argv:
        # Support report: `GC_Autologger.exe --diagnose [--online]` (saved to diagnostics.txt, copied to the clipboard)
        _attach_parent_console()
        from core import diagnostics
        sys.exit(diagnostics.run_command(online="--online" in argv, dialog="--no-dialog" not in argv))

    # Non-interactive commands (status, log, edit, delete, ignore, drafts, coords, lists, parse, diagnose)
    from cli_commands import COMMANDS, main as cli_main
    if argv and (argv[0] in COMMANDS or (argv[0] == "--cli" and len(argv) > 1)):
        _attach_parent_console()
        sys.exit(cli_main(argv))

    if "--cli" in argv:
        _attach_parent_console()
        from cli import run_cli
        run_cli()
        return

    from core import applog
    applog.setup()

    # Attempt launching CustomTkinter GUI
    try:
        from gui.app import UltimateApp
        app = UltimateApp()
        app.run()
    except ImportError as e:
        has_stdin = False
        try:
            has_stdin = sys.stdin is not None and hasattr(sys.stdin, "isatty") and sys.stdin.isatty()
        except Exception:
            has_stdin = False

        if has_stdin:
            print(f"\n[Notice] GUI dependencies not fully installed: {e}")
            print("Falling back to interactive terminal mode (CLI).\n")
            print("To enable the modern GUI, install dependencies:")
            print("    pip install -r requirements.txt\n")
            from cli import run_cli
            run_cli()
        else:
            try:
                import tkinter as tk
                from tkinter import messagebox
                root = tk.Tk()
                root.withdraw()
                messagebox.showerror(
                    "GC Autologger - Error",
                    f"GUI dependencies not fully installed:\n\n{e}\n\nLog file: {applog.log_path()}"
                )
                root.destroy()
            except Exception:
                pass
            raise
    except Exception as e:
        import traceback
        applog.write("Fatal error while starting the GUI:\n" + traceback.format_exc(), "error")
        has_stdin = False
        try:
            has_stdin = sys.stdin is not None and hasattr(sys.stdin, "isatty") and sys.stdin.isatty()
        except Exception:
            has_stdin = False

        if has_stdin:
            print(f"\n[Notice] Could not initialize GUI: {e}")
            print("Falling back to interactive terminal mode (CLI).\n")
            from cli import run_cli
            run_cli()
        else:
            try:
                import tkinter as tk
                from tkinter import messagebox
                root = tk.Tk()
                root.withdraw()
                messagebox.showerror(
                    "GC Autologger - Fatal Error",
                    f"Could not initialize application:\n\n{e}\n\nLog file: {applog.log_path()}"
                )
                root.destroy()
            except Exception:
                pass
            raise


if __name__ == "__main__":
    main()
