"""
Orchestrates bulk logging and ignore operations for Geocaching.com.
Supports Found, DNF, Note, Needs Maintenance, Needs Archive, and Ignore.
Uses direct tRPC batch communication with safety pacing and live progress reporting.
"""

import time
import re
from datetime import datetime
from typing import List, Callable, Optional, Dict, Any, Set, Tuple
from core.client import GeocachingClient
from core.safety import SafetyManager
from core.config import AnswerTemplate, AiConfig


def extract_answers_from_note(note: str) -> str:
    """
    Extract answers from a cache personal note.
    If the note contains 'Poznámka:' or 'Poznámky:', extracts the text following it.
    Otherwise returns the entire note text.
    """
    if not note:
        return ""
    clean = note.strip()
    m = re.search(r'(?:^|\n)\s*Pozn[aá]mk[ya]?\s*:\s*(.*)$', clean, re.IGNORECASE | re.DOTALL)
    if m:
        return m.group(1).strip()
    return clean


def format_answer_message(
    template_text: str,
    answers: str,
    username: str = "",
    gccode: str = "",
    cache_name: str = "",
    intro: str = ""
) -> str:
    """
    Substitute answers into template placeholder [...] (or {answers}),
    and replace {username}, {gccode}, {cachename}. `intro` (the template's opening line, same placeholders, by
    default "Regarding GCxxxx: Name – ") is put in front of the message.
    """
    msg = template_text or "[...]"
    clean_ans = answers.strip() if answers else ""
    if "[...]" in msg:
        msg = msg.replace("[...]", clean_ans)
    elif "{answers}" in msg:
        msg = msg.replace("{answers}", clean_ans)
    else:
        msg = f"{msg.strip()}\n\n{clean_ans}" if clean_ans else msg.strip()

    if "{username}" in msg:
        msg = msg.replace("{username}", username)
    if "{gccode}" in msg:
        msg = msg.replace("{gccode}", gccode)
    if "{cachename}" in msg:
        msg = msg.replace("{cachename}", cache_name)
    msg = msg.strip()
    if intro:
        msg = intro.replace("{gccode}", gccode).replace("{cachename}", cache_name).replace("{username}", username) + msg
    return msg


def _make_logger(on_log: Optional[Callable[[str, str], None]]) -> Callable[[str, str], None]:
    """Return a log(msg, level) function that calls on_log, or prints when there is no callback."""
    def log(msg: str, level: str = "info") -> None:
        if on_log:
            on_log(msg, level)
        else:
            print(f"[{level.upper()}] {msg}")
    return log


LOG_TYPE_MAP = {
    "FOUND": 2,
    "DNF": 3,
    "NOTE": 4,
    "NEEDS_OWNER_ATTENTION": 45,
    "NEEDS_REVIEWER_ATTENTION": 7
}

LOG_TYPE_NAMES = {
    "FOUND": "Found it",
    "DNF": "Didn't find it",
    "NOTE": "Write note",
    "NEEDS_OWNER_ATTENTION": "Needs maintenance",
    "NEEDS_REVIEWER_ATTENTION": "Needs archive"
}


class CacheLogger:
    """Manages bulk logging and ignore operations."""

    def __init__(self, client: GeocachingClient, safety: SafetyManager):
        self.client = client
        self.safety = safety
        self.answers_total: Optional[int] = None     # caches that need answers in this run (known once they were sorted)
        self.answers_asked = 0                       # answer requests handed to the user so far

    def _record_item_eta(self, processed_times: List[float], item_start: float, remaining_items: int) -> float:
        """Store how long the item took and estimate the remaining time (rolling average of 10 + pacing delay)."""
        processed_times.append(time.time() - item_start)
        recent = processed_times[-10:]
        avg_time = sum(recent) / len(recent)
        return remaining_items * (avg_time + (self.safety.min_delay + self.safety.max_delay) / 2)

    # ------------------------------------------------------------------ answers to cache owners
    def _answer_cache_type(self, gc_code: str, draft: Optional[Dict[str, Any]] = None) -> str:
        """"EarthCache" / "Virtual Cache" for caches whose owner expects answers, "" for every other type."""
        draft = draft or {}
        type_id = draft.get("geocacheTypeId")
        type_name = str(draft.get("geocacheTypeName", "")).lower()
        if (type_id == 137) or ("earth" in type_name) or self.client.is_earth_cache(gc_code):
            return "EarthCache"
        if (type_id in [4, 11, 12]) or ("virtual" in type_name) or self.client.is_virtual_cache(gc_code):
            return "Virtual Cache"
        return ""

    def _answers_first(self, items: List[Any], code_of: Callable[[Any], str],
                       log: Callable[[str, str], None], draft_of: Optional[Callable[[Any], Dict[str, Any]]] = None) -> List[Any]:
        """Stable reorder: EarthCaches / Virtual Caches (they need answers, so they take the longest) go first."""
        log("Checking cache types: caches that need answers go first...", "info")
        flags = [bool(self._answer_cache_type(code_of(i), draft_of(i) if draft_of else None)) for i in items]
        first = [i for i, f in zip(items, flags) if f]
        self.answers_total = len(first)
        if first and len(first) < len(items):
            log(f"{len(first)} cache(s) that need answers (EarthCache / Virtual Cache) are processed first.", "info")
        return first + [i for i, f in zip(items, flags) if not f]

    def _answer_owner(
        self,
        gc_code: str,
        prefix: str,
        log: Callable[[str, str], None],
        on_ask_answer: Callable[[Dict[str, Any]], Tuple[str, str, str]],
        answer_templates: Optional[List[AnswerTemplate]],
        selected_template_name: str,
        default_answer_source: str,
        draft: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, str]:
        """
        For an EarthCache / Virtual Cache: let the user review the answers and send them to the owner through the
        Geocaching Message Center.
        Returns (action, error). action: "NA" (not an EarthCache / Virtual Cache), "SENT", "SKIPPED" (user chose
        to skip the answer) or "STOP" (user cancelled). `error` is set when the answers could not be delivered;
        callers must then NOT publish the log, so such a log never goes live without its answers.
        """
        draft = draft or {}
        cache_type_name = self._answer_cache_type(gc_code, draft)
        if not cache_type_name:
            return "NA", ""

        log(f"{prefix} Found {cache_type_name} requiring answers. Loading details...", "info")
        page_data = self.client.get_cache_page_data(gc_code)

        personal_note = (page_data.get("personal_note") or "").strip()
        draft_log_text = (draft.get("note") or "").strip()

        # Answers source: prefer the cache personal note on the web
        if personal_note:
            note_content = personal_note
            extracted_ans = extract_answers_from_note(personal_note)
        elif draft_log_text and re.search(r'(?:^|\n)\s*Pozn[aá]mk[ya]?\s*:', draft_log_text, re.IGNORECASE):
            # Only fall back to the draft text if it explicitly contains the 'Poznámka:' marker
            note_content = draft_log_text
            extracted_ans = extract_answers_from_note(draft_log_text)
        else:
            # Plain log text (e.g. "Thanks for the cache!") is never treated as answers to the owner
            note_content = personal_note
            extracted_ans = ""

        owner_guid = page_data.get("owner_guid", "")
        owner_name = page_data.get("owner_name", "")
        cache_name = page_data.get("cache_name") or draft.get("geocacheName", gc_code)

        self.answers_asked += 1
        action, final_answers, chosen_tmpl_name = on_ask_answer({
            "draft": draft,
            "gccode": gc_code,
            "name": cache_name,
            "cache_type": cache_type_name,
            "owner_guid": owner_guid,
            "owner_name": owner_name,
            "note": note_content,
            "extracted_answers": extracted_ans,
            "listing": page_data.get("listing_text", ""),
            "default_template_name": selected_template_name,
            "default_source": default_answer_source,
            "answer_number": self.answers_asked,          # 1-based position of this request in the run
            "answers_total": self.answers_total,          # caches needing answers (upper bound: filtered ones count); None = unknown
        })

        if action == "STOP" or self.safety.is_cancelled:
            return "STOP", ""
        if action != "SEND":
            log(f"{prefix} ⏭️ Skipped sending answers to owner as requested.", "info")
            return "SKIPPED", ""

        tmpl_text = ""
        tmpl_intro = ""
        if answer_templates:
            for tmpl in answer_templates:
                if tmpl.name == chosen_tmpl_name:
                    tmpl_text = tmpl.text
                    tmpl_intro = tmpl.intro
                    break
            if not tmpl_text:
                tmpl_text = answer_templates[0].text
                tmpl_intro = answer_templates[0].intro
        full_message = format_answer_message(
            template_text=tmpl_text or "[...]",
            answers=final_answers,
            username=self.client.logged_in_username or "",
            gccode=gc_code,
            cache_name=cache_name,
            intro=tmpl_intro
        )

        if not owner_guid:
            error = "could not determine owner GUID"
        else:
            log(f"{prefix} ✉️ Sending answers to owner {owner_name or owner_guid}...", "info")
            error = ""
            conv_id = self.client.get_or_create_conversation(owner_guid)
            if not conv_id:
                error = f"could not establish conversation with owner {owner_name or owner_guid}"
            else:
                msg_ok, msg_res = self.client.send_message_center_message(conv_id, full_message)
                if msg_ok:
                    log(f"{prefix} ✉️ Answers successfully sent to owner {owner_name}!", "success")
                else:
                    error = f"failed to send message to owner: {msg_res}"
        if error:
            log(f"{prefix} ⚠️ Answers NOT sent ({error}).", "warning")
        return "SENT", error

    def run_log(
        self,
        gc_codes: List[str],
        log_type_key: str,
        date_str: str,
        log_text: str = "",
        skip_already_found: bool = True,
        filters: Optional[Any] = None,
        code_dates: Optional[Dict[str, str]] = None,
        answer_mode: str = "off",
        answer_templates: Optional[List[AnswerTemplate]] = None,
        selected_template_name: str = "",
        default_answer_source: str = "note",
        on_ask_answer: Optional[Callable[[Dict[str, Any]], Tuple[str, str, str]]] = None,
        checkpoint: Optional[Any] = None,
        on_progress: Optional[Callable[[int, int, float, Optional[float], str], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Log multiple caches in bulk.
        :param gc_codes: List of GC codes (e.g. ['GC12345', 'GC67890'])
        :param log_type_key: 'FOUND', 'DNF', 'NOTE', 'NEEDS_OWNER_ATTENTION', 'NEEDS_REVIEWER_ATTENTION'
        :param date_str: Date string 'YYYY-MM-DD'
        :param log_text: Text content of the log
        :param code_dates: Optional {GC code: 'YYYY-MM-DD'}; a code listed there is logged with that date instead of date_str
        :param answer_mode: "off", "log" (answers to EarthCache / Virtual owners are sent first, then the log is made)
                            or "only" (answers are sent, nothing is logged). Needs on_ask_answer.
        :param skip_already_found: If True and log_type is 'Found it', checks Groundspeak for duplicates
        :param checkpoint: Optional RunHandle (core.checkpoint): caches finished in an earlier part of the run are skipped
        """
        self.safety.reset()
        clean_codes = [c.strip().upper() for c in gc_codes if c.strip()]
        total = len(clean_codes)
        logged_count = 0
        skipped_filter_count = 0
        failed_count = 0
        failed_items: List[Dict[str, str]] = []

        answering = answer_mode in ("log", "only") and on_ask_answer is not None
        answers_only = answering and answer_mode == "only"
        answers_sent = 0
        if answers_only:
            skip_already_found = False      # already found caches may still need their answers sent

        log_type_id = LOG_TYPE_MAP.get(log_type_key, 2)
        display_type = LOG_TYPE_NAMES.get(log_type_key, log_type_key)

        log = _make_logger(on_log)

        # Resume: caches already finished in an earlier part of this run
        completed_codes: Set[str] = set(checkpoint.done()) if checkpoint else set()
        if completed_codes:
            log(f"Resuming run from checkpoint: {len(completed_codes)}/{total} already finished.", "info")

        # Format date as ISO string (e.g. "2026-10-06T12:00:00.000Z")
        code_dates = {k.strip().upper(): v for k, v in (code_dates or {}).items()}
        iso_date = f"{date_str}T12:00:00.000Z"
        date_info = "the dates from the code list" if code_dates else f"date {date_str}"

        log(f"Starting bulk logging: {total} caches as '{display_type}' for {date_info}...", "info")

        if not self.client.ensure_valid_session():
            log("Session is invalid. Please log in first.", "error")
            return {"total": total, "success": 0, "failed": total, "failed_items": []}

        # Clear cached details to ensure fresh found status from Geocaching.com
        if hasattr(self.client, "clear_cache_details"):
            self.client.clear_cache_details()

        if answering:
            clean_codes = self._answers_first(clean_codes, lambda c: c, log)

        start_time = time.time()

        # Pre-filter already found caches when logging as "Found it"
        already_found_items: List[Tuple[str, Optional[str]]] = []
        to_process_codes: List[str] = []

        if log_type_id == 2 and skip_already_found:
            for clean_code in clean_codes:
                if clean_code in completed_codes:
                    already_found_items.append((clean_code, None))
                    continue
                is_found, found_date = self.client.is_cache_found(clean_code)
                if is_found:
                    already_found_items.append((clean_code, found_date))
                    if checkpoint:
                        date_info = f" on {found_date}" if found_date else ""
                        checkpoint.record(clean_code, True, f"Already found{date_info}")
                        checkpoint.log(f"{clean_code} - Already found{date_info}")
                else:
                    to_process_codes.append(clean_code)
        else:
            to_process_codes = list(clean_codes)

        already_found_count = len(already_found_items)

        # Case 1: All caches are already found
        if already_found_count > 0 and len(to_process_codes) == 0:
            log(f"⏭️ All {total} cache(s) already found (skipped duplicates). Nothing to log.", "info")
            if on_progress:
                on_progress(total, total, 100.0, 0.0, "")
            total_elapsed = time.time() - start_time
            log(f"Logging complete! Logged: 0 | Skipped: {total} (already found) | Failed: 0 in {total_elapsed:.1f}s", "info")
            return {
                "total": total,
                "success": total,
                "logged": 0,
                "skipped": total,
                "failed": 0,
                "failed_items": [],
                "elapsed_seconds": total_elapsed
            }

        # Case 2: Some caches are already found
        if already_found_count > 0:
            codes_preview = ", ".join([c[0] for c in already_found_items[:8]])
            if already_found_count > 8:
                codes_preview += f" ... (+{already_found_count - 8} more)"
            log(f"⏭️ {already_found_count} cache(s) already found (filtered out: {codes_preview}).", "info")

        processed_times: List[float] = []

        for idx_rel, clean_code in enumerate(to_process_codes, 1):
            if self.safety.is_cancelled:
                log(f"Logging cancelled by user at item {idx_rel}/{len(to_process_codes)}.", "warning")
                break

            item_start = time.time()
            idx = already_found_count + idx_rel
            prefix = f"[{idx}/{total}] {clean_code}"

            # Check if already processed in earlier run (for non-duplicate runs)
            if clean_code in completed_codes:
                log(f"{prefix} ⏭️ Already processed in earlier run (checkpoint skip)", "info")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, clean_code)
                continue

            # Check cache type filtering
            if filters is not None and filters.has_any_enabled and self.client.is_cache_filtered(clean_code, filters):
                skipped_filter_count += 1
                log(f"{prefix} ⏭️ Skipped: Cache type filtered out", "info")
                if checkpoint:
                    checkpoint.record(clean_code, True, "Filtered out")
                    checkpoint.log(f"{clean_code} - Skipped: Cache type filtered out")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, clean_code)
                continue

            # Answers for the owner of an EarthCache / Virtual Cache (before the log, so it never goes live without them)
            answered_only = False
            answer_error = ""
            action = "NA"
            if answering:
                action, answer_error = self._answer_owner(
                    clean_code, prefix, log, on_ask_answer, answer_templates, selected_template_name,
                    default_answer_source)
                if action == "STOP":
                    log(f"{prefix} Cancelled by user during answer review.", "warning")
                    break
                if action == "NA" and answers_only:
                    skipped_filter_count += 1
                    log(f"{prefix} ⏭️ Skipped: not an EarthCache / Virtual Cache (nothing to answer)", "info")
                    if checkpoint:
                        checkpoint.record(clean_code, True, "No answer needed")
                    percent = (idx / total) * 100
                    if on_progress:
                        on_progress(idx, total, percent, None, clean_code)
                    continue
                answered_only = answers_only

            cache_iso = f"{code_dates[clean_code]}T12:00:00.000Z" if clean_code in code_dates else iso_date
            if answer_error:
                success, message = False, f"Log not created, answer to owner not sent: {answer_error}"
            elif answered_only:
                success, message = True, "answers sent"
            else:
                success, message = self.client.create_log(clean_code, log_type_id, cache_iso, log_text)

            if success and answered_only:
                answers_sent += 1 if action == "SENT" else 0
                log(f"{prefix} ✅ Answers handled (log not created, as requested)", "success")
                if checkpoint:
                    checkpoint.record(clean_code, True)
                    checkpoint.log(f"{clean_code} - Answers sent")
            elif success:
                logged_count += 1
                log(f"{prefix} ✅ Logged as {display_type}", "success")
                if checkpoint:
                    checkpoint.record(clean_code, True)
                    checkpoint.log(f"{clean_code} - Logged as {display_type}")
            else:
                failed_count += 1
                failed_items.append({"gccode": clean_code, "reason": message})
                log(f"{prefix} ❌ Failed: {message}", "error")
                if checkpoint:
                    checkpoint.record(clean_code, False, message)
                    checkpoint.log(f"{clean_code} - Failed: {message}")

            eta = self._record_item_eta(processed_times, item_start, len(to_process_codes) - idx_rel)

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, eta, clean_code)

            if idx_rel < len(to_process_codes):
                if not self.safety.wait_before_next(idx, total, log_callback=lambda m: log(m, "info")):
                    log("Logging paused/interrupted.", "warning")
                    break

        total_elapsed = time.time() - start_time

        total_skipped = already_found_count + skipped_filter_count
        success_count = logged_count + total_skipped + answers_sent
        is_cancelled = self.safety.is_cancelled
        summary = {
            "total": total,
            "success": success_count,
            "logged": logged_count,
            "answers_sent": answers_sent,
            "skipped": total_skipped,
            "failed": failed_count,
            "failed_items": failed_items,
            "cancelled": is_cancelled,
            "elapsed_seconds": total_elapsed
        }

        if is_cancelled:
            log(f"Logging stopped by user! Logged: {logged_count} | Skipped: {total_skipped} | Failed: {failed_count} in {total_elapsed:.1f}s", "warning")
        else:
            log(f"Logging complete! Logged: {logged_count} | Skipped: {total_skipped} | Failed: {failed_count} in {total_elapsed:.1f}s", "info")
        return summary

    def run_edit_log(
        self,
        gc_codes: List[str],
        log_type_key: Optional[str] = None,
        date_str: Optional[str] = None,
        log_text: Optional[str] = None,
        keep_original_text: bool = False,
        keep_original_type: bool = False,
        keep_original_date: bool = False,
        filters: Optional[Any] = None,
        code_dates: Optional[Dict[str, str]] = None,
        answer_mode: str = "off",
        answer_templates: Optional[List[AnswerTemplate]] = None,
        selected_template_name: str = "",
        default_answer_source: str = "note",
        on_ask_answer: Optional[Callable[[Dict[str, Any]], Tuple[str, str, str]]] = None,
        on_progress: Optional[Callable[[int, int, float, Optional[float], str], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Edit existing logs in bulk for multiple caches.
        If keep_original_text is True (or log_text starts with '[Ponechat' or '[Keep'), retains each cache's existing text.
        """
        self.safety.reset()
        total = len(gc_codes)
        success_count = 0
        failed_count = 0
        failed_items: List[Dict[str, str]] = []
        skipped_filter_count = 0
        answering = answer_mode in ("log", "only") and on_ask_answer is not None
        answers_only = answering and answer_mode == "only"
        answers_sent = 0

        code_dates = {k.strip().upper(): v for k, v in (code_dates or {}).items()}
        log = _make_logger(on_log)

        log(f"Starting bulk edit for {total} cache log(s)...", "info")

        if not self.client.ensure_valid_session():
            log("Session is invalid. Please log in first.", "error")
            return {"total": total, "success": 0, "failed": total, "failed_items": []}

        if answering:
            gc_codes = self._answers_first(list(gc_codes), lambda c: c.strip().upper(), log)

        start_time = time.time()
        processed_times: List[float] = []

        for idx, gc_code in enumerate(gc_codes, 1):
            if self.safety.is_cancelled:
                log(f"Edit cancelled by user at item {idx}/{total}.", "warning")
                break

            item_start = time.time()
            clean_code = gc_code.strip().upper()
            prefix = f"[{idx}/{total}] {clean_code}"

            # Cache type filter (same icons as for logging): leave caches of skipped types untouched
            if filters is not None and filters.has_any_enabled and self.client.is_cache_filtered(clean_code, filters):
                skipped_filter_count += 1
                log(f"{prefix} ⏭️ Skipped: Cache type filtered out", "info")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, clean_code)
                continue

            # Answers for the owner of an EarthCache / Virtual Cache (before the edit)
            if answering:
                action, answer_error = self._answer_owner(
                    clean_code, prefix, log, on_ask_answer, answer_templates, selected_template_name,
                    default_answer_source)
                if action == "STOP":
                    log(f"{prefix} Cancelled by user during answer review.", "warning")
                    break
                if answer_error or (answers_only and action != "NA"):
                    if answer_error:
                        failed_count += 1
                        failed_items.append({"gccode": clean_code, "reason": f"Answer to owner not sent: {answer_error}"})
                        log(f"{prefix} ❌ Log not edited, answer to owner not sent.", "error")
                    else:
                        answers_sent += 1 if action == "SENT" else 0
                        success_count += 1
                        log(f"{prefix} ✅ Answers handled (log not edited, as requested)", "success")
                    eta = self._record_item_eta(processed_times, item_start, total - idx)
                    percent = (idx / total) * 100
                    if on_progress:
                        on_progress(idx, total, percent, eta, clean_code)
                    if idx < total and not self.safety.wait_before_next(idx, total, log_callback=lambda m: log(m, "info")):
                        break
                    continue
                if answers_only:      # not an EarthCache / Virtual Cache: nothing to answer, nothing to edit
                    skipped_filter_count += 1
                    log(f"{prefix} ⏭️ Skipped: not an EarthCache / Virtual Cache (nothing to answer)", "info")
                    percent = (idx / total) * 100
                    if on_progress:
                        on_progress(idx, total, percent, None, clean_code)
                    continue

            user_logs = self.client.get_user_logs_for_cache(clean_code)
            if not user_logs:
                failed_count += 1
                failed_items.append({"gccode": clean_code, "reason": "No existing log found on your account"})
                log(f"{prefix} ⏭️ No existing log found on your account to edit.", "warning")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, clean_code)
                continue

            target_log = user_logs[0]
            log_code = target_log["log_code"]

            # Determine text
            is_keep_text = (
                keep_original_text
                or not log_text
                or log_text.startswith("[Ponechat")
                or log_text.startswith("[Keep")
            )
            final_text = target_log["text"] if is_keep_text else log_text

            # Determine type
            if keep_original_type or not log_type_key or log_type_key == "KEEP_ORIGINAL":
                final_type_id = target_log["log_type_id"]
            else:
                final_type_id = LOG_TYPE_MAP.get(log_type_key, target_log["log_type_id"])

            # Determine date
            if clean_code in code_dates:
                final_iso = f"{code_dates[clean_code]}T12:00:00.000Z"
            elif keep_original_date or not date_str:
                final_iso = target_log["iso_date"] or f"{datetime.now().strftime('%Y-%m-%d')}T12:00:00.000Z"
            else:
                final_iso = f"{date_str}T12:00:00.000Z"

            success, message = self.client.update_log(log_code, clean_code, final_type_id, final_iso, final_text)
            if success:
                success_count += 1
                log(f"{prefix} ✅ Updated log ({log_code})", "success")
            else:
                failed_count += 1
                failed_items.append({"gccode": clean_code, "reason": message})
                log(f"{prefix} ❌ Edit failed: {message}", "error")

            eta = self._record_item_eta(processed_times, item_start, total - idx)

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, eta, clean_code)

            if idx < total:
                if not self.safety.wait_before_next(idx, total, log_callback=lambda m: log(m, "info")):
                    break

        total_elapsed = time.time() - start_time
        summary = {
            "total": total,
            "success": success_count,
            "failed": failed_count,
            "failed_items": failed_items,
            "skipped": skipped_filter_count,
            "answers_sent": answers_sent,
            "cancelled": self.safety.is_cancelled,
            "elapsed_seconds": total_elapsed
        }
        if self.safety.is_cancelled:
            log(f"Bulk edit stopped by user! Success: {success_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "warning")
        else:
            log(f"Bulk edit complete! Success: {success_count} | Skipped: {skipped_filter_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "info")
        return summary

    def run_delete_log(
        self,
        gc_codes: List[str],
        filters: Optional[Any] = None,
        on_progress: Optional[Callable[[int, int, float, Optional[float], str], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Delete existing logs in bulk for multiple caches.
        """
        self.safety.reset()
        total = len(gc_codes)
        success_count = 0
        failed_count = 0
        failed_items: List[Dict[str, str]] = []
        skipped_filter_count = 0

        log = _make_logger(on_log)

        log(f"Starting bulk delete for {total} cache log(s)...", "info")

        if not self.client.ensure_valid_session():
            log("Session is invalid. Please log in first.", "error")
            return {"total": total, "success": 0, "failed": total, "failed_items": []}

        start_time = time.time()
        processed_times: List[float] = []

        for idx, gc_code in enumerate(gc_codes, 1):
            if self.safety.is_cancelled:
                log(f"Delete cancelled by user at item {idx}/{total}.", "warning")
                break

            item_start = time.time()
            clean_code = gc_code.strip().upper()
            prefix = f"[{idx}/{total}] {clean_code}"

            # Cache type filter (same icons as for logging): leave caches of skipped types untouched
            if filters is not None and filters.has_any_enabled and self.client.is_cache_filtered(clean_code, filters):
                skipped_filter_count += 1
                log(f"{prefix} ⏭️ Skipped: Cache type filtered out", "info")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, clean_code)
                continue

            user_logs = self.client.get_user_logs_for_cache(clean_code)
            if not user_logs:
                failed_count += 1
                failed_items.append({"gccode": clean_code, "reason": "No existing log found on your account"})
                log(f"{prefix} ⏭️ No existing log found on your account to delete.", "warning")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, clean_code)
                continue

            all_deleted = True
            for entry in user_logs:
                log_code = entry["log_code"]
                success, message = self.client.delete_log(log_code)
                if success:
                    log(f"{prefix} 🗑️ Deleted log ({log_code})", "success")
                else:
                    all_deleted = False
                    failed_items.append({"gccode": clean_code, "reason": message})
                    log(f"{prefix} ❌ Delete failed for {log_code}: {message}", "error")

            if all_deleted:
                success_count += 1
            else:
                failed_count += 1

            eta = self._record_item_eta(processed_times, item_start, total - idx)

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, eta, clean_code)

            if idx < total:
                if not self.safety.wait_before_next(idx, total, log_callback=lambda m: log(m, "info")):
                    break

        total_elapsed = time.time() - start_time
        summary = {
            "total": total,
            "success": success_count,
            "failed": failed_count,
            "failed_items": failed_items,
            "skipped": skipped_filter_count,
            "cancelled": self.safety.is_cancelled,
            "elapsed_seconds": total_elapsed
        }
        if self.safety.is_cancelled:
            log(f"Bulk delete stopped by user! Success: {success_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "warning")
        else:
            log(f"Bulk delete complete! Success: {success_count} | Skipped: {skipped_filter_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "info")
        return summary

    def run_ignore(
        self,
        gc_codes: List[str],
        on_progress: Optional[Callable[[int, int, float, Optional[float], str], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None,
        source_list_code: Optional[str] = None,
        remove_from_source_list: bool = False,
        checkpoint: Optional[Any] = None,
        copy_to_list_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """Add multiple caches to the Ignore list. With `copy_to_list_code` every cache is first added to that
        bookmark list (also without a source list) and, when the source list is emptied, only then removed from it (never
        removed when the copy failed). `checkpoint` (RunHandle): caches finished in an earlier part of the
        run are skipped, and what was confirmed on the server is recorded."""
        self.safety.reset()
        total = len(gc_codes)
        success_count = 0
        failed_count = 0
        failed_items: List[Dict[str, str]] = []

        log = _make_logger(on_log)

        log(f"Starting Ignore list addition for {total} caches...", "info")

        if not self.client.ensure_valid_session():
            log("Session is invalid. Please log in first.", "error")
            return {"total": total, "success": 0, "failed": total, "failed_items": []}

        log("Fetching current Ignore list from your account...", "info")
        ignored_set = self.client.get_ignored_cache_codes()
        self._log_ignore_snapshot(ignored_set, "already on", log)
        changed: List[str] = []

        done_before: Set[str] = set(checkpoint.done()) if checkpoint else set()
        skipped_count = 0
        start_time = time.time()
        for idx, gc_code in enumerate(gc_codes, 1):
            if self.safety.is_cancelled:
                log(f"Cancelled by user at item {idx}/{total}.", "warning")
                break

            prefix = f"[{idx}/{total}] {gc_code}"
            clean_code = gc_code.strip().upper()

            if clean_code in done_before:
                skipped_count += 1
                log(f"{prefix} ⏩ Done in the earlier part of this run", "info")
                if on_progress:
                    on_progress(idx, total, (idx / total) * 100, None, gc_code)
                continue

            # Fast check: already on ignore list (0 network calls)
            if clean_code in ignored_set:
                success_count += 1
                log(f"{prefix} Already on Ignore list", "info")
                if checkpoint:
                    checkpoint.record(clean_code, True)
                self._after_ignored(prefix, clean_code, source_list_code if remove_from_source_list else None,
                                    copy_to_list_code, log)
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, gc_code)
                continue

            success, message = self.client.ignore_cache(clean_code)

            if success:
                success_count += 1
                ignored_set.add(clean_code)
                changed.append(clean_code)
                log(f"{prefix} {message}", "success")
                self._after_ignored(prefix, clean_code, source_list_code if remove_from_source_list else None,
                                    copy_to_list_code, log)
            else:
                failed_count += 1
                failed_items.append({"gccode": gc_code, "reason": message})
                log(f"{prefix} {message}", "warning")
                if checkpoint:
                    checkpoint.record(clean_code, False, message)

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, None, gc_code)

            if idx < total:
                if not self.safety.wait_before_next(idx, total):
                    break

        success_count, failed_count = self._verify_ignore_changes(
            changed, True, success_count, failed_count, failed_items, log)
        if checkpoint and not self.safety.is_cancelled:
            wrong = {i.get("gccode", "").strip().upper() for i in failed_items}
            for code in changed:
                if code not in wrong:
                    checkpoint.record(code, True)

        total_elapsed = time.time() - start_time
        return {
            "total": total,
            "success": success_count,
            "failed": failed_count,
            "skipped": skipped_count,
            "failed_items": failed_items,
            "cancelled": self.safety.is_cancelled,
            "elapsed_seconds": total_elapsed
        }

    def _after_ignored(self, prefix: str, code: str, source_list_code: Optional[str],
                       copy_to_list_code: Optional[str], log: Callable[[str, str], None]) -> None:
        """What follows an ignored cache: copy it to the chosen bookmark list (when asked), then - only if that worked -
        remove it from the source list (when asked)."""
        if copy_to_list_code:
            add_ok, add_msg = self.client.add_cache_to_list(copy_to_list_code, code)
            if not add_ok:
                keep = " it stays in the source list." if source_list_code else ""
                log(f"{prefix} Could not copy to list {copy_to_list_code} ({add_msg});{keep}", "warning")
                return
            log(f"{prefix} Copied to list {copy_to_list_code}", "info")
        if source_list_code:
            del_ok, del_msg = self.client.remove_cache_from_list(source_list_code, code)
            if del_ok:
                log(f"{prefix} Removed from source list {source_list_code}", "info")
            else:
                log(f"{prefix} Could not remove from source list: {del_msg}", "warning")

    def _log_ignore_snapshot(self, ignored_set: Set[str], phrase: str, log: Callable[[str, str], None]) -> None:
        """Say how many caches are on the Ignore list - and warn when the answer is only a part of it."""
        total = getattr(self.client, "ignored_list_total", None)
        complete = getattr(self.client, "ignored_list_complete", True)
        if complete:
            log(f"Found {len(ignored_set)} cache(s) {phrase} your Ignore list.", "info")
        else:
            of = f" of {total}" if total else ""
            log(f"Could read only {len(ignored_set)}{of} cache(s) of your Ignore list; "
                f"each cache is therefore checked individually.", "warning")

    def _verify_ignore_changes(self, changed: List[str], expect_ignored: bool, success_count: int, failed_count: int,
                               failed_items: List[Dict[str, str]], log: Callable[[str, str], None]) -> Tuple[int, int]:
        """After a run: read the Ignore list again and turn every "success" the server did not really apply into a
        failure (an expired login session makes the website answer 200 without changing anything)."""
        if not changed or getattr(self.client, "dry_run", False) or self.safety.is_cancelled:
            return success_count, failed_count
        try:
            now = self.client.get_ignored_cache_codes()
        except Exception:
            return success_count, failed_count
        if not getattr(self.client, "ignored_list_complete", True):
            log("Could not re-read the whole Ignore list to confirm the changes.", "warning")
            return success_count, failed_count
        wrong = [c for c in changed if (c in now) != expect_ignored]
        for code in wrong:
            success_count -= 1
            failed_count += 1
            reason = ("the server reported success but the cache is not on your Ignore list" if expect_ignored
                      else "the server reported success but the cache is still on your Ignore list")
            failed_items.append({"gccode": code, "reason": reason})
            log(f"{code}: {reason} - log in again and retry.", "error")
        if not wrong:
            log(f"Confirmed on the server: {len(changed)} change(s) applied to your Ignore list.", "info")
        return success_count, failed_count

    def run_unignore(
        self,
        gc_codes: List[str],
        on_progress: Optional[Callable[[int, int, float, Optional[float], str], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None,
        checkpoint: Optional[Any] = None
    ) -> Dict[str, Any]:
        """Remove multiple caches from the Ignore list (un-ignore). See run_ignore for `checkpoint`."""
        self.safety.reset()
        total = len(gc_codes)
        success_count = 0
        failed_count = 0
        failed_items: List[Dict[str, str]] = []

        log = _make_logger(on_log)

        log(f"Starting Ignore list removal (un-ignore) for {total} caches...", "info")

        if not self.client.ensure_valid_session():
            log("Session is invalid. Please log in first.", "error")
            return {"total": total, "success": 0, "failed": total, "failed_items": []}

        log("Fetching current Ignore list from your account...", "info")
        ignored_set = self.client.get_ignored_cache_codes()
        self._log_ignore_snapshot(ignored_set, "currently on", log)
        list_is_complete = getattr(self.client, "ignored_list_complete", True)
        changed: List[str] = []

        done_before: Set[str] = set(checkpoint.done()) if checkpoint else set()
        skipped_count = 0
        start_time = time.time()
        for idx, gc_code in enumerate(gc_codes, 1):
            if self.safety.is_cancelled:
                log(f"Cancelled by user at item {idx}/{total}.", "warning")
                break

            prefix = f"[{idx}/{total}] {gc_code}"
            clean_code = gc_code.strip().upper()

            if clean_code in done_before:
                skipped_count += 1
                log(f"{prefix} ⏩ Done in the earlier part of this run", "info")
                if on_progress:
                    on_progress(idx, total, (idx / total) * 100, None, gc_code)
                continue

            # Fast check: not in the (complete!) ignored_set -> already un-ignored (0 network calls). With a partial
            # snapshot the cache page decides (client.unignore_cache looks at the real state).
            if list_is_complete and clean_code not in ignored_set:
                success_count += 1
                log(f"{prefix} ⏩ Not on Ignore list (already un-ignored)", "info")
                if checkpoint:
                    checkpoint.record(clean_code, True)
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, gc_code)
                continue

            success, message = self.client.unignore_cache(clean_code)

            if success:
                success_count += 1
                ignored_set.discard(clean_code)
                changed.append(clean_code)
                log(f"{prefix} ✅ {message}", "success")
            else:
                failed_count += 1
                failed_items.append({"gccode": gc_code, "reason": message})
                log(f"{prefix} ⚠️ {message}", "warning")
                if checkpoint:
                    checkpoint.record(clean_code, False, message)

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, None, gc_code)

            if idx < total:
                if not self.safety.wait_before_next(idx, total):
                    break

        success_count, failed_count = self._verify_ignore_changes(
            changed, False, success_count, failed_count, failed_items, log)
        if checkpoint and not self.safety.is_cancelled:
            wrong = {i.get("gccode", "").strip().upper() for i in failed_items}
            for code in changed:
                if code not in wrong:
                    checkpoint.record(code, True)

        total_elapsed = time.time() - start_time
        return {
            "total": total,
            "success": success_count,
            "failed": failed_count,
            "skipped": skipped_count,
            "failed_items": failed_items,
            "cancelled": self.safety.is_cancelled,
            "elapsed_seconds": total_elapsed
        }

    def run_send_concepts(
        self,
        on_progress: Optional[Callable[[int, int, float, Optional[float], str], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None,
        send_answers: bool = False,
        answer_templates: Optional[List[AnswerTemplate]] = None,
        selected_template_name: str = "",
        ai_config: Optional[AiConfig] = None,
        default_answer_source: str = "note",
        on_ask_answer: Optional[Callable[[Dict[str, Any]], Tuple[str, str, str]]] = None,
        answer_mode: str = "off",
        filters: Optional[Any] = None,
        log_type_key: Optional[str] = None,
        date_str: Optional[str] = None,
        log_text: Optional[str] = None,
        keep_original_text: bool = True,
        keep_original_type: bool = True,
        keep_original_date: bool = True,
        source_client: Optional[GeocachingClient] = None,
        source_name: str = "",
        delete_source_drafts: bool = False,
    ) -> Dict[str, Any]:
        """
        Fetch all pending log drafts (concepts) from the user's account and promote them
        to published geocache logs one by one with anti-detection pacing.

        answer_mode: "off", "log" (EarthCache / Virtual Cache drafts pause for answer review, the answers are sent
        to the owner through the Message Center and then the draft is published) or "only" (answers are sent, drafts
        stay unpublished). `send_answers=True` is the old spelling of "log".

        A draft keeps its own type, date and text unless the keep_original_* flag is off and a value is given: the
        draft is then published and the new values are applied to the published log, exactly like Edit logs.

        With source_client the drafts are those of ANOTHER account (source_name): each one is posted as a new log by
        this logger's account - with the draft's photos - and the draft itself is left where it is, unless
        delete_source_drafts is set: then a draft that was logged completely (all photos attached) is deleted from its account.
        """
        self.safety.reset()
        if send_answers and answer_mode == "off":
            answer_mode = "log"
        answering = answer_mode in ("log", "only") and on_ask_answer is not None
        answers_only = answering and answer_mode == "only"

        log = _make_logger(on_log)

        # What (if anything) is changed on the published log
        text_is_keep = (
            keep_original_text or not log_text
            or log_text.startswith("[Ponechat") or log_text.startswith("[Keep")
        )
        change_text = not text_is_keep
        change_type = not (keep_original_type or not log_type_key or log_type_key == "KEEP_ORIGINAL")
        change_date = not (keep_original_date or not date_str)
        has_overrides = change_text or change_type or change_date

        foreign = source_client is not None
        if foreign:
            log(f"Fetching the concepts of account {source_name or '?'} (they stay there, the logs are made by this account)...", "info")
        else:
            log("Fetching pending concepts from your Geocaching.com account...", "info")
        ok, drafts, err_msg = (source_client or self.client).get_log_drafts()
        if not ok:
            log(f"Failed to fetch concepts: {err_msg}", "error")
            return {"total": 0, "success": 0, "failed": 0, "failed_items": [], "cancelled": False, "elapsed_seconds": 0.0}

        total = len(drafts)
        if total == 0:
            log("No pending concepts found on your account.", "info")
            return {"total": 0, "success": 0, "failed": 0, "failed_items": [], "cancelled": False, "elapsed_seconds": 0.0}

        log(f"Found {total} concept(s) waiting to be sent. Starting submission...", "info")
        if answering:
            drafts = self._answers_first(drafts, lambda d: d.get("geocacheCode", ""), log, draft_of=lambda d: d)

        start_time = time.time()
        success_count = 0
        failed_count = 0
        skipped_count = 0
        answers_sent = 0
        failed_items: List[Dict[str, str]] = []
        processed_times: List[float] = []

        for idx, draft in enumerate(drafts, 1):
            if self.safety.is_cancelled:
                log(f"Submission cancelled by user at item {idx}/{total}.", "warning")
                break

            item_start = time.time()
            ref_code = draft.get("referenceCode", "")
            gc_code = draft.get("geocacheCode", "")
            log_type = draft.get("logType", "Log")
            date_raw = draft.get("loggedDate", "")
            date_display = date_raw[:10] if date_raw else ""
            prefix = f"[{idx}/{total}] {gc_code} ({ref_code})"

            # Cache type filter (same icons as everywhere else): drafts of switched-off types stay untouched
            if filters is not None and filters.has_any_enabled and self.client.is_cache_filtered(gc_code, filters):
                skipped_count += 1
                log(f"{prefix} ⏭️ Skipped: Cache type filtered out", "info")
                percent = (idx / total) * 100
                if on_progress:
                    on_progress(idx, total, percent, None, gc_code)
                continue

            # Set when the owner could not be reached: the draft is then NOT published, so an
            # EarthCache / Virtual log never goes live without its answers having been sent.
            answer_error = ""
            action = "NA"
            if answering:
                action, answer_error = self._answer_owner(
                    gc_code, prefix, log, on_ask_answer, answer_templates, selected_template_name,
                    default_answer_source, draft=draft)
                if action == "STOP":
                    log(f"{prefix} Submission cancelled by user during answer review.", "warning")
                    break
                if answers_only and action == "NA":
                    skipped_count += 1
                    log(f"{prefix} ⏭️ Skipped: not an EarthCache / Virtual Cache (nothing to answer)", "info")
                    percent = (idx / total) * 100
                    if on_progress:
                        on_progress(idx, total, percent, None, gc_code)
                    continue
                if answer_error:
                    log(f"{prefix} ⚠️ Draft stays unpublished.", "warning")

            if answer_error:
                succ, msg = False, f"Draft not published, answer to owner not sent: {answer_error}"
            elif answers_only:
                succ, msg = True, "answers only"
            elif foreign:
                succ, msg = self._log_foreign_draft(
                    source_client, draft, prefix, log, change_type and log_type_key, change_date and date_str,
                    log_text if change_text else None, delete_source_drafts)
            else:
                succ, msg = self.client.promote_log_draft(ref_code)

            if succ and answers_only:
                success_count += 1
                answers_sent += 1 if action == "SENT" else 0
                log(f"{prefix} ✅ Answers handled (draft left unpublished, as requested)", "success")
            elif succ:
                success_count += 1
                date_suffix = f" on {date_display}" if date_display else ""
                log(f"{prefix} ✅ Concept submitted as {log_type}{date_suffix}", "success")
                if msg.startswith("Published, but"):
                    log(f"{prefix} ⚠️ {msg}", "warning")
                if msg.startswith("Logged, but"):
                    failed_count += 1
                    failed_items.append({"gccode": gc_code, "reason": msg})
                    log(f"{prefix} ⚠️ {msg}", "warning")
                if has_overrides and not foreign:
                    ok_edit, edit_msg = self._edit_published_log(
                        gc_code, change_type, log_type_key, change_date, date_str, change_text, log_text)
                    if ok_edit:
                        log(f"{prefix} ✏️ Applied the new log type / date / text", "success")
                    else:
                        failed_count += 1
                        failed_items.append({"gccode": gc_code, "reason": f"Published, but the changes were not applied: {edit_msg}"})
                        log(f"{prefix} ⚠️ Published, but the changes were not applied: {edit_msg}", "warning")
            else:
                failed_count += 1
                failed_items.append({"gccode": gc_code, "reason": msg})
                log(f"{prefix} ❌ Failed to submit concept: {msg}", "error")

            # Progress & ETA calculation
            eta = self._record_item_eta(processed_times, item_start, total - idx)

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, eta, gc_code)

            if idx < total:
                if not self.safety.wait_before_next(idx, total, log_callback=lambda m: log(m, "info")):
                    log("Concepts submission interrupted.", "warning")
                    break

        total_elapsed = time.time() - start_time
        is_cancelled = self.safety.is_cancelled
        summary = {
            "total": total,
            "success": success_count,
            "failed": failed_count,
            "skipped": skipped_count,
            "answers_sent": answers_sent,
            "failed_items": failed_items,
            "cancelled": is_cancelled,
            "elapsed_seconds": total_elapsed
        }

        if is_cancelled:
            log(f"Concepts submission stopped by user! Submitted: {success_count} | Skipped: {skipped_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "warning")
        else:
            log(f"Concepts submission complete! Submitted: {success_count} | Skipped: {skipped_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "info")

        return summary

    def _log_foreign_draft(
        self,
        source_client: GeocachingClient,
        draft: Dict[str, Any],
        prefix: str,
        log: Callable[[str, str], None],
        new_type_key: Optional[str],
        new_date: Optional[str],
        new_text: Optional[str],
        delete_draft: bool = False,
    ) -> Tuple[bool, str]:
        """
        Post a draft of another account as a log of this account. The type / date / text of the draft are used unless a
        new value is given; the photos of the draft are downloaded first (nothing is posted when one cannot be read) and
        attached to the new log. The draft itself is only deleted (delete_draft) after the log and all its photos are in.
        Returns (success, message); a message starting with "Logged, but" means the log exists and a photo is missing.
        """
        ref_code = draft.get("referenceCode", "")
        ok, detail, err = source_client.get_log_draft_detail(ref_code)
        if not ok:
            return False, f"Could not read the draft: {err}"
        type_id = LOG_TYPE_MAP.get(new_type_key) if new_type_key else None
        type_id = type_id or detail.get("logTypeId") or draft.get("logTypeId")
        day = new_date or str(detail.get("dateLoggedGeocacheTime") or detail.get("dateLoggedUtc") or draft.get("loggedDate") or "")[:10]
        text = new_text if new_text is not None else (detail.get("note") or detail.get("notePreview") or draft.get("note") or "")
        gc_code = draft.get("geocacheCode", "")
        if not (gc_code and type_id and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)):
            return False, "The draft is missing its cache, log type or date"

        ok, photos, err = source_client.get_draft_images(ref_code)
        if not ok:
            return False, f"Could not read the photos of the draft: {err}"
        files = []
        for n, photo in enumerate(photos, 1):
            ok, data, ctype, err = source_client.download_image(photo["url"])
            if not ok:
                return False, f"Could not download photo {n} of the draft: {err}"
            files.append((photo, data, ctype))
        if files:
            log(f"{prefix} 📷 {len(files)} photo(s) downloaded from the draft", "info")

        dry = getattr(self.client, "dry_run", False)
        before = set() if dry else {l.get("log_code") for l in self.client.get_user_logs_for_cache(gc_code) or []}
        ok, msg = self.client.create_log(gc_code, int(type_id), f"{day}T12:00:00.000Z", text)
        if not ok:
            return False, msg
        log_code = getattr(self.client, "last_log_code", "")
        if not log_code and not dry:
            # The server answered without the new log's code: do not trust that. Look whether a new log is really there.
            fresh = [l for l in self.client.get_user_logs_for_cache(gc_code) or [] if l.get("log_code") not in before]
            if not fresh:
                answer = getattr(self.client, "last_log_response", "")
                return False, (f"The log was NOT created: Geocaching.com did not confirm it and no new log of this account "
                               f"is on {gc_code} (server answer: {answer or 'none'})")
            log_code = fresh[0].get("log_code", "")
        if files and not log_code:
            return True, "Logged, but the photos were not attached: the new log's code is unknown (the draft was kept)"
        if not files:
            return self._remove_source_draft(source_client, ref_code, delete_draft, prefix, log, msg)
        missing = []
        for n, (photo, data, ctype) in enumerate(files, 1):
            ext = {"image/png": "png", "image/gif": "gif", "image/webp": "webp"}.get(ctype, "jpg")
            ok_img, img_msg = self.client.add_log_image(log_code, data, f"photo{n}.{ext}", ctype,
                                                        photo["name"], photo["description"])
            if ok_img:
                log(f"{prefix} 📷 Photo {n}/{len(files)} attached", "success")
            else:
                missing.append(f"photo {n}: {img_msg}")
        if missing:
            return True, f"Logged, but not all photos were attached ({'; '.join(missing)}); the draft was kept"
        return self._remove_source_draft(source_client, ref_code, delete_draft, prefix, log, msg)

    def _remove_source_draft(self, source_client, ref_code: str, delete_draft: bool, prefix: str,
                             log: Callable[[str, str], None], msg: str) -> Tuple[bool, str]:
        """Delete the draft of the other account after it was logged completely (only when asked to)."""
        if not delete_draft:
            return True, msg
        if getattr(self.client, "dry_run", False):
            log(f"{prefix} [dry run] would delete the draft {ref_code} of the other account", "info")
            return True, msg
        ok, dmsg = source_client.delete_log_draft(ref_code)
        if ok:
            log(f"{prefix} 🗑️ Draft {ref_code} deleted from the other account", "info")
            return True, msg
        return True, f"Logged, but the draft {ref_code} could not be deleted ({dmsg}): delete it by hand"

    def _edit_published_log(
        self,
        gc_code: str,
        change_type: bool,
        log_type_key: Optional[str],
        change_date: bool,
        date_str: Optional[str],
        change_text: bool,
        log_text: Optional[str],
    ) -> Tuple[bool, str]:
        """Apply new type / date / text to the user's newest log on a cache (used right after a draft was published)."""
        user_logs = self.client.get_user_logs_for_cache(gc_code)
        if not user_logs:
            return False, "published log not found"
        target = user_logs[0]
        type_id = LOG_TYPE_MAP.get(log_type_key, target["log_type_id"]) if change_type else target["log_type_id"]
        iso = f"{date_str}T12:00:00.000Z" if change_date else (
            target["iso_date"] or f"{datetime.now().strftime('%Y-%m-%d')}T12:00:00.000Z")
        text = log_text if change_text else target["text"]
        return self.client.update_log(target["log_code"], gc_code, type_id, iso, text)
