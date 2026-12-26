"""Archived caches (the GPX says archived="True") can be left out of the coordinate upload."""
import json
import os

from core.config import ConfigManager
from core.gpx_parser import parse_file, parse_gpx_file, omit_archived, _parse_gpx_fallback_regex
from operations.coordinate_uploader import CoordinateUploader

GPX = """<?xml version="1.0" encoding="UTF-8"?>
<gpx xmlns="http://www.topografix.com/GPX/1/0" version="1.0" creator="test">
<wpt lat="50.0" lon="14.0"><name>GC1AAAA</name><type>Geocache|Unknown Cache</type>
<groundspeak:cache id="1" available="True" archived="False" xmlns:groundspeak="http://www.groundspeak.com/cache/1/0/1">
<groundspeak:name>Active one</groundspeak:name></groundspeak:cache></wpt>
<wpt lat="50.1" lon="14.1"><name>GC2BBBB</name><type>Geocache|Unknown Cache</type>
<groundspeak:cache id="2" available="False" archived="True" xmlns:groundspeak="http://www.groundspeak.com/cache/1/0/1">
<groundspeak:name>Archived one</groundspeak:name></groundspeak:cache></wpt>
<wpt lat="50.2" lon="14.2"><name>GC3CCCC</name><type>Geocache|Unknown Cache</type>
<groundspeak:cache id="3" available="False" archived="False" xmlns:groundspeak="http://www.groundspeak.com/cache/1/0/1">
<groundspeak:name>Disabled, not archived</groundspeak:name></groundspeak:cache></wpt>
<wpt lat="50.3" lon="14.3"><name>GC4DDDD</name><type>Geocache|Unknown Cache</type></wpt>
</gpx>
"""


def test_parser_reads_the_archived_flag(tmp_path):
    f = tmp_path / "a.gpx"
    f.write_text(GPX, encoding="utf-8")
    flags = {i.gccode: i.archived for i in parse_file(str(f))}
    assert flags == {"GC1AAAA": False, "GC2BBBB": True, "GC3CCCC": False, "GC4DDDD": False}   # disabled is not archived
    kept, omitted = omit_archived(parse_file(str(f)))
    assert omitted == 1 and [i.gccode for i in kept] == ["GC1AAAA", "GC3CCCC", "GC4DDDD"]


def test_fallback_parser_reads_it_too(tmp_path):
    f = tmp_path / "broken.gpx"
    f.write_text(GPX.replace("Active one", "Tom & Jerry"), encoding="utf-8")      # unescaped & -> not valid XML
    assert {i.gccode: i.archived for i in _parse_gpx_fallback_regex(str(f))}["GC2BBBB"] is True


class Safety:
    min_delay = max_delay = 0.0
    is_paused = False
    is_cancelled = False

    def reset(self): pass
    def wait_before_next(self, *a, **k): return True


class Client:
    def __init__(self): self.uploaded = []
    def ensure_valid_session(self, force=False): return True
    def get_verification_token(self, *a, **k): return "t"
    def get_cache_user_status(self, code): return {"posted": (0.0, 0.0)}
    def upload_coordinates(self, code, lat, lon): self.uploaded.append(code); return True, "ok"
    def upload_personal_note(self, code, note): return True, "ok"


def test_uploader_leaves_archived_out_before_counting(tmp_path):
    f = tmp_path / "a.gpx"
    f.write_text(GPX, encoding="utf-8")
    items = parse_file(str(f))
    for i in items:
        i.no_final = False
    lines = []
    for skip, expected in ((True, ["GC1AAAA", "GC3CCCC", "GC4DDDD"]), (False, ["GC1AAAA", "GC2BBBB", "GC3CCCC", "GC4DDDD"])):
        c = Client()
        res = CoordinateUploader(c, Safety()).run(items, upload_notes=False, skip_archived=skip, on_log=lambda m, l: lines.append(m))
        assert c.uploaded == expected and res["total"] == len(expected)
    assert any("1 archived caches left out" in m for m in lines)


def test_setting_is_saved(home):
    mgr = ConfigManager()
    assert mgr.config.coords_skip_archived is False
    mgr.config.coords_skip_archived = True
    mgr.save()
    assert json.load(open(os.path.join(str(home), "config.json"), encoding="utf-8"))["coords_skip_archived"] is True
    assert ConfigManager().config.coords_skip_archived is True
