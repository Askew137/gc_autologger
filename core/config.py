"""
Configuration manager for GC Autologger.
Handles loading, updating, migrating, and saving settings to config.json.
Provides full backwards compatibility with legacy InputData.json.
"""

from __future__ import annotations

import os
import sys
import time
import json
import shutil
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any

from core.cache_types import GROUP_KEYS, classify_any


_CACHED_BASE_DIR: Optional[str] = None


def _is_dir_writable(path: str) -> bool:
    """Test if a directory is writable by attempting to create and remove a probe file."""
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        return False

    test_file = os.path.join(path, f".write_test_{os.getpid()}_{int(time.time() * 1000)}.tmp")
    try:
        with open(test_file, "w") as f:
            f.write("test")
        os.remove(test_file)
        return True
    except Exception:
        return False


def get_base_dir() -> str:
    """
    Get the persistent directory for storing user data (config.json, session_cookies.json, runs/).
    - In portable mode: If the executable directory (or development repository root) is writable,
      user data is kept directly alongside the application.
    - In installed/system mode (e.g. C:\\Program Files\\... or read-only locations):
      User data is safely placed into the OS user profile:
        - Windows: %APPDATA%\\GC Autologger
        - macOS:   ~/Library/Application Support/GC Autologger
        - Linux:   $XDG_CONFIG_HOME/gc_autologger or ~/.config/gc_autologger
    """
    global _CACHED_BASE_DIR
    # Explicit override (tests, CI smoke test of the exe, support): GC_AUTOLOGGER_HOME=<folder>
    override = os.environ.get("GC_AUTOLOGGER_HOME", "").strip()
    if override:
        override = os.path.abspath(os.path.expanduser(override))
        if _is_dir_writable(override):
            _CACHED_BASE_DIR = override
            return override

    if _CACHED_BASE_DIR and _is_dir_writable(_CACHED_BASE_DIR):
        return _CACHED_BASE_DIR

    # 1. Candidate directory (portable folder next to executable or repo root)
    if getattr(sys, "frozen", False):
        candidate_dir = os.path.dirname(os.path.abspath(sys.executable))
    else:
        candidate_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # 2. If candidate directory is writable, use it (portable mode)
    if _is_dir_writable(candidate_dir):
        _CACHED_BASE_DIR = candidate_dir
        return candidate_dir

    # 3. Candidate directory is read-only (e.g. C:\Program Files\GC Autologger).
    # Fallback to standard user application data directory.
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            user_dir = os.path.join(appdata, "GC Autologger")
        else:
            user_dir = os.path.join(os.path.expanduser("~"), "AppData", "Roaming", "GC Autologger")
    elif sys.platform == "darwin":
        user_dir = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "GC Autologger")
    else:
        xdg_config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
        user_dir = os.path.join(xdg_config, "gc_autologger")

    try:
        os.makedirs(user_dir, exist_ok=True)
    except Exception:
        pass

    # If an existing config.json or session_cookies.json exists in candidate_dir, copy to user_dir as initial seed
    try:
        src_cfg = os.path.join(candidate_dir, "config.json")
        dst_cfg = os.path.join(user_dir, "config.json")
        if os.path.exists(src_cfg) and not os.path.exists(dst_cfg):
            shutil.copy2(src_cfg, dst_cfg)

        src_cookies = os.path.join(candidate_dir, "session_cookies.json")
        dst_cookies = os.path.join(user_dir, "session_cookies.json")
        if os.path.exists(src_cookies) and not os.path.exists(dst_cookies):
            shutil.copy2(src_cookies, dst_cookies)
    except Exception:
        pass

    _CACHED_BASE_DIR = user_dir
    return user_dir


def get_bundle_dir() -> str:
    """
    Get the directory containing bundled read-only assets (assets/, config.example.json).
    When packaged with PyInstaller --onefile, resources are unpacked into sys._MEIPASS.
    When running in development, returns the repository root directory.
    """
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@dataclass
class AccountConfig:
    id: str
    username: str
    password: str = ""
    is_default: bool = False


@dataclass
class SafetyConfig:
    min_delay_seconds: float = 0.7
    max_delay_seconds: float = 1.2
    breather_interval: int = 50
    breather_duration_seconds: float = 4.0
    auto_relogin: bool = True


# Old config.json versions stored six booleans; each one stands for these cache type groups
_LEGACY_FLAG_GROUPS = {
    "omit_traditional": ("traditional",),
    "omit_other": ("multi", "mystery", "letterbox", "wherigo"),
    "omit_earthcache": ("earth",),
    "omit_events": ("events",),
    "omit_virtual": ("virtual",),   # one group now: Virtual + Locationless + Webcam (the old GUI label said so too)
    "omit_webcam": ("virtual",),
}


@dataclass
class FilterConfig:
    """
    Cache types that are SKIPPED when logging and copying a user (the coordinate upload has its own FilterConfig).
    `excluded_types` holds group keys from core.cache_types (e.g. "earth", "events").
    An empty list means nothing is filtered (every type button is "lit" in the GUI).
    """
    excluded_types: List[str] = field(default_factory=list)

    # -- core API --------------------------------------------------------------------------
    @property
    def has_any_enabled(self) -> bool:
        return bool(self.excluded_types)

    def excludes_group(self, key: str) -> bool:
        return key in self.excluded_types

    def set_group_excluded(self, key: str, excluded: bool) -> None:
        current = set(self.excluded_types)
        (current.add if excluded else current.discard)(key)
        self.excluded_types = [k for k in GROUP_KEYS if k in current]   # canonical order, no duplicates

    def set_all_excluded(self, excluded: bool) -> None:
        self.excluded_types = list(GROUP_KEYS) if excluded else []

    def is_excluded(self, *cache_type_candidates: Any) -> bool:
        """
        True if the cache type (numeric id and/or name, first one that is recognised wins)
        belongs to an excluded group. Unknown types are never filtered.
        """
        if not self.excluded_types:
            return False
        key = classify_any(*cache_type_candidates)
        return key is not None and key in self.excluded_types

    def filter_list_items(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Items of a Geocaching.com list (`geocacheType` is a numeric id, or a dict with id/name, or a type name)
        without the caches of excluded types. Items of an unknown type are kept.
        """
        if not self.excluded_types:
            return list(items)
        kept = []
        for item in items:
            c_type = item.get("geocacheType")
            if isinstance(c_type, dict):
                excluded = self.is_excluded(c_type.get("id"), c_type.get("name"))
            else:
                excluded = self.is_excluded(c_type)
            if not excluded:
                kept.append(item)
        return kept

    # -- persistence -----------------------------------------------------------------------
    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "FilterConfig":
        raw = raw if isinstance(raw, dict) else {}
        listed = raw.get("excluded_types")
        if isinstance(listed, list):
            keys = {("virtual" if k == "webcam" else k) for k in listed}   # "webcam" was merged into "virtual"
            keys = {k for k in keys if k in GROUP_KEYS}
        else:
            # config.json written by an older version: derive from the six booleans
            legacy = raw.get("omit_virtual_earth_webcam", raw.get("omit_virtual_and_earth", False))
            defaults = {
                "omit_virtual": legacy,
                "omit_earthcache": raw.get("omit_earth", legacy),
                "omit_webcam": legacy,
            }
            keys = set()
            for flag, groups in _LEGACY_FLAG_GROUPS.items():
                if bool(raw.get(flag, defaults.get(flag, False))):
                    keys.update(groups)
        return cls(excluded_types=[k for k in GROUP_KEYS if k in keys])

    def to_dict(self) -> Dict[str, Any]:
        """Saved with the legacy booleans too, so an older app version can still read the file."""
        excluded = set(self.excluded_types)
        out: Dict[str, Any] = {"excluded_types": list(self.excluded_types)}
        for flag, groups in _LEGACY_FLAG_GROUPS.items():
            out[flag] = all(g in excluded for g in groups)
        return out


@dataclass
class UpdatesConfig:
    auto_check: bool = True  # Check for updates automatically on startup
    auto_install: bool = False  # ... and install a newer version right away, before the window opens (needs auto_check)
    last_auto_target: str = ""  # version the automatic install was last tried for (never tried twice: no restart loop)


UI_SCALES = (0.75, 1.0, 1.25, 1.5, 2.0, 2.5)


def clamp_ui_scale(value) -> float:
    """A usable interface scale (0.5 - 3.0); anything unreadable means 100 %."""
    try:
        v = float(str(value).replace(",", ".").replace("%", ""))
    except (TypeError, ValueError):
        return 1.0
    if v > 10:                      # written as a percentage
        v /= 100.0
    return round(min(3.0, max(0.5, v)), 2)


@dataclass
class GpxMergeConfig:
    output_path: str = ""        # where the merged file is written (remembered until the user changes it)
    mode: str = "corrected"      # one of gpx_merge.MODES: the final as the coordinates of the cache / as a waypoint
    skip_without_final: bool = True     # leave out mystery, multi ... caches whose final no file knows
    filters: FilterConfig = field(default_factory=FilterConfig)   # cache types left OUT of the merged file


@dataclass
class GuiConfig:
    theme: str = "dark"          # "dark" | "light" | "system"
    color_theme: str = "blue"
    language: str = ""           # "en" | "cs" | "de"; empty = follow the system language
    ui_scale: float = 1.0        # size of the whole interface (1.0 = 100 %); applied at the next start
    console_collapsed: bool = False          # the live console at the bottom is folded away
    console_auto_hide_in_settings: bool = False   # fold the console away while the settings page is open


@dataclass
class GeodeepNotesConfig:
    include_date: bool = False
    include_drive_in: bool = False
    include_verified: bool = False
    include_notes: bool = False

    @property
    def has_any_enabled(self) -> bool:
        return self.include_date or self.include_drive_in or self.include_verified or self.include_notes


@dataclass
class SystemPromptConfig:
    name: str = ""
    prompt: str = ""


def get_default_system_prompts() -> List[SystemPromptConfig]:
    return [
        SystemPromptConfig(
            name="🇨🇿 Čeština",
            prompt=(
                "Jsi zkušený asistent pro EarthCache a Virtual geocaching v České republice.\n"
                "Tvým úkolem je na základě listingu (a případné poznámky hráče) připravit velmi stručné, věcné odpovědi na otázky pro ownera keše.\n"
                "Pravidla:\n"
                "1. Odpověz v češtině, formátuj striktně jako očíslovaný seznam: 1) ..., 2) ...\n"
                "2. Pokud jsou odpovědi nebo nápovědy uvedeny v poznámce hráče, použij je přednostně a zformuluj je přesně.\n"
                "3. Pokud listing ani poznámka přímo neobsahuje odpověď na terénní či historickou otázku (např. nadmořská výška, počátek těžby), použij své všeobecné geografické a historické znalosti dané lokality a doplň nejreálnější hodnotu.\n"
                "4. Pokud je některý bod v otázkách pokyn k přiložení fotografie do logu (nikoliv otázka s odpovědí), napiš: 'Foto přiloženo k logu.'.\n"
                "5. Neuváděj žádné úvodní ani závěrečné zdvořilostní fráze (žádné 'Ahoj', žádné 'S pozdravem'), pouze samotné číslované odpovědi.\n"
                "6. Vždy odpověz, i když si nejsi jistý: tipni nejpravděpodobnější hodnotu a nepiš žádné vysvětlivky ani poznámky v závorkách."
            )
        ),
        SystemPromptConfig(
            name="🇬🇧 English",
            prompt=(
                "You are an expert assistant for EarthCache and Virtual geocaching.\n"
                "Your task is to prepare very concise, factual answers to the listing questions for the cache owner based on the cache listing (and the player's personal field note, if any).\n"
                "Rules:\n"
                "1. Respond in English, format strictly as a numbered list: 1) ..., 2) ...\n"
                "2. If answers or hints are provided in the player's note, prioritize them and formulate them accurately.\n"
                "3. If neither the listing nor note explicitly contains the answer to a field or historical question (e.g. altitude, mining origins), use your general geographic and historical knowledge of the site to supply the most realistic value.\n"
                "4. If an item in the questions is an instruction to attach a photo to the log (not a question to be answered), write: 'Photo attached to the log.'.\n"
                "5. Do not include any introductory or concluding pleasantries (no 'Hello', no 'Best regards'), output only the numbered answers.\n"
                "6. Always answer, even if you are not sure: guess the most likely value and do not write any explanations or remarks in brackets."
            )
        ),
        SystemPromptConfig(
            name="🇩🇪 Deutsch",
            prompt=(
                "Du bist ein erfahrener Assistent für EarthCache- und Virtual-Geocaching.\n"
                "Deine Aufgabe ist es, anhand des Cache-Listings (und eventueller persönlicher Feldnotizen des Spielers) sehr präzise, sachliche Antworten auf die Listing-Fragen für den Cache-Owner zu verfassen.\n"
                "Regeln:\n"
                "1. Antworte auf Deutsch, formatiere streng als nummerierte Liste: 1) ..., 2) ...\n"
                "2. Falls Antworten oder Hinweise in den Notizen des Spielers vorhanden sind, verwende diese vorrangig und formuliere sie exakt.\n"
                "3. Wenn weder Listing noch Notizen die Antwort auf eine Gelände- oder historische Frage enthalten (z. B. Höhe über dem Meeresspiegel, Beginn des Abbaus), nutze dein allgemeines geografisches und historisches Wissen über den Ort, um den realistischsten Wert einzusetzen.\n"
                "4. Wenn ein Punkt in den Fragen eine Anweisung zum Hochladen eines Fotos ins Log ist (keine zu beantwortende Frage), schreibe: 'Foto im Log beigefügt.'.\n"
                "5. Keine einleitenden oder abschließenden Grußformeln (kein 'Hallo', kein 'Viele Grüße'), gib ausschließlich die nummerierten Antworten aus.\n"
                "6. Antworte immer, auch wenn du dir nicht sicher bist: rate den wahrscheinlichsten Wert und schreibe keine Erklärungen oder Anmerkungen in Klammern."
            )
        )
    ]


# The Message Center has no field for the cache; the website itself starts such a message with this text.
DEFAULT_ANSWER_INTRO = "Regarding {gccode}: {cachename} – "


@dataclass
class AnswerTemplate:
    name: str = ""
    text: str = ""
    ai_prompt: str = ""
    intro: str = DEFAULT_ANSWER_INTRO        # opening of the message (the website's own wording); empty = none


@dataclass
class AiConfig:
    enabled: bool = False
    provider: str = "openai"  # "openai" (OpenAI / MetaCentrum / Custom) or "gemini"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    base_url: str = ""
    thinking_budget: int = 1024
    system_prompts: List[SystemPromptConfig] = field(default_factory=get_default_system_prompts)
    system_prompt: str = ""

    def get_system_prompt(self, name: Optional[str] = None) -> str:
        if name:
            for sp in self.system_prompts:
                if sp.name.strip().lower() == name.strip().lower():
                    return sp.prompt
        if self.system_prompts:
            return self.system_prompts[0].prompt
        return self.system_prompt or (get_default_system_prompts()[0].prompt)


@dataclass
class AiProfile:
    """One saved AI assistant (provider + key + model). The active one is mirrored into AppConfig.ai."""
    name: str = "Assistant 1"
    provider: str = "openai"          # "openai" (OpenAI-compatible: OpenAI, Groq, OpenRouter, MetaCentrum...) or "gemini"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    base_url: str = ""
    thinking_budget: int = 1024

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key.strip())


@dataclass
class AppConfig:
    accounts: List[AccountConfig] = field(default_factory=list)
    folder_path: str = ""
    last_browse_dir: str = ""
    log_templates: List[str] = field(default_factory=lambda: [
        "TFTC.",
        "DFDC.",
        "Díky za keš."
    ])
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    filters: FilterConfig = field(default_factory=FilterConfig)
    coords_filters: FilterConfig = field(default_factory=FilterConfig)   # own type filter of the coordinate upload tab
    coords_skip_archived: bool = False       # coordinate upload: leave out caches the GPX marks as archived
    show_archived_option: bool = False       # show the "Omit archived" choice; hidden = archived caches are always left out
    ignore_empty_source: bool = False        # Ignore tab: take the caches out of the source list after ignoring them
    ignore_copy_enabled: bool = False        # Ignore tab: copy the caches to ignore_copy_list_name before they leave the source list
    ignore_copy_list_name: str = ""          # name of that bookmark list (remembered)
    last_seen_version: str = ""              # the version whose "what's new" window was shown last
    gpx_merge: GpxMergeConfig = field(default_factory=GpxMergeConfig)
    gui: GuiConfig = field(default_factory=GuiConfig)
    geodeep_notes: GeodeepNotesConfig = field(default_factory=GeodeepNotesConfig)
    answer_templates: List[AnswerTemplate] = field(default_factory=lambda: [
        AnswerTemplate(
            name="Default",
            text="Ahoj, zasílám odpovědi na otázky z listingu:\n[...]\n\nDíky za keš!\n{username}"
        )
    ])
    selected_answer_template: str = "Default"
    send_answers: bool = False        # legacy flag, kept in sync with answer_mode != "off"
    answer_mode: str = "off"          # "off" | "log" (send answers, then log) | "only" (just send answers)
    default_answer_source: str = "note"  # "blank", "note", "ai"
    ai: AiConfig = field(default_factory=AiConfig)             # the ACTIVE assistant + the shared system prompts
    ai_features: bool = True                                   # master switch: False hides every AI function
    ai_profiles: List[AiProfile] = field(default_factory=lambda: [AiProfile()])
    active_ai_profile: str = ""
    updates: UpdatesConfig = field(default_factory=UpdatesConfig)

    # ---- saved AI assistants -------------------------------------------------
    def active_profile(self) -> AiProfile:
        """The selected assistant; there is always at least one (a blank one on a first run)."""
        if not self.ai_profiles:
            self.ai_profiles.append(AiProfile())
        for p in self.ai_profiles:
            if p.name == self.active_ai_profile:
                return p
        self.active_ai_profile = self.ai_profiles[0].name
        return self.ai_profiles[0]

    def sync_ai_to_profile(self) -> None:
        """Copy the working AI settings (config.ai) into the active saved assistant."""
        p = self.active_profile()
        p.provider, p.api_key, p.model = self.ai.provider, self.ai.api_key, self.ai.model
        p.base_url, p.thinking_budget = self.ai.base_url, self.ai.thinking_budget

    def activate_ai_profile(self, name: str) -> None:
        """Make a saved assistant the working one (config.ai); system prompts are shared by all assistants."""
        self.active_ai_profile = name
        p = self.active_profile()
        self.ai.provider, self.ai.api_key, self.ai.model = p.provider, p.api_key, p.model
        self.ai.base_url, self.ai.thinking_budget = p.base_url, p.thinking_budget
        self.ai.enabled = p.is_configured

    def unique_ai_profile_name(self, base: str = "Assistant") -> str:
        names = {p.name for p in self.ai_profiles}
        n = len(self.ai_profiles) + 1
        while f"{base} {n}" in names:
            n += 1
        return f"{base} {n}"

    @property
    def skip_archived(self) -> bool:
        """Whether the coordinate upload leaves out archived caches: always, unless the user chose to see the option."""
        return bool(self.coords_skip_archived) if self.show_archived_option else True

    @property
    def ai_ready(self) -> bool:
        """True when AI is switched on and the active assistant has an API key, i.e. AI answers can be generated."""
        return self.ai_features and bool(self.ai.api_key.strip())

    @property
    def auto_update(self) -> bool:
        return self.updates.auto_check

    @auto_update.setter
    def auto_update(self, val: bool) -> None:
        self.updates.auto_check = bool(val)


class ConfigManager:
    """Manages reading and writing application configuration."""

    def __init__(self, config_dir: Optional[str] = None):
        if not config_dir:
            config_dir = get_base_dir()
        self.config_dir = config_dir
        self.config_file = os.path.join(self.config_dir, "config.json")
        bundle_example = os.path.join(get_bundle_dir(), "config.example.json")
        self.example_file = bundle_example if os.path.exists(bundle_example) else os.path.join(self.config_dir, "config.example.json")
        self.config: AppConfig = AppConfig()
        self.load_error: Optional[str] = None  # set when config.json was unreadable (GUI may show it)
        self.load()

    def load(self) -> AppConfig:
        """Load configuration from config.json or migrate from InputData.json."""
        if not os.path.exists(self.config_file):
            # Check for legacy InputData.json in parent directory
            legacy_path = os.path.join(os.path.dirname(self.config_dir), "gc_autologger", "InputData.json")
            if os.path.exists(legacy_path):
                self._migrate_legacy_config(legacy_path)
            elif os.path.exists(self.example_file):
                try:
                    shutil.copy(self.example_file, self.config_file)
                except Exception:
                    pass

        if os.path.exists(self.config_file):
            try:
                # utf-8-sig tolerates a BOM added by Notepad / PowerShell
                with open(self.config_file, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                self.config = self._dict_to_config(data)
            except Exception as e:
                backup = self._backup_unreadable_config()
                self.load_error = (
                    f"config.json could not be read ({e}). Defaults are used"
                    + (f"; the original file was saved as {os.path.basename(backup)}." if backup else ".")
                )
                print(f"Warning: {self.load_error}")
                self.config = AppConfig()
        else:
            self.config = AppConfig()

        return self.config

    def save(self) -> bool:
        """Save current configuration to config.json with pretty indentation."""
        try:
            self.config.sync_ai_to_profile()
            raw_dict = {
                "accounts": [asdict(a) for a in self.config.accounts],
                "folder_path": self.config.folder_path,
                "last_browse_dir": self.config.last_browse_dir,
                "log_templates": self.config.log_templates,
                "safety": asdict(self.config.safety),
                "filters": self.config.filters.to_dict(),
                "coords_filters": self.config.coords_filters.to_dict(),
                "coords_skip_archived": bool(self.config.coords_skip_archived),
                "show_archived_option": bool(self.config.show_archived_option),
                "ignore_empty_source": bool(self.config.ignore_empty_source),
                "ignore_copy_enabled": bool(self.config.ignore_copy_enabled),
                "ignore_copy_list_name": self.config.ignore_copy_list_name,
                "last_seen_version": self.config.last_seen_version,
                "gpx_merge": {"output_path": self.config.gpx_merge.output_path,
                              "mode": self.config.gpx_merge.mode,
                              "skip_without_final": self.config.gpx_merge.skip_without_final,
                              "filters": self.config.gpx_merge.filters.to_dict()},
                "gui": asdict(self.config.gui),
                "geodeep_notes": asdict(self.config.geodeep_notes),
                "answer_templates": [asdict(t) for t in self.config.answer_templates],
                "selected_answer_template": self.config.selected_answer_template,
                "send_answers": self.config.answer_mode != "off",
                "answer_mode": self.config.answer_mode,
                "default_answer_source": self.config.default_answer_source,
                "ai": asdict(self.config.ai),
                "ai_features": self.config.ai_features,
                "ai_profiles": [asdict(p) for p in self.config.ai_profiles],
                "active_ai_profile": self.config.active_ai_profile,
                "updates": asdict(self.config.updates)
            }
            # Atomic write: a crash mid-write must never leave a truncated config.json
            tmp_file = self.config_file + ".tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(raw_dict, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            if os.name == "posix":
                os.chmod(tmp_file, 0o600)  # contains passwords / API key
            os.replace(tmp_file, self.config_file)
            return True
        except Exception as e:
            print(f"Error saving config.json: {e}")
            return False

    def _backup_unreadable_config(self) -> Optional[str]:
        """Keep a copy of a config.json that failed to load so the next save cannot destroy it."""
        try:
            backup = f"{self.config_file}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
            shutil.copy2(self.config_file, backup)
            return backup
        except Exception:
            return None

    def get_default_account(self) -> Optional[AccountConfig]:
        """Return the default account, or the first account with a password, or first account, or None."""
        if not self.config.accounts:
            return None
        for acc in self.config.accounts:
            if acc.is_default:
                return acc
        for acc in self.config.accounts:
            if acc.password:
                return acc
        return self.config.accounts[0]

    def get_account_by_id(self, acc_id: str) -> Optional[AccountConfig]:
        for acc in self.config.accounts:
            if acc.id == acc_id:
                return acc
        return None

    def get_account_by_username(self, username: str) -> Optional[AccountConfig]:
        for acc in self.config.accounts:
            if acc.username.lower() == username.lower():
                return acc
        return None

    def renumber_accounts(self):
        """Renumber all accounts sequentially from 1 to N and save."""
        for idx, acc in enumerate(self.config.accounts, 1):
            acc.id = str(idx)
        self.save()

    def add_or_update_account(self, username: str, password: str = "", is_default: bool = False, acc_id: Optional[str] = None) -> AccountConfig:
        if not acc_id:
            # Generate next numeric ID
            acc_id = str(len(self.config.accounts) + 1)

        if is_default:
            for a in self.config.accounts:
                a.is_default = False

        # Check if updating existing
        for idx, a in enumerate(self.config.accounts):
            if a.id == acc_id or a.username.lower() == username.lower():
                self.config.accounts[idx] = AccountConfig(id=a.id, username=username, password=password, is_default=is_default)
                self.renumber_accounts()
                return self.config.accounts[idx]

        new_acc = AccountConfig(id=acc_id, username=username, password=password, is_default=is_default)
        self.config.accounts.append(new_acc)
        self.renumber_accounts()
        return new_acc

    def remove_account(self, acc_id: str) -> bool:
        initial_len = len(self.config.accounts)
        self.config.accounts = [a for a in self.config.accounts if a.id != acc_id]
        if len(self.config.accounts) < initial_len:
            if self.config.accounts and not any(a.is_default for a in self.config.accounts):
                self.config.accounts[0].is_default = True
            self.renumber_accounts()
            return True
        return False

    def _dict_to_config(self, data: Dict[str, Any]) -> AppConfig:
        # Accounts
        accounts = []
        raw_accounts = data.get("accounts", [])
        for item in raw_accounts:
            accounts.append(AccountConfig(
                id=str(item.get("id", "")),
                username=item.get("username", ""),
                password=item.get("password", ""),
                is_default=bool(item.get("is_default", False))
            ))

        # Safety
        raw_safety = data.get("safety", {})
        safety = SafetyConfig(
            min_delay_seconds=float(raw_safety.get("min_delay_seconds", 0.7)),
            max_delay_seconds=float(raw_safety.get("max_delay_seconds", 1.2)),
            breather_interval=int(raw_safety.get("breather_interval", 50)),
            breather_duration_seconds=float(raw_safety.get("breather_duration_seconds", 4.0)),
            auto_relogin=bool(raw_safety.get("auto_relogin", True))
        )

        # Filters
        filters = FilterConfig.from_dict(data.get("filters", {}))
        # the coordinate upload has its own filter; a config.json from before that starts with a copy of the shared one
        coords_filters = (FilterConfig.from_dict(data["coords_filters"]) if isinstance(data.get("coords_filters"), dict)
                          else FilterConfig(excluded_types=list(filters.excluded_types)))

        # GUI
        raw_gui = data.get("gui", {})
        gui = GuiConfig(
            theme=str(raw_gui.get("theme", "dark")),
            color_theme=str(raw_gui.get("color_theme", "blue")),
            language=str(raw_gui.get("language", "")),
            ui_scale=clamp_ui_scale(raw_gui.get("ui_scale", 1.0)),
            console_collapsed=bool(raw_gui.get("console_collapsed", False)),
            console_auto_hide_in_settings=bool(raw_gui.get("console_auto_hide_in_settings", False)),
        )
        raw_merge = data.get("gpx_merge", {}) if isinstance(data.get("gpx_merge"), dict) else {}
        gpx_merge = GpxMergeConfig(output_path=str(raw_merge.get("output_path", "")),
                                   mode="waypoint" if raw_merge.get("mode") == "waypoint" else "corrected",
                                   skip_without_final=bool(raw_merge.get("skip_without_final", True)),
                                   filters=FilterConfig.from_dict(raw_merge.get("filters", {})))

        # Geodeep Notes
        raw_geodeep = data.get("geodeep_notes", {})
        geodeep_notes = GeodeepNotesConfig(
            include_date=bool(raw_geodeep.get("include_date", False)),
            include_drive_in=bool(raw_geodeep.get("include_drive_in", False)),
            include_verified=bool(raw_geodeep.get("include_verified", False)),
            include_notes=bool(raw_geodeep.get("include_notes", False))
        )

        # Answer Templates
        raw_ans = data.get("answer_templates", [])
        ans_templates = []
        if isinstance(raw_ans, list):
            for it in raw_ans:
                if isinstance(it, dict) and "name" in it and "text" in it:
                    ans_templates.append(AnswerTemplate(
                        name=str(it["name"]),
                        text=str(it["text"]),
                        ai_prompt=str(it.get("ai_prompt", "")),
                        intro=str(it["intro"]) if "intro" in it else DEFAULT_ANSWER_INTRO   # older configs get the default
                    ))
                elif isinstance(it, str):
                    ans_templates.append(AnswerTemplate(name="Default", text=it))
        if not ans_templates:
            ans_templates = AppConfig().answer_templates

        # AI Assistant Config
        raw_ai = data.get("ai", {})
        raw_prompts = raw_ai.get("system_prompts", [])
        prompts = []
        if isinstance(raw_prompts, list) and raw_prompts:
            for it in raw_prompts:
                if isinstance(it, dict) and "name" in it and "prompt" in it:
                    prompts.append(SystemPromptConfig(name=str(it["name"]), prompt=str(it["prompt"])))
        for sp in prompts:                                   # untouched built-in prompts get the newest wording
            for dflt in get_default_system_prompts():
                if sp.name == dflt.name and sp.prompt == dflt.prompt.rsplit("\n", 1)[0]:
                    sp.prompt = dflt.prompt
        if not prompts:
            legacy_sp = str(raw_ai.get("system_prompt", "")).strip()
            prompts = get_default_system_prompts()
            if legacy_sp:
                prompts[0].prompt = legacy_sp

        ai_cfg = AiConfig(
            enabled=bool(raw_ai.get("enabled", False)),
            provider=str(raw_ai.get("provider", "openai")),
            api_key=str(raw_ai.get("api_key", "")),
            model=str(raw_ai.get("model", "gpt-4o-mini")),
            base_url=str(raw_ai.get("base_url", "")),
            thinking_budget=int(raw_ai.get("thinking_budget", 1024)),
            system_prompts=prompts,
            system_prompt=prompts[0].prompt if prompts else ""
        )

        # Saved AI assistants (older configs only have the single "ai" block -> it becomes the first assistant)
        profiles: List[AiProfile] = []
        for it in (data.get("ai_profiles") or []):
            if isinstance(it, dict) and str(it.get("name", "")).strip():
                try:
                    budget = int(it.get("thinking_budget", 1024))
                except (TypeError, ValueError):
                    budget = 1024
                if any(p.name == str(it["name"]) for p in profiles):
                    continue
                profiles.append(AiProfile(
                    name=str(it["name"]), provider=str(it.get("provider", "openai")),
                    api_key=str(it.get("api_key", "")), model=str(it.get("model", "")),
                    base_url=str(it.get("base_url", "")), thinking_budget=budget))
        legacy_ai = None
        if not profiles:                         # first start with assistants: keep what was configured before
            legacy_ai = AiProfile(name="Assistant 1", provider=ai_cfg.provider, api_key=ai_cfg.api_key,
                                  model=ai_cfg.model, base_url=ai_cfg.base_url, thinking_budget=ai_cfg.thinking_budget)
            profiles = [legacy_ai]
        active_name = str(data.get("active_ai_profile", ""))
        if not any(p.name == active_name for p in profiles):
            active_name = profiles[0].name

        # Updates
        raw_updates = data.get("updates", {})
        auto_chk = bool(raw_updates.get("auto_check", data.get("auto_update", True)))
        updates_cfg = UpdatesConfig(auto_check=auto_chk, auto_install=bool(raw_updates.get("auto_install", False)),
                                    last_auto_target=str(raw_updates.get("last_auto_target", "") or ""))

        cfg = AppConfig(
            accounts=accounts,
            folder_path=str(data.get("folder_path", "")),
            last_browse_dir=str(data.get("last_browse_dir", data.get("folder_path", ""))),
            log_templates=list(data.get("log_templates", [])),
            safety=safety,
            filters=filters,
            coords_filters=coords_filters,
            coords_skip_archived=bool(data.get("coords_skip_archived", False)),
            show_archived_option=bool(data.get("show_archived_option", False)),
            ignore_empty_source=bool(data.get("ignore_empty_source", False)),
            ignore_copy_enabled=bool(data.get("ignore_copy_enabled", False)),
            ignore_copy_list_name=str(data.get("ignore_copy_list_name", "")),
            last_seen_version=str(data.get("last_seen_version", "")),
            gpx_merge=gpx_merge,
            gui=gui,
            geodeep_notes=geodeep_notes,
            answer_templates=ans_templates,
            selected_answer_template=str(data.get("selected_answer_template", "Default")),
            send_answers=bool(data.get("send_answers", False)),
            answer_mode=(data.get("answer_mode") if data.get("answer_mode") in ("off", "log", "only")
                         else ("log" if data.get("send_answers") else "off")),
            default_answer_source=str(data.get("default_answer_source", "note")),
            ai=ai_cfg,
            ai_features=bool(data.get("ai_features", True)),
            ai_profiles=profiles,
            active_ai_profile=active_name,
            updates=updates_cfg
        )
        cfg.activate_ai_profile(active_name)     # the working copy (cfg.ai) always mirrors the active assistant
        return cfg

    def _migrate_legacy_config(self, legacy_path: str) -> None:
        """Migrate legacy InputData.json format to new AppConfig format."""
        try:
            with open(legacy_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            accounts = []
            for key, value in data.items():
                if key.startswith("Username_"):
                    idx = key.split("_")[1]
                    pwd_key = f"Password_{idx}"
                    if pwd_key in data:
                        accounts.append(AccountConfig(
                            id=idx,
                            username=value,
                            password=data[pwd_key],
                            is_default=(idx == "1")
                        ))

            if not accounts and "Username" in data and "Password" in data:
                accounts.append(AccountConfig(id="1", username=data["Username"], password=data["Password"], is_default=True))

            templates = []
            for key, value in data.items():
                if key.startswith("LogTemplate_"):
                    templates.append(value)

            self.config = AppConfig(
                accounts=accounts,
                folder_path=data.get("FolderPath", ""),
                log_templates=templates or AppConfig().log_templates
            )
            self.save()
            print(f"Migrated legacy configuration from {legacy_path} -> {self.config_file}")
        except Exception as e:
            print(f"Failed to migrate legacy config: {e}")
