"""pytest plugin for the per-seed acceptance run: each test's outcome and nothing else, to $CINDERHAVEN_OUTCOMES.

A failure's text can hold a truth value and the seed run's files are public, so only pass, fail, xfail or skip leaves.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_seen: dict[str, str] = {}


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
