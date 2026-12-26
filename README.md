# GC Autologger

**Čeština** | [English](README.en.md)

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![GUI-CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-1db954.svg)](https://customtkinter.tomschimansky.com/)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

**GC Autologger** je open-source desktopová aplikace pro hromadné logování keší a hromadné nahrávání souřadnic na [Geocaching.com](https://www.geocaching.com). S webem komunikuje přímo přes jeho interní REST a tRPC rozhraní, stejně jako například [c:geo](https://www.cgeo.org/). Aplikaci lze používat v češtině, angličtině a němčině.

Původně se jednalo o jednoduchý skript bez grafického rozhraní, který v prohlížeči klikal na správná tlačítka. Od té doby se však mnoho změnilo a z kdysi malého projektu s cílem ušetřit si zírání do telefonu na týmových výpravách (chtěl jsem jen na pár kliknutí zalogovat všechny kešky odlovené v daný den) se stala plnohodnotná aplikace se spoustou funkcí.

Kromě hromadného logování, editování a mazání logů dnes zvládne zároveň odesílat odpovědi na earth/virtual keše, velmi pohodlným způsobem – uživatel přehledně vidí listing, své poznámky z terénu a může si navolit vzory zpráv. Do psaní odpovědí lze navíc přes API napojit AI asistenta vlastního výběru, který při generování odpovědí na EC přednostně vychází z poznámek uživatele. Případně uživatel může zaškrtnout i auto-send, při kterém se nečeká na schválení a odpovědi se rovnou odesílají.

![Hromadné logování](docs/screenshots/logovani.png)

Aplikace poslouží také jako desktopová náhrada c:geo, pokud uživatel potřebuje hromadně nahrávat souřadnice. Nahrávání souřadnic zde funguje rychleji a člověk má nad ním i výrazně větší kontrolu – při pádu si aplikace například pamatuje, kde bylo nahrávání přerušeno, a dokáže správně navázat. Oproti c:geu umí nahrávat i poznámky a má vestavěné filtry pro typy keší.

![Nahrát souřadnice](docs/screenshots/souradnice.png)

Usnadnění života se uživatel dočká i tehdy, pokud potřebuje používat ignore list. Například jede na dovolenou a sehnal seznam všech biltema keší v oblasti, které jej nezajímají, protože nechce do letadla tahat tyč. GC Autologger umožňuje přidat na ignore list na jedno kliknutí celý seznam, na jedno kliknutí ignore list vyprázdnit a mnoho dalšího.

![Ignorované keše](docs/screenshots/ignore.png)

Nakonec aplikace obsahuje i funkci slučování více GPX souborů do jednoho. Podporováno je mnoho používaných struktur (Garmin, Cachly, oficiální export z geocachingu či export z c:geo; a další).

![Sloučení GPX](docs/screenshots/gpx.png)

## Funkce

**Logování**
* **Hromadné logy**: Nalezeno, Nenalezeno, Poznámka, Potřebuje údržbu, Potřebuje archivaci (s pojistkou). Šablony textů, datum s krokováním.
* **Úprava a mazání vlastních logů**, **odeslání konceptů** (draftů). U keší jen pro Premium to bez Premium účtu nejde (vlastní log tam není vidět), vytváření logů funguje.
* **Odpovědi vlastníkům EarthCache a virtuálů**: ručně, z poznámek, nebo přes AI asistenta (Gemini a služby kompatibilní s OpenAI). Kontrola v okně, nebo *auto-send*.
* **Kódy keší** se berou z vloženého textu, z GPX, ze seznamu záložek, z konzole, z *Mých nálezů* podle data nebo z logů jiného uživatele (*Kopírovat uživatele*). Volba *Odečíst importované kódy* je naopak odebere.
* **Filtr typů keší** (ikony) platí pro logování, nahrávání souřadnic i kopírování uživatele.

**Souřadnice**
* Opravené souřadnice i osobní poznámky z GPX / LOC (GSAK, GeoGet, c:geo, Cachly, Garmin, Geodeep, Pocket Query).
* Režimy *Úplné přepsání* a *Jen neupravené*. Archivované keše se vynechávají. Má-li keš víc finálek, nahraje se hlavní a ostatní se připojí do poznámky.

**Ignore list**
* Hromadné přidání i odebrání, import kódů ze seznamu záložek.
* Volitelně se ignorovaná keš nejdřív zkopíruje do vybraného seznamu a až poté odebere ze zdrojového (vyžaduje Premium).

**Sloučení GPX**
* Libovolný počet souborů do jednoho, i smíchaných: c:geo, GSAK, GeoGet, Geodeep, Garmin, Cachly, Pocket Query.
* Finálka jako přepsané souřadnice, nebo jako waypoint; obojí i s poznámkou přečte c:geo a GSAK. Cizí logy se nekopírují, soubor je díky tomu malý.
* Filtr typů keší a volba vynechat keše, které finálku nemají. Keše se souřadnicemi jen v textu poznámky nejdřív nabídne k výběru.

**Obecně**
* Více účtů s oddělenými cookies; souřadnice a ignorování lze spustit pro víc účtů za sebou.
* Přerušené běhy (i po pádu) lze *Pokračovat* nebo *Zahodit*.
* Bezpečné tempo: zpoždění s rozptylem, pauzy, automatické znovupřihlášení a zpomalení při omezení ze strany webu.
* Tmavé okno, nastavení pod ozubeným kolem (jazyk, velikost rozhraní, AI asistenti), konzole s průběhem a odhadem času.
* Automatické aktualizace, okno *Co je nového*, diagnostika pro hlášení chyb.

## Instalace

**Windows:** na stránce [Releases](https://github.com/Askew137/gc_autologger/releases) stáhněte `GC_Autologger_Setup.exe` a spusťte (instaluje se bez administrátorských práv, takže fungují i aktualizace z aplikace). Bez instalace stačí přenosný `GC_Autologger.exe`. Záložní přihlášení přes prohlížeč při CAPTCHA (Playwright + Chromium) v exe není, vyžaduje spuštění ze zdrojů; všechno ostatní funguje.

**macOS a Linux** (Python 3.9+):

```bash
git clone https://github.com/Askew137/gc_autologger.git
cd gc_autologger
./start.sh          # vytvoří venv, doinstaluje závislosti a spustí aplikaci
```

Volitelně si `start.sh` můžete nabindovat na libovolný volný příkaz v terminálu, třeba `gc`. Ve složce projektu spusťte (macOS, zsh; v bashi místo `~/.zshrc` použijte `~/.bashrc`):

```bash
echo "alias gc='$PWD/start.sh'" >> ~/.zshrc && source ~/.zshrc
```

Pak stačí napsat `gc` a program se spustí.

## Podpora a vývoj

* **Nastavení, Kopírovat diagnostiku** (nebo `GC_Autologger.exe --diagnose`) uloží zprávu `diagnostics.txt` (verze, složky, nastavení bez hesel, síťové kontroly, poslední řádky logu). Pošlete ji s hlášením chyby. Vše, co aplikace loguje, je v `autologger.log` ve složce s `config.json`.
* **Testy:** `pip install -r requirements-dev.txt && python3 -m pytest tests -v`. Nesahají na skutečný `config.json` ani na síť. GitHub Actions je spouští na Windows a macOS při každém pushi.
* **Struktura:** `main.py` (vstup), `cli.py` a `cli_commands.py` (terminál), `core/` (klient, parser a sloučení GPX, konfigurace, bezpečnost), `operations/` (logování, souřadnice, kopírování uživatele), `gui/` (okno, nápověda, překlady), `tests/`.

## Příkazová řádka

Všechno z okna jde spustit i bez něj: `python3 main.py PŘÍKAZ ...` (ve Windows `GC_Autologger.exe PŘÍKAZ ...`). `./start.sh --cli` otevře interaktivní menu v terminálu.

| Příkaz | K čemu |
|---|---|
| `status` | účty, uložená relace, nastavení |
| `parse` | offline: jaké GC kódy obsahuje soubor nebo text |
| `log` | hromadně zalogovat (`--type FOUND --date 2026-12-13 --text "TFTC"`) |
| `edit`, `delete` | upravit nebo smazat vlastní logy |
| `drafts` | koncepty (`--list`, `--publish`) |
| `coords` | nahrát souřadnice a poznámky z GPX / LOC |
| `ignore`, `unignore` | přidat na ignore list nebo z něj odebrat |
| `lists` | seznamy záložek účtu |
| `gpx-merge` | sloučit GPX soubory (`--to merged.gpx --format corrected`) |
| `diagnose` | zpráva pro podporu |

Keše se zadávají přes `--codes "GC1ABC GC2DEF"`, `--file` (GPX / LOC / textový soubor / složka) nebo `--list` (seznam záložek). Užitečné přepínače:

* `--dry-run`: přečte vše z webu, ale nic nezmění, zápisy jen oznámí. Bez něj příkaz, který něco mění, žádá potvrzení (bez terminálu `--yes`).
* `--skip-types earth,virtual` / `--all-types`: filtr typů keší jen pro tento běh.
* `--json`, `--output SOUBOR`, `--home SLOŽKA`, `--account JMÉNO`: strojový výstup, soubor, jiná datová složka, jiný účet.
* Návratový kód: 0 v pořádku, 1 některé položky selhaly, 2 špatné argumenty, 3 přihlášení selhalo, 130 přerušeno.

Příklad: `python3 main.py log --codes "GC1ABC GC2DEF" --type FOUND --text "TFTC" --dry-run`

## Upozornění

Nástroj je určen pro osobní použití při správě vlastních logů a vyluštěných souřadnic. Nebyl vytvořen se záměrem hromadně logovat tisíce keší z gauče – takové počínání mi naopak přijde zbytečné a navíc je obvykle proti pravidlům (u většiny typů keší hráč **musí být zapsaný v logbooku**). Geocaching automatizaci mimochodem nemá rád, používejte GC Autologger jen na vlastní nebezpečí :)

*Aplikace vznikla za vydatného přispění AI modelů Gemini 3.8-flash a Claude Sonnet 5.5.*
