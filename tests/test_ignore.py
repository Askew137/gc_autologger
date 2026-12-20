"""Ignore list: paging past 500 caches, no false "already un-ignored", server-side verification, removal from a list."""
import json

from core.client import GeocachingClient
from core.safety import SafetyManager
from operations.cache_logger import CacheLogger


class Resp:
    def __init__(self, status=200, payload=None, text="", url="https://www.geocaching.com/x"):
        self.status_code, self._payload, self.text, self.url = status, payload, text or json.dumps(payload or {}), url

    def json(self):
        return self._payload


def client_with(home):
    c = GeocachingClient(persist_cookies=False)
    c.get_oauth_bearer_token = lambda force_refresh=False: "bearer"
    c.get_csrf_token = lambda force_refresh=False: "csrf"
    return c


def test_ignore_list_is_read_page_by_page(home):
    c = client_with(home)
    c.IGNORE_PAGE_SIZE = 2
    codes = [f"GC{i}" for i in range(5)]
    calls = []

    def get(url, **kw):
        calls.append(url)
        if "type=il" in url:
            return Resp(payload={"total": 1, "data": [{"referenceCode": "ILX"}]})
        skip = int(url.split("skip=")[1].split("&")[0])
        return Resp(payload={"total": 5, "data": [{"referenceCode": x} for x in codes[skip:skip + 2]]})
    c.session.get = get
    assert c.get_ignored_cache_codes() == set(codes)
    assert c.ignored_list_complete and c.ignored_list_total == 5
    assert sum("/ILX/geocaches" in u for u in calls) == 3


def test_failed_read_is_flagged_incomplete(home):
    c = client_with(home)
    c.session.get = lambda url, **kw: Resp(status=500, text="boom")
    assert c.get_ignored_cache_codes() == set() and not c.ignored_list_complete


class FakeIgnoreClient:
    """Server whose ignore list holds `server`; `snapshot` is what get_ignored_cache_codes() reports."""
    logged_in_username = "u"

    def __init__(self, server, complete=True, apply_changes=True):
        self.server, self.complete, self.apply = set(server), complete, apply_changes
        self.ignored_list_complete, self.ignored_list_total = complete, len(server)
        self.unignored, self.removed_from_list, self.copied_to_list = [], [], []

    def ensure_valid_session(self, force=False): return True
    def get_ignored_cache_codes(self):
        self.ignored_list_complete = self.complete
        return set(sorted(self.server)[:2]) if not self.complete else set(self.server)
    def ignore_cache(self, code):
        if self.apply: self.server.add(code)
        return True, "Added to Ignore list"
    def unignore_cache(self, code):
        self.unignored.append(code)
        if self.apply: self.server.discard(code)
        return True, "Removed from Ignore list (un-ignored)"
    def remove_cache_from_list(self, ref, code): self.removed_from_list.append((ref, code)); return True, "ok"
    copy_ok = True
    def add_cache_to_list(self, ref, code):
        if not self.copy_ok: return False, "HTTP 500"
        self.copied_to_list.append((ref, code)); return True, "ok"


def logger(client):
    sm = SafetyManager(); sm.min_delay = sm.max_delay = 0
    return CacheLogger(client, sm)


def test_unignore_does_not_trust_a_partial_snapshot():
    c = FakeIgnoreClient({"GC1", "GC2", "GC3", "GC4"}, complete=False)     # snapshot knows only GC1, GC2
    res = logger(c).run_unignore(["GC3", "GC4"], on_log=lambda m, l: None)
    assert c.unignored == ["GC3", "GC4"] and res["success"] == 2 and res["failed"] == 0


def test_unignore_skips_only_when_the_snapshot_is_complete():
    c = FakeIgnoreClient({"GC1"}, complete=True)
    res = logger(c).run_unignore(["GC9"], on_log=lambda m, l: None)
    assert c.unignored == [] and res["success"] == 1


def test_success_that_the_server_did_not_apply_becomes_a_failure():
    c = FakeIgnoreClient(set(), apply_changes=False)                         # stale session: answers 200, changes nothing
    msgs = []
    res = logger(c).run_ignore(["GC1", "GC2"], on_log=lambda m, l: msgs.append((l, m)))
    assert res["success"] == 0 and res["failed"] == 2
    assert {i["gccode"] for i in res["failed_items"]} == {"GC1", "GC2"} and any(l == "error" for l, _ in msgs)
    c = FakeIgnoreClient({"GC1"}, apply_changes=False)
    res = logger(c).run_unignore(["GC1"], on_log=lambda m, l: None)
    assert res["failed"] == 1


def test_applied_changes_are_confirmed_and_source_list_is_emptied():
    c = FakeIgnoreClient(set())
    res = logger(c).run_ignore(["GC1", "GC2"], on_log=lambda m, l: None, source_list_code="BMX", remove_from_source_list=True)
    assert res["success"] == 2 and res["failed"] == 0 and c.server == {"GC1", "GC2"}
    assert c.removed_from_list == [("BMX", "GC1"), ("BMX", "GC2")]


def test_remove_from_list_uses_the_trpc_call_of_the_website(home):
    c = client_with(home)
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, headers=headers, body=json)
        return Resp(payload=[{"result": {"data": {"count": 1}}}])
    c.session.post = post
    ok, msg = c.remove_cache_from_list("https://www.geocaching.com/plan/lists/BMG0V53", "gca840r")
    assert ok and "Removed GCA840R" in msg
    assert seen["url"].endswith("/api/live/v1/trpc/web.lists.bulkDeleteGeocaches?batch=1")
    assert seen["body"] == {"0": {"listReferenceCode": "BMG0V53", "referenceCodes": ["GCA840R"]}}
    assert seen["headers"]["CSRF-Token"] == "csrf" and seen["headers"]["Authorization"] == "Bearer bearer"


def test_remove_from_list_reports_api_errors(home):
    c = client_with(home)
    c.session.post = lambda *a, **k: Resp(payload=[{"error": {"message": "FORBIDDEN"}}])
    ok, msg = c.remove_cache_from_list("BMG0V53", "GC1")
    assert not ok and "FORBIDDEN" in msg


def test_unrecognised_ignore_page_is_an_error_not_a_success(home):
    """A stale login session is redirected to 'Become a Premium Member': that must not be reported as 'Added'."""
    c = client_with(home)
    c.session.get = lambda url, **kw: Resp(
        text='<html data-geocache-guid="aaaa-bbbb" data-wpt-type-id="2"></html>' if "/geocache/" in url else "<html>upgrade</html>",
        url="https://payments.geocaching.com/?upgrade=true" if "ignore.aspx" in url else url)
    posted = []
    c.session.post = lambda *a, **k: posted.append(a) or Resp()
    c.get_verification_token = lambda **k: "tok"
    ok, msg = c.ignore_cache("GC1")
    assert not ok and "not recognised" in msg and not posted


def test_add_to_list_uses_the_trpc_call_of_the_website(home):
    c = client_with(home)
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, body=json)
        return Resp(payload=[{"result": {"data": {}}}])
    c.session.post = post
    ok, msg = c.add_cache_to_list("BMG0V53", "gca840r")
    assert ok and "Added GCA840R" in msg
    assert seen["url"].endswith("/api/live/v1/trpc/web.lists.bulkAddGeocaches?batch=1")
    assert seen["body"] == {"0": {"listReferenceCode": "BMG0V53", "referenceCodes": ["GCA840R"]}}
    c.session.post = lambda *a, **k: Resp(payload=[{"error": {"message": "FORBIDDEN"}}])
    ok, msg = c.add_cache_to_list("BMG0V53", "GC1")
    assert not ok and "FORBIDDEN" in msg


def test_ignore_copies_to_the_chosen_list_before_leaving_the_source_list(home):
    fake = FakeIgnoreClient([])
    res = logger(fake).run_ignore(["GC1AAA", "GC2BBB"], source_list_code="BMSRC", remove_from_source_list=True,
                                  copy_to_list_code="BMTRASH")
    assert res["success"] == 2
    assert fake.copied_to_list == [("BMTRASH", "GC1AAA"), ("BMTRASH", "GC2BBB")]
    assert fake.removed_from_list == [("BMSRC", "GC1AAA"), ("BMSRC", "GC2BBB")]


def test_a_failed_copy_keeps_the_cache_in_the_source_list(home):
    fake = FakeIgnoreClient([])
    fake.copy_ok = False
    res = logger(fake).run_ignore(["GC1AAA"], source_list_code="BMSRC", remove_from_source_list=True, copy_to_list_code="BMTRASH")
    assert res["success"] == 1 and fake.removed_from_list == [] and fake.copied_to_list == []


def test_copy_to_a_list_works_without_emptying_a_source_list(home):
    """The copy list is independent of "empty the source list" (it used to do nothing without it)."""
    fake = FakeIgnoreClient([])
    res = logger(fake).run_ignore(["GC1AAA"], copy_to_list_code="BMTRASH")
    assert res["success"] == 1 and fake.copied_to_list == [("BMTRASH", "GC1AAA")] and fake.removed_from_list == []


def test_create_list_uses_the_trpc_call_of_the_website(home):
    c = client_with(home)
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, body=json)
        return Resp(payload=[{"result": {"data": {"referenceCode": "bmab12c", "name": "Trash 4"}}}])
    c.session.post = post
    ok, msg, ref = c.create_list("  Trash 4 ")
    assert ok and ref == "BMAB12C"
    assert seen["url"].endswith("/api/live/v1/trpc/web.lists.create?batch=1")
    assert seen["body"] == {"0": {"name": "Trash 4", "type": {"code": "bm"}}}
    c.session.post = lambda *a, **k: Resp(payload=[{"error": {"message": "NOPE"}}])
    ok, msg, ref = c.create_list("x")
    assert not ok and ref is None and "NOPE" in msg
    assert c.create_list("  ")[0] is False
    c.session.post = lambda *a, **k: Resp(status=401, text='[{"error":{"message":"Upstream ... responded with 401","data":{"code":"UNAUTHORIZED"}}}]')
    ok, msg, ref = c.create_list("x")
    assert not ok and "Premium" in msg
