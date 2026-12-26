"""
Merge any number of GPX files into ONE new GPX file.

The two outputs the app offers (MODES) are written the way c:geo itself writes and reads a GPX file (checked against its
GPXParser / GpxSerializer), and GSAK understands the same fields:

  CORRECTED  cache waypoint at F, O in gsak:LatBeforeCorrect / LonBeforeCorrect AND in an "Original Coordinates" waypoint
             (either makes c:geo treat the coordinates as corrected); no "Final" waypoint
  WAYPOINT   cache waypoint at O, ONE user-defined "Final Location" waypoint at F

Both keep the personal note in gsak:GcNote - the only field c:geo reads it from (a note in the short description or in the
comment of the final is not a personal note there) - and leave out the logs of other people, which are most of the size of
a c:geo export. Further finals at other coordinates are written into the note. A file says what the final is in several
ways, best first: the cache was moved (O is known and differs), a "Final" waypoint, a note that contains the position.

The older outputs (FORMATS, command line only) are the six "Geodeep" flavours. They differ in where they keep the original coordinates (O), the final / corrected
coordinates (F) and the personal note (N) of a cache:

  FULL    cache waypoint at O, child waypoint FZ<code> ("Final Location") at F with the note in <cmt>
  UNI     cache waypoint at F, the same FZ child (note in <cmt>); O is not stored
  GARMIN  only the cache waypoint at F, the note in groundspeak:short_description html="True"; no O
  GEOGET  cache waypoint with EMPTY lat/lon (when a final exists) + the FZ child; no O
  GSAK    cache waypoint at F, gsak:wptExtension/LatBeforeCorrect+LonBeforeCorrect = O,
          the note in a groundspeak:log id="-2" (finder GSAK, type "Write note")
  CACHLY  (the export for the Cachly app) ONE minimal waypoint per cache at F: name, type, id/available/archived and
          the note as short_description; desc "FINAL (import)", no header, no logs / attributes / extras

A cache without a final is written at its coordinates in every flavour (no child, no extension).

The merge is lossless as far as the target flavour allows: for every GC code one canonical record is built
from ALL input files (verbatim cache element with its groundspeak:/gsak:/cgeo: content, O, F, the fullest note,
all other additional waypoints verbatim) and written in the target flavour. What the target flavour cannot hold
is reported in MergeResult.warnings (and through the log callback with level "warning").
All messages are English; the GUI translates them. Only waypoints are merged (tracks / routes are ignored);
the header of the inputs (author, e-mail ...) is deliberately not copied.
"""

from __future__ import annotations

import copy
import html
import math
import os
import re
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from core.cache_types import classify_any
from core.gpx_parser import (_COORDS_IN_TEXT, _FINAL_BAD, _FINAL_CHECKED, clean_note_text, coords_in_text, format_coords_dm,
                             same_place)

MODES = ("corrected", "waypoint")
FORMATS = ("full", "uni", "garmin", "geoget", "gsak", "cachly")
FORMAT_LABELS = {"full": "FULL", "uni": "UNI", "garmin": "Garmin", "geoget": "GeoGet", "gsak": "GSAK", "cachly": "Cachly",
                 "cgeo": "c:geo", "corrected": "Corrected coordinates", "waypoint": "Final as a waypoint"}

GPX_NS = "http://www.topografix.com/GPX/1/0"          # every flavour is a GPX 1.0 file
GROUNDSPEAK_NS = "http://www.groundspeak.com/cache/1/0/1"
GSAK_NS = "http://www.gsak.net/xmlv1/6"
CGEO_NS = "http://www.cgeo.org/wptext/1/0"
FINAL_MARK = "PositionIsFinal"      # our own element: the cache is at the final, its default coordinates are not known
_MARK_TAG = "{urn:gc-autologger}" + FINAL_MARK
_SINGLE_POSITION = ("garmin", "cachly", "geoget", "uni")       # flavours without default coordinates
_XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
_SCHEMA_LOCATION = ("http://www.topografix.com/GPX/1/0 http://www.topografix.com/GPX/1/0/gpx.xsd "
                    "http://www.groundspeak.com/cache/1/0/1 http://www.groundspeak.com/cache/1/0/1/cache.xsd")

_HEAD_BYTES = 512 * 1024
_DECL_RE = re.compile(r"""xmlns(?::([A-Za-z_][\w.\-]*))?\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_ATTR_RE = re.compile(r"""([\w:.\-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_GPX_TAG_RE = re.compile(r"<gpx\b([^>]*)>", re.IGNORECASE | re.DOTALL)
_AUTHOR_RE = re.compile(r"<author>\s*(?:<!\[CDATA\[)?([^<\]]*)", re.IGNORECASE)
_FLAVOUR_RE = re.compile(r"\((FULL|UNI|GARMIN|GEOGET|GSAK|CACHLY)\)\s*$", re.IGNORECASE)
_GC_RE = re.compile(r"^(GC[A-Z0-9]+)")
_GC_IN_URL_RE = re.compile(r"(?<![A-Z0-9])(GC[A-Z0-9]{2,8})(?![A-Z0-9])")
_CODE_LIKE_RE = re.compile(r"^[A-Z0-9]{5,9}$")

LogFn = Callable[[str, str], None]
Point = Tuple[float, float]


@dataclass
class MergeResult:
    output_path: str
    fmt: str
    files: int = 0                      # files that contributed waypoints
    waypoints_written: int = 0          # cache waypoints (GC...)
    extra_waypoints: int = 0            # all other waypoints written (final children, parking, stages, ...)
    duplicates: int = 0                 # GC codes found more than once (merged into one record)
    converted_files: int = 0            # files that were not in the target flavour
    no_final: List[str] = field(default_factory=list)          # left out: no final coordinates in any file
    from_note: List[str] = field(default_factory=list)         # final taken from the text of the note (see pick_from_notes)
    no_final_in_note: List[str] = field(default_factory=list)  # those of them whose note contains some coordinates
    original_from_listing: List[str] = field(default_factory=list)   # original coordinates read from the web
    final_at_listing: List[str] = field(default_factory=list)        # compared with the web: the final is at the default coordinates
    unsure: List[str] = field(default_factory=list)                  # not known whether the position is the final or the default one
    filtered_out: int = 0               # caches left out because of their type (with their additional waypoints)
    skipped_files: List[Tuple[str, str]] = field(default_factory=list)   # (path, reason)
    warnings: List[str] = field(default_factory=list)                    # information that could not be kept
    warning_data: List[Tuple[str, Dict[str, object]]] = field(default_factory=list)   # (template, values): for translating


@dataclass
class NoteFinal:
    """A cache whose final no file states, only the text of its note has some coordinates."""
    code: str
    name: str
    point: Point                        # the coordinates to use
    distance: Optional[float]           # metres from the cache
    note: str
    doubt: str = ""                     # "" | "bad" (the note calls them wrong) | "far" | "several" (more coordinates)


PickFn = Callable[[List[NoteFinal]], Iterable[str]]
# GC codes -> default coordinates in their listings (None = could not be read); None instead of the dict = not logged in
ListingFn = Callable[[List[str]], Optional[Dict[str, Optional[Point]]]]


# ------------------------------------------------------------------ detection

@dataclass
class _Scan:
    path: str
    fmt: str = "full"
    decls: List[Tuple[str, str]] = field(default_factory=list)  # (prefix or "", uri)
    error: str = ""


def _scan(path: str) -> _Scan:
    """Read the head of the file and work out its flavour and namespace declarations."""
    scan = _Scan(path=path)
    try:
        with open(path, "rb") as f:
            raw = f.read(_HEAD_BYTES)
    except OSError as exc:
        scan.error = f"Cannot read the file ({exc.strerror or exc})"
        return scan
    text = raw.decode("utf-8", errors="ignore")
    low = text.lower()

    seen = set()
    for m in _DECL_RE.finditer(text):
        decl = (m.group(1) or "", m.group(2) if m.group(2) is not None else m.group(3))
        if decl not in seen:
            seen.add(decl)
            scan.decls.append(decl)

    creator = ""
    m = _GPX_TAG_RE.search(text)
    if m:
        for a in _ATTR_RE.finditer(m.group(1)):
            if a.group(1).lower() == "creator":
                creator = html.unescape(a.group(2) if a.group(2) is not None else a.group(3)).lower()
    author = ""
    m = _AUTHOR_RE.search(text)
    if m:
        author = html.unescape(m.group(1)).strip()

    flavour = _FLAVOUR_RE.search(author)
    has_groundspeak = "groundspeak.com/cache" in low and re.search(r"<(?:\w+:)?cache[\s>]", low) is not None
    if flavour:
        scan.fmt = flavour.group(1).lower()
    elif re.search(r"<desc>\s*(?:<!\[CDATA\[)?\s*FINAL \(import\)", text, re.IGNORECASE):
        scan.fmt = "cachly"          # the export for the Cachly app: no header, every waypoint "FINAL (import)"
    elif "c:geo" in creator or "cgeo.org" in creator or "gc autologger" in creator:
        scan.fmt = "cgeo"            # GSAK fields + its own ones; the merged files of this app look the same
    elif "gsak" in creator:
        scan.fmt = "gsak"
    elif "garmin" in creator:
        scan.fmt = "garmin"
    elif "geoget" in creator:
        scan.fmt = "geoget"
    elif "xmlns:gsak" in low or "gsak.net" in low or re.search(r"<gsak:\w", low):
        scan.fmt = "gsak"
    elif has_groundspeak:
        scan.fmt = "full"            # a genuine Pocket Query: original coordinates + child waypoints
    elif ("xmlns:gpxx" in low or "garmin.com/xmlschemas" in low
          or re.search(r"<sym>\s*geocache\s*</sym>", low)):
        scan.fmt = "garmin"          # plain Garmin style: one waypoint per cache
    else:
        scan.fmt = "full"
    return scan


def detect_format(path: str) -> str:
    """One of FORMATS or "cgeo". Never raises: an unreadable or malformed file is "full" (the generic structure)."""
    try:
        return _scan(str(path)).fmt
    except Exception:
        return "full"


# ------------------------------------------------------------------ XML helpers

def _q(ns: str, local: str) -> str:
    return f"{{{ns}}}{local}" if ns else local


def _split(tag: str) -> Tuple[str, str]:
    if tag.startswith("{"):
        ns, local = tag[1:].split("}", 1)
        return ns, local
    return "", tag


def _local(tag) -> str:
    return _split(tag)[1] if isinstance(tag, str) else ""


def _ns(tag) -> str:
    return _split(tag)[0] if isinstance(tag, str) else ""


def _is_gsak(tag) -> bool:
    return "gsak.net" in _ns(tag)


def _is_cgeo(tag) -> bool:
    return "cgeo.org" in _ns(tag)


def _is_gs(tag) -> bool:
    return "groundspeak.com/cache" in _ns(tag)


def _child(elem: Optional[ET.Element], local: str, pred=None) -> Optional[ET.Element]:
    if elem is None:
        return None
    for c in elem:
        if _local(c.tag) == local and (pred is None or pred(c.tag)):
            return c
    return None


def _ctext(elem: Optional[ET.Element], local: str) -> str:
    c = _child(elem, local)
    return (c.text or "").strip() if c is not None else ""


def _cache_elem(w: ET.Element) -> Optional[ET.Element]:
    return _child(w, "cache", _is_gs)


def _retag(elem: ET.Element, src_ns: str) -> None:
    """Move the GPX elements (and un-namespaced ones) of a copied waypoint into the GPX 1.0 namespace."""
    for e in elem.iter():
        if not isinstance(e.tag, str):
            continue
        ns, local = _split(e.tag)
        if ns != GPX_NS and ns in (src_ns, ""):
            e.tag = _q(GPX_NS, local)


def _fmt_coord(x: float) -> str:
    return f"{x:.12f}".rstrip("0").rstrip(".") or "0"


def _point(lat, lon) -> Optional[Point]:
    """A usable coordinate pair; empty, malformed, out of range and the dummy 0/0 give None."""
    try:
        la, lo = float(str(lat).strip()), float(str(lon).strip())
    except (TypeError, ValueError):
        return None
    if not (-90 <= la <= 90 and -180 <= lo <= 180) or (abs(la) < 1e-6 and abs(lo) < 1e-6):
        return None
    return la, lo


def _wpt_point(w: ET.Element) -> Optional[Point]:
    return _point(w.attrib.get("lat", ""), w.attrib.get("lon", ""))


def _close(a: Optional[Point], b: Optional[Point]) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return same_place(a, b)


def _unescape(text: str) -> str:
    """The note text with the HTML entities of Geodeep's double escaping resolved (&amp;gt; -> >)."""
    for _ in range(3):
        new = html.unescape(text)
        if new == text:
            break
        text = new
    return text.strip()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", _unescape(text or ""))


def _has_text(elem: Optional[ET.Element]) -> bool:
    return elem is not None and bool((elem.text or "").strip())


# ------------------------------------------------------------------ one input file -> contributions

@dataclass
class _Child:
    elem: ET.Element
    guesses: List[str]                  # possible parent codes, best first
    order: int = 0                      # index of the file


@dataclass
class _Contrib:
    code: str
    flavour: str
    order: int
    raw: ET.Element                     # the cache <wpt> as in the file (for verbatim copies)
    base: ET.Element                    # the same without the flavour-specific bits (note, original coordinates)
    orig: Optional[Point] = None
    final: Optional[Point] = None
    plain: Optional[Point] = None       # position of a cache without any correction
    note: str = ""
    notes: List[str] = field(default_factory=list)
    final_cmt: str = ""                 # comment of the final child that differs from the note (cannot be kept)
    final_elem: Optional[ET.Element] = None     # the child waypoint F / N were read from
    orig_elem: Optional[ET.Element] = None      # c:geo "Original Coordinates" waypoint O was read from
    extras: List[Tuple[int, ET.Element]] = field(default_factory=list)   # (file index, waypoint)
    score: Tuple[int, int] = (0, 0)
    ext_left: bool = False              # gsak:/cgeo: extension data besides coordinates and note
    short_real: bool = False            # a genuine (non-note) short description in the base
    maybe_final: bool = False                   # no final stated, but the note calls this position the final
    single: bool = False                        # the file does not tell the final from the default coordinates


def _is_final_child(w: ET.Element) -> bool:
    name = _ctext(w, "name").upper()
    wtype, sym, desc = _ctext(w, "type").upper(), _ctext(w, "sym").upper(), _ctext(w, "desc").upper()
    return name.startswith(("FN", "FZ")) or "FINAL" in wtype or "FINAL" in sym or desc.startswith("FINAL")


def _is_orig_child(w: ET.Element) -> bool:
    return "ORIGINAL COORDINATES" in (_ctext(w, "type") + " " + _ctext(w, "sym")).upper()


def _parent_guesses(w: ET.Element) -> List[str]:
    guesses: List[str] = []
    ext = _child(w, "wptExtension", _is_gsak)
    parent = _ctext(ext, "Parent").upper()
    if parent:
        guesses.append(parent)
    m = _GC_IN_URL_RE.search(_ctext(w, "url").upper())
    if m:
        guesses.append(m.group(1))
    name = _ctext(w, "name").upper()
    if len(name) > 2:
        guesses.append("GC" + name[2:])
    return guesses


def _title(base: ET.Element) -> str:
    return (_ctext(_cache_elem(base), "name") or _ctext(base, "urlname") or _ctext(base, "desc")
            or _ctext(base, "name"))


def _normalise_base(w: ET.Element, flavour: str):
    """(base copy without note / original coordinates, [note texts], original point, extension data left?)."""
    base = copy.deepcopy(w)
    notes: List[str] = []
    before: Optional[Point] = None
    for ext in [c for c in base if _local(c.tag) == "wptExtension" and _is_gsak(c.tag)]:
        lat = lon = None
        for c in list(ext):
            local = _local(c.tag)
            if local == "LatBeforeCorrect":
                lat = c.text
                ext.remove(c)
            elif local == "LonBeforeCorrect":
                lon = c.text
                ext.remove(c)
            elif local == "GcNote":
                if (c.text or "").strip():
                    notes.append(c.text)
                ext.remove(c)
        before = _point(lat, lon) or before
        if len(ext) == 0:
            base.remove(ext)
    cache = _cache_elem(base)
    if cache is not None:
        logs = _child(cache, "logs")
        if logs is not None:
            had = len(logs) > 0
            for log in list(logs):
                if log.get("id") == "-2" or _ctext(log, "finder").upper() == "GSAK":
                    if _has_text(_child(log, "text")):
                        notes.append(_child(log, "text").text)
                    logs.remove(log)
            if had and len(logs) == 0:
                cache.remove(logs)
        sd = _child(cache, "short_description")
        if flavour in ("garmin", "cachly") and _has_text(sd):
            notes.append(sd.text)
            sd.text = ""
            sd.set("html", "False")
    else:
        cmt = _child(base, "cmt")
        if _has_text(cmt):
            notes.append(cmt.text)
            base.remove(cmt)
    ext_left = any((_local(c.tag) == "wptExtension" and _is_gsak(c.tag)) or _is_cgeo(c.tag) for c in base)
    return base, notes, before, ext_left


def _score(base: ET.Element) -> Tuple[int, int]:
    return (sum(1 for _ in base.iter()), sum(len(e.text or "") for e in base.iter()))


def _main_final(finals: List[ET.Element]) -> Optional[ET.Element]:
    """The final to use when a cache has several (the same choice as gpx_parser._pick_main_final)."""
    def score(e: ET.Element) -> int:
        text = clean_note_text(_ctext(e, "cmt")) or _ctext(e, "desc")
        return (10 if _FINAL_CHECKED.search(text) else 0) - (10 if _FINAL_BAD.search(text.split("\n", 1)[0]) else 0)
    best = max((score(e) for e in finals), default=0)
    return next((e for e in reversed(finals) if score(e) == best), None)


_FINAL_WORD = re.compile(r"fin[aá]l|\b(?:fin|fn)\b", re.IGNORECASE)


def _note_points(note: str) -> List[Tuple[Point, bool, bool]]:
    """The different coordinates in a note, in order: (point, introduced by "Final" / "FN", called wrong)."""
    found: List[Tuple[Point, bool, bool]] = []
    end = 0
    for m in _COORDS_IN_TEXT.finditer(note):
        before, end = note[end:m.start()], m.end()
        line = before.rsplit("\n", 1)[-1] + note[m.end():].split("\n", 1)[0]
        for p in coords_in_text(m.group(0)):
            named, bad = bool(_FINAL_WORD.search(before[-60:])), bool(_FINAL_BAD.search(line))
            same = next((i for i, f in enumerate(found) if _close(p, f[0])), None)
            if same is None:
                found.append((p, named, bad))
            else:
                found[same] = (found[same][0], found[same][1] or named, found[same][2] or bad)
    return found


def _confirmed_by_note(here: Point, note: str) -> bool:
    """Does the note say that an unmarked position is the final? Notes also have the start of a calculation or stations,
    so it must be the one called final; without such a word the last one."""
    found = _note_points(note)
    candidates = [f for f in found if f[1]] or found[-1:]
    return any(_close(here, p) and not bad for p, _, bad in candidates)


def _build_contrib(code: str, w: ET.Element, children: List[_Child], flavour: str, order: int) -> _Contrib:
    marks = w.findall(_MARK_TAG)
    for mark in marks:
        w.remove(mark)
    raw = copy.deepcopy(w)
    base, notes, before, ext_left = _normalise_base(w, flavour)
    here = _wpt_point(w)

    orig_child = next((ch.elem for ch in children if _is_orig_child(ch.elem) and _wpt_point(ch.elem)), None)
    original = before or (_wpt_point(orig_child) if orig_child is not None else None)
    moved = original is not None and here is not None and not _close(original, here)
    finals = [ch.elem for ch in children if _is_final_child(ch.elem) and not _is_orig_child(ch.elem) and _wpt_point(ch.elem)]
    if moved:
        # the user put the cache itself on the corrected coordinates: that is the final. c:geo turns every coordinate in
        # the personal note into a waypoint, so a "Final" somewhere else is an earlier try or another point of the note.
        final_child = next((e for e in finals if _close(_wpt_point(e), here)), None)
    else:
        final_child = _main_final(finals)
    extras = [(order, ch.elem) for ch in children if ch.elem is not final_child and ch.elem is not orig_child]

    c = _Contrib(code=code, flavour=flavour, order=order, raw=raw, base=base, extras=extras, ext_left=ext_left,
                 single=bool(marks) or flavour in _SINGLE_POSITION)
    if final_child is not None:
        c.final = _wpt_point(final_child)
        c.final_elem = final_child
        # a cache waypoint that is not at the final holds the original coordinates; one that is (UNI) says nothing about them
        c.orig = original or (here if flavour == "full" or not _close(here, c.final) else None)
        if orig_child is not None:
            c.orig_elem = orig_child
        cmt = _child(final_child, "cmt")
        fcmt = cmt.text if _has_text(cmt) else ""
        if not fcmt:
            desc = _ctext(final_child, "desc")
            if desc and desc.upper() not in ("FINAL LOCATION", "FINAL", "FINÁLKA"):
                fcmt = desc
    elif original is not None and here is not None and (moved or flavour != "cgeo"):
        fcmt = ""
        c.final, c.orig = here, original
        c.orig_elem = orig_child
    elif flavour in ("cachly", "garmin") and here is not None and (flavour == "cachly" or notes):
        fcmt = ""
        c.final = here                      # every waypoint of a Cachly file is described as "FINAL (import)"
    elif marks and here is not None and original is None:
        fcmt = ""
        c.final = here                      # merged from a file with a single position per cache
    else:
        fcmt = ""                           # (c:geo: "corrected" to the very same coordinates is no final either)
        c.plain = here or original
        c.maybe_final = here is not None and original is None and any(_confirmed_by_note(here, _unescape(n)) for n in notes)
    if c.final is None and c.orig is not None:
        c.plain, c.orig = c.orig, None

    c.notes = [_unescape(n) for n in notes if _unescape(n)]
    fcmt = _unescape(fcmt)
    if not c.notes and fcmt:
        c.notes = [fcmt]                    # Geodeep: the note of FULL / UNI / GEOGET lives in the final's <cmt>
    elif fcmt and _norm(fcmt) not in _norm(max(c.notes, key=lambda n: len(_norm(n)))):
        c.final_cmt = fcmt                  # c:geo: personal note AND a different comment of the final waypoint
    c.note = max(c.notes, key=lambda n: len(_norm(n)), default="")
    c.score = _score(base)
    sd = _child(_cache_elem(base), "short_description")
    c.short_real = _has_text(sd)
    return c


def _drop_logs(w: ET.Element) -> bool:
    """Remove the logs of other people (the note GSAK keeps as a log stays); True when there were some."""
    dropped = False
    cache = _cache_elem(w)
    for logs in [c for c in cache if _local(c.tag) == "logs"] if cache is not None else []:
        for log in list(logs):
            if log.get("id") != "-2" and _ctext(log, "finder").upper() != "GSAK":
                logs.remove(log)
                dropped = True
        if len(logs) == 0:
            cache.remove(logs)
    return dropped


def _read_file(path: str, flavour: str, order: int, keep_logs: bool = True):
    """(contributions {code: _Contrib}, [children that belong to no cache of this file]); raises on bad XML."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        # the usual breakage of exports: a bare "&" in a title; repair it and try once more
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            text = f.read()
        text = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", text)
        root = ET.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", text))
    src_ns = _ns(root.tag)
    caches: Dict[str, ET.Element] = {}
    kids: List[_Child] = []
    for w in root:
        if _local(w.tag) != "wpt":
            continue
        if not keep_logs:
            _drop_logs(w)
        e = copy.deepcopy(w)
        _retag(e, src_ns)
        m = _GC_RE.match(_ctext(e, "name").upper())
        if m:
            caches.setdefault(m.group(1), e)
        else:
            kids.append(_Child(e, _parent_guesses(e), order))
    mine: Dict[str, List[_Child]] = {code: [] for code in caches}
    foreign: List[_Child] = []
    for k in kids:
        parent = next((g for g in k.guesses if g in caches), None)
        (mine[parent] if parent else foreign).append(k)
    contribs = {code: _build_contrib(code, w, mine[code], flavour, order) for code, w in caches.items()}
    return contribs, foreign


# ------------------------------------------------------------------ canonical record + writers

@dataclass
class _Record:
    code: str
    contribs: List[_Contrib] = field(default_factory=list)
    extra_items: List[Tuple[int, ET.Element]] = field(default_factory=list)
    extras: List[ET.Element] = field(default_factory=list)
    orig: Optional[Point] = None
    final: Optional[Point] = None
    plain: Optional[Point] = None
    note: str = ""
    best: Optional[_Contrib] = None             # the richest verbatim cache body
    final_src: Optional[ET.Element] = None      # a final child of the same final coordinates (to keep its own fields)


def _extra_key(w: ET.Element) -> tuple:
    name, wtype = _ctext(w, "name").upper(), _ctext(w, "type")
    if _CODE_LIKE_RE.match(name) and any(ch.isdigit() for ch in name):
        return (name, wtype)                                # FN1ABC, PK1ABC ... : the same waypoint in another file
    return (name, wtype, w.attrib.get("lat", ""), w.attrib.get("lon", ""))   # "Parking" ...: same name, other place


def _merge_extras(items: List[Tuple[int, ET.Element]]) -> List[ET.Element]:
    """Additional waypoints of all files. Waypoints of ONE file are all kept (c:geo reuses names like 00ABC for
    different waypoints); a waypoint that also exists in an earlier file replaces it (the richer / later one wins)."""
    kept: List[Tuple[int, ET.Element]] = []
    for order in sorted({o for o, _ in items}):
        taken = set()
        fresh: List[Tuple[int, ET.Element]] = []
        for o, e in items:
            if o != order:
                continue
            key = _extra_key(e)
            idx = next((i for i, (ko, ke) in enumerate(kept)
                        if ko < order and i not in taken and _extra_key(ke) == key), None)
            if idx is None:
                fresh.append((o, e))
            else:
                taken.add(idx)
                if len(ET.tostring(e)) >= len(ET.tostring(kept[idx][1])):
                    kept[idx] = (o, e)
        kept.extend(fresh)
    return [e for _, e in kept]


def _resolve(rec: _Record, stats: Counter) -> None:
    """Union of everything the files know about the cache."""
    cs = rec.contribs
    with_final = [c for c in cs if c.final is not None]
    best_coord = with_final[-1] if with_final else cs[-1]
    rec.final, rec.orig, rec.plain = best_coord.final, best_coord.orig, best_coord.plain
    if rec.final is not None:
        if rec.orig is None:
            for c in reversed(cs):
                if c.orig is not None and c.final is not None and _close(c.final, rec.final):
                    rec.orig = c.orig
                    break
        rec.final_src = next((c.final_elem for c in reversed(cs)
                              if c.final_elem is not None and _close(c.final, rec.final)), None)
        if any(c.final is not None and not _close(c.final, rec.final) for c in cs):
            stats["coords_conflict"] += 1
    else:
        rec.plain = next((c.plain for c in reversed(cs) if c.plain is not None), None)

    notes = [n for c in cs for n in c.notes]
    if notes:
        rec.note = max(notes, key=lambda n: len(_norm(n)))
        longest = _norm(rec.note)
        if any(_norm(n) not in longest for n in notes):
            stats["note_conflict"] += 1

    rec.best = max(cs, key=lambda c: (c.score, c.order))
    rec.extras = _merge_extras(rec.extra_items + [it for c in cs for it in c.extras])


def _strip_ext(elem: ET.Element) -> bool:
    """Remove gsak:/cgeo: extension data from a waypoint; True when something beyond the Parent link was removed."""
    lost = False
    for c in list(elem):
        if _local(c.tag) == "wptExtension" and _is_gsak(c.tag):
            for x in c:
                if _local(x.tag) != "Parent":
                    lost = True
            elem.remove(c)
        elif _is_cgeo(c.tag):
            lost = True
            elem.remove(c)
    return lost


def _set_coords(w: ET.Element, pt: Optional[Point], empty: bool = False) -> None:
    if pt is None:
        w.set("lat", "")
        w.set("lon", "")
    else:
        w.set("lat", "" if empty else _fmt_coord(pt[0]))
        w.set("lon", "" if empty else _fmt_coord(pt[1]))


def _sub(parent: ET.Element, tag: str, text: str = "", attrib: Optional[dict] = None, index: Optional[int] = None):
    e = ET.Element(tag, attrib or {})
    e.text = text
    if index is None:
        parent.append(e)
    else:
        parent.insert(index, e)
    return e


def _make_final(rec: _Record, title: str, pt: Point, note: str) -> ET.Element:
    """A final child waypoint as Geodeep writes it (FZ<code>, sym/type Final Location, url, urlname, note in cmt)."""
    if rec.final_src is not None:
        w = copy.deepcopy(rec.final_src)                    # keep its own name, date, description
        _set_coords(w, pt)
        cmt = _child(w, "cmt")
        if cmt is None:
            cmt = ET.Element(_q(GPX_NS, "cmt"))
            w.append(cmt)
        cmt.text = note
        return w
    q = lambda t: _q(GPX_NS, t)          # noqa: E731
    w = ET.Element(q("wpt"))
    _set_coords(w, pt)
    _sub(w, q("name"), "FZ" + rec.code[2:])
    _sub(w, q("url"), f"https://geodeep.club/?get=detail_final&code={rec.code}")
    _sub(w, q("urlname"), title)
    _sub(w, q("sym"), "Final Location")
    _sub(w, q("type"), "Waypoint|Final Location")
    _sub(w, q("cmt"), note)
    return w


_STANDARD_FINAL_FIELDS = {"name", "url", "urlname", "sym", "type", "cmt"}


def _nontrivial_final(rec: _Record) -> bool:
    """The source final child has its own name / date / description / extension data that would be lost."""
    e = rec.final_src
    if e is None:
        return False
    return (_ctext(e, "name").upper() != "FZ" + rec.code[2:].upper()
            or any(_local(c.tag) not in _STANDARD_FINAL_FIELDS for c in e))


_CACHLY_KEPT = {"name", "type", "short_description"}


def _cachly_wpt(rec: _Record, w: ET.Element, pos: Optional[Point], stats: Counter) -> ET.Element:
    """The Cachly flavour: ONE minimal waypoint per cache at the final coordinates - name, type, the flags of the
    cache and the note (with the geodeep header lines) as its short description; nothing else is stored."""
    cache = _cache_elem(w)
    gs = _ns(cache.tag) if cache is not None else GROUNDSPEAK_NS
    out = ET.Element(_q(GPX_NS, "wpt"))
    _set_coords(out, pos)
    _sub(out, _q(GPX_NS, "time"), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    _sub(out, _q(GPX_NS, "name"), rec.code)
    _sub(out, _q(GPX_NS, "desc"), "FINAL (import)")
    _sub(out, _q(GPX_NS, "sym"), "Geocache")
    ctype = _ctext(cache, "type") or "Unknown Cache"
    _sub(out, _q(GPX_NS, "type"), "Geocache|" + ctype)
    attrs = {k: cache.get(k) for k in ("id", "available", "archived") if cache is not None and cache.get(k) is not None}
    gc = _sub(out, _q(gs, "cache"), None, attrs)
    _sub(gc, _q(gs, "name"), _ctext(cache, "name") or _title(w) or rec.code)
    _sub(gc, _q(gs, "type"), ctype)
    if rec.note:
        _sub(gc, _q(gs, "short_description"), "\n" + rec.note.strip("\n") + "\n", {"html": "False"})
    if cache is not None and any(_local(c.tag) not in _CACHLY_KEPT for c in cache):
        stats["cachly_trim"] += 1
    return out


def _emit_cache(rec: _Record, target: str, stats: Counter) -> List[ET.Element]:
    """The waypoints of one cache in the target flavour: [cache wpt, final child, ...]."""
    out: List[ET.Element] = []
    F, O, C, N = rec.final, rec.orig, rec.plain, rec.note
    best = rec.best

    # verbatim copy: a contribution of the target flavour that says exactly what the record says
    for c in sorted(rec.contribs, key=lambda c: (c.score, c.order), reverse=True):
        if ((c.flavour == target or (c.flavour, target) == ("cgeo", "gsak")) and c.score >= best.score and _close(c.final, F) and _close(c.orig, O)
                and (F is not None or _close(c.plain, C)) and _norm(c.note) == _norm(N)):
            out.append(copy.deepcopy(c.raw))
            for part in (c.final_elem, c.orig_elem):
                if part is not None:
                    out.append(copy.deepcopy(part))
            return out

    w = copy.deepcopy(best.base)
    cache = _cache_elem(w)
    title = _title(w) or rec.code
    pos = F if F is not None else C            # where the cache waypoint sits in the one-waypoint flavours

    if target != "gsak" and _strip_ext(w):
        stats["ext_cache"] += 1
    if O is not None and target in ("uni", "garmin", "geoget", "cachly"):
        stats["orig_dropped"] += 1

    if target in ("full", "uni", "geoget"):
        if target == "full":
            _set_coords(w, O or pos)
        else:
            _set_coords(w, pos, empty=(target == "geoget" and F is not None))
        out.append(w)
        if F is not None:
            final = _make_final(rec, title, F, N)
            if _strip_ext(final):
                stats["ext_extra"] += 1
            out.append(final)
        elif N:
            stats["note_dropped"] += 1
    elif target == "cachly":
        out.append(_cachly_wpt(rec, w, pos, stats))
    elif target == "garmin":
        _set_coords(w, pos)
        if N:
            if cache is not None:
                sd = _child(cache, "short_description")
                if sd is None:
                    sd = ET.Element(_q(_ns(cache.tag), "short_description"))
                    ld = _child(cache, "long_description")
                    cache.insert(list(cache).index(ld) if ld is not None else len(cache), sd)
                elif _has_text(sd):
                    stats["garmin_short"] += 1
                sd.text = N
                sd.set("html", "True")
            else:
                _sub(w, _q(GPX_NS, "cmt"), N, index=1 if len(w) else None)
        out.append(w)
    else:  # gsak
        _set_coords(w, pos)
        gsak_q = lambda t: _q(GSAK_NS, t)          # noqa: E731
        ext = _child(w, "wptExtension", _is_gsak)
        if O is not None or (N and cache is None):
            if ext is None:
                ext = ET.Element(gsak_q("wptExtension"))
                w.insert(list(w).index(cache) if cache is not None else len(w), ext)
            if O is not None:
                _sub(ext, _q(_ns(ext.tag), "LatBeforeCorrect"), _fmt_coord(O[0]))
                _sub(ext, _q(_ns(ext.tag), "LonBeforeCorrect"), _fmt_coord(O[1]))
        if N:
            if cache is not None:
                gs = _ns(cache.tag)
                logs = _child(cache, "logs")
                if logs is None:
                    logs = _sub(cache, _q(gs, "logs"))
                log = ET.Element(_q(gs, "log"), {"id": "-2"})
                _sub(log, _q(gs, "type"), "Write note")
                _sub(log, _q(gs, "finder"), "GSAK", {"id": "0"})
                _sub(log, _q(gs, "text"), N)
                logs.insert(0, log)
            else:
                _sub(ext, _q(_ns(ext.tag), "GcNote"), N)
        if F is not None and O is None:
            stats["no_marker"] += 1
        out.append(w)

    if F is not None and target in ("garmin", "gsak", "cachly") and _nontrivial_final(rec):
        stats["final_dropped"] += 1
    if F is not None and any(c.final_cmt and _close(c.final, F) for c in rec.contribs):
        stats["final_comment"] += 1
    return out


def _child_wpt(rec: _Record, taken: set, prefixes: Iterable[str], pt: Point, name: str, kind: str, note: str, user: bool) -> ET.Element:
    """An additional waypoint exactly as c:geo writes it. Its name is a prefix unique within the cache + the GC code."""
    prefix = next(p for p in prefixes if p + rec.code[2:] not in taken)
    taken.add(prefix + rec.code[2:])
    w = ET.Element(_q(GPX_NS, "wpt"))
    _set_coords(w, pt)
    for tag, text in (("name", prefix + rec.code[2:]), ("cmt", note), ("desc", name), ("sym", kind), ("type", "Waypoint|" + kind)):
        _sub(w, _q(GPX_NS, tag), text)
    ext = _sub(w, _q(GSAK_NS, "wptExtension"), None)
    _sub(ext, _q(GSAK_NS, "Parent"), rec.code)
    if user:                                     # c:geo keeps only user-defined waypoints when the cache is refreshed
        _sub(ext, _q(GSAK_NS, "Child_ByGSAK"), "true")
        _sub(w, _q(CGEO_NS, "userdefined"), "true")
    return w


# the name c:geo gives a waypoint it made from the note
_CGEO_AUTO_NAME = re.compile(r"(personal note|persönliche notiz|osobní poznámka|osobná poznámka)\s*\d+", re.IGNORECASE)


def _new_in_comment(comment: str, note: str, final: Point) -> str:
    """The lines of the final's comment that say something the note and the final itself do not."""
    have, new = _norm(note), []
    for line in comment.splitlines():
        points = coords_in_text(line)
        rest = _COORDS_IN_TEXT.sub("", line).strip(" '´`.,:;-") if points and all(_close(p, final) for p in points) else line
        if re.search(r"\w", rest) and _norm(line) not in have and not _CGEO_AUTO_NAME.fullmatch(line.strip()):
            new.append(line)
    return "\n".join(new)


def _is_said(text: str, note: str, elems: Iterable[ET.Element]) -> bool:
    """Is the text already in the note (however it is spaced), or a longer one in the listing / another waypoint?"""
    if re.sub(r"\s+", "", text) in re.sub(r"\s+", "", note):
        return True
    letters = re.sub(r"[\W_]+", "", text).lower()
    return len(letters) >= 8 and any(letters in re.sub(r"[\W_]+", "", clean_note_text(" ".join(x.itertext()))).lower() for x in elems)


def _from_single_position(rec: _Record) -> bool:
    return any(c.single and _close(c.final, rec.final) for c in rec.contribs)


def _emit_mode(rec: _Record, mode: str, stats: Counter) -> List[ET.Element]:
    """The waypoints of one cache in one of the two MODES (see the module docstring)."""
    F, O = rec.final, rec.orig
    w = copy.deepcopy(rec.best.base)
    note = rec.note
    lines: List[str] = []

    if F is not None:
        # finals at other coordinates and the comment of the final: into the note, unless it already says so
        known = [F, O] + coords_in_text(note)
        for e in (e for e in rec.extras if _is_final_child(e) and _wpt_point(e)):
            pt = _wpt_point(e)
            if not any(_close(pt, k) for k in known if k is not None):
                known.append(pt)
                text = " ".join(clean_note_text(_ctext(e, "cmt")).split())
                lines.append(f"Final {len(lines) + 2}: {format_coords_dm(*pt)}" + (f" ({text})" if text else ""))
        if lines:
            stats["finals_to_note"] += 1
    comment = next((clean_note_text(c.final_cmt) for c in reversed(rec.contribs) if c.final_cmt and _close(c.final, F)), "")
    if comment and mode == "corrected":
        comment = _new_in_comment(comment, note, F)
        if comment:
            lines.insert(0, "Final: " + comment)
    if F is not None:
        # the user's own waypoints that are not written (see _is_copy_of_final): what the user typed there is nowhere else
        written = [w] + [e for e in rec.extras if not _is_final_child(e) and not _is_orig_child(e) and not _is_copy_of_final(e, F)]
        for e in (e for e in rec.extras if _is_user_defined(e) and (_is_final_child(e) or _is_copy_of_final(e, F))
                  and not _is_orig_child(e) and _wpt_point(e)):
            pt = _wpt_point(e)
            said = "\n".join([note, comment] + lines)
            text = _new_in_comment(clean_note_text(_ctext(e, "cmt")), said, pt)
            if text and not _is_said(text, said, written):
                lines.append(("Final: " if _close(pt, F) and not coords_in_text(text) else "") + text)
    note = "\n".join(([note] if note else []) + lines)

    _set_coords(w, (O if mode == "waypoint" else None) or F or rec.plain)
    ext = _child(w, "wptExtension", _is_gsak)
    if ext is None and (note or (O is not None and mode == "corrected")):
        cache = _cache_elem(w)
        ext = ET.Element(_q(GSAK_NS, "wptExtension"))
        w.insert(list(w).index(cache) + 1 if cache is not None else len(w), ext)
    if note:
        _sub(ext, _q(_ns(ext.tag), "GcNote"), note)

    out = [w]
    extras = [e for e in rec.extras if not _is_final_child(e) and not _is_orig_child(e)
              and not _is_copy_of_final(e, F)]
    taken = {_ctext(e, "name").upper() for e in extras}
    if F is not None and mode == "waypoint":
        out.append(_child_wpt(rec, taken, ["FZ"] + [f"F{i}" for i in range(1, 100)], F, "Final", "Final Location", comment, True))
    elif F is not None and O is not None and not _close(O, F):      # a final at the default coordinates corrects nothing
        _sub(ext, _q(_ns(ext.tag), "LatBeforeCorrect"), _fmt_coord(O[0]))
        _sub(ext, _q(_ns(ext.tag), "LonBeforeCorrect"), _fmt_coord(O[1]))
        out.append(_child_wpt(rec, taken, [f"{i:02d}" for i in range(100)] + ["OC"], O, "Original Coordinates",
                              "Original Coordinates", "", False))
    if F is not None and O is None and _from_single_position(rec):
        ET.SubElement(w, _MARK_TAG)
    return out + [copy.deepcopy(e) for e in extras]


def _is_user_defined(e: ET.Element) -> bool:
    return (_ctext(e, "userdefined").lower() == "true"
            or _ctext(_child(e, "wptExtension", _is_gsak), "Child_ByGSAK").lower() == "true")


def _is_copy_of_final(e: ET.Element, final: Optional[Point]) -> bool:
    """A waypoint the user (or c:geo, from the note) made at the very place of the final."""
    return final is not None and _close(_wpt_point(e), final) and _is_user_defined(e)


def _emit_extras(rec: _Record, target: str, stats: Counter) -> List[ET.Element]:
    out = []
    if target == "cachly":
        stats["extras_dropped"] += len(rec.extras)
        return out
    for e in rec.extras:
        e = copy.deepcopy(e)
        if target != "gsak" and _strip_ext(e):
            stats["ext_extra"] += 1
        out.append(e)
    return out


def _warnings(stats: Counter, target: str) -> List[Tuple[str, Dict[str, object]]]:
    """(template, values) pairs; the template is English with {n} / {label}, so that a GUI can translate it."""
    label = FORMAT_LABELS[target]
    msgs: List[Tuple[str, Dict[str, object]]] = []

    def add(key: str, text: str) -> None:
        if stats.get(key):
            msgs.append((text, {"n": stats[key], "label": label}))

    add("coords_conflict", "{n} caches had different final coordinates in different files; "
                           "the one from the later file was kept")
    add("note_conflict", "The notes of {n} caches differed between files and neither contained the other; "
                         "the longer one was kept")
    add("orig_dropped", "Original coordinates of {n} caches cannot be stored in the {label} flavour and were dropped")
    add("note_dropped", "The note of {n} caches was dropped: the {label} flavour stores a note only together "
                        "with final coordinates")
    add("finals_to_note", "{n} caches had further finals at other coordinates; they were written into the note")
    add("cachly_trim", "The Cachly flavour stores only the name, type, coordinates and the note: logs, attributes, "
                       "descriptions, owner, difficulty, terrain and the like of {n} caches were dropped")
    add("extras_dropped", "{n} additional waypoints (parking, stages ...) were dropped: the Cachly flavour has one "
                          "waypoint per cache")
    add("garmin_short", "GARMIN keeps the note in the short description: {n} caches had their own short "
                        "description, which was replaced by the note")
    add("no_marker", "{n} caches have final coordinates but no known original ones; the GSAK flavour marks a "
                     "correction only together with the original coordinates, so they are stored as plain coordinates")
    add("final_dropped", "Own name, date, description and extension data of {n} final waypoints were not kept: the {label} flavour "
                         "stores the final coordinates in the cache waypoint")
    add("final_comment", "The own comment of {n} final waypoints differed from the note and was replaced by the note "
                         "in the {label} flavour")
    add("ext_cache", "GSAK/c:geo extension data (watch, premium, favourite points, emoji ...) of {n} caches "
                     "is not part of the {label} flavour and was dropped")
    add("ext_extra", "GSAK/c:geo extension data of {n} additional waypoints is not part of the {label} flavour "
                     "and was dropped")
    return msgs


# ------------------------------------------------------------------ merge

def _log(log: Optional[LogFn], message: str, level: str = "info") -> None:
    if log:
        try:
            log(message, level)
        except Exception:
            pass


def _same_path(a: str, b: str) -> bool:
    try:
        if os.path.exists(a) and os.path.exists(b):
            return os.path.samefile(a, b)
    except OSError:
        pass
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _register_namespaces(scans: Sequence[_Scan]) -> None:
    """Make the prefixes of the inputs survive serialization (first URI wins for a prefix)."""
    used: Dict[str, str] = {}

    def reg(prefix: str, uri: str) -> None:
        if not prefix or not uri or prefix in used or uri in used.values():
            return
        try:
            ET.register_namespace(prefix, uri)
            used[prefix] = uri
        except ValueError:
            pass

    reg("groundspeak", GROUNDSPEAK_NS)
    reg("gsak", GSAK_NS)
    reg("cgeo", CGEO_NS)
    reg("gca", "urn:gc-autologger")
    reg("xsi", _XSI_NS)
    for s in scans:
        for prefix, uri in s.decls:
            if prefix:
                reg(prefix, uri)
            elif "groundspeak.com/cache" in uri:
                reg("groundspeak", uri)
            elif "gsak.net" in uri:
                reg("gsak", uri)


def _record_type_group(rec: "_Record") -> Optional[str]:
    """Group key (core.cache_types) of the cache type written in the file; None when it is not stated / unknown."""
    for c in rec.contribs:
        cache = _cache_elem(c.raw)
        for text in (_ctext(cache, "type"), _ctext(c.raw, "type")):
            key = classify_any(text)
            if key:
                return key
    return None


_FAR = 20000            # metres; further away it is almost always a typo in the degrees


def _metres(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 111320


def _final_in_note(rec: _Record) -> Optional[NoteFinal]:
    """The coordinates in the note that are probably the final: the only ones, else those introduced by "Final" / "FN",
    else the last ones. Only a single pair of coordinates is trustworthy, the rest is marked as doubtful."""
    if rec.plain is not None and _confirmed_by_note(rec.plain, rec.note):
        return None                         # the cache is already there; the other coordinates are stations
    found = [f for f in _note_points(rec.note) if not _close(f[0], rec.plain)]
    if not found:
        return None
    named = [f for f in found if f[1]]
    point, _, bad = named[0] if len(named) == 1 else found[-1]
    distance = _metres(rec.plain, point) if rec.plain is not None else None
    doubt = "bad" if bad else "far" if distance is not None and distance > _FAR else "several" if len(found) > 1 else ""
    return NoteFinal(rec.code, _title(rec.best.base), point, distance, rec.note, doubt)


_NEEDS_FINAL = {"multi", "mystery", "letterbox", "wherigo"}     # the box is somewhere else than the listing says


_UNSURE = "It is not certain whether these {n} caches are at the final or at the default coordinates: {codes}. "
_UNSURE_WHY = {
    "login": _UNSURE + "Without a login the program cannot find out.",
    "failed": _UNSURE + "Their listings could not be read.",
}


def listing_coordinates(client, codes: List[str], on_progress: Optional[Callable[[int, int], None]] = None,
                        stopped: Callable[[], bool] = lambda: False) -> Dict[str, Optional[Point]]:
    """Default coordinates of the caches, read with a logged in client. Gives up when three pages in a row fail or when
    `stopped()` says so. There are short pauses between the pages, like in the other bulk operations."""
    found: Dict[str, Optional[Point]] = dict.fromkeys(codes)
    failed = 0
    for i, code in enumerate(codes):
        if failed == 3 or stopped():
            break
        if i:
            time.sleep(0.4)
        found[code] = client.get_cache_user_status(code).get("posted")
        failed = 0 if found[code] else failed + 1
        if on_progress:
            on_progress(i + 1, len(codes))
    return found


class MergeCancelled(Exception):
    """The user refused to look up the default coordinates; nothing was written."""


def _compare_with_listings(records: Dict[str, _Record], listings: Optional[ListingFn], result: MergeResult,
                           log: Optional[LogFn], confirm: Optional[Callable[[int], bool]]) -> List[Tuple[str, Dict[str, object]]]:
    """The final as a waypoint needs the default coordinates too, for the cache itself. For caches whose files do not have
    them they are looked up in the listing, when `confirm(count)` agrees (otherwise MergeCancelled). Single coordinates do without them.
    These are all caches of files with a single position (Garmin and the like) and those of a c:geo file whose position the
    note or a "Final" at the same place calls the final."""
    unsure = [code for code, rec in records.items() if rec.final is not None and rec.orig is None and _from_single_position(rec)]
    if result.fmt == "waypoint":
        unsure += [code for code, rec in records.items() if _record_type_group(rec) in _NEEDS_FINAL | {None} and (
            any(c.maybe_final and _close(c.plain, rec.plain) for c in rec.contribs) if rec.final is None
            else rec.orig is None and not _from_single_position(rec))]
    if not unsure:
        return []
    why, posted = "login", None
    if result.fmt != "waypoint":
        result.unsure = unsure
        _log(log, f"The files have no default coordinates of {len(unsure)} cache(s), so c:geo will not show them as corrected: "
                  f"{' '.join(unsure[:15])}{' ...' if len(unsure) > 15 else ''}")
        return []
    if listings and confirm and not confirm(len(unsure)):
        raise MergeCancelled()
    if listings:
        _log(log, f"Looking up the default coordinates of {len(unsure)} cache(s)...")
        posted = listings(unsure)
    for code in unsure:
        point, rec = (posted or {}).get(code), records[code]
        if point is None:
            result.unsure.append(code)
            continue
        at_listing = _close(point, rec.final or rec.plain)
        (result.final_at_listing if at_listing else result.original_from_listing).append(code)
        if at_listing and _from_single_position(rec):
            rec.plain, rec.final, rec.final_src = point, None, None         # the file had just the default coordinates
        else:
            rec.final, rec.orig = rec.final or rec.plain, point
    if result.original_from_listing:
        _log(log, f"Original coordinates added from the listing ({len(result.original_from_listing)}): "
                  f"{' '.join(result.original_from_listing)}")
    if result.final_at_listing:
        _log(log, f"The final is at the default coordinates ({len(result.final_at_listing)}): {' '.join(result.final_at_listing)}")
    if not result.unsure:
        return []
    if posted is not None:
        why = "failed"
    _log(log, f"Final or default coordinates? ({len(result.unsure)}): {' '.join(result.unsure)}", "warning")
    shown = " ".join(result.unsure[:15]) + (" ..." if len(result.unsure) > 15 else "")
    return [(_UNSURE_WHY[why], {"n": len(result.unsure), "codes": shown})]


def merge_gpx_files(paths: Sequence[str], output_path: str, fmt: str, log: Optional[LogFn] = None,
                    excluded_types: Iterable[str] = (), skip_without_final: bool = False,
                    pick_from_notes: Optional[PickFn] = None, note_mark: str = "",
                    listings: Optional[ListingFn] = None, confirm_listings: Optional[Callable[[int], bool]] = None) -> MergeResult:
    """Merge the GPX files into one file; `fmt` is one of MODES or FORMATS. See the module docstring.
    `pick_from_notes` is asked (once, in this thread) which of the caches with coordinates only in the text of the note
    get them as the final; `note_mark` is then added to their note. A final stated by a file is never replaced.
    `listings` reads default coordinates from the web: only in the waypoint mode, for caches whose files do not have them,
    and when `confirm_listings(count)` agrees (see _compare_with_listings).
    `skip_without_final` leaves out multi, mystery, letterbox and Wherigo caches whose final no file knows.
    `excluded_types` = group keys of core.cache_types whose caches (with their additional waypoints) stay out of the
    result; a cache whose type the file does not state is always kept."""
    if fmt not in MODES + FORMATS:
        raise ValueError(f"Unknown output format: {fmt}")
    output_path = str(output_path)
    if not output_path.strip():
        raise ValueError("No output file given")
    paths = [str(p) for p in paths]
    for p in paths:
        if _same_path(p, output_path):
            raise ValueError(f"The output file would overwrite an input file: {p}")

    result = MergeResult(output_path=output_path, fmt=fmt)

    scans: List[_Scan] = []
    for p in paths:
        if not os.path.isfile(p):
            result.skipped_files.append((p, "File not found"))
            _log(log, f"{os.path.basename(p)}: file not found", "warning")
            continue
        s = _scan(p)
        if s.error:
            result.skipped_files.append((p, s.error))
            _log(log, f"{os.path.basename(p)}: {s.error}", "warning")
            continue
        scans.append(s)
    _register_namespaces(scans)

    # read every file
    records: Dict[str, _Record] = {}
    foreign: List[_Child] = []
    for i, s in enumerate(scans):
        name = os.path.basename(s.path)
        try:
            contribs, loose = _read_file(s.path, s.fmt, i, keep_logs=fmt not in MODES)
        except Exception as exc:
            result.skipped_files.append((s.path, f"Not a readable GPX file ({type(exc).__name__})"))
            _log(log, f"{name}: not a readable GPX file", "warning")
            continue
        if not contribs and not loose:
            result.skipped_files.append((s.path, "No waypoints found"))
            _log(log, f"{name}: no waypoints found", "warning")
            continue
        for code, c in contribs.items():
            records.setdefault(code, _Record(code)).contribs.append(c)
        foreign.extend(loose)
        result.files += 1
        converted = fmt in FORMATS and s.fmt != fmt and (s.fmt, fmt) != ("cgeo", "gsak")
        if converted:
            result.converted_files += 1
        _log(log, f"{name}: {len(contribs)} caches, {len(loose) + sum(len(c.extras) for c in contribs.values())} "
                  f"additional waypoints ({FORMAT_LABELS[s.fmt]}{', converted' if converted else ''})")

    if not records and not foreign:
        raise ValueError("No waypoints could be read from the selected files")

    # additional waypoints of caches that are in other files; the rest are kept at the end
    orphan_items: List[Tuple[int, ET.Element]] = []
    for k in foreign:
        parent = next((g for g in k.guesses if g in records), None)
        (records[parent].extra_items if parent else orphan_items).append((k.order, k.elem))

    excluded = set(excluded_types or ())
    if excluded:
        dropped = [code for code, rec in records.items() if _record_type_group(rec) in excluded]
        for code in dropped:
            del records[code]
        result.filtered_out = len(dropped)
        if dropped:
            _log(log, f"{len(dropped)} cache(s) left out by the cache type filter")
        if not records and not orphan_items:
            raise ValueError("No caches are left after the cache type filter")

    stats: Counter = Counter()
    for rec in records.values():
        _resolve(rec, stats)
    in_note = {code: nf for code, nf in ((code, _final_in_note(rec)) for code, rec in records.items()
                                         if rec.final is None and _record_type_group(rec) in _NEEDS_FINAL) if nf}
    if in_note and pick_from_notes:
        chosen = set(pick_from_notes(list(in_note.values())))
        for code in [c for c in in_note if c in chosen]:
            rec = records[code]
            rec.final, rec.orig = in_note[code].point, rec.plain
            if note_mark and note_mark not in rec.note:
                rec.note += "\n" + note_mark
            result.from_note.append(code)
        if result.from_note:
            _log(log, f"Final taken from the text of the note ({len(result.from_note)}): {' '.join(result.from_note)}")
    unsure = _compare_with_listings(records, listings, result, log, confirm_listings) if fmt in MODES else []
    if skip_without_final:
        for code, rec in list(records.items()):
            if rec.final is None and _record_type_group(rec) in _NEEDS_FINAL:
                result.no_final.append(code)
                if code in in_note or _confirmed_by_note(rec.plain, rec.note):
                    result.no_final_in_note.append(code)
                del records[code]
        if result.no_final:
            silent = [c for c in result.no_final if c not in set(result.no_final_in_note)]
            _log(log, f"{len(result.no_final)} cache(s) without final coordinates left out", "warning")
            if silent:
                _log(log, f"No final anywhere ({len(silent)}): {' '.join(silent)}")
            if result.no_final_in_note:
                _log(log, f"Coordinates only in the text of the note ({len(result.no_final_in_note)}), please check them: "
                          f"{' '.join(result.no_final_in_note)}", "warning")
        if not records:
            raise ValueError("None of the caches has final coordinates")

    result.duplicates = sum(1 for r in records.values() if len(r.contribs) > 1)
    wpts: List[ET.Element] = []
    for rec in records.values():
        if fmt in MODES:
            wpts.extend(_emit_mode(rec, fmt, stats))
            continue
        wpts.extend(_emit_cache(rec, fmt, stats))
        wpts.extend(_emit_extras(rec, fmt, stats))
    for e in _merge_extras(orphan_items):
        if fmt == "cachly":
            stats["extras_dropped"] += 1
            continue
        e = copy.deepcopy(e)
        if fmt not in MODES + ("gsak",) and _strip_ext(e):
            stats["ext_extra"] += 1
        wpts.append(e)

    result.waypoints_written = len(records)
    result.extra_waypoints = len(wpts) - len(records)
    result.warning_data = unsure + _warnings(stats, fmt)
    result.warnings = [text.format(**values) for text, values in result.warning_data]

    # the output tree (GPX 1.0 header without anything personal from the inputs)
    root = ET.Element(_q(GPX_NS, "gpx"), {
        "version": "1.0", "creator": "GC Autologger",
        _q(_XSI_NS, "schemaLocation"): _SCHEMA_LOCATION,
    })
    q = lambda t: _q(GPX_NS, t)          # noqa: E731
    if fmt != "cachly":                  # the Cachly export has no header elements at all
        ET.SubElement(root, q("name")).text = os.path.splitext(os.path.basename(output_path))[0] or "Merged GPX"
        ET.SubElement(root, q("desc")).text = "Geocache file (HasChildren)"
        ET.SubElement(root, q("author")).text = "GC Autologger merge" + (f" ({FORMAT_LABELS[fmt].upper()})" if fmt in FORMATS else "")
        ET.SubElement(root, q("time")).text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    points = [p for p in (_wpt_point(e) for e in wpts) if p] if fmt != "cachly" else []
    if points:
        lats, lons = [p[0] for p in points], [p[1] for p in points]
        ET.SubElement(root, q("bounds"), {
            "minlat": _fmt_coord(min(lats)), "minlon": _fmt_coord(min(lons)),
            "maxlat": _fmt_coord(max(lats)), "maxlon": _fmt_coord(max(lons)),
        })
    for e in wpts:
        root.append(e)
    ET.indent(root, space="  ")

    _write_atomic(root, output_path)
    for text in result.warnings:
        _log(log, text, "warning")
    _log(log, f"Merged {result.waypoints_written} caches and {result.extra_waypoints} additional waypoints "
              f"into {os.path.basename(output_path)} ({FORMAT_LABELS[fmt]}); {result.duplicates} duplicates merged",
         "success")
    return result


def _write_atomic(root: ET.Element, output_path: str) -> None:
    folder = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".gpxmerge-", suffix=".tmp")
    try:
        # The GPX namespace is written as the default one (xmlns="..."). ET's default_namespace argument cannot do it
        # (it rejects the un-namespaced attributes lat/lon), so the empty prefix is registered for the duration of the write.
        ET.register_namespace("", GPX_NS)
        with os.fdopen(fd, "wb") as f:
            ET.ElementTree(root).write(f, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, output_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    finally:
        getattr(ET, "_namespace_map", {}).pop(GPX_NS, None)   # do not leave the global mapping behind
