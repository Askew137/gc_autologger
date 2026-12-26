"""
Non-interactive command line for GC Autologger: every operation of the GUI as a command, no window, scriptable.

    python main.py status
    python main.py parse   --file caches.gpx
    python main.py log     --codes "GC1ABC GC2DEF" --type FOUND --date 2026-12-13 --text "TFTC" --dry-run
    python main.py edit    --file codes.txt --text "New text"                      # keeps type and date
    python main.py delete  --list BMDQMZP --yes
    python main.py ignore  --codes GC1ABC --dry-run
    python main.py drafts  --list                                                   # show the drafts
    python main.py drafts  --publish --answers log --answer-source note --dry-run
    python main.py drafts  --publish --from-account askew137 --account Smoula_Sprymar --text "TFTC :)"   # copy a draft to another account
    python main.py coords  --file waypoints.gpx --mode unmodified --dry-run
    python main.py lists   [--show NAME_OR_CODE]
    python main.py diagnose [--online]

Common options: --home DIR (data folder), --account NAME, --dry-run (read everything, change NOTHING: every write is
only announced), --yes (do not ask before changing something), --json (one JSON object per line instead of text).
Exit codes: 0 ok, 1 some items failed, 2 usage error / refused, 3 login failed, 130 interrupted.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

COMMANDS = ("status", "parse", "log", "edit", "delete", "ignore", "unignore", "drafts", "coords", "lists", "diagnose", "gpx-merge")

EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_LOGIN, EXIT_INTERRUPTED = 0, 1, 2, 3, 130

TYPE_ALIASES = {
    "FOUND": "FOUND", "DNF": "DNF", "NOTE": "NOTE",
    "NEEDS_OWNER_ATTENTION": "NEEDS_OWNER_ATTENTION", "MAINTENANCE": "NEEDS_OWNER_ATTENTION",
    "NEEDS_MAINTENANCE": "NEEDS_OWNER_ATTENTION",
    "NEEDS_REVIEWER_ATTENTION": "NEEDS_REVIEWER_ATTENTION", "ARCHIVE": "NEEDS_REVIEWER_ATTENTION",
    "NEEDS_ARCHIVE": "NEEDS_REVIEWER_ATTENTION",
}


class UsageError(Exception):
    """Wrong or missing arguments (exit code 2)."""


class Out:
    """Text lines for people, one JSON object per line with --json (stdout only carries the result then).
    `path` sends everything to a file instead (the windowed Windows exe has no stdout)."""

    def __init__(self, as_json: bool = False, path: Optional[str] = None):
        self.as_json = as_json
        self.errors = 0
        self._file = open(path, "w", encoding="utf-8", newline="\n") if path else None

    def _print(self, text: str) -> None:
        stream = self._file or sys.stdout
        if stream is None:
            return
        print(text, file=stream, flush=True)

    def close(self) -> None:
        if self._file:
            self._file.close()
            self._file = None

    def _emit(self, obj: Dict[str, Any]) -> None:
        self._print(json.dumps(obj, ensure_ascii=False))

    def log(self, msg: str, level: str = "info") -> None:
        if level == "error":
            self.errors += 1
        if self.as_json:
            self._emit({"type": "log", "level": level, "message": msg})
        else:
            self._print(f"[{level.upper()}] {msg}")

    def line(self, text: str = "") -> None:
        if not self.as_json:
            self._print(text)

    def raw(self, text: str) -> None:
        """Pre-formatted text (diagnose report)."""
        self._print(text)

    def result(self, command: str, ok: bool, data: Dict[str, Any]) -> None:
        if self.as_json:
            self._emit({"type": "result", "command": command, "ok": ok, **data})


# ------------------------------------------------------------------------------------------------ argument parsing
def _common_parent() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    g = p.add_argument_group("common options")
    g.add_argument("--home", metavar="DIR", help="data folder (config.json, cookies, logs); default: the app's own")
    g.add_argument("--account", metavar="USER", help="account to use (default: the default account in config.json)")
    g.add_argument("--json", action="store_true", help="machine-readable output: one JSON object per line")
    g.add_argument("--output", metavar="FILE", help="write the output to this file instead of the screen")
    return p


def _write_parent() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    g = p.add_argument_group("safety")
    g.add_argument("--dry-run", action="store_true",
                   help="do everything except changing anything on geocaching.com (writes are only announced)")
    g.add_argument("--yes", "-y", action="store_true", help="do not ask for confirmation before changing something")
    return p


def _input_parent() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    g = p.add_argument_group("which caches")
    g.add_argument("--codes", metavar="TEXT", help='GC codes, any separators; "[13-12-2026]" lines give dated sections')
    g.add_argument("--file", action="append", default=[], metavar="PATH",
                   help=".gpx / .loc file, a folder of them, or a text file with GC codes (repeatable)")
    g.add_argument("--list", dest="from_list", metavar="REF", help="a bookmark list of your account: name, code or URL")
    g.add_argument("--skip-types", metavar="GROUPS",
                   help="skip these cache type groups (comma separated, e.g. earth,virtual); default: the setting in config.json")
    g.add_argument("--all-types", action="store_true", help="ignore the cache type filter of config.json")
    return p


def _answers_parent() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    g = p.add_argument_group("answers to EarthCache / Virtual Cache owners")
    g.add_argument("--answers", choices=("off", "log", "only"), default="off",
                   help="off (default) | log = send answers, then log | only = send answers, change nothing else")
    g.add_argument("--answer-source", choices=("note", "ai", "blank"),
                   help="where the answers come from (default: the setting in config.json)")
    g.add_argument("--answer-template", metavar="NAME", help="answer template (default: the selected one in config.json)")
    g.add_argument("--review-answers", action="store_true",
                   help="show every answer and ask Send / Skip / Quit (needs a terminal)")
    return p


def build_parser() -> argparse.ArgumentParser:
    common, write, inputs, answers = _common_parent(), _write_parent(), _input_parent(), _answers_parent()
    parser = argparse.ArgumentParser(
        prog="gc-autologger", description="GC Autologger without the window (see the module docstring for examples).")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    sub.add_parser("status", parents=[common], help="accounts, saved session, settings overview")

    p = sub.add_parser("parse", parents=[common, inputs], help="offline: list the GC codes found in --codes / --file")
    p.set_defaults(offline=True)

    p = sub.add_parser("log", parents=[common, write, inputs, answers], help="create logs")
    p.add_argument("--type", default="FOUND", help="FOUND (default) | DNF | NOTE | MAINTENANCE | ARCHIVE")
    p.add_argument("--date", help="YYYY-MM-DD or DD-MM-YYYY (default: today)")
    p.add_argument("--text", help="log text")
    p.add_argument("--text-file", metavar="PATH", help="read the log text from a file")
    p.add_argument("--template", type=int, metavar="N", help="use log template number N of config.json (1 = first)")
    p.add_argument("--no-skip-found", action="store_true", help="also log caches you already found")

    p = sub.add_parser("edit", parents=[common, write, inputs, answers],
                       help="edit existing logs (what you do not give stays as it is)")
    p.add_argument("--type", help="new log type")
    p.add_argument("--date", help="new date")
    p.add_argument("--text", help="new text")
    p.add_argument("--text-file", metavar="PATH")

    sub.add_parser("delete", parents=[common, write, inputs], help="delete ALL your logs on the caches")
    sub.add_parser("ignore", parents=[common, write, inputs], help="add the caches to the ignore list")
    sub.add_parser("unignore", parents=[common, write, inputs], help="remove the caches from the ignore list")

    p = sub.add_parser("drafts", parents=[common, write, answers], help="show or publish your log drafts")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", dest="show", action="store_true", help="only show the drafts")
    mode.add_argument("--publish", action="store_true", help="publish all drafts")
    p.add_argument("--from-account", metavar="NAME", help="use the drafts of ANOTHER account of config.json: they are "
                   "posted as logs of --account (photos included); the drafts stay where they are")
    p.add_argument("--delete-drafts", action="store_true", help="with --from-account: delete each draft from its account "
                   "after it was logged completely (all photos attached)")
    p.add_argument("--type", help="change the type while publishing")
    p.add_argument("--date", help="change the date while publishing")
    p.add_argument("--text", help="change the text while publishing")
    p.add_argument("--text-file", metavar="PATH")
    p.add_argument("--skip-types", metavar="GROUPS")
    p.add_argument("--all-types", action="store_true")

    p = sub.add_parser("coords", parents=[common, write], help="upload corrected coordinates / notes from GPX or LOC")
    p.add_argument("--file", action="append", default=[], metavar="PATH", required=True, help=".gpx / .loc file or folder")
    p.add_argument("--mode", choices=("all", "unmodified"), default="unmodified",
                   help="all = overwrite everything | unmodified (default) = only caches without corrected coordinates")
    p.add_argument("--no-coords", action="store_true", help="do not upload coordinates")
    p.add_argument("--no-notes", action="store_true", help="do not upload personal notes")
    p.add_argument("--skip-types", metavar="GROUPS")
    p.add_argument("--all-types", action="store_true")
    p.add_argument("--skip-archived", action="store_true", help="leave out caches the file marks as archived")

    p = sub.add_parser("lists", parents=[common], help="your bookmark lists (and the caches of one)")
    p.add_argument("--show", metavar="REF", help="list the caches of this list (name, code or URL)")

    from core import gpx_merge
    p = sub.add_parser("gpx-merge", parents=[common], help="offline: merge GPX files into one new file")
    p.add_argument("--file", action="append", default=[], metavar="PATH", required=True,
                   help=".gpx file or a folder of them (repeatable)")
    p.add_argument("--to", dest="merge_output", metavar="FILE", help="the new file (default: the 'Save as' path remembered by the GUI)")
    p.add_argument("--format", dest="merge_format", choices=("auto",) + gpx_merge.MODES + gpx_merge.FORMATS, default="auto",
                   help="corrected = the final as the coordinates of the cache, waypoint = as an additional waypoint (both "
                        "for c:geo and GSAK, without logs); auto = the choice of the Merge GPX tab; the others are the "
                        "flavours of geodeep.club")
    p.add_argument("--finals-from-notes", action="store_true",
                   help="when no file states the final but the note has exactly one pair of coordinates, use them as the final")
    p.add_argument("--look-up", action="store_true",
                   help="with --format waypoint: log in and look up default coordinates that the files do not have (Garmin and "
                        "the like), about a second per cache")
    p.add_argument("--keep-without-final", action="store_true",
                   help="also write mystery, multi, letterbox and Wherigo caches whose final no file knows")
    p.add_argument("--skip-types", metavar="GROUPS",
                   help="leave these cache type groups out of the new file (comma separated, e.g. events,earth); "
                        "default: the setting of the Merge GPX tab")
    p.add_argument("--all-types", action="store_true", help="ignore the cache type filter of the Merge GPX tab")
    p.set_defaults(offline=True)

    p = sub.add_parser("diagnose", parents=[common], help="support report")
    p.add_argument("--online", action="store_true", help="also test geocaching.com, GitHub and the saved session")
    p.set_defaults(offline=True)
    return parser


# ------------------------------------------------------------------------------------------------ helpers
def parse_date(text: Optional[str]) -> Optional[str]:
    """'YYYY-MM-DD' or 'DD-MM-YYYY' (also with . or /) -> 'YYYY-MM-DD'. None when text is empty."""
    if not text:
        return None
    m = re.fullmatch(r"\s*(\d{1,4})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{1,4})\s*", text)
    if not m:
        raise UsageError(f"Not a date: {text!r} (use YYYY-MM-DD or DD-MM-YYYY)")
    a, b, c = (int(x) for x in m.groups())
    y, mo, d = (a, b, c) if a > 1000 else (c, b, a)
    try:
        value = datetime(y, mo, d).date()
    except ValueError:
        raise UsageError(f"Not a valid date: {text!r}")
    if value > datetime.now().date():
        raise UsageError(f"A log cannot be dated in the future: {value}")
    return value.strftime("%Y-%m-%d")


def parse_type(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    key = TYPE_ALIASES.get(text.strip().upper().replace(" ", "_").replace("-", "_"))
    if not key:
        raise UsageError(f"Unknown log type {text!r}. Use FOUND, DNF, NOTE, MAINTENANCE or ARCHIVE.")
    return key


def read_text_arg(args) -> Optional[str]:
    path = getattr(args, "text_file", None)
    if path:
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                return f.read().strip()
        except OSError as e:
            raise UsageError(f"Cannot read --text-file: {e}")
    return getattr(args, "text", None)


def _codes_from_file(path: str) -> Tuple[List[str], Dict[str, str]]:
    from core.gpx_parser import parse_file, parse_folder, parse_dated_codes
    if os.path.isdir(path):
        return [it.gccode for it in parse_folder(path)], {}
    if not os.path.isfile(path):
        raise UsageError(f"File or folder not found: {path}")
    if os.path.splitext(path)[1].lower() in (".gpx", ".loc"):
        return [it.gccode for it in parse_file(path)], {}
    with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
        return parse_dated_codes(f.read())


def collect_codes(args, client=None) -> Tuple[List[str], Dict[str, str]]:
    """(codes in order without duplicates, {code: date}) from --codes, --file and --list."""
    from core.gpx_parser import parse_dated_codes
    codes: List[str] = []
    dates: Dict[str, str] = {}

    def add(cs: List[str], ds: Dict[str, str]) -> None:
        for c in cs:
            if c not in codes:
                codes.append(c)
                if c in ds:
                    dates[c] = ds[c]

    if getattr(args, "codes", None):
        add(*parse_dated_codes(args.codes))
    for path in getattr(args, "file", None) or []:
        add(*_codes_from_file(path))
    ref = getattr(args, "from_list", None)
    if ref:
        if client is None:
            raise UsageError("--list needs a login")
        add(_codes_from_list(client, ref), {})
    return codes, dates


def _codes_from_list(client, ref: str) -> List[str]:
    """GC codes of one of your bookmark lists, given by its name, reference code or URL."""
    wanted = ref.strip().lower()
    code = None
    for item in client.get_user_lists():                          # a list NAME wins over anything else
        if str(item.get("name", "")).strip().lower() == wanted:
            code = item["referenceCode"]
            break
    code = code or client.extract_list_reference_code(ref)
    if not code:
        raise UsageError(f"List not found: {ref!r}")
    caches, _name = client.get_list_geocaches(code)
    return [c["referenceCode"] for c in caches if c.get("referenceCode")]


def build_filters(args, config, coords: bool = False, gpx: bool = False):
    import copy
    from core.cache_types import GROUP_KEYS
    from core.config import FilterConfig
    if getattr(args, "all_types", False):
        return FilterConfig()
    if getattr(args, "skip_types", None):
        wanted = [x.strip().lower() for x in args.skip_types.split(",") if x.strip()]
        bad = [x for x in wanted if x not in GROUP_KEYS]
        if bad:
            raise UsageError(f"Unknown cache type group(s): {', '.join(bad)}. Known: {', '.join(GROUP_KEYS)}")
        f = FilterConfig()
        for k in wanted:
            f.set_group_excluded(k, True)
        return f
    return copy.deepcopy(config.gpx_merge.filters if gpx else (config.coords_filters if coords else config.filters))


# ------------------------------------------------------------------------------------------------ session
def make_client(args, out: Out, on_would: Optional[Callable[[str], None]] = None):
    """The real client, or the read-only DryRunClient with --dry-run. Tests replace this function."""
    from core.client import GeocachingClient
    if getattr(args, "dry_run", False):
        from core.dryrun import DryRunClient
        return DryRunClient(on_would=on_would)
    return GeocachingClient()


class Session:
    def __init__(self, config_mgr, client, safety, account):
        self.config_mgr, self.config = config_mgr, config_mgr.config
        self.client, self.safety, self.account = client, safety, account


def open_session(args, out: Out, need_login: bool = True) -> Session:
    from core.config import ConfigManager
    from core.safety import SafetyManager
    mgr = ConfigManager()
    cfg = mgr.config
    if mgr.load_error:
        out.log(mgr.load_error, "warning")
    safety = SafetyManager(min_delay=cfg.safety.min_delay_seconds, max_delay=cfg.safety.max_delay_seconds,
                           breather_interval=cfg.safety.breather_interval,
                           breather_duration=cfg.safety.breather_duration_seconds)

    account = None
    if getattr(args, "account", None):
        account = mgr.get_account_by_username(args.account)
        if not account:
            raise UsageError(f"No account named {args.account!r} in config.json")
    else:
        account = mgr.get_default_account()

    def on_would(msg: str) -> None:
        out.log(f"[dry run] would {msg}", "info")

    client = make_client(args, out, on_would)
    client.rate_limit_handler = lambda attempt, retry_after: safety.rate_limit_wait(
        attempt, retry_after, lambda m: out.log(m, "warning"))
    sess = Session(mgr, client, safety, account)
    if need_login:
        if not account:
            raise LoginFailed("No account in config.json. Add one in the app first (or use --home to point to another data folder).")
        ok, msg = client.switch_account(account.username, account.password or None)
        if not ok:
            raise LoginFailed(f"Login failed for {account.username}: {msg}")
        out.log(f"Logged in as {account.username}" + (" (dry run: nothing will be changed)" if getattr(args, "dry_run", False) else ""))
    return sess


class LoginFailed(Exception):
    pass


def confirm(args, out: Out, what: str) -> None:
    """Refuse to change anything without --yes (or an interactive yes); --dry-run needs no confirmation."""
    if getattr(args, "dry_run", False) or getattr(args, "yes", False):
        return
    interactive = sys.stdin is not None and sys.stdin.isatty() and not out.as_json
    if not interactive:
        raise UsageError(f"Refusing to change anything without confirmation: {what}. Add --yes, or --dry-run to preview.")
    if input(f"{what}. Continue? [y/N]: ").strip().lower() != "y":
        raise UsageError("Cancelled.")


# ------------------------------------------------------------------------------------------------ answers
def answer_options(args, sess: Session, out: Out) -> Dict[str, Any]:
    """Keyword arguments for run_log / run_edit_log / run_send_concepts that switch on answers to owners."""
    mode = getattr(args, "answers", "off")
    if mode == "off":
        return {"answer_mode": "off"}
    cfg = sess.config
    source = getattr(args, "answer_source", None) or cfg.default_answer_source or "note"
    tmpl_name = getattr(args, "answer_template", None) or cfg.selected_answer_template
    if tmpl_name and tmpl_name not in [t.name for t in cfg.answer_templates]:
        raise UsageError(f"No answer template named {tmpl_name!r}. Known: {', '.join(t.name for t in cfg.answer_templates) or '(none)'}")
    review = getattr(args, "review_answers", False)
    if review and (out.as_json or sys.stdin is None or not sys.stdin.isatty()):
        raise UsageError("--review-answers needs a terminal (and cannot be combined with --json)")
    if source == "ai" and not cfg.ai_ready:
        raise UsageError("--answer-source ai: no AI assistant with an API key is configured (see the app's settings)")

    def handler(payload: Dict[str, Any]) -> Tuple[str, str, str]:
        gc = payload.get("gccode", "?")
        text = ""
        if source == "note":
            text = payload.get("extracted_answers", "") or ""
        elif source == "ai":
            from core.ai_service import AiService
            tmpl = next((t for t in cfg.answer_templates if t.name == tmpl_name), None)
            ok, res = AiService.generate_answers(
                cfg.ai, payload.get("listing", ""), payload.get("note", ""), gc, payload.get("name", ""),
                prompt_name=(tmpl.ai_prompt if tmpl and tmpl.ai_prompt else None))
            if not ok:
                out.log(f"{gc}: AI answer failed ({res}); not sending anything for this cache.", "warning")
                return "SKIP", "", tmpl_name
            text = res
        if source != "blank" and not text.strip():
            out.log(f"{gc}: no answers found (source: {source}); not sending anything for this cache.", "warning")
            return "SKIP", "", tmpl_name
        out.log(f"{gc} ({payload.get('cache_type', '')}, owner {payload.get('owner_name', '?')}): answers = {text.strip()[:300]!r}")
        if review:
            print(f"\n--- {gc} {payload.get('name', '')} ---\n{text}\n")
            choice = input("[S]end / s[k]ip / [q]uit: ").strip().lower()
            if choice.startswith("q"):
                return "STOP", "", tmpl_name
            if not choice.startswith("s") or choice.startswith("sk"):
                return "SKIP", "", tmpl_name
        return "SEND", text, tmpl_name

    return {"answer_mode": mode, "answer_templates": cfg.answer_templates, "selected_template_name": tmpl_name,
            "default_answer_source": source, "on_ask_answer": handler}


# ------------------------------------------------------------------------------------------------ commands
def _summary(out: Out, command: str, res: Dict[str, Any], dry: bool) -> int:
    failed = int(res.get("failed", 0) or 0)
    keys = ("total", "success", "logged", "skipped", "failed", "answers_sent")
    shown = {k: res[k] for k in keys if k in res}
    out.log(("[dry run] " if dry else "") + "Done: " + ", ".join(f"{k}={v}" for k, v in shown.items()),
            "warning" if failed else "success")
    for item in res.get("failed_items", []) or []:
        out.log(f"failed: {item}", "warning")
    out.result(command, failed == 0, {"dry_run": dry, "summary": {k: v for k, v in res.items() if k != "failed_items"},
                                       "failed_items": res.get("failed_items", [])})
    return EXIT_FAILED if failed or res.get("cancelled") else EXIT_OK


def cmd_status(args, out: Out) -> int:
    from core.version import __version__
    from core.config import get_base_dir
    sess = open_session(args, out, need_login=False)
    cfg = sess.config
    info: Dict[str, Any] = {
        "version": __version__, "data_folder": get_base_dir(),
        "accounts": [{"username": a.username, "default": a.is_default, "password_saved": bool(a.password)} for a in cfg.accounts],
        "answer_mode": cfg.answer_mode, "ai_ready": cfg.ai_ready, "excluded_types": list(cfg.filters.excluded_types),
        "log_templates": len(cfg.log_templates), "answer_templates": [t.name for t in cfg.answer_templates],
    }
    session_user = None
    if sess.account and sess.client.load_cookies(sess.account.username) and sess.client.is_logged_in():
        session_user = sess.client.logged_in_username or sess.account.username
    info["session"] = session_user
    out.line(f"GC Autologger {__version__}  (data folder: {info['data_folder']})")
    for a in info["accounts"]:
        out.line(f"  account: {a['username']}{' (default)' if a['default'] else ''}, password {'saved' if a['password_saved'] else 'not saved'}")
    out.line(f"  saved session: {session_user or 'none / expired'}")
    out.line(f"  excluded cache types: {', '.join(info['excluded_types']) or 'none'}")
    out.line(f"  answers to owners: {info['answer_mode']}, AI ready: {info['ai_ready']}")
    out.result("status", True, info)
    return EXIT_OK


def cmd_parse(args, out: Out) -> int:
    codes, dates = collect_codes(args, client=None)
    for c in codes:
        out.line(c + (f"  {dates[c]}" if c in dates else ""))
    out.line(f"{len(codes)} code(s)")
    out.result("parse", True, {"codes": codes, "dates": dates})
    return EXIT_OK if codes else EXIT_FAILED


def cmd_gpx_merge(args, out: Out) -> int:
    from core import gpx_merge
    paths: List[str] = []
    for path in args.file:
        if os.path.isdir(path):
            paths += sorted(os.path.join(path, n) for n in os.listdir(path) if n.lower().endswith(".gpx"))
        else:
            paths.append(path)
    from core.config import ConfigManager
    cfg = ConfigManager()
    output = args.merge_output or cfg.config.gpx_merge.output_path
    if not output:
        out.log("No output file: give --to FILE (or set 'Save as' once in the Merge GPX tab).", "error")
        return EXIT_USAGE
    fmt = args.merge_format
    if fmt == "auto":
        fmt = cfg.config.gpx_merge.mode
    excluded = build_filters(args, cfg.config, gpx=True).excluded_types

    def listings(codes):
        """Logs in only when the merge has something to compare."""
        try:
            return gpx_merge.listing_coordinates(open_session(args, out).client, codes)
        except (LoginFailed, UsageError) as exc:
            out.log(str(exc), "warning")
            return None

    try:
        res = gpx_merge.merge_gpx_files(paths, output, fmt, log=lambda m, l: out.log(m, l), excluded_types=excluded,
                                        skip_without_final=fmt in gpx_merge.MODES and not args.keep_without_final,
                                        pick_from_notes=(lambda found: [f.code for f in found if not f.doubt]) if args.finals_from_notes else None,
                                        note_mark="Final coordinates taken from the text of this note.",
                                        listings=listings if args.look_up else None)
    except ValueError as exc:
        out.log(str(exc), "error")
        return EXIT_FAILED
    out.line(f"{res.waypoints_written} cache(s) from {res.files} file(s) written to {res.output_path} ({gpx_merge.FORMAT_LABELS[res.fmt]})")
    out.result("gpx-merge", True, {"output": res.output_path, "format": res.fmt, "caches": res.waypoints_written,
                                   "files": res.files, "duplicates": res.duplicates,
                                   "filtered_out": res.filtered_out, "no_final": res.no_final, "from_note": res.from_note,
                                   "original_from_listing": res.original_from_listing, "unsure": res.unsure,
                                   "skipped": [p for p, _ in res.skipped_files], "warnings": res.warnings})
    return EXIT_OK


def _setup_cancel(sess: Session, out: Out) -> None:
    def on_sigint(_signum, _frame):
        if sess.safety.is_cancelled:
            raise KeyboardInterrupt
        out.log("Interrupted: finishing the current item and stopping (press Ctrl-C again to abort at once)...", "warning")
        sess.safety.cancel()
    try:
        signal.signal(signal.SIGINT, on_sigint)
    except ValueError:                       # not in the main thread (tests)
        pass


def _need_codes(args, sess: Session) -> Tuple[List[str], Dict[str, str]]:
    codes, dates = collect_codes(args, sess.client)
    if not codes:
        raise UsageError("No GC codes: give --codes, --file or --list.")
    return codes, dates


def cmd_log(args, out: Out) -> int:
    sess = open_session(args, out)
    _setup_cancel(sess, out)
    codes, dates = _need_codes(args, sess)
    log_type = parse_type(args.type) or "FOUND"
    date = parse_date(args.date) or datetime.now().strftime("%Y-%m-%d")
    text = read_text_arg(args)
    if text is None and args.template:
        templates = sess.config.log_templates
        if not 1 <= args.template <= len(templates):
            raise UsageError(f"--template must be 1..{len(templates)}")
        text = templates[args.template - 1]
    text = text or ""
    answers = answer_options(args, sess, out)
    confirm(args, out, f"Log {len(codes)} cache(s) as {log_type} on {date}" + (f" and send answers ({args.answers})" if args.answers != "off" else ""))
    from operations.cache_logger import CacheLogger
    res = CacheLogger(sess.client, sess.safety).run_log(
        codes, log_type_key=log_type, date_str=date, log_text=text, skip_already_found=not args.no_skip_found,
        filters=build_filters(args, sess.config), code_dates=dates or None, on_log=out.log, **answers)
    return _summary(out, "log", res, args.dry_run)


def cmd_edit(args, out: Out) -> int:
    sess = open_session(args, out)
    _setup_cancel(sess, out)
    codes, dates = _need_codes(args, sess)
    log_type, date, text = parse_type(args.type), parse_date(args.date), read_text_arg(args)
    answers = answer_options(args, sess, out)
    if args.answers == "only":
        log_type = date = text = None                        # nothing is changed, answers only
    if args.answers == "off" and log_type is None and date is None and text is None:
        raise UsageError("Nothing to change: give --type, --date and/or --text.")
    confirm(args, out, f"Edit the logs on {len(codes)} cache(s)")
    from operations.cache_logger import CacheLogger
    res = CacheLogger(sess.client, sess.safety).run_edit_log(
        codes, log_type_key=log_type, date_str=date, log_text=text,
        keep_original_text=text is None, keep_original_type=log_type is None, keep_original_date=date is None,
        filters=build_filters(args, sess.config), code_dates=dates or None, on_log=out.log, **answers)
    return _summary(out, "edit", res, args.dry_run)


def _simple_bulk(args, out: Out, command: str, method: str, verb: str, with_filters: bool = False) -> int:
    sess = open_session(args, out)
    _setup_cancel(sess, out)
    codes, _dates = _need_codes(args, sess)
    confirm(args, out, f"{verb} {len(codes)} cache(s)")
    from operations.cache_logger import CacheLogger
    kwargs: Dict[str, Any] = {"on_log": out.log}
    if with_filters:
        kwargs["filters"] = build_filters(args, sess.config)
    res = getattr(CacheLogger(sess.client, sess.safety), method)(codes, **kwargs)
    return _summary(out, command, res, args.dry_run)


def cmd_delete(args, out: Out) -> int:
    return _simple_bulk(args, out, "delete", "run_delete_log", "DELETE all your logs on", with_filters=True)


def cmd_ignore(args, out: Out) -> int:
    return _simple_bulk(args, out, "ignore", "run_ignore", "Add to the ignore list:")


def cmd_unignore(args, out: Out) -> int:
    return _simple_bulk(args, out, "unignore", "run_unignore", "Remove from the ignore list:")


def cmd_drafts(args, out: Out) -> int:
    sess = open_session(args, out)
    source_client, source_name = None, ""
    if args.delete_drafts and not args.from_account:
        raise UsageError("--delete-drafts needs --from-account")
    if args.from_account:
        acc = sess.config_mgr.get_account_by_username(args.from_account)
        if not acc:
            raise UsageError(f"No account named {args.from_account!r} in config.json")
        if sess.account and acc.username.lower() == sess.account.username.lower():
            raise UsageError("--from-account is the same account as the one that logs: leave it out")
        from operations.multi_account import open_account_client
        source_client, msg = open_account_client(acc, sess.client.rate_limit_handler)
        if source_client is None:
            raise LoginFailed(f"Login failed for {acc.username}: {msg}")
        source_name = acc.username
        out.log(f"Drafts of {source_name} will be posted as logs of {sess.account.username if sess.account else '?'}")
    if args.show:
        ok, drafts, err = (source_client or sess.client).get_log_drafts()
        if not ok:
            out.log(f"Could not load the drafts: {err}", "error")
            return EXIT_FAILED
        for d in drafts:
            out.line(f"{d.get('geocacheCode', '?'):10} {d.get('geocacheTypeName', ''):16} {d.get('logType', ''):14} "
                     f"{d.get('loggedDate', '')}  {str(d.get('note', ''))[:50]!r}")
        out.line(f"{len(drafts)} draft(s)")
        out.result("drafts", True, {"drafts": drafts})
        return EXIT_OK
    _setup_cancel(sess, out)
    log_type, date, text = parse_type(args.type), parse_date(args.date), read_text_arg(args)
    answers = answer_options(args, sess, out)
    if args.answers == "only":
        log_type = date = text = None
    confirm(args, out, (f"Post ALL drafts of {source_name} as logs of this account" if source_client else "Publish ALL your log drafts") + (f" and send answers ({args.answers})" if args.answers != "off" else ""))
    from operations.cache_logger import CacheLogger
    res = CacheLogger(sess.client, sess.safety).run_send_concepts(
        on_log=out.log, filters=build_filters(args, sess.config), log_type_key=log_type, date_str=date, log_text=text,
        keep_original_type=log_type is None, keep_original_date=date is None, keep_original_text=text is None,
        ai_config=sess.config.ai, source_client=source_client, source_name=source_name,
        delete_source_drafts=bool(source_client and args.delete_drafts), **answers)
    return _summary(out, "drafts", res, args.dry_run)


def cmd_coords(args, out: Out) -> int:
    from core.gpx_parser import parse_file, parse_folder
    from operations.coordinate_uploader import CoordinateUploader
    items = []
    for path in args.file:
        if os.path.isdir(path):
            items += parse_folder(path)
        elif os.path.isfile(path):
            items += parse_file(path)
        else:
            raise UsageError(f"File or folder not found: {path}")
    if not items:
        raise UsageError("No waypoints found in the given file(s).")
    sess = open_session(args, out)
    _setup_cancel(sess, out)
    mode = CoordinateUploader.MODE_OVERWRITE_ALL if args.mode == "all" else CoordinateUploader.MODE_UNMODIFIED_ONLY
    confirm(args, out, f"Upload coordinates/notes of {len(items)} cache(s) (mode: {args.mode})")
    res = CoordinateUploader(sess.client, sess.safety, geodeep_config=sess.config.geodeep_notes).run(
        items, mode=mode, upload_coords=not args.no_coords, upload_notes=not args.no_notes, on_log=out.log,
        source_file_path=args.file[0], filters=build_filters(args, sess.config, coords=True), geodeep_config=sess.config.geodeep_notes,
        skip_archived=args.skip_archived or sess.config.skip_archived)
    return _summary(out, "coords", res, args.dry_run)


def cmd_lists(args, out: Out) -> int:
    sess = open_session(args, out)
    if args.show:
        codes = _codes_from_list(sess.client, args.show)
        for c in codes:
            out.line(c)
        out.line(f"{len(codes)} cache(s)")
        out.result("lists", True, {"codes": codes})
        return EXIT_OK
    lists = sess.client.get_user_lists()
    for it in lists:
        out.line(f"{it.get('referenceCode', '?'):10} {it.get('count', '?'):>5}  {it.get('name', '')}")
    out.line(f"{len(lists)} list(s)")
    out.result("lists", True, {"lists": lists})
    return EXIT_OK


def cmd_diagnose(args, out: Out) -> int:
    from core import diagnostics
    text = diagnostics.collect(online=args.online)
    path = diagnostics.save_report(text)
    if out.as_json:
        out.result("diagnose", True, {"report": text, "saved_to": path})
    else:
        out.raw(text)
        if path:
            out.raw(f"(saved to {path})")
    return EXIT_OK


HANDLERS = {
    "status": cmd_status, "parse": cmd_parse, "log": cmd_log, "edit": cmd_edit, "delete": cmd_delete,
    "ignore": cmd_ignore, "unignore": cmd_unignore, "drafts": cmd_drafts, "coords": cmd_coords,
    "lists": cmd_lists, "diagnose": cmd_diagnose, "gpx-merge": cmd_gpx_merge,
}


def main(argv: Optional[List[str]] = None) -> int:
    for name in ("stdout", "stderr"):          # windowed exe without a console: argparse / print must not crash
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--cli":
        argv = argv[1:]
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as e:                  # argparse already printed the usage error / help
        return EXIT_OK if e.code in (0, None) else EXIT_USAGE
    if getattr(args, "home", None):
        os.environ["GC_AUTOLOGGER_HOME"] = args.home
    try:
        out = Out(as_json=getattr(args, "json", False), path=getattr(args, "output", None))
    except OSError as e:
        print(f"Cannot write --output file: {e}", file=sys.stderr)
        return EXIT_USAGE
    from core import applog
    applog.setup()
    applog.write("CLI: " + " ".join(argv[:1] + [a for a in argv[1:] if not a.startswith("--text")]), "info")
    try:
        return _dispatch(args, out)
    finally:
        out.close()


def _dispatch(args, out: Out) -> int:
    try:
        return HANDLERS[args.command](args, out)
    except UsageError as e:
        out.log(str(e), "error")
        out.result(args.command, False, {"error": str(e)})
        return EXIT_USAGE
    except LoginFailed as e:
        out.log(str(e), "error")
        out.result(args.command, False, {"error": str(e)})
        return EXIT_LOGIN
    except KeyboardInterrupt:
        out.log("Aborted.", "error")
        return EXIT_INTERRUPTED
    except Exception as e:                      # never a raw traceback for the user; the log file has it
        import traceback
        from core import applog
        applog.write("CLI crashed:\n" + traceback.format_exc(), "error")
        out.log(f"Unexpected error: {type(e).__name__}: {e} (details in {applog.LOG_NAME})", "error")
        out.result(args.command, False, {"error": str(e)})
        return EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main())
