# GC Autologger

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![GUI-CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-1db954.svg)](https://customtkinter.tomschimansky.com/)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

**GC Autologger** is a desktop application for batch geocache logging and bulk coordinate uploading on [Geocaching.com](https://www.geocaching.com).

GC Autologger communicates directly with Geocaching.com's internal REST and tRPC batch APIs, replicating the proven architecture of **c:geo**.

---

## ✨ Features

### 📍 Bulk Coordinate Upload (from GPX / LOC)
* **Direct Coordinate API**: Sets corrected coordinates via `/seek/geocache.usercoordinate` using Base16/Base31 mathematical conversion (`gc_code_to_cache_id`), eliminating listing download overhead.
* **Dual Upload Modes**:
  1. **Complete Overwrite**: Updates coordinates for all caches in your GPX/LOC file.
  2. **Only Unmodified**: Automatically checks Geocaching.com and only updates caches that don't already have corrected coordinates.
* **Smart GPX Parser**: Reads standard waypoints (`<wpt>`), c:geo exports, GSAK tags (`LatBeforeCorrect`), GeoGet, and child final waypoints (`FN...`, `FZ...`). Supports exports from GSAK, GeoGet, Cachly, Garmin, Geodeep, UNI, and FULL GPX.
* **Crash Recovery & Checkpointing**: If an upload is paused, stopped, or interrupted by an unexpected crash, GC Autologger automatically saves a checkpoint and offers a 1-click **Resume upload** button.

### 📝 Bulk Logging Engine
* **High-Speed tRPC Batching**: Submits logs via Geocaching.com's modern batch endpoint `/api/live/v1/trpc/web.logs.createGeocacheLog`.
* **Supported Log Types**:
  * *Found it*
  * *Didn't find it (DNF)*
  * *Write note*
  * *Needs maintenance*
  * *Needs archive* (with confirmation safeguard)
* **Log Templates & Date Steppers**: Manage predefined log templates with card-based UI. Enter dates in `DD-MM-YYYY` with `▼` / `▲` daily stepper buttons and `Today` quick-set.

### 🛡️ Anti-Detection & Safety Engine
* **Realistic Pacing & Jitter**: Configurable delay (0.7s – 1.2s) with randomized jitter prevents mechanical request patterns.
* **Batch Breathers**: Automatically pauses every 50 caches (4.0s) to avoid triggering Cloudflare or rate-limiters.
* **Genuine Browser Headers**: Sends authentic browser headers (`Sec-Ch-Ua`, `Referer` per cache, `Origin`, `X-Requested-With`).
* **Per-Account Cookie Isolation**: Session cookies are safely partitioned per user in `session_cookies.json`, enabling instant account switching without repeated logins. Copy User uses a separate in-memory session, so it never overwrites your logged-in account.
* **Auto-Recovery**: Automatically handles `401 Unauthorized` / `403 Forbidden` with instant re-authentication, and handles `429 Too Many Requests` with a cancellable exponential backoff (30 s → 60 s → 120 s, or the server's `Retry-After`) before repeating the request.

### 🧭 Cache Type Filter
* **Icon buttons** (under *Log text* in Bulk log: Create, Edit and Delete logs): a lit icon = that cache type is processed, a dark icon = it is skipped. *Select all* / *Clear all* switch every type at once. The filter applies to creating, editing and deleting logs, coordinate upload and Copy User, and is remembered between runs.

### ✉️ Send drafts & answers to cache owners
* **Send drafts** works like *Edit logs*: set log type, date and text, or leave each on `[Keep original]` (empty date) so the draft is published exactly as written. Changed fields are applied to the log right after it is published.
* **Send answers** (row under *Cache types*; active only while the EarthCache or Virtual Cache icon is lit, available in Create, Edit and Send drafts): *Off*, *Send & log* (answers go to the owner first, then the log is made / edited / published) or *Send only* (no log is made; type, date, template and text are greyed out).
* The answers are reviewed in a pop-up. Closing it does not lose anything: the run waits, and an **Answer to owner pending** button next to Start / Stop brings the window back.
* **Auto-send** (tick box in that window, off at the start of every run): check the first answer, tick it and click Send as usual; the following answers are then sent automatically. With AI answers it sends only once the AI has produced the text; an empty answer or an AI failure switches it off again. Caches that need answers (EarthCache, Virtual) are processed first in *Send & log / edit / publish*.

* **AI assistants** (Config & accounts): save several (Gemini or any OpenAI-compatible service such as Groq, OpenRouter, xAI Grok, MetaCentrum), pick the active one by clicking it, reorder by dragging. *Edit* / *+ Add assistant* open a pop-up with provider, base URL, model, API key (eye button) and a connection test. Without an API key the cache note is used instead of AI.

### 👥 Copy User & Ignore List
* **My finds** (button under the GC codes box in *Bulk log caches*): pop-up with a start date and an end date that loads the caches you found in that range into the codes box, e.g. to edit or delete a whole day of logs.
* **Copy user** (the button next to it, also a pop-up): scans another user's logged caches between a start and an end date (via ultra-fast Direct HTTP or password mode) and loads them into the codes box so you can log the same caches on your account.
* **Ignore List**: Bulk-add hundreds of caches to your ignore bookmark list in seconds.

### 💻 Modern GUI + Terminal CLI
* **CustomTkinter Dark Theme**: Responsive interface inspired by Spotify and Discord.
* **Interactive Config & Accounts Editor**: Add, edit, remove accounts and adjust safety sliders directly from the GUI.
* **Live Progress & Console**: Displays percentage progress, real-time ETA countdown, and color-coded logs.
* **CLI Mode**: Full terminal interface available via `./start.sh --cli`.

---

## 🚀 Getting Started

### 🪟 Windows (Standalone Executable)

For Windows users, no Python installation or command-line setup is required:
1. Go to [Releases](https://github.com/Askew137/gc_autologger/releases) (or the **Actions** tab for automated CI builds).
2. Download and unpack `GC_Autologger_Windows.zip`.
3. Double-click `GC_Autologger.exe` to launch the application.

Prefer an installer? Download `GC_Autologger_Setup.exe` instead: it shows the licence, offers a desktop shortcut and a Start-menu entry, installs for the current user (no admin rights needed, so in-app updates keep working) and can be removed from Windows "Apps & features". The portable `.exe` / `.zip` stay available.

> **Note:** the optional browser fallback (CAPTCHA login, Copy User in password mode when direct HTTP fails) needs Playwright + Chromium, which are **not** bundled in the exe. The normal HTTP login and all other features work without it; for the browser fallback run the app from source.

---

### 🍎 macOS & Linux (Run from Source)

#### Prerequisites
* Python 3.9 or higher

#### ⚡ Quick Start (Recommended)

Simply clone the repository and run the launcher script. It automatically initializes the virtual environment, installs any missing dependencies on first launch, and starts the application:

```bash
git clone https://github.com/Askew137/gc_autologger.git
cd gc_autologger
./start.sh
```

To run in interactive terminal mode instead of GUI:
```bash
./start.sh --cli
```

#### Manual Installation & Launch

If you prefer to manage the virtual environment manually:

```bash
# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch application
python3 main.py          # Modern CustomTkinter GUI
python3 main.py --cli    # Interactive terminal CLI
```

---

## 📁 Project Architecture

```
gc_autologger/
├── main.py                     # Primary entry point (launches GUI or CLI)
├── cli.py                      # Interactive terminal interface
├── requirements.txt            # Python dependencies
├── config.example.json         # Example configuration
├── core/
│   ├── client.py               # Direct Geocaching HTTP client (REST, tRPC, tokens)
│   ├── converter.py            # Base16/Base31 GC code <-> cacheId converter (from c:geo)
│   ├── gpx_parser.py           # Universal GPX & LOC parser with namespace stripping
│   ├── config.py               # JSON settings manager with legacy migration
│   └── safety.py               # Pacing engine, jitter, and rate-limit backoff
├── operations/
│   ├── coordinate_uploader.py  # Bulk coordinate upload manager (2 modes)
│   ├── cache_logger.py         # Bulk logging & ignore manager
│   └── user_copy.py            # User log scraper and copier
└── gui/
    ├── app.py                  # CustomTkinter GUI main window
    └── theme.py                # Visual styling and color palette
```

---

## ⚖️ Disclaimer

This tool is designed for personal use to manage your own geocaching logs and solved coordinates. It's not meant for bulk logging thousands of caches without ever signing a logbook. That would be pointless and against the rules. Geocaching also doesn't like automation very much, so use GC Autologger at your own risk.
