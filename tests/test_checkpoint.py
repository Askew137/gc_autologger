"""Unfinished runs: Stop keeps them, a resume skips what is done (per account), every kind is independent."""
import json
import os
from types import SimpleNamespace

from core.checkpoint import RunCheckpointManager, RunSession
from operations.cache_logger import CacheLogger
from operations.multi_account import run_on_accounts

CODES = ["GC1", "GC2", "GC3", "GC4"]


class Safety:
    min_delay = max_delay = 0.0
    is_paused = False

    def __init__(self):
        self.is_cancelled = False

    def reset(self): self.is_cancelled = False
    def wait_before_next(self, *a, **k): return True


def acc(name):
    return SimpleNamespace(username=name, password="pw")


def test_stop_keeps_the_run_and_resume_goes_on_per_account(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    session = RunSession(mgr, "coords", CODES, ["main", "second"], {"mode": "ALL"})
    h = session.handle("main")
    h.record("GC1", True); h.record("GC2", True); h.record("GC3", False, "boom")
    assert session.end(keep_open=True) is True                       # Stop
    assert mgr.has_unfinished("coords")
    state = mgr.load_run("coords")
    assert state.status == "stopped" and state.settings == {"mode": "ALL"}
    assert (state.done_count, state.total_count) == (2, 8)

    again = RunSession(mgr, "coords", [], [], resume=True)
    assert again.handle("main").done() == {"GC1", "GC2"} and again.handle("second").done() == set()
    assert again.remaining("main") == 2 and again.remaining("second") == 4
    for code in ("GC3", "GC4"):
        again.handle("main").record(code, True)
    for code in CODES:
        again.handle("second").record(code, True)
    assert again.end(keep_open=True) is False                         # nothing left: finished, even if Stop was pressed
    assert not mgr.has_unfinished("coords") and not os.path.exists(mgr._state_file("coords"))
    assert any(f.endswith("_completed.json") for f in os.listdir(tmp_path))


def test_a_finished_run_is_archived_even_with_failures(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    session = RunSession(mgr, "logging", CODES, ["main"], {})
    session.handle("main").record("GC1", False, "x")
    assert session.end(keep_open=False) is False and not mgr.has_unfinished("logging")


def test_kinds_are_independent(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    for kind in ("coords", "logging", "ignore", "unignore"):
        s = RunSession(mgr, kind, CODES, ["main"], {})
        s.end(keep_open=True)
    assert all(mgr.has_unfinished(k) for k in ("coords", "logging", "ignore", "unignore"))
    mgr.discard_run("ignore")
    assert [mgr.has_unfinished(k) for k in ("coords", "logging", "ignore", "unignore")] == [True, True, False, True]


def test_state_file_of_the_previous_version_is_still_resumable(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    with open(mgr._state_file("coords"), "w", encoding="utf-8") as f:
        json.dump({"run_id": "coords_1", "file_path": "a.gpx", "mode": "OVERWRITE_ALL", "total": 5,
                   "completed_gccodes": ["GC1", "GC2"], "status": "in_progress"}, f)
    state = mgr.load_run("coords")
    assert mgr.has_unfinished("coords") and state.settings["file_path"] == "a.gpx"
    assert state.done_for("whoever") == {"GC1", "GC2"} and state.remaining_for("whoever") == 3


def test_stop_in_the_first_account_keeps_the_others_and_resume_skips_finished_accounts(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    safety = Safety()
    seen = []

    def first(client, name, primary, handle):
        seen.append(name)
        handle.record("GC1", True)
        safety.is_cancelled = True                                   # the user presses Stop
        return {"total": 4, "success": 1, "cancelled": True}
    session = RunSession(mgr, "ignore", CODES, ["main", "second"], {})
    res = run_on_accounts("C", "main", [acc("second")], safety, first, lambda m, l: None, session=session,
                          open_client=lambda a: ("c2", "ok"))
    assert seen == ["main"] and res["resumable"] is True

    safety.is_cancelled = False
    seen.clear()

    def second_go(client, name, primary, handle):
        seen.append(name)
        for code in CODES:
            handle.record(code, True)
        return {"total": 4, "success": 4}
    session = RunSession(mgr, "ignore", [], [], resume=True)
    res = run_on_accounts("C", "main", [acc("second")], safety, second_go, lambda m, l: None, session=session,
                          open_client=lambda a: ("c2", "ok"))
    assert seen == ["main", "second"] and res["resumable"] is False and not mgr.has_unfinished("ignore")


def test_failed_login_keeps_the_run_for_a_retry(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    session = RunSession(mgr, "coords", CODES, ["main", "second"], {})

    def ok(client, name, primary, handle):
        for code in CODES:
            handle.record(code, True)
        return {"total": 4, "success": 4}
    res = run_on_accounts("C", "main", [acc("second")], Safety(), ok, lambda m, l: None, item_count=4, session=session,
                          open_client=lambda a: (None, "bad password"))
    assert res["resumable"] is True and mgr.has_unfinished("coords")
    assert mgr.load_run("coords").remaining_for("second") == 4


class IgnoreClient:
    dry_run = False

    def __init__(self, on_list=()):
        self.on_list, self.ignored_calls = set(on_list), []
        self.ignored_list_complete = True
        self.ignored_list_total = None

    def ensure_valid_session(self, force=False): return True
    def get_ignored_cache_codes(self): return set(self.on_list)

    def ignore_cache(self, code):
        self.ignored_calls.append(code)
        self.on_list.add(code)
        return True, "Added"

    def unignore_cache(self, code):
        self.ignored_calls.append(code)
        self.on_list.discard(code)
        return True, "Removed"


def test_ignore_records_what_the_server_confirmed_and_resume_skips_it(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    session = RunSession(mgr, "ignore", CODES, ["main"], {})
    client = IgnoreClient(on_list={"GC1"})
    res = CacheLogger(client, Safety()).run_ignore(CODES, on_log=lambda m, l: None, checkpoint=session.handle("main"))
    assert res["success"] == 4 and client.ignored_calls == ["GC2", "GC3", "GC4"]
    assert mgr.load_run("ignore").done_for("main") == set(CODES)

    # a later run of the same codes: everything is skipped as done
    again = IgnoreClient()
    res = CacheLogger(again, Safety()).run_ignore(CODES, on_log=lambda m, l: None, checkpoint=session.handle("main"))
    assert again.ignored_calls == [] and res["skipped"] == 4


def test_ignore_stopped_before_the_check_does_not_claim_unconfirmed_items(tmp_path):
    mgr = RunCheckpointManager(str(tmp_path))
    session = RunSession(mgr, "unignore", CODES, ["main"], {})
    safety = Safety()
    client = IgnoreClient(on_list=set(CODES))
    real = client.unignore_cache

    def stop_after_two(code):
        out = real(code)
        if len(client.ignored_calls) == 2:
            safety.is_cancelled = True
        return out
    client.unignore_cache = stop_after_two
    CacheLogger(client, safety).run_unignore(CODES, on_log=lambda m, l: None, checkpoint=session.handle("main"))
    # stopped: the two changes were not re-read from the server, so they are redone on resume (harmless, 0 requests)
    assert mgr.load_run("unignore").done_for("main") == set()


class UploadClient:
    """Enough of the client for CoordinateUploader in 'overwrite all' mode."""
    def __init__(self, on_item=None):
        self.uploaded, self.on_item = [], on_item

    def ensure_valid_session(self, force=False): return True
    def get_verification_token(self, sample_gccode=None): return "token"

    def upload_coordinates(self, code, lat, lon):
        self.uploaded.append(code)
        if self.on_item:
            self.on_item(code)
        return True, "ok"

    def upload_personal_note(self, code, note): return True, "ok"
    def get_cache_user_status(self, code): return {"posted": (0.0, 0.0)}
    def __getattr__(self, name): return lambda *a, **k: (True, "ok")


def test_coordinate_upload_stopped_and_resumed(tmp_path):
    from core.gpx_parser import WaypointItem
    from operations.coordinate_uploader import CoordinateUploader
    items = [WaypointItem(gccode=c, lat=50.0, lon=14.0) for c in CODES]
    mgr = RunCheckpointManager(str(tmp_path))
    safety = Safety()
    quiet = lambda m, l: None                                              # noqa: E731

    def stop_after_two(code):
        if code == "GC2":
            safety.is_cancelled = True
    session = RunSession(mgr, "coords", CODES, ["main"], {})
    first = UploadClient(on_item=stop_after_two)
    CoordinateUploader(first, safety).run(items, upload_notes=False, on_log=quiet, checkpoint=session.handle("main"))
    assert first.uploaded == ["GC1", "GC2"]
    assert session.end(keep_open=True) is True and mgr.has_unfinished("coords")

    safety.is_cancelled = False
    again = RunSession(mgr, "coords", CODES, ["main"], {}, resume=True)
    second = UploadClient()
    res = CoordinateUploader(second, safety).run(items, upload_notes=False, on_log=quiet, checkpoint=again.handle("main"))
    assert second.uploaded == ["GC3", "GC4"] and res["failed"] == 0
    assert again.end(keep_open=False) is False and not mgr.has_unfinished("coords")


def test_token_falls_back_to_another_page_and_reports_why_it_failed(home):
    from core.client import GeocachingClient

    class Resp:
        def __init__(self, status, text=""):
            self.status_code, self.text = status, text

    c = GeocachingClient(persist_cookies=False)
    seen = []

    def get(url, **k):
        seen.append(url)
        if "GCBAD" in url:
            return Resp(403)
        if url.endswith("/geocache/GC24Q85"):
            return Resp(200, '<input name="__RequestVerificationToken" type="hidden" value="tok123" />')
        return Resp(404)
    c.session.get = get
    assert c.get_verification_token(sample_gccode="GCBAD") == "tok123"
    assert seen[0].endswith("/geocache/GCBAD") and seen[-1].endswith("/geocache/GC24Q85")

    c2 = GeocachingClient(persist_cookies=False)
    c2.session.get = lambda url, **k: Resp(403)
    assert c2.get_verification_token(sample_gccode="GCBAD") is None
    assert "HTTP 403" in c2.last_token_problem and "/geocache/GCBAD" in c2.last_token_problem


def test_refused_request_with_a_passing_check_forces_one_real_login(home):
    from core.client import GeocachingClient
    c = GeocachingClient(persist_cookies=False)
    c.current_credentials = ("u", "p")
    c.is_logged_in = lambda: True                      # the half valid session: account pages still accept it
    logins = []
    c.login = lambda u, p, **k: (logins.append(u) or (True, "ok"))
    assert c.ensure_valid_session() is True and not logins          # a normal check does not log in
    assert c.ensure_valid_session(force=True) is True and logins == ["u"]
    assert c.ensure_valid_session(force=True) is True and logins == ["u"]   # not again within the gap
    c._last_forced_login -= c.FORCED_LOGIN_GAP + 1
    c.ensure_valid_session(force=True)
    assert logins == ["u", "u"]
