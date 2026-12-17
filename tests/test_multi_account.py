"""Running one operation for several accounts, one after another."""
from types import SimpleNamespace

from operations.multi_account import merge_results, run_on_accounts


def acc(name):
    return SimpleNamespace(username=name, password="pw")


class Safety:
    is_cancelled = False


def run(extras, open_client, run_one, safety=None):
    logs = []
    res = run_on_accounts("PRIMARY_CLIENT", "main", extras, safety or Safety(), run_one, lambda m, l: logs.append((m, l)),
                          item_count=4, open_client=open_client)
    return res, logs


def test_primary_first_then_each_extra_with_its_own_client():
    calls = []

    def run_one(client, name, primary, handle=None):
        calls.append((client, name, primary))
        return {"total": 4, "success": 3, "failed": 1, "skipped": 0, "elapsed_seconds": 2.0, "failed_items": [{"code": "GC1"}]}
    res, logs = run([acc("b"), acc("c")], lambda a: (f"client-{a.username}", "ok"), run_one)
    assert calls == [("PRIMARY_CLIENT", "main", True), ("client-b", "b", False), ("client-c", "c", False)]
    assert (res["total"], res["success"], res["failed"]) == (12, 9, 3) and res["elapsed_seconds"] == 6.0
    assert [a["username"] for a in res["accounts"]] == ["main", "b", "c"]
    assert {i["account"] for i in res["failed_items"]} == {"main", "b", "c"}
    assert any("Account b" in m for m, _ in logs)


def test_failed_login_is_reported_and_the_next_account_still_runs():
    seen = []

    def opener(a):
        return (None, "bad password") if a.username == "b" else (f"client-{a.username}", "ok")

    def run_one(client, name, primary, handle=None):
        seen.append(name)
        return {"total": 4, "success": 4, "failed": 0}
    res, logs = run([acc("b"), acc("c")], opener, run_one)
    assert seen == ["main", "c"]
    b = next(a for a in res["accounts"] if a["username"] == "b")
    assert b["failed"] == 4 and "bad password" in b["error"]
    assert res["failed"] == 4 and any(l == "error" and "'b'" in m for m, l in logs)


def test_stop_ends_the_whole_sequence():
    seen = []

    def run_one(client, name, primary, handle=None):
        seen.append(name)
        return {"total": 4, "success": 1, "failed": 0, "cancelled": True}
    res, _ = run([acc("b")], lambda a: ("x", "ok"), run_one)
    assert seen == ["main"] and res["cancelled"]


def test_one_account_is_a_plain_run():
    res, logs = run([], lambda a: ("x", "ok"), lambda c, n, p, h=None: {"total": 2, "success": 2, "failed": 0})
    assert res["success"] == 2 and not logs            # no per-account chatter when there is only one account


def test_account_without_password_cannot_be_opened():
    from operations.multi_account import open_account_client
    client, msg = open_account_client(SimpleNamespace(username="x", password=""))
    assert client is None and "password" in msg


def test_merge_ignores_missing_numbers():
    assert merge_results([("a", {}), ("b", {"success": 2})])["success"] == 2
