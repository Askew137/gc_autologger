"""Command line commands, run against a fake read side + the real DryRunClient write stubs (nothing leaves the machine)."""
import json
import os

import pytest

import cli_commands
from conftest import ROOT, write_config
from core.dryrun import DryRunClient

DATA = os.path.join(ROOT, "tests", "data")
EARTH = {"GCE": 137}          # code -> cache type id


class FakeClient(DryRunClient):
    """Reads are faked, writes are DryRunClient's stubs. Records what was read."""
    instances = []

    def __init__(self, on_would=None, **kw):
        super().__init__(persist_cookies=False, on_would=on_would)
        self.logged_in_username = "tester"
        self.reads = []
        self.found = set()
        self.drafts = [
            {"referenceCode": "LD1", "geocacheCode": "GCE", "geocacheTypeId": 137, "geocacheTypeName": "EarthCache",
             "note": "", "loggedDate": "2026-12-15", "logType": "Found it"},
            {"referenceCode": "LD2", "geocacheCode": "GCT", "geocacheTypeId": 2, "geocacheTypeName": "Traditional",
             "note": "", "loggedDate": "2026-12-15", "logType": "Found it"}]
        FakeClient.instances.append(self)

    def switch_account(self, username, password=None): return True, "ok"
    def load_cookies(self, username=None): return True
    def is_logged_in(self): return True
    def get_cache_user_status(self, gc_code): return {"posted": (0.0, 0.0)}      # the listing is somewhere else than the file
    def ensure_valid_session(self, force=False): return True
    def is_cache_found(self, code): return (code in self.found, None)
    def is_cache_filtered(self, code, filters=None): return bool(filters and filters.is_excluded(EARTH.get(code, 2)))
    def is_earth_cache(self, code): return EARTH.get(code) == 137
    def is_virtual_cache(self, code): return False
    def get_cache_page_data(self, code):
        return {"owner_guid": "owner-guid", "owner_name": "owner", "personal_note": "Poznámka: 1) 12 m\n2) limestone",
                "listing_text": "Q1 Q2", "cache_name": f"Cache {code}"}
    def get_user_logs_for_cache(self, code):
        self.reads.append(("logs", code))
        return [{"log_code": "GL1", "text": "old", "log_type_id": 2, "iso_date": "2026-01-01T12:00:00.000Z"}]
    def get_log_drafts(self): return True, list(self.drafts), ""
    def get_user_lists(self): return [{"referenceCode": "BMLIST1", "name": "My list", "count": 2}]
    def get_list_geocaches(self, ref): return [{"referenceCode": "GCL1"}, {"referenceCode": "GCL2"}], "My list"
    def has_modified_coordinates(self, code): return False
    def has_personal_note(self, code): return False
    def get_cache_details(self, code, force_refresh=False): return {"geocacheType": {"id": EARTH.get(code, 2)}}
    def get_ignored_cache_codes(self): return set()
    def get_verification_token(self, force_refresh=False, sample_gccode=None): return "token"


@pytest.fixture
def cli(home, monkeypatch, capsys):
    """run(argv) -> (exit code, stdout, [would-lines]); the account is a fake one and the pacing is instant."""
    write_config(home, accounts=[{"id": "1", "username": "tester", "password": "x", "is_default": True}],
                 safety={"min_delay_seconds": 0.1, "max_delay_seconds": 0.1, "breather_interval": 1000,
                         "breather_duration_seconds": 0, "auto_relogin": False})
    FakeClient.instances.clear()
    import signal
    previous_sigint = signal.getsignal(signal.SIGINT)         # the commands install their own Ctrl-C handler
    monkeypatch.setattr(cli_commands, "make_client", lambda args, out, on_would=None: FakeClient(on_would=on_would))
    monkeypatch.setattr("time.sleep", lambda s: None)

    def run(*argv):
        capsys.readouterr()
        code = cli_commands.main(list(argv))
        out = capsys.readouterr().out
        return code, out, [ln.split("[dry run] would ", 1)[1] for ln in out.splitlines() if "[dry run] would " in ln]
    yield run
    signal.signal(signal.SIGINT, previous_sigint)


def test_parse_is_offline_and_understands_dates(home, capsys):
    assert cli_commands.main(["parse", "--file", os.path.join(DATA, "codes.txt")]) == 0
    out = capsys.readouterr().out
    assert "GC1ABC  2026-12-13" in out and "GC3GHI  2026-12-14" in out and "3 code(s)" in out
    assert cli_commands.main(["parse", "--file", os.path.join(DATA, "sample.gpx"), "--json"]) == 0
    result = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert result["codes"] == ["GC1ABC", "GC2DEF"] and result["ok"]


def test_parse_without_codes_fails(home):
    assert cli_commands.main(["parse", "--codes", "no codes here"]) == 1


def test_usage_errors_exit_2(cli):
    assert cli("log", "--codes", "GC1", "--type", "bogus", "--dry-run")[0] == 2
    assert cli("log", "--codes", "GC1", "--date", "2999-01-01", "--dry-run")[0] == 2
    assert cli("log", "--dry-run")[0] == 2                                   # no codes
    assert cli("log", "--codes", "GC1", "--skip-types", "nonsense", "--dry-run")[0] == 2
    assert cli("edit", "--codes", "GC1", "--dry-run")[0] == 2                # nothing to change
    assert cli("log", "--codes", "GC1", "--answers", "log", "--answer-source", "ai", "--dry-run")[0] == 2  # no AI configured


def test_refuses_to_change_anything_without_yes(cli):
    code, out, _ = cli("log", "--codes", "GC1ABC", "--text", "x")
    assert code == 2 and "--yes" in out
    code, out, _ = cli("delete", "--codes", "GC1ABC")
    assert code == 2
    assert not FakeClient.instances or not FakeClient.instances[-1].blocked_writes


def test_log_dry_run_announces_each_log(cli):
    code, out, would = cli("log", "--codes", "GC1ABC GC2DEF", "--type", "found", "--date", "13-12-2026",
                           "--text", "TFTC", "--dry-run")
    assert code == 0, out
    assert len([w for w in would if "create log" in w]) == 2
    assert "2026-12-13" in out and "TFTC" not in out.replace("4 chars", "")   # text length only, not the text
    assert "[dry run] Done: total=2, success=2, logged=2" in out


def test_log_uses_date_sections_and_template(cli):
    code, out, would = cli("log", "--file", os.path.join(DATA, "codes.txt"), "--template", "1", "--dry-run")
    assert code == 0, out
    dates = sorted(w.split(",")[1].strip() for w in would if "create log" in w)
    assert dates == ["2026-12-13", "2026-12-13", "2026-12-14"]


def test_log_skips_filtered_types(cli):
    code, out, would = cli("log", "--codes", "GCE GCT", "--skip-types", "earth", "--dry-run")
    assert code == 0 and len([w for w in would if "create log" in w]) == 1 and "GCT" in would[0]
    code, out, would = cli("log", "--codes", "GCE GCT", "--all-types", "--dry-run")
    assert len([w for w in would if "create log" in w]) == 2


def test_log_skips_already_found(cli):
    def run_with_found():
        import cli_commands as c
        orig = c.make_client
        c.make_client = lambda a, o, on_would=None: _found_client(on_would)
        try:
            return cli("log", "--codes", "GC1ABC GC2DEF", "--dry-run")
        finally:
            c.make_client = orig
    def _found_client(on_would):
        fc = FakeClient(on_would=on_would); fc.found = {"GC1ABC"}; return fc
    code, out, would = run_with_found()
    assert code == 0 and len([w for w in would if "create log" in w]) == 1 and "GC2DEF" in would[0]


def test_json_output_is_one_object_per_line(cli):
    code, out, _ = cli("log", "--codes", "GC1ABC", "--dry-run", "--json")
    lines = [json.loads(l) for l in out.strip().splitlines()]
    assert code == 0 and lines[-1]["type"] == "result" and lines[-1]["command"] == "log" and lines[-1]["dry_run"] is True
    assert all(l["type"] in ("log", "result") for l in lines)


def test_edit_keeps_what_is_not_given(cli):
    code, out, would = cli("edit", "--codes", "GC1ABC", "--text", "new text", "--dry-run")
    assert code == 0, out
    assert len(would) == 1 and "edit log GL1" in would[0] and "type 2" in would[0] and "2026-01-01" in would[0]
    code, out, would = cli("edit", "--codes", "GC1ABC", "--type", "dnf", "--date", "2026-02-03", "--dry-run")
    assert "type 3" in would[0] and "2026-02-03" in would[0] and "3 chars" in would[0]          # text "old" kept


def test_delete_ignore_unignore(cli, monkeypatch):
    assert "delete log GL1" in cli("delete", "--codes", "GC1ABC", "--dry-run")[2][0]
    assert "add GC1ABC to the ignore list" in cli("ignore", "--codes", "GC1ABC", "--dry-run")[2][0]
    monkeypatch.setattr(FakeClient, "get_ignored_cache_codes", lambda self: {"GC1ABC"})   # unignore only touches ignored ones
    assert "remove GC1ABC from the ignore list" in cli("unignore", "--codes", "GC1ABC", "--dry-run")[2][0]


def test_list_as_source_by_name(cli):
    code, out, would = cli("ignore", "--list", "my LIST", "--dry-run")
    assert code == 0 and sorted(w.split()[1] for w in would if "ignore list" in w) == ["GCL1", "GCL2"]


def test_answers_to_owner_in_dry_run(cli):
    code, out, would = cli("log", "--codes", "GCE GCT", "--answers", "log", "--answer-source", "note", "--dry-run")
    assert code == 0, out
    sent = [w for w in would if "Message Center message" in w]
    assert len(sent) == 1 and "limestone" in sent[0]                              # only the EarthCache gets one
    assert [w for w in would if "create log" in w]                                # and is logged afterwards
    code, out, would = cli("log", "--codes", "GCE", "--answers", "only", "--dry-run")
    assert [w for w in would if "Message Center message" in w] and not [w for w in would if "create log" in w]


def test_drafts_list_and_publish(cli):
    code, out, _ = cli("drafts", "--list")
    assert code == 0 and "GCE" in out and "2 draft(s)" in out
    code, out, would = cli("drafts", "--publish", "--dry-run")
    assert code == 0 and sorted(w for w in would if "publish draft" in w) == ["publish draft LD1", "publish draft LD2"]
    code, out, would = cli("drafts", "--publish", "--answers", "log", "--dry-run")
    assert len([w for w in would if "Message Center message" in w]) == 1


def test_coords_dry_run_from_gpx(cli):
    code, out, would = cli("coords", "--file", os.path.join(DATA, "sample.gpx"), "--dry-run")
    assert code == 0, out
    assert len([w for w in would if "corrected coordinates" in w]) == 2 and "50.087500, 14.421400" in would[0]


def test_lists_and_status(cli):
    code, out, _ = cli("lists")
    assert code == 0 and "BMLIST1" in out and "My list" in out
    code, out, _ = cli("status")
    assert code == 0 and "account: tester (default)" in out


def test_no_account_is_a_login_error(home, monkeypatch, capsys):
    monkeypatch.setattr(cli_commands, "make_client", lambda args, out, on_would=None: FakeClient(on_would=on_would))
    assert cli_commands.main(["log", "--codes", "GC1ABC", "--dry-run"]) == 3


def test_real_run_with_yes_reaches_the_client(home, monkeypatch, capsys):
    """--yes without --dry-run uses the REAL write methods of whatever client make_client returns."""
    calls = []

    class Recorder(FakeClient):
        def create_log(self, *a, **k): calls.append(a); return True, "ok"
    write_config(home, accounts=[{"id": "1", "username": "tester", "password": "x", "is_default": True}],
                 safety={"min_delay_seconds": 0.1, "max_delay_seconds": 0.1, "breather_interval": 1000,
                         "breather_duration_seconds": 0, "auto_relogin": False})
    monkeypatch.setattr(cli_commands, "make_client", lambda args, out, on_would=None: Recorder(on_would=on_would))
    monkeypatch.setattr("time.sleep", lambda s: None)
    assert cli_commands.main(["log", "--codes", "GC1ABC", "--text", "hi", "--yes"]) == 0
    assert len(calls) == 1 and calls[0][0] == "GC1ABC"


def test_main_dispatch_from_main_py(home, capsys):
    """`main.py parse ...` reaches the CLI (no window is opened)."""
    import main
    import sys
    old = sys.argv
    sys.argv = ["main.py", "parse", "--codes", "GC9XYZ"]
    try:
        with pytest.raises(SystemExit) as e:
            main.main()
    finally:
        sys.argv = old
    assert e.value.code == 0 and "GC9XYZ" in capsys.readouterr().out


def test_output_file_and_unexpected_errors(home, monkeypatch, capsys):
    out_file = home / "out.json"
    assert cli_commands.main(["parse", "--codes", "GC1ABC", "--json", "--output", str(out_file)]) == 0
    assert capsys.readouterr().out == ""                                       # nothing on the screen
    assert json.loads(out_file.read_text(encoding="utf-8").splitlines()[-1])["codes"] == ["GC1ABC"]

    def boom(args, out): raise ZeroDivisionError("kaboom")
    monkeypatch.setitem(cli_commands.HANDLERS, "parse", boom)
    assert cli_commands.main(["parse", "--codes", "GC1"]) == 1
    assert "Unexpected error: ZeroDivisionError" in capsys.readouterr().out
    from core import applog
    assert "kaboom" in open(applog.log_path(), encoding="utf-8").read()


def test_diagnose_command_writes_the_report(home, capsys):
    out_file = home / "diag.txt"
    assert cli_commands.main(["diagnose", "--output", str(out_file)]) == 0
    assert "== Application" in out_file.read_text(encoding="utf-8")
    assert (home / "diagnostics.txt").exists()


def test_diagnose_flag_of_main_py(home):
    """`main.py --diagnose --no-dialog` works in a fresh process and writes diagnostics.txt next to the config."""
    import subprocess
    import sys
    env = dict(os.environ, GC_AUTOLOGGER_HOME=str(home), PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "--diagnose", "--no-dialog"], env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=90)
    assert r.returncode == 0, r.stderr
    assert "== Application" in r.stdout and (home / "diagnostics.txt").exists()


def test_gpx_merge_command(home, tmp_path, capsys):
    out = tmp_path / "merged.gpx"
    sample = os.path.join(DATA, "sample.gpx")
    assert cli_commands.main(["gpx-merge", "--file", sample, "--file", sample, "--to", str(out), "--format", "garmin", "--json"]) == 0
    result = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert result["ok"] and result["caches"] == 2 and result["format"] == "garmin" and out.is_file()
    assert cli_commands.main(["gpx-merge", "--file", sample]) == 2                 # no output path known
    assert cli_commands.main(["gpx-merge", "--file", sample, "--to", sample]) == 1  # would overwrite its own input


def test_gpx_merge_command_skip_types(home, tmp_path, capsys):
    sample = os.path.join(DATA, "sample.gpx")
    assert cli_commands.main(["gpx-merge", "--file", sample, "--to", str(tmp_path / "o.gpx"), "--skip-types", "nonsense"]) == 2
    capsys.readouterr()
    assert cli_commands.main(["gpx-merge", "--file", sample, "--to", str(tmp_path / "o.gpx"), "--skip-types", "events", "--json"]) == 0
    assert "filtered_out" in json.loads(capsys.readouterr().out.strip().splitlines()[-1])
