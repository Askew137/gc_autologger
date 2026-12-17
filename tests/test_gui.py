"""GUI scenarios: each one builds the real app in its own process (own data folder, no network) and drives it."""
import glob
import json
import os
import subprocess
import sys

import pytest

from conftest import ROOT, write_config

SCENARIO_DIR = os.path.join(ROOT, "tests", "gui_scenarios")
SCENARIOS = sorted(os.path.basename(p) for p in glob.glob(os.path.join(SCENARIO_DIR, "[a-z]*.py")))


def have_display():
    try:
        import tkinter
        r = tkinter.Tk()
        r.destroy()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not have_display(), reason="no display available for Tk")


def run_script(args, home, env_extra=None, timeout=180):
    env = dict(os.environ, GC_AUTOLOGGER_HOME=str(home), PYTHONIOENCODING="utf-8", **(env_extra or {}))
    return subprocess.run([sys.executable] + args, cwd=ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def configure(home, language="en", theme="dark"):
    write_config(home, gui={"theme": theme, "color_theme": "blue", "language": language})


@pytest.mark.parametrize("scenario", [s for s in SCENARIOS if s != "language_walk.py" and s != "language_flow.py"])
def test_scenario(scenario, tmp_path):
    configure(tmp_path)
    r = run_script([os.path.join(SCENARIO_DIR, scenario)], tmp_path)
    assert r.returncode == 0, f"{scenario}\n{r.stdout}\n{r.stderr}"


@pytest.mark.parametrize("language", ["en", "cs", "de"])
@pytest.mark.parametrize("scenario", ["language_flow.py", "language_walk.py"])
def test_language_scenarios(scenario, language, tmp_path):
    configure(tmp_path, language=language)
    r = run_script([os.path.join(SCENARIO_DIR, scenario)], tmp_path)
    assert r.returncode == 0, f"{scenario} [{language}]\n{r.stdout}\n{r.stderr}"


@pytest.mark.parametrize("language,theme", [("en", "dark"), ("cs", "light"), ("de", "system")])
def test_app_starts_and_every_tab_opens(language, theme, tmp_path):
    """Same path as the built exe: main.py -> UltimateApp.run() -> mainloop, window must really appear (v2.0.0 bug)."""
    configure(tmp_path, language, theme)
    result_file = tmp_path / "selftest.json"
    r = run_script(["main.py"], tmp_path, {"GC_AUTOLOGGER_SELFTEST": str(result_file)}, timeout=120)
    assert result_file.exists(), f"no result file\n{r.stdout}\n{r.stderr}"
    result = json.loads(result_file.read_text(encoding="utf-8"))
    assert result["ok"], result
    assert r.returncode == 0, f"exit code {r.returncode}\n{r.stderr}"
    assert result["checks"]["language"] == language
