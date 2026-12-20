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
* **Cache status – Omit archived**: a checkbox under the cache types. GPX files from GSAK / Groundspeak say for every cache whether it is archived (`archived="True"`); with the box ticked those caches are dropped from the list before anything is counted or sent (CLI: `coords --skip-archived`). Disabled (temporarily unavailable) caches are not affected. Files without that information (e.g. `.loc`) are uploaded as they are.
* **Stop & resume**: coordinate uploads, bulk logging, ignore and un-ignore runs can be stopped (or interrupted by closing the app or a crash) and continued later. The run is saved - with its caches, settings and, per account, what is done - and the tab offers **Resume / Discard**. One unfinished run of each kind can wait at the same time; starting a new run of a kind that has one asks what to do with it.

### 📝 Bulk Logging Engine
* **High-Speed tRPC Batching**: Submits logs via Geocaching.com's modern batch endpoint `/api/live/v1/trpc/web.logs.createGeocacheLog`.
* **Supported Log Types**:
  * *Found it*
  * *Didn't find it (DNF)*
  * *Write note*
  * *Needs maintenance*
  * *Needs archive* (with confirmation safeguard)
* **Limitation – Edit logs / Delete logs**: your own log is found through the cache page. For a *Premium Member Only* cache an account without premium membership sees no logbook there, so these two actions report "No existing log found" even though the log exists (creating logs works). Delete such a log on the website, or use a premium account.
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
* **Copy user** (the button next to it, also a pop-up): scans another user's logged caches between a start and an end date (public search, or with that user's password by reading the user's own log table page by page over plain HTTP) and loads them into the codes box so you can log the same caches on your account.
* **Ignore List**: Bulk-add hundreds of caches to your ignore bookmark list in seconds. Optional *Copy to a list first*: every ignored cache is also added to one of your bookmark lists (pick from a drop-down or create a new one; remembered). Together with "Empty source list on ignore" it is removed from the source list only after the copy worked - handy as a short-lived "bin". Both tick boxes are remembered. Bookmark lists are a Premium feature.

### 🗂️ Merge GPX
* **Merge GPX** (own tab): load any number of GPX files (the six geodeep.club flavours FULL, UNI, Garmin, GeoGet, GSAK, Cachly, a genuine Pocket Query, a c:geo export) and save them as ONE new file in the flavour you choose. Cache types you switch off stay out of the new file (same icon filter as elsewhere). The format most files have is preselected unless you tick *Set as default*; the *Save as* path is remembered. Nothing is dropped silently: logs, attributes, descriptions and additional waypoints are kept in every flavour; what a flavour cannot hold (e.g. original coordinates in UNI / Garmin / GeoGet) is listed in a window after the merge. A cache found in several files is written once, combining the data of all of them. Also on the command line: `python main.py gpx-merge --file a.gpx --file b.gpx --to merged.gpx`.

### 💻 Modern GUI + Terminal CLI
* **CustomTkinter Dark Theme**: Responsive interface inspired by Spotify and Discord.
* **Interactive Config & Accounts Editor** (gear in the top right corner): Add, edit, remove accounts and adjust safety sliders directly from the GUI.
* **Updates**: tick "Update automatically" in the Config page and a newer version is installed at startup (before the window opens, then the app restarts in the newest version); otherwise it is only announced and you update with the button.
* **Live Progress & Console**: Displays percentage progress, real-time ETA countdown, and color-coded logs. The arrow along the top edge of the console folds and unfolds the log (the progress line stays); the window cannot be made smaller than what the tabs and the console need, and on a screen that is too small the log starts folded.
* **Interface size** (Config page, 75-250 %): scales the whole window, handy on a phone (Termux) or a 4K monitor; `GC_AUTOLOGGER_SCALE=1.5` overrides it for scripted starts.
* **Features** (Config page): switch the AI functions off, offer the choice to upload coordinates of archived caches (they are left out otherwise), hide the console automatically while the settings are open.
* **What's new**: after an update a window lists the changes of the new version.
* **CLI Mode**: Full terminal interface available via `./start.sh --cli`.
* **Scriptable commands**: every operation also runs without a window, see [Command line](#-command-line-no-window) below.

---

## 🚀 Getting Started

### 🪟 Windows (Standalone Executable)

For Windows users, no Python installation or command-line setup is required:
1. Go to [Releases](https://github.com/Askew137/gc_autologger/releases) (or the **Actions** tab for automated CI builds).
2. Download `GC_Autologger_Setup.exe` and run it: it shows the licence, offers a desktop shortcut and a Start-menu entry, installs for the current user (no admin rights needed, so in-app updates keep working) and can be removed from Windows "Apps & features".

Prefer no installation? Download the portable `GC_Autologger.exe` instead and double-click it.

> **Note:** the optional browser fallback (CAPTCHA login only) needs Playwright + Chromium, which are **not** bundled in the exe. The normal HTTP login and all other features work without it; for the browser fallback run the app from source.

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

## ⌨️ Command line (no window)

Every operation of the GUI is available as a non-interactive command (`python3 main.py COMMAND ...`, or `GC_Autologger.exe COMMAND ...` on Windows):

```bash
python3 main.py status                                    # accounts, saved session, settings
python3 main.py parse  --file caches.gpx                  # offline: which GC codes are in this file / text?
python3 main.py log    --codes "GC1ABC GC2DEF" --type FOUND --date 2026-12-13 --text "TFTC" --dry-run
python3 main.py edit   --file codes.txt --text "New text"     # type and date stay as they are
python3 main.py delete --list "My list" --dry-run
python3 main.py ignore --codes GC1ABC --yes
python3 main.py drafts --list                              # show the drafts / --publish to publish them
python3 main.py coords --file waypoints.gpx --mode unmodified --dry-run
python3 main.py lists  [--show NAME_OR_CODE]
python3 main.py gpx-merge --file a.gpx --file dir/ --to merged.gpx [--format garmin] [--skip-types events,earth]   # merge GPX files, offline
python3 main.py diagnose [--online]                        # support report, see below
```

* **`--dry-run`** reads everything from geocaching.com (cache types, existing logs, drafts, ...) but changes **nothing**: every write is only announced (`[dry run] would create log on GC1ABC ...`). Without `--dry-run` a command that changes something asks for confirmation, or needs `--yes` when there is no terminal.
* Caches can come from `--codes` (any separators, `[13-12-2026]` lines give per-day dates), `--file` (GPX / LOC, a folder, or a text file with codes, repeatable) and `--list` (one of your bookmark lists by name, code or URL). `--skip-types earth,virtual` / `--all-types` override the cache type filter of `config.json`.
* Answers to EarthCache / Virtual Cache owners: `--answers log|only --answer-source note|ai|blank [--review-answers]`.
* `--json` prints one JSON object per line (log lines, then a final `{"type": "result", ...}`), `--output FILE` writes the output to a file (the windowed Windows exe has no console of its own), `--home DIR` uses another data folder, `--account NAME` another account. Exit code: 0 ok, 1 some items failed, 2 wrong arguments or refused, 3 login failed, 130 interrupted.

### Troubleshooting & support

* **Settings → Copy diagnostics** (or `GC_Autologger.exe --diagnose [--online]`) puts a report on the clipboard and saves it as `diagnostics.txt`: versions, folders, settings without any password / key / cookie, network checks, last log lines. Send it with a bug report.
* Everything the app logs (and every uncaught error with its traceback) is also written to `autologger.log` in the data folder (the folder of `config.json`).

### Tests

```bash
pip install -r requirements-dev.txt
python3 -m pytest tests -v          # unit tests, command line, GUI scenarios, start-up smoke test
```

Tests never touch your real `config.json` or the network (they use a temporary data folder via `GC_AUTOLOGGER_HOME`). GitHub Actions runs them on Windows and macOS for every push to `main` (`.github/workflows/tests.yml`), and the Windows release build starts the finished `.exe` once (`GC_AUTOLOGGER_SELFTEST`) before it is published.

---

## 📁 Project Architecture

```
gc_autologger/
├── main.py                     # Primary entry point (GUI, commands, --diagnose)
├── cli.py                      # Interactive terminal menu (--cli)
├── cli_commands.py             # Non-interactive commands (status, log, edit, delete, ...)
├── tests/                      # pytest suite (unit, CLI, GUI scenarios, smoke test)
├── requirements.txt            # Python dependencies
├── config.example.json         # Example configuration
├── core/
│   ├── client.py               # Direct Geocaching HTTP client (REST, tRPC, tokens)
│   ├── converter.py            # Base16/Base31 GC code <-> cacheId converter (from c:geo)
│   ├── gpx_parser.py           # Universal GPX & LOC parser with namespace stripping
│   ├── config.py               # JSON settings manager with legacy migration
│   ├── dryrun.py               # Read-only client for --dry-run (writes are only announced)
│   ├── applog.py               # autologger.log + uncaught error logging
│   ├── diagnostics.py          # Support report (--diagnose)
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
