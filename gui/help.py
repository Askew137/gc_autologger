"""
Small clickable "?" help buttons for the GUI.

A "?" button opens a compact explanation window next to the button. Clicking the button again,
pressing Esc, or clicking "Got it" closes it. Only one help window is open at a time.
All texts live in HELP_TEXTS so they are easy to review and translate in one place.
"""

import customtkinter as ctk

from core import i18n
from gui import theme
from core.i18n import tr

# key -> (title, body)
HELP_TEXTS = {
    "appearance": (
        "Appearance & language",
        "Language – the language of the app's windows, buttons and help texts (English, Czech, German). "
        "Texts of the live output console, the README and anything you typed yourself (templates, prompts) "
        "stay as they are.\n\n"
        "Theme – Dark, Light, or System (follows the colour mode of your operating system).\n\n"
        "Interface size – scales the whole window (text, buttons, spacing) from 75 % to 250 %. Useful on a small touch screen "
        "(e.g. the app in Termux on a phone) or a very high resolution monitor. For scripted starts the environment "
        "variable GC_AUTOLOGGER_SCALE=1.5 overrides the setting.\n\n"
        "All settings are saved immediately and applied after the app is restarted (\"Restart now\" appears "
        "as soon as you change one).",
    ),
    "action_mode": (
        "Action",
        "Create logs – posts a NEW log for every GC code using the chosen log type, date and text.\n\n"
        "Edit logs – changes YOUR EXISTING log on each cache. Leave a field on \"[Keep original]\" "
        "(the date empty) to keep the old value.\n\n"
        "Send drafts – publishes the log drafts (\"concepts\") waiting in your Geocaching.com account. "
        "Like Edit logs, every field can be set or left on \"[Keep original]\"; kept fields stay exactly as "
        "you wrote them in the field. Changed fields are applied to the log right after it is published.\n\n"
        "Delete logs – permanently deletes your logs on these caches. Asks for confirmation first.\n\n"
        "Limitation (Edit / Delete): your log is found through the cache page. On a Premium Member Only cache an account "
        "without premium membership gets no logbook there, so the log is reported as \"not found\" although it exists. "
        "Creating logs and sending drafts work; edit or delete such a log on the website.",
    ),
    "drafts_source": (
        "Drafts from another account",
        "\"This account\" – sends the drafts of the account you are logged in as (normal behaviour).\n\n"
        "Another account (the list shows your other accounts that have a stored password) – the drafts waiting in THAT "
        "account are posted as logs by the account you are logged in as. The photos of every draft are copied too. "
        "Log type, date and text of a draft are used as they are unless you set them in the fields on the left "
        "(\"[Keep original]\" keeps the draft's value).\n\n"
        "The drafts stay in the account they come from, unless you tick \"Delete the drafts after logging\": "
        "a draft is then deleted from its account, but only after its log and ALL its photos were posted "
        "(if anything fails, the draft is kept). The choices are not saved: every start of the app begins with "
        "\"This account\" and nothing ticked.",
    ),
    "subtract_codes": (
        "Subtract imported codes",
        "Normally the import buttons (Import from GPX / List / console, My finds, Copy user) ADD codes to the box (the last two replace its content).\n\n"
        "While this box is ticked these five buttons turn red and REMOVE the codes they bring from the box instead - "
        "for example to take out of a list the caches that a list of challenge caches you do not qualify for contains. "
        "A code that is not in the box is simply ignored. The cache type filter does not apply when removing. "
        "The tick clears itself after one import (so the next import adds codes again) and is not saved.",
    ),
    "send_answers": (
        "Send answers",
        "EarthCaches and Virtual Caches require you to send answers to the owner. This row is only active "
        "while the EarthCache or Virtual Cache icon is lit.\n\n"
        "Off – nothing is sent.\n"
        "Send & log (edit / publish) – for every EarthCache or Virtual Cache an answer window opens with the "
        "owner, your personal note and the listing. You edit the answers (or generate them with AI), pick a "
        "template and press Send. The answers go to the owner through the Geocaching Message Center and ONLY "
        "THEN is the log made, so you never end up with a public log without its answers. If the message "
        "cannot be sent, the log is NOT made and the cache is reported as failed. \"Skip\" makes the log "
        "without sending a message.\n"
        "Send only – just sends the answers; no log is made, changed or published, so log type, date, "
        "template and text are greyed out. Other cache types are skipped.\n\n"
        "Closed the answer window by accident? Press \"Answer to owner pending\" next to the Start and ■ buttons to "
        "bring it back; the run waits for you.\n\n"
        "Auto-send (tick box in the answer window, always off at the start of a run) – check that the first "
        "answer looks right, tick Auto-send and click Send as usual; all following answers are then sent without "
        "a click. With AI answers it sends only after the AI has produced the text. If an answer is empty or the "
        "AI fails, auto-send switches itself off and waits for you. Untick it or press ■ to take control.",
    ),
    "answer_templates": (
        "Answer templates",
        "The wrapper text of the message sent to the owner. Placeholders:\n\n"
        "[...]  or  {answers} – replaced by your answers\n"
        "{username} – your Geocaching username\n"
        "{gccode} – the GC code\n"
        "{cachename} – the cache name\n\n"
        "Opening of the message – the text put in front of the message; by default "
        "\"Regarding {gccode}: {cachename} – \", the same opening the Geocaching website uses, so the owner "
        "knows which cache it is about (the Message Center has no field for the cache). Translate it for a "
        "template (e.g. \"Ohledně {gccode}: {cachename} – \") or empty it to send none.\n\n"
        "A template can have an AI system prompt assigned (e.g. a language), which is used when you "
        "press the AI button. Messages are limited to 4000 characters.",
    ),
    "coords_data": (
        "Upload data",
        "Coordinates – sets the \"corrected coordinates\" of each cache on Geocaching.com from the "
        "GPX/LOC file (e.g. solved mystery caches).\n\n"
        "Personal notes – uploads the note stored in the GPX file into the cache's personal note "
        "on the website.\n\nSupported files: .gpx and .loc (one or several files, or a whole folder).\n\nCoordinates – the corrected coordinates come from a \"Final\" waypoint of the cache (GeoGet, Full, Uni, Pocket Query, c:geo) or, in a GSAK file, from the cache itself when GSAK marks them as corrected. A .loc file only holds the plain coordinates of the cache.\n\nNotes are read from:\n• GSAK GPX – the \"GSAK\" note log or the GSAK note field\n• c:geo GPX – the personal note\n• GSAK export for Garmin – the short description (corrected coordinates only if the export also contains the Final waypoints)\n• GeoGet / Full / Uni exports – the comment of the Final waypoint\n• Groundspeak Pocket Query – only the comment of a Final waypoint (a Pocket Query does not contain your personal note)\n\nNo note at all: .loc files and GPX files without any of the above. Caches marked as archived in the file can be left out with the \"Omit archived\" box (Cache status).",
    ),
    "coords_mode": (
        "Upload mode",
        "Complete overwrite – always uploads and replaces whatever is currently set on the web.\n\n"
        "Only unmodified – first checks each cache on Geocaching.com and skips those that already "
        "have corrected coordinates, so your existing solutions are never overwritten. Slower "
        "(one extra request per cache).\n\n"
        "Coordinates are uploaded only for caches that have a final in the file. A format with a single position per cache "
        "(e.g. Garmin) does not tell the difference, so everything in it is uploaded.",
    ),
    "my_finds": (
        "My finds",
        "Loads the caches you logged as found within a date range (a single day by default, or a start and an end date, both inclusive) "
        "into the GC codes box. Handy for editing or deleting a whole day of logs, or for re-using them in "
        "another mode.\n\n"
        "Extract codes with dates groups the list by day; logs are then created (or edited) with the date of "
        "their section and the Log date field is greyed out.\n\n"
        "Caches filtered out with Cache types are skipped.",
    ),
    "copy_user": (
        "Copy user",
        "Reads which caches another user logged within a date range (start and end date) and loads them "
        "into the GC codes box so you can log the same caches on the selected account.\n\n"
        "Without Password mode the public search is used. With Password mode the app signs in as "
        "that user to read their log table, which also covers non-public accounts and premium caches. "
        "Only use it with the account owner's consent.\n\n"
        "Extract codes with dates groups the list by day; each cache is then logged with the date of its "
        "section and the Log date field is greyed out.\n\n"
        "Caches filtered out with Cache types are skipped.",
    ),
    "ignore": (
        "Ignore list",
        "Caches on your ignore list are hidden from your searches and maps (a Premium feature on "
        "Geocaching.com).\n\n"
        "Add codes by pasting them or importing a GPX / bookmark list, then Start. Caches that are "
        "already ignored are skipped without any request. \"Fetch ignored caches\" loads your current "
        "ignore list so you can un-ignore them.\n\n"
        "A list named \"ignore\" is shown first in the drop-down of your lists.\n\n"
        "\"Copy to a list first\": every ignored cache is also added to a bookmark list of your choice (pick one of your lists "
        "or create a new one; the choice is remembered, click the name to change it). Together with \"Empty source list on ignore\" "
        "the cache is removed from the source list only after the copy worked - if the copy fails, it stays there. "
        "Handy as a short-lived \"bin\" for caches you ignore. Both tick boxes are remembered. Needs a Premium membership "
        "(bookmark lists are a Premium feature).",
    ),
    "features": (
        "Features",
        "Switches for parts of the app you may not need every day.\n\n"
        "Enable AI – shows or hides every AI function (settings, AI answers). Saved assistants stay.\n\n"
        "Offer the choice to upload coordinates of archived caches too – archived caches are always left out of a "
        "coordinate upload. Tick this to get the \"Omit archived\" choice in the Upload coordinates tab and decide there.\n\n"
        "Hide the console automatically while the settings are open – folds the console away on the settings page and "
        "brings it back afterwards. The arrow at the top edge of the console folds and unfolds the log any time (the progress line stays). "
        "On a screen too small for everything the log starts folded.",
    ),
    "gpx_merge": (
        "Merge GPX files",
        "Load any number of GPX files (Browse file(s), or paste the paths separated by \";\") and save them as ONE new file. "
        "Exports of c:geo, GSAK, GeoGet, geodeep.club, Cachly, Garmin and Pocket Queries can be mixed.\n\n"
        "Single coordinates - every cache has one position, the final, just like in the Garmin format. A device then cannot "
        "tell a solved cache from one at its default coordinates, so mystery, multi, letterbox and Wherigo caches without a "
        "final are always left out. Unlike the Garmin format, the note stays a personal note (not the short description) and "
        "the original coordinates, when known, are stored too: by them c:geo and GSAK see the cache as corrected.\n\n"
        "As a waypoint - the cache stays at its default coordinates and the final is an additional waypoint. Here caches "
        "without a final may stay in the file, for example because of their notes.\n\n"
        "Both can be read by c:geo and GSAK and uploaded by this app, including the notes. When a cache has corrected coordinates "
        "and a different final waypoint, the corrected coordinates win and the other place is written into the note.\n\n"
        "Leave out caches without a final - mystery, multi, letterbox and Wherigo caches whose final is in none of the files "
        "stay out of the new file; their codes are listed in the console. A cache without a final but with coordinates in the "
        "text of its note is offered in a window first: tick those whose coordinates are the final. That is then written into "
        "the note as well. A final stated by a file is never replaced.\n\n"
        "For the final as a waypoint, the default coordinates are needed as well. When the files do not have them (the Garmin "
        "format, sometimes single caches of c:geo), the app offers to look them up on Geocaching.com.\n\n"
        "Logs of other people are not copied: they make up most of the size and c:geo downloads them again.\n\n"
        "Cache types: switched-off types stay out of the new file (together with their additional waypoints). A cache whose "
        "type the file does not state is always kept. The choice is remembered.\n\n"
        "A cache found in several files is written once: the data of all files are combined, the longer note and the "
        "fuller record win. The \"Save as\" path is remembered until you change it. An existing file is overwritten only "
        "after you confirm.",
    ),
    "accounts": (
        "Geocaching accounts",
        "Accounts you can switch between in the header. The password is only needed for automatic "
        "login; a saved session (cookies) is reused so you do not have to log in again.\n\n"
        "The default account is used on startup. Drag ☰ to reorder.",
    ),
    "log_templates": (
        "Log templates",
        "Ready-made log texts for the Template drop-down in Bulk log caches. Pick one and it is "
        "copied into the Log text box where you can still edit it.",
    ),
    "type_filter": (
        "Cache type filter",
        "Click an icon to switch that cache type on or off.\n\n"
        "Lit icon – caches of this type are processed.\n"
        "Dark icon – caches of this type are SKIPPED.\n\n"
        "Icons (left to right): Traditional, Multi-cache, Mystery, Letterbox, Wherigo, EarthCache, "
        "Non-physical caches (Virtual, Locationless, Webcam), Events (Event, CITO, Mega, Giga, ...).\n\n"
        "\"Select all\" lights every icon, \"Clear all\" darkens them all. The filter on the Logging tab applies to creating, editing and deleting logs, "
        "sending drafts and Copy user. The coordinate upload tab has its own filter.\n\n"
        "The type comes from the GPX file when it has one, otherwise it is looked up on Geocaching.com "
        "(one extra request per cache). A cache whose type cannot be determined is never skipped.",
    ),
    "safety": (
        "Safety & anti-detection pacing",
        "Geocaching.com does not like automation, so requests are spaced out.\n\n"
        "Min / Max delay – a random pause between two caches (in seconds).\n"
        "Breather – a longer pause after every N caches.\n\n"
        "Lower values are faster but increase the risk of rate limits (HTTP 429), bot challenges "
        "or account restrictions. If unsure, keep the defaults.",
    ),
    "geodeep": (
        "Geodeep notes",
        "GPX files exported from Geodeep carry extra structured fields in the cache notes. "
        "Tick the fields that should be copied into the personal note uploaded to the website.\n\n"
        "Nothing ticked = the note is uploaded exactly as it is in the file.",
    ),
    "updates": (
        "Application updates",
        "Checks GitHub for a newer release of GC Autologger.\n\n"
        "Update automatically – before the window opens the app looks for a newer release and, if there is one, "
        "installs it and restarts, so you always work in the newest version (the start takes a few seconds longer then). If the update "
        "cannot be done (no network, no write permission) the app just starts as it is; a version is tried only once.\n"
        "Not ticked – a newer version only shows up on this page and in the console, you install it with the button.\n\n"
        "Windows .exe – the new exe is downloaded, checked (size and, when the release publishes one, "
        "its SHA-256 checksum) and swapped in when you press Restart. The previous exe is kept as a "
        "backup if the swap fails.\n\n"
        "Source / git checkout – a git checkout is fast-forwarded to the release tag; a plain source "
        "folder gets the release files copied over (config.json, cookies and runs/ are never touched).",
    ),
    "ai": (
        "AI assistant",
        "Optional. Drafts answers to EarthCache / Virtual questions from the listing text and your "
        "personal note. You always review and edit the result before anything is sent.\n\n"
        "Provider, model and API key are yours; the listing text and your note are sent to the "
        "provider you choose. Default source decides whether the answer box starts from your note "
        "or from the AI.\n\n"
        "Assistants – you can save several (for example Gemini, Groq, your university server). Set default "
        "chooses the one used for AI answers (in the answer window you can pick another one for the current run); drag the handle to reorder. The eye button shows or hides the key. "
        "Without an API key nothing is sent and the cache note is used.\n\n"
        "Setting up an OpenAI-compatible service (Provider: OpenAI / MetaCentrum / Custom):\n"
        "• Groq (free key at console.groq.com) – Base URL https://api.groq.com/openai/v1, model e.g. "
        "llama-3.3-70b-versatile\n"
        "• OpenRouter (free models end with :free) – https://openrouter.ai/api/v1\n"
        "• xAI Grok (paid credit) – https://api.x.ai/v1, model name from the xAI console\n"
        "• MetaCentrum / e-INFRA CZ – the address you were given (e.g. https://llm.metacentrum.cz/v1)\n"
        "Paste the key, press Test connection, then Save (the settings page itself saves automatically). Model names change, so copy the "
        "current one from the provider's model list.",
    ),
}

_open = {"win": None, "key": None}


def _close() -> None:
    win = _open["win"]
    _open["win"] = None
    _open["key"] = None
    if win is not None:
        try:
            win.destroy()
        except Exception:
            pass


def show_help(anchor, key: str) -> None:
    """Open (or toggle) the help window for `key` next to the `anchor` widget."""
    if _open["win"] is not None:
        same = _open["key"] == key
        _close()
        if same:
            return

    title, body = i18n.help_text(key) or HELP_TEXTS.get(key, ("Help", "No help available for this item."))
    if i18n.help_text(key) is None:
        title, body = tr(title), tr(body)
    root = anchor.winfo_toplevel()

    win = ctk.CTkToplevel(root)
    win.title(title)
    win.resizable(False, False)
    win.transient(root)
    win.configure(fg_color=theme.CARD_BG)
    win.protocol("WM_DELETE_WINDOW", _close)
    win.bind("<Escape>", lambda _e: _close())

    ctk.CTkLabel(
        win, text=title, font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
    ).pack(fill="x", padx=18, pady=(14, 6))
    ctk.CTkLabel(
        win, text=body, justify="left", anchor="w", wraplength=380, font=ctk.CTkFont(size=12)
    ).pack(fill="x", padx=18, pady=(0, 10))
    ctk.CTkButton(win, text=tr("Got it"), width=90, command=_close).pack(anchor="e", padx=18, pady=(0, 14))

    # Place it just right of the "?" button, kept on screen
    win.update_idletasks()
    try:
        x = anchor.winfo_rootx() + anchor.winfo_width() + 8
        y = anchor.winfo_rooty() - 6
        x = max(0, min(x, win.winfo_screenwidth() - win.winfo_reqwidth() - 20))
        y = max(0, min(y, win.winfo_screenheight() - win.winfo_reqheight() - 80))
        win.geometry(f"+{x}+{y}")
    except Exception:
        pass

    _open["win"] = win
    _open["key"] = key
    win.after(150, lambda: win.winfo_exists() and win.focus_set())


def help_button(parent, key: str) -> ctk.CTkButton:
    """Create a small round "?" button (not yet placed – caller packs/grids it)."""
    btn = ctk.CTkButton(
        parent,
        text="?",
        width=22,
        height=22,
        corner_radius=11,
        font=ctk.CTkFont(size=12, weight="bold"),
        fg_color=theme.CARD_BORDER,
        hover_color=theme.ACCENT_BLUE,
        text_color=theme.TEXT_MUTED,
    )
    btn.configure(command=lambda: show_help(btn, key))
    return btn


def section_header(parent, text: str, help_key: str = None, size: int = 14, pady=(10, 4), padx: int = 12) -> ctk.CTkFrame:
    """A bold section title with an optional "?" next to it (packed, left-aligned)."""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(anchor="w", padx=padx, pady=pady)
    ctk.CTkLabel(row, text=text, font=ctk.CTkFont(weight="bold", size=size)).pack(side="left")
    if help_key:
        help_button(row, help_key).pack(side="left", padx=(8, 0))
    return row
