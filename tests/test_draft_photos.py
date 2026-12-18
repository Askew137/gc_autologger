"""Photos of a draft: reading the list, downloading, attaching to a new log (fake HTTP session, nothing leaves the machine)."""
from core.client import GeocachingClient


class Resp:
    def __init__(self, status=200, payload=None, content=b"", headers=None, text=""):
        self.status_code, self._payload, self.content, self.headers = status, payload, content, headers or {}
        self.text = text or str(payload)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, routes):
        self.routes, self.sent = routes, []

    def _answer(self, method, url, **kw):
        self.sent.append((method, url, kw))
        for (m, part), resp in self.routes.items():
            if m == method and part in url:
                return resp
        return Resp(404)

    def get(self, url, **kw): return self._answer("GET", url, **kw)
    def post(self, url, **kw): return self._answer("POST", url, **kw)
    def put(self, url, **kw): return self._answer("PUT", url, **kw)


def make_client(routes):
    c = GeocachingClient(persist_cookies=False)
    c.session = FakeSession(routes)
    c.ensure_valid_session = lambda force=False: True
    c.get_oauth_bearer_token = lambda force_refresh=False: "bearer"
    c.get_csrf_token = lambda force_refresh=False: "csrf"
    return c


def test_draft_images_are_read_with_their_address_and_titles():
    c = make_client({("GET", "/logdrafts/LD1/images"): Resp(payload={"total": 2, "data": [
        {"url": "https://img.geocaching.com/a.jpg", "name": "Pyramid", "description": "top"},
        {"guid": "abc-123"}]})})
    ok, photos, _ = c.get_draft_images("LD1")
    assert ok and photos == [{"url": "https://img.geocaching.com/a.jpg", "name": "Pyramid", "description": "top"},
                             {"url": "https://img.geocaching.com/abc-123.jpg", "name": "", "description": ""}]


def test_draft_without_images_and_unknown_shape():
    c = make_client({("GET", "/images"): Resp(payload={"total": 0, "data": []})})
    assert c.get_draft_images("LD1") == (True, [], "0 photo(s)")
    c = make_client({("GET", "/images"): Resp(payload={"total": 1, "data": [{"weird": 1}]})})
    ok, _, msg = c.get_draft_images("LD1")
    assert not ok and "no address" in msg


def test_download_image():
    c = make_client({("GET", "img.geocaching.com"): Resp(content=b"JPEG", headers={"Content-Type": "image/png; x=1"})})
    assert c.download_image("https://img.geocaching.com/a.png") == (True, b"JPEG", "image/png", "ok")
    assert c.download_image("https://other/x")[0] is False


def test_add_log_image_uploads_then_sets_title_and_description():
    c = make_client({("POST", "/api/live/v1/logs/GL9/images"): Resp(payload={"guid": "g1", "url": "https://img/g1.jpg", "success": True}),
                     ("PUT", "/api/live/v1/images/GL9/g1/replace"): Resp(payload={"url": "https://img/g1.jpg"})})
    ok, msg = c.add_log_image("GL9", b"DATA", "p.jpg", "image/jpeg", "Title", "Text")
    assert ok, msg
    post, put = c.session.sent
    assert post[2]["files"]["image"] == ("p.jpg", b"DATA", "image/jpeg") and post[2]["headers"]["CSRF-Token"] == "csrf"
    assert put[2]["data"] == {"name": "Title", "description": "Text"}


def test_add_log_image_failure_is_reported():
    c = make_client({("POST", "/images"): Resp(status=500, text="boom")})
    ok, msg = c.add_log_image("GL9", b"DATA")
    assert not ok and "HTTP 500" in msg
