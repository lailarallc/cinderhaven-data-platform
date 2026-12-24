"""pytest plugin for a public log: how each test ended and, for a failure, where and which exception type. Never the
message, a value, a source line or a parameter, any of which can hold an answer-key value. A failed test that cannot
reach the answer key (tests/public_failures.py) also has its message, cut short. Written to $CINDERHAVEN_WHERE as JSON."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import public_failures

_ended: dict[str, int] = {}
_failed: list[dict] = []
_kinds: dict[tuple[str, str], dict] = {}


def _test(nodeid: str) -> str:
    return nodeid.split("[")[0]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    yield
    if call.excinfo is None:
        return
    said = None
    if call.when == "call" and call.excinfo.type is AssertionError:
        said = public_failures.message(item.nodeid, item.config.rootpath, call.excinfo.exconly())
    _kinds[item.nodeid, call.when] = {"kind": call.excinfo.type.__name__, "said": said,
                                      "at": [f"{Path(str(e.path)).name}:{e.lineno + 1}" for e in call.excinfo.traceback
                                             if Path(str(e.path)).is_relative_to(item.config.rootpath)][-6:]}


def pytest_runtest_logreport(report):
    if hasattr(report, "wasxfail"):
        out = "xfailed" if report.skipped else "failed"     # an unexpected pass is a failure
    elif report.failed:
        out = "failed"
    elif report.skipped:
        out = "skipped"
    elif report.when == "call":
        out = "passed"
    else:
        return
    _ended[out] = _ended.get(out, 0) + 1
    if out in ("failed", "skipped"):
        _failed.append({"test": _test(report.nodeid), "when": report.when,
                        **_kinds.get((report.nodeid, report.when), {"kind": out, "at": [], "said": None})})


def pytest_collectreport(report):
    if report.failed:
        _ended["not collected"] = _ended.get("not collected", 0) + 1
        _failed.append({"test": _test(report.nodeid), "when": "collect", "kind": "not collected", "at": [], "said": None})


def pytest_sessionfinish(session, exitstatus):
    Path(os.environ["CINDERHAVEN_WHERE"]).write_text(json.dumps({"ended": _ended, "failed": _failed}), encoding="utf-8")
