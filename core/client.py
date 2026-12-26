"""
Direct HTTP client for Geocaching.com.
Reverse-engineered from c:geo (GCLogAPI, GCAuthAPI, GCParser, GCLogin).
Communicates directly via JSON, REST, and tRPC batch APIs with zero browser overhead.
Supports session persistence, auto-relogin, and Playwright fallback for initial CAPTCHA.
"""

from __future__ import annotations

import os
import re
import json
import time
import html
from typing import Optional, Dict, Any, Tuple, List, Set

try:
    import requests
except ImportError:
    requests = None

from core.converter import gc_code_to_cache_id, log_id_to_gl_code
from core.config import get_base_dir
from core.gpx_parser import coords_in_text


class _BackoffSession(requests.Session if requests else object):
    """
    requests.Session that waits and retries when Geocaching.com answers HTTP 429 (Too Many Requests).
    A 429 means the request was rejected, so repeating it is always safe. The wait is delegated to
    `get_handler()` -> callable(attempt, retry_after) -> bool (False = cancelled, give up). Without a handler
    it sleeps 30 s, 60 s, 120 s itself.
    """
    MAX_429_RETRIES = 3

    def __init__(self, get_handler):
        super().__init__()
        self._get_handler = get_handler

    def request(self, method, url, *args, **kwargs):
        attempt = 0
        while True:
            resp = super().request(method, url, *args, **kwargs)
            if resp.status_code != 429 or attempt >= self.MAX_429_RETRIES:
                return resp
            try:
                retry_after = float(resp.headers.get("Retry-After", ""))
            except (TypeError, ValueError):
                retry_after = None
            handler = self._get_handler()
            if handler is not None:
                if not handler(attempt, retry_after):
                    return resp
            else:
                time.sleep(min(max((30.0, 60.0, 120.0)[attempt], retry_after or 0), 300.0))
            resp.close()
            attempt += 1


class GeocachingClient:
    """High-performance direct HTTP client for Geocaching.com."""

    BASE_URL = "https://www.geocaching.com"
    API_PROXY_URL = "https://www.geocaching.com/api/proxy"
    SIGNIN_URL = "https://www.geocaching.com/account/signin"
    OAUTH_TOKEN_URL = "https://www.geocaching.com/account/oauth/token"
    CSRF_TOKEN_URL = "https://www.geocaching.com/api/auth/csrf"
    USER_COORDS_URL = "https://www.geocaching.com/seek/geocache.usercoordinate"
    USER_NOTE_URL = "https://www.geocaching.com/seek/geocache.cachenote"
    TRPC_CREATE_LOG_URL = "https://www.geocaching.com/api/live/v1/trpc/web.logs.createGeocacheLog"
    TRPC_UPDATE_LOG_URL = "https://www.geocaching.com/api/live/v1/trpc/web.logs.updateGeocacheLog"
    MESSAGE_CENTER_MAX_CHARS = 4000  # "maxCharacters" in the Message Center page settings
    TRPC_DELETE_LOG_URL = "https://www.geocaching.com/api/live/v1/trpc/web.logs.deleteGeocacheLog"

    SESSION_STALE_MESSAGE = ("Ignore confirmation page not recognised: the login session is probably out of date "
                             "(or the account is not a Premium member). Log in again.")

    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )

    def __init__(self, cookies_file_path: Optional[str] = None, persist_cookies: bool = True):
        """
        :param persist_cookies: False = keep the session in memory only. Used for a throw-away session of a
            foreign account (Copy user) so it can never overwrite the saved cookies of the active account.
        """
        if not requests:
            raise RuntimeError("The 'requests' package is required. Run 'pip install requests'.")

        # Optional callable(attempt, retry_after) -> bool that waits after an HTTP 429 (see _BackoffSession)
        self.rate_limit_handler = None
        self.session = _BackoffSession(lambda: self.rate_limit_handler)
        self.session.headers.update({
            "User-Agent": self.DEFAULT_USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9,cs;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Sec-Ch-Ua": '"Not/A)Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"macOS"',
        })

        if not cookies_file_path:
            base_dir = get_base_dir()
            cookies_file_path = os.path.join(base_dir, "session_cookies.json")
        self.cookies_file_path = cookies_file_path
        self.persist_cookies = persist_cookies

        self.verification_token: Optional[str] = None
        self.oauth_bearer_token: Optional[str] = None
        self.oauth_token_expiry: float = 0
        self.csrf_token: Optional[str] = None
        self.logged_in_username: Optional[str] = None
        self.current_credentials: Optional[Tuple[str, str]] = None
        self._cache_details_cache: Dict[str, Dict[str, Any]] = {}
        self._message_center_token: Optional[str] = None
        self._last_forced_login: float = -1e9
        self._session_ok_until: float = 0.0   # monotonic time until which ensure_valid_session() is trusted

        self.load_cookies()

    # --------------------------------------------------------------------------
    # Session & Cookie Persistence
    # --------------------------------------------------------------------------

    def save_cookies(self, username: Optional[str] = None) -> None:
        """Save active session cookies to disk per account."""
        user = username or self.logged_in_username
        if not user or not self.persist_cookies:
            return
        try:
            data = {}
            if os.path.exists(self.cookies_file_path):
                try:
                    with open(self.cookies_file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    data = {}

            if not isinstance(data, dict):
                data = {}

            cookies_dict = requests.utils.dict_from_cookiejar(self.session.cookies)
            accounts = data.get("accounts", {})
            if not isinstance(accounts, dict):
                accounts = {}

            accounts[user] = {
                "cookies": cookies_dict,
                "saved_at": time.time()
            }

            data["accounts"] = accounts
            data["active_username"] = user
            data["cookies"] = cookies_dict
            data["username"] = user
            data["saved_at"] = time.time()

            with open(self.cookies_file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Warning: Failed to save cookies: {e}")

    def load_cookies(self, username: Optional[str] = None) -> bool:
        """Load session cookies from disk for specified account or active account."""
        if not self.persist_cookies or not os.path.exists(self.cookies_file_path):
            return False
        try:
            with open(self.cookies_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False

            accounts = data.get("accounts", {})
            target_user = username
            cookies_dict = None

            if target_user:
                # Look for matching account (case-insensitive)
                for acc_name, acc_data in accounts.items():
                    if acc_name.lower() == target_user.lower():
                        cookies_dict = acc_data.get("cookies", {})
                        target_user = acc_name
                        break
                # Fallback to top-level if matching
                if not cookies_dict and data.get("username", "").lower() == target_user.lower():
                    cookies_dict = data.get("cookies", {})
            else:
                # No username specified: use active_username or top-level username
                active_user = data.get("active_username") or data.get("username")
                if active_user and isinstance(accounts, dict) and active_user in accounts:
                    cookies_dict = accounts[active_user].get("cookies", {})
                    target_user = active_user
                elif "cookies" in data:
                    cookies_dict = data.get("cookies", {})
                    target_user = data.get("username")

            if cookies_dict:
                self.session.cookies.clear()
                self.session.cookies.update(requests.utils.cookiejar_from_dict(cookies_dict))
                self.logged_in_username = target_user
                return True
            return False
        except Exception:
            return False

    def clear_cookies(self, username: Optional[str] = None) -> None:
        """Clear cookies for a specific user or completely."""
        self.clear_session()
        if not self.persist_cookies or not os.path.exists(self.cookies_file_path):
            return
        try:
            with open(self.cookies_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return

            if username:
                accounts = data.get("accounts", {})
                for k in list(accounts.keys()):
                    if k.lower() == username.lower():
                        del accounts[k]
                data["accounts"] = accounts
                if data.get("active_username", "").lower() == username.lower():
                    data["active_username"] = None
                if data.get("username", "").lower() == username.lower():
                    data["cookies"] = {}
                    data["username"] = None
                with open(self.cookies_file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            else:
                os.remove(self.cookies_file_path)
        except Exception:
            pass

    def clear_session(self) -> None:
        """Clear active in-memory session tokens and cookies."""
        self.session.cookies.clear()
        self.verification_token = None
        self.last_token_problem = ""      # why the last attempt to get the token failed (for the log)
        self.oauth_bearer_token = None
        self.csrf_token = None
        self.last_log_code = ""          # reference code (GL...) of the log the last create_log made
        self.last_log_response = ""      # start of the server's answer to it (to explain an unconfirmed log)
        self._message_center_token = None
        self._session_ok_until = 0.0
        self.logged_in_username = None
        self.current_credentials = None
        self._cache_details_cache.clear()

    def clear_cache_details(self) -> None:
        """Clear cached cache details to force fresh API queries."""
        self._cache_details_cache.clear()

    def switch_account(self, username: str, password: Optional[str] = None) -> Tuple[bool, str]:
        """
        Switch active session to target username.
        Tries saved cookies for that account first. If not valid and password is provided,
        attempts fresh login.
        """
        self.clear_session()
        # 1. Try loading cached cookies for this account
        if self.load_cookies(username):
            if self.is_logged_in():
                return True, f"Session restored from saved cookies for '{username}'."
            else:
                self.clear_session()

        # 2. If not logged in and password provided, perform login
        if password:
            return self.login(username, password)

        return False, f"No active session for '{username}' and no password configured."

    # --------------------------------------------------------------------------
    # Authentication & Connection Testing
    # --------------------------------------------------------------------------

    def is_logged_in(self) -> bool:
        """Test whether current session is authenticated by fetching user profile."""
        try:
            resp = self.session.get(f"{self.BASE_URL}/account/settings/homelocation", timeout=10, allow_redirects=False)
            if resp.status_code == 200 and "signin" not in resp.url.lower():
                # Extract username if not yet known
                if not self.logged_in_username:
                    match = re.search(r'"username":\s*"([^"]+)"', resp.text)
                    if match:
                        self.logged_in_username = match.group(1)
                return True
            return False
        except Exception:
            return False

    def login(self, username: str, password: str, force_browser_fallback: bool = False) -> Tuple[bool, str]:
        """
        Authenticate with Geocaching.com.
        Tries fast direct HTTP login first. If a CAPTCHA is encountered,
        falls back to Playwright to capture cookies.
        """
        if not username or not password:
            return False, "Username and password are required to login."

        # Clear in-memory cookies to ensure /account/signin serves the unauthenticated form
        self.clear_session()
        self.current_credentials = (username, password)

        if not force_browser_fallback:
            success, msg = self._login_http(username, password)
            if success:
                self.logged_in_username = username
                self.save_cookies(username)
                return True, "Login successful via direct HTTP."
            if "captcha" not in msg.lower() and "unauthorized" not in msg.lower() and "token" not in msg.lower():
                # If error wasn't a bot challenge, report it directly
                return False, msg

        # Fallback to Playwright if HTTP login encountered bot challenge
        success, msg = self._login_playwright(username, password)
        if success:
            self.logged_in_username = username
            self.save_cookies(username)
            return True, "Login successful via browser session capture."
        return False, msg

    def _login_http(self, username: str, password: str) -> Tuple[bool, str]:
        """Perform direct HTTP POST login replicating c:geo GCLogin.java."""
        try:
            # 1. Fetch sign-in page to extract __RequestVerificationToken
            resp = self.session.get(self.SIGNIN_URL, timeout=12)
            if resp.status_code != 200:
                return False, f"Cannot load sign-in page (HTTP {resp.status_code})"

            token = self._extract_request_verification_token(resp.text)
            if not token:
                return False, "Could not find __RequestVerificationToken on signin page."

            # 2. Check for captcha
            if "g-recaptcha" in resp.text or "cf-turnstile" in resp.text:
                return False, "CAPTCHA detected on sign-in page."

            # 3. Post credentials
            payload = {
                "UsernameOrEmail": username,
                "Password": password,
                "__RequestVerificationToken": token
            }
            headers = {
                "Referer": self.SIGNIN_URL,
                "Origin": self.BASE_URL
            }

            post_resp = self.session.post(self.SIGNIN_URL, data=payload, headers=headers, timeout=15, allow_redirects=True)

            if "signup-validation-error" in post_resp.text:
                return False, "Invalid username or password."
            if "g-recaptcha" in post_resp.text or "cf-turnstile" in post_resp.text:
                return False, "CAPTCHA verification required."

            # Verify session
            if self.is_logged_in():
                return True, "Success"

            return False, "Login failed: Session cookie was not established."
        except Exception as e:
            return False, f"Network error during HTTP login: {str(e)}"

    def _login_playwright(self, username: str, password: str) -> Tuple[bool, str]:
        """Playwright fallback to solve login / Cloudflare challenges."""
        from core.browser_support import browser_unavailable_reason
        reason = browser_unavailable_reason()
        if reason:
            return False, (
                "Geocaching.com asked for a bot check (CAPTCHA) that the direct login cannot pass, "
                f"and the browser fallback is unavailable. {reason}"
            )
        from playwright.sync_api import sync_playwright

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)  # Visible window if CAPTCHA needed
                context = browser.new_context(user_agent=self.DEFAULT_USER_AGENT)
                page = context.new_page()

                page.goto(self.SIGNIN_URL, timeout=25000)
                page.wait_for_load_state("domcontentloaded")

                # Handle GDPR
                try:
                    gdpr = page.query_selector('#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll')
                    if gdpr:
                        gdpr.click()
                except Exception:
                    pass

                page.fill("#UsernameOrEmail", username)
                page.fill("#Password", password)
                page.click("#SignIn")

                # Wait for navigation away from signin
                try:
                    page.wait_for_url(lambda u: "signin" not in u.lower(), timeout=30000)
                except Exception:
                    # User might need a moment to solve captcha manually
                    time.sleep(5)

                # Check for explicit error messages if still on signin page
                if "signin" in page.url.lower():
                    err = page.query_selector('.alert-error') or page.query_selector('#signup-validation-error')
                    if err:
                        err_text = err.inner_text().strip()
                        if err_text:
                            browser.close()
                            return False, err_text

                # Extract all cookies into requests session
                cookies = context.cookies()
                for c in cookies:
                    self.session.cookies.set(c["name"], c["value"], domain=c.get("domain", ".geocaching.com"))

                browser.close()

            if self.is_logged_in():
                return True, "Success"
            return False, "Playwright completed but session is not valid."
        except Exception as e:
            return False, f"Playwright error: {str(e)}"

    SESSION_CHECK_TTL = 20.0   # seconds a positive login check is trusted
    FORCED_LOGIN_GAP = 300.0   # seconds between two logins forced by a refused request

    def ensure_valid_session(self, force: bool = False) -> bool:
        """
        Check the session and re-login if credentials are saved.
        A positive result is remembered for SESSION_CHECK_TTL seconds, so a burst of operations does not
        spend an extra HTTP request on each of them. Callers that just got a 401/403 MUST pass force=True.
        """
        if not force and time.monotonic() < self._session_ok_until:
            return True
        self._session_ok_until = 0.0
        if self.is_logged_in():
            if force and self.current_credentials and time.monotonic() - self._last_forced_login > self.FORCED_LOGIN_GAP:
                # The server refused a request although the account pages still accept the cookie: the session is only
                # half valid (seen 2026-12: "You must be signed in" from the API, no token in the cache pages) and
                # only a fresh login helps. At most once per FORCED_LOGIN_GAP, so a refusal that has another cause
                # (no permission) cannot make the app log in again and again.
                self._last_forced_login = time.monotonic()
                u, p = self.current_credentials
                if self.login(u, p)[0]:
                    self._session_ok_until = time.monotonic() + self.SESSION_CHECK_TTL
                    return True
            self._session_ok_until = time.monotonic() + self.SESSION_CHECK_TTL
            return True
        if self.current_credentials:
            u, p = self.current_credentials
            success, _ = self.login(u, p)
            if success:
                self._session_ok_until = time.monotonic() + self.SESSION_CHECK_TTL
            return success
        return False

    # --------------------------------------------------------------------------
    # Token Acquisition (Verification, OAuth Bearer, CSRF)
    # --------------------------------------------------------------------------

    def get_verification_token(self, force_refresh: bool = False, sample_gccode: Optional[str] = None) -> Optional[str]:
        """
        Get ASP.NET __RequestVerificationToken.
        Reused across requests as it remains valid for the whole login session.
        Fetches the token directly from a geocache listing page (replicates c:geo GCParser.java).
        """
        if self.verification_token and not force_refresh:
            return self.verification_token

        # the token is the same on every page of the site, so when the page of the sample cache cannot be read
        # (archived, no access, a hiccup) another one does as well
        codes = [c for c in (sample_gccode, "GC24Q85") if c]
        pages = []
        for code in dict.fromkeys(codes):
            pages += [f"{self.BASE_URL}/geocache/{code}",                      # c:geo GCParser.java:getRequestVerificationToken
                      f"{self.BASE_URL}/seek/cache_details.aspx?wp={code}"]
        pages.append(f"{self.BASE_URL}/play")

        problems = []
        for url in pages:
            try:
                resp = self.session.get(url, timeout=15)
            except Exception as e:
                problems.append(f"{url.replace(self.BASE_URL, '')}: {type(e).__name__}")
                continue
            token = self._extract_request_verification_token(resp.text) if resp.status_code == 200 else None
            if token:
                self.verification_token = token
                self.last_token_problem = ""
                return token
            problems.append(f"{url.replace(self.BASE_URL, '')}: " + (f"HTTP {resp.status_code}" if resp.status_code != 200 else "no token in the page"))
        self.last_token_problem = "; ".join(problems)
        return None

    def get_oauth_bearer_token(self, force_refresh: bool = False) -> Optional[str]:
        """
        Fetch OAuth Bearer token from /account/oauth/token as done by c:geo GCAuthAPI.java.
        """
        if self.oauth_bearer_token and time.time() < self.oauth_token_expiry and not force_refresh:
            return self.oauth_bearer_token

        try:
            resp = self.session.get(self.OAUTH_TOKEN_URL, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                token = data.get("access_token")
                expires_in = int(data.get("expires_in", 3600))
                if token:
                    self.oauth_bearer_token = token
                    self.oauth_token_expiry = time.time() + (expires_in * 0.8)
                    return token
        except Exception:
            pass
        return None

    def get_csrf_token(self, force_refresh: bool = False) -> Optional[str]:
        """
        Fetch CSRF token from /api/auth/csrf as done by c:geo GCLogAPI.java.
        """
        if self.csrf_token and not force_refresh:
            return self.csrf_token

        bearer = self.get_oauth_bearer_token()
        headers = {}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        try:
            resp = self.session.get(self.CSRF_TOKEN_URL, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                token = data.get("csrfToken")
                if token:
                    self.csrf_token = token
                    return token
        except Exception:
            pass
        return None

    @staticmethod
    def _extract_request_verification_token(html: str) -> Optional[str]:
        pattern = re.compile(r'name=["\']__RequestVerificationToken["\'][^>]*value=["\']([^"\']+)["\']', re.IGNORECASE)
        match = pattern.search(html)
        if match:
            return match.group(1)
        pattern2 = re.compile(r'value=["\']([^"\']+)["\'][^>]*name=["\']__RequestVerificationToken["\']', re.IGNORECASE)
        match2 = pattern2.search(html)
        if match2:
            return match2.group(1)
        return None

    # --------------------------------------------------------------------------
    # Coordinates API (Direct HTTP upload & check)
    # --------------------------------------------------------------------------

    def upload_coordinates(self, gc_code: str, lat: float, lon: float) -> Tuple[bool, str]:
        """
        Upload corrected coordinates for a cache to Geocaching.com.
        Replicates c:geo GCParser.java:editModifiedCoordinates.
        """
        cache_id = gc_code_to_cache_id(gc_code)
        if not cache_id:
            return False, f"Invalid GC code: {gc_code}"

        token = self.get_verification_token(sample_gccode=gc_code)
        if not token:
            return False, "Failed to acquire __RequestVerificationToken"

        headers = {
            "__RequestVerificationToken": token,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": self.BASE_URL,
            "Referer": f"{self.BASE_URL}/geocache/{gc_code}"
        }

        payload = {
            "cacheId": cache_id,
            "lat": float(lat),
            "lng": float(lon)
        }

        try:
            resp = self.session.post(self.USER_COORDS_URL, headers=headers, json=payload, timeout=15)

            if resp.status_code in [200, 204]:
                return True, f"Coordinates updated ({lat:.5f}, {lon:.5f})"

            if resp.status_code in [401, 403]:
                # Try re-authenticating and retry once
                if self.ensure_valid_session(force=True):
                    refreshed_token = self.get_verification_token(force_refresh=True, sample_gccode=gc_code)
                    if refreshed_token:
                        headers["__RequestVerificationToken"] = refreshed_token
                        resp2 = self.session.post(self.USER_COORDS_URL, headers=headers, json=payload, timeout=15)
                        if resp2.status_code in [200, 204]:
                            return True, f"Coordinates updated ({lat:.5f}, {lon:.5f})"

            return False, f"Server returned HTTP {resp.status_code}: {resp.text[:100]}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def has_modified_coordinates(self, gc_code: str) -> Optional[bool]:
        """
        Check if a cache already has user-modified coordinates on Geocaching.com.
        Returns True if already modified, False if unmodified, or None if unknown.
        """
        status = self.get_cache_user_status(gc_code)
        return status.get("is_coords_modified")

    def upload_personal_note(self, gc_code: str, note: str) -> Tuple[bool, str]:
        """
        Upload or update personal cache note for a cache on Geocaching.com.
        Replicates c:geo GCParser.java:uploadPersonalNote.
        """
        cache_id = gc_code_to_cache_id(gc_code)
        if not cache_id:
            return False, f"Invalid GC code: {gc_code}"

        token = self.get_verification_token(sample_gccode=gc_code)
        if not token:
            return False, "Failed to acquire __RequestVerificationToken"

        headers = {
            "__RequestVerificationToken": token,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": self.BASE_URL,
            "Referer": f"{self.BASE_URL}/geocache/{gc_code}"
        }

        payload = {
            "cacheId": cache_id,
            "note": note
        }

        try:
            resp = self.session.post(self.USER_NOTE_URL, headers=headers, json=payload, timeout=15)

            if resp.status_code in [200, 204]:
                try:
                    data = resp.json()
                    if data.get("success") is True or "note" in data:
                        return True, "Personal note updated"
                except Exception:
                    return True, "Personal note updated"

            if resp.status_code in [401, 403]:
                if self.ensure_valid_session(force=True):
                    refreshed_token = self.get_verification_token(force_refresh=True, sample_gccode=gc_code)
                    if refreshed_token:
                        headers["__RequestVerificationToken"] = refreshed_token
                        resp2 = self.session.post(self.USER_NOTE_URL, headers=headers, json=payload, timeout=15)
                        if resp2.status_code in [200, 204]:
                            return True, "Personal note updated"

            return False, f"Server returned HTTP {resp.status_code}: {resp.text[:100]}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def has_personal_note(self, gc_code: str) -> Optional[bool]:
        """
        Check if a cache already has a personal note on Geocaching.com.
        Returns True if note exists, False if none, or None if unknown.
        """
        status = self.get_cache_user_status(gc_code)
        return status.get("has_personal_note")

    def get_cache_user_status(self, gc_code: str) -> Dict[str, Optional[bool]]:
        """
        Fetch cache listing once and determine both modified coordinates status
        and personal cache note existence in a single HTTP request.
        Returns: {'is_coords_modified': bool|None, 'has_personal_note': bool|None,
                  'current': (lat, lon)|None - the coordinates the page shows, 'posted': (lat, lon)|None - the original ones}
        """
        status = {"is_coords_modified": None, "has_personal_note": None, "current": None, "posted": None}
        try:
            resp = self.session.get(f"{self.BASE_URL}/geocache/{gc_code}", timeout=10)
            if resp.status_code == 200:
                html_text = resp.text
                token = self._extract_request_verification_token(html_text)
                if token:
                    self.verification_token = token

                # 1. Coordinates modified check
                match_coords = re.search(r'"isUserDefined"\s*:\s*(true|false)', html_text, re.IGNORECASE)
                if match_coords:
                    status["is_coords_modified"] = (match_coords.group(1).lower() == "true")
                else:
                    status["is_coords_modified"] = False
                shown = re.search(r'<span id="uxLatLon"[^>]*>(.*?)</span>', html_text, re.DOTALL)      # as c:geo GCConstants
                current = coords_in_text(html.unescape(shown.group(1))) if shown else []
                status["current"] = current[0] if current else None
                if status["is_coords_modified"]:
                    old = re.search(r'"oldLatLngDisplay"\s*:\s*"([^"]+)"', html_text)
                    posted = coords_in_text(html.unescape(old.group(1).replace("\\u0027", "'").replace("\\u00b0", "°"))) if old else []
                    status["posted"] = posted[0] if posted else None
                else:
                    status["posted"] = status["current"]

                # 2. Personal note existence check
                match_note = re.search(r'<div id="srOnlyCacheNote"[^>]*>(.*?)</div>', html_text, re.DOTALL)
                if match_note and match_note.group(1).strip():
                    status["has_personal_note"] = True
                elif 'id="viewCacheNote"' in html_text and 'class="formatted"' in html_text:
                    status["has_personal_note"] = True
                else:
                    status["has_personal_note"] = False
        except Exception:
            pass
        return status

    # --------------------------------------------------------------------------
    # Cache Logging API (tRPC batch endpoints as in c:geo GCLogAPI.java)
    # --------------------------------------------------------------------------

    def _remember_found(self, gc_code: str, date_iso: str) -> None:
        """Record in the in-memory cache details that this cache is now logged as found."""
        entry = self._cache_details_cache.setdefault(gc_code.strip().upper(), {})
        entry.setdefault("callerSpecific", {})["found"] = date_iso

    def create_log(
        self,
        gc_code: str,
        log_type_id: int,
        date_iso: str,
        text: str,
        use_favorite_point: bool = False
    ) -> Tuple[bool, str]:
        """
        Post a new log entry via tRPC batch endpoint.
        Replicates c:geo GCLogAPI.java:createLog.
        """
        self.last_log_code = ""
        self.last_log_response = ""
        bearer = self.get_oauth_bearer_token()
        csrf = self.get_csrf_token()

        if not csrf:
            return False, "Failed to retrieve CSRF token."

        headers = {
            "CSRF-Token": csrf,
            "Content-Type": "application/json",
            "Referer": f"{self.BASE_URL}/live/geocache/{gc_code}/log"
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        # Standard tRPC batch body format
        body = {
            "0": {
                "referenceCode": gc_code,
                "body": {
                    "images": [],
                    "logDate": date_iso,
                    "logText": text,
                    "logType": log_type_id,
                    "trackables": [],
                    "geocacheReferenceCode": "",
                    "usedFavoritePoint": bool(use_favorite_point)
                }
            }
        }

        url = f"{self.TRPC_CREATE_LOG_URL}?batch=1"

        try:
            resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code in [200, 201]:
                data = resp.json()
                self.last_log_response = resp.text[:300]
                if isinstance(data, list) and len(data) > 0:
                    item = data[0]
                    if "error" in item:
                        err_msg = item["error"].get("json", {}).get("message", "Unknown API error")
                        return False, f"API error: {err_msg}"
                    result = item.get("result", {}).get("data", {})
                    log_code = result.get("logReferenceCode", "")
                    self.last_log_code = log_code
                    if log_type_id == 2:
                        self._remember_found(gc_code, date_iso)
                    return True, f"Logged successfully ({log_code})"
                if log_type_id == 2:
                    self._remember_found(gc_code, date_iso)
                return True, "Logged successfully"

            if resp.status_code in [401, 403]:
                if self.ensure_valid_session(force=True):
                    # Retry once with refreshed tokens
                    headers["CSRF-Token"] = self.get_csrf_token(force_refresh=True) or ""
                    refreshed_bearer = self.get_oauth_bearer_token(force_refresh=True)
                    if refreshed_bearer:
                        headers["Authorization"] = f"Bearer {refreshed_bearer}"
                    resp2 = self.session.post(url, headers=headers, json=body, timeout=15)
                    if resp2.status_code in [200, 201]:
                        data2 = resp2.json()
                        if isinstance(data2, list) and len(data2) > 0 and "error" not in data2[0]:
                            self.last_log_code = (data2[0].get("result", {}).get("data", {}) or {}).get("logReferenceCode", "")
                            if log_type_id == 2:
                                self._remember_found(gc_code, date_iso)
                            return True, "Logged successfully after re-auth"

            return False, f"Server returned HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as e:
            return False, f"Error posting log: {str(e)}"

    def get_user_logs_for_cache(self, gc_code: str) -> List[Dict[str, Any]]:
        """
        The authenticated user's own log(s) on a cache - NEVER somebody else's.

        A saved login session can pass the API checks while the website's HTML pages still treat it as anonymous; for
        such a session geocache.logbook ignores sp=true and returns the newest logs of ALL players, which edit/delete
        would then try to change. So entries of other authors are dropped, and when the logbook turns out to be
        anonymous the client logs in again once (if credentials are known) and asks again.
        """
        def own(entries: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], bool]:
            me = (self.logged_in_username or "").strip().casefold()
            if not me:
                return entries, False
            mine = [e for e in entries if str(e.get("author", "")).strip().casefold() == me]
            return mine, len(mine) != len(entries)

        entries = self._fetch_logbook_own(gc_code)
        mine, foreign_seen = own(entries)
        if foreign_seen and self.current_credentials:
            u, p = self.current_credentials
            ok, _msg = self.login(u, p)
            if ok:
                self._session_ok_until = time.monotonic() + self.SESSION_CHECK_TTL
                mine, _ = own(self._fetch_logbook_own(gc_code))
        return mine

    def _fetch_logbook_own(self, gc_code: str) -> List[Dict[str, Any]]:
        """
        Fetch the authenticated user's own log(s) for a specific cache.
        Replicates c:geo GCParser.getLogs(userToken, Logs.OWN).
        Returns a list of dicts:
          {
            "log_id": int,
            "log_code": str (e.g. "GL1HEHGC7"),
            "log_type_id": int (e.g. 2 for Found),
            "log_type": str (e.g. "Found it"),
            "date": str (e.g. "2026-09-30"),
            "iso_date": str (e.g. "2026-09-30T12:00:00.000Z"),
            "text": str (cleaned plain text),
            "raw_text": str (HTML)
          }
        """
        clean_code = gc_code.strip().upper()
        try:
            # 1. Fetch userToken from cache page
            listing_url = f"{self.BASE_URL}/geocache/{clean_code}?decrypt=y"
            resp = self.session.get(listing_url, timeout=12)
            if resp.status_code != 200:
                return []

            token_match = re.search(r"userToken\s*=\s*'([^']+)'", resp.text)
            if not token_match:
                return []
            user_token = token_match.group(1)

            # 2. Query geocache.logbook with sp=true (show personal/own logs)
            logbook_url = f"{self.BASE_URL}/seek/geocache.logbook"
            params = {
                "tkn": user_token,
                "idx": "1",
                "num": "50",
                "decrypt": "false",
                "sp": "true"
            }
            lb_resp = self.session.get(logbook_url, params=params, timeout=12)
            if lb_resp.status_code != 200:
                return []

            data = lb_resp.json()
            if data.get("status") != "success":
                return []

            entries = data.get("data", [])
            results = []
            for entry in entries:
                log_id = entry.get("LogID")
                if not log_id:
                    continue
                gl_code = log_id_to_gl_code(int(log_id))
                raw_text = entry.get("LogText") or ""
                # Clean HTML tags from log text
                clean_text = html.unescape(raw_text)
                clean_text = re.sub(r'</p>\s*<p[^>]*>', '\n\n', clean_text, flags=re.IGNORECASE)
                clean_text = re.sub(r'<br\s*/?>', '\n', clean_text, flags=re.IGNORECASE)
                clean_text = re.sub(r'<[^>]+>', '', clean_text).strip()

                visited = entry.get("Visited") or entry.get("Created") or ""
                parsed_date = ""
                iso_date = ""
                if visited:
                    parts = [int(p) for p in re.findall(r'\d+', visited)]
                    if len(parts) >= 3:
                        if parts[0] > 1000:
                            parsed_date = f"{parts[0]:04d}-{parts[1]:02d}-{parts[2]:02d}"
                        else:
                            parsed_date = f"{parts[2]:04d}-{parts[0]:02d}-{parts[1]:02d}"
                        iso_date = f"{parsed_date}T12:00:00.000Z"

                results.append({
                    "log_id": log_id,
                    "log_code": gl_code,
                    "log_type_id": entry.get("LogTypeID", 2),
                    "log_type": entry.get("LogType", "Found it"),
                    "date": parsed_date,
                    "iso_date": iso_date,
                    "text": clean_text,
                    "raw_text": raw_text,
                    "author": entry.get("UserName", "")
                })
            return results
        except Exception:
            return []

    def update_log(
        self,
        log_code: str,
        gc_code: str,
        log_type_id: int,
        date_iso: str,
        text: str
    ) -> Tuple[bool, str]:
        """
        Update an existing log entry via tRPC batch endpoint.
        Replicates c:geo GCLogAPI.java:editLog.
        """
        bearer = self.get_oauth_bearer_token()
        csrf = self.get_csrf_token()

        if not csrf:
            return False, "Failed to retrieve CSRF token."

        headers = {
            "CSRF-Token": csrf,
            "Content-Type": "application/json",
            "Referer": f"{self.BASE_URL}/live/geocache/{gc_code}/log/{log_code}/edit"
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        body = {
            "0": {
                "referenceCode": log_code,
                "body": {
                    "images": [],
                    "logDate": date_iso,
                    "logText": text,
                    "logType": log_type_id,
                    "trackables": [],
                    "geocacheReferenceCode": "",
                    "usedFavoritePoint": False
                }
            }
        }

        url = f"{self.TRPC_UPDATE_LOG_URL}?batch=1"

        try:
            resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code in [200, 201]:
                data = resp.json()
                if isinstance(data, list) and len(data) > 0:
                    item = data[0]
                    if "error" in item:
                        err_msg = item["error"].get("json", {}).get("message", "Unknown API error")
                        return False, f"API error: {err_msg}"
                    result = item.get("result", {}).get("data", {})
                    ref_code = result.get("logReferenceCode", log_code)
                    return True, f"Log {ref_code} updated successfully"
                return True, "Log updated successfully"

            if resp.status_code in [401, 403]:
                if self.ensure_valid_session(force=True):
                    headers["CSRF-Token"] = self.get_csrf_token(force_refresh=True) or ""
                    refreshed_bearer = self.get_oauth_bearer_token(force_refresh=True)
                    if refreshed_bearer:
                        headers["Authorization"] = f"Bearer {refreshed_bearer}"
                    resp2 = self.session.post(url, headers=headers, json=body, timeout=15)
                    if resp2.status_code in [200, 201]:
                        data2 = resp2.json()
                        if isinstance(data2, list) and len(data2) > 0 and "error" not in data2[0]:
                            return True, "Log updated successfully after re-auth"

            return False, f"Server returned HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as e:
            return False, f"Error updating log: {str(e)}"

    def delete_log(
        self,
        log_code: str,
        reason_text: str = "Deleted via GC Autologger"
    ) -> Tuple[bool, str]:
        """
        Delete an existing log entry via tRPC batch endpoint.
        Replicates c:geo GCLogAPI.java:deleteLog.
        """
        bearer = self.get_oauth_bearer_token()
        csrf = self.get_csrf_token()

        if not csrf:
            return False, "Failed to retrieve CSRF token."

        headers = {
            "CSRF-Token": csrf,
            "Content-Type": "application/json",
            "Referer": f"{self.BASE_URL}/live/log/{log_code}"
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        body = {
            "0": {
                "referenceCode": log_code,
                "reasonText": reason_text
            }
        }

        url = f"{self.TRPC_DELETE_LOG_URL}?batch=1"

        try:
            resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code in [200, 201]:
                data = resp.json()
                if isinstance(data, list) and len(data) > 0:
                    item = data[0]
                    if "error" in item:
                        err_msg = item["error"].get("json", {}).get("message", "Unknown API error")
                        return False, f"API error: {err_msg}"
                return True, f"Log {log_code} deleted successfully"

            if resp.status_code in [401, 403]:
                if self.ensure_valid_session(force=True):
                    headers["CSRF-Token"] = self.get_csrf_token(force_refresh=True) or ""
                    refreshed_bearer = self.get_oauth_bearer_token(force_refresh=True)
                    if refreshed_bearer:
                        headers["Authorization"] = f"Bearer {refreshed_bearer}"
                    resp2 = self.session.post(url, headers=headers, json=body, timeout=15)
                    if resp2.status_code in [200, 201]:
                        data2 = resp2.json()
                        if isinstance(data2, list) and len(data2) > 0 and "error" not in data2[0]:
                            return True, "Log deleted successfully after re-auth"

            return False, f"Server returned HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as e:
            return False, f"Error deleting log: {str(e)}"

    def get_cache_details(self, gc_code: str, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        Fetch basic cache metadata (found status, cache type, etc.) with in-memory caching.
        """
        code = gc_code.strip().upper()
        if not force_refresh and code in self._cache_details_cache:
            return self._cache_details_cache[code]

        try:
            bearer = self.get_oauth_bearer_token()
            headers = {"Accept": "application/json"}
            if bearer:
                headers["Authorization"] = f"Bearer {bearer}"
            api_url = f"{self.API_PROXY_URL}/web/v1/geocache/{code}"
            resp = self.session.get(api_url, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict):
                    self._cache_details_cache[code] = data
                    return data
        except Exception:
            pass
        return None

    def is_cache_found(self, gc_code: str) -> Tuple[bool, Optional[str]]:
        """
        Check if the authenticated user has already logged this cache as 'Found it'.
        Returns (True, "YYYY-MM-DD") if found, or (False, None) if not found.
        """
        data = self.get_cache_details(gc_code)
        if data:
            found_dt = data.get("callerSpecific", {}).get("found")
            if found_dt:
                return True, str(found_dt).split("T")[0]
        return False, None

    @staticmethod
    def _type_info(data: Dict[str, Any]) -> Tuple[Optional[int], str]:
        """(type id, lower-case type name) from cache details. The API sends `geocacheType` either as a plain id,
        as a name, or as an object {"id": 137, "name": "Earthcache"}; older answers also had a `typeName` field."""
        raw = data.get("geocacheType")
        type_id: Optional[int] = None
        name = str(data.get("typeName") or "")
        if isinstance(raw, dict):
            if str(raw.get("id", "")).strip().isdigit():
                type_id = int(raw["id"])
            name = str(raw.get("name") or name)
        elif isinstance(raw, int) and not isinstance(raw, bool):
            type_id = raw
        elif isinstance(raw, str) and raw.strip():
            if raw.strip().isdigit():
                type_id = int(raw.strip())
            else:
                name = raw
        return type_id, name.lower()

    def is_virtual_cache(self, gc_code: str) -> bool:
        """Check if cache is a Virtual Cache (type 4) or Locationless (type 12)."""
        data = self.get_cache_details(gc_code)
        if not data:
            return False
        type_id, type_name = self._type_info(data)
        if type_id in [4, 12] or "virtual" in type_name or "locationless" in type_name:
            return True
        return False

    def is_earth_cache(self, gc_code: str) -> bool:
        """Check if cache is an EarthCache (type 137)."""
        data = self.get_cache_details(gc_code)
        if not data:
            return False
        type_id, type_name = self._type_info(data)
        if type_id == 137 or "earthcache" in type_name or "earth cache" in type_name:
            return True
        return False

    def is_event_cache(self, gc_code: str) -> bool:
        """Check if cache is any event type (Event, Mega, Giga, CITO, Celebration, Block Party, Maze)."""
        data = self.get_cache_details(gc_code)
        if not data:
            return False
        type_id, type_name = self._type_info(data)
        if type_id in [6, 13, 453, 7005, 3653, 3774, 4738, 1304]:
            return True
        event_keywords = ["event", "cito", "celebration", "block party", "gps exhibit", "gps adventure"]
        return any(k in type_name for k in event_keywords)

    def is_webcam_cache(self, gc_code: str) -> bool:
        """Check if cache is a Webcam Cache (type 11)."""
        data = self.get_cache_details(gc_code)
        if not data:
            return False
        type_id, type_name = self._type_info(data)
        if type_id == 11 or "webcam" in type_name:
            return True
        return False

    def is_cache_filtered(self, gc_code: str, filters: Optional[Any] = None) -> bool:
        """True if the cache's type (looked up on Geocaching.com) is excluded by `filters` (a FilterConfig)."""
        if filters is None or not filters.has_any_enabled:
            return False
        data = self.get_cache_details(gc_code)
        if not data:
            return False
        type_id, type_name = self._type_info(data)
        return filters.is_excluded(type_id, type_name)

    def get_user_logs_for_date(self, username: str, start_iso: str, end_iso: Optional[str] = None) -> Set[str]:
        """Fetch all GC codes logged as found by username on specific date or date range."""
        if not end_iso:
            end_iso = start_iso
        s_iso = min(start_iso, end_iso)
        e_iso = max(start_iso, end_iso)
        try:
            url = f"{self.API_PROXY_URL}/web/search/v2"
            bearer = self.get_oauth_bearer_token()
            headers = {"Accept": "application/json"}
            if bearer:
                headers["Authorization"] = f"Bearer {bearer}"

            skip = 0
            take = 200
            codes: Set[str] = set()
            max_pages = 25

            for _ in range(max_pages):
                params = {
                    "fb": username,
                    "sort": "foundDate",
                    "asc": "false",
                    "sa": "1",
                    "skip": str(skip),
                    "take": str(take),
                    "app": "cgeo"
                }
                resp = self.session.get(url, headers=headers, params=params, timeout=12)
                if resp.status_code != 200:
                    break
                data = resp.json()
                results = data.get("results", [])
                if not results:
                    break

                passed_target = False
                for item in results:
                    lfd = item.get("lastFoundDate")
                    if lfd:
                        date_part = lfd.split("T")[0]
                        if s_iso <= date_part <= e_iso:
                            c = item.get("code")
                            if c:
                                codes.add(c.upper())
                        elif date_part < s_iso:
                            passed_target = True
                            break

                if passed_target:
                    break

                skip += take

            return codes
        except Exception:
            pass
        return set()

    IGNORE_PAGE_SIZE = 500

    def get_ignore_list_ref(self) -> Optional[str]:
        """Reference code of the account's Ignore List (a list of type "il", e.g. 'ILC5R8F'); None for Basic members."""
        if getattr(self, "_ignore_list_ref", None):
            return self._ignore_list_ref
        try:
            headers = {"Accept": "application/json"}
            bearer = self.get_oauth_bearer_token()
            if bearer:
                headers["Authorization"] = f"Bearer {bearer}"
            resp = self.session.get(f"{self.BASE_URL}/api/proxy/web/v1/lists?skip=0&take=10&type=il", headers=headers, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                items = data if isinstance(data, list) else (data.get("data") or [])
                if items and items[0].get("referenceCode"):
                    self._ignore_list_ref = str(items[0]["referenceCode"]).upper()
                    return self._ignore_list_ref
        except Exception:
            pass
        return None

    def get_ignored_cache_codes(self) -> set:
        """
        GC codes currently on the user's Ignore List - ALL of them, however long the list is.

        The web page /plan/lists/ignored only shows the first 500 (sorted by name), so the list is read through
        the list API page by page. After the call `ignored_list_complete` says whether the answer is the whole list
        (False when the request failed or the server reported more caches than were read) and `ignored_list_total`
        holds the number the server reported (None if unknown). Callers must not conclude "not on the list" from a
        code missing in an incomplete answer.
        """
        self.ignored_list_complete = False
        self.ignored_list_total = None
        codes: set = set()

        ref = self.get_ignore_list_ref()
        if ref:
            try:
                headers = {"Accept": "application/json"}
                bearer = self.get_oauth_bearer_token()
                if bearer:
                    headers["Authorization"] = f"Bearer {bearer}"
                skip, take = 0, self.IGNORE_PAGE_SIZE
                while True:
                    resp = self.session.get(
                        f"{self.BASE_URL}/api/proxy/web/v1/lists/{ref}/geocaches?skip={skip}&take={take}",
                        headers=headers, timeout=20)
                    if resp.status_code != 200:
                        break
                    data = resp.json()
                    items = data.get("data") or []
                    total = data.get("total")
                    self.ignored_list_total = total if isinstance(total, int) else self.ignored_list_total
                    codes.update(str(g["referenceCode"]).upper() for g in items if g.get("referenceCode"))
                    skip += take
                    if not items or len(items) < take or (isinstance(total, int) and skip >= total):
                        self.ignored_list_complete = True
                        break
                if self.ignored_list_complete:
                    if self.ignored_list_total is None:
                        self.ignored_list_total = len(codes)
                    return codes
            except Exception:
                pass

        # Fallback: the first page (at most 500 caches) of /plan/lists/ignored
        try:
            resp = self.session.get(f"{self.BASE_URL}/plan/lists/ignored", timeout=12)
            if resp.status_code == 200:
                match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text)
                if match:
                    data = json.loads(match.group(1))
                    page_props = data.get("props", {}).get("pageProps", {})
                    geo = page_props.get("geocaches", {})
                    page_codes = {g.get("referenceCode").upper() for g in geo.get("data", []) if g.get("referenceCode")}
                    total = geo.get("total")
                    self.ignored_list_total = total if isinstance(total, int) else None
                    self.ignored_list_complete = isinstance(total, int) and len(page_codes) >= total
                    return page_codes
        except Exception:
            pass
        return codes

    def _open_ignore_page(self, gc_code: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Open the (un)ignore confirmation page of a cache (shared by ignore_cache / unignore_cache).
        Returns (page_info, None) or (None, error_message). page_info holds the page url, its
        ASP.NET form fields, the confirm button value and whether the cache is currently ignored.
        """
        listing_resp = self.session.get(f"{self.BASE_URL}/geocache/{gc_code}", timeout=12)
        if listing_resp.status_code != 200:
            return None, f"Could not open cache page ({listing_resp.status_code})"
        text = listing_resp.text

        # Find ignore link or GUID from listing HTML
        guid = None
        wpt_type_id = "2"
        # 1. ignore link (handles &amp; and &)   2. data-geocache-guid   3. bookmark "mark" link
        link_match = re.search(r'bookmarks/ignore\.aspx\?guid=([a-f0-9\-]+)(?:&(?:amp;)?WptTypeID=(\d+))?', text, re.IGNORECASE)
        if link_match:
            guid, wpt = link_match.group(1), link_match.group(2)
            wpt_type_id = wpt or wpt_type_id
        else:
            root_guid = re.search(r'data-geocache-guid="([a-f0-9\-]+)"', text)
            if root_guid:
                guid = root_guid.group(1)
                wpt_match = re.search(r'data-wpt-type-id="(\d+)"', text)
                if wpt_match:
                    wpt_type_id = wpt_match.group(1)
            else:
                mark_match = re.search(r'bookmarks/mark\.aspx\?guid=([a-f0-9\-]+)(?:&(?:amp;)?WptTypeID=(\d+))?', text, re.IGNORECASE)
                if mark_match:
                    guid, wpt = mark_match.group(1), mark_match.group(2)
                    wpt_type_id = wpt or wpt_type_id

        if not guid:
            if "premium-feature" in text and "Ignore" in text:
                return None, "Ignore list is a Premium Member feature."
            return None, "Ignore link not found on cache page."

        ignore_url = f"{self.BASE_URL}/bookmarks/ignore.aspx?guid={guid}&WptTypeID={wpt_type_id}"
        page_resp = self.session.get(ignore_url, timeout=12)
        if page_resp.status_code != 200:
            return None, f"Could not open ignore confirmation page ({page_resp.status_code})"
        page = page_resp.text
        if "payments.geocaching.com" in page_resp.url or 'name="ctl00$ContentBody$btnYes"' not in page:
            # e.g. redirected to "Become a Premium Member": the legacy pages see a half-expired session as anonymous
            return None, self.SESSION_STALE_MESSAGE

        def _field(pattern: str) -> str:
            m = re.search(pattern, page)
            return m.group(1) if m else ""

        btn_yes = re.search(r'name="ctl00\$ContentBody\$btnYes"\s+value="([^"]+)"', page)
        btn_value = html.unescape(btn_yes.group(1)) if btn_yes else ""

        # When the cache is already ignored, btnYes is a toggle to restore it ("Ano, chci to obnovit" /
        # "Yes, un-ignore it") and the heading says "je zařazen do seznam..." instead of "přidat ... do seznamu".
        is_unignore_button = any(w in btn_value.lower() for w in ["obnovit", "un-ignore", "unignore", "restore"])
        lowered = page.lower()
        is_listed = is_unignore_button or "je zařazen do" in lowered or "currently on your ignore list" in lowered

        return {
            "url": ignore_url,
            "btn_value": btn_value,
            "is_listed": is_listed,
            "viewstate": _field(r'id="__VIEWSTATE"\s+value="([^"]+)"'),
            "viewstate_generator": _field(r'id="__VIEWSTATEGENERATOR"\s+value="([^"]+)"'),
            "event_validation": _field(r'id="__EVENTVALIDATION"\s+value="([^"]+)"'),
            "verification_token": self._extract_request_verification_token(page) or "",
        }, None

    def _open_ignore_page_relogin(self, gc_code: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """_open_ignore_page; when the page is not recognised, log in again once (if credentials are known) and retry."""
        info, err = self._open_ignore_page(gc_code)
        if err == self.SESSION_STALE_MESSAGE and self.current_credentials:
            u, p = self.current_credentials
            ok, _msg = self.login(u, p)
            if ok:
                self.verification_token = None
                info, err = self._open_ignore_page(gc_code)
        return info, err

    def _submit_ignore_form(self, info: Dict[str, Any], btn_value: str, fallback_token: str = "") -> "requests.Response":
        post_data = {
            "__EVENTTARGET": "",
            "__EVENTARGUMENT": "",
            "__VIEWSTATE": info["viewstate"],
            "__VIEWSTATEGENERATOR": info["viewstate_generator"],
            "__EVENTVALIDATION": info["event_validation"],
            "__RequestVerificationToken": info["verification_token"] or fallback_token or "",
            "ctl00$ContentBody$btnYes": btn_value,
            "returnUrl": ""
        }
        headers = {"Referer": info["url"], "Origin": self.BASE_URL}
        return self.session.post(info["url"], data=post_data, headers=headers, timeout=12)

    def ignore_cache(self, gc_code: str) -> Tuple[bool, str]:
        """
        Add cache to ignore list.
        Replicates c:geo GCParser.java:ignoreCache.
        """
        token = self.get_verification_token()
        try:
            info, err = self._open_ignore_page_relogin(gc_code)
            if err:
                return False, err
            if info["is_listed"]:
                return True, "Already on Ignore list"

            confirm_resp = self._submit_ignore_form(info, info["btn_value"] or "Yes. Ignore it.", token or "")
            if confirm_resp.status_code == 200:
                return True, "Added to Ignore list"
            return False, f"Ignore failed (HTTP {confirm_resp.status_code})"
        except Exception as e:
            return False, f"Error ignoring cache: {str(e)}"

    def unignore_cache(self, gc_code: str) -> Tuple[bool, str]:
        """
        Remove cache from ignore list (un-ignore).
        """
        token = self.get_verification_token()
        try:
            info, err = self._open_ignore_page_relogin(gc_code)
            if err:
                # keep the un-ignore wording for the missing-link case
                if err == "Ignore link not found on cache page." or err.startswith("Ignore list is a Premium"):
                    return False, "Ignore/Un-ignore link not found on cache page."
                return False, err
            # If it's not on the ignore list, it's already un-ignored
            if not info["is_listed"]:
                return True, "Cache is not on Ignore list (already un-ignored)"

            confirm_resp = self._submit_ignore_form(info, info["btn_value"] or "Yes, un-ignore it.", token or "")
            if confirm_resp.status_code == 200:
                return True, "Removed from Ignore list (un-ignored)"
            return False, f"Un-ignore failed (HTTP {confirm_resp.status_code})"
        except Exception as e:
            return False, f"Error un-ignoring cache: {str(e)}"

    @staticmethod
    def extract_list_reference_code(url_or_code: str) -> Optional[str]:
        """
        Extract list reference code (e.g. 'BMDQMZP') from raw code or URL.
        Examples:
          - 'https://www.geocaching.com/plan/lists/BMDQMZP' -> 'BMDQMZP'
          - 'https://geocaching.com/plan/lists/BMDQMZP/' -> 'BMDQMZP'
          - 'BMDQMZP' -> 'BMDQMZP'
        """
        if not url_or_code:
            return None
        clean = url_or_code.strip()
        match = re.search(r'(?:lists/|^)([A-Za-z0-9]+)(?:[/?#]|$)', clean)
        if match:
            return match.group(1).upper()
        return None

    def get_user_lists(self) -> List[Dict[str, Any]]:
        """
        Fetch all bookmark lists for the logged-in user.
        Returns list of dicts: [{'referenceCode': str, 'name': str, 'count': int}, ...]
        """
        results: List[Dict[str, Any]] = []
        bearer = self.get_oauth_bearer_token()
        headers = {"Accept": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        # 1. Try web proxy API
        try:
            url = f"{self.BASE_URL}/api/proxy/web/v1/lists?skip=0&take=100&type=bm"
            resp = self.session.get(url, headers=headers, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                items = data if isinstance(data, list) else (data.get("data") or data.get("items") or [])
                for it in items:
                    ref = it.get("referenceCode") or it.get("id") or ""
                    name = it.get("name") or it.get("title") or "Unnamed list"
                    count = it.get("count") or it.get("itemCount") or it.get("totalItems") or 0
                    if ref:
                        results.append({
                            "referenceCode": str(ref).upper(),
                            "name": str(name),
                            "count": int(count)
                        })
                if results:
                    return results
        except Exception:
            pass

        # 2. Fallback: parse /plan/lists __NEXT_DATA__
        try:
            resp = self.session.get(f"{self.BASE_URL}/plan/lists", timeout=12)
            if resp.status_code == 200:
                match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text)
                if match:
                    data = json.loads(match.group(1))
                    page_props = data.get("props", {}).get("pageProps", {})
                    raw_lists = page_props.get("lists") or page_props.get("userLists") or []
                    if isinstance(raw_lists, dict):
                        raw_lists = raw_lists.get("data") or raw_lists.get("items") or []
                    for it in raw_lists:
                        ref = it.get("referenceCode") or it.get("id") or ""
                        name = it.get("name") or it.get("title") or "Unnamed list"
                        count = it.get("count") or it.get("itemCount") or 0
                        if ref:
                            results.append({
                                "referenceCode": str(ref).upper(),
                                "name": str(name),
                                "count": int(count)
                            })
        except Exception:
            pass

        return results

    def get_list_geocaches(self, list_ref_or_url: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Fetch all geocaches in a list by its reference code or URL.
        Returns (list_of_geocache_dicts, list_name), where each dict contains:
        {'referenceCode': 'GC...', 'name': '...', 'geocacheType': ...}
        """
        ref_code = self.extract_list_reference_code(list_ref_or_url)
        if not ref_code:
            return [], None

        bearer = self.get_oauth_bearer_token()
        headers = {"Accept": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        geocaches: List[Dict[str, Any]] = []
        list_name: Optional[str] = None

        # 1. Try web proxy API
        try:
            skip = 0
            take = 500
            while True:
                url = f"{self.BASE_URL}/api/proxy/web/v1/lists/{ref_code}/geocaches?skip={skip}&take={take}"
                resp = self.session.get(url, headers=headers, timeout=15)
                if resp.status_code != 200:
                    break
                data = resp.json()
                items = data if isinstance(data, list) else (data.get("data") or data.get("items") or [])
                if not items:
                    break
                for it in items:
                    c_code = it.get("referenceCode") or it.get("gccode")
                    if c_code:
                        geocaches.append({
                            "referenceCode": str(c_code).upper(),
                            "name": it.get("name") or "",
                            "geocacheType": it.get("geocacheType") or it.get("type") or ""
                        })
                total = data.get("total") if isinstance(data, dict) else len(items)
                skip += take
                if skip >= total or len(items) < take:
                    break

            if geocaches:
                return geocaches, list_name
        except Exception:
            pass

        # 2. Fallback: fetch HTML page /plan/lists/{ref_code} and parse __NEXT_DATA__
        try:
            resp = self.session.get(f"{self.BASE_URL}/plan/lists/{ref_code}", timeout=15)
            if resp.status_code == 200:
                match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text)
                if match:
                    data = json.loads(match.group(1))
                    page_props = data.get("props", {}).get("pageProps", {})
                    list_details = page_props.get("listDetails") or page_props.get("list") or {}
                    if isinstance(list_details, dict):
                        list_name = list_details.get("name") or list_details.get("title")
                    raw_items = page_props.get("geocaches", {}).get("data", [])
                    for it in raw_items:
                        c_code = it.get("referenceCode") or it.get("gccode")
                        if c_code:
                            geocaches.append({
                                "referenceCode": str(c_code).upper(),
                                "name": it.get("name") or "",
                                "geocacheType": it.get("geocacheType") or it.get("type") or ""
                            })
        except Exception:
            pass

        return geocaches, list_name

    TRPC_LIST_REMOVE_URL = "https://www.geocaching.com/api/live/v1/trpc/web.lists.bulkDeleteGeocaches"

    TRPC_LIST_ADD_URL = "https://www.geocaching.com/api/live/v1/trpc/web.lists.bulkAddGeocaches"

    def add_cache_to_list(self, list_ref: str, gc_code: str) -> Tuple[bool, str]:
        """
        Add a geocache to one of your Bookmark lists (what "Add to list" does on the website): tRPC
        web.lists.bulkAddGeocaches, the mirror of bulkDeleteGeocaches. The call was read from the website's own
        JavaScript; a cache that is already on the list is not an error.
        """
        ref_code = self.extract_list_reference_code(list_ref)
        if not ref_code:
            return False, "Invalid list reference code"
        clean_code = gc_code.strip().upper()
        csrf = self.get_csrf_token()
        if not csrf:
            return False, "Failed to retrieve CSRF token."
        bearer = self.get_oauth_bearer_token()
        headers = {
            "CSRF-Token": csrf,
            "Content-Type": "application/json",
            "Referer": f"{self.BASE_URL}/plan/lists/{ref_code}",
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        body = {"0": {"listReferenceCode": ref_code, "referenceCodes": [clean_code]}}
        url = f"{self.TRPC_LIST_ADD_URL}?batch=1"
        try:
            resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code in (401, 403) and self.ensure_valid_session(force=True):
                headers["CSRF-Token"] = self.get_csrf_token(force_refresh=True) or csrf
                refreshed = self.get_oauth_bearer_token(force_refresh=True)
                if refreshed:
                    headers["Authorization"] = f"Bearer {refreshed}"
                resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code in (200, 201):
                data = resp.json()
                item = data[0] if isinstance(data, list) and data else {}
                if "error" in item:
                    message = str((item["error"] or {}).get("message", "unknown"))
                    if "already" in message.lower() or "duplicate" in message.lower() or "exist" in message.lower():
                        return True, f"{clean_code} was already in list {ref_code}"
                    return False, f"API error: {message}"
                return True, f"Added {clean_code} to list {ref_code}"
            if resp.status_code == 409:
                return True, f"{clean_code} was already in list {ref_code}"
            if resp.status_code == 401 and "UNAUTHORIZED" in resp.text:
                return False, "Geocaching.com refused (401): changing bookmark lists needs a Premium membership."
            return False, f"HTTP {resp.status_code}: {resp.text[:100]}"
        except Exception as e:
            return False, f"Error adding {clean_code} to list: {e}"

    LIST_PREMIUM_MESSAGE = ("Geocaching.com refused to create the list (401). Creating your own bookmark lists needs a "
                            "Premium membership - this account is a Basic member.")
    TRPC_LIST_CREATE_URL = "https://www.geocaching.com/api/live/v1/trpc/web.lists.create"

    def create_list(self, name: str) -> Tuple[bool, str, Optional[str]]:
        """
        Create a new (empty) Bookmark list - what "New list" does on the website: tRPC web.lists.create with the type
        code "bm" (the call was read from the website's own JavaScript). Returns (ok, message, reference code).
        """
        name = name.strip()[:150]
        if not name:
            return False, "The list needs a name.", None
        csrf = self.get_csrf_token()
        if not csrf:
            return False, "Failed to retrieve CSRF token.", None
        bearer = self.get_oauth_bearer_token()
        headers = {"CSRF-Token": csrf, "Content-Type": "application/json", "Referer": f"{self.BASE_URL}/plan/lists"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        body = {"0": {"name": name, "type": {"code": "bm"}}}
        url = f"{self.TRPC_LIST_CREATE_URL}?batch=1"
        try:
            resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code in (401, 403) and self.ensure_valid_session(force=True):
                headers["CSRF-Token"] = self.get_csrf_token(force_refresh=True) or csrf
                refreshed = self.get_oauth_bearer_token(force_refresh=True)
                if refreshed:
                    headers["Authorization"] = f"Bearer {refreshed}"
                resp = self.session.post(url, headers=headers, json=body, timeout=15)
            if resp.status_code == 401 and "UNAUTHORIZED" in resp.text:
                return False, self.LIST_PREMIUM_MESSAGE, None
            if resp.status_code not in (200, 201):
                return False, f"HTTP {resp.status_code}: {resp.text[:100]}", None
            data = resp.json()
            item = data[0] if isinstance(data, list) and data else {}
            if "error" in item:
                return False, f"API error: {(item['error'] or {}).get('message', 'unknown')}", None
            created = (item.get("result", {}).get("data", {}) or {})
            ref = created.get("referenceCode") or (created.get("json") or {}).get("referenceCode")
            if not ref:                                   # the answer has an unexpected shape: find the new list by name
                found = self.find_list_by_name(name)
                ref = found["referenceCode"] if found else None
            if not ref:
                return False, "The list was probably created, but its code could not be read.", None
            return True, f"Created list {name} ({str(ref).upper()})", str(ref).upper()
        except Exception as e:
            return False, f"Error creating the list: {e}", None

    def find_list_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """One of your Bookmark lists by its name (case and surrounding spaces ignored), or None."""
        wanted = name.strip().casefold()
        if not wanted:
            return None
        for item in self.get_user_lists():
            if str(item.get("name", "")).strip().casefold() == wanted:
                return item
        return None

    def remove_cache_from_list(self, list_ref: str, gc_code: str) -> Tuple[bool, str]:
        """
        Remove a geocache from one of your Bookmark lists (what "Delete from list" does on the website).
        tRPC web.lists.bulkDeleteGeocaches (the old DELETE /api/proxy/web/v1/lists/{ref}/geocaches/{code} answers HTTP 405).
        """
        ref_code = self.extract_list_reference_code(list_ref)
        if not ref_code:
            return False, "Invalid list reference code"

        clean_code = gc_code.strip().upper()
        csrf = self.get_csrf_token()
        if not csrf:
            return False, "Failed to retrieve CSRF token."
        bearer = self.get_oauth_bearer_token()
        headers = {
            "CSRF-Token": csrf,
            "Content-Type": "application/json",
            "Referer": f"{self.BASE_URL}/plan/lists/{ref_code}",
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        body = {"0": {"listReferenceCode": ref_code, "referenceCodes": [clean_code]}}

        try:
            resp = self.session.post(f"{self.TRPC_LIST_REMOVE_URL}?batch=1", headers=headers, json=body, timeout=15)
            if resp.status_code in (401, 403) and self.ensure_valid_session(force=True):
                headers["CSRF-Token"] = self.get_csrf_token(force_refresh=True) or csrf
                refreshed = self.get_oauth_bearer_token(force_refresh=True)
                if refreshed:
                    headers["Authorization"] = f"Bearer {refreshed}"
                resp = self.session.post(f"{self.TRPC_LIST_REMOVE_URL}?batch=1", headers=headers, json=body, timeout=15)
            if resp.status_code in (200, 201):
                data = resp.json()
                item = data[0] if isinstance(data, list) and data else {}
                if "error" in item:
                    return False, f"API error: {item['error'].get('message', 'unknown')}"
                count = (item.get("result", {}).get("data", {}) or {}).get("count")
                if count == 0:
                    return True, f"{clean_code} was not in list {ref_code}"
                return True, f"Removed {clean_code} from list {ref_code}"
            return False, f"HTTP {resp.status_code}: {resp.text[:100]}"
        except Exception as e:
            return False, f"Error removing {clean_code} from list: {e}"

    # --------------------------------------------------------------------------
    # Log Drafts (Concepts) Management
    # --------------------------------------------------------------------------

    def get_log_drafts(self) -> Tuple[bool, List[Dict[str, Any]], str]:
        """
        Fetch all pending log drafts (concepts) for the authenticated user from Web Proxy API.
        Returns: (success, drafts_list, message)
        Each draft dict contains:
        {
            "referenceCode": "LD...",
            "geocacheCode": "GC...",
            "geocacheName": "...",
            "loggedDate": "2026-11-08T14:30:00",
            "logType": "Found it",
            "logTypeId": 2,
            "note": "..."
        }
        """
        if not self.ensure_valid_session():
            return False, [], "Session is invalid. Please log in first."

        bearer = self.get_oauth_bearer_token()
        headers = {
            "Accept": "application/json",
            "User-Agent": self.DEFAULT_USER_AGENT,
            "Referer": f"{self.BASE_URL}/account/drafts"
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        all_drafts: List[Dict[str, Any]] = []
        skip = 0
        take = 100

        try:
            while True:
                url = f"{self.BASE_URL}/api/proxy/web/v1/logdrafts?skip={skip}&take={take}"
                resp = self.session.get(url, headers=headers, timeout=15)
                if resp.status_code == 401:
                    self.oauth_bearer_token = None
                    bearer = self.get_oauth_bearer_token()
                    if bearer:
                        headers["Authorization"] = f"Bearer {bearer}"
                        resp = self.session.get(url, headers=headers, timeout=15)

                if resp.status_code != 200:
                    return False, all_drafts, f"HTTP {resp.status_code}: {resp.text[:100]}"

                data = resp.json()
                items = data.get("data") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                total = data.get("total", len(items)) if isinstance(data, dict) else len(items)

                for it in items:
                    ref = it.get("referenceCode") or ""
                    geocache = it.get("geocache") or {}
                    gccode = (geocache.get("referenceCode") or it.get("geocacheCode") or "").upper()
                    date_str = it.get("dateLoggedGeocacheTime") or it.get("dateLoggedUtc") or it.get("loggedDate") or ""

                    log_type_info = it.get("geocacheLogType") or {}
                    log_type_id = it.get("logTypeId") or (log_type_info.get("id") if isinstance(log_type_info, dict) else it.get("logType"))
                    log_type_name = log_type_info.get("name") if isinstance(log_type_info, dict) else ""
                    if not log_type_name:
                        log_type_name = "Found it" if log_type_id == 2 else ("Didn't find it" if log_type_id == 3 else "Write note")

                    note = it.get("note") or it.get("notePreview") or ""
                    cache_name = geocache.get("name") or it.get("geocacheName") or gccode
                    cache_type_info = geocache.get("geocacheType") or {}
                    cache_type_id = cache_type_info.get("id") if isinstance(cache_type_info, dict) else None
                    cache_type_name = cache_type_info.get("name") if isinstance(cache_type_info, dict) else ""

                    if ref and gccode:
                        all_drafts.append({
                            "referenceCode": ref,
                            "geocacheCode": gccode,
                            "geocacheName": cache_name,
                            "loggedDate": date_str,
                            "logType": log_type_name,
                            "logTypeId": log_type_id,
                            "note": note,
                            "geocacheTypeId": cache_type_id,
                            "geocacheTypeName": cache_type_name,
                            "useFavoritePoint": it.get("useFavoritePoint", False),
                            "imageCount": it.get("imageCount"),
                        })

                skip += len(items)
                if len(items) == 0 or skip >= total:
                    break

            return True, all_drafts, f"Found {len(all_drafts)} draft(s)"
        except Exception as e:
            return False, all_drafts, f"Error fetching drafts: {e}"

    def get_log_draft_detail(self, reference_code: str) -> Tuple[bool, Dict[str, Any], str]:
        """One draft with its full text (the list only carries a preview). Returns (success, raw draft json, message)."""
        if not self.ensure_valid_session():
            return False, {}, "Session is invalid. Please log in first."
        headers = {"Accept": "application/json", "User-Agent": self.DEFAULT_USER_AGENT,
                   "Referer": f"{self.BASE_URL}/account/drafts"}
        bearer = self.get_oauth_bearer_token()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            resp = self.session.get(f"{self.BASE_URL}/api/proxy/web/v1/logdrafts/{reference_code.strip()}",
                                    headers=headers, timeout=15)
            if resp.status_code != 200:
                return False, {}, f"HTTP {resp.status_code}: {resp.text[:100]}"
            return True, resp.json(), "ok"
        except Exception as e:
            return False, {}, f"Error reading the draft {reference_code}: {e}"

    def delete_log_draft(self, reference_code: str) -> Tuple[bool, str]:
        """Delete a log draft of the authenticated account. Returns (success, message)."""
        if not self.ensure_valid_session():
            return False, "Session is invalid. Please log in first."
        headers = {"Accept": "application/json", "User-Agent": self.DEFAULT_USER_AGENT,
                   "Referer": f"{self.BASE_URL}/account/drafts"}
        bearer = self.get_oauth_bearer_token()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        csrf = self.get_csrf_token()
        if csrf:
            headers["X-Csrf-Token"] = csrf
        try:
            resp = self.session.delete(f"{self.BASE_URL}/api/proxy/web/v1/logdrafts/{reference_code.strip()}",
                                       headers=headers, timeout=15)
            if resp.status_code in (200, 202, 204):
                return True, f"Draft {reference_code} deleted"
            return False, f"HTTP {resp.status_code}: {resp.text[:100]}"
        except Exception as e:
            return False, f"Error deleting the draft {reference_code}: {e}"

    def promote_log_draft(self, reference_code: str) -> Tuple[bool, str]:
        """
        Promote a log draft into an official geocache log on Geocaching.com.
        Endpoint: POST /api/proxy/web/v1/logdrafts/{reference_code}/promote
        Returns: (success, message)
        """
        if not self.ensure_valid_session():
            return False, "Session is invalid. Please log in first."

        clean_ref = reference_code.strip()
        bearer = self.get_oauth_bearer_token()
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": self.DEFAULT_USER_AGENT,
            "Referer": f"{self.BASE_URL}/account/drafts"
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"

        csrf = self.get_csrf_token()
        if csrf:
            headers["X-Csrf-Token"] = csrf

        try:
            url = f"{self.BASE_URL}/api/proxy/web/v1/logdrafts/{clean_ref}/promote"
            resp = self.session.post(url, headers=headers, json={}, timeout=15)
            if resp.status_code == 401:
                self.oauth_bearer_token = None
                bearer = self.get_oauth_bearer_token()
                if bearer:
                    headers["Authorization"] = f"Bearer {bearer}"
                    resp = self.session.post(url, headers=headers, json={}, timeout=15)

            if resp.status_code in (200, 201, 204):
                return True, f"Draft {clean_ref} promoted successfully"
            if resp.status_code == 404 and not resp.text.strip():
                # An empty 404 means the route itself no longer exists (the website has no "promote" call any more)
                return self._publish_draft_as_log(clean_ref, headers)
            return False, f"HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as e:
            return False, f"Error promoting draft {clean_ref}: {e}"

    def _publish_draft_as_log(self, reference_code: str, headers: Dict[str, str]) -> Tuple[bool, str]:
        """
        Publish a draft by posting its content as a normal log and then removing the draft (what promoting did).
        Drafts with photos are refused: the photos cannot be copied, so they must be published in the app / website.
        """
        draft_url = f"{self.BASE_URL}/api/proxy/web/v1/logdrafts/{reference_code}"
        resp = self.session.get(draft_url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return False, f"Could not read the draft (HTTP {resp.status_code}): {resp.text[:100]}"
        d = resp.json()
        if int(d.get("imageCount") or 0) > 0:
            return False, (f"The draft has {d.get('imageCount')} photo(s); the app cannot copy photos into a log, "
                           f"publish this draft in the Geocaching app or on the website")
        gc_code = ((d.get("geocache") or {}).get("referenceCode") or d.get("geocacheCode") or "").upper()
        log_type_id = d.get("logTypeId")
        day = str(d.get("dateLoggedGeocacheTime") or d.get("dateLoggedUtc") or "")[:10]
        if not (gc_code and log_type_id and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)):
            return False, "The draft is missing its cache, log type or date"
        text = d.get("note") or d.get("notePreview") or ""
        ok, msg = self.create_log(gc_code, int(log_type_id), f"{day}T12:00:00.000Z", text,
                                  use_favorite_point=bool(d.get("useFavoritePoint")))
        if not ok:
            return False, msg
        try:
            dresp = self.session.delete(draft_url, headers=headers, timeout=15)
            if dresp.status_code in (200, 202, 204):
                return True, f"Draft {reference_code} published as a log and removed"
            note = f"HTTP {dresp.status_code}"
        except Exception as e:
            note = str(e)
        return True, (f"Published, but the draft {reference_code} could not be removed ({note}): delete it by hand, "
                      f"otherwise it would be published twice")

    # --------------------------------------------------------------------------
    # Photos of a draft / of a log (copying a draft of another account)
    # --------------------------------------------------------------------------

    def get_draft_images(self, reference_code: str) -> Tuple[bool, List[Dict[str, str]], str]:
        """Photos attached to a log draft: [{"url", "name", "description"}]. Returns (success, photos, message)."""
        if not self.ensure_valid_session():
            return False, [], "Session is invalid. Please log in first."
        headers = {"Accept": "application/json", "User-Agent": self.DEFAULT_USER_AGENT,
                   "Referer": f"{self.BASE_URL}/account/drafts"}
        bearer = self.get_oauth_bearer_token()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        photos: List[Dict[str, str]] = []
        skip, take = 0, 50
        try:
            while True:
                url = f"{self.BASE_URL}/api/proxy/web/v1/logdrafts/{reference_code.strip()}/images?skip={skip}&take={take}"
                resp = self.session.get(url, headers=headers, timeout=15)
                if resp.status_code != 200:
                    return False, photos, f"HTTP {resp.status_code}: {resp.text[:100]}"
                data = resp.json()
                items = data.get("data") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                total = data.get("total", len(items)) if isinstance(data, dict) else len(items)
                for it in items or []:
                    link = ""
                    for key in ("url", "imageUrl", "largeUrl", "mediumUrl", "uri", "src"):
                        if isinstance(it.get(key), str) and it[key].startswith("http"):
                            link = it[key]
                            break
                    if not link and it.get("guid"):
                        link = f"https://img.geocaching.com/{it['guid']}.jpg"
                    if not link:
                        return False, photos, f"A photo of the draft has no address: {str(it)[:120]}"
                    photos.append({"url": link, "name": str(it.get("name") or it.get("title") or ""),
                                   "description": str(it.get("description") or it.get("caption") or "")})
                skip += len(items or [])
                if not items or skip >= total:
                    break
            return True, photos, f"{len(photos)} photo(s)"
        except Exception as e:
            return False, photos, f"Error reading the photos of the draft: {e}"

    def download_image(self, url: str) -> Tuple[bool, bytes, str, str]:
        """Download a photo. Returns (success, bytes, content_type, message)."""
        try:
            resp = self.session.get(url, headers={"User-Agent": self.DEFAULT_USER_AGENT}, timeout=30)
            if resp.status_code != 200 or not resp.content:
                return False, b"", "", f"HTTP {resp.status_code} for {url}"
            ctype = resp.headers.get("Content-Type", "image/jpeg").split(";")[0].strip() or "image/jpeg"
            return True, resp.content, ctype, "ok"
        except Exception as e:
            return False, b"", "", f"Error downloading {url}: {e}"

    def add_log_image(self, log_code: str, data: bytes, filename: str = "photo.jpg",
                      content_type: str = "image/jpeg", name: str = "", description: str = "") -> Tuple[bool, str]:
        """
        Attach a photo to one of the user's logs (c:geo GCLogAPI.addLogImage):
        POST multipart to /api/live/v1/logs/{GL...}/images, then PUT name + description to /api/live/v1/images/{GL}/{guid}/replace.
        """
        csrf = self.get_csrf_token()
        if not csrf:
            return False, "Failed to retrieve CSRF token."
        headers = {"CSRF-Token": csrf, "User-Agent": self.DEFAULT_USER_AGENT,
                   "Referer": f"{self.BASE_URL}/live/log/{log_code}"}
        bearer = self.get_oauth_bearer_token()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            resp = self.session.post(f"{self.BASE_URL}/api/live/v1/logs/{log_code}/images", headers=headers,
                                     files={"image": (filename, data, content_type)}, timeout=60)
            if resp.status_code not in (200, 201):
                return False, f"HTTP {resp.status_code}: {resp.text[:120]}"
            info = resp.json()
            guid = info.get("guid")
            if not guid or not info.get("url"):
                return False, f"Unexpected answer to the photo upload: {resp.text[:120]}"
            if name or description:
                fields = {k: v for k, v in (("name", name), ("description", description)) if v}
                put = self.session.put(f"{self.BASE_URL}/api/live/v1/images/{log_code}/{guid}/replace",
                                       headers=headers, data=fields, timeout=30)
                if put.status_code not in (200, 201, 204):
                    return True, f"Photo uploaded, but its title / description were not saved (HTTP {put.status_code})"
            return True, "Photo uploaded"
        except Exception as e:
            return False, f"Error uploading the photo: {e}"

    # --------------------------------------------------------------------------
    # Message Center & Cache Page Information
    # --------------------------------------------------------------------------

    @staticmethod
    def _html_to_plain_text(raw_html: str, collapse_whitespace: bool = False) -> str:
        """HTML to plain text. With collapse_whitespace (listings) the source's line breaks and indentation are
        ignored like a browser does and lines break only at <br>, paragraphs, headings, list items and table rows;
        without it (personal notes, which are plain text) newlines of the source are kept."""
        if not raw_html:
            return ""
        s = raw_html
        if collapse_whitespace:
            s = re.sub(r"<!--.*?-->", "", s, flags=re.DOTALL)
            s = re.sub(r"<(script|style)\b.*?</\1\s*>", "", s, flags=re.DOTALL | re.IGNORECASE)
            s = re.sub(r"\s+", " ", s)                                   # source newlines are not line breaks in HTML
            s = re.sub(r"<\s*br\s*/?>", "\n", s, flags=re.IGNORECASE)
            s = re.sub(r"</\s*(p|div|h[1-6]|table|ul|ol|blockquote)\s*>", "\n\n", s, flags=re.IGNORECASE)
            s = re.sub(r"</\s*(tr|li)\s*>", "\n", s, flags=re.IGNORECASE)
            s = re.sub(r"<\s*li\b[^>]*>", "• ", s, flags=re.IGNORECASE)
            s = re.sub(r"<\s*hr\s*/?>", "\n\n", s, flags=re.IGNORECASE)
            s = re.sub(r"</\s*t[dh]\s*>", " ", s, flags=re.IGNORECASE)
            s = re.sub(r"<[^>]+>", "", s)
            s = html.unescape(s).replace("\xa0", " ")
            lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.split("\n")]
            s = "\n".join(lines)
            s = re.sub(r"\n{3,}", "\n\n", s)
            return s.strip()
        s = re.sub(r"<\s*br\s*/?>", "\n", s, flags=re.IGNORECASE)
        s = re.sub(r"</\s*p\s*>", "\n\n", s, flags=re.IGNORECASE)
        s = re.sub(r"</\s*li\s*>", "\n", s, flags=re.IGNORECASE)
        s = re.sub(r"<\s*li\s*>", "• ", s, flags=re.IGNORECASE)
        s = re.sub(r"<[^>]+>", "", s)
        s = html.unescape(s)
        s = re.sub(r"\n{3,}", "\n\n", s)
        return s.strip()

    @staticmethod
    def _element_inner_html(page: str, marker: str) -> str:
        """Inner HTML of the element whose opening tag contains `marker`; nested tags of the same name are matched
        by depth, so the cut ends at the element's own closing tag (a plain regex stops at the first inner </div>)."""
        pos = page.find(marker)
        if pos < 0:
            return ""
        start = page.rfind("<", 0, pos)
        tag_m = re.match(r"<([a-zA-Z][a-zA-Z0-9]*)", page[start:start + 40])
        open_end = page.find(">", pos)
        if not tag_m or open_end < 0:
            return ""
        tag = tag_m.group(1)
        if page[open_end - 1] == "/":                           # self-closing: no content
            return ""
        depth = 1
        for m in re.finditer(rf"<(/?){tag}\b[^>]*?(/?)>", page[open_end + 1:], re.IGNORECASE):
            if m.group(2) == "/" and not m.group(1):
                continue                                      # an inner self-closing tag
            depth += -1 if m.group(1) else 1
            if depth == 0:
                return page[open_end + 1:open_end + 1 + m.start()]
        return page[open_end + 1:]

    def get_cache_page_data(self, gc_code: str) -> Dict[str, Any]:
        """
        Fetch cache web page HTML and extract owner GUID, owner name, personal note,
        and plain-text listing description in a single HTTP request.
        """
        clean_code = gc_code.strip().upper()
        res = {
            "gccode": clean_code,
            "owner_guid": "",
            "owner_name": "",
            "personal_note": "",
            "listing_text": "",
            "cache_name": clean_code
        }
        if not self.ensure_valid_session():
            return res

        try:
            url = f"{self.BASE_URL}/geocache/{clean_code}"
            resp = self.session.get(url, timeout=12)
            if resp.status_code == 200:
                text = resp.text

                # Owner GUID
                m_guid = re.search(r'recipientId=([a-f0-9\-]+)&amp;gcCode=', text, re.IGNORECASE)
                if not m_guid:
                    m_guid = re.search(r'recipientId=([a-f0-9\-]+)', text, re.IGNORECASE)
                if m_guid:
                    res["owner_guid"] = m_guid.group(1)

                # Owner name
                m_owner = re.search(r'<span class="owner-name"[^>]*>(.*?)</span>', text, re.IGNORECASE)
                if not m_owner:
                    m_owner = re.search(r'<div class="owner"[^>]*>.*?by\s+<a[^>]*>(.*?)</a>', text, re.IGNORECASE | re.DOTALL)
                if m_owner:
                    res["owner_name"] = html.unescape(re.sub(r'<[^>]+>', '', m_owner.group(1))).strip()

                # Cache name
                m_name = re.search(r'<span id="ctl00_ContentBody_CacheName"[^>]*>(.*?)</span>', text, re.IGNORECASE)
                if m_name:
                    res["cache_name"] = html.unescape(m_name.group(1)).strip()

                # Personal note
                m_note = re.search(r'id="srOnlyCacheNote"[^>]*>(.*?)</div>', text, re.DOTALL)
                if m_note:
                    res["personal_note"] = self._html_to_plain_text(m_note.group(1))

                # Listing plain-text description (short + long). The elements are <span> (or <div>) tags that may
                # contain nested tags, so the element is cut out by matching its own closing tag.
                short_html = (self._element_inner_html(text, 'data-testid="cache-short-description"')
                              or self._element_inner_html(text, 'id="ctl00_ContentBody_ShortDescription"')
                              or self._element_inner_html(text, 'id="ShortDescription"'))
                long_html = (self._element_inner_html(text, 'data-testid="cache-long-description"')
                             or self._element_inner_html(text, 'id="ctl00_ContentBody_LongDescription"')
                             or self._element_inner_html(text, 'id="LongDescription"'))
                short_plain = self._html_to_plain_text(short_html, collapse_whitespace=True) if short_html else ""
                long_plain = self._html_to_plain_text(long_html, collapse_whitespace=True) if long_html else ""

                combined_listing = []
                if short_plain:
                    combined_listing.append(short_plain)
                if long_plain:
                    combined_listing.append(long_plain)
                res["listing_text"] = "\n\n".join(combined_listing).strip()

        except Exception as e:
            print(f"Error fetching page data for {clean_code}: {e}")

        # The page layout changes now and then: if no description was found, try the cache details (API)
        if not res["listing_text"]:
            details = self.get_cache_details(clean_code)
            if details:
                parts = []
                for key in ("shortDescription", "longDescription", "description"):
                    value = details.get(key)
                    if isinstance(value, str) and value.strip():
                        parts.append(self._html_to_plain_text(value, collapse_whitespace=True))
                res["listing_text"] = "\n\n".join(p for p in parts if p).strip()

        # Fallback to cache details if owner_name or cache_name missing
        if not res["owner_name"] or res["cache_name"] == clean_code:
            details = self.get_cache_details(clean_code)
            if details:
                if not res["owner_name"]:
                    owner_obj = details.get("owner") or details.get("postedBy") or {}
                    res["owner_name"] = str(owner_obj.get("userName") or owner_obj.get("username") or "")
                if res["cache_name"] == clean_code and details.get("name"):
                    res["cache_name"] = str(details.get("name"))

        return res

    def get_message_center_token(self, force_refresh: bool = False) -> Optional[str]:
        """
        Get the X-Verification-Token for Message Center POST/PUT/DELETE calls (cached per session).
        The web UI uses the `reqToken` embedded in the /account/messagecenter page
        (jQuery prefilter in the site's JS). The older /home/getaccesstoken endpoint returns a
        different token, with which creating a conversation fails with HTTP 500.
        """
        if self._message_center_token and not force_refresh:
            return self._message_center_token

        # a forced refresh means the previous call got 401/403 -> do not trust the cached login check
        if not self.ensure_valid_session(force=force_refresh):
            return None

        try:
            resp = self.session.get(
                f"{self.BASE_URL}/account/messagecenter",
                headers={"Accept": "text/html,application/xhtml+xml"},
                timeout=15,
            )
            if resp.status_code == 200:
                m = re.search(r'"reqToken"\s*:\s*"([^"]+)"', resp.text)
                if m:
                    self._message_center_token = m.group(1)
                    return self._message_center_token
            print(f"Message Center: reqToken not found (HTTP {resp.status_code})")
        except Exception as e:
            print(f"Error getting message center token: {e}")
        return None

    def _message_center_request(self, method: str, url: str, **kwargs) -> "requests.Response":
        """
        Call the Message Center API with the verification token.
        On 401/403 the token is refreshed (and the session re-established if needed) and the
        request is retried once, so a stale token never silently loses a message.
        """
        timeout = kwargs.pop("timeout", 15)
        resp = None
        for attempt in (0, 1):
            token = self.get_message_center_token(force_refresh=(attempt == 1))
            headers = {
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": self.DEFAULT_USER_AGENT,
                "Referer": f"{self.BASE_URL}/account/messagecenter"
            }
            if token:
                headers["X-Verification-Token"] = token
            resp = self.session.request(method, url, headers=headers, timeout=timeout, **kwargs)
            if resp.status_code not in (401, 403):
                break
            self._message_center_token = None
        return resp

    def get_or_create_conversation(self, recipient_guid: str) -> Optional[str]:
        """
        Find existing conversation thread with recipient_guid or create a new one.
        Returns conversation_id or None.
        """
        clean_guid = recipient_guid.strip()
        try:
            # Query existing conversation
            query_url = f"{self.BASE_URL}/api/communication-service/conversation?participantIds={clean_guid}&showHidden=true"
            resp = self._message_center_request("GET", query_url, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list) and len(data) > 0:
                    conv_id = data[0].get("id")
                    if conv_id:
                        return str(conv_id)

            # Create new conversation if not found
            create_url = f"{self.BASE_URL}/api/communication-service/conversation"
            body = {"participants": [{"accountId": clean_guid}]}
            c_resp = self._message_center_request("POST", create_url, json=body, timeout=12)
            if c_resp.status_code in (200, 201):
                c_data = c_resp.json()
                conv_id = c_data.get("id") if isinstance(c_data, dict) else None
                if conv_id:
                    return str(conv_id)
            else:
                print(f"Message Center: creating conversation failed (HTTP {c_resp.status_code}): {c_resp.text[:120]}")
        except Exception as e:
            print(f"Error in get_or_create_conversation: {e}")
        return None

    def send_message_center_message(self, conversation_id: str, message_text: str) -> Tuple[bool, str]:
        """
        Send a message to a conversation thread in Geocaching Message Center.
        Returns (success, message).
        """
        if len(message_text) > self.MESSAGE_CENTER_MAX_CHARS:
            return False, (
                f"Message is {len(message_text)} characters, Message Center allows at most "
                f"{self.MESSAGE_CENTER_MAX_CHARS}. Shorten the answers or the template."
            )

        try:
            url = f"{self.BASE_URL}/api/communication-service/conversation/{conversation_id}/message?mdlinks=true"
            # The web UI sends the text in both `messageText` and `message`; with only
            # `messageText` the API answers HTTP 400 "contained no text or images".
            payload = {"messageText": message_text, "message": message_text}
            resp = self._message_center_request("POST", url, json=payload, timeout=15)
            if resp.status_code in (200, 201):
                try:
                    data = resp.json()
                except ValueError:
                    # e.g. an HTML login / Cloudflare page, not a delivered message
                    return False, "Unexpected non-JSON response (session expired or blocked?)"
                if isinstance(data, dict) and data.get("success") is False:
                    return False, f"Server did not accept the message: {str(data)[:120]}"
                return True, "Message sent to cache owner successfully"
            return False, f"HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as e:
            return False, f"Error sending message: {e}"
