# GC Autologger

[Čeština](README.md) | **English**

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![GUI-CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-1db954.svg)](https://customtkinter.tomschimansky.com/)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

**GC Autologger** is an open-source desktop application for batch geocache logging and bulk coordinate uploading on [Geocaching.com](https://www.geocaching.com). It talks to the website directly through its internal REST and tRPC interfaces, just like [c:geo](https://www.cgeo.org/). The app is available in Czech, English and German.

It started as a simple script without a graphical interface that clicked the right buttons in a browser. A lot has changed since then: a small project meant to save me from staring at the phone on team trips (I only wanted to log all the caches found that day in a few clicks) has become a full application with plenty of features.

Besides batch logging, editing and deleting logs, it can also send answers for EarthCache / virtual caches in a very convenient way: the user clearly sees the listing and their field notes and can choose message templates. An AI assistant of your choice can be connected through its API to write the answers; for EarthCaches it works primarily from the user's notes. The user can also tick auto-send, which does not wait for approval and sends the answers right away.

![Batch logging](docs/screenshots/en/logovani.png)

The app also works as a desktop replacement for c:geo when coordinates need to be uploaded in bulk. Uploading is faster here and gives you much more control: after a crash the app remembers where the upload was interrupted and can continue correctly. Unlike c:geo it also uploads notes and has built-in filters for cache types.

![Upload coordinates](docs/screenshots/en/souradnice.png)

It also makes life easier with the ignore list. Say you are going on holiday and have a list of all the Biltema caches in the area that do not interest you because you do not want to carry a pole on the plane: GC Autologger can put the whole list on the ignore list with one click, empty the ignore list with one click, and much more.

![Ignored caches](docs/screenshots/en/ignore.png)

Finally, the app can merge several GPX files into one. Many commonly used structures are supported (Garmin, Cachly, the official Geocaching export, the c:geo export, and others).

![GPX merge](docs/screenshots/en/gpx.png)

## Features

**Logging**
* **Batch logs**: Found it, Didn't find it, Write note, Needs maintenance, Needs archive (with a safeguard). Text templates, date with stepper buttons.
* **Edit and delete your own logs**, **send drafts**. For Premium-only caches this does not work without a Premium account (your own log is not visible there); creating logs works.
* **Answers to EarthCache and virtual cache owners**: manual, from your notes, or through an AI assistant (Gemini and OpenAI-compatible services). Reviewed in a window, or *auto-send*.
* **Cache codes** come from pasted text, from GPX, from a bookmark list, from the console, from *My finds* by date or from another user's logs (*Copy user*). The *Subtract imported codes* option removes them instead.
* **Cache type filter** (icons) applies to logging, coordinate upload and copying a user.

**Coordinates**
* Corrected coordinates and personal notes from GPX / LOC (GSAK, GeoGet, c:geo, Cachly, Garmin, Geodeep, Pocket Query).
* *Complete overwrite* and *Only unmodified* modes. Archived caches are left out. If a cache has several finals, the main one is uploaded and the others are appended to the note.

**Ignore list**
* Bulk add and remove, import of codes from a bookmark list.
* Optionally an ignored cache is first copied to a chosen list and only then removed from the source list (needs Premium).

**GPX merge**
* Any number of files into one, mixed as you like: c:geo, GSAK, GeoGet, Geodeep, Garmin, Cachly, Pocket Query.
* The final as corrected coordinates or as a waypoint; c:geo and GSAK read both, including the note. Logs of other people are not copied, which keeps the file small.
* Cache type filter and an option to leave out caches that have no final. Caches with coordinates only in the text of the note are offered for selection first.

**General**
* Several accounts with separate cookies; coordinate upload and ignoring can run for several accounts one after another.
* Interrupted runs (even after a crash) can be *Resumed* or *Discarded*.
* Safe pacing: delays with jitter, pauses, automatic re-login and slowing down when the website throttles.
* Dark window, settings under the gear (language, interface size, AI assistants), console with progress and time estimate.
* Automatic updates, a *What's new* window, diagnostics for bug reports.

## Installation

**Windows:** download `GC_Autologger_Setup.exe` from [Releases](https://github.com/Askew137/gc_autologger/releases) and run it (it installs without administrator rights, so in-app updates keep working). Without installing, the portable `GC_Autologger.exe` is enough. The fallback browser login for CAPTCHA (Playwright + Chromium) is not in the exe and needs running from source; everything else works.

**macOS and Linux** (Python 3.9+):

```bash
git clone https://github.com/Askew137/gc_autologger.git
cd gc_autologger
./start.sh          # creates the venv, installs the dependencies and starts the app
```

Optionally you can bind `start.sh` to any free command in the terminal, for example `gc`. Run this in the project folder (macOS, zsh; in bash use `~/.bashrc` instead of `~/.zshrc`):

```bash
echo "alias gc='$PWD/start.sh'" >> ~/.zshrc && source ~/.zshrc
```

Then typing `gc` is enough to start the app.

## Support and development

* **Settings, Copy diagnostics** (or `GC_Autologger.exe --diagnose`) saves a report `diagnostics.txt` (versions, folders, settings without passwords, network checks, last log lines). Send it with a bug report. Everything the app logs is in `autologger.log` in the folder with `config.json`.
* **Tests:** `pip install -r requirements-dev.txt && python3 -m pytest tests -v`. They never touch your real `config.json` or the network. GitHub Actions runs them on Windows and macOS on every push.
* **Structure:** `main.py` (entry point), `cli.py` and `cli_commands.py` (terminal), `core/` (client, GPX parser and merge, configuration, safety), `operations/` (logging, coordinates, copying a user), `gui/` (window, help, translations), `tests/`.

## Command line

Everything in the window can also run without it: `python3 main.py COMMAND ...` (on Windows `GC_Autologger.exe COMMAND ...`). `./start.sh --cli` opens an interactive menu in the terminal.

| Command | Purpose |
|---|---|
| `status` | accounts, saved session, settings |
| `parse` | offline: which GC codes a file or text contains |
| `log` | batch log (`--type FOUND --date 2026-12-13 --text "TFTC"`) |
| `edit`, `delete` | edit or delete your own logs |
| `drafts` | drafts (`--list`, `--publish`) |
| `coords` | upload coordinates and notes from GPX / LOC |
| `ignore`, `unignore` | add to the ignore list or remove from it |
| `lists` | bookmark lists of the account |
| `gpx-merge` | merge GPX files (`--to merged.gpx --format corrected`) |
| `diagnose` | support report |

Caches are given with `--codes "GC1ABC GC2DEF"`, `--file` (GPX / LOC / text file / folder) or `--list` (a bookmark list). Useful switches:

* `--dry-run`: reads everything from the website but changes nothing, writes are only announced. Without it a command that changes something asks for confirmation (`--yes` when there is no terminal).
* `--skip-types earth,virtual` / `--all-types`: cache type filter for this run only.
* `--json`, `--output FILE`, `--home FOLDER`, `--account NAME`: machine-readable output, a file, another data folder, another account.
* Exit code: 0 ok, 1 some items failed, 2 wrong arguments, 3 login failed, 130 interrupted.

Example: `python3 main.py log --codes "GC1ABC GC2DEF" --type FOUND --text "TFTC" --dry-run`

## Disclaimer

This tool is designed for personal use when managing your own logs and solved coordinates. It was not created to bulk-log thousands of caches from the couch – I find that pointless, and it is usually against the rules (for most cache types the player **must be signed in the logbook**). By the way, Geocaching does not like automation, so use GC Autologger at your own risk :)

*The app was developed using Gemini 3.8-flash and Claude Sonnet 5.5.*
