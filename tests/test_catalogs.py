"""Czech and German catalogs must cover every UI text and keep the {placeholders} intact."""
import ast
import glob
import os
import re

import pytest

from conftest import ROOT
from gui.locale import cs, de

EXTRA_KEYS = [  # texts that are built dynamically (looked up with tr(variable)), listed here so they stay covered
    "Dark", "Light", "System", "Off", "Send & log", "Send & edit", "Send & publish", "Send only", "Note", "AI", "Blank",
    "Found it", "Didn't find it", "Write note", "Needs maintenance", "Needs archive", "Create logs", "Edit logs",
    "Send drafts", "Delete logs", "[Keep original]", "low", "medium", "high", "Bulk logging", "Coordinates upload",
    "Bulk delete logs", "Bulk edit logs", "Ignore list", "Bulk send drafts", "Un-ignore list"]


def ui_keys():
    keys = set(EXTRA_KEYS)
    for path in sorted(glob.glob(os.path.join(ROOT, "gui", "*.py"))):
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr" and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                keys.add(node.args[0].value)
    return keys


def placeholders(s):
    return sorted(re.findall(r"\{[^{}]*\}", s))


@pytest.mark.parametrize("module", [cs, de], ids=["cs", "de"])
def test_catalog_is_complete(module):
    keys = ui_keys()
    assert len(keys) > 300
    missing = sorted(k for k in keys if k not in module.CATALOG)
    assert not missing, f"untranslated: {missing[:10]} ..."


@pytest.mark.parametrize("module", [cs, de], ids=["cs", "de"])
def test_placeholders_match(module):
    bad = [(k, v) for k, v in module.CATALOG.items() if placeholders(k) != placeholders(v)]
    assert not bad, bad[:5]


def test_help_topics_match_english():
    from gui.help import HELP_TEXTS
    assert set(cs.HELP) == set(HELP_TEXTS) == set(de.HELP)
