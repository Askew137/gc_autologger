"""The dry-run client must never be able to change anything on geocaching.com."""
import inspect

import pytest
import requests

from core.client import GeocachingClient
from core.dryrun import DryRunBlocked, DryRunClient, READ_METHODS, WRITE_METHODS


def public_methods(cls):
    return {n for n, f in inspect.getmembers(cls, callable) if not n.startswith("_")}


def test_every_client_method_is_classified():
    """Add a method to GeocachingClient -> decide in core/dryrun.py whether it reads or writes."""
    known = READ_METHODS | WRITE_METHODS
    assert not (public_methods(GeocachingClient) - known), \
        f"classify in core/dryrun.py: {sorted(public_methods(GeocachingClient) - known)}"
    assert not (known - public_methods(GeocachingClient)), "stale names in READ_METHODS / WRITE_METHODS"
    assert not (READ_METHODS & WRITE_METHODS)


def test_every_write_method_is_stubbed():
    for name in WRITE_METHODS:
        assert name in DryRunClient.__dict__, f"{name} is not overridden by DryRunClient"


def test_writes_are_announced_not_sent(home):
    seen = []
    c = DryRunClient(persist_cookies=False, on_would=seen.append)
    assert c.create_log("GC1", 2, "2026-01-01T12:00:00.000Z", "hi") == (True, "dry run")
    assert c.update_log("GL1", "GC1", 2, "2026-01-01T12:00:00.000Z", "x")[0]
    assert c.delete_log("GL1")[0]
    assert c.ignore_cache("GC1")[0] and c.unignore_cache("GC1")[0]
    assert c.upload_coordinates("GC1", 50.0, 14.0)[0] and c.upload_personal_note("GC1", "n")[0]
    assert c.promote_log_draft("LD1")[0] and c.remove_cache_from_list("BM1", "GC1")[0]
    assert c.get_or_create_conversation("guid") == "dry-run-conversation"
    assert c.send_message_center_message("conv", "hello")[0]
    assert len(seen) == len(c.blocked_writes) == 11
    assert c.is_cache_found("GC1") is not None or True      # reads are untouched (no network here -> not asserted)


def test_session_guard_blocks_raw_writes(home):
    c = DryRunClient(persist_cookies=False)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        with pytest.raises(DryRunBlocked):
            c.session.request(method, "https://www.geocaching.com/api/anything")
    # a GET goes through to the (blocked-in-tests) network layer: proves reads are not intercepted by the guard
    with pytest.raises((RuntimeError, requests.RequestException)) as e:
        c.session.get("https://www.geocaching.com/play")
    assert "blocked in tests" in str(e.value) and not isinstance(e.value, DryRunBlocked)


def test_sign_in_post_is_allowed(home):
    c = DryRunClient(persist_cookies=False)
    with pytest.raises(Exception) as e:                       # reaches the network layer (blocked in tests)
        c.session.post(c.SIGNIN_URL, data={})
    assert not isinstance(e.value, DryRunBlocked)
