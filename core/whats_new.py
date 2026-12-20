"""What changed in each version: shown once in a window after the app was updated (see UltimateApp._maybe_show_whats_new).

Add the newest version at the top of NOTES. Texts exist in English and Czech; other languages show the English ones.
"""
from typing import Dict, List, Optional, Tuple

NOTES: Dict[str, Dict[str, List[str]]] = {
    "2.1.1": {
        "en": [
            "New action \"Merge GPX\": load any number of GPX files (FULL, UNI, Garmin, GeoGet, GSAK, Cachly, Pocket Query, c:geo) and save them as one new file; nothing is dropped silently and what a format cannot hold is shown afterwards; cache types you switch off stay out of the new file.",
            "Interface size in the settings (75-250 %), handy on a phone or a 4K monitor; GC_AUTOLOGGER_SCALE=1.5 overrides it for scripted starts.",
            "Settings: new \"Features\" section with the AI switch, the choice to also upload coordinates of archived caches (archived caches are now left out by default) and an option to hide the console while the settings are open.",
            "The console has a fold/unfold arrow at its top edge, and the window can no longer be made so small that the console disappears; on a small screen the log starts folded.",
            "Ignore list: optionally copy the caches to a bookmark list of your choice (pick it from a drop-down); the copy is verified before anything is removed from the source list.",
            "Copy user with a password now reads all pages of the other user's log table (before, only the newest 20 logs), without a browser.",
            "Several finals of one cache (for example in a Pocket Query edited in GeoGet) are no longer lost when uploading coordinates: the best one is uploaded, the others go into the note.",
            "This window: after every update you see what is new.",
        ],
        "cs": [
            "Nová akce „Sloučení GPX“: nahrajete libovolné množství GPX souborů (FULL, UNI, Garmin, GeoGet, GSAK, Cachly, Pocket Query, c:geo) a uložíte je jako jeden nový soubor; nic se tiše neztratí a co formát neuloží, se po sloučení ukáže; vypnuté typy keší zůstanou mimo nový soubor.",
            "Velikost rozhraní v nastavení (75–250 %), hodí se na telefonu nebo 4K monitoru; při skriptovaném spuštění ji přebije GC_AUTOLOGGER_SCALE=1.5.",
            "Nastavení: nová sekce „Funkce“ s přepínačem AI, volbou nahrávat souřadnice i archivovaných keší (archivované se teď standardně vynechávají) a možností skrýt konzoli, když jsou otevřená nastavení.",
            "Konzole má na horním okraji šipku pro sbalení/rozbalení a okno už nejde zmenšit tak, aby konzole zmizela; na malé obrazovce je výpis na začátku sbalený.",
            "Ignore list: keše můžete volitelně zkopírovat do záložkového seznamu podle vlastního výběru (roleta vašich seznamů); před odebráním ze zdrojového seznamu se kopie ověří.",
            "Kopírovat uživatele s heslem teď načte všechny stránky logů druhého hráče (dřív jen nejnovějších 20) a bez prohlížeče.",
            "Víc finálek u jedné keše (např. v Pocket Query upraveném v GeoGetu) se při nahrávání souřadnic neztratí: nahraje se nejlepší, ostatní jdou do poznámky.",
            "Toto okno: po každé aktualizaci uvidíte, co je nového.",
        ],
    },
    "2.1.0": {
        "en": [
            "Send drafts of another account (with photos) as the active account, optionally deleting the drafts afterwards.",
            "Import GC codes from the console, and a \"Subtract imported codes\" switch that removes codes instead of adding them.",
            "Settings moved under the gear in the header; one \"Update automatically\" checkbox installs new versions at startup.",
        ],
        "cs": [
            "Odeslání konceptů z jiného účtu (včetně fotek) jako aktivní účet, volitelně se smazáním konceptů.",
            "Import GC kódů z konzole a přepínač „Odečíst importované kódy“, který kódy odebírá místo přidávání.",
            "Nastavení je pod ozubeným kolečkem v hlavičce; jediný checkbox „Aktualizovat automaticky“ instaluje nové verze při startu.",
        ],
    },
}


def version_key(version: str) -> Tuple[int, ...]:
    """'2.1.10' -> (2, 1, 10); anything unreadable sorts as 0."""
    parts = []
    for p in str(version).strip().lstrip("vV").split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def notes_since(last_seen: str, current: str, language: str = "en",
                notes: Optional[Dict[str, Dict[str, List[str]]]] = None) -> List[Tuple[str, List[str]]]:
    """[(version, bullets)] newest first, for the versions after `last_seen` up to `current`.
    last_seen empty (an install that predates this feature) -> only the current version."""
    notes = NOTES if notes is None else notes
    cur = version_key(current)
    seen = version_key(last_seen) if last_seen else None
    out = []
    for ver in sorted(notes, key=version_key, reverse=True):
        key = version_key(ver)
        if key > cur:
            continue
        if seen is None and key != cur:
            continue
        if seen is not None and key <= seen:
            continue
        texts = notes[ver]
        out.append((ver, list(texts.get(language) or texts.get("en") or [])))
    return [(v, b) for v, b in out if b]
