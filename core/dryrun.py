"""
Dry-run client: behaves like GeocachingClient for everything that only READS from geocaching.com (cache details,
logs, drafts, lists, ...) but never changes anything there.

Every method that writes (creates / edits / deletes a log, uploads coordinates or a note, ignores a cache, publishes a
draft, sends a Message Center message, ...) is replaced by a stub that reports what it would have done and returns
success, so the operations run through their whole flow. As a second safety net the HTTP session itself refuses every
request that is not a read (anything except GET / HEAD / OPTIONS, apart from the sign-in form), so a write added to the
client later can never slip through unnoticed.

READ_METHODS / WRITE_METHODS must classify every public method of GeocachingClient; tests/test_dryrun.py fails when a
new public method is added without deciding which kind it is.
"""

from __future__ import annotations

from typing import Callable, Optional, Tuple

from core.client import GeocachingClient


class DryRunBlocked(RuntimeError):
    """A write request was attempted on a dry-run client."""


# Public methods that only read (or manage the local session / in-memory state)
READ_METHODS = frozenset({
    "save_cookies", "load_cookies", "clear_cookies", "clear_session", "clear_cache_details",
    "switch_account", "is_logged_in", "login", "ensure_valid_session",
    "get_verification_token", "get_oauth_bearer_token", "get_csrf_token",
    "has_modified_coordinates", "has_personal_note", "get_cache_user_status",
    "get_user_logs_for_cache", "get_cache_details", "is_cache_found",
    "is_virtual_cache", "is_earth_cache", "is_event_cache", "is_webcam_cache", "is_cache_filtered",
    "get_user_logs_for_date", "get_ignored_cache_codes",
    "extract_list_reference_code", "get_user_lists", "get_list_geocaches", "get_ignore_list_ref",
    "find_list_by_name", "get_log_drafts", "get_log_draft_detail", "get_draft_images", "download_image", "get_cache_page_data", "get_message_center_token",
})

# Public methods that change something on geocaching.com -> stubbed
WRITE_METHODS = frozenset({
    "upload_coordinates", "upload_personal_note",
    "create_log", "update_log", "delete_log",
    "ignore_cache", "unignore_cache", "remove_cache_from_list", "add_cache_to_list", "create_list",
    "promote_log_draft", "delete_log_draft", "add_log_image",
    "get_or_create_conversation", "send_message_center_message",
})

_READ_HTTP = frozenset({"GET", "HEAD", "OPTIONS"})


class DryRunClient(GeocachingClient):
    """GeocachingClient whose writes are only announced. `on_would` receives one line per blocked write."""

    dry_run = True          # operations do not verify results against the server (nothing was changed)

    def __init__(self, *args, on_would: Optional[Callable[[str], None]] = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.on_would = on_would or (lambda msg: None)
        self.blocked_writes: list = []
        self._install_session_guard()

    # ------------------------------------------------------------------ the safety net
    def _install_session_guard(self) -> None:
        real_request = self.session.request
        signin = self.SIGNIN_URL

        def guarded(method, url, *args, **kwargs):
            m = str(method).upper()
            if m not in _READ_HTTP and not str(url).startswith(signin):
                self._note(f"{m} {url}")
                raise DryRunBlocked(f"dry run: {m} {url} blocked")
            return real_request(method, url, *args, **kwargs)

        self.session.request = guarded

    def _note(self, what: str) -> None:
        self.blocked_writes.append(what)
        try:
            self.on_would(what)
        except Exception:
            pass

    # ------------------------------------------------------------------ stubs for every write
    def upload_coordinates(self, gc_code: str, lat: float, lon: float) -> Tuple[bool, str]:
        self._note(f"set corrected coordinates of {gc_code} to {lat:.6f}, {lon:.6f}")
        return True, "dry run"

    def upload_personal_note(self, gc_code: str, note: str) -> Tuple[bool, str]:
        self._note(f"set personal note of {gc_code} ({len(note)} chars)")
        return True, "dry run"

    def create_log(self, gc_code, log_type_id, date_iso, text, use_favorite_point=False) -> Tuple[bool, str]:
        self._note(f"create log on {gc_code}: type {log_type_id}, {str(date_iso)[:10]}, {len(text or '')} chars")
        self.last_log_code = "GLDRYRUN"
        if log_type_id == 2:
            self._remember_found(gc_code, date_iso)      # same in-memory bookkeeping as the real call
        return True, "dry run"

    def update_log(self, log_code, gc_code, log_type_id, date_iso, text) -> Tuple[bool, str]:
        self._note(f"edit log {log_code} on {gc_code}: type {log_type_id}, {str(date_iso)[:10]}, {len(text or '')} chars")
        return True, "dry run"

    def delete_log(self, log_code, reason_text: str = "Deleted via GC Autologger") -> Tuple[bool, str]:
        self._note(f"delete log {log_code}")
        return True, "dry run"

    def ignore_cache(self, gc_code: str) -> Tuple[bool, str]:
        self._note(f"add {gc_code} to the ignore list")
        return True, "dry run"

    def unignore_cache(self, gc_code: str) -> Tuple[bool, str]:
        self._note(f"remove {gc_code} from the ignore list")
        return True, "dry run"

    def create_list(self, name: str):
        self._note(f"create bookmark list {name!r}")
        return True, "dry run", "BMDRYRUN"

    def add_cache_to_list(self, list_ref: str, gc_code: str) -> Tuple[bool, str]:
        self._note(f"add {gc_code} to list {list_ref}")
        return True, "dry run"

    def remove_cache_from_list(self, list_ref: str, gc_code: str) -> Tuple[bool, str]:
        self._note(f"remove {gc_code} from list {list_ref}")
        return True, "dry run"

    def promote_log_draft(self, reference_code: str) -> Tuple[bool, str]:
        self._note(f"publish draft {reference_code}")
        return True, "dry run"

    def delete_log_draft(self, reference_code: str) -> Tuple[bool, str]:
        self._note(f"delete draft {reference_code}")
        return True, "dry run"

    def add_log_image(self, log_code, data, filename="photo.jpg", content_type="image/jpeg", name="", description="") -> Tuple[bool, str]:
        self._note(f"attach a photo ({len(data)} bytes) to log {log_code}")
        return True, "dry run"

    def get_or_create_conversation(self, recipient_guid: str) -> Optional[str]:
        self._note(f"open a Message Center conversation with {recipient_guid}")
        return "dry-run-conversation"

    def send_message_center_message(self, conversation_id: str, message_text: str) -> Tuple[bool, str]:
        self._note(f"send Message Center message ({len(message_text)} chars): {message_text[:120]!r}")
        return True, "dry run"
