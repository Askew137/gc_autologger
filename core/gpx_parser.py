"""
Module for parsing GPX and LOC waypoint files.
Extracts GC codes, cache titles, and geographic coordinates (lat, lon).
Supports standard GPX 1.0/1.1, c:geo, GSAK, GeoGet, Locus, and Mapy.cz exports.
"""

import os
import re
import html
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple


@dataclass
class WaypointItem:
    gccode: str
    lat: float
    lon: float
    name: str = ""
    cache_type: str = ""
    is_modified_hint: bool = False
    source_file: str = ""
    note: str = ""
    archived: bool = False        # the file says the cache is archived (GSAK / Groundspeak: archived="True")
    extra_finals: List[Tuple[float, float, str]] = field(default_factory=list)   # further finals: (lat, lon, comment)
    original: Optional[Tuple[float, float]] = None   # default coordinates, when the file knows them and they are not lat/lon
    no_final: bool = False        # lat/lon are just the default coordinates, not worth uploading (see _mark_without_final)

    def __repr__(self) -> str:
        note_info = f", note='{self.note[:20]}...'" if self.note else ""
        return f"<Waypoint {self.gccode} [{self.lat:.5f}, {self.lon:.5f}]{note_info} - {self.name}>"


def clean_note_text(text: Optional[str]) -> str:
    """Clean and unescape personal note text extracted from various GPX formats."""
    if not text:
        return ""
    # Replace HTML break and paragraph tags with newlines
    cleaned = re.sub(r'(?i)<br\s*/?>', '\n', text)
    cleaned = re.sub(r'(?i)</p>', '\n', cleaned)
    # Strip remaining HTML tags
    cleaned = re.sub(r'<[^>]+>', '', cleaned)
    cleaned = html.unescape(cleaned)
    # Some exporters (geodeep.club inside CDATA) escape the text twice: "=&amp;gt;" arrives as "=&gt;" after XML parsing
    # and as "=>" only after a second unescape; the same note in the GSAK flavour is already "=>".
    if re.search(r"&(?:gt|lt|amp|quot|apos|#\d+|#x[0-9a-fA-F]+);", cleaned):
        cleaned = html.unescape(cleaned)
    return cleaned.strip()


# "N 50° 58.157 E 013° 34.696", "N50° 58,242 und E014° 04,757", "N50 51.848  E014 09.988", "50° 41,818 013° 43,994"
_COORDS_IN_TEXT = re.compile(r"(?<![\d.,])([NS]?)\s*(\d{1,2})\s*[°\s]\s*(\d{1,2})[.,](\d{2,3})(?!\d)[^\dEWO]{0,8}(?:und\s*)?([EWO]?)\s*"
                             r"(\d{1,3})\s*[°\s]\s*(\d{1,2})[.,](\d{2,3})(?!\d)", re.IGNORECASE)
SAME_PLACE = 1.2e-5     # degrees (about 1 m): below the last digit of "50° 58.157", above the rounding of the exports


def coords_in_text(text: Optional[str]) -> List[Tuple[float, float]]:
    """Coordinates written in a note as degrees and decimal minutes."""
    found = []
    for m in _COORDS_IN_TEXT.finditer(text or ""):
        ns, lat_d, lat_m, lat_f, ew, lon_d, lon_m, lon_f = m.groups()
        lat, lon = int(lat_d) + float(f"{lat_m}.{lat_f}") / 60, int(lon_d) + float(f"{lon_m}.{lon_f}") / 60
        if int(lat_m) < 60 and int(lon_m) < 60 and lat <= 90 and lon <= 180:
            found.append((-lat if ns.upper() == "S" else lat, -lon if ew.upper() == "W" else lon))
    return found


def same_place(a: Optional[Tuple[float, float]], b: Optional[Tuple[float, float]]) -> bool:
    return a is not None and b is not None and abs(a[0] - b[0]) < SAME_PLACE and abs(a[1] - b[1]) < SAME_PLACE


def filter_geodeep_note(note: str, config: Any = None) -> str:
    """
    Filter and format Geodeep notes based on user preferences.
    If config is None or has no enabled options, returns the note unchanged.
    If the note contains Geodeep headers (Vloženo, Drive in, Ověřeno, Poznámky),
    only the selected components are retained with cleaned up typography
    (removing unwanted space before colons: 'Drive in :' -> 'Drive in:', 'Poznámky :' -> 'Poznámky:').
    """
    if not note or not config:
        return note

    has_any = getattr(config, "has_any_enabled", False)
    if not has_any:
        # None checked -> copy as-is without touching
        return note

    lines = note.splitlines()
    vlozeno = None
    drive_in = None
    overeno = None
    poznamky_lines = []
    in_poznamky = False
    is_geodeep = False

    for line in lines:
        if not in_poznamky:
            m_vlozeno = re.match(r"^\s*Vloženo\s*:\s*(.*)$", line, re.IGNORECASE)
            if m_vlozeno:
                vlozeno = m_vlozeno.group(1).strip()
                is_geodeep = True
                continue

            m_drive = re.match(r"^\s*Drive\s*in\s*:\s*(.*)$", line, re.IGNORECASE)
            if m_drive:
                drive_in = m_drive.group(1).strip()
                is_geodeep = True
                continue

            m_overeno = re.match(r"^\s*Ověřeno\s*:\s*(.*)$", line, re.IGNORECASE)
            if m_overeno:
                overeno = m_overeno.group(1).strip()
                is_geodeep = True
                continue

            m_poznamky = re.match(r"^\s*Poznámky\s*:\s*(.*)$", line, re.IGNORECASE)
            if m_poznamky:
                first_line = m_poznamky.group(1).strip()
                if first_line:
                    poznamky_lines.append(first_line)
                in_poznamky = True
                is_geodeep = True
                continue
        else:
            poznamky_lines.append(line)

    if not is_geodeep:
        # Not a Geodeep note -> do not touch
        return note

    # Build output from selected parts
    parts = []
    if getattr(config, "include_date", False) and vlozeno is not None:
        parts.append(f"Vloženo: {vlozeno}")

    if getattr(config, "include_drive_in", False) and drive_in is not None:
        parts.append(f"Drive in: {drive_in}")

    if getattr(config, "include_verified", False) and overeno is not None:
        parts.append(f"Ověřeno: {overeno}")

    if getattr(config, "include_notes", False):
        body = "\n".join(poznamky_lines).strip()
        if body:
            parts.append(f"Poznámky:\n{body}")
        elif in_poznamky:
            parts.append("Poznámky:")

    return "\n".join(parts)


def _strip_namespaces(root: ET.Element) -> None:
    """Strip XML namespaces from element tags for reliable tag matching."""
    for elem in root.iter():
        if '}' in elem.tag:
            elem.tag = elem.tag.split('}', 1)[1]


def parse_gpx_file(file_path: str) -> List[WaypointItem]:
    """
    Parse caches and coordinates from a GPX file.
    Recognizes primary cache waypoints (<wpt> with GC...) and child final waypoints (FN..., FZ...).
    Supports exports from GSAK, Geoget, Garmin, UNI, FULL, and Cachly.
    """
    waypoints_map: Dict[str, WaypointItem] = {}
    child_finals: Dict[str, List[WaypointItem]] = {}
    gc_metadata: Dict[str, Dict[str, str]] = {}
    originals: Dict[str, Tuple[float, float]] = {}      # original coordinates stated by the file (GSAK field / c:geo waypoint)

    try:
        tree = ET.parse(file_path)
        root = tree.getroot()
        _strip_namespaces(root)
    except Exception:
        # Fallback to regex if XML is malformed
        return _parse_gpx_fallback_regex(file_path)

    base_filename = os.path.basename(file_path)
    # c:geo, GSAK and our own files have a field for the note; their short description is the one of the cache owner
    has_note_field = root.find(".//GcNote") is not None

    for wpt in root.findall("wpt"):
        lat_str = wpt.attrib.get("lat", "").strip()
        lon_str = wpt.attrib.get("lon", "").strip()
        lat: Optional[float] = None
        lon: Optional[float] = None
        if lat_str and lon_str:
            try:
                lat = float(lat_str)
                lon = float(lon_str)
            except ValueError:
                pass

        name_elem = wpt.find("name")
        desc_elem = wpt.find("desc")
        type_elem = wpt.find("type")
        sym_elem = wpt.find("sym")

        name = name_elem.text.strip() if name_elem is not None and name_elem.text else ""
        desc = desc_elem.text.strip() if desc_elem is not None and desc_elem.text else ""
        wpt_type = type_elem.text.strip() if type_elem is not None and type_elem.text else ""
        sym = sym_elem.text.strip() if sym_elem is not None and sym_elem.text else ""

        # Extract best cache title: Groundspeak cache name -> urlname -> desc -> name
        cache_name = ""
        c_elem = wpt.find(".//cache")
        is_archived = c_elem is not None and str(c_elem.attrib.get("archived", "")).strip().lower() == "true"
        if c_elem is not None:
            c_name_elem = c_elem.find("name")
            if c_name_elem is not None and c_name_elem.text:
                cache_name = c_name_elem.text.strip()
            if not wpt_type:
                c_type_elem = c_elem.find("type")
                if c_type_elem is not None and c_type_elem.text:
                    wpt_type = c_type_elem.text.strip()
        if not cache_name:
            urlname_elem = wpt.find("urlname")
            if urlname_elem is not None and urlname_elem.text:
                cache_name = urlname_elem.text.strip()
        if not cache_name:
            cache_name = desc or name

        # Check if GPX contains a GSAK corrected coordinate hint or Cachly final indication
        has_modified_hint = False
        lat_before = wpt.find(".//LatBeforeCorrect")
        if lat_before is not None:
            has_modified_hint = True
        elif desc.strip().upper().startswith("FINAL"):
            has_modified_hint = True

        upper_name = name.upper()

        # 1. Main cache with GC code prefix (GC...)
        if upper_name.startswith("GC"):
            match = re.match(r"^(GC[A-Z0-9]+)", upper_name)
            if match:
                code = match.group(1)

                # Extract note from multi-format GPX sources
                # Priority: <gsak:GcNote> -> GSAK log id="-2" -> short_description (if no long_description)
                pri_note = ""
                gc_note = clean_note_text(wpt.findtext(".//GcNote", ""))
                if gc_note:
                    pri_note = gc_note
                else:
                    for log in wpt.findall(".//log"):
                        finder = log.findtext("finder", "")
                        if log.attrib.get("id") == "-2" or (finder and finder.upper() == "GSAK"):
                            gsak_log_note = clean_note_text(log.findtext("text", ""))
                            if gsak_log_note:
                                pri_note = gsak_log_note
                                break
                if not pri_note and not has_note_field:
                    short_desc = clean_note_text(wpt.findtext(".//short_description", ""))
                    long_desc = (wpt.findtext(".//long_description", "") or "").strip()      # may be just a picture
                    if short_desc and not long_desc:
                        pri_note = short_desc

                try:
                    originals[code] = (float(wpt.findtext(".//LatBeforeCorrect", "")), float(wpt.findtext(".//LonBeforeCorrect", "")))
                except ValueError:
                    pass
                gc_metadata[code] = {"name": cache_name, "cache_type": wpt_type, "note": pri_note, "archived": is_archived}
                if lat is not None and lon is not None:
                    waypoints_map[code] = WaypointItem(
                        gccode=code,
                        lat=lat,
                        lon=lon,
                        name=cache_name,
                        cache_type=wpt_type,
                        is_modified_hint=has_modified_hint,
                        source_file=base_filename,
                        note=pri_note,
                        archived=is_archived
                    )

        # 2. Child waypoint of type Final (FN..., FZ..., FH..., FJ..., or Final Location)
        else:
            parent = wpt.findtext(".//Parent", "").strip().upper()       # GSAK and c:geo name the cache here
            if "ORIGINAL COORDINATES" in f"{wpt_type} {sym}".upper():
                # c:geo: the cache itself is at the corrected coordinates, this waypoint keeps the original ones
                if lat is not None and lon is not None:
                    originals.setdefault(parent or "GC" + upper_name[2:], (lat, lon))
                continue
            is_final_child = (
                upper_name.startswith("FN")
                or upper_name.startswith("FZ")
                or "FINAL" in wpt_type.upper()
                or "FINAL" in sym.upper()
                or desc.strip().upper().startswith("FINAL")
            )
            # Ignore dummy 0.0, 0.0 coordinates that Groundspeak includes for hidden finals
            if is_final_child and lat is not None and lon is not None and (abs(lat) > 1e-6 or abs(lon) > 1e-6):
                derived_gc = parent if re.match(r"^GC[A-Z0-9]+$", parent) else None

                # Method A: Check URL for GC code
                url_elem = wpt.find("url")
                if not derived_gc and url_elem is not None and url_elem.text:
                    m_url = re.search(r"(GC[A-Z0-9]+)", url_elem.text.upper())
                    if m_url:
                        derived_gc = m_url.group(1)

                # Method B: Check cmt or desc for GC code
                if not derived_gc:
                    cmt_elem = wpt.find("cmt")
                    if cmt_elem is not None and cmt_elem.text:
                        m_cmt = re.search(r"(GC[A-Z0-9]+)", cmt_elem.text.upper())
                        if m_cmt:
                            derived_gc = m_cmt.group(1)

                # Method C: Groundspeak / GeoGet / GSAK 2-letter prefix convention
                # Replace 2-char waypoint prefix with 'GC' (e.g. FN12345 -> GC12345, FH6G483 -> GC6G483)
                if not derived_gc and len(upper_name) >= 3:
                    cand = "GC" + upper_name[2:]
                    if re.match(r"^GC[A-Z0-9]{1,7}$", cand):
                        derived_gc = cand

                if derived_gc:
                    meta = gc_metadata.get(derived_gc, {})
                    title = meta.get("name") or cache_name
                    ctype = meta.get("cache_type") or "Final Location"

                    # Extract note from child waypoint cmt or desc
                    cmt_elem = wpt.find("cmt")
                    child_note = clean_note_text(cmt_elem.text) if cmt_elem is not None and cmt_elem.text else ""
                    if not child_note:
                        child_note = clean_note_text(desc_elem.text) if desc_elem is not None and desc_elem.text else ""
                        if child_note.upper() in ("FINAL LOCATION", "FINAL", "FINÁLKA"):
                            child_note = ""

                    child_finals.setdefault(derived_gc, []).append(WaypointItem(
                        gccode=derived_gc,
                        lat=lat,
                        lon=lon,
                        name=title,
                        cache_type=ctype,
                        is_modified_hint=True,
                        source_file=base_filename,
                        note=child_note,
                        archived=bool(meta.get("archived"))
                    ))

    # The cache itself was moved to its corrected coordinates: they are the final, whatever other "Final" waypoints it has
    # (c:geo makes such waypoints out of every coordinate in the personal note, so they are often earlier tries).
    for gc_code, orig in originals.items():
        item = waypoints_map.get(gc_code)
        if item is None or same_place((item.lat, item.lon), orig):
            continue
        item.is_modified_hint = True
        item.original = orig
        known = [(item.lat, item.lon), orig] + coords_in_text(item.note)
        for f in child_finals.pop(gc_code, []):
            if not any(same_place((f.lat, f.lon), k) for k in known):
                item.extra_finals.append((f.lat, f.lon, f.note))
                known.append((f.lat, f.lon))

    # If a final child waypoint exists, prefer its coordinates and flag as modified
    for gc_code, finals in child_finals.items():
        # several finals: the one with a comment is the main one (else the last in the file); the others are kept
        # in extra_finals so that they are not lost (they go into the personal note)
        final_item = _pick_main_final(finals)
        # a second final at the same place (a duplicate entry) is no information
        final_item.extra_finals = [(f.lat, f.lon, f.note) for f in finals if f is not final_item
                                   and (abs(f.lat - final_item.lat) > 1e-5 or abs(f.lon - final_item.lon) > 1e-5)]
        if gc_code in waypoints_map:
            here = (waypoints_map[gc_code].lat, waypoints_map[gc_code].lon)
            if not same_place(here, (final_item.lat, final_item.lon)):
                waypoints_map[gc_code].original = here
            waypoints_map[gc_code].lat = final_item.lat
            waypoints_map[gc_code].lon = final_item.lon
            waypoints_map[gc_code].is_modified_hint = True
            waypoints_map[gc_code].extra_finals = final_item.extra_finals
            if not waypoints_map[gc_code].name or waypoints_map[gc_code].name == gc_code:
                waypoints_map[gc_code].name = final_item.name
            # Propagate child note if primary note is empty
            if not waypoints_map[gc_code].note and final_item.note:
                waypoints_map[gc_code].note = final_item.note
        else:
            waypoints_map[gc_code] = final_item

    _mark_without_final(file_path, root, waypoints_map)

    # Filter out items that have no valid coordinates
    return [
        item for item in waypoints_map.values()
        if item.lat is not None and item.lon is not None and not (item.lat == 0.0 and item.lon == 0.0)
    ]


def _mark_without_final(file_path: str, root: ET.Element, items: Dict[str, WaypointItem]) -> None:
    """Which caches have no final in the file. Formats that store the default coordinates (c:geo, GSAK, Full, Pocket Query)
    have one only when it differs from them. A file with a single position per cache (Garmin, GeoGet, UNI, Cachly, plain
    waypoints) does not tell, so there everything counts as a final. The merge marks the caches it took from such a file."""
    from core.gpx_merge import FINAL_MARK, detect_format
    if detect_format(file_path) not in ("cgeo", "gsak", "full") or root.find("wpt/cache") is None:
        return
    marked = {(w.findtext("name") or "").strip().upper() for w in root.findall("wpt") if w.find(FINAL_MARK) is not None}
    for code, item in items.items():
        item.no_final = item.original is None and code not in marked


_FINAL_BAD = re.compile(r"(final\s*(old|bad)|\b(old|bad|wrong|fake|failed|neproš\w*|špatn\w*|nefunguj\w*|nesedí|falsch)\b)", re.IGNORECASE)
_FINAL_CHECKED = re.compile(r"\{\s*Kontrola\s+\d", re.IGNORECASE)


def _pick_main_final(finals: List["WaypointItem"]) -> "WaypointItem":
    """The final to upload when a cache has several. People keep their earlier tries as extra finals ("FinalOld",
    "neprošla kontrola"), so: a final whose comment carries a passed check "{Kontrola dd.mm.yyyy}" is best, one that
    its comment calls old / bad / failed is worst; among equals the last in the file (the newest) wins."""
    def score(f: "WaypointItem") -> int:
        note = f.note or ""
        return (10 if _FINAL_CHECKED.search(note) else 0) - (10 if _FINAL_BAD.search(note.split("\n", 1)[0]) else 0)
    best = max(score(f) for f in finals)
    return [f for f in finals if score(f) == best][-1]


def format_coords_dm(lat: float, lon: float) -> str:
    """Coordinates the way geocachers write them: N 50° 40.919 E 014° 01.501."""
    def part(value: float, pos: str, neg: str, deg_width: int) -> str:
        hemi = pos if value >= 0 else neg
        value = abs(value)
        deg = int(value)
        minutes = round((value - deg) * 60, 3)
        if minutes >= 60:
            deg, minutes = deg + 1, 0.0
        return f"{hemi} {deg:0{deg_width}d}° {minutes:06.3f}"
    return f"{part(lat, 'N', 'S', 2)} {part(lon, 'E', 'W', 3)}"


def extra_finals_text(item: "WaypointItem") -> str:
    """One line per further final of a cache ("Final 2: N 50° 40.919 E 014° 01.501 (comment)"); '' when there is none."""
    lines = []
    for n, (lat, lon, comment) in enumerate(item.extra_finals, 2):
        comment = " ".join(comment.split())
        lines.append(f"Final {n}: {format_coords_dm(lat, lon)}" + (f" ({comment})" if comment else ""))
    return "\n".join(lines)


def omit_archived(items: List[WaypointItem]) -> Tuple[List[WaypointItem], int]:
    """The items without the caches the file marks as archived, and how many were left out."""
    kept = [it for it in items if not it.archived]
    return kept, len(items) - len(kept)


def _valid_coord(lat: float, lon: float) -> bool:
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0  # also rejects NaN


def _parse_gpx_fallback_regex(file_path: str) -> List[WaypointItem]:
    """
    Fallback parser for malformed XML files (e.g. unescaped '&').
    Works strictly per <wpt>...</wpt> block, so coordinates of one waypoint can never be
    paired with the name of another one. Child waypoints (FN..., names not starting with GC)
    are not matched here at all.
    """
    items = []
    base_filename = os.path.basename(file_path)
    try:
        with open(file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()

        for attrs, body in re.findall(r'<wpt\b([^>]*)>(.*?)</wpt\s*>', content, re.DOTALL | re.IGNORECASE):
            lat_m = re.search(r'\blat\s*=\s*["\']([^"\']+)["\']', attrs, re.IGNORECASE)
            lon_m = re.search(r'\blon\s*=\s*["\']([^"\']+)["\']', attrs, re.IGNORECASE)
            name_m = re.search(r'<name>\s*(GC[A-Z0-9]+)\s*</name>', body, re.IGNORECASE)
            if not (lat_m and lon_m and name_m):
                continue
            try:
                lat, lon = float(lat_m.group(1)), float(lon_m.group(1))
            except ValueError:
                continue
            if not _valid_coord(lat, lon):
                continue
            code = name_m.group(1).upper()
            items.append(WaypointItem(
                gccode=code, lat=lat, lon=lon, name=code, source_file=base_filename,
                archived=bool(re.search(r'\barchived\s*=\s*["\']true["\']', body, re.IGNORECASE))
            ))
    except Exception:
        pass
    return items


def parse_loc_file(file_path: str) -> List[WaypointItem]:
    """Parse caches and coordinates from legacy .loc XML format (per <waypoint> block)."""
    items = []
    base_filename = os.path.basename(file_path)
    try:
        with open(file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()

        for body in re.findall(r'<waypoint>(.*?)</waypoint>', content, re.DOTALL | re.IGNORECASE):
            name_m = re.search(r'<name\s+id=["\'](GC[A-Z0-9]+)["\']', body, re.IGNORECASE)
            coord_m = re.search(r'<coord\s+lat=["\']([^"\']+)["\']\s+lon=["\']([^"\']+)["\']', body, re.IGNORECASE)
            if not (name_m and coord_m):
                continue
            try:
                lat, lon = float(coord_m.group(1)), float(coord_m.group(2))
            except ValueError:
                continue
            if not _valid_coord(lat, lon):
                continue
            code = name_m.group(1).upper()
            items.append(WaypointItem(
                gccode=code, lat=lat, lon=lon, name=code, source_file=base_filename
            ))
    except Exception:
        pass
    return items


def parse_file(file_path: str) -> List[WaypointItem]:
    """Parse a single waypoint file (.gpx or .loc)."""
    if not os.path.isfile(file_path):
        return []
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".gpx":
        return parse_gpx_file(file_path)
    elif ext == ".loc":
        return parse_loc_file(file_path)
    return []


def parse_folder(folder_path: str) -> List[WaypointItem]:
    """Recursively search a folder and parse all .gpx and .loc files."""
    all_items: Dict[str, WaypointItem] = {}
    if not os.path.isdir(folder_path):
        return []

    for root, _, files in os.walk(folder_path):
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in [".gpx", ".loc"]:
                full_path = os.path.join(root, file)
                for item in parse_file(full_path):
                    if item.gccode not in all_items or item.is_modified_hint:
                        all_items[item.gccode] = item

    return list(all_items.values())


def extract_gc_codes_from_string(text: str) -> List[str]:
    """Extract unique GC codes from arbitrary text (comma, space, or newline separated)."""
    found = re.findall(r"\bGC[A-Z0-9]+\b", text.upper())
    return list(dict.fromkeys(found))


# --- Code lists with dates -------------------------------------------------------------------------------------
# "[13-12-2026]" on its own line starts a section; the GC codes below it (until the next header) get that log date:
#
#     [13-12-2026]
#     GC1ABC GC2DEF
#
#     [14-12-2026]
#     GC3GHI
_DATE_HEADER = re.compile(r"\[\s*(\d{1,4})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{1,4})\s*\]")


def _header_to_iso(match: "re.Match") -> Optional[str]:
    a, b, c = int(match.group(1)), int(match.group(2)), int(match.group(3))
    y, m, d = (a, b, c) if a > 1000 else (c, b, a)          # YYYY-MM-DD or DD-MM-YYYY
    try:
        return datetime(y, m, d).strftime("%Y-%m-%d")
    except ValueError:
        return None


def has_date_headers(text: str) -> bool:
    """True when the text contains at least one valid [DD-MM-YYYY] header."""
    return any(_header_to_iso(m) for m in _DATE_HEADER.finditer(text or ""))


def parse_dated_codes(text: str) -> Tuple[List[str], Dict[str, str]]:
    """
    Split a code list into (unique GC codes in order, {code: 'YYYY-MM-DD'}).
    Codes outside any date section (before the first header) have no entry in the mapping.
    A code listed under several dates keeps the first one.
    """
    codes: List[str] = []
    dates: Dict[str, str] = {}
    current: Optional[str] = None
    pos = 0
    pieces: List[Tuple[Optional[str], str]] = []
    for m in _DATE_HEADER.finditer(text or ""):
        iso = _header_to_iso(m)
        if iso is None:
            continue
        pieces.append((current, text[pos:m.start()]))
        current, pos = iso, m.end()
    pieces.append((current, (text or "")[pos:]))
    for iso, chunk in pieces:
        for code in re.findall(r"\bGC[A-Z0-9]+\b", chunk.upper()):
            if code not in codes:
                codes.append(code)
                if iso:
                    dates[code] = iso
    return codes, dates


def format_dated_codes(groups: List[Tuple[str, List[str]]]) -> str:
    """[(iso_date, [codes])] -> "[DD-MM-YYYY]\\nGC1 GC2\\n\\n[DD-MM-YYYY]\\nGC3" (sections in the given order)."""
    blocks = []
    for iso, codes in groups:
        d = datetime.strptime(iso, "%Y-%m-%d").strftime("%d-%m-%Y")
        blocks.append(f"[{d}]\n{' '.join(codes)}")
    return "\n\n".join(blocks)
