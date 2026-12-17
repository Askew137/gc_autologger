"""Bulk operations of CacheLogger against a fake client (ported from the original regression scripts)."""
from core.config import AnswerTemplate, FilterConfig
from core.safety import SafetyManager
from operations.cache_logger import CacheLogger


def fast_safety():
    sm = SafetyManager()
    sm.min_delay = sm.max_delay = 0
    return sm


class DraftsClient:
    logged_in_username = "me"

    def __init__(self, send_ok=True, conv=True):
        self.send_ok, self.conv, self.promoted = send_ok, conv, []

    def get_log_drafts(self):
        return True, [
            {"referenceCode": "LD1", "geocacheCode": "GCEC1", "geocacheTypeId": 137, "geocacheTypeName": "EarthCache",
             "note": "", "loggedDate": "2026-12-15", "logType": "Found it"},
            {"referenceCode": "LD2", "geocacheCode": "GCTR2", "geocacheTypeId": 2, "geocacheTypeName": "Traditional",
             "note": "", "loggedDate": "2026-12-15", "logType": "Found it"}], ""

    def is_earth_cache(self, c): return False
    def is_virtual_cache(self, c): return False
    def get_cache_page_data(self, c):
        return {"owner_guid": "g", "owner_name": "own", "personal_note": "ans", "listing_text": "", "cache_name": "X"}
    def get_or_create_conversation(self, g): return "cv" if self.conv else None
    def send_message_center_message(self, c, t): return (self.send_ok, "ok" if self.send_ok else "HTTP 500")
    def promote_log_draft(self, r): self.promoted.append(r); return True, "ok"


def send_drafts(client):
    progress = []
    result = CacheLogger(client, fast_safety()).run_send_concepts(
        on_log=lambda m, l: None, on_progress=lambda *a: progress.append(a), send_answers=True,
        answer_templates=[AnswerTemplate(name="t", text="[...]")], on_ask_answer=lambda p: ("SEND", "a", "t"))
    return result, progress


def test_drafts_with_answers_are_published_after_the_answer_was_sent():
    c = DraftsClient()
    r, progress = send_drafts(c)
    assert c.promoted == ["LD1", "LD2"] and r["failed"] == 0 and len(progress) == 2


def test_draft_is_not_published_when_the_answer_could_not_be_sent():
    c = DraftsClient(send_ok=False)
    r, _ = send_drafts(c)
    assert c.promoted == ["LD2"] and r["failed"] == 1          # the EarthCache stays a draft, the traditional one goes live


def test_draft_is_not_published_without_a_conversation():
    c = DraftsClient(conv=False)
    r, _ = send_drafts(c)
    assert c.promoted == ["LD2"] and r["failed"] == 1


class SimpleClient:
    logged_in_username = "u"
    types = {"GCE": 137, "GCT": 2}

    def __init__(self):
        self.touched = []

    def ensure_valid_session(self, force=False): return True
    def clear_cache_details(self): pass
    def is_cache_found(self, c): return (False, None)
    def is_cache_filtered(self, code, f): return bool(f) and f.is_excluded(self.types.get(code))
    def create_log(self, c, t, d, x): return (True, "ok")
    def get_user_logs_for_cache(self, code):
        self.touched.append(code)
        return [{"log_code": "GL1", "text": "t", "log_type_id": 2, "iso_date": "2026-01-01T12:00:00.000Z"}]
    def update_log(self, *a, **k): return (True, "ok")
    def delete_log(self, *a, **k): return (True, "ok")
    def __getattr__(self, name): return lambda *a, **k: (True, "ok")


def test_create_edit_delete_share_the_helpers():
    logger = CacheLogger(SimpleClient(), fast_safety())
    assert logger.run_log(["GC1", "GC2", "GC3"], "FOUND", "2026-12-15", "x", on_log=lambda m, l: None)["logged"] == 3
    assert logger.run_edit_log(["GC1", "GC2"], "FOUND", "2026-12-15", "new", on_log=lambda m, l: None)["success"] == 2
    assert logger.run_delete_log(["GC1", "GC2"], on_log=lambda m, l: None)["success"] == 2


def test_edit_and_delete_skip_filtered_types_without_touching_them():
    filters = FilterConfig()
    filters.set_group_excluded("earth", True)
    for method in ("run_delete_log", "run_edit_log"):
        client = SimpleClient()
        res = getattr(CacheLogger(client, fast_safety()), method)(["GCE", "GCT"], filters=filters, on_log=lambda m, l: None)
        assert client.touched == ["GCT"], method
        assert res["total"] == 2
        client = SimpleClient()
        getattr(CacheLogger(client, fast_safety()), method)(["GCE", "GCT"], on_log=lambda m, l: None)
        assert client.touched == ["GCE", "GCT"], method


def test_answer_requests_carry_a_counter_for_the_answer_window():
    payloads = []

    def ask(p):
        payloads.append(p)
        return ("SEND", "a", "t")
    CacheLogger(DraftsClient(), fast_safety()).run_send_concepts(
        on_log=lambda m, l: None, send_answers=True, answer_templates=[AnswerTemplate(name="t", text="[...]")], on_ask_answer=ask)
    assert [p["answer_number"] for p in payloads] == [1]
    assert payloads[0]["answers_total"] == 1          # one of the two drafts is an EarthCache
