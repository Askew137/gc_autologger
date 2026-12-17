"""
Run one operation (coordinate upload, ignore / un-ignore) for several Geocaching accounts, one after another.

Why one after another and not in parallel: all runs share one pause / stop button, one progress bar and one console,
the pacing delays between requests exist on purpose (parallel sessions of several accounts from one IP look much more
like automation), and a failed login of one account then simply does not affect the others.

The account that is active in the app uses the app's own client (saved session, resumable checkpoint). Every other
account gets a throw-away in-memory client (`persist_cookies=False`), so it can never overwrite the saved cookies of the
active account; it logs in with the stored password.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple


def open_account_client(account, rate_limit_handler: Optional[Callable] = None) -> Tuple[Optional[Any], str]:
    """A separate logged-in client for `account` (in-memory session). Returns (client or None, message)."""
    from core.client import GeocachingClient
    if not account.password:
        return None, "no password is stored for this account"
    client = GeocachingClient(persist_cookies=False)
    client.rate_limit_handler = rate_limit_handler
    ok, msg = client.switch_account(account.username, account.password)
    return (client if ok else None), msg


def merge_results(per_account: List[Tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
    """One result dict in the shape the GUI's completion dialog expects (sums), plus the per-account breakdown."""
    merged: Dict[str, Any] = {"total": 0, "success": 0, "failed": 0, "skipped": 0, "elapsed_seconds": 0.0,
                              "cancelled": False, "failed_items": [], "accounts": []}
    for name, res in per_account:
        for key in ("total", "success", "failed", "skipped"):
            merged[key] += int(res.get(key, 0) or 0)
        merged["elapsed_seconds"] += float(res.get("elapsed_seconds", 0.0) or 0.0)
        merged["cancelled"] = merged["cancelled"] or bool(res.get("cancelled"))
        for item in res.get("failed_items", []) or []:
            merged["failed_items"].append(dict(item, account=name) if isinstance(item, dict) else item)
        merged["accounts"].append({"username": name, "success": int(res.get("success", 0) or 0),
                                   "failed": int(res.get("failed", 0) or 0), "skipped": int(res.get("skipped", 0) or 0),
                                   "error": res.get("error", "")})
    return merged


def run_on_accounts(
    primary_client: Any,
    primary_name: str,
    extra_accounts: List[Any],
    safety: Any,
    run_one: Callable[[Any, str, bool], Dict[str, Any]],
    log: Callable[[str, str], None],
    item_count: int = 0,
    open_client: Optional[Callable[[Any], Tuple[Optional[Any], str]]] = None,
) -> Dict[str, Any]:
    """
    run_one(client, username, is_primary) -> result dict of a single run. The primary account goes first, then every
    extra account in the given order. Stop / cancel ends the whole sequence; an account that cannot log in is
    reported (all its items count as failed) and the sequence goes on with the next one.
    """
    open_client = open_client or (lambda acc: open_account_client(acc, getattr(primary_client, "rate_limit_handler", None)))
    results: List[Tuple[str, Dict[str, Any]]] = []
    many = bool(extra_accounts)
    if many:
        log(f"--- Account {primary_name} (1 of {len(extra_accounts) + 1}) ---", "info")
    results.append((primary_name, run_one(primary_client, primary_name, True)))

    for n, acc in enumerate(extra_accounts, start=2):
        if safety.is_cancelled or results[-1][1].get("cancelled"):
            break
        log(f"--- Account {acc.username} ({n} of {len(extra_accounts) + 1}) ---", "info")
        client, msg = open_client(acc)
        if client is None:
            log(f"Could not log in as '{acc.username}': {msg}. Skipping this account.", "error")
            results.append((acc.username, {"total": item_count, "success": 0, "failed": item_count, "skipped": 0,
                                           "error": f"login failed: {msg}"}))
            continue
        results.append((acc.username, run_one(client, acc.username, False)))

    merged = merge_results(results)
    if many:
        for a in merged["accounts"]:
            extra = f" ({a['error']})" if a["error"] else ""
            log(f"Account {a['username']}: {a['success']} OK, {a['failed']} failed, {a['skipped']} skipped{extra}.",
                "success" if not a["failed"] else "warning")
    return merged
