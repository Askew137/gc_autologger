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
        If target_password is provided, uses direct HTTP session or browser session.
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
        # If password is provided, try direct HTTP first, then fallback to Playwright
        if target_password:
            http_result = self._fetch_via_authenticated_http(
                target_username, target_password, start_iso, end_iso, all_iso_dates, possible_date_formats_list, log,
                filters=filters
            )
            if http_result is not None:
                gc_codes = http_result
            else:
                gc_codes = self._fetch_via_browser(
                    target_username, target_password, start_iso, end_iso, all_iso_dates, possible_date_formats_list, log,
                    filters=filters
                )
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
            resp = target_client.session.get(f"{target_client.BASE_URL}/my/logs.aspx?s=1&lt=2", timeout=12)
            if resp.status_code != 200 or "signin" in resp.url.lower():
                return None

            gc_codes = []
            seen_codes = set()
            rows = re.findall(r'<tr[^>]*>(.*?)</tr>', resp.text, re.DOTALL)
            for row in rows:
                tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)
                if len(tds) >= 4:
                    date_text = re.sub(r'<[^>]+>', '', tds[2]).strip()
                    gc_match = re.search(r'/geocache/(GC[A-Z0-9]+)', tds[3], re.IGNORECASE)
                    if gc_match:
                        gc = gc_match.group(1).upper()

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

                        is_match, row_iso = match_row_date(date_text, start_iso, end_iso)

                        if is_match and gc not in seen_codes:
                            seen_codes.add(gc)
                            gc_codes.append(gc)
                            if row_iso:
                                self.found_dates[gc] = row_iso

            # Table lists newest on top; reversing produces chronological trail order (oldest to newest)
            gc_codes.reverse()
            log(f"Direct HTTP scan finished: found {len(gc_codes)} unique GC codes in chronological trail order.", "success" if gc_codes else "info")
            return gc_codes
        except Exception:
            return None

    def _fetch_via_browser(
        self,
        username: str,
        password: str,
        start_iso: str,
        end_iso: str,
        all_iso_dates: Set[str],
        possible_date_formats: List[str],
        log: Callable[[str, str], None],
        filters: Optional[Any] = None,
    ) -> List[str]:
        """Fetch logs by logging in and scrolling /my/logs.aspx using Playwright."""
        from core.browser_support import browser_unavailable_reason
        reason = browser_unavailable_reason()
        if reason:
            log(f"Browser scanning is not available: {reason}", "error")
            return []
        from playwright.sync_api import sync_playwright

        gc_codes = []
        seen_codes = set()
        log(f"Logging into '{username}' to read log history...", "info")

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                )
                page = context.new_page()

                # Sign in
                page.goto("https://www.geocaching.com/account/signin", timeout=30000)
                page.wait_for_load_state("domcontentloaded")

                # Remove Cookiebot overlay directly to prevent pointer-events blocking
                try:
                    page.evaluate("""() => {
                        let underlay = document.getElementById("CybotCookiebotDialogBodyUnderlay");
                        if (underlay) underlay.remove();
                        let dialog = document.getElementById("CybotCookiebotDialog");
                        if (dialog) dialog.remove();
                    }""")
                except Exception:
                    pass

                try:
                    page.wait_for_selector("#UsernameOrEmail", timeout=8000)
                    page.fill("#UsernameOrEmail", username)
                    page.fill("#Password", password)
                    page.click("#SignIn")
                except Exception as e:
                    log(f"Error filling login form: {e}", "error")
                    browser.close()
                    return []

                # Check if login redirected or failed
                try:
                    page.wait_for_url(lambda u: "signin" not in u.lower(), timeout=12000)
                except Exception:
                    err_elem = page.query_selector(".signup-validation-error, .field-validation-error, .validation-summary-errors, .alert-error")
                    if err_elem:
                        err_text = err_elem.inner_text().strip()
                        log(f"Login failed: {err_text}", "error")
                        browser.close()
                        return []
                    log("Login wait timed out or verification required.", "warning")

                # Navigate to my logs
                log("Scanning user log table...", "info")
                page.goto("https://www.geocaching.com/my/logs.aspx?s=1&lt=2", timeout=35000)
                page.wait_for_load_state("domcontentloaded")

                try:
                    page.wait_for_selector("table", timeout=12000)
                except Exception:
                    if "signin" in page.url.lower():
                        log(f"Could not access log page. Credentials for '{username}' might be incorrect.", "error")
                    else:
                        log("No log table found on user account.", "warning")
                    browser.close()
                    return []

                last_count = 0
                scroll_attempts = 0
                max_scrolls = 40
                no_new_rows = 0

                while scroll_attempts < max_scrolls:
                    rows_data = page.evaluate(r'''() => {
                        let rows = document.querySelectorAll("table tbody tr");
                        let data = [];
                        for(let r of rows) {
                            let tds = r.querySelectorAll("td");
                            if(tds.length >= 4) {
                                let dateText = tds[2].innerText.trim();
                                let cacheLink = tds[3].querySelector('a[href*="/geocache/"]');
                                let typeImg = tds[1].querySelector('img');
                                let typeInfo = "";
                                if (typeImg) {
                                    typeInfo = typeImg.getAttribute("title") || typeImg.getAttribute("alt") || typeImg.getAttribute("src") || "";
                                }
                                if(cacheLink) {
                                    let m = cacheLink.getAttribute("href").match(/\/geocache\/(GC[A-Z0-9]+)/i);
                                    if(m) {
                                        data.push({dateText: dateText, gccode: m[1].toUpperCase(), typeInfo: typeInfo});
                                    }
                                }
                            }
                        }
                        return data;
                    }''')

                    current_matches = set()
                    earliest_seen_iso = None
                    for r in rows_data:
                        # Check filter
                        t_info = r.get('typeInfo', '')
                        wpt_m = re.search(r'/wpttypes/(?:png/)?(\d+)\.', t_info)
                        c_type = int(wpt_m.group(1)) if wpt_m else t_info
                        if filters is not None and filters.is_excluded(c_type):
                            continue

                        d_text = r['dateText']
                        is_match, row_iso = match_row_date(d_text, start_iso, end_iso)

                        if row_iso:
                            if not earliest_seen_iso or row_iso < earliest_seen_iso:
                                earliest_seen_iso = row_iso

                        if is_match and r['gccode'] not in seen_codes:
                            seen_codes.add(r['gccode'])
                            gc_codes.append(r['gccode'])
                            if row_iso:
                                self.found_dates[r['gccode']] = row_iso

                    if len(rows_data) > last_count:
                        if len(gc_codes) > 0 and earliest_seen_iso and earliest_seen_iso < start_iso:
                            log("Target date range passed. Finishing scan.", "info")
                            break

                        last_count = len(rows_data)
                        no_new_rows = 0
                        page.keyboard.press("End")
                        time.sleep(1.5)
                        scroll_attempts += 1
                    else:
                        no_new_rows += 1
                        if no_new_rows >= 3:
                            break
                        page.keyboard.press("PageDown")
                        time.sleep(1.5)

                browser.close()

            # Table lists newest on top; reversing produces chronological trail order (oldest to newest)
            gc_codes.reverse()
            log(f"Scan finished: found {len(gc_codes)} unique GC codes in chronological trail order.", "success")
            return gc_codes
        except Exception as e:
            log(f"Browser scan error: {str(e)}", "error")
            return []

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
