"""pytest plugin for the per-seed acceptance run: each test's outcome and nothing else, to $CINDERHAVEN_OUTCOMES.

A failure's text can hold a truth value and the seed run's files are public, so only pass, fail, xfail or skip leaves.
A seed0 or seed_independent test held back from another seed is written as "seed 0 only", so it is not mistaken for
one that did not run.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_seen: dict[str, str] = {}


def pytest_deselected(items):
    for item in items:
        held = item.get_closest_marker("seed0") or item.get_closest_marker("seed_independent")
        if held and item.get_closest_marker("acceptance") and not item.get_closest_marker("pages"):
            _seen[item.nodeid] = "seed 0 only"


def pytest_runtest_logreport(report):
    if hasattr(report, "wasxfail"):
        out = "xfailed" if report.skipped else "failed"  # an unexpected pass is a failure
    elif report.failed:
        out = "failed"
    elif report.skipped:
        out = "skipped"
    else:
        out = "passed"
    order = ("passed", "xfailed", "skipped", "failed")  # a test's worst phase is its outcome
    _seen[report.nodeid] = max(out, _seen.get(report.nodeid, "passed"), key=order.index)


def pytest_sessionfinish(session, exitstatus):
    Path(os.environ["CINDERHAVEN_OUTCOMES"]).write_text(json.dumps(_seen), encoding="utf-8")
