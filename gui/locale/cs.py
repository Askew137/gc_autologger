"""Czech UI texts. Key = English source text of core.i18n.tr(); placeholders in {braces} must stay unchanged."""
CATALOG = {}
HELP = {}

CATALOG.update({
    "{tokens} tokens": "{tokens} tokenů",
    "reasoning effort: {level}": "úsilí při uvažování: {level}",
    "0 - thinking off": "0 – uvažování vypnuto",
    "Name:": "Název:",
    "Provider:": "Poskytovatel:",
    "Base URL (optional):": "Základní URL (volitelné):",
    "Model name:": "Název modelu:",
    "API key:": "API klíč:",
    "Thinking budget:": "Rozpočet na uvažování:",
    "Choose a model": "Vyberte model",
    "Edit AI assistant": "Upravit AI asistenta",
    "Add AI assistant": "Přidat AI asistenta",
    "e.g. Groq": "např. Groq",
    "e.g. https://api.groq.com/openai/v1 (empty = OpenAI)": "např. https://api.groq.com/openai/v1 (prázdné = OpenAI)",
    "e.g. gpt-4o-mini or llama-3.3-70b-versatile": "např. gpt-4o-mini nebo llama-3.3-70b-versatile",
    "Load list": "Načíst seznam",
    "Paste the API key / token here": "Sem vložte API klíč / token",
    "Test connection": "Otestovat připojení",
    "AI models": "AI modely",
    "Paste the API key first, the list is read with it.": "Nejdřív vložte API klíč, seznam se čte jeho pomocí.",
    "Loading...": "Načítám...",
    "Asking the service for its models...": "Ptám se služby na její modely...",
    "Search…": "Hledat…",
    "AI assistant": "AI asistent",
    "Give the assistant a name.": "Pojmenujte asistenta.",
    "There is already an assistant called '{item}'.": "Asistent s názvem '{item}' už existuje.",
    "AI test": "Test AI",
    "Enter an API key first.": "Nejdřív zadejte API klíč.",
    "Testing...": "Testuji...",
    "Contacting the AI service...": "Kontaktuji AI službu...",
    "low": "nízké",
    "medium": "střední",
    "high": "vysoké",
    "Only Gemini and OpenAI o-series models use this setting.": "Toto nastavení využívají jen modely Gemini a řada o od OpenAI.",
    "Passed on as the reasoning effort (low / medium / high).": "Předává se jako úsilí při uvažování (nízké / střední / vysoké).",
    "The key is stored in config.json on this computer and sent only to the service above.": "Klíč je uložený v config.json v tomto počítači a odesílá se jen uvedené službě.",
    "Save": "Uložit",
    "Cancel": "Zrušit",
    "Not used by this model": "Tento model to nepoužívá",
    "Not supported by this model": "Tento model to nepodporuje",
    "How many tokens the model may spend thinking before it answers. More is slower and costs more of the free quota; short answers from a listing need little.": "Kolik tokenů smí model utratit uvažováním, než odpoví. Víc je pomalejší a ukusuje víc z bezplatného limitu; krátké odpovědi z listingu potřebují málo.",
    "{count} models available.": "K dispozici je {count} modelů.",
    "Failed: {error}": "Selhalo: {error}",
    "Works: {msg}": "Funguje: {msg}",
    "This model always thinks.": "Tento model uvažuje vždy.",
    "Answer to the cache owner": "Odpověď majiteli keše",
    "Generating answers with AI…": "Generuji odpovědi pomocí AI…",
    "Listing and notes: {gc} - {name}": "Listing a poznámky: {gc} - {name}",
    "Listing and notes": "Listing a poznámky",
    "Copy listing": "Kopírovat listing",
    "Auto-send": "Automaticky odeslat",
    "Send answer": "Odeslat odpověď",
    "Skip": "Přeskočit",
    "Note": "Poznámka",
    "AI": "AI",
    "Blank": "Prázdné",
    "No AI assistant set up": "Není nastavený AI asistent",
    "AI answers need an AI assistant with an API key.\n\nOpen Config & accounts -> AI Assistant, add a key (free ones: Groq, OpenRouter, Google AI Studio) and press Test AI Connection. Until then use the cache note or write the answers yourself.": "Odpovědi od AI potřebují AI asistenta s API klíčem.\n\nOtevřete Nastavení a účty -> AI asistent, přidejte klíč (bezplatné: Groq, OpenRouter, Google AI Studio) a stiskněte Otestovat připojení. Do té doby použijte poznámku ke keši nebo napište odpovědi sami.",
    "(no personal note)": "(žádná osobní poznámka)",
    "(no listing text available)": "(text listingu není k dispozici)",
    "Send answer & log": "Odeslat odpověď a zalogovat",
    "Skip answer & log": "Přeskočit odpověď a zalogovat",
    "Sent to {owner} through the Geocaching message center.": "Odesláno majiteli {owner} přes zprávy na Geocaching.com.",
    "Owner": "Majitel",
    "Your answers": "Vaše odpovědi",
    "Template": "Šablona",
    "Fill from": "Vyplnit z",
    "Assistant": "Asistent",
    "Message preview": "Náhled zprávy",
    "AI generation": "Generování AI",
    "Failed to generate answers with AI:\n\n{res}\n\nReverted to the cache note.": "Odpovědi se nepodařilo vygenerovat pomocí AI:\n\n{res}\n\nVráceno na poznámku ke keši.",
    "Personal note": "Osobní poznámka",
    "Listing": "Listing",
    "Copy all": "Kopírovat vše",
    "Close": "Zavřít",
    "[Keep original]": "[Beze změny]",
    "Bulk log caches": "Hromadné logování",
    "Upload coordinates": "Nahrát souřadnice",
    "Ignore list": "Ignorované keše",
    "Config & accounts": "Nastavení a účty",
    "GC Autologger v{APP_VERSION}": "GC Autologger v{APP_VERSION}",
    "GC Autologger - setup required": "GC Autologger – je potřeba doinstalovat",
    "▶ Resume upload": "▶ Pokračovat v nahrávání",
    "Discard": "Zahodit",
    "Create logs": "Logovat",
    "▶ Resume logging": "▶ Pokračovat v logování",
    "Open answer window": "Otevřít okno s odpovědí",
    "Ignore list management (Add / Remove caches)": "Správa ignorovaných keší (přidat / odebrat)",
    "Geocaching accounts": "Účty Geocaching.com",
    "Log templates": "Šablony logů",
    "Answer templates (EarthCache / Virtual)": "Šablony odpovědí (EarthCache / Virtual)",
    "AI Assistant (EarthCache / Virtual Answers)": "AI asistent (odpovědi na EarthCache / Virtual)",
    "Geodeep notes": "Poznámky z Geodeepu",
    "Safety & anti-detection pacing": "Bezpečnost a rozestupy proti detekci",
    "Configuration file": "Konfigurační soubor",
    "Appearance & language": "Vzhled a jazyk",
    "Edit account": "Upravit účet",
    "Discard checkpoint": "Zahodit rozpracovaný stav",
    "Discard progress from the unfinished upload?": "Zahodit postup z nedokončeného nahrávání?",
    "Discard progress from the unfinished bulk logging?": "Zahodit postup z nedokončeného hromadného logování?",
    "Import caches from Geocaching List": "Importovat keše ze seznamu na Geocaching.com",
    "Copy user": "Kopírovat uživatele",
    "My finds": "Moje nálezy",
    "Date": "Datum",
    "End date": "Koncové datum",
    "Caches loaded": "Keše načteny",
    "Loaded {count} caches into the GC codes box.": "Do pole s GC kódy se načetlo {count} keší.",
    "Delete account": "Smazat účet",
    "Remove this account from configuration?": "Odebrat tento účet z konfigurace?",
    "Edit template": "Upravit šablonu",
    "Add Answer Template": "Přidat šablonu odpovědi",
    "Edit Answer Template": "Upravit šablonu odpovědi",
    "Add AI System Prompt": "Přidat systémový prompt pro AI",
    "Edit System Prompt": "Upravit systémový prompt",
    "Reset prompts": "Obnovit prompty",
    "Reset all system prompts to default (🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch)?": "Obnovit všechny systémové prompty na výchozí (🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch)?",
    "{status}: {success} OK, {failed} failed": "{status}: {success} v pořádku, {failed} selhalo",
    "{title} Error": "{title} – chyba",
    "An unexpected error occurred during {title}:\n\n{error_msg}": "Při operaci „{title}“ došlo k neočekávané chybě:\n\n{error_msg}",
    "CustomTkinter is required for the modern GUI.": "Pro moderní rozhraní je potřeba CustomTkinter.",
    "Please run the following command in your terminal:\n\npip install -r requirements.txt\n(or: pip install customtkinter requests Pillow)": "Spusťte prosím v terminálu tento příkaz:\n\npip install -r requirements.txt\n(nebo: pip install customtkinter requests Pillow)",
    "OK / Exit": "OK / Konec",
    "● Connecting...": "● Připojuji...",
    "Login / re-auth": "Přihlásit / znovu ověřit",
    "No accounts": "Žádné účty",
    "Active account:": "Aktivní účet:",
    "Select GPX/LOC file(s)...": "Vybrat soubory GPX/LOC...",
    "Upload personal notes": "Nahrát osobní poznámky",
    "Upload mode:": "Režim nahrávání:",
    "Complete overwrite": "Úplné přepsání",
    "Only unmodified": "Jen neupravené",
    "No GPX file loaded yet. Choose a file or folder above.": "Zatím není načtený žádný GPX soubor. Vyberte soubor nebo složku výše.",
    "▶ Start upload": "▶ Spustit nahrávání",
    "Permanently deletes all your logs on the listed GC codes.": "Trvale smaže všechny logy u uvedených GC kódů.",
    "Log type:": "Typ logu:",
    "Log date:": "Datum logu:",
    "DD-MM-YYYY": "DD-MM-RRRR",
    "Today": "Dnes",
})

CATALOG.update({
    "Template:": "Šablona:",
    "Log text:": "Text logu:",
    "Cache types:": "Typy keší:",
    "Send answers:": "Odpovědi:",
    "▶ Start bulk logging": "▶ Spustit hromadné logování",
    "Empty source list on ignore": "Po ignorování vyprázdnit zdrojový seznam",
    "Current version: v{APP_VERSION}": "Aktuální verze: v{APP_VERSION}",
    "Update automatically": "Aktualizovat automaticky",
    "Checking for updates...": "Hledám aktualizace...",
    "Installing version {version}...": "Instaluji verzi {version}...",
    "Check for updates now": "Zkontrolovat aktualizace teď",
    "Status: Not checked yet": "Stav: zatím nezkontrolováno",
    "New version available!": "Je dostupná nová verze!",
    "Download and install update": "Stáhnout a nainstalovat aktualizaci",
    "Release notes on GitHub": "Poznámky k vydání na GitHubu",
    "Restart application now": "Restartovat aplikaci teď",
    "Username": "Uživatelské jméno",
    "Password (optional)": "Heslo (volitelné)",
    "New log template text...": "Text nové šablony logu...",
    "Templates for sending answers to cache owners. Use [...] where answers will be inserted, and {username} for your username.": "Šablony zpráv s odpověďmi pro majitele keší. Na místo, kam se vloží odpovědi, napište [...], a {username} nahradí vaše uživatelské jméno.",
    "Save several AI assistants and choose the default one. Works with Google Gemini and any OpenAI-compatible service (OpenAI, Groq, OpenRouter, MetaCentrum, xAI Grok ...). Drag to reorder.": "Uložte si několik AI asistentů a vyberte výchozího. Funguje s Google Gemini a s libovolnou službou kompatibilní s OpenAI (OpenAI, Groq, OpenRouter, MetaCentrum, xAI Grok ...). Pořadí změníte přetažením.",
    "Date added": "Datum přidání",
    "Drive in": "Dojezd autem",
    "Verified": "Ověřeno",
    "Notes": "Poznámky",
    "Tip: If you are not sure what you are doing, do not modify these values. The default timings are carefully tuned to prevent rate limits and bot challenges.": "Tip: Pokud si nejste jistí, tyto hodnoty neměňte. Výchozí časování je pečlivě vyladěné, aby nedocházelo k omezení počtu požadavků ani k ověřování, že nejste robot.",
    "Copy config file path": "Kopírovat cestu ke konfiguračnímu souboru",
    "Copy diagnostics": "Kopírovat diagnostiku",
    "Copied ✓": "Zkopírováno ✓",
    "Default account": "Výchozí účet",
    "Ready": "Připraveno",
    "ETA: --:--": "Zbývá: --:--",
    "Export": "Exportovat",
    "Log is currently empty.": "Log je zatím prázdný.",
    "Log successfully exported to:\n{path}": "Log byl úspěšně exportován do:\n{path}",
    "Login": "Přihlášení",
    "Please select or add an account first.": "Nejdřív vyberte nebo přidejte účet.",
    "Account '{username}' has no password configured. Passwordless accounts can only be used as copy targets.": "Účet '{username}' nemá nastavené heslo. Účty bez hesla lze použít jen jako zdroj pro kopírování.",
    "Select GPX / LOC file(s)": "Vyberte soubory GPX / LOC",
    "Loaded {count} caches ({with_coords} with coords, {notes_count} with notes){filter_msg}.": "Načteno {count} keší ({with_coords} se souřadnicemi, {notes_count} s poznámkami){filter_msg}.",
    "Upload": "Nahrát",
    "No waypoints loaded. Choose a GPX file first.": "Nejsou načtené žádné waypointy. Nejdřív vyberte soubor GPX.",
    "Please select at least one item to upload (Coordinates or Personal notes).": "Vyberte alespoň jednu položku k nahrání (souřadnice nebo osobní poznámky).",
    "https://www.geocaching.com/plan/lists/BMDQMZP or BMDQMZP": "https://www.geocaching.com/plan/lists/BMDQMZP nebo BMDQMZP",
    "Refresh": "Obnovit",
    "Fetch caches": "Načíst keše",
    "Log caches": "Zalogovat keše",
    "No valid GC codes found. Please paste GC codes or import a GPX.": "Nenalezeny žádné platné GC kódy. Vložte GC kódy nebo importujte GPX.",
    "Log the same caches as another user": "Zalogovat stejné keše jako jiný uživatel",
    "Load my finds from a date range": "Načíst moje nálezy z časového rozmezí",
    "[Custom user...]": "[Jiný uživatel...]",
    "Select GPX / LOC file(s) to import": "Vyberte soubory GPX / LOC k importu",
    "Ignore": "Ignorovat",
    "No GC codes found to ignore.": "Nenalezeny žádné GC kódy k ignorování.",
    "Confirm": "Potvrdit",
    "Add {count} caches to Ignore list?{confirm_extra}": "Přidat {count} keší do seznamu ignorovaných?{confirm_extra}",
    "Un-ignore": "Přestat ignorovat",
    "No GC codes found to un-ignore.": "Nenalezeny žádné GC kódy, u kterých přestat ignorovat.",
    "Remove {count} caches from Ignore list (un-ignore)?": "Odebrat {count} keší ze seznamu ignorovaných?",
    "Session invalid": "Neplatné přihlášení",
    "Please log in first to fetch ignored caches.": "Pro načtení ignorovaných keší se nejdřív přihlaste.",
    "Preparing...": "Připravuji...",
    "Starting download from GitHub...": "Zahajuji stahování z GitHubu...",
    "Account": "Účet",
    "Username is required.": "Uživatelské jméno je povinné.",
    "Log template": "Šablona logu",
    "Template text cannot be empty.": "Text šablony nesmí být prázdný.",
    "This template already exists.": "Tato šablona už existuje.",
    "Delete template": "Smazat šablonu",
    "Remove this template?\n\"{display_snip}\"": "Odebrat tuto šablonu?\n\"{display_snip}\"",
    "e.g. S partou": "např. S partou",
    "Remove answer template '{name}'?": "Odebrat šablonu odpovědi '{name}'?",
    "e.g. 🇫🇷 Français": "např. 🇫🇷 Français",
    "Delete prompt": "Smazat prompt",
    "Remove system prompt '{name}'?": "Odebrat systémový prompt '{name}'?",
    "Delete assistant": "Smazat asistenta",
    "Delete the AI assistant '{name}' including its API key?": "Smazat AI asistenta '{name}' včetně jeho API klíče?",
    "The default AI assistant has no API key yet, so the cache note stays the default source. Add a key (Edit on the assistant) and choose AI again.": "Výchozí AI asistent zatím nemá API klíč, takže výchozím zdrojem zůstává poznámka ke keši. Přidejte klíč (Upravit u asistenta) a vyberte AI znovu.",
    "Stopped": "Zastaveno",
    "Done": "Hotovo",
    "Operation complete": "Operace dokončena",
    "{title} complete!": "{title} – dokončeno!",
    "{title} completed with errors": "{title} – dokončeno s chybami",
    "Exit": "Konec",
    "An operation is currently running. Stop and exit?": "Právě běží operace. Zastavit ji a ukončit aplikaci?",
    "Edit logs": "Upravit logy",
    "Send drafts": "Odeslat koncepty",
    "Delete logs": "Smazat logy",
    "▶ Delete logs": "▶ Smazat logy",
    "Restart": "Restartovat",
    "An operation is currently running. Stop it and restart?": "Právě běží operace. Zastavit ji a restartovat?",
    "(DEFAULT)": "(VÝCHOZÍ)",
    "[Copy only / no pwd]": "[jen kopírování / bez hesla]",
    "Delete": "Smazat",
    "Edit": "Upravit",
    "Username cannot be empty.": "Uživatelské jméno nesmí být prázdné.",
    "No files selected or path not found.": "Nebyl vybrán žádný soubor nebo cesta neexistuje.",
    "Resume upload": "Pokračovat v nahrávání",
    "Source file was moved or deleted:\n{file_path}\nPlease re-select the file.": "Zdrojový soubor byl přesunut nebo smazán:\n{file_path}\nVyberte soubor znovu.",
    "-- Select from profile lists --": "-- Vyberte ze seznamů v profilu --",
    "Empty list after ignoring (remove items from list)": "Po ignorování vyprázdnit seznam (odebrat položky ze seznamu)",
    "Loading lists from profile...": "Načítám seznamy z profilu...",
    "Fetching geocaches from list {ref_code}...": "Načítám keše ze seznamu {ref_code}...",
    "Log date": "Datum logu",
    "A log cannot be dated in the future.": "Log nelze datovat do budoucnosti.",
    "Confirm delete logs": "Potvrdit smazání logů",
    "Are you sure you want to permanently delete your log(s) for {count} cache(s)?\n\nThis cannot be undone. Continue?": "Opravdu chcete trvale smazat své logy u {count} keší?\n\nTo nelze vzít zpět. Pokračovat?",
    "Warning": "Varování",
    "You selected 'Needs archive'. This alerts reviewers to ALL listed caches. Continue?": "Vybrali jste „Vyžaduje archivaci“. Tím se reviewerům nahlásí VŠECHNY uvedené keše. Pokračovat?",
    "Password mode": "Režim s heslem",
    "Username to copy from": "Uživatel, od kterého kopírovat",
    "Target password:": "Heslo cílového účtu:",
    "(Account password)": "(Heslo k účtu)",
    "Enter the dates as DD-MM-YYYY.": "Zadejte data ve tvaru DD-MM-RRRR.",
    "The end date cannot be earlier than the start date.": "Koncové datum nesmí být dřívější než počáteční.",
    "Import": "Importovat",
    "No GC codes found in selected file(s).": "Ve vybraných souborech nebyly nalezeny žádné GC kódy.",
    "Checking GitHub...": "Kontroluji GitHub...",
    "Connecting to GitHub...": "Připojuji se k GitHubu...",
    "Released on: {date}": "Vydáno: {date}",
    "(Default / First prompt)": "(Výchozí / první prompt)",
    "Answer Template": "Šablona odpovědi",
    "Template name cannot be empty.": "Název šablony nesmí být prázdný.",
    "A template named '{name}' already exists.": "Šablona s názvem '{name}' už existuje.",
    "You must keep at least one answer template configured.": "Musí zůstat nastavená alespoň jedna šablona odpovědi.",
    "System Prompt": "Systémový prompt",
    "Prompt name cannot be empty.": "Název promptu nesmí být prázdný.",
    "Prompt text cannot be empty.": "Text promptu nesmí být prázdný.",
    "A prompt named '{name}' already exists.": "Prompt s názvem '{name}' už existuje.",
    "You must keep at least one system prompt configured.": "Musí zůstat nastavený alespoň jeden systémový prompt.",
    "The default assistant has no API key yet, so AI answers are off (the cache note is used instead). Press Edit, choose the provider and paste Base URL, model and key (free keys: Groq, OpenRouter, Google AI Studio). Press ? for step-by-step help.": "Výchozí asistent zatím nemá API klíč, takže odpovědi od AI jsou vypnuté (místo nich se použije poznámka ke keši). Stiskněte Upravit, vyberte poskytovatele a vložte základní URL, model a klíč (bezplatné klíče: Groq, OpenRouter, Google AI Studio). Návod krok za krokem najdete pod tlačítkem ?.",
    "Answer to owner pending: {gc}": "Čeká odpověď majiteli: {gc}",
    "Auto-sending answers to cache owners...": "Automaticky odesílám odpovědi majitelům keší...",
    "ETA: {m:02d}m {s:02d}s": "Zbývá: {m:02d} min {s:02d} s",
    "Error: {item}": "Chyba: {item}",
    "OK": "OK",
    "GC Autologger": "GC Autologger",
    "GPX / LOC source:": "Zdroj GPX / LOC:",
    "Browse file(s)": "Procházet soubory",
    "Load items": "Načíst položky",
    "Upload data:": "Nahrát data:",
    "Action:": "Akce:",
    "Target GC codes (from GPX or paste here):": "Cílové GC kódy (z GPX nebo vložte sem):",
})

CATALOG.update({
    "Omit archived": "Vynechat archivované",
    "Cache status:": "Stav keší:",
})

CATALOG.update({
    "coordinate upload": "nahrávání souřadnic",
    "bulk logging": "hromadné logování",
    "ignore run": "přidávání do ignorovaných",
    "un-ignore run": "odebírání z ignorovaných",
    "Unfinished {what}: {done} of {total} done.": "Nedokončeno – {what}: hotovo {done} z {total}.",
    "Unfinished run": "Nedokončený běh",
    "There is an unfinished {what}: {done} of {total} done.": "Existuje nedokončené {what}: hotovo {done} z {total}.",
    "Yes - continue it\nNo - discard it and start the new run\nCancel - do nothing": "Ano – pokračovat v něm\nNe – zahodit ho a spustit nový běh\nZrušit – nic nedělat",
    "Discard progress from the unfinished {what}?": "Zahodit rozpracovaný postup – {what}?",
    "Resume": "Pokračovat",
    "This run belongs to the account '{account}'. Switch to that account first.": "Tento běh patří účtu „{account}“. Nejdřív přepněte na tento účet.",
    "▶ Resume": "▶ Pokračovat",
})

CATALOG.update({
    "+ Add accounts": "+ Přidat účty",
})

CATALOG.update({
    "Also upload for accounts:": "Nahrát i pro účty:",
    "Also for accounts:": "I pro účty:",
    "(add another account with a password in Config & accounts)": "(přidejte další účet s heslem v Nastavení a účty)",
    "Upload data of {count} caches?": "Nahrát data {count} keší?",
    "Accounts: {names}": "Účty: {names}",
})

CATALOG.update({
    "Answer {n} of {total}": "Odpověď {n} z {total}",
    "Answer {n}": "Odpověď č. {n}",
    "{left} more to come": "zbývá {left}",
    "auto-sending": "odesílá se automaticky",
    "auto-sending, waiting for the next cache...": "odesílá se automaticky, čeká se na další keš...",
    "waiting for the next cache...": "čeká se na další keš...",
    "Another operation": "Jiná operace",
    "Another operation is active": "Jiná operace už běží",
    "Operation paused: {op}. Stop it first (the red stop button), then start this one.": "Pozastavená operace: {op}. Nejdřív ji zastavte (červené tlačítko stop), potom spusťte tuto.",
    "Operation in progress: {op}. Wait for it to finish or stop it first (the red stop button).": "Právě běží operace: {op}. Počkejte, až skončí, nebo ji nejdřív zastavte (červené tlačítko stop).",
})

CATALOG.update({
    "Import from GPX": "Import z GPX",
    "Import from List": "Import ze seznamu",
    "Clear codes": "Vymazat",
    "Drafts are loaded from your Geocaching.com account.": "Koncepty se načítají z vašeho účtu na Geocaching.com.",
    "Keep original": "Beze změny",
    "Fetch ignored caches": "Načíst ignorované keše",
    "GC codes to process (from imported files or paste here):": "GC kódy ke zpracování (z importovaných souborů nebo vložte sem):",
    "Add to ignore list": "Přidat do ignorovaných",
    "Remove from ignore list": "Odebrat z ignorovaných",
    "Application updates": "Aktualizace aplikace",
    "+ Add account": "+ Přidat účet",
    "+ Add log template": "+ Přidat šablonu logu",
    "+ Add answer template": "+ Přidat šablonu odpovědi",
    "Enable AI (answer drafting with an AI assistant)": "Zapnout AI (návrhy odpovědí pomocí AI asistenta)",
    "+ Add assistant": "+ Přidat asistenta",
    "Default source:": "Výchozí zdroj:",
    "AI System Prompts (Multilingual / Custom):": "Systémové prompty pro AI (vícejazyčné / vlastní):",
    "Manage system prompts for different languages. You can assign a specific prompt to each Answer Template.": "Spravujte systémové prompty pro různé jazyky. Každé šabloně odpovědi můžete přiřadit konkrétní prompt.",
    "+ Add system prompt": "+ Přidat systémový prompt",
    "↺ Reset default prompts": "↺ Obnovit výchozí prompty",
    "Select which fields from Geodeep notes to include in personal notes uploaded to the web.\nLeaving all options unchecked copies notes as-is without any modifications.": "Vyberte, která pole z poznámek Geodeepu se mají zahrnout do osobních poznámek nahrávaných na web.\nPokud nezaškrtnete nic, poznámky se zkopírují beze změny.",
    "Min delay (sec):": "Min. prodleva (s):",
    "Max delay (sec):": "Max. prodleva (s):",
    "Breather interval (every N caches):": "Interval pauzy (každých N keší):",
    "Breather duration (sec):": "Délka pauzy (s):",
    "Set defaults": "Výchozí hodnoty",
    "Language:": "Jazyk:",
    "Theme:": "Motiv:",
    "Interface size:": "Velikost rozhraní:",
    "The change is applied after restarting the app.": "Změna se projeví po restartu aplikace.",
    "Restart now": "Restartovat teď",
    "Set default": "Nastavit jako výchozí",
    "Edit account '{username}'": "Upravit účet '{username}'",
    "Username:": "Uživatelské jméno:",
    "Password:": "Heslo:",
    "Live output console:": "Výstupní konzole:",
    "Clear": "Vymazat",
    "Export log": "Exportovat log",
    "● Authenticating...": "● Ověřuji...",
    "● Connecting as {username}...": "● Připojuji jako {username}...",
    "GPX & LOC files": "Soubory GPX a LOC",
    "All files": "Všechny soubory",
    "Text files": "Textové soubory",
    "URL or list code:": "URL nebo kód seznamu:",
    "Or select from your profile lists:": "Nebo vyberte ze svých seznamů v profilu:",
    "Please enter a valid list URL or code (e.g. BMDQMZP).": "Zadejte platnou URL nebo kód seznamu (např. BMDQMZP).",
    "Enter the log date as DD-MM-YYYY (or leave it empty to keep the original).": "Zadejte datum logu ve tvaru DD-MM-RRRR (nebo nechte prázdné pro ponechání původního).",
    "Start date": "Počáteční datum",
    "Enter date range": "Zadejte časové rozmezí",
    "Extract codes with dates": "Vyčíst kódy i s daty",
    "Enter a target username.": "Zadejte cílové uživatelské jméno.",
    "Password mode is enabled, but no password was entered.\nPlease enter a password or uncheck Password mode.": "Režim s heslem je zapnutý, ale heslo není zadané.\nZadejte heslo nebo režim s heslem vypněte.",
    "Select or log in to an account first.": "Nejdřív vyberte účet nebo se k němu přihlaste.",
    "No release info found on GitHub.": "Na GitHubu nebyly nalezeny informace o vydání.",
    "Update available: v{version} (released {published_at})": "Je dostupná aktualizace: v{version} (vydáno {published_at})",
    "New version available: v{version} ({title})": "Je dostupná nová verze: v{version} ({title})",
    "Application is up to date (v{APP_VERSION}).": "Aplikace je aktuální (v{APP_VERSION}).",
    "Retry update": "Zkusit aktualizaci znovu",
    "Template Name (e.g. Solo, S partou, Deutsch):": "Název šablony (např. Solo, S partou, Deutsch):",
    "Opening of the message ({gccode}, {cachename}; empty = none):": "Úvod zprávy ({gccode}, {cachename}; prázdné = žádný):",
    "Template Text (use [...] for answers, {username} for username):": "Text šablony ([...] = místo pro odpovědi, {username} = uživatelské jméno):",
    "Edit Template '{name}'": "Upravit šablonu '{name}'",
    "Template Name:": "Název šablony:",
    "Prompt Name (e.g. 🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch, Custom):": "Název promptu (např. 🇨🇿 Čeština, 🇬🇧 English, 🇩🇪 Deutsch, vlastní):",
    "System Prompt Text:": "Text systémového promptu:",
    "Edit Prompt '{name}'": "Upravit prompt '{name}'",
    "Prompt Name:": "Název promptu:",
    "{name} (DEFAULT)": "{name} (VÝCHOZÍ)",
    "default model": "výchozí model",
    "ETA: 00:00": "Zbývá: 00:00",
    "GC Autologger - config.json": "GC Autologger – config.json",
    "▶ Start editing logs": "▶ Spustit úpravu logů",
    "▶ Start sending drafts": "▶ Spustit odesílání konceptů",
    "No accounts registered. Add one below.": "Není registrovaný žádný účet. Přidejte jej níže.",
    "● Connected as {username}": "● Připojeno jako {username}",
    "● Login failed": "● Přihlášení selhalo",
    "Login failed": "Přihlášení selhalo",
    "● Not connected": "● Nepřipojeno",
    "Select account:": "Vyberte účet:",
    "Needed for non-public accounts, or to copy premium caches as a non-premium member.": "Potřeba u neveřejných účtů, nebo ke kopírování premium keší bez premium členství.",
    "Target username:": "Cílové uživatelské jméno:",
    "Account:": "Účet:",
    "Fetch & load": "Načíst a vložit",
    "Fetch & prepare logs": "Načíst a připravit logy",
    "No templates configured. Add one below.": "Žádné šablony. Přidejte jednu níže.",
    "No answer templates configured. Add one below.": "Žádné šablony odpovědí. Přidejte jednu níže.",
    "Assigned AI System Prompt (optional):": "Přiřazený systémový prompt pro AI (volitelné):",
    "No system prompts configured. Click 'Reset to defaults'.": "Žádné systémové prompty. Klikněte na „Obnovit výchozí“.",
    "Show": "Zobrazit",
    "Hide": "Skrýt",
    "• Succeeded: {success}": "• Úspěšně: {success}",
    "• Failed: {failed}": "• Selhalo: {failed}",
    "• Elapsed time: {elapsed:.1f}s": "• Doba trvání: {elapsed:.1f} s",
    "● Error": "● Chyba",
    "Could not authenticate as '{username}':\n\n{msg}": "Nepodařilo se ověřit jako '{username}':\n\n{msg}",
    "No lists found or not logged in.": "Nenalezeny žádné seznamy, nebo nejste přihlášeni.",
    "Error loading lists: {msg}": "Chyba při načítání seznamů: {msg}",
    "(not logged in)": "(nepřihlášeno)",
    "no API key": "bez API klíče",
    "• Skipped (Already modified): {skipped}": "• Přeskočeno (už upraveno): {skipped}",
    "● No account": "● Žádný účet",
    "Loaded {count} list(s) from profile.": "Z profilu načteno seznamů: {count}.",
    "No caches found in list {ref_code}.": "V seznamu {ref_code} nebyly nalezeny žádné keše.",
    "Error fetching caches: {msg}": "Chyba při načítání keší: {msg}",
    "Loaded {count} list(s). Pre-selected '{item}'.": "Načteno seznamů: {count}. Předvybráno '{item}'.",
    "Select all": "Vybrat vše",
    "Clear all": "Zrušit vše",
    "Got it": "Rozumím",
    "Dark": "Tmavý",
    "Light": "Světlý",
    "System": "Systémový",
    "Off": "Vypnuto",
    "Send & log": "Poslat + log",
    "Send & edit": "Poslat + upravit",
    "Send & publish": "Poslat + zveřejnit",
    "Send only": "Jen poslat",
    "Found it": "Nalezeno",
    "Didn't find it": "Nenalezeno",
    "Write note": "Napsat poznámku",
    "Needs maintenance": "Vyžaduje údržbu",
    "Needs archive": "Vyžaduje archivaci",
    "Bulk logging": "Hromadné logování",
    "Coordinates upload": "Nahrávání souřadnic",
    "Bulk delete logs": "Hromadné mazání logů",
    "Bulk edit logs": "Hromadná úprava logů",
    "Bulk send drafts": "Hromadné odesílání konceptů",
    "Un-ignore list": "Zrušení ignorování",
})

CATALOG.update({
    "Delete the drafts after logging": "Po zalogování koncepty smazat",
    "Log the drafts of {source} as {active} and DELETE them from {source} afterwards?\n\nThe logs are made by {active} (public, with the drafts' photos). A draft is deleted only after its log and all its photos are in.":
        "Zalogovat koncepty účtu {source} jako {active} a poté je z účtu {source} SMAZAT?\n\nLogy vytvoří {active} (veřejně, s fotkami z konceptů). Koncept se smaže až po zveřejnění jeho logu a všech fotek.",
    "Import from console": "Import z konzole",
    "No GC codes found in the console.": "V konzoli nejsou žádné GC kódy.",
    "The console mentions {total} GC codes, {bad} of them with an error or warning.\n\nYes = only those {bad}\nNo = all {total}\nCancel = import nothing":
        "V konzoli je {total} GC kódů, {bad} z nich s chybou nebo varováním.\n\nAno = jen těch {bad}\nNe = všech {total}\nZrušit = nic neimportovat",
    "Subtract imported codes": "Odečíst importované kódy",
    "← Back": "← Zpět",
    "Drafts from account:": "Koncepty z účtu:",
    "This account": "Tento účet",
    "The drafts of {source} are logged by {active}, with their photos. The drafts stay in {source}; nothing is deleted there.":
        "Koncepty účtu {source} zaloguje {active}, včetně jejich fotek. Koncepty zůstanou v účtu {source}, nic se tam nemaže.",
    "Log the drafts of {source} as {active}?\n\nThe logs are made by {active} (public, with the drafts' photos). The drafts themselves stay in {source}.":
        "Zalogovat koncepty účtu {source} jako {active}?\n\nLogy vytvoří {active} (veřejně, s fotkami z konceptů). Koncepty samotné zůstanou v účtu {source}.",
})

CATALOG.update({
    'AI functions are switched off (see Features above).': 'Funkce AI jsou vypnuté (viz Funkce výše).',
    'Add files': 'Přidat soubory',
    'Add folder': 'Přidat složku',
    'Add the GPX files to merge first.': 'Nejdřív přidejte GPX soubory ke sloučení.',
    'Browse': 'Procházet',
    'Choose where to save the merged file.': 'Vyberte, kam se sloučený soubor uloží.',
    'Clear list': 'Vymazat seznam',
    'Copy to a list': 'Zkopírovat do seznamu',
    'Copy to a list first': 'Nejdřív zkopírovat do seznamu',
    'Features': 'Funkce',
    'GPX files': 'GPX soubory',
    'Hide the console automatically while the settings are open': 'Automaticky skrýt konzoli, když jsou otevřená nastavení',
    'Merge': 'Sloučit',
    'Merge GPX': 'Sloučení GPX',
    'Merge GPX files into one': 'Sloučit GPX soubory do jednoho',
    'Merging...': 'Slučuji...',
    'Name of your bookmark list to copy the caches to (it is created if it does not exist):': 'Název vašeho záložkového seznamu, do kterého se keše zkopírují (když neexistuje, vytvoří se):',
    "You have no bookmark list named '{name}'. Create it now?": 'Nemáte záložkový seznam s názvem „{name}“. Vytvořit ho teď?',
    'No files loaded.': 'Žádné soubory.',
    'Offer the choice to upload coordinates of archived caches too': 'Nabízet volbu nahrávat souřadnice i archivovaných keší',
    'Save as:': 'Uložit jako:',
    'Save the merged file as': 'Uložit sloučený soubor jako',
    'Saved {count} caches from {files} file(s) to {path}.': 'Uloženo {count} keší z {files} souborů do {path}.',
    'Select GPX file(s)': 'Vyberte GPX soubor(y)',
    'The file already exists:\n{path}\nOverwrite it?': 'Soubor už existuje:\n{path}\nPřepsat ho?',
    'Updated to version {version}': 'Aktualizováno na verzi {version}',
    "What's new": 'Co je nového',
    'Where the merged file is saved...': 'Kam se sloučený soubor uloží...',
    '{count} duplicate(s) merged.': 'Sloučeno duplicit: {count}.',
    '{count} file(s) could not be read.': 'Soubory, které nešlo přečíst: {count}.',
    '{count} file(s) loaded.': 'Načteno souborů: {count}.',
})

CATALOG.update({
    '➕ New list...': '➕ Nový seznam...',
    'Name of the new list': 'Název nového seznamu',
    'Type a name for the new list.': 'Zadejte název nového seznamu.',
    'Bookmark list to copy the caches to before they leave the source list:': 'Záložkový seznam, do kterého se keše zkopírují, než opustí zdrojový seznam:',
})

CATALOG.update({
    'GPX files:': 'Soubory GPX:',
    'Select GPX file(s) or a folder...': 'Vyberte soubory GPX nebo složku...',
    '{count} omitted by the cache type filter.': '{count} vynecháno filtrem typů keší.',
})

CATALOG.update({
    '{n} caches had different final coordinates in different files; the one from the later file was kept': 'U {n} keší se finální souřadnice v jednotlivých souborech lišily; ponechány jsou ty z pozdějšího souboru.',
    'The notes of {n} caches differed between files and neither contained the other; the longer one was kept': 'Poznámky {n} keší se v souborech lišily a jedna neobsahovala druhou; ponechána je delší.',
    'Original coordinates of {n} caches cannot be stored in the {label} flavour and were dropped': 'Původní souřadnice {n} keší formát {label} neumí uložit, proto se vynechaly.',
    'The note of {n} caches was dropped: the {label} flavour stores a note only together with final coordinates': 'Poznámka {n} keší se vynechala: formát {label} ukládá poznámku jen spolu s finálními souřadnicemi.',
    'The Cachly flavour stores only the name, type, coordinates and the note: logs, attributes, descriptions, owner, difficulty, terrain and the like of {n} caches were dropped': 'Formát Cachly ukládá jen název, typ, souřadnice a poznámku: logy, atributy, popisy, vlastníka, obtížnost, terén a podobné údaje {n} keší se vynechaly.',
    '{n} additional waypoints (parking, stages ...) were dropped: the Cachly flavour has one waypoint per cache': '{n} vedlejších bodů (parkoviště, etapy ...) se vynechalo: formát Cachly má jeden bod na keš.',
    'GARMIN keeps the note in the short description: {n} caches had their own short description, which was replaced by the note': 'Garmin drží poznámku v krátkém popisu: {n} keší mělo vlastní krátký popis, ten byl nahrazen poznámkou.',
    '{n} caches have final coordinates but no known original ones; the GSAK flavour marks a correction only together with the original coordinates, so they are stored as plain coordinates': '{n} keší má finální souřadnice, ale původní nejsou známé; GSAK označí úpravu jen spolu s původními souřadnicemi, proto se uložily jako obyčejné souřadnice.',
    'Own name, date, description and extension data of {n} final waypoints were not kept: the {label} flavour stores the final coordinates in the cache waypoint': 'Vlastní název, datum, popis a rozšiřující data {n} finálních bodů se neuložily: formát {label} ukládá finální souřadnice přímo do bodu keše.',
    'The own comment of {n} final waypoints differed from the note and was replaced by the note in the {label} flavour': 'Vlastní komentář {n} finálních bodů se lišil od poznámky a ve formátu {label} ho nahradila poznámka.',
    'GSAK/c:geo extension data (watch, premium, favourite points, emoji ...) of {n} caches is not part of the {label} flavour and was dropped': 'Rozšiřující data GSAK/c:geo (sledování, premium, oblíbené body, emoji ...) {n} keší nejsou součástí formátu {label} a vynechala se.',
    'GSAK/c:geo extension data of {n} additional waypoints is not part of the {label} flavour and was dropped': 'Rozšiřující data GSAK/c:geo {n} vedlejších bodů nejsou součástí formátu {label} a vynechala se.',
})

CATALOG.update({
    'Final coordinates:': 'Finálka:',
    "Single coordinates": "Jediné souřadnice",
    "As a waypoint": "Jako waypoint",
    'Leave out caches without a final': 'Vynechat keše bez finálky',
    '{count} without a final left out.': 'Bez finálky vynecháno: {count}.',
    '{n} of the caches left out have some coordinates in the text of their note - maybe the final. Their codes are in the console.': '{n} z vynechaných keší má v textu poznámky nějaké souřadnice, možná finálku. Jejich kódy jsou v konzoli.',
    'Saved. Good to know:': 'Uloženo. Pro informaci:',
    'It is not certain whether these {n} caches are at the final or at the default coordinates: {codes}. Without a login the program cannot find out.': 'U těchto {n} keší není jisté, jestli jsou na finálních, nebo výchozích souřadnicích: {codes}. Bez přihlášení to program nezjistí.',
    'It is not certain whether these {n} caches are at the final or at the default coordinates: {codes}. Their listings could not be read.': 'U těchto {n} keší není jisté, jestli jsou na finálních, nebo výchozích souřadnicích: {codes}. Jejich listingy se nepodařilo načíst.',
    '{n} caches had further finals at other coordinates; they were written into the note': '{n} keší mělo další finálky na jiných souřadnicích; ty se dopsaly do poznámky.',
})

CATALOG.update({
    'Finals from notes': 'Finálky z poznámek',
    '{n} caches have no final in the files, only coordinates in the text of the note. Tick those whose coordinates are the final. The doubtful ones are at the top and not ticked. Clicking a note opens the cache on the web.': '{n} keší nemá v souborech finálku, jen souřadnice v textu poznámky. Zaškrtněte ty, u kterých jde o finálku. Nejisté jsou nahoře a nezaškrtnuté. Kliknutím na poznámku otevřete keš na webu.',
    'the note calls the coordinates wrong': 'poznámka říká, že jsou souřadnice špatně',
    'suspiciously far away': 'podezřele daleko',
    'several coordinates in the note': 'v poznámce je víc souřadnic',
    'Use none': 'Nepřevzít nic',
    'Use selected ({n})': 'Převzít vybrané ({n})',
    'Final taken from the note: {count}.': 'Finálka převzata z poznámky: {count}.',
    'Final coordinates taken from the text of this note.': 'Souřadnice finálky převzaty z textu této poznámky.',
})

CATALOG.update({
    'The file has only one position of {n} caches (e.g. the Garmin format), so it cannot be told whether it is the final. The coordinates of all of them will be uploaded, even where they are just the default ones.\n\nContinue?':
        'Soubor má u {n} keší jen jednu polohu (třeba formát Garmin), takže nejde poznat, jestli je to finálka. Nahrají se souřadnice všech, i když u některých půjde jen o výchozí.\n\nPokračovat?',
})

CATALOG.update({
    'The files have only the final of {n} caches, not their default coordinates. To write the final as a waypoint, the default coordinates have to be looked up on Geocaching.com (about {minutes} min).\n\nLook them up?\n\nNo - the merge is cancelled. Without looking up, choose "Single coordinates".':
        'Soubory mají u {n} keší jen finálku, ne výchozí souřadnice. Aby se finálka mohla uložit jako waypoint, je potřeba výchozí souřadnice dohledat na Geocaching.com (asi {minutes} min).\n\nDohledat je?\n\nNe – sloučení se zruší. Bez dohledávání zvolte „Jediné souřadnice“.',
    'Looking up the default coordinates: {done} of {total}':
        'Dohledávám výchozí souřadnice: {done} z {total}',
    'The merge was cancelled, nothing was written.':
        'Sloučení zrušeno, nic se nezapsalo.',
    'Stop looking up':
        'Zastavit dohledávání',
})

HELP.update({
    "appearance": (
        "Vzhled a jazyk",
        "Jazyk – jazyk oken, tlačítek a nápověd aplikace (angličtina, čeština, němčina). "
        "Texty výstupní konzole, README a vše, co jste napsali sami (šablony, prompty), zůstává beze změny.\n\n"
        "Motiv – tmavý, světlý, nebo systémový (podle barevného režimu vašeho operačního systému).\n\n"
        "Velikost rozhraní – zvětší nebo zmenší celé okno (text, tlačítka, mezery) od 75 % do 250 %. Hodí se na malé "
        "dotykové obrazovce (např. aplikace v Termuxu na telefonu) nebo na monitoru s velmi vysokým rozlišením. Při "
        "skriptovaném spuštění nastavení přebije proměnná prostředí GC_AUTOLOGGER_SCALE=1.5.\n\n"
        "Všechna nastavení se ukládají hned a projeví se po restartu aplikace (jakmile něco změníte, objeví se "
        "tlačítko „Restartovat teď“).",
    ),
    "action_mode": (
        "Akce",
        "Logovat – u každého GC kódu zveřejní NOVÝ log s vybraným typem, datem a textem.\n\n"
        "Upravit logy – změní VÁŠ EXISTUJÍCÍ log u každé keše. Pole, které nechcete měnit, nechte na "
        "„[Ponechat původní]“ (datum prázdné) a zůstane původní hodnota.\n\n"
        "Odeslat koncepty – zveřejní koncepty logů, které na vás čekají na účtu Geocaching.com. Stejně jako "
        "u úpravy logů lze každé pole nastavit, nebo nechat na „[Ponechat původní]“; ponechaná pole zůstanou "
        "přesně tak, jak jste je napsali v aplikaci Geocaching. Změněná pole se do logu zapíšou hned po jeho zveřejnění.\n\n"
        "Smazat logy – trvale smaže vaše logy u těchto keší. Předem se zeptá na potvrzení.\n\n"
        "Omezení (úprava / mazání): váš log se hledá přes stránku keše. U keše jen pro prémiové členy (Premium Member Only) "
        "účet bez prémiového členství logbook nedostane, a log je proto hlášen jako „nenalezen“, i když existuje. "
        "Logování a odesílání konceptů funguje; takový log upravte nebo smažte na webu.",
    ),
    "drafts_source": (
        "Koncepty z jiného účtu",
        "„Tento účet“ – odešle koncepty účtu, pod kterým jste přihlášeni (běžné chování).\n\n"
        "Jiný účet (v seznamu jsou vaše další účty s uloženým heslem) – koncepty, které čekají na TOMTO účtu, "
        "se zveřejní jako logy účtu, pod kterým jste přihlášeni. Zkopírují se i fotky každého konceptu. "
        "Typ, datum a text konceptu se použijí tak, jak jsou, pokud je nenastavíte v polích vlevo "
        "(„[Ponechat původní]“ ponechá hodnotu konceptu).\n\n"
        "Koncepty v účtu, ze kterého pocházejí, zůstanou, pokud nezaškrtnete „Po zalogování koncepty smazat“: "
        "koncept se pak z jeho účtu smaže, ale až po zveřejnění logu a VŠECH jeho fotek (když cokoli selže, "
        "koncept zůstane). Volby se neukládají: každé spuštění aplikace začíná na „Tento účet“ a nic není zaškrtnuto.",
    ),
    "subtract_codes": (
        "Odečíst importované kódy",
        "Normálně tlačítka importu (Import z GPX / ze seznamu / z konzole, Moje nálezy, Kopírovat uživatele) kódy do pole PŘIDÁVAJÍ (poslední dvě jeho obsah nahradí).\n\n"
        "Dokud je toto pole zaškrtnuté, těchto pět tlačítek zčervená a kódy, které přinesou, naopak z pole ODEBÍRAJÍ - "
        "například když chcete z pole vyřadit keše ze seznamu challenge, které nesplňujete. "
        "Kód, který v poli není, se prostě přeskočí. Filtr typů keší se při odebírání nepoužije. "
        "Po jednom importu se zaškrtnutí samo zruší (další import kódy zase přidává) a neukládá se.",
    ),
    "send_answers": (
        "Odeslat odpovědi",
        "U EarthCache a Virtual keší je potřeba poslat majiteli odpovědi. Tento řádek je aktivní jen tehdy, "
        "když svítí ikona EarthCache nebo Virtual.\n\n"
        "Vypnuto – nic se neodesílá.\n"
        "Poslat + log (upravit / zveřejnit) – u každé EarthCache nebo Virtual keše se otevře okno "
        "s odpovědí, kde uvidíte majitele, svou osobní poznámku a listing. Odpovědi upravíte (nebo je necháte "
        "vygenerovat pomocí AI), vyberete šablonu a stisknete Odeslat. Odpovědi odejdou majiteli přes zprávy "
        "na Geocaching.com a TEPRVE POTOM se vytvoří log, takže nikdy nevznikne veřejný log bez odpovědí. "
        "Když se zpráva nedá odeslat, log se NEVYTVOŘÍ a keš se ohlásí jako neúspěšná. „Přeskočit“ vytvoří "
        "log bez odeslání zprávy.\n"
        "Jen poslat – pouze odešle odpovědi; žádný log se nevytvoří, nezmění ani nezveřejní, takže typ, datum, "
        "šablona a text jsou zašedlé. Ostatní typy keší se přeskočí.\n\n"
        "Zavřeli jste okno s odpovědí omylem? Stiskněte „Čeká odpověď majiteli“ vedle tlačítek Start a ■ a okno se "
        "vrátí; běh na vás počká.\n\n"
        "Automaticky odeslat (zaškrtávací políčko v okně s odpovědí, na začátku každého běhu je vždy vypnuté) – "
        "zkontrolujte, že první odpověď vypadá dobře, zaškrtněte Automaticky odeslat a klikněte na Odeslat "
        "jako obvykle; všechny další odpovědi se pak odešlou bez kliknutí. U odpovědí od AI se odešle až poté, "
        "co AI text vytvoří. Pokud je odpověď prázdná nebo AI selže, automatické odesílání se samo vypne "
        "a čeká na vás. Odškrtnutím nebo tlačítkem ■ převezmete řízení zpět.",
    ),
    "answer_templates": (
        "Šablony odpovědí",
        "Obalový text zprávy, která se pošle majiteli. Zástupné výrazy:\n\n"
        "[...]  nebo  {answers} – nahradí se vašimi odpověďmi\n"
        "{username} – vaše uživatelské jméno na Geocachingu\n"
        "{gccode} – GC kód\n"
        "{cachename} – název keše\n\n"
        "Úvod zprávy – text, který se vloží před zprávu; ve výchozím stavu „Regarding {gccode}: {cachename} – “, "
        "tedy stejný úvod, jaký používá web Geocaching.com, aby majitel poznal, o kterou keš jde (zprávy nemají "
        "pole pro keš). Pro konkrétní šablonu ho můžete přeložit (např. „Ohledně {gccode}: {cachename} – “), "
        "nebo vyprázdnit, aby se neposílal žádný.\n\n"
        "Šabloně lze přiřadit systémový prompt pro AI (např. jazyk), který se použije po stisknutí tlačítka AI. "
        "Zprávy jsou omezené na 4000 znaků.",
    ),
    "coords_data": (
        "Nahrát data",
        "Souřadnice – nastaví „opravené souřadnice“ každé keše na Geocaching.com ze souboru GPX/LOC "
        "(např. u vyřešených mystery keší).\n\n"
        "Osobní poznámky – nahraje poznámku uloženou v souboru GPX do osobní poznámky keše na webu.\n\nPodporované soubory: .gpx a .loc (jeden nebo více souborů, nebo celá složka).\n\nSouřadnice – opravené souřadnice se berou z waypointu „Final“ u keše (GeoGet, Full, Uni, Pocket Query, c:geo) nebo, u souboru z GSAK, ze samotné keše, když ji GSAK označí jako opravenou. Soubor .loc obsahuje jen obyčejné souřadnice keše.\n\nPoznámky se čtou z:\n• GPX z GSAK – log „GSAK“ s poznámkou nebo pole poznámky GSAK\n• GPX z c:geo – osobní poznámka\n• export z GSAK pro Garmin – krátký popis (opravené souřadnice jen tehdy, když export obsahuje i waypointy Final)\n• exporty GeoGet / Full / Uni – komentář waypointu Final\n• Pocket Query z Groundspeaku – jen komentář waypointu Final (Pocket Query vaši osobní poznámku neobsahuje)\n\nŽádnou poznámku nemají: soubory .loc a GPX bez čehokoli z výše uvedeného. Keše označené v souboru jako archivované lze vynechat zaškrtnutím „Vynechat archivované“ (Stav keší).",
    ),
    "coords_mode": (
        "Režim nahrávání",
        "Úplné přepsání – vždy nahraje a nahradí cokoli, co je na webu aktuálně nastavené.\n\n"
        "Jen neupravené – nejdřív u každé keše na Geocaching.com zkontroluje stav a přeskočí ty, které už mají "
        "opravené souřadnice, takže vaše existující řešení se nikdy nepřepíše. Je to pomalejší (jeden "
        "dodatečný požadavek na keš).\n\n"
        "Souřadnice se nahrají jen u keší, které mají v souboru finálku. Ve formátu s jedinou polohou keše (třeba Garmin) to poznat "
        "nejde, proto se z něj nahraje všechno.",
    ),
    "my_finds": (
        "Moje nálezy",
        "Do pole s GC kódy načte keše, které jste v daném časovém rozmezí zalogovali jako nalezené "
        "(ve výchozím stavu jediný den, nebo počáteční a koncové datum, obě včetně). Hodí se pro úpravu "
        "nebo smazání logů za celý den, nebo pro jejich použití v jiném režimu.\n\n"
        "Vyčíst kódy i s daty seskupí seznam po dnech; logy se pak vytvoří (nebo upraví) s datem své sekce "
        "a pole Datum logu je zašedlé.\n\n"
        "Odfiltrované keše přes Typy keší se přeskočí.",
    ),
    "copy_user": (
        "Kopírovat uživatele",
        "Zjistí, které keše jiný uživatel v daném časovém rozmezí (počáteční a koncové datum) zalogoval, "
        "a načte je do pole s GC kódy, abyste mohli zalogovat stejné keše na vybraném účtu.\n\n"
        "Bez režimu s heslem se použije veřejné vyhledávání. S režimem s heslem se aplikace přihlásí jako "
        "tento uživatel a přečte jeho tabulku logů, což pokryje i neveřejné účty a premium keše. Používejte "
        "to jen se souhlasem majitele účtu.\n\n"
        "Vyčíst kódy i s daty seskupí seznam po dnech; každá keš se pak zaloguje s datem své sekce "
        "a pole Datum logu je zašedlé.\n\n"
        "Odfiltrované keše přes Typy keší se přeskočí.",
    ),
    "ignore": (
        "Ignorované keše",
        "Keše na seznamu ignorovaných se skryjí z vašeho vyhledávání a z map (prémiová funkce Geocaching.com).\n\n"
        "Kódy přidáte vložením nebo importem z GPX / seznamu záložek a stisknutím Start. Keše, které už jsou "
        "ignorované, se přeskočí bez jakéhokoli požadavku. „Načíst ignorované keše“ načte váš aktuální seznam "
        "ignorovaných, abyste je mohli přestat ignorovat.\n\n"
        "Seznam s názvem „ignore“ se v rozbalovací nabídce seznamů zobrazuje jako první.\n\n"
        "„Nejdřív zkopírovat do seznamu“: každá ignorovaná keš se navíc přidá do vašeho záložkového seznamu podle výběru "
        "(vyberete některý ze svých seznamů nebo vytvoříte nový; volba se pamatuje, kliknutím na název ji změníte). Spolu s "
        "„Po ignorování vyprázdnit zdrojový seznam“ se keš odebere ze zdrojového seznamu až po úspěšném zkopírování - když "
        "se kopie nepovede, ve zdrojovém seznamu zůstane. Hodí se jako krátkodobý „koš“ pro ignorované keše. Obě zaškrtnutí "
        "se pamatují. Vyžaduje Premium (záložkové seznamy jsou prémiová funkce).",
    ),
    "features": (
        "Funkce",
        "Přepínače částí aplikace, které nepotřebujete každý den.\n\n"
        "Zapnout AI – zobrazí nebo skryje všechny funkce AI (nastavení, odpovědi AI). Uložení asistenti zůstanou.\n\n"
        "Nabízet volbu nahrávat souřadnice i archivovaných keší – archivované keše se při nahrávání souřadnic vždy "
        "vynechávají. Po zaškrtnutí se v záložce Nahrát souřadnice objeví volba „Vynechat archivované“ a rozhodnete tam.\n\n"
        "Automaticky skrýt konzoli, když jsou otevřená nastavení – na stránce nastavení konzoli sbalí a potom ji vrátí. "
        "Šipka na horním okraji konzole sbalí a rozbalí výpis kdykoli (řádek s průběhem zůstane). "
        "Na příliš malé obrazovce se výpis na začátku sbalí.",
    ),
    "gpx_merge": (
        "Sloučit GPX soubory",
        "Nahrajte libovolné množství GPX souborů (Procházet soubory, nebo vložte cesty oddělené „;“) a uložte je jako JEDEN nový soubor. "
        "Míchat můžete exporty z c:geo, GSAK, GeoGetu, geodeep.club, Cachly, Garminu i Pocket Query.\n\n"
        "Jediné souřadnice – každá keš má jen jednu polohu, a to finálku, stejně jako ve formátu Garmin. Zařízení pak nepozná "
        "vyřešenou keš od keše na výchozích souřadnicích, proto se mystery, multi, letterbox a Wherigo bez finálky vždy "
        "vynechají. Na rozdíl od Garminu zůstává poznámka osobní poznámkou (ne krátkým popisem) a ukládají se i původní "
        "souřadnice, pokud jsou známé: podle nich c:geo a GSAK poznají, že je keš upravená.\n\n"
        "Jako waypoint – keš zůstane na výchozích souřadnicích a finálka je další waypoint. Tady můžou v souboru zůstat i keše "
        "bez finálky, třeba kvůli poznámkám.\n\n"
        "Obojí přečte c:geo i GSAK a jde to nahrát touto aplikací, včetně poznámek. Když má keš přepsané souřadnice a jinde "
        "ještě waypoint s finálkou, platí přepsané souřadnice a to druhé místo se zapíše do poznámky.\n\n"
        "Vynechat keše bez finálky – mysterky, multiny, letterboxy a wherigo, jejichž finálka není v žádném souboru, se do "
        "nového souboru nezapíšou; jejich kódy vypíše konzole. Keše, které mají souřadnice jen v textu poznámky, nejdřív nabídne okno: "
        "zaškrtnete ty, u kterých jde o finálku, a do poznámky se dopíše, že jsou z ní převzaté. Finálka uvedená v souboru "
        "se nikdy nepřepíše.\n\n"
        "Pro finálku jako waypoint jsou potřeba i výchozí souřadnice. Když v souborech nejsou (formát Garmin, někdy i jednotlivé "
        "keše z c:geo), aplikace nabídne, že je dohledá na Geocaching.com.\n\n"
        "Cizí logy se nekopírují: tvoří většinu velikosti a c:geo si je stáhne znovu.\n\n"
        "Typy keší: vypnuté typy zůstanou mimo nový soubor (i s vedlejšími body). Keš, u které soubor typ neuvádí, se vždy ponechá. "
        "Volba se pamatuje.\n\n"
        "Keš, která je ve více souborech, se zapíše jednou: údaje ze všech souborů se spojí, vyhraje delší poznámka a "
        "úplnější záznam. Cesta „Uložit jako“ se pamatuje, dokud ji nezměníte. Existující soubor se přepíše až po potvrzení.",
    ),
    "accounts": (
        "Účty Geocaching.com",
        "Účty, mezi kterými můžete přepínat v záhlaví. Heslo je potřeba jen pro automatické přihlášení; uložená "
        "relace (cookies) se znovu používá, takže se nemusíte přihlašovat znovu.\n\n"
        "Výchozí účet se použije při spuštění. Pořadí změníte přetažením ☰.",
    ),
    "log_templates": (
        "Šablony logů",
        "Hotové texty logů pro rozbalovací nabídku Šablona v části Hromadné logování. Vyberte jednu a zkopíruje "
        "se do pole Text logu, kde ji můžete ještě upravit.",
    ),
    "type_filter": (
        "Filtr typů keší",
        "Kliknutím na ikonu daný typ keše zapnete nebo vypnete.\n\n"
        "Rozsvícená ikona – keše tohoto typu se zpracují.\n"
        "Zhasnutá ikona – keše tohoto typu se PŘESKOČÍ.\n\n"
        "Ikony (zleva doprava): Tradiční, Multi-cache, Mystery, Letterbox, Wherigo, EarthCache, nefyzické keše "
        "(Virtual, Locationless, Webcam), Eventy (Event, CITO, Mega, Giga, ...).\n\n"
        "„Vybrat vše“ rozsvítí všechny ikony, „Zrušit vše“ je všechny zhasne. Filtr na záložce Hromadné logování platí pro vytváření, "
        "úpravu i mazání logů, odesílání konceptů a Kopírování uživatele. Nahrávání souřadnic má vlastní filtr.\n\n"
        "Typ se vezme ze souboru GPX, pokud ho obsahuje, jinak se zjistí na Geocaching.com (jeden dodatečný "
        "požadavek na keš). Keš, jejíž typ nelze určit, se nikdy nepřeskočí.",
    ),
    "safety": (
        "Bezpečnost a rozestupy proti detekci",
        "Geocaching.com automatizaci nemá rád, proto se požadavky rozkládají v čase.\n\n"
        "Min. / max. prodleva – náhodná pauza mezi dvěma kešemi (v sekundách).\n"
        "Pauza – delší přestávka po každých N keších.\n\n"
        "Nižší hodnoty jsou rychlejší, ale zvyšují riziko omezení počtu požadavků (HTTP 429), ověřování, že "
        "nejste robot, nebo omezení účtu. Pokud si nejste jistí, ponechte výchozí hodnoty.",
    ),
    "geodeep": (
        "Poznámky z Geodeepu",
        "Soubory GPX exportované z Geodeepu nesou v poznámkách ke keším další strukturovaná pole. Zaškrtněte "
        "pole, která se mají zkopírovat do osobní poznámky nahrávané na web.\n\n"
        "Nic nezaškrtnuto = poznámka se nahraje přesně tak, jak je v souboru.",
    ),
    "updates": (
        "Aktualizace aplikace",
        "Zkontroluje na GitHubu, zda je dostupné novější vydání GC Autologgeru.\n\n"
        "Aktualizovat automaticky – ještě před otevřením okna aplikace zjistí, zda existuje novější vydání, "
        "a pokud ano, nainstaluje je a restartuje se, takže vždy pracujete v nejnovější verzi (start je pak o pár sekund delší). "
        "Když aktualizace nejde provést (bez sítě, bez práva zápisu), aplikace se prostě spustí tak, jak je; "
        "každá verze se zkouší jen jednou.\n"
        "Nezaškrtnuto – novější verze se jen objeví na této stránce a v konzoli a nainstalujete ji tlačítkem.\n\n"
        "Windows .exe – nový exe se stáhne, zkontroluje (velikost a, pokud ho vydání publikuje, i kontrolní "
        "součet SHA-256) a po stisknutí Restartovat se vymění. Předchozí exe zůstane jako záloha pro případ, že "
        "výměna selže.\n\n"
        "Zdrojový kód / git checkout – git checkout se posune na tag vydání; do obyčejné složky se zdrojovými "
        "soubory se zkopírují soubory vydání (config.json, cookies a složka runs/ se nikdy nemění).",
    ),
    "ai": (
        "AI asistent",
        "Volitelné. Navrhuje odpovědi na otázky u EarthCache / Virtual keší z textu listingu a vaší osobní "
        "poznámky. Výsledek vždy zkontrolujete a upravíte, než se cokoli odešle.\n\n"
        "Poskytovatele, model a API klíč si volíte sami; text listingu a vaše poznámka se odesílají vybranému "
        "poskytovateli. Výchozí zdroj rozhoduje, jestli pole s odpovědí začne od vaší poznámky, nebo od AI.\n\n"
        "Asistenti – můžete uložit několik (například Gemini, Groq, školní server). Nastavit jako výchozí "
        "vybere asistenta pro odpovědi od AI (v okně s odpovědí můžete pro aktuální běh vybrat jiného); pořadí "
        "změníte přetažením úchytu. Tlačítko oka klíč zobrazí nebo skryje. Bez API klíče se nic neodesílá a "
        "použije se poznámka ke keši.\n\n"
        "Nastavení služby kompatibilní s OpenAI (Poskytovatel: OpenAI / MetaCentrum / Vlastní):\n"
        "• Groq (bezplatný klíč na console.groq.com) – základní URL https://api.groq.com/openai/v1, model např. llama-3.3-70b-versatile\n"
        "• OpenRouter (bezplatné modely končí na :free) – https://openrouter.ai/api/v1\n"
        "• xAI Grok (placený kredit) – https://api.x.ai/v1, název modelu z konzole xAI\n"
        "• MetaCentrum / e-INFRA CZ – adresa, kterou jste dostali (např. https://llm.metacentrum.cz/v1)\n"
        "Vložte klíč, stiskněte Otestovat připojení a potom Uložit (samotná stránka nastavení se ukládá "
        "automaticky). Názvy modelů se mění, proto si aktuální zkopírujte ze seznamu modelů poskytovatele.",
    ),
})
