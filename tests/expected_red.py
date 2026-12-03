"""pytest plugin: the expected-red list (owner, 2026-12-02). Loaded for every run by pytest.ini (`-p expected_red`).

`tests/acceptance/expected_red.json` names every acceptance test that fails today: its unit (the one that turns it
green) and `shows`, words its failure must print. A listed test that fails as listed is reported as an expected
failure (xfailed). Everything else fails the run:
- a red test that is not on the list;
- a listed test that fails another way: in setup, or without its `shows` words;
- a listed test still red once its unit reads DONE in vendor/realism/unit_status.json;
- a listed test that passes: it comes off the list in the change that made it pass;
- on a run over all of tests/, a listed name no test has.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tests" / "acceptance" / "expected_red.json"
STATUS = ROOT / "vendor" / "realism" / "unit_status.json"


def pytest_addoption(parser):
    parser.addoption("--expected-red", default=str(LIST), help="the expected-red list")
    parser.addoption("--unit-status", default=str(STATUS), help="which units are DONE")


def pytest_configure(config):
    config.expected_red = json.loads(Path(config.getoption("expected_red")).read_text(encoding="utf-8"))
    config.unit_status = json.loads(Path(config.getoption("unit_status")).read_text(encoding="utf-8"))


def verdict(entry: dict, done: bool, failed: bool, text: str) -> str | None:
    """None: the failure is the listed one. Otherwise, why a listed test fails the run."""
    unit = entry["unit"]
    if not failed:
        return f"on the expected-red list ({unit}) and passes: take it off the list"
    if done:
        return f"on the expected-red list, and {unit} is DONE: it must pass now"
    if entry["shows"] not in text:
        return f"on the expected-red list ({unit}), but fails another way: its output does not show {entry['shows']!r}"
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    entry = item.config.expected_red.get(item.nodeid)
    if entry is None or rep.when != "call" or rep.skipped:
        return
    why = verdict(entry, item.config.unit_status[entry["unit"]]["done"], rep.failed, str(rep.longrepr))
    if why is None:
        rep.outcome, rep.wasxfail = "skipped", f"red until {entry['unit']}"
    elif rep.failed:
        rep.longrepr = f"{rep.longrepr}\n\nexpected_red: {why}"
    else:
        rep.outcome, rep.longrepr = "failed", f"expected_red: {why}"


@pytest.hookimpl(tryfirst=True)  # before -m deselects
def pytest_collection_modifyitems(config, items):
    whole = any(p in LIST.parents for p in (Path(config.invocation_params.dir, a).resolve() for a in config.args))
    gone = sorted(set(config.expected_red) - {i.nodeid for i in items}) if whole else []
    if gone:
        raise pytest.UsageError(f"on the expected-red list, but no such test: {gone}")
