"""Cache type filters: every type id lands in the right group and every import / run path applies the filter."""
import pytest

from core.cache_types import CACHE_TYPE_GROUPS, classify, classify_any
from core.config import FilterConfig
from core.gpx_parser import parse_file


def only(*keys):
    f = FilterConfig()
    f.set_all_excluded(True)
    for k in keys:
        f.set_group_excluded(k, False)
    return f


MIXED = ([{"referenceCode": f"GCE{i}", "geocacheType": 137} for i in range(7)]
         + [{"referenceCode": f"GCT{i}", "geocacheType": 2} for i in range(5)]
         + [{"referenceCode": "GCM1", "geocacheType": 8}, {"referenceCode": "GCV1", "geocacheType": 4},
            {"referenceCode": "GCW1", "geocacheType": 11}, {"referenceCode": "GCX1", "geocacheType": 6}])
UNKNOWN = {"referenceCode": "GCU1", "geocacheType": 99999}      # a type the app has no group for


def codes(items):
    return [i["referenceCode"] for i in items]


def test_earth_only_keeps_exactly_the_earthcaches():
    assert codes(only("earth").filter_list_items(MIXED)) == [f"GCE{i}" for i in range(7)]


def test_nothing_excluded_keeps_everything():
    assert len(FilterConfig().filter_list_items(MIXED)) == len(MIXED)


def test_excluding_earth_removes_only_earthcaches_and_keeps_unknown_types():
    f = FilterConfig()
    f.set_group_excluded("earth", True)
    kept = codes(f.filter_list_items(MIXED + [UNKNOWN]))
    assert not any(c.startswith("GCE") for c in kept) and "GCU1" in kept and len(kept) == len(MIXED) + 1 - 7


def test_unknown_types_are_never_filtered_out():
    """Documented behaviour: a type without a group (e.g. Project A.P.E.) is kept even when only one group is lit."""
    assert codes(only("earth").filter_list_items([UNKNOWN])) == ["GCU1"]


def test_virtual_group_has_virtual_webcam_and_locationless():
    kept = codes(only("virtual").filter_list_items(MIXED))
    assert kept == ["GCV1", "GCW1"]


@pytest.mark.parametrize("raw", [137, "137", {"id": 137, "name": "EarthCache"}, {"name": "Earthcache"},
                                 "earthcache", "Geocache|Earthcache"])
def test_list_item_type_shapes(raw):
    items = [{"referenceCode": "GC1", "geocacheType": raw}, {"referenceCode": "GC2", "geocacheType": 2}]
    assert codes(only("earth").filter_list_items(items)) == ["GC1"]


def test_every_group_id_and_name_classifies_to_its_group():
    for g in CACHE_TYPE_GROUPS:
        for tid in g.type_ids:
            assert classify(tid) == g.key and classify(str(tid)) == g.key
        for kw in g.keywords:
            assert classify(kw) == g.key, (g.key, kw)
    assert classify_any(None, 137) == "earth" and classify_any(None, None) is None


def test_gpx_import_filters_by_the_type_in_the_file():
    items = parse_file("tests/data/sample.gpx")
    assert items
    for key in ("traditional", "earth", "mystery"):
        f = only(key)
        kept = [i for i in items if not f.is_excluded(i.cache_type)]
        assert all(classify_any(i.cache_type) in (key, None) for i in kept)
    assert len([i for i in items if not FilterConfig().is_excluded(i.cache_type)]) == len(items)


def test_filters_survive_a_config_round_trip():
    f = only("earth")
    again = FilterConfig.from_dict(f.to_dict())
    assert again.excluded_types == f.excluded_types


def test_coordinate_upload_has_its_own_filter(tmp_path):
    import json
    from core.config import ConfigManager
    cfg_file = tmp_path / "config.json"
    # config.json from before the coordinate filter existed: it starts with a copy of the shared filter
    cfg_file.write_text(json.dumps({"filters": {"excluded_types": ["earth", "events"]}}), encoding="utf-8")
    mgr = ConfigManager(str(tmp_path))
    assert mgr.config.coords_filters.excluded_types == ["earth", "events"]
    # from then on they are independent, and both are saved
    mgr.config.coords_filters.set_group_excluded("earth", False)
    mgr.config.filters.set_group_excluded("traditional", True)
    mgr.save()
    again = ConfigManager(str(tmp_path)).config
    assert again.coords_filters.excluded_types == ["events"]
    assert again.filters.excluded_types == ["traditional", "earth", "events"] or set(again.filters.excluded_types) == {"traditional", "earth", "events"}
