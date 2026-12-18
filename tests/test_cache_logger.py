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


# ------------------------------------------------------------------ drafts of ANOTHER account
class SourceClient:
    """The account that owns the drafts: only read (never deleted, never promoted)."""
    def __init__(self, photos=2, photo_fail=False):
        self.photos = [{"url": f"https://img/{i}.jpg", "name": f"n{i}", "description": f"d{i}"} for i in range(photos)]
        self.photo_fail, self.calls = photo_fail, []

    def get_log_drafts(self):
        return True, [{"referenceCode": "LDX", "geocacheCode": "GCT1", "geocacheTypeId": 2, "geocacheTypeName": "Traditional",
                       "note": "pre", "loggedDate": "2026-12-18", "logType": "Found it"}], ""

    def get_log_draft_detail(self, ref):
        self.calls.append(("detail", ref))
        return True, {"note": "full text of the draft", "logTypeId": 2, "dateLoggedGeocacheTime": "2026-12-18T23:21:25.363"}, "ok"

    def get_draft_images(self, ref): return True, list(self.photos), ""
    def download_image(self, url):
        if self.photo_fail:
            return False, b"", "", "HTTP 500"
        return True, b"IMG" + url.encode(), "image/jpeg", "ok"
    def promote_log_draft(self, ref): raise AssertionError("a foreign draft must never be promoted / removed")


class LoggerClient(DraftsClient):
    def __init__(self, upload_ok=True, code="GL123", appears=True):
        super().__init__()
        self.created, self.images, self.last_log_code, self.upload_ok = [], [], "", upload_ok
        self.code, self.appears, self.last_log_response = code, appears, "[{}]"

    def get_user_logs_for_cache(self, gc):
        return [{"log_code": "GLOLD"}] + ([{"log_code": "GLNEW"}] if self.created and self.appears else [])

    def create_log(self, gc, type_id, date_iso, text, use_favorite_point=False):
        self.created.append((gc, type_id, date_iso, text))
        self.last_log_code = self.code
        return True, "Logged successfully"

    def add_log_image(self, log_code, data, filename="p.jpg", content_type="image/jpeg", name="", description=""):
        self.images.append((log_code, data, filename, name, description))
        return (True, "ok") if self.upload_ok else (False, "HTTP 500")


def run_foreign(logger, source, **kw):
    return CacheLogger(logger, fast_safety()).run_send_concepts(
        on_log=lambda m, l: None, source_client=source, source_name="owner", **kw)


def test_foreign_draft_is_logged_by_the_other_account_with_its_photos():
    src, me = SourceClient(photos=2), LoggerClient()
    r = run_foreign(me, src)
    assert r["success"] == 1 and r["failed"] == 0
    assert me.created == [("GCT1", 2, "2026-12-18T12:00:00.000Z", "full text of the draft")]    # type / date / text of the draft
    assert [i[0] for i in me.images] == ["GL123", "GL123"] and [i[3:] for i in me.images] == [("n0", "d0"), ("n1", "d1")]
    assert me.promoted == []                                          # nothing is promoted in the logging account


def test_foreign_draft_with_new_text_and_date():
    src, me = SourceClient(photos=1), LoggerClient()
    r = run_foreign(me, src, log_text="TFTC :)", keep_original_text=False, date_str="2026-12-01", keep_original_date=False)
    assert r["success"] == 1
    assert me.created == [("GCT1", 2, "2026-12-01T12:00:00.000Z", "TFTC :)")] and len(me.images) == 1


def test_foreign_draft_nothing_is_logged_when_a_photo_cannot_be_downloaded():
    src, me = SourceClient(photos=1, photo_fail=True), LoggerClient()
    r = run_foreign(me, src)
    assert r["success"] == 0 and r["failed"] == 1 and me.created == []


def test_foreign_draft_reports_a_photo_that_could_not_be_attached():
    src, me = SourceClient(photos=1), LoggerClient(upload_ok=False)
    r = run_foreign(me, src)
    assert len(me.created) == 1 and r["failed"] == 1 and "photo 1" in r["failed_items"][0]["reason"]


def test_foreign_draft_without_photos():
    src, me = SourceClient(photos=0), LoggerClient()
    r = run_foreign(me, src)
    assert r["success"] == 1 and r["failed"] == 0 and me.images == []


def test_foreign_draft_is_deleted_only_after_everything_was_posted():
    class Src(SourceClient):
        deleted = []
        def delete_log_draft(self, ref): self.deleted.append(ref); return True, "ok"
    src, me = Src(photos=1), LoggerClient()
    r = run_foreign(me, src, delete_source_drafts=True)
    assert r["success"] == 1 and r["failed"] == 0 and Src.deleted == ["LDX"]
    Src.deleted = []
    run_foreign(LoggerClient(), Src(photos=1), delete_source_drafts=False)
    assert Src.deleted == []                                          # off by default
    src, me = Src(photos=1), LoggerClient(upload_ok=False)
    r = run_foreign(me, src, delete_source_drafts=True)
    assert r["failed"] == 1 and Src.deleted == []                     # a photo is missing -> the draft is kept


def test_foreign_draft_delete_failure_is_reported():
    class Src(SourceClient):
        def delete_log_draft(self, ref): return False, "HTTP 500"
    r = run_foreign(LoggerClient(), Src(photos=0), delete_source_drafts=True)
    assert r["failed"] == 1 and "could not be deleted" in r["failed_items"][0]["reason"]


def test_foreign_draft_is_never_deleted_in_a_dry_run():
    class Src(SourceClient):
        def delete_log_draft(self, ref): raise AssertionError("dry run must not delete a draft")
    me = LoggerClient()
    me.dry_run = True
    r = run_foreign(me, Src(photos=1), delete_source_drafts=True)
    assert r["success"] == 1 and r["failed"] == 0


def test_foreign_draft_server_answer_without_a_log_code_is_checked_against_the_logbook():
    r = run_foreign(LoggerClient(code="", appears=False), SourceClient(photos=1))
    assert r["success"] == 0 and r["failed"] == 1 and "NOT created" in r["failed_items"][0]["reason"]
    me = LoggerClient(code="", appears=True)                      # created after all: the code is found in the logbook
    r = run_foreign(me, SourceClient(photos=1))
    assert r["success"] == 1 and me.images[0][0] == "GLNEW"
