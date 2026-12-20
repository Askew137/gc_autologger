"""
Orchestrates copying logs from another Geocaching user.
Fetches the target user's logged caches for a given date or date range,
and submits them as Found logs for the active account.
"""

import re
import time
from datetime import datetime, timedelta
from typing import List, Callable, Optional, Dict, Any, Set, Tuple
from core.client import GeocachingClient
from core.safety import SafetyManager


def match_row_date(date_text: str, start_iso: str, end_iso: str) -> Tuple[bool, Optional[str]]:
    """
    Exact-date matching for a log table row (replaces the old substring test, where
    "1.2.2026" wrongly matched "11.2.2026").
    Returns (is_in_range, iso_date). iso_date is the in-range interpretation if there is one,
    otherwise the first valid interpretation, or None if no date could be parsed.
    Separators: "." / "-" -> D.M.Y (or Y-M-D when the year comes first); "/" -> M/D/Y,
    falling back to D/M/Y when ambiguous.
    """
    m = re.search(r'(\d{1,4})\s*([./\-])\s*(\d{1,2})\s*\2\s*(\d{1,4})', date_text or "")
    if not m:
        return False, None
    a, sep, b, c = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
    if a > 1000:
        triples = [(a, b, c)]                      # Y-M-D
    elif c < 1000:
        return False, None                         # two-digit year: refuse to guess
    elif sep == "/":
        triples = [(c, a, b), (c, b, a)]           # M/D/Y, then D/M/Y
    else:
        triples = [(c, b, a)]                      # D.M.Y
    candidates: List[str] = []
    for y, mo, d in triples:
        try:
            candidates.append(datetime(y, mo, d).strftime("%Y-%m-%d"))
        except ValueError:
            continue
    if not candidates:
        return False, None
    for iso in candidates:
        if start_iso <= iso <= end_iso:
            return True, iso
    return False, candidates[0]


class UserLogCopier:
    """Manages fetching and copying logs from a target user account."""

    def __init__(self, client: GeocachingClient, safety: SafetyManager):
        self.client = client
        self.safety = safety
        # log date (YYYY-MM-DD) of every code found by the last fetch, for "codes with dates"
        self.found_dates: Dict[str, str] = {}

    def fetch_user_logged_caches(
        self,
        target_username: str,
        target_password: Optional[str],
        target_date_str: str,
        on_log: Optional[Callable[[str, str], None]] = None,
        end_date_str: Optional[str] = None,
        filters: Optional[Any] = None
    ) -> List[str]:
        """
        Fetch all GC codes logged by target user on the specified date or date range (inclusive).
        If target_password is provided, reads that account's own log table over plain HTTP (all pages).
        Applies active cache type filters (Virtual, EarthCache, Events, Webcam).
        """
        self.found_dates = {}

        def log(msg: str, level: str = "info"):
            if on_log:
                on_log(msg, level)
            else:
                print(f"[{level.upper()}] {msg}")

        def parse_dt(d_str: str) -> Optional[datetime]:
            if not d_str:
                return None
            clean = d_str.replace("/", "-").replace(".", "-").strip()
            parts = [int(p) for p in clean.split("-") if p.isdigit()]
            if len(parts) == 3:
                if parts[0] > 1000:
                    return datetime(parts[0], parts[1], parts[2])
                else:
                    return datetime(parts[2], parts[1], parts[0])
            return None

        dt1 = parse_dt(target_date_str) or datetime.now()
        dt2 = parse_dt(end_date_str) if end_date_str else dt1
        if not dt2:
            dt2 = dt1

        start_dt = min(dt1, dt2)
        end_dt = max(dt1, dt2)
        start_iso = start_dt.strftime("%Y-%m-%d")
        end_iso = end_dt.strftime("%Y-%m-%d")
        is_range = (start_dt.date() != end_dt.date())

        # Precompute all dates in range
        all_iso_dates: Set[str] = set()
        possible_date_formats: Set[str] = set()
        cur = start_dt
        while cur.date() <= end_dt.date():
            iso_str = cur.strftime("%Y-%m-%d")
            all_iso_dates.add(iso_str)
            d, m, y = cur.day, cur.month, cur.year
            possible_date_formats.update([
                f"{d}.{m}.{y}",
                f"{d}. {m}. {y}",
                f"{d:02d}.{m:02d}.{y}",
                f"{d:02d}. {m:02d}. {y}",
                f"{m}/{d}/{y}",
                f"{m:02d}/{d:02d}/{y}",
                iso_str
            ])
            cur += timedelta(days=1)

        possible_date_formats_list = list(possible_date_formats)

        if is_range:
            days_count = (end_dt.date() - start_dt.date()).days + 1
            log(f"Scanning logs for user '{target_username}' for date range {start_iso} to {end_iso} ({days_count} days inclusive)...", "info")
        else:
            log(f"Scanning logs for user '{target_username}' on {start_iso}...", "info")

        gc_codes: Optional[List[str]] = None
        # With a password the other account's own log table is read (all pages, plain HTTP)
        if target_password:
            http_result = self._fetch_via_authenticated_http(
                target_username, target_password, start_iso, end_iso, all_iso_dates, possible_date_formats_list, log,
                filters=filters
            )
            if http_result is not None:
                gc_codes = http_result
            else:
                log(f"Could not log in as '{target_username}' (wrong password, or Geocaching.com asks for a bot check "
                    f"that only a browser can pass). Nothing was read.", "error")
                gc_codes = []
        else:
            gc_codes = self._fetch_via_public_api(
                target_username, start_iso, end_iso, log,
                filters=filters
            )

        return gc_codes or []

    def _fetch_via_authenticated_http(
        self,
        username: str,
        password: str,
        start_iso: str,
        end_iso: str,
        all_iso_dates: Set[str],
        possible_date_formats: List[str],
        log: Callable[[str, str], None],
        filters: Optional[Any] = None,
    ) -> Optional[List[str]]:
        """Fast direct HTTP log reader using target user's session."""
        try:
            # in-memory only: must not touch session_cookies.json of the logged-in account
            target_client = GeocachingClient(persist_cookies=False)
            target_client.rate_limit_handler = getattr(self.client, "rate_limit_handler", None)
            success, _ = target_client.switch_account(username, password)
            if not success:
                return None

            log("Fetching user log table via direct HTTP...", "info")
            logs_url = f"{target_client.BASE_URL}/my/logs.aspx?s=1&lt=2"
            resp = target_client.session.get(logs_url, timeout=12)
            if resp.status_code != 200 or "signin" in resp.url.lower():
                return None

            gc_codes: List[str] = []
            seen_codes: Set[str] = set()
            page = 1
            while True:
                newest_iso = self._read_logs_page(resp.text, start_iso, end_iso, filters, seen_codes, gc_codes)
                # newest log first: once even the newest log of a page is older than the range, nothing more can match
                if newest_iso is not None and newest_iso < start_iso:
                    break
                target = self._next_page_target(resp.text)
                if not target:
                    break
                if self.safety.is_cancelled:
                    log("Scan stopped.", "warning")
                    break
                if page >= self.MAX_LOG_PAGES:
                    log(f"Stopped after {page} pages of the log table ({page * 20} logs).", "warning")
                    break
                if page % 10 == 0:
                    log(f"Scanned {page} pages of the log table, {len(gc_codes)} matching so far...", "info")
                time.sleep(self.PAGE_DELAY)
                resp = target_client.session.post(logs_url, data={**self._form_fields(resp.text),
                                                                  "__EVENTTARGET": target, "__EVENTARGUMENT": ""}, timeout=25)
                if resp.status_code != 200 or "signin" in resp.url.lower():
                    log(f"The log table stopped at page {page} (HTTP {resp.status_code}); using what was read so far.", "warning")
                    break
                position = self._pager_position(resp.text)
                if position is not None and position[0] != page + 1:
                    log(f"The log table did not move on to page {page + 1}; using what was read so far.", "warning")
                    break
                page += 1

            # Table lists newest on top; reversing produces chronological trail order (oldest to newest)
            gc_codes.reverse()
            log(f"Direct HTTP scan finished ({page} page(s)): found {len(gc_codes)} unique GC codes in chronological trail order.",
                "success" if gc_codes else "info")
            return gc_codes
        except Exception:
            return None

    MAX_LOG_PAGES = 600          # 20 logs a page: 12 000 logs
    PAGE_DELAY = 0.9             # seconds between two pages

    @staticmethod
    def _form_fields(page_html: str) -> Dict[str, str]:
        """The hidden fields (view state ...) an ASP.NET page needs back with every postback."""
        import html as html_lib
        return {m.group(1): html_lib.unescape(m.group(2))
                for m in re.finditer(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page_html)}

    @staticmethod
    def _next_page_target(page_html: str) -> Optional[str]:
        """Postback target of the pager's "Next" link (the last enabled link of the pager; its text depends on the account's
        language, so it is recognised by position). None on the last page, where those links are disabled."""
        position = UserLogCopier._pager_position(page_html)
        if position is not None and position[0] >= position[1]:
            return None                       # on the last page the last enabled link goes BACK (to page 1 / previous)
        links = re.findall(r"__doPostBack\((?:&#39;|')([^&']*pgrTop[^&']*)(?:&#39;|')", page_html)
        return links[-1] if links else None

    @staticmethod
    def _pager_position(page_html: str) -> Optional[Tuple[int, int]]:
        """(current page, number of pages) from the pager text "Total: N - Page: X of Y" (any language), None if absent."""
        span = re.search(r'<td class="PageBuilderWidget"><span>(.*?)</span>', page_html, re.DOTALL)
        nums = [int(n) for n in re.findall(r"<b>(\d+)</b>", span.group(1))] if span else []
        return (nums[1], nums[2]) if len(nums) >= 3 else None

    def _read_logs_page(self, page_html: str, start_iso: str, end_iso: str, filters: Optional[Any],
                        seen_codes: Set[str], gc_codes: List[str]) -> Optional[str]:
        """Collect the codes of one page of the log table that fall into the range. Returns the newest log date seen
        on the page (ISO) or None when no date could be read."""
        newest: Optional[str] = None
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', page_html, re.DOTALL)
        for row in rows:
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)
            if len(tds) < 4:
                continue
            date_text = re.sub(r'<[^>]+>', '', tds[2]).strip()
            gc_match = re.search(r'/geocache/(GC[A-Z0-9]+)', tds[3], re.IGNORECASE)
            if not gc_match:
                continue
            gc = gc_match.group(1).upper()
            is_match, row_iso = match_row_date(date_text, start_iso, end_iso)
            if row_iso and (newest is None or row_iso > newest):
                newest = row_iso

            # Cache type filtering
            cache_type_val = None
            wpt_m = re.search(r'/wpttypes/(?:png/)?(\d+)\.', tds[1])
            if wpt_m:
                cache_type_val = int(wpt_m.group(1))
            else:
                alt_m = re.search(r'(?:alt|title)=["\']([^"\']+)["\']', tds[1])
                if alt_m:
                    cache_type_val = alt_m.group(1)
            if filters is not None and filters.is_excluded(cache_type_val):
                continue

            if is_match and gc not in seen_codes:
                seen_codes.add(gc)
                gc_codes.append(gc)
                if row_iso:
                    self.found_dates[gc] = row_iso
        return newest

    def _fetch_via_public_api(
        self,
        username: str,
        start_iso: str,
        end_iso: str,
        log: Callable[[str, str], None],
        filters: Optional[Any] = None,
    ) -> List[str]:
        """Fetch logs for target user on specific date or date range using Geocaching search API."""
        try:
            url = f"{self.client.API_PROXY_URL}/web/search/v2"
            bearer = self.client.get_oauth_bearer_token()
            headers = {"Accept": "application/json"}
            if bearer:
                headers["Authorization"] = f"Bearer {bearer}"

            skip = 0
            take = 200
            matched_codes: List[str] = []
            max_pages = 50  # Scan up to 10,000 logs

            range_desc = f"{start_iso} to {end_iso}" if start_iso != end_iso else start_iso
            log(f"Searching caches found by '{username}' in range {range_desc}...", "info")

            for page_num in range(1, max_pages + 1):
                params = {
                    "fb": username,
                    "sort": "foundDate",
                    "asc": "false",
                    "sa": "1",  # Include archived caches (Show Archived)
                    "skip": str(skip),
                    "take": str(take),
                    "app": "cgeo"
                }

                resp = self.client.session.get(url, headers=headers, params=params, timeout=15)
                if resp.status_code != 200:
                    log(f"Search API returned HTTP {resp.status_code}", "warning")
                    break

                data = resp.json()
                results = data.get("results", [])
                if not results:
                    break

                passed_target = False
                for item in results:
                    lfd = item.get("lastFoundDate")
                    if not lfd:
                        continue
                    date_part = lfd.split("T")[0]
                    code = item.get("code")
                    if start_iso <= date_part <= end_iso:
                        ctype = item.get("geocacheType")
                        if isinstance(ctype, dict):
                            type_candidates = (ctype.get("id"), ctype.get("name"))
                        else:
                            type_candidates = (ctype,)
                        if filters is not None and filters.is_excluded(*type_candidates):
                            continue
                        if code and code not in matched_codes:
                            matched_codes.append(code)
                            self.found_dates[code] = date_part
                    elif date_part < start_iso:
                        passed_target = True
                        break

                if passed_target:
                    break

                if len(matched_codes) > 0:
                    log(f"Scanned {skip + len(results)} logs... found {len(matched_codes)} cache(s) in target range so far.", "info")

                skip += take

            # Results arrive newest first; reversing produces chronological trail order (oldest to newest)
            matched_codes.reverse()
            log(f"Found {len(matched_codes)} cache(s) logged by '{username}' in range {range_desc} (chronological trail order).", "info")
            return matched_codes
        except Exception as e:
            log(f"Search API error: {str(e)}", "warning")
        return []
