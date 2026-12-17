"""
Shared test setup. Tests NEVER touch the real config.json / cookies and NEVER reach the network:
- every test gets its own empty data folder through GC_AUTOLOGGER_HOME (config without accounts, API keys or cookies),
- any attempt to send an HTTP request raises, so a test that forgets to fake the client cannot log in or change anything.
"""

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def base_config(**overrides) -> dict:
    """config.example.json without the fake accounts, update check and secrets."""
    with open(os.path.join(ROOT, "config.example.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["accounts"] = []
    cfg["updates"] = {"auto_check": False}
    cfg["default_answer_source"] = "note"
    cfg.setdefault("gui", {})["language"] = "en"
    cfg.update(overrides)
    return cfg


def write_config(home, **overrides) -> str:
    path = os.path.join(str(home), "config.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(base_config(**overrides), f, ensure_ascii=False)
    return path


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    import requests.adapters

    def refuse(self, request, *a, **k):
        raise RuntimeError(f"network access is blocked in tests: {request.method} {request.url}")
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", refuse)


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An isolated data folder with a harmless config.json."""
    import core.config
    monkeypatch.setenv("GC_AUTOLOGGER_HOME", str(tmp_path))
    monkeypatch.setattr(core.config, "_CACHED_BASE_DIR", None)
    write_config(tmp_path)
    from core import applog
    applog.reset()
    yield tmp_path
    applog.reset()
