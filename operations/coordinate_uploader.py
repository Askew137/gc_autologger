"""
Orchestrates bulk coordinate upload for Geocaching.com.
Supports two modes:
1. OVERWRITE_ALL: Uploads coordinates for every cache in the list.
2. UNMODIFIED_ONLY: Skips caches that already have user-modified coordinates on the website.
Provides progress reporting, live ETA calculation, and safety pacing.
"""

import time
from typing import List, Callable, Optional, Dict, Any
from core.cache_types import classify
from core.gpx_parser import WaypointItem, extra_finals_text, filter_geodeep_note, omit_archived
from core.client import GeocachingClient
from core.safety import SafetyManager
from core.checkpoint import RunHandle


class CoordinateUploader:
    """Manages the execution of coordinate upload batches (resumable through the RunHandle given to run())."""

    MODE_OVERWRITE_ALL = "OVERWRITE_ALL"
    MODE_UNMODIFIED_ONLY = "UNMODIFIED_ONLY"

    def __init__(
        self,
        client: GeocachingClient,
        safety: SafetyManager,
        geodeep_config: Optional[Any] = None
    ):
        self.client = client
        self.safety = safety
        self.geodeep_config = geodeep_config

    def run(
        self,
        items: List[WaypointItem],
        mode: str = MODE_OVERWRITE_ALL,
        upload_coords: bool = True,
        upload_notes: bool = True,
        on_progress: Optional[Callable[[int, int, float, Optional[float], WaypointItem], None]] = None,
        on_log: Optional[Callable[[str, str], None]] = None,
        source_file_path: str = "",
        checkpoint: Optional[RunHandle] = None,
        filters: Optional[Any] = None,
        geodeep_config: Optional[Any] = None,
        skip_archived: bool = False
    ) -> Dict[str, Any]:
        """
        Execute the upload process.
        :param items: List of WaypointItem to process.
        :param mode: OVERWRITE_ALL or UNMODIFIED_ONLY.
        :param upload_coords: Whether to upload geographic coordinates.
        :param upload_notes: Whether to upload personal cache notes.
        :param skip_archived: leave out the caches the file marks as archived (before anything is counted or sent).
        :param on_progress: callback(current, total, percent, eta_seconds, item)
        :param on_log: callback(message, level='info'|'success'|'warning'|'error')
        :return: Summary dictionary with results.
        """
        self.safety.reset()
        g_cfg = geodeep_config or self.geodeep_config
        if skip_archived:
            items, omitted = omit_archived(items)
            if omitted and on_log:
                on_log(f"{omitted} archived caches left out.", "info")
        total = len(items)
        success_count = 0
        skipped_count = 0
        failed_count = 0
        failed_items: List[Dict[str, str]] = []

        start_time = time.time()
        processed_times: List[float] = []

        # Resume: caches this account has finished in an earlier part of the run
        already_completed_set = checkpoint.done() if checkpoint else set()

        def log(msg: str, level: str = "info"):
            if checkpoint:
                checkpoint.log(msg)
            if on_log:
                on_log(msg, level)
            else:
                print(f"[{level.upper()}] {msg}")

        action_parts = []
        if upload_coords:
            action_parts.append(f"coordinates ({mode})")
        if upload_notes:
            action_parts.append("personal notes")
        action_desc = " & ".join(action_parts) or "nothing selected"

        if already_completed_set:
            log(f"Resuming upload: {len(already_completed_set)}/{total} caches already completed in prior run ({action_desc}).", "info")
        else:
            log(f"Starting upload for {total} caches ({action_desc})...", "info")

        # Verify authentication
        if not self.client.ensure_valid_session():
            log("Session is not valid. Please log in before starting.", "error")
            return {
                "total": total,
                "success": 0,
                "skipped": 0,
                "failed": total,
                "failed_items": [{"gccode": it.gccode, "reason": "Not authenticated"} for it in items]
            }

        # Warm up token
        sample_code = items[0].gccode if items else None
        token = self.client.get_verification_token(sample_gccode=sample_code)
        if not token:
            # pages without the token field = a session the server no longer accepts although it looks logged in
            log("No token in the pages - logging in again...", "warning")
            if self.client.ensure_valid_session(force=True):
                token = self.client.get_verification_token(force_refresh=True, sample_gccode=sample_code)
        if not token:
            why = getattr(self.client, "last_token_problem", "")
            log("Failed to acquire __RequestVerificationToken from server." + (f" ({why})" if why else ""), "error")
            return {
                "total": total,
                "success": 0,
                "skipped": 0,
                "failed": total,
                "failed_items": [{"gccode": it.gccode, "reason": "No verification token"} for it in items]
            }

        for idx, item in enumerate(items, 1):
            if self.safety.is_cancelled:
                log(f"Upload cancelled by user at item {idx}/{total}.", "warning")
                break

            item_start = time.time()
            prefix = f"[{idx}/{total}] {item.gccode}"

            # If already done in prior session (during resume)
            if item.gccode in already_completed_set:
                success_count += 1
                log(f"{prefix} ⏩ Already completed in prior run, skipping.", "info")
                if on_progress:
                    percent = (idx / total) * 100
                    on_progress(idx, total, percent, None, item)
                continue

            # Cache type filter: use the type from the file when it is a known one, otherwise ask the web
            if filters is not None and filters.has_any_enabled:
                if classify(item.cache_type) is not None:
                    is_filtered = filters.is_excluded(item.cache_type)
                else:
                    is_filtered = self.client.is_cache_filtered(item.gccode, filters)

                if is_filtered:
                    log(f"{prefix} ⏭️ Skipped: Cache type filtered out.", "info")
                    skipped_count += 1
                    if checkpoint:
                        checkpoint.record(item.gccode, True)
                    if on_progress:
                        percent = (idx / total) * 100
                        on_progress(idx, total, percent, None, item)
                    continue

            # Query web status if UNMODIFIED_ONLY mode is active
            user_status = None
            raw_note = getattr(item, "note", "")
            effective_note = filter_geodeep_note(raw_note, g_cfg)
            more_finals = extra_finals_text(item) if getattr(item, "extra_finals", None) else ""
            if more_finals:
                # a cache has one set of corrected coordinates: the other finals are not lost, they go into the note
                if upload_notes:
                    effective_note = (effective_note + "\n" if effective_note else "") + more_finals
                    log(f"{prefix} {len(item.extra_finals) + 1} finals in the file: the main one is the corrected "
                        f"coordinate, the other(s) are added to the note.", "info")
                else:
                    log(f"{prefix} {len(item.extra_finals) + 1} finals in the file: only the main one is uploaded "
                        f"(tick the notes upload to keep the others in the note).", "warning")
            has_final = upload_coords and not getattr(item, "no_final", False)
            if mode == self.MODE_UNMODIFIED_ONLY and (has_final or (upload_notes and effective_note)):
                if self.safety.is_cancelled:
                    log(f"Upload cancelled by user at item {idx}/{total}.", "warning")
                    break
                user_status = self.client.get_cache_user_status(item.gccode)

            # 1. Coordinate upload handling (if enabled)
            coords_status = None  # None = disabled, "SKIPPED", "SUCCESS", "FAILED"
            coords_msg = ""
            if upload_coords:
                if self.safety.is_cancelled:
                    log(f"Upload cancelled by user at item {idx}/{total}.", "warning")
                    break
                if not has_final:
                    coords_status = "SKIPPED"
                    coords_msg = "No final in the file"
                elif mode == self.MODE_UNMODIFIED_ONLY and user_status and user_status.get("is_coords_modified") is True:
                    coords_status = "SKIPPED"
                    coords_msg = "Coords already modified"

                if coords_status is None:
                    c_succ, c_msg = self.client.upload_coordinates(item.gccode, item.lat, item.lon)
                    if c_succ:
                        coords_status = "SUCCESS"
                        coords_msg = c_msg
                    else:
                        coords_status = "FAILED"
                        coords_msg = c_msg

            # 2. Personal note upload handling (if enabled)
            note_status = None  # None = disabled, "SKIPPED_EMPTY", "SKIPPED_EXISTS", "SUCCESS", "FAILED"
            note_msg = ""
            if upload_notes:
                if self.safety.is_cancelled:
                    log(f"Upload cancelled by user at item {idx}/{total}.", "warning")
                    break
                if not effective_note:
                    note_status = "SKIPPED_EMPTY"
                    note_msg = "No note in GPX" if not raw_note else "Filtered out by Geodeep settings"
                elif mode == self.MODE_UNMODIFIED_ONLY and user_status and user_status.get("has_personal_note") is True:
                    note_status = "SKIPPED_EXISTS"
                    note_msg = "Personal note already exists on web"
                else:
                    n_succ, n_msg = self.client.upload_personal_note(item.gccode, effective_note)
                    if n_succ:
                        note_status = "SUCCESS"
                        note_msg = n_msg
                    else:
                        note_status = "FAILED"
                        note_msg = n_msg

            # 3. Overall item evaluation
            has_failed = (coords_status == "FAILED" or note_status == "FAILED")
            all_skipped = (
                (coords_status in (None, "SKIPPED"))
                and (note_status in (None, "SKIPPED_EMPTY", "SKIPPED_EXISTS"))
                and coords_status != "SUCCESS"
                and note_status != "SUCCESS"
            )

            # Build readable log message
            log_parts = []
            if upload_coords:
                if coords_status == "SUCCESS":
                    log_parts.append(f"✅ Coords updated ({item.lat:.5f}, {item.lon:.5f})")
                elif coords_status == "SKIPPED":
                    log_parts.append(f"⏭️ {coords_msg}")
                elif coords_status == "FAILED":
                    log_parts.append(f"❌ Coords failed: {coords_msg}")

            if upload_notes:
                if note_status == "SUCCESS":
                    log_parts.append("📝 Note uploaded")
                elif note_status == "SKIPPED_EXISTS":
                    log_parts.append("⏭️ Note already exists on web")
                elif note_status == "SKIPPED_EMPTY":
                    log_parts.append("(no note in GPX)")
                elif note_status == "FAILED":
                    log_parts.append(f"❌ Note failed: {note_msg}")

            combined_msg = f"{prefix} " + " | ".join(log_parts)

            if has_failed:
                failed_count += 1
                fail_reasons = []
                if coords_status == "FAILED":
                    fail_reasons.append(f"Coords: {coords_msg}")
                if note_status == "FAILED":
                    fail_reasons.append(f"Note: {note_msg}")
                reason_str = "; ".join(fail_reasons)
                failed_items.append({"gccode": item.gccode, "reason": reason_str})
                if checkpoint:
                    checkpoint.record(item.gccode, False, reason_str)
                log(combined_msg, "error")
            elif all_skipped:
                skipped_count += 1
                if checkpoint:
                    checkpoint.record(item.gccode, True)
                log(combined_msg, "warning" if (coords_status == "SKIPPED" or note_status == "SKIPPED_EXISTS") else "info")
            else:
                success_count += 1
                if checkpoint:
                    checkpoint.record(item.gccode, True)
                log(combined_msg, "success")

            # Progress & ETA calculation
            elapsed_item = time.time() - item_start
            processed_times.append(elapsed_item)
            avg_time = sum(processed_times[-10:]) / len(processed_times[-10:])
            remaining_items = total - idx
            eta = remaining_items * (avg_time + ((self.safety.min_delay + self.safety.max_delay) / 2))

            percent = (idx / total) * 100
            if on_progress:
                on_progress(idx, total, percent, eta, item)

            # Safety wait (jitter + breathers)
            if idx < total:
                if not self.safety.wait_before_next(idx, total, log_callback=lambda m: log(m, "info")):
                    log("Upload interrupted.", "warning")
                    break

        is_cancelled = self.safety.is_cancelled

        total_elapsed = time.time() - start_time
        summary = {
            "total": total,
            "success": success_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "failed_items": failed_items,
            "cancelled": is_cancelled,
            "elapsed_seconds": total_elapsed
        }

        log("=" * 50, "info")
        if is_cancelled:
            log(f"Upload stopped by user! Success: {success_count} | Skipped: {skipped_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "warning")
        else:
            log(f"Upload Complete! Success: {success_count} | Skipped: {skipped_count} | Failed: {failed_count} in {total_elapsed:.1f}s", "info")
        if failed_items:
            log(f"Failed codes: {', '.join(f['gccode'] for f in failed_items[:10])}", "warning")
        log("=" * 50, "info")

        return summary
