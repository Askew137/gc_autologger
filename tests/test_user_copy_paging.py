"""Copy user with a password: the log table of the other account is paged (ASP.NET postbacks), read page by page over HTTP."""
import operations.user_copy as uc
from core.safety import SafetyManager
from operations.user_copy import UserLogCopier


def page(rows, number, pages, hidden="VS1"):
    """One page of /my/logs.aspx: rows = [(date text, code)], like the real table (newest first)."""
    trs = "".join(f'<tr><td></td><td><img src="/images/wpttypes/2.gif"></td><td>{d}</td><td><a href="/geocache/{c}">x</a></td></tr>'
                  for d, c in rows)
    nxt = (f"<a href=\"javascript:__doPostBack(&#39;ctl00$ContentBody$pgrTop$ctl0{pages}&#39;,&#39;&#39;)\"><b>Další</b></a>"
           if number < pages else
           "<a href=\"javascript:__doPostBack(&#39;ctl00$ContentBody$pgrTop$lbGoToPage_1&#39;,&#39;&#39;)\">1</a>")
    return (f'<form><input type="hidden" name="__VIEWSTATE" value="{hidden}{number}" /><table>{trs}</table>'
            f'<td class="PageBuilderWidget"><span>Celkem: <b>99</b> - Strana: <b>{number}</b> z <b>{pages}</b></span></td>'
            f'<td class="PageBuilderWidget">{nxt}</td></form>')


class Resp:
    def __init__(self, text, status=200, url="https://www.geocaching.com/my/logs.aspx"):
        self.text, self.status_code, self.url = text, status, url


class FakeSession:
    def __init__(self, pages):
        self.pages, self.posts = pages, []

    def get(self, url, **kw): return Resp(self.pages[0])
    def post(self, url, data=None, **kw):
        self.posts.append(data)
        current = int(data["__VIEWSTATE"][-1])             # the view state names the page it came from
        return Resp(self.pages[current])


class FakeTarget:
    BASE_URL = "https://www.geocaching.com"
    rate_limit_handler = None
    def __init__(self, session): self.session = session
    def switch_account(self, u, p): return True, "ok"


def run(monkeypatch, pages, start="2026-12-10", end="2026-12-12"):
    sess = FakeSession(pages)
    monkeypatch.setattr(uc, "GeocachingClient", lambda persist_cookies=False: FakeTarget(sess))
    monkeypatch.setattr(uc.time, "sleep", lambda s: None)
    copier = UserLogCopier(object(), SafetyManager())
    logs = []
    res = copier._fetch_via_authenticated_http("u", "p", start, end, set(), [], lambda m, l: logs.append(m))
    return res, sess, copier, logs


def test_pages_are_followed_until_the_range_is_passed(monkeypatch):
    pages = [page([("13.12.2026", "GC1")], 1, 4),
             page([("12.12.2026", "GC2"), ("11.12.2026", "GC3")], 2, 4),
             page([("10.12.2026", "GC4"), ("09.12.2026", "GC5")], 3, 4),
             page([("08.12.2026", "GC6")], 4, 4),            # everything on this page is older: the scan ends here
             page([("07.12.2026", "GC7")], 5, 4)]
    res, sess, copier, _ = run(monkeypatch, pages)
    assert res == ["GC4", "GC3", "GC2"]                      # chronological (oldest first), GC1 is newer than the range
    assert len(sess.posts) == 3 and sess.posts[0]["__EVENTTARGET"].endswith("pgrTop$ctl04") and sess.posts[0]["__VIEWSTATE"] == "VS11"
    assert copier.found_dates["GC3"] == "2026-12-11"


def test_a_single_page_needs_no_postback(monkeypatch):
    res, sess, *_ = run(monkeypatch, [page([("11.12.2026", "GC1")], 2, 1)])
    assert res == ["GC1"] and sess.posts == []


def test_reads_all_pages_when_the_range_reaches_far_back(monkeypatch):
    pages = [page([("13.12.2026", "GC1")], 1, 4), page([("12.12.2026", "GC2")], 2, 4), page([("11.12.2026", "GC3")], 3, 4),
             page([("10.12.2026", "GC4")], 4, 4)]
    res, sess, *_ = run(monkeypatch, pages, start="2026-01-01", end="2026-12-31")
    assert res == ["GC4", "GC3", "GC2", "GC1"] and len(sess.posts) == 3


def test_a_failing_page_keeps_what_was_read(monkeypatch):
    pages = [page([("13.12.2026", "GC1")], 1, 3), page([("12.12.2026", "GC2")], 2, 3)]
    class Broken(FakeSession):
        def post(self, url, data=None, **kw):
            if len(self.posts) == 1:                          # the second page request fails
                self.posts.append(data)
                return Resp("", status=500)
            return super().post(url, data=data, **kw)
    monkeypatch.setattr(uc, "GeocachingClient", lambda persist_cookies=False: FakeTarget(Broken(pages)))
    monkeypatch.setattr(uc.time, "sleep", lambda s: None)
    res = UserLogCopier(object(), SafetyManager())._fetch_via_authenticated_http(
        "u", "p", "2026-01-01", "2026-12-31", set(), [], lambda m, l: None)
    assert res == ["GC2", "GC1"]
