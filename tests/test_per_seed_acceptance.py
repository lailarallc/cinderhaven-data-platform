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


HELD_BACK = '''
import pytest
@pytest.mark.acceptance
@pytest.mark.seed0
def test_a(): pass
@pytest.mark.acceptance
def test_b(): pass
@pytest.mark.seed0
def test_c(): pass
def test_d(): pass
'''


def test_the_plugin_names_a_held_back_seed0_test_and_no_other(tmp_path):
    (tmp_path / "test_p.py").write_text(HELD_BACK)
    (tmp_path / "pytest.ini").write_text("[pytest]\nmarkers =\n    acceptance: a\n    seed0: s\n")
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
    """A child process that has already ended."""
    def __init__(self, code):
        self.returncode = code

    def wait(self): return self.returncode
    def poll(self): return self.returncode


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
    monkeypatch.setattr(seed_runs.subprocess, "Popen", fake)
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
    monkeypatch.setattr(seed_runs.subprocess, "Popen", fake)
    for seed, held_back in ((0, False), (4, True)):
        seed_runs._platform_acceptance(seed)
        assert ("not seed0" in seen["marks"]) is held_back


# ---------------------------------------------------------------- cross-seed gates red until a later unit
MISS = {"kind": "mean", "passed": False, "mean": 48.98984, "band": [43.78098, 47.54911], "n_seeds": 30}
SHOWS = "mean 48.9898 in 43.78098..47.54911"


def red(verdict, done=False, shows=SHOWS, gate="g"):
    rec = seed_runs.RunRecord(commit="c", seeds=[0], verdicts={"g": dict(verdict)})
    seed_runs.apply_red_gates(rec, {gate: {"unit": "U98", "shows": shows, "why": "w"}}, {"U98": {"done": done}})
    return rec.verdicts[gate]


def test_a_listed_gate_failing_in_its_exact_words_is_red_and_the_run_passes():
    v = red(MISS)
    assert v["passed"] and v["gate_failed"] and v["red_until"] == "U98"


@pytest.mark.parametrize("verdict,kw,says", [
    (MISS, {"shows": "mean 48.9899 in 43.78098..47.54911"}, "fails another way"),
    ({**MISS, "passed": True}, {}, "take it off"),
    (MISS, {"done": True}, "U98 is DONE"),
    ({**MISS, "n_seeds": 6}, {"done": True}, "U98 is DONE"),
    ({"kind": "mean", "passed": False, "error": "a seed recorded no statistic"}, {}, "no statistic"),
    (MISS, {"gate": "gone"}, "no such gate"),
])
def test_a_listed_gate_that_does_anything_else_fails_the_run(verdict, kw, says):
    v = red(verdict, **kw)
    assert not v["passed"] and says in v["why"]


@pytest.mark.parametrize("passed", [True, False])
def test_at_another_seed_count_a_listed_gate_is_printed_and_decides_nothing(passed):
    v = red({**MISS, "passed": passed, "n_seeds": 6})
    assert v["passed"] and v["gate_failed"] is not passed


#: The list as pinned (owner, 2026-12-18). Only ever remove a line; one joins by the owner's word alone.
#: dispute_recovery_blended came off 2026-12-19: it passed at 30 seeds. Three by the owner's word: Cinderhaven's own cuts
#: by window year, U11, which writes the data-defect cuts (2026-12-22).
#: Six by the owner's word: the retailers' score and the aggregate short-ship, until U11's cuts and over-shipping (2026-12-24).
RED_GATE_CEILING: dict[str, str] = {f"{g}_owed_u11[y{y}]": "U11" for y in (1, 2, 3)
                                    for g in ("a512_cinderhaven_reduction", "a518_scored_in_full", "a512_short_ship")}
#: The plant's stock beside the cash ledger's, U10's until the close (owner, 2026-12-24).
RED_GATE_CEILING |= {f"a912_{g}[y{y}]": "U10" for y in (2, 3) for g in ("finished_goods", "q4_build")}
#: 2023's holiday build, with Costco at 130 clubs; that one entry only (owner, 2026-12-26). All three q4_build lines go at the close, with A9.12.
RED_GATE_CEILING["a912_q4_build[y1]"] = "U10"


def test_the_red_gate_list_never_gains_a_gate_or_changes_a_unit_and_names_real_gates():
    listed, units = seed_runs.red_gates()
    assert {g: e["unit"] for g, e in listed.items() if RED_GATE_CEILING.get(g) != e["unit"]} == {}
    assert all(set(e) == {"unit", "shows", "why"} and all(e.values()) and e["unit"] in units for e in listed.values())
    assert set(listed) <= {g.name for g in seed_runs._platform_gates()}


# ---------------------------------------------------------------- a retest merged into a finished run (tests/retest.py)
F = "tests/acceptance/test_new.py"
LISTED = {f"{F}::red": {"unit": "U98", "shows": "x", "why": "y"}}


def retest(**change):
    done = {s: {"seed": s, "world": {"t": s}, "measures": {"m": 1}, "acceptance": {"a": "passed", "old": "failed"}} for s in (0, 1)}
    head = {"files": [F], "replaces": ["old"], "listed": LISTED}
    new = [{"seed": s, "world": {"t": s}, "measures": {"n": 2}, "acceptance": {f"{F}::red": "xfailed"}} for s in (0, 1)]
    kw = {"listed": LISTED, "suite": {"a", f"{F}::red"}, "new": new, **change}
    seed_runs.merge_retest(done, [head, *kw["new"]], kw["listed"], kw["suite"], kw.get("no_world"))
    return done


def test_a_new_test_that_reads_no_world_counts_at_seed_0_alone():
    done = retest(suite={"a", "n", f"{F}::red"}, no_world={"n": "failed"})
    assert [done[s]["acceptance"]["n"] for s in (0, 1)] == ["failed", "seed 0 only"]
    assert judged({s: e["acceptance"] for s, e in done.items()})["wrong"] == {"n": {"failed": [0]}}


def test_a_retest_replaces_only_the_named_test_and_keeps_the_rest():
    done = retest()
    assert all(e["acceptance"] == {"a": "passed", f"{F}::red": "xfailed"} and e["measures"] == {"m": 1, "n": 2} for e in done.values())


def test_a_gate_added_since_the_run_arrives_with_the_retest_and_an_undeclared_one_is_refused():
    def merge(gates, held):
        done = {0: {"seed": 0, "world": 1, "measures": {}, "acceptance": {}, "outcomes": held}}
        head = {"files": [], "replaces": [], "listed": {}, "gates": gates}
        seed_runs.merge_retest(done, [head, {"seed": 0, "world": 1, "measures": {}, "acceptance": {}, "outcomes": {"g": 2}}], {}, set())
        return done[0]["outcomes"]
    assert merge(["g"], {"old": 1}) == {"old": 1, "g": 2}
    for gates, held in (([], {"old": 1}), (["g", "h"], {"old": 1}), (["g"], {"g": 1})):
        with pytest.raises(ValueError, match="gates are not the ones"):
            merge(gates, held)


@pytest.mark.parametrize("change,says", [
    ({"new": [{"seed": 0, "world": {"t": 0}, "measures": {}, "acceptance": {}}]}, "not retested"),
    ({"new": [{"seed": s, "world": {"t": 9}, "measures": {}, "acceptance": {}} for s in (0, 1)]}, "another world"),
    ({"suite": {"a", "old", f"{F}::red"}}, "still in the suite"),
    ({"listed": {}}, "red list"),
    ({"suite": {"a", "b", f"{F}::red"}}, "today's acceptance tests"),
])
def test_a_retest_that_does_not_fit_the_run_is_refused(change, says):
    with pytest.raises(ValueError, match=says):
        retest(**change)
