"""The per-seed acceptance run (tests/seed_runs.py): every acceptance test at every seed, the expected-red list applied."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

import seed_runs
from seed_runs import Gate, Outcome, SeedNotBuilt

GATES = [Gate("g", "hard", lambda s: Outcome(True))]


def judged(outcomes: dict[int, dict], seeds=None):
    rec = seed_runs.RunRecord(commit="c", seeds=list(seeds or outcomes), acceptance=outcomes)
    return seed_runs.acceptance_verdict(rec)


def test_all_passed_or_red_as_listed_passes():
    v = judged({0: {"a": "passed", "b": "xfailed"}, 1: {"a": "passed", "b": "xfailed"}})
    assert v["passed"] and v["expected_red"] == ["b"] and v["tests"] == 2


@pytest.mark.parametrize("outcome", ["failed", "skipped"])
def test_one_wrong_outcome_at_one_seed_fails_and_names_test_and_seed(outcome):
    v = judged({0: {"a": "passed"}, 7: {"a": outcome}})
    assert not v["passed"] and v["wrong"] == {"a": {outcome: [7]}}


def test_a_test_one_seed_did_not_run_fails():
    assert judged({0: {"a": "passed", "b": "passed"}, 1: {"a": "passed"}})["wrong"] == {"b": {"not run": [1]}}


def test_a_seed0_test_held_back_elsewhere_is_right_and_at_seed_0_is_wrong():
    assert judged({0: {"a": "passed"}, 1: {"a": "seed 0 only"}})["passed"]
    assert judged({0: {"a": "failed"}, 1: {"a": "seed 0 only"}})["wrong"] == {"a": {"failed": [0]}}
    assert judged({0: {"a": "seed 0 only"}})["wrong"] == {"a": {"not run": [0]}}


def test_the_plugin_names_a_held_back_seed0_test_and_no_other(tmp_path):
    (tmp_path / "test_p.py").write_text("import pytest
@pytest.mark.acceptance
@pytest.mark.seed0
def test_a(): pass
"
                                        "@pytest.mark.acceptance
def test_b(): pass
@pytest.mark.seed0
def test_c(): pass
"
                                        "def test_d(): pass
")
    (tmp_path / "pytest.ini").write_text("[pytest]
markers =
    acceptance: a
    seed0: s
")
    out = tmp_path / "o.json"
    env = {**os.environ, "CINDERHAVEN_OUTCOMES": str(out), "PYTHONPATH": str(seed_runs.ROOT / "tests")}
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "acceptance_outcomes", "-m", "acceptance and not seed0",
                    "test_p.py"], cwd=tmp_path, env=env, capture_output=True, timeout=120)
    got = {k.split("::")[1]: v for k, v in json.loads(out.read_text()).items()}
    assert got == {"test_a": "seed 0 only", "test_b": "passed"}


def test_a_seed_with_no_result_fails():
    v = judged({0: {"a": "passed"}}, seeds=[0, 9])
    assert not v["passed"] and v["seeds_not_run"] == [9]


def test_no_tests_at_all_fails():
    assert not judged({0: {}})["passed"] and not judged({}, seeds=[0])["passed"]


def refuse(guard):
    def rebuild(seed):
        raise SeedNotBuilt({"guard": guard})
    return rebuild


@pytest.mark.parametrize("guard,ran", [("dbt_tests", True), ("void_deletion", False)])
def test_a_seed_whose_models_built_is_tested_and_one_whose_did_not_is_not(guard, ran):
    entry = seed_runs.seed_entry(3, refuse(guard), GATES, accept=lambda s: {"a": "passed"})
    assert ("acceptance" in entry) is ran


def test_a_resumed_run_judges_the_saved_outcomes(tmp_path):
    p = tmp_path / "p.jsonl"
    first = seed_runs.run([0, 1], lambda s: None, GATES, p, accept=lambda s: {"a": "failed" if s else "passed"})
    again = seed_runs.run([0, 1], lambda s: pytest.fail("rebuilt"), GATES, p,
                          accept=lambda s: pytest.fail("rerun"))
    assert again.acceptance == first.acceptance == {0: {"a": "passed"}, 1: {"a": "failed"}}


def test_the_world_is_hashed_and_measured_before_any_acceptance_test_runs():
    order = []
    note = lambda what: lambda s: order.append(what) or {}  # noqa: E731
    seed_runs.seed_entry(0, lambda s: None, GATES, note("world"), note("measures"), accept=note("acceptance"))
    assert order == ["world", "measures", "acceptance"]


PLANTED = '''
import pytest
def test_ok(): pass
def test_bad(): assert 1 == 8675309
@pytest.fixture
def broken(): raise RuntimeError("8675309")
def test_setup(broken): pass
@pytest.fixture
def leaves():
    yield
    raise RuntimeError("8675309")
def test_teardown(leaves): pass
def test_skips(): pytest.skip("8675309")
@pytest.mark.xfail
def test_red(): assert False
@pytest.mark.xfail(strict=False)
def test_passes_anyway(): pass
'''


def test_the_plugin_writes_each_outcome_and_no_failure_text(tmp_path):
    (tmp_path / "test_p.py").write_text(PLANTED)
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    out = tmp_path / "o.json"
    env = {**os.environ, "CINDERHAVEN_OUTCOMES": str(out), "PYTHONPATH": str(seed_runs.ROOT / "tests")}
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "acceptance_outcomes", "test_p.py"], cwd=tmp_path,
                   env=env, capture_output=True, timeout=120)
    got = {k.split("::")[1]: v for k, v in json.loads(out.read_text()).items()}
    assert got == {"test_ok": "passed", "test_bad": "failed", "test_setup": "failed", "test_teardown": "failed",
                   "test_skips": "skipped", "test_red": "xfailed", "test_passes_anyway": "failed"}
    assert "8675309" not in out.read_text()


class _Ran:
    def __init__(self, code):
        self.returncode = code


@pytest.mark.parametrize("code,written", [(2, {}), (4, {}), (5, {}), (0, None), (0, {"a": "failed"}), (1, {"a": "passed"})])
def test_a_run_that_did_not_finish_or_contradicts_itself_stops(code, written, monkeypatch):
    import harness
    monkeypatch.setattr(harness, "harness_values", lambda: {})
    monkeypatch.setattr(harness, "guard", lambda v: None)
    monkeypatch.setattr(harness, "child_env", lambda v, s: {})

    def fake(cmd, **kw):
        if written is not None:
            with open(kw["env"]["CINDERHAVEN_OUTCOMES"], "w") as f:
                json.dump(written, f)
        return _Ran(code)
    monkeypatch.setattr(seed_runs.subprocess, "run", fake)
    with pytest.raises(RuntimeError):
        seed_runs._platform_acceptance(1)


def test_seed0_comparisons_run_at_seed_0_only(monkeypatch):
    import harness
    monkeypatch.setattr(harness, "harness_values", lambda: {})
    monkeypatch.setattr(harness, "guard", lambda v: None)
    monkeypatch.setattr(harness, "child_env", lambda v, s: {})
    seen = {}

    def fake(cmd, **kw):
        seen["marks"] = cmd[cmd.index("-m", 3) + 1]
        with open(kw["env"]["CINDERHAVEN_OUTCOMES"], "w") as f:
            json.dump({"a": "passed"}, f)
        return _Ran(0)
    monkeypatch.setattr(seed_runs.subprocess, "run", fake)
    for seed, held_back in ((0, False), (4, True)):
        seed_runs._platform_acceptance(seed)
        assert ("not seed0" in seen["marks"]) is held_back
