# GC Autologger

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![GUI-CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-1db954.svg)](https://customtkinter.tomschimansky.com/)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

**GC Autologger** je desktopová aplikace pro hromadné logování keší a hromadné nahrávání souřadnic na [Geocaching.com](https://www.geocaching.com). S webem komunikuje přímo přes jeho interní REST a tRPC rozhraní, stejně jako [c:geo](https://www.cgeo.org/). Aplikace je česky, anglicky a německy.

Původně se jednalo o jednoduchý skript bez grafického rozhraní, který v prohlížeči klikal na správná tlačítka. Od té doby se však mnoho změnilo a z kdysi malého projektu s cílem ušetřit si zírání do telefonu na týmových výpravách (chtěl jsem jen na pár kliknutí zalogovat všechny kešky odlovené v daný den) se stala plnohodnotná aplikace se spoustou funkcí.

Kromě hromadného logování, editování a mazání logů dnes zvládne zároveň odesílat odpovědi na earth/virtual keše, velmi pohodlným způosobem – uživatel přehledně vidí listing, své poznámky z terénu a může si navolit vzory zpráv. Do psaní odpovědí lze navíc přes API napojit AI asistenta vlastního výběru, který při generování odpovědí na EC přednostně vychází z poznámek uživatele. Případně uživatel může zaškrtnout i auto-send, při kterém aplikace nečeká na schválení a odpovědi se rovnou odesílají.

Aplikace poslouží také jako desktopová náhrada z c:geo, pokud uživatel potřebuje hromadně nahrávat souřadnice. Nahrávání souřadnic zde funguje rycheji a človek má na dním výrazně větší kontrolu – při pádu si aplikace například pamatuje, kde bylo nahrávání přerušeno a dokáže správně navázat. Oproti c:geu umí nahrávat i poznámky a má vestavěné filtry pro typů keší.

Usnadnění života se uživatel dočká i pokud potřebuje používat ignore list. Například jede na dovolenou a sehnal seznam všech biltema keší v oblasti, které jej nezajímají, protože nechce do letadla tahat tyč. GC Autologger umožňuje přidat na ignore list na jedno kliknutí celý seznam, na jedno kliknutí ignore list vyprázdnit a mnoho dalšího.

Nakonec aplikce obsahuje i funkci spokojování více gpx files do jediného. Podporováno je mnoho používaných struktur (Garmin, Cachly, oficiální export z geocachingu či export ze c:gea; a další).

## Funkce

**Hromadné logování**
* Logy *Nalezeno*, *Nenalezeno*, *Poznámka*, *Potřebuje údržbu*, *Potřebuje archivaci* (s pojistkou). Šablony logů, datum s krokováním.
* Další akce: úprava a smazání vlastních logů, odeslání konceptů (draftů), import vlastních nálezů a kopírování logů jiného uživatele podle data.
* Odpovědi vlastníkům EarthCache a virtuálních keší (ručně, z poznámky nebo přes AI asistenta: Gemini a služby kompatibilní s OpenAI). Odpovědi se před odesláním kontrolují v okně, volitelně se odesílají automaticky.
* Filtr typů keší (ikony) platí pro logování, nahrávání souřadnic i kopírování uživatele.
* Omezení: u keší jen pro Premium nenajde účet bez Premium vlastní log, takže *Upravit* a *Smazat* hlásí „log nenalezen" (vytváření logů funguje).

**Nahrát souřadnice**
* Z GPX / LOC (GSAK, GeoGet, c:geo, Cachly, Garmin, Geodeep UNI / FULL, Pocket Query) se nahrávají opravené souřadnice i osobní poznámky.
* Režimy: *Úplné přepsání* nebo *Jen neupravené*. Archivované keše se vynechávají (nabídku jejich nahrání zapnete v Nastavení, Funkce).
* Má-li keš několik finálek, nahraje se hlavní a ostatní se připojí do poznámky.

**Ignorované keše**
* Hromadné přidání a odebrání z Ignore listu, import kódů ze seznamu záložek. Volitelně *Nejdřív zkopírovat do seznamu* (vybereš svůj seznam nebo vytvoříš nový) a *Po ignorování vyprázdnit zdrojový seznam*; ze zdroje se keš odebere až po úspěšném zkopírování. Záložkové seznamy vyžadují Premium.

**Sloučení GPX**
* Libovolný počet GPX souborů se uloží do jednoho. Formáty: FULL, UNI, Garmin, GeoGet, GSAK a Cachly, čte se i pravý Pocket Query a export z c:geo.
* Formát výstupu se předvolí podle většiny souborů nebo podle vaší volby *Nastavit jako výchozí*. Vypnuté typy keší zůstanou mimo nový soubor.
* Nic se tiše neztratí: co daný formát neuloží (např. původní souřadnice v UNI / Garmin / GeoGet), vypíše okno po sloučení.

**Bezpečnost a spolehlivost**
* Zpoždění s náhodným rozptylem, pauza po každých 50 keších, prohlížečové hlavičky, automatické znovupřihlášení při 401 / 403 a zpomalení při 429.
* Cookies jsou oddělené po účtech; přepínání účtů nevyžaduje nové přihlášení.
* Zastavené nebo přerušené běhy (i pád aplikace) lze později *Pokračovat* nebo *Zahodit*.

**Rozhraní**
* Tmavé okno s několika záložkami, ozubené kolo vpravo nahoře otevírá nastavení (účty, bezpečnostní posuvníky, AI asistenti, jazyk, *Velikost rozhraní* 75 až 250 %, sekce *Funkce*).
* Konzole s průběhem a odhadem času se šipkou pro sbalení; na malé obrazovce se výpis sbalí sám.
* Aktualizace: s volbou *Aktualizovat automaticky* se nová verze nainstaluje při startu; jinak ji jen oznámí. Po aktualizaci se ukáže okno *Co je nového*.

## Instalace

### Windows
1. Na stránce [Releases](https://github.com/Askew137/gc_autologger/releases) stáhněte `GC_Autologger_Setup.exe` a spusťte. Instaluje se pro aktuálního uživatele bez administrátorských práv, takže fungují i aktualizace z aplikace.
2. Bez instalace stačí přenosný `GC_Autologger.exe`.

Playwright a Chromium (záložní přihlášení přes prohlížeč při CAPTCHA) v exe nejsou. Běžné přihlášení a všechno ostatní funguje bez nich; záložní přihlášení vyžaduje spuštění ze zdrojů.

### macOS a Linux (ze zdrojů)
Potřebujete Python 3.9 nebo novější.

```bash
git clone https://github.com/Askew137/gc_autologger.git
cd gc_autologger
./start.sh            # vytvoří venv, doinstaluje závislosti a spustí aplikaci
./start.sh --cli      # interaktivní terminálové menu
```

Ručně: `python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt && python3 main.py`.

## Příkazová řádka (bez okna)

Každá operace jde spustit i bez okna: `python3 main.py PŘÍKAZ ...` (ve Windows `GC_Autologger.exe PŘÍKAZ ...`).

```bash
python3 main.py status                                    # účty, uložená relace, nastavení
python3 main.py parse  --file caches.gpx                  # offline: jaké GC kódy soubor obsahuje
python3 main.py log    --codes "GC1ABC GC2DEF" --type FOUND --date 2026-12-13 --text "TFTC" --dry-run
python3 main.py edit   --file codes.txt --text "Nový text"
python3 main.py delete --list "Můj seznam" --dry-run
python3 main.py ignore --codes GC1ABC --yes
python3 main.py drafts --list                             # koncepty; --publish je zveřejní
python3 main.py coords --file waypoints.gpx --mode unmodified --dry-run
python3 main.py lists  [--show NÁZEV_NEBO_KÓD]
python3 main.py gpx-merge --file a.gpx --file dir/ --to merged.gpx [--format garmin] [--skip-types events,earth]
python3 main.py diagnose [--online]                       # zpráva pro podporu
```

* `--dry-run` přečte vše z webu, ale nic nezmění; každý zápis jen oznámí. Bez něj příkaz, který něco mění, žádá potvrzení (bez terminálu `--yes`).
* Keše: `--codes` (libovolné oddělovače, řádky `[13-12-2026]` dávají data po dnech), `--file` (GPX / LOC, složka nebo textový soubor, opakovatelné), `--list` (seznam záložek podle názvu, kódu nebo URL). `--skip-types earth,virtual` a `--all-types` přebijí filtr typů z `config.json`.
* Odpovědi vlastníkům: `--answers log|only --answer-source note|ai|blank [--review-answers]`.
* `--json` vypisuje po řádcích JSON, `--output SOUBOR` zapisuje výstup do souboru, `--home SLOŽKA` použije jinou datovou složku, `--account JMÉNO` jiný účet. Návratový kód: 0 v pořádku, 1 některé položky selhaly, 2 špatné argumenty nebo odmítnuto, 3 přihlášení selhalo, 130 přerušeno.

## Podpora a testy

* *Nastavení, Kopírovat diagnostiku* (nebo `GC_Autologger.exe --diagnose [--online]`) uloží zprávu `diagnostics.txt` a dá ji do schránky: verze, složky, nastavení bez hesel a cookies, síťové kontroly, poslední řádky logu. Pošlete ji s hlášením chyby.
* Vše, co aplikace loguje, i každá neodchycená chyba je v `autologger.log` ve složce s `config.json`.
* Testy: `pip install -r requirements-dev.txt && python3 -m pytest tests -v`. Nesahají na skutečný `config.json` ani na síť (používají dočasnou složku přes `GC_AUTOLOGGER_HOME`). GitHub Actions je spouští na Windows a macOS při každém pushi do `main` a build Windows exe před zveřejněním jednou spustí hotový soubor.

## Struktura projektu

```
main.py               vstupní bod (okno, příkazy, --diagnose)
cli.py                interaktivní menu (--cli)
cli_commands.py       neinteraktivní příkazy
core/                 klient Geocaching.com, parser GPX, sloučení GPX, konfigurace, bezpečnostní logika, diagnostika
operations/           logování, nahrávání souřadnic, kopírování uživatele
gui/                  okno aplikace (CustomTkinter), nápověda, překlady
tests/                pytest: jednotkové testy, příkazy, scénáře okna, start-up test
```

## Disclaimer

This tool is designed for personal use to manage your own geocaching logs and solved coordinates. It's not meant for bulk logging thousands of caches without ever signing a logbook. That would be pointless and against the rules. Geocaching also doesn't like automation very much, so use GC Autologger at your own risk.
