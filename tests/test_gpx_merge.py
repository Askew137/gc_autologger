"""core/gpx_merge.py: merging GPX files into one of the five Geodeep flavours (no network, no Tk, synthetic data only)."""

import html
import os
import re
import xml.etree.ElementTree as ET

import pytest

from core import gpx_merge
from core.gpx_merge import (FORMATS, FORMAT_LABELS, MergeResult, detect_format, merge_gpx_files,
                            most_common_format)
from core.gpx_parser import parse_gpx_file

GEODEEP = ("full", "uni", "garmin", "geoget", "gsak")          # the flavours with a complete model of a cache

G = "{http://www.topografix.com/GPX/1/0}"
GS = "{http://www.groundspeak.com/cache/1/0/1}"
GSAK = "{http://www.gsak.net/xmlv1/6}"
GS_URI = "http://www.groundspeak.com/cache/1/0/1"
GSAK_URI = "http://www.gsak.net/xmlv1/6"
CGEO_URI = "http://www.cgeo.org/wptext/1/0"

# ---------------------------------------------------------------- synthetic fixtures (structure of the real files)

# cache A has final coordinates + note, cache B is a plain cache
A_O, A_F = (50.1, 14.1), (50.2, 14.2)
B_POS = (49.0, 15.0)
A_NOTE = "Drive in: NE\nVerified > yes"          # in the UNI/GARMIN/GEOGET files it is double escaped


def head(flavour, author=None, creator="1234", extra_ns=""):
    author = author or f"Account ID:1234 ({flavour})"
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<gpx xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            f'version="1.0" creator="{creator}" xmlns="http://www.topografix.com/GPX/1/0"{extra_ns}>\n'
            f'<desc>Geocache file (HasChildren)</desc>\n<author>{author}</author>\n'
            '<email>someone@example.invalid</email>\n')


def cache_body(title, short="", extra="", logs="", cdata=True):
    t = f"<![CDATA[{title}]]>" if cdata else title
    return (f'<groundspeak:cache id="77" available="True" archived="False" xmlns:groundspeak="{GS_URI}">\n'
            f'<groundspeak:name>{t}</groundspeak:name>\n<groundspeak:placed_by>Owner</groundspeak:placed_by>\n'
            f'<groundspeak:owner id="5">Owner</groundspeak:owner>\n<groundspeak:type>Unknown Cache</groundspeak:type>\n'
            f'<groundspeak:container>Regular</groundspeak:container>\n{extra}'
            f'<groundspeak:difficulty>2</groundspeak:difficulty>\n<groundspeak:terrain>1.5</groundspeak:terrain>\n'
            f'<groundspeak:short_description html="False">{short}</groundspeak:short_description>\n'
            '<groundspeak:long_description html="False"></groundspeak:long_description>\n'
            f'<groundspeak:encoded_hints></groundspeak:encoded_hints>\n{logs}</groundspeak:cache>\n')


def cache_wpt(code, lat, lon, title, body, ext="", cdata=True):
    t = f"<![CDATA[{title}]]>" if cdata else title
    return (f'<wpt lat="{lat}" lon="{lon}">\n<name>{code}</name>\n<desc>{t} by Owner</desc>\n'
            f'<url>https://www.geocaching.com/seek/cache_details.aspx?guid=abc</url>\n<urlname>{t}</urlname>\n'
            f'<sym>Geocache</sym>\n<type>Geocache|Unknown Cache</type>\n{ext}{body}</wpt>\n')


def fz_child(code, lat, lon, title, note):
    return (f'<wpt lat="{lat}" lon="{lon}">\n<name>FZ{code[2:]}</name>\n'
            f'<url>https://geodeep.club/?get=detail_final&amp;code={code}</url>\n<urlname><![CDATA[{title}]]></urlname>\n'
            f'<sym>Final Location</sym>\n<type>Waypoint|Final Location</type>\n<cmt><![CDATA[\n{note}\n]]></cmt>\n</wpt>\n')


def dbl(note):
    return note.replace(">", "&amp;gt;")


def geodeep(flavour, a_note=A_NOTE, with_b=True):
    """The same two caches as Geodeep writes them in each flavour."""
    A, B = "GC1AAA", "GC2BBB"
    s = head(flavour.upper(), extra_ns="")
    n = dbl(a_note)
    if flavour == "full":
        s += cache_wpt(A, *A_O, "Alpha", cache_body("Alpha")) + fz_child(A, *A_F, "Alpha", n)
    elif flavour == "uni":
        s += cache_wpt(A, *A_F, "Alpha", cache_body("Alpha")) + fz_child(A, *A_F, "Alpha", n)
    elif flavour == "geoget":
        s += cache_wpt(A, "", "", "Alpha", cache_body("Alpha")) + fz_child(A, *A_F, "Alpha", n)
    elif flavour == "garmin":
        s += cache_wpt(A, *A_F, "Alpha", cache_body("Alpha", short=f"<![CDATA[\n{n}\n]]>").replace(
            'short_description html="False"', 'short_description html="True"'))
    elif flavour == "gsak":
        ext = (f'<gsak:wptExtension xmlns:gsak="{GSAK_URI}"><gsak:LatBeforeCorrect>{A_O[0]}</gsak:LatBeforeCorrect>'
               f'<gsak:LonBeforeCorrect>{A_O[1]}</gsak:LonBeforeCorrect></gsak:wptExtension>')
        log = ('<groundspeak:logs><groundspeak:log id="-2"><groundspeak:type>Write note</groundspeak:type>'
               f'<groundspeak:finder id="0">GSAK</groundspeak:finder><groundspeak:text>\n{a_note.replace(">", "&gt;")}\n'
               '</groundspeak:text></groundspeak:log></groundspeak:logs>')
        s += cache_wpt(A, *A_F, "Alpha", cache_body("Alpha", logs=log), ext=ext, cdata=False)
    if with_b:
        s += cache_wpt(B, *B_POS, "Beta", cache_body("Beta"))
    return s + "</gpx>\n"


def pq_like():
    """Genuine Pocket Query written by GeoGet: logs, attributes, own-named additional waypoints."""
    s = ('<?xml version="1.0" encoding="utf-8"?>\n<gpx xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
         'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" version="1.0" creator="Groundspeak Pocket Query" '
         'xmlns="http://www.topografix.com/GPX/1/0">\n<desc>Geocache file (HasChildren)</desc>\n'
         '<author>GeoGet 2.14.0.835</author>\n<time>2026-10-18T23:34:31.212</time>\n')
    attrs = ('<groundspeak:attributes><groundspeak:attribute id="1" inc="1">Dogs</groundspeak:attribute>'
             '<groundspeak:attribute id="13" inc="0">Night</groundspeak:attribute></groundspeak:attributes>\n')
    logs = ('<groundspeak:logs><groundspeak:log id="11"><groundspeak:date>2020-01-01T00:00:00Z</groundspeak:date>'
            '<groundspeak:type>Found it</groundspeak:type><groundspeak:finder id="1">Finder</groundspeak:finder>'
            '<groundspeak:text encoded="False">TFTC</groundspeak:text></groundspeak:log></groundspeak:logs>')
    s += cache_wpt("GC3CCC", 1.5, 103.5, "Gamma", cache_body("Gamma", short="Own short description", extra=attrs, logs=logs))
    s += ('<wpt lat="1.6" lon="103.6">\n<time>2023-09-07T00:00:00.000</time>\n<name>FJ3CCC</name>\n'
          '<cmt><![CDATA[bring a pen]]></cmt>\n<desc><![CDATA[Final]]></desc>\n<url><![CDATA[http://coord.info/GC3CCC]]></url>\n'
          '<urlname><![CDATA[Final]]></urlname>\n<sym>Final Location</sym>\n<type>Waypoint|Final Location</type>\n</wpt>\n')
    s += ('<wpt lat="1.4" lon="103.4">\n<name>P03CCC</name>\n<cmt></cmt>\n<desc>Parking</desc>\n'
          '<url>http://coord.info/GC3CCC</url>\n<sym>Parking Area</sym>\n<type>Waypoint|Parking Area</type>\n</wpt>\n')
    s += ('<wpt lat="0" lon="0">\n<name>S13CCC</name>\n<cmt>Stage text</cmt>\n<desc>Stage 1</desc>\n'
          '<url>http://coord.info/GC3CCC</url>\n<sym>Stages of a Multicache</sym>\n<type>Waypoint|Stages of a Multicache</type>\n</wpt>\n')
    return s + "</gpx>\n"


def cgeo_like():
    """c:geo export: gsak: + cgeo: extensions, GcNote, 'Original Coordinates' waypoint, name collision."""
    ns = f' xmlns:groundspeak="{GS_URI}" xmlns:gsak="{GSAK_URI}" xmlns:cgeo="{CGEO_URI}"'
    s = ('<?xml version=\'1.0\' encoding=\'UTF-8\' standalone=\'yes\' ?>\n'
         '<gpx version="1.0" creator="c:geo - http://www.cgeo.org/" xmlns="http://www.topografix.com/GPX/1/0"'
         f'{ns}>\n')
    ext = ('<gsak:wptExtension><gsak:FavPoints>5</gsak:FavPoints><gsak:GcNote>Personal note</gsak:GcNote>'
           '<gsak:Watch>false</gsak:Watch></gsak:wptExtension>\n<cgeo:cacheExtension><cgeo:assignedEmoji>7</cgeo:assignedEmoji>'
           '</cgeo:cacheExtension>\n')
    body = cache_body("Delta", cdata=False).replace(f' xmlns:groundspeak="{GS_URI}"', "")
    s += cache_wpt("GC4DDD", 51.5, 13.5, "Delta", body, ext=ext, cdata=False)
    s += ('<wpt lat="51.4" lon="13.4">\n<name>004DDD</name>\n<cmt></cmt>\n<desc>Original Coordinates</desc>\n'
          '<sym>Original Coordinates</sym>\n<type>Waypoint|Original Coordinates</type>\n'
          '<gsak:wptExtension><gsak:Parent>GC4DDD</gsak:Parent></gsak:wptExtension>\n</wpt>\n')
    # a second waypoint with the SAME name (c:geo numbers its waypoints 00, 01 ...)
    s += ('<wpt lat="51.3" lon="13.3">\n<name>004DDD</name>\n<cmt></cmt>\n<desc>Parking</desc>\n<sym>Parking Area</sym>\n'
          '<type>Waypoint|Parking Area</type>\n<gsak:wptExtension><gsak:Parent>GC4DDD</gsak:Parent>'
          '<gsak:Child_ByGSAK>true</gsak:Child_ByGSAK></gsak:wptExtension>\n<cgeo:userdefined>true</cgeo:userdefined>\n</wpt>\n')
    return s + "</gpx>\n"


def plain_garmin():
    return ('<?xml version="1.0"?>\n<gpx version="1.1" creator="Garmin Desktop App" xmlns="http://www.topografix.com/GPX/1/1">\n'
            '<wpt lat="48.5" lon="17.5"><name>GC5EEE</name><cmt>Note from cmt</cmt><desc>Epsilon</desc>'
            '<sym>Geocache</sym><type>Geocache|Multi-cache</type></wpt>\n</gpx>\n')


def write(tmp_path, name, content):
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return str(p)


@pytest.fixture
def geo(tmp_path):
    return {f: write(tmp_path, f"{f}.gpx", geodeep(f)) for f in GEODEEP}


# ---------------------------------------------------------------- helpers

def fx(text):
    """Note text compared the way the merge does it: entities resolved, whitespace collapsed."""
    for _ in range(3):
        new = html.unescape(text)
        if new == text:
            break
        text = new
    return re.sub(r"\s+", " ", text).strip()


def items(path):
    return {i.gccode: i for i in parse_gpx_file(path)}


def wpts(path):
    return ET.parse(path).getroot().findall(G + "wpt")


def by_name(path):
    return {w.findtext(G + "name"): w for w in wpts(path)}


def point(w):
    return (float(w.get("lat")), float(w.get("lon")))


def original_of(path, code):
    """Original coordinates stored in the file: LatBeforeCorrect (GSAK) or the cache waypoint itself (FULL)."""
    w = by_name(path)[code]
    ext = w.find(GSAK + "wptExtension")
    if ext is not None and ext.find(GSAK + "LatBeforeCorrect") is not None:
        return float(ext.findtext(GSAK + "LatBeforeCorrect")), float(ext.findtext(GSAK + "LonBeforeCorrect"))
    return point(w)


def canon(path):
    """Canonical text of every waypoint (prefix independent, whitespace stripped), sorted."""
    out = []
    for w in wpts(path):
        ET.indent(w, space="")
        c = ET.canonicalize(ET.tostring(w, encoding="unicode"), strip_text=True)
        out.append(re.sub(r' xmlns(:\w+)?="[^"]*"', "", c))
    return sorted(out)


# ---------------------------------------------------------------- detection

def test_formats_and_labels():
    assert FORMATS == GEODEEP + ("cachly",)
    assert FORMAT_LABELS == {"full": "FULL", "uni": "UNI", "garmin": "Garmin", "geoget": "GeoGet", "gsak": "GSAK",
                             "cachly": "Cachly"}


def test_detect_geodeep_flavours(geo):
    for fmt, path in geo.items():
        assert detect_format(path) == fmt


def test_detect_other_sources(tmp_path):
    assert detect_format(write(tmp_path, "pq.gpx", pq_like())) == "full"          # genuine Pocket Query
    assert detect_format(write(tmp_path, "cgeo.gpx", cgeo_like())) == "gsak"      # gsak namespace
    assert detect_format(write(tmp_path, "g.gpx", plain_garmin())) == "garmin"    # no groundspeak:cache
    assert detect_format(write(tmp_path, "gs.gpx", head("x", creator="GSAK") + "</gpx>")) == "gsak"
    assert detect_format(write(tmp_path, "plain.gpx", '<gpx><wpt lat="1" lon="2"><name>GC1</name></wpt></gpx>')) == "full"


def test_detect_never_raises(tmp_path):
    assert detect_format(str(tmp_path / "missing.gpx")) == "full"
    assert detect_format(write(tmp_path, "bad.gpx", "<gpx><wpt")) == "full"
    assert detect_format(write(tmp_path, "empty.gpx", "")) == "full"


def test_most_common_format(geo, tmp_path):
    assert most_common_format([]) == "full"
    assert most_common_format([geo["gsak"], geo["gsak"], geo["uni"]]) == "gsak"
    assert most_common_format([geo["geoget"], geo["geoget"], geo["full"]]) == "geoget"
    assert most_common_format([geo["garmin"], geo["gsak"]]) == "garmin"        # tie -> order of FORMATS
    assert most_common_format([geo["gsak"], geo["uni"]]) == "uni"
    assert most_common_format([str(tmp_path / "missing.gpx")]) == "full"


# ---------------------------------------------------------------- same flavour: verbatim, no warnings

@pytest.mark.parametrize("fmt", GEODEEP)
def test_same_flavour_is_verbatim_and_silent(geo, tmp_path, fmt):
    out = str(tmp_path / "out.gpx")
    res = merge_gpx_files([geo[fmt]], out, fmt)
    assert isinstance(res, MergeResult) and res.warnings == [] and res.skipped_files == []
    assert res.converted_files == 0 and res.waypoints_written == 2 and res.fmt == fmt
    assert canon(out) == canon(geo[fmt])
    assert detect_format(out) == fmt


def test_same_flavour_pocket_query_and_cgeo_are_verbatim(tmp_path):
    for name, text, fmt in (("pq", pq_like(), "full"), ("cgeo", cgeo_like(), "gsak")):
        src = write(tmp_path, f"{name}.gpx", text)
        out = str(tmp_path / f"{name}_out.gpx")
        res = merge_gpx_files([src], out, fmt)
        assert res.warnings == [] and canon(out) == canon(src)
        assert res.extra_waypoints == len(wpts(src)) - 1


def test_two_files_same_flavour(tmp_path):
    a = write(tmp_path, "a.gpx", geodeep("gsak"))
    b = write(tmp_path, "b.gpx", head("GSAK") + cache_wpt("GC9ZZZ", 40.5, 10.5, "Zeta", cache_body("Zeta")) + "</gpx>")
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([a, b], out, "gsak")
    assert (res.files, res.waypoints_written, res.duplicates, res.warnings) == (2, 3, 0, [])
    assert [w.findtext(G + "name") for w in wpts(out)] == ["GC1AAA", "GC2BBB", "GC9ZZZ"]


# ---------------------------------------------------------------- all flavours -> every flavour

@pytest.mark.parametrize("target", GEODEEP)
def test_five_flavours_into_each_flavour(geo, tmp_path, target):
    out = str(tmp_path / "sub" / f"out_{target}.gpx")
    res = merge_gpx_files(list(geo.values()), out, target)
    assert res.files == 5 and res.waypoints_written == 2 and res.duplicates == 2
    assert res.converted_files == 4 and res.skipped_files == []
    assert detect_format(out) == target

    got = items(out)
    assert set(got) == {"GC1AAA", "GC2BBB"}
    a, b = got["GC1AAA"], got["GC2BBB"]
    assert (a.lat, a.lon) == pytest.approx(A_F) and a.name == "Alpha" and a.cache_type == "Geocache|Unknown Cache"
    assert fx(a.note) == fx(A_NOTE)
    assert (b.lat, b.lon) == pytest.approx(B_POS) and b.note == "" and not b.is_modified_hint
    assert a.is_modified_hint == (target != "garmin")        # GARMIN stores the final as the plain position

    names = by_name(out)
    # the plain cache has no child and no extension in any flavour
    assert point(names["GC2BBB"]) == pytest.approx(B_POS)
    assert "FZ2BBB" not in names and names["GC2BBB"].find(GSAK + "wptExtension") is None
    # structure of cache A per flavour
    if target in ("full", "uni", "geoget"):
        assert point(names["FZ1AAA"]) == pytest.approx(A_F)
        assert fx(names["FZ1AAA"].findtext(G + "cmt")) == fx(A_NOTE)
        assert names["FZ1AAA"].findtext(G + "type") == "Waypoint|Final Location"
        assert names["FZ1AAA"].findtext(G + "url") == "https://geodeep.club/?get=detail_final&code=GC1AAA"
    else:
        assert "FZ1AAA" not in names
    if target == "full":
        assert point(names["GC1AAA"]) == pytest.approx(A_O)
    if target == "uni":
        assert point(names["GC1AAA"]) == pytest.approx(A_F)
    if target == "geoget":
        assert (names["GC1AAA"].get("lat"), names["GC1AAA"].get("lon")) == ("", "")
    if target == "garmin":
        sd = names["GC1AAA"].find(GS + "cache/" + GS + "short_description")
        assert sd.get("html") == "True" and fx(sd.text) == fx(A_NOTE)
    if target == "gsak":
        assert original_of(out, "GC1AAA") == pytest.approx(A_O)
        log = names["GC1AAA"].find(GS + "cache/" + GS + "logs/" + GS + "log")
        assert log.get("id") == "-2" and log.findtext(GS + "finder") == "GSAK" and log.findtext(GS + "type") == "Write note"
        assert fx(log.findtext(GS + "text")) == fx(A_NOTE)

    # information that cannot be stored is reported, nothing else
    if target in ("uni", "garmin", "geoget"):
        assert res.warnings == [f"Original coordinates of 1 caches cannot be stored in the {FORMAT_LABELS[target]} "
                                "flavour and were dropped"]
    else:
        assert res.warnings == []
    ET.parse(out)


def test_original_coordinates_survive_in_full_and_gsak(geo, tmp_path):
    for target in ("full", "gsak"):
        out = str(tmp_path / f"out_{target}.gpx")
        merge_gpx_files([geo["uni"], geo["garmin"], geo["geoget"], geo["gsak"]], out, target)   # only GSAK knows O
        assert original_of(out, "GC1AAA") == pytest.approx(A_O)


def test_union_takes_the_final_from_the_file_that_has_it(geo, tmp_path):
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([geo["garmin"], geo["geoget"]], out, "uni")        # F in both, O in none
    assert res.warnings == [] and items(out)["GC1AAA"].is_modified_hint


# ---------------------------------------------------------------- notes

def test_longest_note_wins_without_warning_when_it_contains_the_others(tmp_path):
    long_note = A_NOTE + "\nHistory of the final: 2024-08-18"
    a = write(tmp_path, "a.gpx", geodeep("full", a_note=long_note, with_b=False))
    b = write(tmp_path, "b.gpx", geodeep("uni", with_b=False))
    c = write(tmp_path, "c.gpx", geodeep("gsak", with_b=False))      # same text, single escaped
    for order in ([a, b, c], [c, b, a]):
        out = str(tmp_path / "o.gpx")
        res = merge_gpx_files(order, out, "uni")
        assert fx(items(out)["GC1AAA"].note) == fx(long_note) and res.warnings == [
            "Original coordinates of 1 caches cannot be stored in the UNI flavour and were dropped"]


def test_conflicting_notes_are_reported(tmp_path):
    a = write(tmp_path, "a.gpx", geodeep("full", a_note="First note that is longer", with_b=False))
    b = write(tmp_path, "b.gpx", geodeep("uni", a_note="Other", with_b=False))
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([a, b], out, "full")
    assert fx(items(out)["GC1AAA"].note) == "First note that is longer"
    assert res.warnings == ["The notes of 1 caches differed between files and neither contained the other; "
                            "the longer one was kept"]


def test_different_final_coordinates_are_reported(tmp_path):
    a = write(tmp_path, "a.gpx", geodeep("uni", with_b=False))
    b = write(tmp_path, "b.gpx", geodeep("uni", with_b=False).replace(str(A_F[0]), "50.9"))
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([a, b], out, "uni")
    assert items(out)["GC1AAA"].lat == pytest.approx(50.9)            # the later file wins
    assert any("different final coordinates" in w and w.startswith("1 caches") for w in res.warnings)


def test_a_garmin_note_marks_its_position_as_the_final(tmp_path):
    """A Garmin file has one waypoint per cache and keeps a note only for a cache with a final: the position IS the final,
    so the note is not lost when the file is written in a flavour that keeps it with a final waypoint."""
    src = write(tmp_path, "g.gpx", head("GARMIN") + cache_wpt("GC7GGG", 45.5, 12.5, "Gee", cache_body(
        "Gee", short="<![CDATA[Only a note]]>").replace('short_description html="False"', 'short_description html="True"'))
        + "</gpx>")
    for target in FORMATS:
        out = str(tmp_path / f"{target}.gpx")
        res = merge_gpx_files([src], out, target)
        it = items(out)["GC7GGG"]
        assert it.note == "Only a note" and it.lat == pytest.approx(45.5), target
        assert not any("note of" in w and "dropped" in w for w in res.warnings), target
    # without a note the cache is a plain one in every flavour
    plain = write(tmp_path, "p.gpx", head("GARMIN") + cache_wpt("GC8HHH", 45.5, 12.5, "Hache", cache_body("Hache")) + "</gpx>")
    out = str(tmp_path / "plain.gpx")
    res = merge_gpx_files([plain], out, "full")
    assert items(out)["GC8HHH"].note == "" and res.warnings == [] and "FZ8HHH" not in by_name(out)


def test_garmin_replaces_a_real_short_description(tmp_path):
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([write(tmp_path, "pq.gpx", pq_like())], out, "garmin")
    assert res.warnings and any(w.startswith("GARMIN keeps the note in the short description: 1 caches") for w in res.warnings)
    sd = by_name(out)["GC3CCC"].find(GS + "cache/" + GS + "short_description")
    assert sd.text == "bring a pen"
    # without a note the real short description stays
    plain = write(tmp_path, "plain.gpx", head("FULL") + cache_wpt("GC8HHH", 10.5, 11.5, "Hotel", cache_body(
        "Hotel", short="Real text")) + "</gpx>")
    res = merge_gpx_files([plain], out, "garmin")
    assert res.warnings == []
    assert by_name(out)["GC8HHH"].find(GS + "cache/" + GS + "short_description").text == "Real text"


def test_gsak_cannot_mark_a_correction_without_the_original(geo, tmp_path):
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([geo["uni"]], out, "gsak")
    assert res.warnings == ["1 caches have final coordinates but no known original ones; the GSAK flavour marks a "
                            "correction only together with the original coordinates, so they are stored as plain "
                            "coordinates"]
    assert items(out)["GC1AAA"].lat == pytest.approx(A_F[0])


# ---------------------------------------------------------------- Pocket Query (logs, attributes, additional waypoints)

@pytest.mark.parametrize("target", GEODEEP)
def test_pocket_query_into_each_flavour(tmp_path, target):
    src = write(tmp_path, "pq.gpx", pq_like())
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([src], out, target)
    names = by_name(out)
    cache = names["GC3CCC"].find(GS + "cache")
    # the Groundspeak data is kept in every flavour
    assert len(cache.findall(GS + "attributes/" + GS + "attribute")) == 2
    assert [l.get("id") for l in cache.findall(GS + "logs/" + GS + "log") if l.get("id") != "-2"] == ["11"]
    assert items(out)["GC3CCC"].lat == pytest.approx(1.6)            # the final wins for the parser
    # parking and the unknown stage survive in every flavour
    assert point(names["P03CCC"]) == (1.4, 103.4) and names["S13CCC"].findtext(G + "cmt") == "Stage text"
    if target == "full":
        assert res.warnings == [] and point(names["GC3CCC"]) == (1.5, 103.5) and "FJ3CCC" in names
    if target in ("uni", "geoget"):
        assert "FJ3CCC" in names                                      # the final keeps its own name and date
        assert names["FJ3CCC"].findtext(G + "time") == "2023-09-07T00:00:00.000"
    if target in ("garmin", "gsak"):
        assert "FJ3CCC" not in names
        assert any("final waypoints were not kept" in w for w in res.warnings)
    if target == "gsak":
        assert original_of(out, "GC3CCC") == pytest.approx((1.5, 103.5))
        assert items(out)["GC3CCC"].note == "bring a pen"
    assert res.extra_waypoints == len(wpts(out)) - 1


# ---------------------------------------------------------------- c:geo (gsak + cgeo extensions, Original Coordinates, name collision)

def test_cgeo_into_full_and_uni(tmp_path):
    src = write(tmp_path, "cgeo.gpx", cgeo_like())
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([src], out, "full")
    names = [w.findtext(G + "name") for w in wpts(out)]
    assert names == ["GC4DDD", "FZ4DDD", "004DDD"]                   # the Original Coordinates waypoint became O
    ws = wpts(out)
    assert point(ws[0]) == (51.4, 13.4) and point(ws[1]) == (51.5, 13.5)
    assert ws[1].findtext(G + "cmt").strip() == "Personal note"
    assert items(out)["GC4DDD"].lat == pytest.approx(51.5) and items(out)["GC4DDD"].note == "Personal note"
    assert ws[2].findtext(G + "desc") == "Parking"                      # the colliding name was NOT merged away
    assert res.warnings == [
        "GSAK/c:geo extension data (watch, premium, favourite points, emoji ...) of 1 caches is not part of the FULL "
        "flavour and was dropped",
        "GSAK/c:geo extension data of 1 additional waypoints is not part of the FULL flavour and was dropped"]
    assert b"cgeo" not in open(out, "rb").read() and b"gsak" not in open(out, "rb").read().replace(b"gsak.net", b"")
    res = merge_gpx_files([src], out, "uni")
    assert "Original coordinates of 1 caches cannot be stored in the UNI flavour and were dropped" in res.warnings


def test_cgeo_into_gsak_keeps_everything(tmp_path):
    src = write(tmp_path, "cgeo.gpx", cgeo_like())
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([src], out, "gsak")
    text = open(out, encoding="utf-8").read()
    assert res.warnings == [] and "cgeo:assignedEmoji" in text and "gsak:GcNote" in text and 'xmlns:cgeo="' in text
    assert len(wpts(out)) == 3


def test_cgeo_merged_with_geodeep_gsak(tmp_path):
    a = write(tmp_path, "a.gpx", geodeep("gsak"))
    b = write(tmp_path, "b.gpx", cgeo_like())
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([a, b], out, "gsak")
    assert res.warnings == [] and res.waypoints_written == 3 and res.duplicates == 0
    assert set(items(out)) == {"GC1AAA", "GC2BBB", "GC4DDD"}


# ---------------------------------------------------------------- additional waypoints, duplicates, order

def test_additional_waypoints_are_deduplicated_across_files_only(tmp_path):
    pq = write(tmp_path, "pq.gpx", pq_like())
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([pq, pq], out, "full")
    assert (res.waypoints_written, res.extra_waypoints, res.duplicates, res.warnings) == (1, 3, 1, [])
    assert len(wpts(out)) == 4


def test_orphan_waypoints_are_kept(tmp_path):
    src = write(tmp_path, "o.gpx", head("FULL") + cache_wpt("GC1AAA", 1.1, 2.2, "A", cache_body("A"))
                + '<wpt lat="5" lon="6"><name>Home</name><type>Waypoint</type></wpt></gpx>')
    out = str(tmp_path / "out.gpx")
    res = merge_gpx_files([src], out, "uni")
    assert res.extra_waypoints == 1 and [w.findtext(G + "name") for w in wpts(out)] == ["GC1AAA", "Home"]


def test_order_of_first_appearance_and_children_follow_their_cache(tmp_path):
    a = write(tmp_path, "a.gpx", head("FULL") + cache_wpt("GC3CCC", 1, 1, "c", cache_body("c"))
              + cache_wpt("GC1AAA", 2, 2, "a", cache_body("a")) + "</gpx>")
    b = write(tmp_path, "b.gpx", geodeep("full"))
    out = str(tmp_path / "o.gpx")
    merge_gpx_files([a, b], out, "full")
    assert [w.findtext(G + "name") for w in wpts(out)] == ["GC3CCC", "GC1AAA", "FZ1AAA", "GC2BBB"]


def test_plain_garmin_file_is_converted(tmp_path):
    src = write(tmp_path, "g.gpx", plain_garmin())
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([src], out, "gsak")
    it = items(out)["GC5EEE"]
    assert (it.lat, it.lon, it.name, it.note) == (48.5, 17.5, "Epsilon", "Note from cmt")
    assert ET.parse(out).getroot().tag == G + "gpx" and res.converted_files == 1      # GPX 1.1 input -> 1.0 output
    merge_gpx_files([src], out, "garmin")
    assert by_name(out)["GC5EEE"].findtext(G + "cmt") == "Note from cmt"


def test_merge_is_idempotent(geo, tmp_path):
    for target in GEODEEP:
        once = str(tmp_path / f"once_{target}.gpx")
        twice = str(tmp_path / f"twice_{target}.gpx")
        merge_gpx_files(list(geo.values()), once, target)
        res = merge_gpx_files([once], twice, target)
        assert res.warnings == [] and canon(once) == canon(twice)


# ---------------------------------------------------------------- output file

def test_header_has_nothing_personal_and_names_the_flavour(geo, tmp_path):
    out = str(tmp_path / "Merged.gpx")
    merge_gpx_files([geo["full"], geo["uni"]], out, "gsak")
    text = open(out, encoding="utf-8").read()
    assert text.startswith("<?xml") and "someone@example.invalid" not in text and "Account ID" not in text
    root = ET.parse(out).getroot()
    assert root.get("version") == "1.0" and root.findtext(G + "author") == "GC Autologger merge (GSAK)"
    assert root.findtext(G + "name") == "Merged" and root.findtext(G + "time").endswith("Z")
    b = root.find(G + "bounds")
    assert float(b.get("minlat")) == 49.0 and float(b.get("maxlon")) == 15.0
    assert 'xmlns="http://www.topografix.com/GPX/1/0"' in text and 'xmlns:groundspeak="' in text
    assert "xmlns:gsak=" in text and "ns0:" not in text


def test_namespaces_prefixes_survive(tmp_path):
    out = str(tmp_path / "o.gpx")
    merge_gpx_files([write(tmp_path, "c.gpx", cgeo_like())], out, "gsak")
    text = open(out, encoding="utf-8").read()
    for prefix in ("groundspeak", "gsak", "cgeo"):
        assert f"xmlns:{prefix}=" in text
    assert "ns0" not in text and "ns1" not in text
    # the default-namespace registration of the writer does not leak into later ET use
    assert ET.tostring(ET.Element("{http://www.topografix.com/GPX/1/0}gpx")).startswith(b"<ns")


# ---------------------------------------------------------------- errors / robustness / safety

def test_malformed_file_is_skipped_with_a_reason(geo, tmp_path):
    bad = write(tmp_path, "bad.gpx", head("FULL") + "<wpt lat='1' lon='2'><name>GC7GGG</name><desc>Tom & Jerry</desc></wpt>")
    out = str(tmp_path / "o.gpx")
    messages = []
    res = merge_gpx_files([bad, geo["full"]], out, "full", log=lambda msg, level: messages.append((level, msg)))
    assert res.files == 1 and [p for p, _ in res.skipped_files] == [bad] and res.skipped_files[0][1]
    assert [l for l, _ in messages].count("warning") == 1 and messages[-1][0] == "success"


def test_bare_ampersand_is_repaired(tmp_path):
    src = write(tmp_path, "amp.gpx", head("FULL") + cache_wpt("GC7GGG", 48.1, 11.1, "Tom & Jerry", cache_body(
        "Tom & Jerry", cdata=False), cdata=False) + "</gpx>")
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([src], out, "full")
    assert res.files == 1 and res.skipped_files == [] and items(out)["GC7GGG"].name == "Tom & Jerry"


def test_missing_and_empty_files_are_skipped(geo, tmp_path):
    empty = write(tmp_path, "empty.gpx", head("FULL") + "</gpx>")
    missing = str(tmp_path / "missing.gpx")
    res = merge_gpx_files([missing, empty, geo["full"]], str(tmp_path / "o.gpx"), "full")
    assert res.files == 1 and {p for p, _ in res.skipped_files} == {missing, empty}
    assert all(reason for _, reason in res.skipped_files)


def test_warnings_are_logged_as_warning(geo, tmp_path):
    messages = []
    res = merge_gpx_files([geo["full"]], str(tmp_path / "o.gpx"), "uni", log=lambda m, l: messages.append((l, m)))
    assert res.warnings and [m for l, m in messages if l == "warning"] == res.warnings


def test_refuses_to_overwrite_an_input_file(geo, tmp_path):
    src = geo["full"]
    before = open(src, encoding="utf-8").read()
    with pytest.raises(ValueError, match="overwrite"):
        merge_gpx_files([geo["uni"], src], src, "full")
    alias = os.path.join(os.path.dirname(src), ".", os.path.basename(src))
    with pytest.raises(ValueError, match="overwrite"):
        merge_gpx_files([src], alias, "gsak")
    assert open(src, encoding="utf-8").read() == before


def test_no_waypoints_raises_and_writes_nothing(tmp_path):
    empty = write(tmp_path, "empty.gpx", head("FULL") + "</gpx>")
    out = tmp_path / "out.gpx"
    with pytest.raises(ValueError, match="No waypoints"):
        merge_gpx_files([empty, str(tmp_path / "missing.gpx")], str(out), "full")
    with pytest.raises(ValueError, match="No waypoints"):
        merge_gpx_files([], str(out), "full")
    assert not out.exists()


def test_unknown_format_raises(geo, tmp_path):
    for bad in ("nope", "pocket_query", "plain"):
        with pytest.raises(ValueError, match="format"):
            merge_gpx_files([geo["full"]], str(tmp_path / "o.gpx"), bad)


def test_output_folder_is_created_and_no_temp_file_is_left(geo, tmp_path):
    out_dir = tmp_path / "a" / "b" / "c"
    out = out_dir / "merged.gpx"
    merge_gpx_files(list(geo.values()), str(out), "garmin")
    assert out.is_file() and os.listdir(out_dir) == ["merged.gpx"]
    merge_gpx_files([geo["full"]], str(out), "full")                     # overwriting an earlier result
    assert os.listdir(out_dir) == ["merged.gpx"] and detect_format(str(out)) == "full"


def test_failed_write_leaves_no_temp_file_and_keeps_the_old_output(geo, tmp_path, monkeypatch):
    out = tmp_path / "out" / "merged.gpx"
    merge_gpx_files([geo["full"]], str(out), "full")
    old = out.read_text(encoding="utf-8")

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(gpx_merge.os, "replace", boom)
    with pytest.raises(OSError):
        merge_gpx_files(list(geo.values()), str(out), "uni")
    assert os.listdir(out.parent) == ["merged.gpx"] and out.read_text(encoding="utf-8") == old
    assert ET.tostring(ET.Element("{http://www.topografix.com/GPX/1/0}gpx")).startswith(b"<ns")


# ------------------------------------------------------------------ cache type filter

def _typed_gpx(tmp_path, name, items):
    body = "".join(
        f'<wpt lat="50.{i}" lon="14.{i}"><name>{code}</name><type>Geocache|{wtype}</type>'
        f'<groundspeak:cache xmlns:groundspeak="http://www.groundspeak.com/cache/1/0/1" id="{i}"><groundspeak:name>{code}</groundspeak:name>'
        f'<groundspeak:type>{gtype}</groundspeak:type></groundspeak:cache></wpt>'
        f'<wpt lat="50.{i}" lon="14.{i}"><name>PK{code[2:]}</name><type>Waypoint|Parking Area</type></wpt>'
        for i, (code, wtype, gtype) in enumerate(items, 1))
    path = tmp_path / name
    path.write_text('<?xml version="1.0"?><gpx version="1.0" creator="x" xmlns="http://www.topografix.com/GPX/1/0">' + body + "</gpx>")
    return str(path)


def test_cache_type_filter_leaves_out_types_with_their_waypoints(tmp_path):
    src = _typed_gpx(tmp_path, "in.gpx", [("GC1AAA", "Traditional Cache", "Traditional Cache"),
                                          ("GC2BBB", "Event Cache", "Event Cache"),
                                          ("GC3CCC", "Earthcache", "Earthcache")])
    out = str(tmp_path / "out.gpx")
    res = gpx_merge.merge_gpx_files([src], out, "full", excluded_types=["events", "earth"])
    text = open(out, encoding="utf-8").read()
    assert res.filtered_out == 2 and res.waypoints_written == 1
    assert "GC1AAA" in text and "GC2BBB" not in text and "GC3CCC" not in text
    assert "PK1AAA" in text and "PK2BBB" not in text and "PK3CCC" not in text     # the parking of a dropped cache goes too


def test_cache_type_filter_without_a_stated_type_keeps_the_cache(tmp_path):
    p = tmp_path / "plain.gpx"
    p.write_text('<?xml version="1.0"?><gpx version="1.1" creator="x" xmlns="http://www.topografix.com/GPX/1/1">'
                 '<wpt lat="50.1" lon="14.2"><name>GC1AAA</name></wpt></gpx>')
    res = gpx_merge.merge_gpx_files([str(p)], str(tmp_path / "o.gpx"), "full", excluded_types=["events"])
    assert res.waypoints_written == 1 and res.filtered_out == 0


def test_cache_type_filter_that_removes_everything_is_an_error(tmp_path):
    src = _typed_gpx(tmp_path, "in.gpx", [("GC2BBB", "Event Cache", "Event Cache")])
    with pytest.raises(ValueError):
        gpx_merge.merge_gpx_files([src], str(tmp_path / "o.gpx"), "full", excluded_types=["events"])
    assert not (tmp_path / "o.gpx").exists()


# ------------------------------------------------------------------ Cachly

CACHLY = '''\ufeff<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.0" creator="1" xmlns="http://www.topografix.com/GPX/1/0" xmlns:groundspeak="http://www.groundspeak.com/cache/1/0/1">
<wpt lat="50.5" lon="14.25">
<time>2026-01-01T10:00:00Z</time>
<name>GC1AAA</name>
<desc><![CDATA[FINAL (import)]]></desc>
<sym>Geocache</sym>
<type>Geocache|Multi-cache</type>
<groundspeak:cache id="11" available="True" archived="False">
<groundspeak:name><![CDATA[First]]></groundspeak:name>
<groundspeak:type>Multi-cache</groundspeak:type>
<groundspeak:short_description html="False"><![CDATA[
Vloženo: 2013-06-02
Poznámky :
Heslo: abc
]]></groundspeak:short_description>
</groundspeak:cache>
</wpt>
</gpx>
'''


def _cachly_file(tmp_path, name="c.gpx"):
    p = tmp_path / name
    p.write_text(CACHLY, encoding="utf-8")
    return str(p)


def test_cachly_file_is_detected(tmp_path):
    assert detect_format(_cachly_file(tmp_path)) == "cachly"
    assert "cachly" in FORMATS and FORMAT_LABELS["cachly"] == "Cachly"


def test_cachly_note_and_final_survive_in_every_format(tmp_path):
    src = _cachly_file(tmp_path)
    for fmt in FORMATS:
        out = str(tmp_path / f"o_{fmt}.gpx")
        res = merge_gpx_files([src], out, fmt)
        assert res.waypoints_written == 1
        back = str(tmp_path / f"b_{fmt}.gpx")
        merge_gpx_files([out], back, "cachly")
        text = open(back, encoding="utf-8").read()
        assert "Heslo: abc" in text and "FINAL (import)" in text and 'lat="50.5"' in text, fmt


def test_cachly_output_is_minimal_and_says_what_it_dropped(tmp_path):
    full = tmp_path / "full.gpx"
    full.write_text('<?xml version="1.0"?><gpx version="1.0" creator="x" xmlns="http://www.topografix.com/GPX/1/0" '
                    'xmlns:groundspeak="http://www.groundspeak.com/cache/1/0/1">'
                    '<wpt lat="50.1" lon="14.1"><name>GC1AAA</name><type>Geocache|Traditional Cache</type>'
                    '<groundspeak:cache id="5" available="True" archived="False"><groundspeak:name>N</groundspeak:name>'
                    '<groundspeak:type>Traditional Cache</groundspeak:type><groundspeak:difficulty>2</groundspeak:difficulty>'
                    '</groundspeak:cache></wpt>'
                    '<wpt lat="50.2" lon="14.2"><name>PK1AAA</name><type>Waypoint|Parking Area</type></wpt></gpx>')
    out = str(tmp_path / "o.gpx")
    res = merge_gpx_files([str(full)], out, "cachly")
    text = open(out, encoding="utf-8").read()
    assert "difficulty" not in text and "PK1AAA" not in text and "<author>" not in text
    assert len(res.warnings) == 2 and any("additional waypoints" in w for w in res.warnings)
    assert res.extra_waypoints == 0
