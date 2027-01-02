"""pytest plugin: the expected-red list (owner, 2026-12-02). Loaded for every run by pytest.ini (`-p expected_red`).

`tests/acceptance/expected_red.json` names every acceptance test that fails today: its unit (the one that turns it
green) and `shows`, words its failure must print. A listed test that fails as listed is reported as an expected
failure (xfailed). Everything else fails the run:
- a red test that is not on the list;
- a listed test that fails another way: in setup, or without its `shows` words;
- a listed test still red once its unit reads DONE in vendor/realism/unit_status.json;
- a listed test that passes: it comes off the list in the change that made it pass;
- a listed test with a `switch`, still red once that switch is on in the code (`step` says which step it is);
- on a run over all of tests/, a listed name no test has.

With disaster 1's switch on, two more lists hold (ruling 20261225-1230, section 2 and condition 4). With it off neither is read:
- `expected_red_disaster_1.json`: tests red until a step of U11, by the rules above, empty since the last step (2026-12-31). `step` says which step; once `switch` is on, a red one fails.
- `judged_without_disaster_1.json`: {a test: its linked check}. The test is judged on the switch-off build, the one the prints are made from. Here it
  runs, and its outcome is WITHOUT whether red or green, never a pass; only an assertion counts, so one that breaks another way still fails. Its linked check,
  which reads this world with the disaster's rows set aside or put back, must be a test of the same run and is judged like any other.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tests" / "acceptance" / "expected_red.json"
STATUS = ROOT / "vendor" / "realism" / "unit_status.json"
WITH_DISASTER_1 = ROOT / "tests" / "acceptance" / "expected_red_disaster_1.json"
LINKED = ROOT / "tests" / "acceptance" / "judged_without_disaster_1.json"
WITHOUT = "judged without disaster 1"
#: Set by tests/seed_runs.py in a world of the switch-on code that has no disaster: it came back, or no size fits
NOT_HERE = "CINDERHAVEN_DISASTER_1_NOT_HERE"


def is_on(name: str, root: Path = ROOT) -> bool:
    """Whether `seed_module.SWITCH` is on in the code as it stands."""
    module, flag = name.split(".")
    found = re.findall(rf"(?m)^{flag} = (True|False)\b", (root / "generation" / f"{module}.py").read_text(encoding="utf-8"))
    if len(found) != 1:
        raise RuntimeError(f"{name} is not one plain True or False")
    return found[0] == "True"


def disaster_1_here() -> bool:
    return is_on("seed_case_pack.CASE_PACK_ON") and not os.environ.get(NOT_HERE)


def pytest_addoption(parser):
    parser.addoption("--expected-red", default=str(LIST), help="the expected-red list")
    parser.addoption("--unit-status", default=str(STATUS), help="which units are DONE")
    parser.addoption("--with-disaster-1", default=str(WITH_DISASTER_1), help="the tests red while disaster 1 waits for a step")
    parser.addoption("--judged-without-disaster-1", default=str(LINKED), help="the tests a linked check stands in for")


def pytest_configure(config):
    config.expected_red = json.loads(Path(config.getoption("expected_red")).read_text(encoding="utf-8"))
    config.unit_status = json.loads(Path(config.getoption("unit_status")).read_text(encoding="utf-8"))
    here, read = disaster_1_here(), lambda option: json.loads(Path(config.getoption(option)).read_text(encoding="utf-8"))
    config.linked = read("judged_without_disaster_1") if here else {}
    if here:
        more = read("with_disaster_1")
        if twice := sorted((more.keys() | config.linked.keys()) & config.expected_red.keys() | more.keys() & config.linked.keys()):
            raise pytest.UsageError(f"on two lists: {twice}")
        config.expected_red = {**config.expected_red, **more}


def verdict(entry: dict, done: bool, failed: bool, text: str) -> str | None:
    """None: the failure is the listed one. Otherwise, why a listed test fails the run."""
    unit = entry["unit"]
    if not failed:
        return f"on the expected-red list ({unit}) and passes: take it off the list"
    if done:
        return f"on the expected-red list, and {unit} is DONE: it must pass now"
    if entry.get("switch") and is_on(entry["switch"]):
        return f"on the list of tests red until a step, and {entry['step']} is on: it must pass now"
    if entry["shows"] not in text:
        return f"on the expected-red list ({unit}), but fails another way: its output does not show {entry['shows']!r}"
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if item.nodeid in item.config.linked and rep.when == "call" and not rep.skipped and (rep.passed or call.excinfo.type is AssertionError):
        rep.judged = WITHOUT
        rep.wasxfail = f"{WITHOUT}; here read by {item.config.linked[item.nodeid]}"
        rep.outcome = "passed" if rep.passed else "skipped"
        return
    entry = item.config.expected_red.get(item.nodeid)
    if entry is None or rep.when != "call" or rep.skipped:
        return
    why = verdict(entry, item.config.unit_status[entry["unit"]]["done"], rep.failed, str(rep.longrepr))
    if why is None:
        rep.outcome, rep.wasxfail = "skipped", f"red until {entry.get('step') or entry['unit']}"
    elif rep.failed:
        rep.longrepr = f"{rep.longrepr}\n\nexpected_red: {why}"
    else:
        rep.outcome, rep.longrepr = "failed", f"expected_red: {why}"


@pytest.hookimpl(tryfirst=True)  # before -m deselects
def pytest_collection_modifyitems(config, items):
    whole = any(p in LIST.parents for p in (Path(config.invocation_params.dir, a).resolve() for a in config.args))
    listed = {*config.expected_red, *config.linked, *config.linked.values()}
    gone = sorted(listed - {i.nodeid for i in items}) if whole else []
    if gone:
        raise pytest.UsageError(f"on the expected-red list, but no such test: {gone}")
