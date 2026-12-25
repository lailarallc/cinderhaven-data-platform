"""pytest plugin for the per-seed acceptance run: each test's outcome and nothing else, to $CINDERHAVEN_OUTCOMES.

A failure's text can hold a truth value and the seed run's files are public, so only pass, fail, xfail or skip leaves,
but for one thing: a failed test that tests/public_failures.py finds cannot reach truth has its assertion message, cut
short, written to $CINDERHAVEN_FAILURES.
A seed0 or seed_independent test held back from another seed is written as "seed 0 only", so it is not mistaken for
one that did not run.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

import public_failures
from expected_red import WITHOUT

_seen: dict[str, str] = {}
_said: dict[str, str] = {}
WAIT_LIMIT_S = 1800


def pytest_deselected(items):
    for item in items:
        if item.get_closest_marker("pc_only") and os.environ.get("CINDERHAVEN_ON_GITHUB") == "1":
            _seen[item.nodeid] = "PC only"
            continue
        held = item.get_closest_marker("seed0") or item.get_closest_marker("seed_independent")
        if held and item.get_closest_marker("acceptance") and not item.get_closest_marker("pages"):
            _seen[item.nodeid] = "seed 0 only"


def pytest_collection_finish(session):
    """Collecting takes about 20 s, so a seed run collects early; with $CINDERHAVEN_WAIT_FOR set, no test starts until
    the run writes that file: the world hashed, saved and measured."""
    go = os.environ.get("CINDERHAVEN_WAIT_FOR")
    if not go:
        return
    give_up = time.time() + WAIT_LIMIT_S
    while not Path(go).exists():
        if time.time() > give_up or not Path(go).parent.exists():
            raise RuntimeError("the seed run never said go; no test ran")
        time.sleep(0.1)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    yield
    if (os.environ.get("CINDERHAVEN_FAILURES") and call.when == "call" and call.excinfo is not None
            and call.excinfo.type is AssertionError):
        said = public_failures.message(item.nodeid, item.config.rootpath, call.excinfo.exconly())
        if said:
            _said[item.nodeid] = said


def pytest_runtest_logreport(report):
    if judged := getattr(report, "judged", None):        # red or green, it is not this world's test (tests/expected_red.py)
        out = judged
    elif hasattr(report, "wasxfail"):
        out = "xfailed" if report.skipped else "failed"  # an unexpected pass is a failure
    elif report.failed:
        out = "failed"
    elif report.skipped:
        out = "skipped"
    else:
        out = "passed"
    order = ("passed", "xfailed", WITHOUT, "skipped", "failed")  # a test's worst phase is its outcome
    _seen[report.nodeid] = max(out, _seen.get(report.nodeid, "passed"), key=order.index)


def pytest_sessionfinish(session, exitstatus):
    Path(os.environ["CINDERHAVEN_OUTCOMES"]).write_text(json.dumps(_seen), encoding="utf-8")
    if os.environ.get("CINDERHAVEN_FAILURES"):
        said = {t: m for t, m in _said.items() if _seen.get(t) == "failed"}
        Path(os.environ["CINDERHAVEN_FAILURES"]).write_text(json.dumps(said), encoding="utf-8")
