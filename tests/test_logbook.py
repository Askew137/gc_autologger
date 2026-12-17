"""get_user_logs_for_cache must never hand edit/delete somebody else's log (anonymous HTML session bug)."""
import json

from core.client import GeocachingClient


class Resp:
    status_code = 200

    def __init__(self, text="", payload=None):
        self.text, self._p = text, payload

    def json(self):
        return self._p


def entry(i, user):
    return {"LogID": 1000 + i, "LogTypeID": 2, "LogType": "Found it", "Visited": "2026-12-01", "LogText": f"log {i}", "UserName": user}


def make(home, pages):
    """`pages` = successive logbook answers; every call of the logbook takes the next one."""
    c = GeocachingClient(persist_cookies=False)
    c.logged_in_username = "Me"
    c.current_credentials = ("Me", "pw")
    answers = iter(pages)
    c.session.get = lambda url, **kw: (Resp(payload={"status": "success", "data": next(answers)}) if "logbook" in url
                                       else Resp(text="var userToken = 'abc';"))
    logins = []
    c.login = lambda u, p, **kw: (logins.append(u) or True, "ok")
    return c, logins


def test_only_own_logs_are_returned(home):
    c, logins = make(home, [[entry(1, "Me"), entry(2, "Me")]])
    assert [l["author"] for l in c.get_user_logs_for_cache("GC1")] == ["Me", "Me"] and not logins


def test_anonymous_logbook_triggers_one_relogin_and_a_retry(home):
    c, logins = make(home, [[entry(1, "Alice"), entry(2, "Bob")], [entry(3, "Me")]])
    logs = c.get_user_logs_for_cache("GC1")
    assert [l["author"] for l in logs] == ["Me"] and logins == ["Me"]


def test_still_anonymous_after_relogin_returns_nothing_instead_of_foreign_logs(home):
    c, logins = make(home, [[entry(1, "Alice")], [entry(2, "Bob")]])
    assert c.get_user_logs_for_cache("GC1") == [] and logins == ["Me"]


def test_user_without_logs_on_the_cache_gets_an_empty_list_without_relogin(home):
    c, logins = make(home, [[]])
    assert c.get_user_logs_for_cache("GC1") == [] and not logins
