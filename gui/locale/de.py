"""German UI texts. Key = English source text of core.i18n.tr(); placeholders in {braces} must stay unchanged."""
CATALOG = {}
HELP = {}

CATALOG.update({
    "{tokens} tokens": "{tokens} Token",
    "reasoning effort: {level}": "Denkaufwand: {level}",
    "0 - thinking off": "0 – Denken aus",
    "Name:": "Name:",
    "Provider:": "Anbieter:",
    "Base URL (optional):": "Basis-URL (optional):",
    "Model name:": "Modellname:",
    "API key:": "API-Schlüssel:",
    "Thinking budget:": "Denk-Budget:",
    "Choose a model": "Modell auswählen",
    "Edit AI assistant": "KI-Assistent bearbeiten",
    "Add AI assistant": "KI-Assistent hinzufügen",
    "e.g. Groq": "z. B. Groq",
    "e.g. https://api.groq.com/openai/v1 (empty = OpenAI)": "z. B. https://api.groq.com/openai/v1 (leer = OpenAI)",
    "e.g. gpt-4o-mini or llama-3.3-70b-versatile": "z. B. gpt-4o-mini oder llama-3.3-70b-versatile",
    "Load list": "Liste laden",
    "Paste the API key / token here": "API-Schlüssel / Token hier einfügen",
    "Test connection": "Verbindung testen",
    "AI models": "KI-Modelle",
    "Paste the API key first, the list is read with it.": "Zuerst den API-Schlüssel einfügen, die Liste wird damit abgerufen.",
    "Loading...": "Lade...",
    "Asking the service for its models...": "Frage den Dienst nach seinen Modellen...",
    "Search…": "Suchen…",
    "AI assistant": "KI-Assistent",
    "Give the assistant a name.": "Gib dem Assistenten einen Namen.",
    "There is already an assistant called '{item}'.": "Es gibt bereits einen Assistenten namens '{item}'.",
    "AI test": "KI-Test",
    "Enter an API key first.": "Zuerst einen API-Schlüssel eingeben.",
    "Testing...": "Teste...",
    "Contacting the AI service...": "Kontaktiere den KI-Dienst...",
    "low": "niedrig",
    "medium": "mittel",
    "high": "hoch",
    "Only Gemini and OpenAI o-series models use this setting.": "Diese Einstellung nutzen nur Gemini- und OpenAI-o-Modelle.",
    "Passed on as the reasoning effort (low / medium / high).": "Wird als Denkaufwand weitergegeben (niedrig / mittel / hoch).",
    "The key is stored in config.json on this computer and sent only to the service above.": "Der Schlüssel wird in config.json auf diesem Computer gespeichert und nur an den oben genannten Dienst gesendet.",
    "Save": "Speichern",
    "Cancel": "Abbrechen",
    "Not used by this model": "Von diesem Modell nicht verwendet",
    "Not supported by this model": "Von diesem Modell nicht unterstützt",
    "How many tokens the model may spend thinking before it answers. More is slower and costs more of the free quota; short answers from a listing need little.": "Wie viele Token das Modell zum Nachdenken verwenden darf, bevor es antwortet. Mehr ist langsamer und verbraucht mehr vom kostenlosen Kontingent; kurze Antworten aus einem Listing brauchen wenig.",
    "{count} models available.": "{count} Modelle verfügbar.",
    "Failed: {error}": "Fehlgeschlagen: {error}",
    "Works: {msg}": "Funktioniert: {msg}",
    "This model always thinks.": "Dieses Modell denkt immer nach.",
    "Answer to the cache owner": "Antwort an den Cache-Owner",
    "Generating answers with AI…": "Erzeuge Antworten mit KI…",
    "Listing and notes: {gc} - {name}": "Listing und Notizen: {gc} - {name}",
    "Listing and notes": "Listing und Notizen",
    "Copy listing": "Listing kopieren",
    "Auto-send": "Automatisch senden",
    "Send answer": "Antwort senden",
    "Skip": "Überspringen",
    "Note": "Notiz",
    "AI": "KI",
    "Blank": "Leer",
    "No AI assistant set up": "Kein KI-Assistent eingerichtet",
    "AI answers need an AI assistant with an API key.\n\nOpen Config & accounts -> AI Assistant, add a key (free ones: Groq, OpenRouter, Google AI Studio) and press Test AI Connection. Until then use the cache note or write the answers yourself.": "KI-Antworten brauchen einen KI-Assistenten mit API-Schlüssel.\n\nÖffne Einstellungen & Konten -> KI-Assistent, füge einen Schlüssel hinzu (kostenlose: Groq, OpenRouter, Google AI Studio) und drücke Verbindung testen. Bis dahin die Cache-Notiz verwenden oder die Antworten selbst schreiben.",
    "(no personal note)": "(keine persönliche Notiz)",
    "(no listing text available)": "(kein Listing-Text verfügbar)",
    "Send answer & log": "Antwort senden und loggen",
    "Skip answer & log": "Antwort überspringen und loggen",
    "Sent to {owner} through the Geocaching message center.": "An {owner} über das Nachrichtenzentrum von Geocaching gesendet.",
    "Owner": "Owner",
    "Your answers": "Deine Antworten",
    "Template": "Vorlage",
    "Fill from": "Füllen aus",
    "Assistant": "Assistent",
    "Message preview": "Nachrichtenvorschau",
    "AI generation": "KI-Erzeugung",
    "Failed to generate answers with AI:\n\n{res}\n\nReverted to the cache note.": "Die Antworten konnten nicht mit KI erzeugt werden:\n\n{res}\n\nZurück auf die Cache-Notiz gesetzt.",
    "Personal note": "Persönliche Notiz",
    "Listing": "Listing",
    "Copy all": "Alles kopieren",
    "Close": "Schließen",
    "[Keep original]": "[Unverändert]",
    "Bulk log caches": "Massen-Loggen",
    "Upload coordinates": "Koordinaten hochladen",
    "Ignore list": "Ignorierliste",
    "Config & accounts": "Einstellungen & Konten",
    "GC Autologger v{APP_VERSION}": "GC Autologger v{APP_VERSION}",
    "GC Autologger - setup required": "GC Autologger – Einrichtung erforderlich",
    "▶ Resume upload": "▶ Hochladen fortsetzen",
    "Discard": "Verwerfen",
    "Create logs": "Logs erstellen",
    "▶ Resume logging": "▶ Loggen fortsetzen",
    "Open answer window": "Antwortfenster öffnen",
    "Ignore list management (Add / Remove caches)": "Ignorierliste verwalten (Caches hinzufügen / entfernen)",
    "Geocaching accounts": "Geocaching-Konten",
    "Log templates": "Log-Vorlagen",
    "Answer templates (EarthCache / Virtual)": "Antwortvorlagen (EarthCache / Virtual)",
    "AI Assistant (EarthCache / Virtual Answers)": "KI-Assistent (Antworten für EarthCache / Virtual)",
    "Geodeep notes": "Geodeep-Notizen",
    "Safety & anti-detection pacing": "Sicherheit & Abstände gegen Erkennung",
    "Configuration file": "Konfigurationsdatei",
    "Appearance & language": "Darstellung & Sprache",
    "Edit account": "Konto bearbeiten",
    "Discard checkpoint": "Zwischenstand verwerfen",
    "Discard progress from the unfinished upload?": "Fortschritt des unfertigen Hochladens verwerfen?",
    "Discard progress from the unfinished bulk logging?": "Fortschritt des unfertigen Massen-Loggens verwerfen?",
    "Import caches from Geocaching List": "Caches aus einer Geocaching-Liste importieren",
    "Copy user": "Benutzer kopieren",
    "My finds": "Meine Funde",
    "Date": "Datum",
    "End date": "Enddatum",
    "Caches loaded": "Caches geladen",
    "Loaded {count} caches into the GC codes box.": "{count} Caches wurden in das GC-Code-Feld geladen.",
    "Delete account": "Konto löschen",
    "Remove this account from configuration?": "Dieses Konto aus der Konfiguration entfernen?",
    "Edit template": "Vorlage bearbeiten",
    "Add Answer Template": "Antwortvorlage hinzufügen",
    "Edit Answer Template": "Antwortvorlage bearbeiten",
    "Add AI System Prompt": "KI-System-Prompt hinzufügen",
    "Edit System Prompt": "System-Prompt bearbeiten",
    "Reset prompts": "Prompts zurücksetzen",
    "Reset all system prompts to default (🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch)?": "Alle System-Prompts auf Standard zurücksetzen (🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch)?",
    "{status}: {success} OK, {failed} failed": "{status}: {success} OK, {failed} fehlgeschlagen",
    "{title} Error": "{title} – Fehler",
    "An unexpected error occurred during {title}:\n\n{error_msg}": "Bei „{title}“ ist ein unerwarteter Fehler aufgetreten:\n\n{error_msg}",
    "CustomTkinter is required for the modern GUI.": "Für die moderne Oberfläche wird CustomTkinter benötigt.",
    "Please run the following command in your terminal:\n\npip install -r requirements.txt\n(or: pip install customtkinter requests Pillow)": "Bitte führe im Terminal diesen Befehl aus:\n\npip install -r requirements.txt\n(oder: pip install customtkinter requests Pillow)",
    "OK / Exit": "OK / Beenden",
    "● Connecting...": "● Verbinde...",
    "Login / re-auth": "Anmelden / erneut",
    "No accounts": "Keine Konten",
    "Active account:": "Aktives Konto:",
    "Select GPX/LOC file(s)...": "GPX/LOC-Dateien auswählen...",
    "Upload personal notes": "Persönliche Notizen hochladen",
    "Upload mode:": "Upload-Modus:",
    "Complete overwrite": "Komplett überschreiben",
    "Only unmodified": "Nur unveränderte",
    "No GPX file loaded yet. Choose a file or folder above.": "Noch keine GPX-Datei geladen. Wähle oben eine Datei oder einen Ordner.",
    "▶ Start upload": "▶ Upload starten",
    "Permanently deletes all your logs on the listed GC codes.": "Löscht alle deine Logs bei den aufgeführten GC-Codes dauerhaft.",
    "Log type:": "Log-Typ:",
    "Log date:": "Log-Datum:",
    "DD-MM-YYYY": "TT-MM-JJJJ",
    "Today": "Heute",
})

CATALOG.update({
    "Template:": "Vorlage:",
    "Log text:": "Log-Text:",
    "Cache types:": "Cache-Typen:",
    "Send answers:": "Antworten:",
    "▶ Start bulk logging": "▶ Massen-Loggen starten",
    "Empty source list on ignore": "Quellliste beim Ignorieren leeren",
    "Current version: v{APP_VERSION}": "Aktuelle Version: v{APP_VERSION}",
    "Update automatically": "Automatisch aktualisieren",
    "Checking for updates...": "Suche nach Updates...",
    "Installing version {version}...": "Version {version} wird installiert...",
    "Check for updates now": "Jetzt nach Updates suchen",
    "Status: Not checked yet": "Status: Noch nicht geprüft",
    "New version available!": "Neue Version verfügbar!",
    "Download and install update": "Update herunterladen und installieren",
    "Release notes on GitHub": "Versionshinweise auf GitHub",
    "Restart application now": "Anwendung jetzt neu starten",
    "Username": "Benutzername",
    "Password (optional)": "Passwort (optional)",
    "New log template text...": "Text der neuen Log-Vorlage...",
    "Templates for sending answers to cache owners. Use [...] where answers will be inserted, and {username} for your username.": "Vorlagen für Nachrichten mit Antworten an Cache-Owner. Schreibe [...] dorthin, wo die Antworten eingefügt werden, und {username} für deinen Benutzernamen.",
    "Save several AI assistants and choose the default one. Works with Google Gemini and any OpenAI-compatible service (OpenAI, Groq, OpenRouter, MetaCentrum, xAI Grok ...). Drag to reorder.": "Speichere mehrere KI-Assistenten und wähle den Standard aus. Funktioniert mit Google Gemini und jedem OpenAI-kompatiblen Dienst (OpenAI, Groq, OpenRouter, MetaCentrum, xAI Grok ...). Reihenfolge per Ziehen ändern.",
    "Date added": "Hinzugefügt am",
    "Drive in": "Anfahrt mit dem Auto",
    "Verified": "Verifiziert",
    "Notes": "Notizen",
    "Tip: If you are not sure what you are doing, do not modify these values. The default timings are carefully tuned to prevent rate limits and bot challenges.": "Tipp: Wenn du dir nicht sicher bist, ändere diese Werte nicht. Die Standardzeiten sind sorgfältig abgestimmt, damit weder Anfragelimits noch Bot-Prüfungen ausgelöst werden.",
    "Copy config file path": "Pfad der Konfigurationsdatei kopieren",
    "Copy diagnostics": "Diagnose kopieren",
    "Copied ✓": "Kopiert ✓",
    "Default account": "Standardkonto",
    "Ready": "Bereit",
    "ETA: --:--": "Verbleibend: --:--",
    "Export": "Exportieren",
    "Log is currently empty.": "Das Protokoll ist derzeit leer.",
    "Log successfully exported to:\n{path}": "Protokoll erfolgreich exportiert nach:\n{path}",
    "Login": "Anmeldung",
    "Please select or add an account first.": "Bitte zuerst ein Konto auswählen oder hinzufügen.",
    "Account '{username}' has no password configured. Passwordless accounts can only be used as copy targets.": "Für das Konto '{username}' ist kein Passwort hinterlegt. Konten ohne Passwort können nur als Kopierquelle verwendet werden.",
    "Select GPX / LOC file(s)": "GPX- / LOC-Dateien auswählen",
    "Loaded {count} caches ({with_coords} with coords, {notes_count} with notes){filter_msg}.": "{count} Caches geladen ({with_coords} mit Koordinaten, {notes_count} mit Notizen){filter_msg}.",
    "Upload": "Hochladen",
    "No waypoints loaded. Choose a GPX file first.": "Keine Wegpunkte geladen. Wähle zuerst eine GPX-Datei.",
    "Please select at least one item to upload (Coordinates or Personal notes).": "Bitte mindestens einen Eintrag zum Hochladen auswählen (Koordinaten oder persönliche Notizen).",
    "https://www.geocaching.com/plan/lists/BMDQMZP or BMDQMZP": "https://www.geocaching.com/plan/lists/BMDQMZP oder BMDQMZP",
    "Refresh": "Aktualisieren",
    "Fetch caches": "Caches abrufen",
    "Log caches": "Caches loggen",
    "No valid GC codes found. Please paste GC codes or import a GPX.": "Keine gültigen GC-Codes gefunden. Bitte GC-Codes einfügen oder eine GPX-Datei importieren.",
    "Log the same caches as another user": "Dieselben Caches wie ein anderer Benutzer loggen",
    "Load my finds from a date range": "Meine Funde aus einem Zeitraum laden",
    "[Custom user...]": "[Anderer Benutzer...]",
    "Select GPX / LOC file(s) to import": "GPX- / LOC-Dateien zum Importieren auswählen",
    "Ignore": "Ignorieren",
    "No GC codes found to ignore.": "Keine GC-Codes zum Ignorieren gefunden.",
    "Confirm": "Bestätigen",
    "Add {count} caches to Ignore list?{confirm_extra}": "{count} Caches zur Ignorierliste hinzufügen?{confirm_extra}",
    "Un-ignore": "Nicht mehr ignorieren",
    "No GC codes found to un-ignore.": "Keine GC-Codes gefunden, die nicht mehr ignoriert werden sollen.",
    "Remove {count} caches from Ignore list (un-ignore)?": "{count} Caches aus der Ignorierliste entfernen?",
    "Session invalid": "Sitzung ungültig",
    "Please log in first to fetch ignored caches.": "Bitte zuerst anmelden, um ignorierte Caches abzurufen.",
    "Preparing...": "Bereite vor...",
    "Starting download from GitHub...": "Starte Download von GitHub...",
    "Account": "Konto",
    "Username is required.": "Der Benutzername ist erforderlich.",
    "Log template": "Log-Vorlage",
    "Template text cannot be empty.": "Der Vorlagentext darf nicht leer sein.",
    "This template already exists.": "Diese Vorlage existiert bereits.",
    "Delete template": "Vorlage löschen",
    "Remove this template?\n\"{display_snip}\"": "Diese Vorlage entfernen?\n\"{display_snip}\"",
    "e.g. S partou": "z. B. Mit Freunden",
    "Remove answer template '{name}'?": "Antwortvorlage '{name}' entfernen?",
    "e.g. 🇫🇷 Français": "z. B. 🇫🇷 Français",
    "Delete prompt": "Prompt löschen",
    "Remove system prompt '{name}'?": "System-Prompt '{name}' entfernen?",
    "Delete assistant": "Assistent löschen",
    "Delete the AI assistant '{name}' including its API key?": "KI-Assistent '{name}' samt API-Schlüssel löschen?",
    "The default AI assistant has no API key yet, so the cache note stays the default source. Add a key (Edit on the assistant) and choose AI again.": "Der Standard-KI-Assistent hat noch keinen API-Schlüssel, daher bleibt die Cache-Notiz die Standardquelle. Füge einen Schlüssel hinzu (Bearbeiten beim Assistenten) und wähle KI erneut.",
    "Stopped": "Gestoppt",
    "Done": "Fertig",
    "Operation complete": "Vorgang abgeschlossen",
    "{title} complete!": "{title} – abgeschlossen!",
    "{title} completed with errors": "{title} – mit Fehlern abgeschlossen",
    "Exit": "Beenden",
    "An operation is currently running. Stop and exit?": "Es läuft gerade ein Vorgang. Stoppen und beenden?",
    "Edit logs": "Logs bearbeiten",
    "Send drafts": "Entwürfe senden",
    "Delete logs": "Logs löschen",
    "▶ Delete logs": "▶ Logs löschen",
    "Restart": "Neustart",
    "An operation is currently running. Stop it and restart?": "Es läuft gerade ein Vorgang. Stoppen und neu starten?",
    "(DEFAULT)": "(STANDARD)",
    "[Copy only / no pwd]": "[nur Kopieren / ohne Passwort]",
    "Delete": "Löschen",
    "Edit": "Bearbeiten",
    "Username cannot be empty.": "Der Benutzername darf nicht leer sein.",
    "No files selected or path not found.": "Keine Dateien ausgewählt oder Pfad nicht gefunden.",
    "Resume upload": "Hochladen fortsetzen",
    "Source file was moved or deleted:\n{file_path}\nPlease re-select the file.": "Die Quelldatei wurde verschoben oder gelöscht:\n{file_path}\nBitte die Datei erneut auswählen.",
    "-- Select from profile lists --": "-- Aus Profillisten wählen --",
    "Empty list after ignoring (remove items from list)": "Liste nach dem Ignorieren leeren (Einträge aus der Liste entfernen)",
    "Loading lists from profile...": "Lade Listen aus dem Profil...",
    "Fetching geocaches from list {ref_code}...": "Rufe Caches aus der Liste {ref_code} ab...",
    "Log date": "Log-Datum",
    "A log cannot be dated in the future.": "Ein Log kann nicht in der Zukunft datiert werden.",
    "Confirm delete logs": "Löschen der Logs bestätigen",
    "Are you sure you want to permanently delete your log(s) for {count} cache(s)?\n\nThis cannot be undone. Continue?": "Möchtest du deine Logs bei {count} Cache(s) wirklich dauerhaft löschen?\n\nDas kann nicht rückgängig gemacht werden. Fortfahren?",
    "Warning": "Warnung",
    "You selected 'Needs archive'. This alerts reviewers to ALL listed caches. Continue?": "Du hast „Benötigt Archivierung“ gewählt. Damit werden die Reviewer auf ALLE aufgeführten Caches aufmerksam gemacht. Fortfahren?",
    "Password mode": "Passwort-Modus",
    "Username to copy from": "Benutzer, von dem kopiert wird",
    "Target password:": "Passwort des Zielkontos:",
    "(Account password)": "(Kontopasswort)",
    "Enter the dates as DD-MM-YYYY.": "Gib die Daten als TT-MM-JJJJ ein.",
    "The end date cannot be earlier than the start date.": "Das Enddatum darf nicht vor dem Startdatum liegen.",
    "Import": "Importieren",
    "No GC codes found in selected file(s).": "In den ausgewählten Dateien wurden keine GC-Codes gefunden.",
    "Checking GitHub...": "Prüfe GitHub...",
    "Connecting to GitHub...": "Verbinde mit GitHub...",
    "Released on: {date}": "Veröffentlicht am: {date}",
    "(Default / First prompt)": "(Standard / erster Prompt)",
    "Answer Template": "Antwortvorlage",
    "Template name cannot be empty.": "Der Vorlagenname darf nicht leer sein.",
    "A template named '{name}' already exists.": "Eine Vorlage namens '{name}' existiert bereits.",
    "You must keep at least one answer template configured.": "Mindestens eine Antwortvorlage muss eingerichtet bleiben.",
    "System Prompt": "System-Prompt",
    "Prompt name cannot be empty.": "Der Prompt-Name darf nicht leer sein.",
    "Prompt text cannot be empty.": "Der Prompt-Text darf nicht leer sein.",
    "A prompt named '{name}' already exists.": "Ein Prompt namens '{name}' existiert bereits.",
    "You must keep at least one system prompt configured.": "Mindestens ein System-Prompt muss eingerichtet bleiben.",
    "The default assistant has no API key yet, so AI answers are off (the cache note is used instead). Press Edit, choose the provider and paste Base URL, model and key (free keys: Groq, OpenRouter, Google AI Studio). Press ? for step-by-step help.": "Der Standardassistent hat noch keinen API-Schlüssel, daher sind KI-Antworten aus (stattdessen wird die Cache-Notiz verwendet). Drücke Bearbeiten, wähle den Anbieter und füge Basis-URL, Modell und Schlüssel ein (kostenlose Schlüssel: Groq, OpenRouter, Google AI Studio). Eine Schritt-für-Schritt-Hilfe findest du hinter dem ?.",
    "Answer to owner pending: {gc}": "Antwort an den Owner ausstehend: {gc}",
    "Auto-sending answers to cache owners...": "Sende Antworten automatisch an die Cache-Owner...",
    "ETA: {m:02d}m {s:02d}s": "Verbleibend: {m:02d} min {s:02d} s",
    "Error: {item}": "Fehler: {item}",
    "OK": "OK",
    "GC Autologger": "GC Autologger",
    "GPX / LOC source:": "GPX- / LOC-Quelle:",
    "Browse file(s)": "Dateien durchsuchen",
    "Load items": "Einträge laden",
    "Upload data:": "Daten hochladen:",
    "Action:": "Aktion:",
    "Target GC codes (from GPX or paste here):": "Ziel-GC-Codes (aus GPX oder hier einfügen):",
})

CATALOG.update({
    "Omit archived": "Archivierte auslassen",
    "Cache status:": "Cache-Status:",
})

CATALOG.update({
    "coordinate upload": "Koordinaten-Upload",
    "bulk logging": "Massen-Logging",
    "ignore run": "Ignorieren-Lauf",
    "un-ignore run": "Lauf zum Entfernen von der Ignorierliste",
    "Unfinished {what}: {done} of {total} done.": "Unvollständig – {what}: {done} von {total} erledigt.",
    "Unfinished run": "Unvollständiger Lauf",
    "There is an unfinished {what}: {done} of {total} done.": "Es gibt einen unvollständigen Vorgang ({what}): {done} von {total} erledigt.",
    "Yes - continue it\nNo - discard it and start the new run\nCancel - do nothing": "Ja – fortsetzen\nNein – verwerfen und den neuen Lauf starten\nAbbrechen – nichts tun",
    "Discard progress from the unfinished {what}?": "Fortschritt des unvollständigen Vorgangs verwerfen ({what})?",
    "Resume": "Fortsetzen",
    "This run belongs to the account '{account}'. Switch to that account first.": "Dieser Lauf gehört zum Konto „{account}“. Wechseln Sie zuerst zu diesem Konto.",
    "▶ Resume": "▶ Fortsetzen",
})

CATALOG.update({
    "+ Add accounts": "+ Konten hinzufügen",
})

CATALOG.update({
    "Also upload for accounts:": "Auch hochladen für Konten:",
    "Also for accounts:": "Auch für Konten:",
    "(add another account with a password in Config & accounts)": "(weiteres Konto mit Passwort unter Einstellungen & Konten hinzufügen)",
    "Upload data of {count} caches?": "Daten von {count} Caches hochladen?",
    "Accounts: {names}": "Konten: {names}",
})

CATALOG.update({
    "Answer {n} of {total}": "Antwort {n} von {total}",
    "Answer {n}": "Antwort Nr. {n}",
    "{left} more to come": "noch {left}",
    "auto-sending": "wird automatisch gesendet",
    "auto-sending, waiting for the next cache...": "wird automatisch gesendet, wartet auf den nächsten Cache...",
    "waiting for the next cache...": "wartet auf den nächsten Cache...",
    "Another operation": "Ein anderer Vorgang",
    "Another operation is active": "Ein anderer Vorgang läuft",
    "Operation paused: {op}. Stop it first (the red stop button), then start this one.": "Pausierter Vorgang: {op}. Beenden Sie ihn zuerst (roter Stopp-Knopf), starten Sie dann diesen.",
    "Operation in progress: {op}. Wait for it to finish or stop it first (the red stop button).": "Laufender Vorgang: {op}. Warten Sie, bis er fertig ist, oder stoppen Sie ihn zuerst (roter Stopp-Knopf).",
})

CATALOG.update({
    "Import from GPX": "GPX-Import",
    "Import from List": "Listen-Import",
    "Clear codes": "Leeren",
    "Drafts are loaded from your Geocaching.com account.": "Entwürfe werden aus deinem Geocaching.com-Konto geladen.",
    "Keep original": "Unverändert",
    "Fetch ignored caches": "Ignorierte Caches abrufen",
    "GC codes to process (from imported files or paste here):": "Zu verarbeitende GC-Codes (aus importierten Dateien oder hier einfügen):",
    "Add to ignore list": "Zur Ignorierliste hinzufügen",
    "Remove from ignore list": "Aus der Ignorierliste entfernen",
    "Application updates": "Anwendungs-Updates",
    "+ Add account": "+ Konto hinzufügen",
    "+ Add log template": "+ Log-Vorlage hinzufügen",
    "+ Add answer template": "+ Antwortvorlage hinzufügen",
    "Enable AI (answer drafting with an AI assistant)": "KI aktivieren (Antwortentwürfe mit einem KI-Assistenten)",
    "+ Add assistant": "+ Assistent hinzufügen",
    "Default source:": "Standardquelle:",
    "AI System Prompts (Multilingual / Custom):": "KI-System-Prompts (mehrsprachig / eigene):",
    "Manage system prompts for different languages. You can assign a specific prompt to each Answer Template.": "Verwalte System-Prompts für verschiedene Sprachen. Jeder Antwortvorlage kannst du einen bestimmten Prompt zuweisen.",
    "+ Add system prompt": "+ System-Prompt hinzufügen",
    "↺ Reset default prompts": "↺ Standard-Prompts zurücksetzen",
    "Select which fields from Geodeep notes to include in personal notes uploaded to the web.\nLeaving all options unchecked copies notes as-is without any modifications.": "Wähle, welche Felder aus den Geodeep-Notizen in die ins Web hochgeladenen persönlichen Notizen übernommen werden.\nSind alle Optionen abgewählt, werden die Notizen unverändert kopiert.",
    "Min delay (sec):": "Min. Verzögerung (s):",
    "Max delay (sec):": "Max. Verzögerung (s):",
    "Breather interval (every N caches):": "Pausenintervall (alle N Caches):",
    "Breather duration (sec):": "Pausendauer (s):",
    "Set defaults": "Standardwerte",
    "Language:": "Sprache:",
    "Theme:": "Design:",
    "Interface size:": "Oberflächengröße:",
    "The change is applied after restarting the app.": "Die Änderung wird nach einem Neustart der App wirksam.",
    "Restart now": "Jetzt neu starten",
    "Set default": "Als Standard festlegen",
    "Edit account '{username}'": "Konto '{username}' bearbeiten",
    "Username:": "Benutzername:",
    "Password:": "Passwort:",
    "Live output console:": "Live-Ausgabekonsole:",
    "Clear": "Leeren",
    "Export log": "Protokoll exportieren",
    "● Authenticating...": "● Authentifiziere...",
    "● Connecting as {username}...": "● Verbinde als {username}...",
    "GPX & LOC files": "GPX- und LOC-Dateien",
    "All files": "Alle Dateien",
    "Text files": "Textdateien",
    "URL or list code:": "URL oder Listencode:",
    "Or select from your profile lists:": "Oder aus deinen Profillisten wählen:",
    "Please enter a valid list URL or code (e.g. BMDQMZP).": "Bitte eine gültige Listen-URL oder einen gültigen Code eingeben (z. B. BMDQMZP).",
    "Enter the log date as DD-MM-YYYY (or leave it empty to keep the original).": "Gib das Log-Datum als TT-MM-JJJJ ein (oder lasse es leer, um das Original beizubehalten).",
    "Start date": "Startdatum",
    "Enter date range": "Zeitraum eingeben",
    "Extract codes with dates": "Codes samt Datum auslesen",
    "Enter a target username.": "Gib einen Ziel-Benutzernamen ein.",
    "Password mode is enabled, but no password was entered.\nPlease enter a password or uncheck Password mode.": "Der Passwort-Modus ist aktiv, aber es wurde kein Passwort eingegeben.\nBitte ein Passwort eingeben oder den Passwort-Modus abwählen.",
    "Select or log in to an account first.": "Wähle zuerst ein Konto aus oder melde dich an.",
    "No release info found on GitHub.": "Auf GitHub wurden keine Release-Informationen gefunden.",
    "Update available: v{version} (released {published_at})": "Update verfügbar: v{version} (veröffentlicht {published_at})",
    "New version available: v{version} ({title})": "Neue Version verfügbar: v{version} ({title})",
    "Application is up to date (v{APP_VERSION}).": "Die Anwendung ist aktuell (v{APP_VERSION}).",
    "Retry update": "Update erneut versuchen",
    "Template Name (e.g. Solo, S partou, Deutsch):": "Vorlagenname (z. B. Solo, S partou, Deutsch):",
    "Opening of the message ({gccode}, {cachename}; empty = none):": "Nachrichtenanfang ({gccode}, {cachename}; leer = keiner):",
    "Template Text (use [...] for answers, {username} for username):": "Vorlagentext ([...] = Platz für die Antworten, {username} = Benutzername):",
    "Edit Template '{name}'": "Vorlage '{name}' bearbeiten",
    "Template Name:": "Vorlagenname:",
    "Prompt Name (e.g. 🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch, Custom):": "Prompt-Name (z. B. 🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch, eigener):",
    "System Prompt Text:": "System-Prompt-Text:",
    "Edit Prompt '{name}'": "Prompt '{name}' bearbeiten",
    "Prompt Name:": "Prompt-Name:",
    "{name} (DEFAULT)": "{name} (STANDARD)",
    "default model": "Standardmodell",
    "ETA: 00:00": "Verbleibend: 00:00",
    "GC Autologger - config.json": "GC Autologger – config.json",
    "▶ Start editing logs": "▶ Log-Bearbeitung starten",
    "▶ Start sending drafts": "▶ Entwürfe senden",
    "No accounts registered. Add one below.": "Keine Konten registriert. Füge unten eines hinzu.",
    "● Connected as {username}": "● Verbunden als {username}",
    "● Login failed": "● Anmeldung fehlgeschlagen",
    "Login failed": "Anmeldung fehlgeschlagen",
    "● Not connected": "● Nicht verbunden",
    "Select account:": "Konto auswählen:",
    "Needed for non-public accounts, or to copy premium caches as a non-premium member.": "Nötig bei nicht öffentlichen Konten oder um Premium-Caches ohne Premium-Mitgliedschaft zu kopieren.",
    "Target username:": "Ziel-Benutzername:",
    "Account:": "Konto:",
    "Fetch & load": "Abrufen und laden",
    "Fetch & prepare logs": "Abrufen und Logs vorbereiten",
    "No templates configured. Add one below.": "Keine Vorlagen vorhanden. Füge unten eine hinzu.",
    "No answer templates configured. Add one below.": "Keine Antwortvorlagen vorhanden. Füge unten eine hinzu.",
    "Assigned AI System Prompt (optional):": "Zugewiesener KI-System-Prompt (optional):",
    "No system prompts configured. Click 'Reset to defaults'.": "Keine System-Prompts vorhanden. Klicke auf „Auf Standard zurücksetzen“.",
    "Show": "Anzeigen",
    "Hide": "Verbergen",
    "• Succeeded: {success}": "• Erfolgreich: {success}",
    "• Failed: {failed}": "• Fehlgeschlagen: {failed}",
    "• Elapsed time: {elapsed:.1f}s": "• Dauer: {elapsed:.1f} s",
    "● Error": "● Fehler",
    "Could not authenticate as '{username}':\n\n{msg}": "Authentifizierung als '{username}' nicht möglich:\n\n{msg}",
    "No lists found or not logged in.": "Keine Listen gefunden oder nicht angemeldet.",
    "Error loading lists: {msg}": "Fehler beim Laden der Listen: {msg}",
    "(not logged in)": "(nicht angemeldet)",
    "no API key": "kein API-Schlüssel",
    "• Skipped (Already modified): {skipped}": "• Übersprungen (bereits geändert): {skipped}",
    "● No account": "● Kein Konto",
    "Loaded {count} list(s) from profile.": "{count} Liste(n) aus dem Profil geladen.",
    "No caches found in list {ref_code}.": "In der Liste {ref_code} wurden keine Caches gefunden.",
    "Error fetching caches: {msg}": "Fehler beim Abrufen der Caches: {msg}",
    "Loaded {count} list(s). Pre-selected '{item}'.": "{count} Liste(n) geladen. '{item}' vorausgewählt.",
    "Select all": "Alle auswählen",
    "Clear all": "Alle abwählen",
    "Got it": "Verstanden",
    "Dark": "Dunkel",
    "Light": "Hell",
    "System": "System",
    "Off": "Aus",
    "Send & log": "Senden + Log",
    "Send & edit": "Senden + ändern",
    "Send & publish": "Senden + posten",
    "Send only": "Nur senden",
    "Found it": "Gefunden",
    "Didn't find it": "Nicht gefunden",
    "Write note": "Hinweis schreiben",
    "Needs maintenance": "Benötigt Wartung",
    "Needs archive": "Benötigt Archivierung",
    "Bulk logging": "Massen-Loggen",
    "Coordinates upload": "Koordinaten-Upload",
    "Bulk delete logs": "Logs massenhaft löschen",
    "Bulk edit logs": "Logs massenhaft bearbeiten",
    "Bulk send drafts": "Entwürfe massenhaft senden",
    "Un-ignore list": "Ignorieren aufheben",
})

CATALOG.update({
    "Delete the drafts after logging": "Entwürfe nach dem Loggen löschen",
    "Log the drafts of {source} as {active} and DELETE them from {source} afterwards?\n\nThe logs are made by {active} (public, with the drafts' photos). A draft is deleted only after its log and all its photos are in.":
        "Die Entwürfe von {source} als {active} loggen und danach aus {source} LÖSCHEN?\n\nDie Logs erstellt {active} (öffentlich, mit den Fotos der Entwürfe). Ein Entwurf wird erst gelöscht, nachdem sein Log und alle Fotos gepostet sind.",
    "Import from console": "Aus Konsole importieren",
    "No GC codes found in the console.": "In der Konsole wurden keine GC-Codes gefunden.",
    "The console mentions {total} GC codes, {bad} of them with an error or warning.\n\nYes = only those {bad}\nNo = all {total}\nCancel = import nothing":
        "Die Konsole nennt {total} GC-Codes, {bad} davon mit Fehler oder Warnung.\n\nJa = nur diese {bad}\nNein = alle {total}\nAbbrechen = nichts importieren",
    "Subtract imported codes": "Importierte Codes abziehen",
    "← Back": "← Zurück",
    "Drafts from account:": "Entwürfe aus Konto:",
    "This account": "Dieses Konto",
    "The drafts of {source} are logged by {active}, with their photos. The drafts stay in {source}; nothing is deleted there.":
        "Die Entwürfe von {source} werden von {active} geloggt, samt Fotos. Die Entwürfe bleiben in {source}; dort wird nichts gelöscht.",
    "Log the drafts of {source} as {active}?\n\nThe logs are made by {active} (public, with the drafts' photos). The drafts themselves stay in {source}.":
        "Die Entwürfe von {source} als {active} loggen?\n\nDie Logs erstellt {active} (öffentlich, mit den Fotos der Entwürfe). Die Entwürfe selbst bleiben in {source}.",
})

CATALOG.update({
    'AI functions are switched off (see Features above).': 'KI-Funktionen sind ausgeschaltet (siehe Funktionen oben).',
    'Add files': 'Dateien hinzufügen',
    'Add folder': 'Ordner hinzufügen',
    'Add the GPX files to merge first.': 'Füge zuerst die zusammenzuführenden GPX-Dateien hinzu.',
    'Browse': 'Durchsuchen',
    'Choose where to save the merged file.': 'Wähle, wo die zusammengeführte Datei gespeichert wird.',
    'Clear list': 'Liste leeren',
    'Copy to a list': 'In eine Liste kopieren',
    'Copy to a list first': 'Zuerst in eine Liste kopieren',
    'Features': 'Funktionen',
    'GPX files': 'GPX-Dateien',
    'Hide the console automatically while the settings are open': 'Konsole automatisch ausblenden, solange die Einstellungen offen sind',
    'Merge': 'Zusammenführen',
    'Merge GPX': 'GPX zusammenführen',
    'Merge GPX files into one': 'GPX-Dateien zu einer zusammenführen',
    'Merging...': 'Führe zusammen...',
    'Name of your bookmark list to copy the caches to (it is created if it does not exist):': 'Name deiner Lesezeichenliste, in die die Caches kopiert werden (sie wird angelegt, falls sie nicht existiert):',
    "You have no bookmark list named '{name}'. Create it now?": 'Du hast keine Lesezeichenliste namens „{name}“. Jetzt anlegen?',
    'No files loaded.': 'Keine Dateien geladen.',
    'Offer the choice to upload coordinates of archived caches too': 'Auswahl anbieten, auch Koordinaten archivierter Caches hochzuladen',
    'Save as:': 'Speichern unter:',
    'Save the merged file as': 'Zusammengeführte Datei speichern unter',
    'Saved {count} caches from {files} file(s) to {path}.': '{count} Caches aus {files} Datei(en) in {path} gespeichert.',
    'Select GPX file(s)': 'GPX-Datei(en) auswählen',
    'The file already exists:\n{path}\nOverwrite it?': 'Die Datei existiert bereits:\n{path}\nÜberschreiben?',
    'Updated to version {version}': 'Auf Version {version} aktualisiert',
    "What's new": 'Was ist neu',
    'Where the merged file is saved...': 'Wo die zusammengeführte Datei gespeichert wird...',
    '{count} duplicate(s) merged.': '{count} Duplikat(e) zusammengeführt.',
    '{count} file(s) could not be read.': '{count} Datei(en) konnten nicht gelesen werden.',
    '{count} file(s) loaded.': '{count} Datei(en) geladen.',
})

CATALOG.update({
    '➕ New list...': '➕ Neue Liste...',
    'Name of the new list': 'Name der neuen Liste',
    'Type a name for the new list.': 'Gib einen Namen für die neue Liste ein.',
    'Bookmark list to copy the caches to before they leave the source list:': 'Lesezeichenliste, in die die Caches kopiert werden, bevor sie die Quellliste verlassen:',
})

CATALOG.update({
    'GPX files:': 'GPX-Dateien:',
    'Select GPX file(s) or a folder...': 'GPX-Dateien oder einen Ordner wählen...',
    '{count} omitted by the cache type filter.': '{count} durch den Cachetyp-Filter ausgelassen.',
})

CATALOG.update({
    '{n} caches had different final coordinates in different files; the one from the later file was kept': 'Bei {n} Caches unterschieden sich die Final-Koordinaten zwischen den Dateien; die der späteren Datei wurden behalten.',
    'The notes of {n} caches differed between files and neither contained the other; the longer one was kept': 'Die Notizen von {n} Caches unterschieden sich zwischen den Dateien, keine enthielt die andere; die längere wurde behalten.',
    'Original coordinates of {n} caches cannot be stored in the {label} flavour and were dropped': 'Die Originalkoordinaten von {n} Caches kann das Format {label} nicht speichern; sie wurden weggelassen.',
    'The note of {n} caches was dropped: the {label} flavour stores a note only together with final coordinates': 'Die Notiz von {n} Caches wurde weggelassen: Das Format {label} speichert eine Notiz nur zusammen mit Final-Koordinaten.',
    'The Cachly flavour stores only the name, type, coordinates and the note: logs, attributes, descriptions, owner, difficulty, terrain and the like of {n} caches were dropped': 'Das Format Cachly speichert nur Name, Typ, Koordinaten und Notiz: Logs, Attribute, Beschreibungen, Besitzer, Schwierigkeit, Gelände und Ähnliches von {n} Caches wurden weggelassen.',
    '{n} additional waypoints (parking, stages ...) were dropped: the Cachly flavour has one waypoint per cache': '{n} zusätzliche Wegpunkte (Parkplatz, Stationen ...) wurden weggelassen: Das Format Cachly hat einen Wegpunkt pro Cache.',
    'GARMIN keeps the note in the short description: {n} caches had their own short description, which was replaced by the note': 'Garmin speichert die Notiz in der Kurzbeschreibung: {n} Caches hatten eine eigene Kurzbeschreibung, sie wurde durch die Notiz ersetzt.',
    '{n} caches have final coordinates but no known original ones; the GSAK flavour marks a correction only together with the original coordinates, so they are stored as plain coordinates': '{n} Caches haben Final-Koordinaten, aber keine bekannten Originalkoordinaten; GSAK kennzeichnet eine Korrektur nur zusammen mit den Originalkoordinaten, daher wurden sie als normale Koordinaten gespeichert.',
    'Own name, date, description and extension data of {n} final waypoints were not kept: the {label} flavour stores the final coordinates in the cache waypoint': 'Eigener Name, Datum, Beschreibung und Erweiterungsdaten von {n} Final-Wegpunkten wurden nicht übernommen: Das Format {label} speichert die Final-Koordinaten im Wegpunkt des Caches.',
    'The own comment of {n} final waypoints differed from the note and was replaced by the note in the {label} flavour': 'Der eigene Kommentar von {n} Final-Wegpunkten unterschied sich von der Notiz und wurde im Format {label} durch die Notiz ersetzt.',
    'GSAK/c:geo extension data (watch, premium, favourite points, emoji ...) of {n} caches is not part of the {label} flavour and was dropped': 'Die GSAK/c:geo-Erweiterungsdaten (Beobachtung, Premium, Favoritenpunkte, Emoji ...) von {n} Caches sind nicht Teil des Formats {label} und wurden weggelassen.',
    'GSAK/c:geo extension data of {n} additional waypoints is not part of the {label} flavour and was dropped': 'Die GSAK/c:geo-Erweiterungsdaten von {n} zusätzlichen Wegpunkten sind nicht Teil des Formats {label} und wurden weggelassen.',
})

CATALOG.update({
    'Final coordinates:': 'Final:',
    "Single coordinates": "Nur eine Koordinate",
    "As a waypoint": "Als Wegpunkt",
    'Leave out caches without a final': 'Caches ohne Final auslassen',
    '{count} without a final left out.': '{count} ohne Final ausgelassen.',
    '{n} of the caches left out have some coordinates in the text of their note - maybe the final. Their codes are in the console.': '{n} der ausgelassenen Caches haben Koordinaten im Text ihrer Notiz, vielleicht das Final. Ihre Codes stehen in der Konsole.',
    'Saved. Good to know:': 'Gespeichert. Zur Information:',
    'It is not certain whether these {n} caches are at the final or at the default coordinates: {codes}. Without a login the program cannot find out.': 'Bei diesen {n} Caches ist nicht sicher, ob sie auf den Final- oder den Standardkoordinaten liegen: {codes}. Ohne Anmeldung kann das Programm es nicht feststellen.',
    'It is not certain whether these {n} caches are at the final or at the default coordinates: {codes}. Their listings could not be read.': 'Bei diesen {n} Caches ist nicht sicher, ob sie auf den Final- oder den Standardkoordinaten liegen: {codes}. Ihre Listings konnten nicht gelesen werden.',
    '{n} caches had further finals at other coordinates; they were written into the note': '{n} Caches hatten weitere Finals auf anderen Koordinaten; sie wurden in die Notiz geschrieben.',
})

CATALOG.update({
    'Finals from notes': 'Finals aus Notizen',
    '{n} caches have no final in the files, only coordinates in the text of the note. Tick those whose coordinates are the final. The doubtful ones are at the top and not ticked. Clicking a note opens the cache on the web.': '{n} Caches haben in den Dateien kein Final, nur Koordinaten im Text der Notiz. Hake die an, bei denen es das Final ist. Die unsicheren stehen oben und sind nicht angehakt. Ein Klick auf die Notiz öffnet den Cache im Web.',
    'the note calls the coordinates wrong': 'die Notiz nennt die Koordinaten falsch',
    'suspiciously far away': 'verdächtig weit weg',
    'several coordinates in the note': 'mehrere Koordinaten in der Notiz',
    'Use none': 'Keine übernehmen',
    'Use selected ({n})': 'Ausgewählte übernehmen ({n})',
    'Final taken from the note: {count}.': 'Final aus der Notiz übernommen: {count}.',
    'Final coordinates taken from the text of this note.': 'Final-Koordinaten aus dem Text dieser Notiz übernommen.',
})

CATALOG.update({
    'The file has only one position of {n} caches (e.g. the Garmin format), so it cannot be told whether it is the final. The coordinates of all of them will be uploaded, even where they are just the default ones.\n\nContinue?':
        'Die Datei hat bei {n} Caches nur eine Position (z. B. das Garmin-Format), daher ist nicht erkennbar, ob es das Final ist. Die Koordinaten aller dieser Caches werden hochgeladen, auch wenn es nur die Standardkoordinaten sind.\n\nFortfahren?',
})

CATALOG.update({
    'The files have only the final of {n} caches, not their default coordinates. To write the final as a waypoint, the default coordinates have to be looked up on Geocaching.com (about {minutes} min).\n\nLook them up?\n\nNo - the merge is cancelled. Without looking up, choose "Single coordinates".':
        'Die Dateien enthalten bei {n} Caches nur das Final, nicht die Standardkoordinaten. Um das Final als Wegpunkt zu speichern, müssen die Standardkoordinaten auf Geocaching.com nachgeschlagen werden (etwa {minutes} Min.).\n\nNachschlagen?\n\nNein – das Zusammenführen wird abgebrochen. Ohne Nachschlagen „Einzelne Koordinaten“ wählen.',
    'Looking up the default coordinates: {done} of {total}':
        'Standardkoordinaten werden nachgeschlagen: {done} von {total}',
    'The merge was cancelled, nothing was written.':
        'Zusammenführen abgebrochen, nichts wurde geschrieben.',
    'Stop looking up':
        'Nachschlagen stoppen',
})

HELP.update({
    "appearance": (
        "Darstellung & Sprache",
        "Sprache – die Sprache der Fenster, Schaltflächen und Hilfetexte der App (Englisch, Tschechisch, Deutsch). "
        "Texte der Live-Ausgabekonsole, die README und alles, was du selbst geschrieben hast (Vorlagen, Prompts), "
        "bleiben unverändert.\n\n"
        "Design – Dunkel, Hell oder System (folgt dem Farbmodus deines Betriebssystems).\n\n"
        "Oberflächengröße – skaliert das ganze Fenster (Text, Schaltflächen, Abstände) von 75 % bis 250 %. Praktisch auf "
        "einem kleinen Touchscreen (z. B. die App in Termux auf dem Handy) oder einem Monitor mit sehr hoher Auflösung. "
        "Bei skriptgesteuertem Start überschreibt die Umgebungsvariable GC_AUTOLOGGER_SCALE=1.5 die Einstellung.\n\n"
        "Alle Einstellungen werden sofort gespeichert und nach einem Neustart der App wirksam (sobald du etwas "
        "änderst, erscheint „Jetzt neu starten“).",
    ),
    "action_mode": (
        "Aktion",
        "Logs erstellen – veröffentlicht für jeden GC-Code einen NEUEN Log mit dem gewählten Log-Typ, Datum und Text.\n\n"
        "Logs bearbeiten – ändert DEINEN BESTEHENDEN Log bei jedem Cache. Lass ein Feld auf „[Original beibehalten]“ "
        "(Datum leer), um den alten Wert zu behalten.\n\n"
        "Entwürfe senden – veröffentlicht die Log-Entwürfe, die in deinem Geocaching.com-Konto warten. Wie bei "
        "„Logs bearbeiten“ kann jedes Feld gesetzt oder auf „[Original beibehalten]“ gelassen werden; beibehaltene "
        "Felder bleiben genau so, wie du sie in der Geocaching-App geschrieben hast. Geänderte Felder werden direkt "
        "nach der Veröffentlichung auf den Log angewendet.\n\n"
        "Logs löschen – löscht deine Logs bei diesen Caches dauerhaft. Es wird vorher um Bestätigung gebeten.\n\n"
        "Einschränkung (Bearbeiten / Löschen): Dein Log wird über die Cache-Seite gefunden. Bei einem Cache nur für "
        "Premium-Mitglieder (Premium Member Only) bekommt ein Konto ohne Premium-Mitgliedschaft dort kein Logbuch; "
        "der Log wird dann als „nicht gefunden“ gemeldet, obwohl er existiert. Logs erstellen und Entwürfe senden "
        "funktionieren; einen solchen Log bearbeitest oder löschst du auf der Website.",
    ),
    "drafts_source": (
        "Entwürfe eines anderen Kontos",
        "„Dieses Konto“ – sendet die Entwürfe des Kontos, mit dem Sie angemeldet sind (normales Verhalten).\n\n"
        "Anderes Konto (die Liste zeigt Ihre weiteren Konten mit gespeichertem Passwort) – die Entwürfe, die in "
        "DIESEM Konto warten, werden als Logs des Kontos veröffentlicht, mit dem Sie angemeldet sind. Die Fotos "
        "jedes Entwurfs werden mitkopiert. Logtyp, Datum und Text eines Entwurfs bleiben unverändert, sofern Sie "
        "sie nicht in den Feldern links festlegen („[Unverändert]“ behält den Wert des Entwurfs).\n\n"
        "Die Entwürfe bleiben in ihrem Ursprungskonto, außer Sie haken „Entwürfe nach dem Loggen löschen“ an: "
        "Ein Entwurf wird dann aus seinem Konto gelöscht, aber erst nachdem sein Log und ALLE Fotos gepostet "
        "wurden (schlägt etwas fehl, bleibt der Entwurf). Die Auswahl wird nicht gespeichert: Jeder Start der "
        "App beginnt mit „Dieses Konto“ und ohne Häkchen.",
    ),
    "subtract_codes": (
        "Importierte Codes abziehen",
        "Normalerweise FÜGEN die Import-Schaltflächen (Import aus GPX / Liste / Konsole, Meine Funde, Benutzer kopieren) Codes zum Feld HINZU (die letzten beiden ersetzen den Inhalt).\n\n"
        "Solange dieses Kästchen angehakt ist, werden diese fünf Schaltflächen rot und ENTFERNEN die Codes stattdessen "
        "aus dem Feld - zum Beispiel, um Caches einer Liste mit Challenges, die Sie nicht erfüllen, auszusortieren. "
        "Ein Code, der nicht im Feld steht, wird einfach übersprungen. Der Cache-Typ-Filter gilt beim Entfernen nicht. "
        "Das Häkchen verschwindet nach einem Import von selbst (der nächste Import fügt wieder hinzu) und wird nicht gespeichert.",
    ),
    "send_answers": (
        "Antworten senden",
        "Bei EarthCaches und Virtual Caches musst du dem Owner Antworten schicken. Diese Zeile ist nur aktiv, "
        "solange das Symbol für EarthCache oder Virtual Cache leuchtet.\n\n"
        "Aus – es wird nichts gesendet.\n"
        "Senden + Log (ändern / posten) – bei jedem EarthCache oder Virtual Cache öffnet sich ein "
        "Antwortfenster mit dem Owner, deiner persönlichen Notiz und dem Listing. Du bearbeitest die Antworten (oder "
        "lässt sie von der KI erzeugen), wählst eine Vorlage und drückst Senden. Die Antworten gehen über das "
        "Nachrichtenzentrum von Geocaching an den Owner und ERST DANACH wird der Log erstellt, sodass nie ein "
        "öffentlicher Log ohne seine Antworten entsteht. Kann die Nachricht nicht gesendet werden, wird der Log NICHT "
        "erstellt und der Cache als fehlgeschlagen gemeldet. „Überspringen“ erstellt den Log ohne Nachricht.\n"
        "Nur senden – sendet nur die Antworten; es wird kein Log erstellt, geändert oder veröffentlicht, daher sind "
        "Log-Typ, Datum, Vorlage und Text ausgegraut. Andere Cache-Typen werden übersprungen.\n\n"
        "Das Antwortfenster versehentlich geschlossen? Drücke „Antwort an den Owner ausstehend“ neben den Schaltflächen Start und ■, "
        "um es zurückzuholen; der Durchlauf wartet auf dich.\n\n"
        "Automatisch senden (Kontrollkästchen im Antwortfenster, zu Beginn eines Durchlaufs immer aus) – prüfe, ob die "
        "erste Antwort gut aussieht, setze den Haken bei Automatisch senden und klicke wie gewohnt auf Senden; alle "
        "folgenden Antworten werden dann ohne Klick gesendet. Bei KI-Antworten wird erst gesendet, nachdem die KI den "
        "Text erzeugt hat. Ist eine Antwort leer oder schlägt die KI fehl, schaltet sich das automatische Senden selbst "
        "aus und wartet auf dich. Haken entfernen oder ■ drücken, um wieder selbst die Kontrolle zu übernehmen.",
    ),
    "answer_templates": (
        "Antwortvorlagen",
        "Der Rahmentext der Nachricht an den Owner. Platzhalter:\n\n"
        "[...]  oder  {answers} – wird durch deine Antworten ersetzt\n"
        "{username} – dein Geocaching-Benutzername\n"
        "{gccode} – der GC-Code\n"
        "{cachename} – der Cache-Name\n\n"
        "Nachrichtenanfang – der Text vor der Nachricht; standardmäßig „Regarding {gccode}: {cachename} – “, derselbe "
        "Anfang, den auch die Geocaching-Website verwendet, damit der Owner weiß, um welchen Cache es geht (das "
        "Nachrichtenzentrum hat kein Feld für den Cache). Du kannst ihn für eine Vorlage übersetzen (z. B. "
        "„Bezüglich {gccode}: {cachename} – “) oder leeren, um keinen zu senden.\n\n"
        "Einer Vorlage kann ein KI-System-Prompt zugewiesen werden (z. B. eine Sprache), der beim Drücken der "
        "KI-Schaltfläche verwendet wird. Nachrichten sind auf 4000 Zeichen begrenzt.",
    ),
    "coords_data": (
        "Daten hochladen",
        "Koordinaten – setzt die „korrigierten Koordinaten“ jedes Caches auf Geocaching.com aus der GPX-/LOC-Datei "
        "(z. B. bei gelösten Mystery-Caches).\n\n"
        "Persönliche Notizen – lädt die in der GPX-Datei gespeicherte Notiz in die persönliche Notiz des Caches auf "
        "der Website hoch.\n\nUnterstützte Dateien: .gpx und .loc (eine oder mehrere Dateien oder ein ganzer Ordner).\n\nKoordinaten – die korrigierten Koordinaten stammen aus einem „Final“-Wegpunkt des Caches (GeoGet, Full, Uni, Pocket Query, c:geo) oder, in einer GSAK-Datei, vom Cache selbst, wenn GSAK sie als korrigiert markiert. Eine .loc-Datei enthält nur die normalen Koordinaten des Caches.\n\nNotizen werden gelesen aus:\n• GSAK-GPX – dem „GSAK“-Notiz-Log oder dem GSAK-Notizfeld\n• c:geo-GPX – der persönlichen Notiz\n• GSAK-Export für Garmin – der Kurzbeschreibung (korrigierte Koordinaten nur, wenn der Export auch die Final-Wegpunkte enthält)\n• GeoGet-/Full-/Uni-Exporten – dem Kommentar des Final-Wegpunkts\n• Groundspeak Pocket Query – nur dem Kommentar eines Final-Wegpunkts (eine Pocket Query enthält deine persönliche Notiz nicht)\n\nGar keine Notiz haben: .loc-Dateien und GPX-Dateien ohne eine der genannten Quellen. In der Datei als archiviert markierte Caches lassen sich mit „Archivierte auslassen“ weglassen.",
    ),
    "coords_mode": (
        "Upload-Modus",
        "Komplett überschreiben – lädt immer hoch und ersetzt alles, was aktuell im Web gesetzt ist.\n\n"
        "Nur unveränderte – prüft zuerst jeden Cache auf Geocaching.com und überspringt die, die bereits korrigierte "
        "Koordinaten haben, sodass deine vorhandenen Lösungen nie überschrieben werden. Langsamer (eine zusätzliche "
        "Anfrage pro Cache).\n\n"
        "Koordinaten werden nur für Caches hochgeladen, die in der Datei ein Final haben. Ein Format mit nur einer Position pro Cache "
        "(z. B. Garmin) lässt das nicht erkennen, daraus wird deshalb alles hochgeladen.",
    ),
    "my_finds": (
        "Meine Funde",
        "Lädt die Caches, die du in einem Zeitraum als gefunden geloggt hast (standardmäßig ein einzelner Tag, oder "
        "Start- und Enddatum, beide einschließlich), in das GC-Code-Feld. Praktisch, um einen ganzen Tag an Logs zu "
        "bearbeiten oder zu löschen, oder um sie in einem anderen Modus weiterzuverwenden.\n\n"
        "Codes samt Datum auslesen gruppiert die Liste nach Tagen; Logs werden dann mit dem Datum ihres Abschnitts "
        "erstellt (oder bearbeitet) und das Feld Log-Datum ist ausgegraut.\n\n"
        "Über Cache-Typen herausgefilterte Caches werden übersprungen.",
    ),
    "copy_user": (
        "Benutzer kopieren",
        "Liest, welche Caches ein anderer Benutzer in einem Zeitraum (Start- und Enddatum) geloggt hat, und lädt sie "
        "in das GC-Code-Feld, damit du dieselben Caches mit dem ausgewählten Konto loggen kannst.\n\n"
        "Ohne Passwort-Modus wird die öffentliche Suche verwendet. Mit Passwort-Modus meldet sich die App als dieser "
        "Benutzer an und liest dessen Log-Tabelle, was auch nicht öffentliche Konten und Premium-Caches abdeckt. "
        "Nur mit Einverständnis des Kontoinhabers verwenden.\n\n"
        "Codes samt Datum auslesen gruppiert die Liste nach Tagen; jeder Cache wird dann mit dem Datum seines "
        "Abschnitts geloggt und das Feld Log-Datum ist ausgegraut.\n\n"
        "Über Cache-Typen herausgefilterte Caches werden übersprungen.",
    ),
    "ignore": (
        "Ignorierliste",
        "Caches auf deiner Ignorierliste werden in deinen Suchen und auf Karten ausgeblendet (eine Premium-Funktion "
        "von Geocaching.com).\n\n"
        "Füge Codes durch Einfügen oder durch Import einer GPX-Datei / Lesezeichenliste hinzu und drücke dann Start. "
        "Bereits ignorierte Caches werden ohne Anfrage übersprungen. „Ignorierte Caches abrufen“ lädt deine aktuelle "
        "Ignorierliste, damit du sie wieder freigeben kannst.\n\n"
        "Eine Liste mit dem Namen „ignore“ wird im Dropdown deiner Listen als erste angezeigt.\n\n"
        "„Zuerst in eine Liste kopieren“: Jeder ignorierte Cache wird zusätzlich in eine Lesezeichenliste deiner Wahl übernommen "
        "(wähle eine deiner Listen oder lege eine neue an; die Wahl wird gemerkt, per Klick auf den Namen änderst du sie). "
        "Zusammen mit „Quellliste beim Ignorieren leeren“ wird der Cache erst nach erfolgreichem Kopieren aus der Quellliste "
        "entfernt - schlägt das Kopieren fehl, bleibt er dort. Praktisch als kurzlebiger „Papierkorb“ für ignorierte Caches. "
        "Beide Häkchen werden gemerkt. Erfordert Premium (Lesezeichenlisten sind eine Premium-Funktion).",
    ),
    "features": (
        "Funktionen",
        "Schalter für Teile der App, die du nicht jeden Tag brauchst.\n\n"
        "KI aktivieren – blendet alle KI-Funktionen ein oder aus (Einstellungen, KI-Antworten). Gespeicherte Assistenten "
        "bleiben erhalten.\n\n"
        "Auswahl anbieten, auch Koordinaten archivierter Caches hochzuladen – archivierte Caches werden beim Koordinaten-"
        "Upload immer ausgelassen. Mit dem Haken erscheint im Tab „Koordinaten hochladen“ die Wahl „Archivierte auslassen“.\n\n"
        "Konsole automatisch ausblenden, solange die Einstellungen offen sind – klappt die Konsole auf der "
        "Einstellungsseite ein und danach wieder aus. Der Pfeil am oberen Rand der Konsole klappt das Protokoll jederzeit ein und aus (die Fortschrittszeile bleibt). "
        "Auf einem zu kleinen Bildschirm ist das Protokoll anfangs eingeklappt.",
    ),
    "gpx_merge": (
        "GPX-Dateien zusammenführen",
        "Lade beliebig viele GPX-Dateien (Dateien durchsuchen, oder Pfade durch „;“ getrennt einfügen) und speichere sie als EINE neue Datei. "
        "Exporte aus c:geo, GSAK, GeoGet, geodeep.club, Cachly, Garmin und Pocket Queries lassen sich mischen.\n\n"
        "Nur eine Koordinate – jeder Cache hat nur eine Position, das Final, genau wie im Garmin-Format. Ein Gerät kann dann "
        "einen gelösten Cache nicht von einem auf den Standardkoordinaten unterscheiden, deshalb werden Mystery, Multi, "
        "Letterbox und Wherigo ohne Final immer weggelassen. Anders als bei Garmin bleibt die Notiz eine persönliche Notiz "
        "(nicht die Kurzbeschreibung), und auch die Originalkoordinaten werden gespeichert, falls bekannt: Daran erkennen "
        "c:geo und GSAK, dass der Cache korrigiert ist.\n\n"
        "Als Wegpunkt – der Cache bleibt auf den Standardkoordinaten und das Final ist ein zusätzlicher Wegpunkt. Hier dürfen "
        "Caches ohne Final in der Datei bleiben, zum Beispiel wegen ihrer Notizen.\n\n"
        "Beides lesen c:geo und GSAK, und beides lässt sich mit dieser App hochladen, samt Notizen. Hat ein Cache korrigierte "
        "Koordinaten und anderswo noch einen Final-Wegpunkt, gelten die korrigierten Koordinaten; der andere Ort kommt in die Notiz.\n\n"
        "Caches ohne Final auslassen – Mysterys, Multis, Letterboxen und Wherigos, deren Final in keiner Datei steht, kommen nicht "
        "in die neue Datei; ihre Codes stehen in der Konsole. Caches mit Koordinaten nur im Text der Notiz bietet zuerst ein "
        "Fenster an: Hake die an, bei denen es das Final ist; das wird dann auch in der Notiz vermerkt. Ein Final aus einer "
        "Datei wird nie ersetzt.\n\n"
        "Für das Final als Wegpunkt braucht es auch die Standardkoordinaten. Fehlen sie in den Dateien (Garmin-Format, manchmal einzelne Caches aus c:geo), bietet "
        "die App an, sie auf Geocaching.com nachzuschlagen.\n\n"
        "Fremde Logs werden nicht kopiert: Sie machen den größten Teil der Datei aus und c:geo lädt sie neu.\n\n"
        "Cachetypen: ausgeschaltete Typen bleiben (mit ihren zusätzlichen Wegpunkten) aus der neuen Datei. Ein Cache, dessen Typ "
        "die Datei nicht nennt, bleibt immer erhalten. Die Auswahl wird gemerkt.\n\n"
        "Ein Cache aus mehreren Dateien wird einmal geschrieben: die Daten aller Dateien werden kombiniert, die längere "
        "Notiz und der vollständigere Eintrag gewinnen. Der Pfad „Speichern unter“ wird gemerkt, bis du ihn änderst. Eine "
        "vorhandene Datei wird erst nach Bestätigung überschrieben.",
    ),
    "accounts": (
        "Geocaching-Konten",
        "Konten, zwischen denen du in der Kopfzeile wechseln kannst. Das Passwort wird nur für die automatische "
        "Anmeldung benötigt; eine gespeicherte Sitzung (Cookies) wird wiederverwendet, damit du dich nicht erneut "
        "anmelden musst.\n\n"
        "Das Standardkonto wird beim Start verwendet. Ziehe ☰, um die Reihenfolge zu ändern.",
    ),
    "log_templates": (
        "Log-Vorlagen",
        "Fertige Log-Texte für die Vorlagen-Auswahl bei „Massen-Loggen“. Wähle eine aus, sie wird in das Feld "
        "Log-Text kopiert und kann dort noch bearbeitet werden.",
    ),
    "type_filter": (
        "Cache-Typ-Filter",
        "Klicke auf ein Symbol, um diesen Cache-Typ ein- oder auszuschalten.\n\n"
        "Leuchtendes Symbol – Caches dieses Typs werden verarbeitet.\n"
        "Dunkles Symbol – Caches dieses Typs werden ÜBERSPRUNGEN.\n\n"
        "Symbole (von links nach rechts): Traditional, Multi-Cache, Mystery, Letterbox, Wherigo, EarthCache, nicht physische "
        "Caches (Virtual, Locationless, Webcam), Events (Event, CITO, Mega, Giga, ...).\n\n"
        "„Alle auswählen“ lässt alle Symbole leuchten, „Alle abwählen“ dunkelt alle ab. Der Filter im Tab Logging gilt für das "
        "Erstellen, Bearbeiten und Löschen von Logs, das Senden von Entwürfen und „Benutzer kopieren“. Der Koordinaten-Upload hat einen eigenen Filter.\n\n"
        "Der Typ stammt aus der GPX-Datei, falls sie einen enthält, sonst wird er auf Geocaching.com nachgeschlagen "
        "(eine zusätzliche Anfrage pro Cache). Ein Cache, dessen Typ nicht bestimmt werden kann, wird nie übersprungen.",
    ),
    "safety": (
        "Sicherheit & Abstände gegen Erkennung",
        "Geocaching.com mag keine Automatisierung, daher werden die Anfragen zeitlich gestreckt.\n\n"
        "Min. / Max. Verzögerung – eine zufällige Pause zwischen zwei Caches (in Sekunden).\n"
        "Pause – eine längere Pause nach jeweils N Caches.\n\n"
        "Niedrigere Werte sind schneller, erhöhen aber das Risiko von Anfragelimits (HTTP 429), Bot-Prüfungen oder "
        "Kontoeinschränkungen. Wenn du unsicher bist, behalte die Standardwerte.",
    ),
    "geodeep": (
        "Geodeep-Notizen",
        "Aus Geodeep exportierte GPX-Dateien enthalten in den Cache-Notizen zusätzliche strukturierte Felder. Setze "
        "den Haken bei den Feldern, die in die ins Web hochgeladene persönliche Notiz kopiert werden sollen.\n\n"
        "Nichts angehakt = die Notiz wird genau so hochgeladen, wie sie in der Datei steht.",
    ),
    "updates": (
        "Anwendungs-Updates",
        "Prüft auf GitHub, ob es eine neuere Version von GC Autologger gibt.\n\n"
        "Automatisch aktualisieren – noch bevor sich das Fenster öffnet, sucht die App nach einer "
        "neueren Version und installiert sie, falls vorhanden, und startet neu; du arbeitest also immer in der neuesten "
        "Version (der Start dauert dann ein paar Sekunden länger). Lässt sich das Update nicht durchführen (kein Netz, keine "
        "Schreibrechte), startet die App einfach wie sie ist; jede Version wird nur einmal versucht.\n"
        "Nicht angehakt – eine neuere Version erscheint nur auf dieser Seite und in der Konsole, du installierst sie mit der Schaltfläche.\n\n"
        "Windows-.exe – die neue Exe wird heruntergeladen, geprüft (Größe und, falls die Version eine "
        "veröffentlicht, ihre SHA-256-Prüfsumme) und beim Drücken von Neu starten ausgetauscht. Die vorherige Exe "
        "bleibt als Sicherung erhalten, falls der Austausch fehlschlägt.\n\n"
        "Quellcode / Git-Checkout – ein Git-Checkout wird auf das Release-Tag vorgespult; in einen einfachen "
        "Quellordner werden die Release-Dateien kopiert (config.json, Cookies und runs/ werden nie angefasst).",
    ),
    "ai": (
        "KI-Assistent",
        "Optional. Entwirft Antworten auf EarthCache- / Virtual-Fragen aus dem Listing-Text und deiner persönlichen "
        "Notiz. Du prüfst und bearbeitest das Ergebnis immer, bevor etwas gesendet wird.\n\n"
        "Anbieter, Modell und API-Schlüssel sind deine; der Listing-Text und deine Notiz werden an den gewählten "
        "Anbieter gesendet. Die Standardquelle bestimmt, ob das Antwortfeld mit deiner Notiz oder mit der KI beginnt.\n\n"
        "Assistenten – du kannst mehrere speichern (zum Beispiel Gemini, Groq, einen Uni-Server). Als Standard "
        "festlegen wählt den Assistenten für KI-Antworten (im Antwortfenster kannst du für den aktuellen Durchlauf "
        "einen anderen wählen); ziehe den Griff, um die Reihenfolge zu ändern. Die Augen-Schaltfläche zeigt oder "
        "verbirgt den Schlüssel. Ohne API-Schlüssel wird nichts gesendet und die Cache-Notiz verwendet.\n\n"
        "Einen OpenAI-kompatiblen Dienst einrichten (Anbieter: OpenAI / MetaCentrum / Eigener):\n"
        "• Groq (kostenloser Schlüssel auf console.groq.com) – Basis-URL https://api.groq.com/openai/v1, Modell z. B. llama-3.3-70b-versatile\n"
        "• OpenRouter (kostenlose Modelle enden auf :free) – https://openrouter.ai/api/v1\n"
        "• xAI Grok (bezahltes Guthaben) – https://api.x.ai/v1, Modellname aus der xAI-Konsole\n"
        "• MetaCentrum / e-INFRA CZ – die Adresse, die du bekommen hast (z. B. https://llm.metacentrum.cz/v1)\n"
        "Schlüssel einfügen, Verbindung testen drücken, dann Speichern (die Einstellungsseite selbst speichert "
        "automatisch). Modellnamen ändern sich, kopiere daher den aktuellen aus der Modellliste des Anbieters.",
    ),
})
