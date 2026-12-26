

def test_ui_scale_is_clamped_and_parsed():
    from core.config import clamp_ui_scale
    assert clamp_ui_scale("150 %") == 1.5 and clamp_ui_scale("1,25") == 1.25 and clamp_ui_scale(150) == 1.5
    assert clamp_ui_scale("x") == 1.0 and clamp_ui_scale(None) == 1.0 and clamp_ui_scale(9) == 3.0 and clamp_ui_scale(0.1) == 0.5


def test_whats_new_selects_the_versions_after_the_last_seen_one():
    from core.whats_new import notes_since, version_key, NOTES
    assert version_key("2.1.10") > version_key("2.1.9") and version_key("v2.0.5") == (2, 0, 5)
    fake = {"2.1.1": {"en": ["a"], "cs": ["b"]}, "2.1.0": {"en": ["c"]}, "2.0.5": {"en": ["d"]}, "3.0.0": {"en": ["future"]}}
    assert [v for v, _ in notes_since("2.0.5", "2.1.1", "en", fake)] == ["2.1.1", "2.1.0"]
    assert notes_since("2.1.1", "2.1.1", "en", fake) == []
    assert notes_since("", "2.1.1", "cs", fake) == [("2.1.1", ["b"])]            # an install from before the feature
    assert notes_since("2.0.5", "2.1.0", "cs", fake) == [("2.1.0", ["c"])]       # missing translation -> English
    assert all(NOTES[v]["en"] and NOTES[v]["cs"] for v in NOTES)


def test_note_escaped_twice_is_read_like_the_gsak_flavour():
    from core.gpx_parser import clean_note_text
    assert clean_note_text("183 =&gt; kalkulacka\nA &amp;&amp; B") == "183 => kalkulacka\nA && B"
    assert clean_note_text("plain => note") == "plain => note"


def test_two_finals_of_a_cache_are_not_lost(tmp_path):
    from core.gpx_parser import parse_gpx_file, extra_finals_text, format_coords_dm
    gpx = tmp_path / "two.gpx"
    gpx.write_text('''<?xml version="1.0"?><gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0">
<wpt lat="50.0" lon="14.0"><name>GC1AAAA</name><desc>Cache</desc><type>Geocache|Multi-cache</type></wpt>
<wpt lat="50.1" lon="14.1"><name>FN1AAAA</name><cmt>first, no comment wanted</cmt><type>Waypoint|Final Location</type><sym>Final Location</sym></wpt>
<wpt lat="50.2" lon="14.2"><name>FH1AAAA</name><cmt></cmt><type>Waypoint|Final Location</type><sym>Final Location</sym></wpt>
</gpx>''', encoding="utf-8")
    (item,) = parse_gpx_file(str(gpx))
    assert (item.lat, item.lon) == (50.2, 14.2)                       # nothing marks one as better: the last one
    assert item.extra_finals == [(50.1, 14.1, "first, no comment wanted")] and item.is_modified_hint
    assert extra_finals_text(item) == f"Final 2: {format_coords_dm(50.1, 14.1)} (first, no comment wanted)"
    assert format_coords_dm(50.681983, 14.025017) == "N 50° 40.919 E 014° 01.501"


def test_uploader_puts_the_other_finals_into_the_note():
    from core.gpx_parser import WaypointItem
    from operations.coordinate_uploader import CoordinateUploader

    class Safety:
        min_delay = max_delay = 0.0
        is_paused = is_cancelled = False
        def reset(self): pass
        def wait_before_next(self, *a, **k): return True

    class Client:
        def __init__(self): self.notes = []
        def ensure_valid_session(self, force=False): return True
        def get_verification_token(self, *a, **k): return "t"
        def get_cache_user_status(self, code): return {"posted": (0.0, 0.0)}
        def upload_coordinates(self, code, lat, lon): return True, "ok"
        def upload_personal_note(self, code, note): self.notes.append((code, note)); return True, "ok"

    item = WaypointItem("GC1AAAA", 50.1, 14.1, note="Vloženo: 2020-01-01", extra_finals=[(50.2, 14.2, "second")])
    c, lines = Client(), []
    CoordinateUploader(c, Safety()).run([item], upload_notes=True, on_log=lambda m, l: lines.append((m, l)))
    assert c.notes and c.notes[0][1].startswith("Vloženo: 2020-01-01\nFinal 2: N 50° 12.000 E 014° 12.000 (second)")
    c2 = Client()
    CoordinateUploader(c2, Safety()).run([item], upload_notes=False, upload_coords=True, on_log=lambda m, l: lines.append((m, l)))
    assert not c2.notes and any(l == "warning" and "only the main one" in m for m, l in lines)


def test_hidden_placeholder_and_duplicate_finals_are_no_extra_finals(tmp_path):
    from core.gpx_parser import parse_gpx_file
    gpx = tmp_path / "pq.gpx"
    gpx.write_text('''<?xml version="1.0"?><gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0">
<wpt lat="50.0" lon="14.0"><name>GC1AAAA</name><type>Geocache|Multi-cache</type></wpt>
<wpt lat="50.1" lon="14.1"><name>FH1AAAA</name><type>Waypoint|Final Location</type><sym>Final Location</sym></wpt>
<wpt lat="0" lon="0"><name>FN1AAAA</name><type>Waypoint|Final Location</type><sym>Final Location</sym></wpt>
<wpt lat="50.1000001" lon="14.1"><name>FJ1AAAA</name><type>Waypoint|Final Location</type><sym>Final Location</sym></wpt>
</gpx>''', encoding="utf-8")
    (item,) = parse_gpx_file(str(gpx))
    assert (item.lat, item.lon) == (50.1000001, 14.1) and item.extra_finals == []


def test_main_final_skips_old_and_bad_tries():
    from core.gpx_parser import WaypointItem, _pick_main_final
    mk = lambda note: WaypointItem("GC1", 1.0, 1.0, note=note)
    old, bad, ok, plain = mk("FinalOld"), mk("neprošla kontrola"), mk("{Kontrola 24.08.2022}\nhint"), mk("")
    assert _pick_main_final([old, bad, ok, plain]) is ok
    assert _pick_main_final([mk("FinalBad"), mk("7 segments code")]).note == "7 segments code"
    assert _pick_main_final([plain, old]) is plain
    assert _pick_main_final([mk("a"), mk("b")]).note == "b"                 # equal -> the last one


def test_no_method_of_the_app_is_defined_twice():
    """A second definition silently wins in Python: an old copy once overrode the new list-picker dialog."""
    import ast, os
    from conftest import ROOT
    with open(os.path.join(ROOT, "gui", "app.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "UltimateApp")
    names = [n.name for n in app.body if isinstance(n, ast.FunctionDef)]
    assert sorted({n for n in names if names.count(n) > 1}) == []


def test_gpx_merge_type_filter_is_saved_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("GC_AUTOLOGGER_HOME", str(tmp_path))
    from core.config import ConfigManager
    cm = ConfigManager()
    cm.config.gpx_merge.filters.set_group_excluded("events", True)
    cm.config.gpx_merge.output_path = "x.gpx"
    cm.save()
    again = ConfigManager()
    assert again.config.gpx_merge.filters.excluded_types == ["events"]
    assert again.config.gpx_merge.output_path == "x.gpx"


def test_every_gpx_merge_warning_is_translated():
    import os
    import re
    from conftest import ROOT
    from gui.locale import cs, de
    src = open(os.path.join(ROOT, "core", "gpx_merge.py"), encoding="utf-8").read()
    body = src[src.index("def _warnings"):src.index("# ------------------------------------------------------------------ merge")]
    templates = ["".join(re.findall(r'"([^"\n]*)"', m.group(1))) for m in re.finditer(r'add\("\w+",\s*((?:"[^"\n]*"\s*)+)\)', body)]
    assert len(templates) >= 10
    for t in templates:
        assert t in cs.CATALOG and t in de.CATALOG, t


def test_corrected_position_beats_other_final_waypoints(tmp_path):
    """c:geo: the cache was moved to the final by hand; a "Final" waypoint elsewhere is an older try, not what to upload."""
    from core.gpx_parser import parse_gpx_file
    f = tmp_path / "cgeo.gpx"
    f.write_text("""<gpx xmlns="http://www.topografix.com/GPX/1/0" xmlns:gsak="http://www.gsak.net/xmlv1/6">
<wpt lat="51.1" lon="13.1"><name>GC1AAAA</name><type>Geocache|Unknown Cache</type>
<gsak:wptExtension><gsak:GcNote>N 51° 18.000 E 013° 18.000</gsak:GcNote></gsak:wptExtension></wpt>
<wpt lat="51.0" lon="13.0"><name>001AAAA</name><type>Waypoint|Original Coordinates</type><gsak:wptExtension><gsak:Parent>GC1AAAA</gsak:Parent></gsak:wptExtension></wpt>
<wpt lat="51.2" lon="13.2"><name>011AAAA</name><cmt>try</cmt><type>Waypoint|Final Location</type></wpt>
<wpt lat="51.3" lon="13.3"><name>021AAAA</name><type>Waypoint|Final Location</type></wpt>
<wpt lat="51.0" lon="13.0"><name>031AAAA</name><type>Waypoint|Final Location</type></wpt></gpx>""", encoding="utf-8")
    item, = parse_gpx_file(str(f))
    assert (item.lat, item.lon) == (51.1, 13.1) and item.is_modified_hint
    assert item.extra_finals == [(51.2, 13.2, "try")]          # not the one the note has, not the original


def test_coordinates_are_found_in_notes():
    from core.gpx_parser import coords_in_text
    for text in ("N 50° 58.157 E 013° 34.696", "N50° 58,157 und E013° 34,696", "Finale: N50 58.157\xa0 E013 34.696!",
                 "50° 58,157 013° 34,696", "N 50° 58.157' E 013° 34.696'"):
        (lat, lon), = coords_in_text(text)
        assert abs(lat - 50.969283) < 1e-5 and abs(lon - 13.578267) < 1e-5, text
    assert coords_in_text("S 33° 51.000 W 151° 12.500")[0] == (-33.85, -(151 + 12.5 / 60))
    assert coords_in_text("A=1 B=2, 325 m in 12,5°") == [] and coords_in_text(None) == []


def test_only_caches_with_a_final_get_coordinates():
    from core.gpx_parser import WaypointItem
    from operations.coordinate_uploader import CoordinateUploader

    class Safety:
        min_delay = max_delay = 0.0
        is_paused = is_cancelled = False
        def reset(self): pass
        def wait_before_next(self, *a, **k): return True

    class Client:
        def __init__(self): self.coords, self.notes, self.asked = [], [], []
        def ensure_valid_session(self, force=False): return True
        def get_verification_token(self, *a, **k): return "t"
        def get_cache_user_status(self, code): self.asked.append(code); return {"is_coords_modified": code == "GC4"}
        def upload_coordinates(self, code, lat, lon): self.coords.append(code); return True, "ok"
        def upload_personal_note(self, code, note): self.notes.append(code); return True, "ok"

    items = [WaypointItem("GC1", 50.1, 14.1, original=(50.0, 14.0)), WaypointItem("GC2", 50.0, 14.0, no_final=True, note="A=1"),
             WaypointItem("GC3", 50.0, 14.0), WaypointItem("GC4", 50.1, 14.1, original=(50.0, 14.0)),
             WaypointItem("GC5", 50.0, 14.0, no_final=True)]
    for mode, coords, asked in ((CoordinateUploader.MODE_OVERWRITE_ALL, ["GC1", "GC3", "GC4"], []),
                                (CoordinateUploader.MODE_UNMODIFIED_ONLY, ["GC1", "GC3"], ["GC1", "GC2", "GC3", "GC4"])):
        c = Client()
        CoordinateUploader(c, Safety()).run(items, mode=mode, on_log=lambda m, l: None)
        assert (c.coords, c.notes, c.asked) == (coords, ["GC2"], asked)


def test_listing_page_gives_the_posted_and_the_corrected_coordinates():
    from core.client import GeocachingClient

    class Page:
        status_code = 200
        text = ('<span id="uxLatLon" class="x">N 50° 58.945 E 013° 32.335</span> {"isUserDefined":true,"newLatLng":[1,2],'
                '"oldLatLng":[3,4],"oldLatLngDisplay":"N 50° 59.000\' E 013° 33.000\'"}')

    c = GeocachingClient.__new__(GeocachingClient)
    c.session = type("S", (), {"get": lambda self, *a, **k: Page()})()
    st = c.get_cache_user_status("GC1AAAA")
    assert st["is_coords_modified"] and abs(st["current"][0] - (50 + 58.945 / 60)) < 1e-9 and abs(st["posted"][1] - 13.55) < 1e-9
    Page.text = Page.text.replace("true", "false")
    st = c.get_cache_user_status("GC1AAAA")
    assert st["is_coords_modified"] is False and st["posted"] == st["current"]
