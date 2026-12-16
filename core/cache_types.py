"""
Single source of truth for Geocaching.com cache types.

Types are grouped into the buttons shown in the GUI filter bar (one icon per group). A cache type can
be given as a numeric Geocaching.com type id (e.g. 137), a digit string ("137") or a name such as the
GPX type ("Geocache|Earthcache") or the web API `typeName`; `classify()` maps any of them to a group key.
Icons are the round Geocaching.com type icons used by the web map filter
(/play/app/ui-icons/icons/cache-types/<id>.svg, stored in assets/cache_types/).
"""

from dataclasses import dataclass
from typing import Any, Optional, Tuple


@dataclass(frozen=True)
class CacheTypeGroup:
    key: str
    label: str
    icon_ids: Tuple[int, ...]     # files assets/cache_types/<id>.svg; two ids = one icon split diagonally in halves
    type_ids: Tuple[int, ...]
    keywords: Tuple[str, ...]     # lower-case substrings of a type NAME


# Order = order of the buttons in the GUI
CACHE_TYPE_GROUPS: Tuple[CacheTypeGroup, ...] = (
    CacheTypeGroup("traditional", "Traditional", (2,), (2,), ("traditional",)),
    CacheTypeGroup("multi", "Multi-cache", (3,), (3,), ("multi",)),
    CacheTypeGroup("mystery", "Mystery / Unknown", (8,), (8,), ("mystery", "unknown", "puzzle")),
    CacheTypeGroup("letterbox", "Letterbox Hybrid", (5,), (5,), ("letterbox",)),
    CacheTypeGroup("wherigo", "Wherigo", (1858,), (1858,), ("wherigo",)),
    CacheTypeGroup("earth", "EarthCache", (137,), (137,), ("earthcache", "earth cache")),
    CacheTypeGroup("virtual", "Virtual / Locationless / Webcam", (4, 11), (4, 12, 11), ("virtual", "locationless", "webcam")),
    CacheTypeGroup(
        "events", "Events (Event, CITO, Mega, Giga, ...)", (6,),
        (6, 13, 453, 7005, 3653, 3773, 3774, 4738, 1304),
        ("event", "cito", "celebration", "block party", "gps exhibit", "gps adventure", "lost and found", "maze", "mega", "giga"),
    ),
)

GROUP_KEYS: Tuple[str, ...] = tuple(g.key for g in CACHE_TYPE_GROUPS)
GROUPS_BY_KEY = {g.key: g for g in CACHE_TYPE_GROUPS}

_ID_TO_KEY = {tid: g.key for g in CACHE_TYPE_GROUPS for tid in g.type_ids}


def classify(cache_type: Any) -> Optional[str]:
    """Return the group key for a type id / digit string / type name, or None when unknown."""
    if cache_type is None or isinstance(cache_type, bool):
        return None
    if isinstance(cache_type, int):
        return _ID_TO_KEY.get(cache_type)
    text = str(cache_type).strip()
    if not text:
        return None
    if text.isdigit():
        return _ID_TO_KEY.get(int(text))
    low = text.lower()
    for group in CACHE_TYPE_GROUPS:
        if any(k in low for k in group.keywords):
            return group.key
    return None


def classify_any(*candidates: Any) -> Optional[str]:
    """First candidate (e.g. numeric id, then name) that maps to a known group."""
    for c in candidates:
        key = classify(c)
        if key:
            return key
    return None
