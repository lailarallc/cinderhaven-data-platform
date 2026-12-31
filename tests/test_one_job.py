"""tests/one_job.py: what 30 worlds with a disaster on may send, each refusal with its planted fault (rulings 20261226-1700 and 20261226-1800)."""
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

import ci_seeds
import one_job
import online_waits
import seed_runs
from seed_runs import Gate, Outcome

ROOT = Path(__file__).resolve().parent.parent
TEST = "tests/acceptance/test_a.py::test_b"
FILL, FIGURE = "a511_internal_fill", 0.7361924508
LEGS = {"why": "", "disaster 1": True}


def _gates():
    return [Gate(f"{FILL}[y{y}]", "mean", lambda s: Outcome(True, FIGURE), centre=95.0) for y in (1, 2, 3)] + [
        Gate("other", "mean", lambda s: Outcome(True, FIGURE), centre=1.0), Gate("whole_world", "hard", lambda s: Outcome(True))]


def _record(**more) -> seed_runs.RunRecord:
    """Two worlds as the lanes leave them: every figure in, one hard gate red in world 1, one test red in world 0."""
    gates = _gates()
    rec = seed_runs.RunRecord(commit="c", seeds=[0, 1], measurement=True)
    rec.outcomes = {g.name: [{"seed": s, "passed": not (s and g.kind == "hard"), "statistic": None if g.kind == "hard" else FIGURE + s} for s in (0, 1)] for g in gates}
    rec.worlds = {s: {"raw.stores": {"rows": 1234 + s, "hash": "a" * 32}} for s in (0, 1)}
    rec.measures = {s: {"band": {"2024": [FIGURE]}} for s in (0, 1)}
    rec.acceptance = {0: {TEST: "failed"}, 1: {TEST: "passed"}}
    rec.failures = {0: {TEST: f"AssertionError: {FIGURE}"}}
    rec.online_waits = {s: {online_waits.INSIDE: "yes", online_waits.OVER: "no"} for s in (0, 1)}
    rec.legs = {0: LEGS, 1: {**LEGS, "disaster 1": False}}
    rec.verdicts = {g.name: seed_runs.judge(g, rec.outcomes[g.name]) for g in gates}
    rec.verdicts["acceptance"] = seed_runs.acceptance_verdict(rec)
    for k, v in more.items():
        setattr(rec, k, v)
    return rec


def _sent(**more) -> dict:
    return one_job.check(one_job.gather(_record(**more), _gates()), _gates(), {TEST})


def test_names_words_one_hash_and_the_listed_means_leave_and_no_worlds_figure():
    said = "\n".join(one_job.lines(_sent()))
    assert "mean of 2 worlds, 1 with disaster 1: a511_internal_fill[y1] 1.2362" in said and "a511_internal_fill[y3] 1.2362" in said
    assert "gate failed: whole_world" in said and f"{TEST}: failed" in said and said.endswith(one_job.VERDICTS[2])
    assert f"{FILL}[y2]: fail" in said and not re.search(rf"\[y2\].*\d\.\d", said)          # 2024 in a word, never a figure
    assert said.count(f"  {online_waits.INSIDE}: yes") == said.count(f"  {online_waits.OVER}: no") == 2
    for hidden in ("0.736", "1.736", "1234", "raw.stores", "AssertionError", "a" * 32, "band"):
        assert hidden not in said, "a figure of one world is out"
    assert len(re.findall(r"world \d+: built [0-9a-f]{64}$", said, re.M)) == 2


@pytest.mark.parametrize("what, plant", [
    ("a world's own figure", lambda s: s["worlds"]["0"].update(statistic=FIGURE)),
    ("a world's row counts", lambda s: s["worlds"]["0"].update(hash={"raw.stores": 1234})),
    ("a 2024 mean", lambda s: s["means"].update({f"{FILL}[y2]": FIGURE})),
    ("a mean off the list", lambda s: s["means"].update(other=FIGURE)),
    ("a difference between arms", lambda s: s["means"].update({f"{FILL}[y1] less U10's": FIGURE})),
    ("a mean's band", lambda s: s["means"].update({f"{FILL}[y1]": [FIGURE, FIGURE]})),
    ("a measure by world", lambda s: s.update(measures={"0": FIGURE})),
    ("a gate's figure for its word", lambda s: s["gates"].update(other=f"mean {FIGURE}")),
    ("a test's message for its word", lambda s: s["worlds"]["0"]["tests not as expected"].update({TEST: f"failed: {FIGURE}"})),
    ("a test nobody ran", lambda s: s["worlds"]["0"]["tests not as expected"].update({f"{FIGURE}": "failed"})),
    ("a gate nobody has", lambda s: s["worlds"]["0"]["gates failed"].append(f"{FIGURE}")),
    ("how many orders waited", lambda s: s["worlds"]["0"]["online waits"].update({online_waits.INSIDE: 7})),
    ("which week they waited to", lambda s: s["worlds"]["0"]["online waits"].update({"until": "2025-01-04"})),
    ("one of the two words alone", lambda s: s["worlds"]["0"]["online waits"].pop(online_waits.OVER)),
    ("a figure for a count", lambda s: s.update(judged=FIGURE)),
    ("a figure in the verdict", lambda s: s.update(verdict=f"PASS {FIGURE}")),
])
def test_anything_off_the_list_is_refused_and_not_quoted(what, plant):
    sent = json.loads(json.dumps(_sent()))
    plant(sent)
    with pytest.raises(one_job.NotAllowed) as e:
        one_job.check(sent, _gates(), {TEST})
    assert "0.736" not in str(e.value), what


def test_the_list_holds_no_2024_cell_and_only_gates_the_run_has():
    assert len(one_job.MEANS) == 13 and not any("y2" in n for n in one_job.MEANS)
    assert one_job.MEANS <= {g.name for g in seed_runs._platform_gates()}


def _whole(monkeypatch, tmp_path, tier, run, planted=(*one_job.DISASTERS, "seed_lot_errors.LOT_ERRORS_ON")):
    said = []
    monkeypatch.setattr(ci_seeds.public_failures, "planted_on", lambda _root: list(planted))
    monkeypatch.setattr(ci_seeds, "refuse_stale", lambda *_: None)
    monkeypatch.setattr(ci_seeds, "refuse_a_leak", lambda *_: None)
    monkeypatch.setattr(seed_runs, "_platform_gates", _gates)
    return one_job.whole(tier, tmp_path / "private", run=run, say=said.append), "\n".join(said)


def test_what_a_seeder_prints_stays_on_the_runner(monkeypatch, tmp_path, capfd):
    def run(_tier, _private):
        print("the calendar moved 7 weeks")
        print("a warning with 7 weeks", file=sys.stderr)
        return _record()
    code, said = _whole(monkeypatch, tmp_path, "measure", run)
    assert code == 1 and said.endswith(one_job.VERDICTS[2]) and "7 weeks" not in said + "".join(capfd.readouterr())
    assert "7 weeks" in (tmp_path / "private" / "one_job.log").read_text(encoding="utf-8")


def test_a_timing_run_sends_its_length_and_nothing_else(monkeypatch, tmp_path, capfd):
    code, said = _whole(monkeypatch, tmp_path, "timing", lambda *_: _record())
    assert code == 0 and re.fullmatch(r"built and judged in 0 minutes; nothing of it is sent, and it judges nothing", said)
    assert "".join(capfd.readouterr()) == ""


def test_a_run_that_stops_says_where_and_never_the_message(monkeypatch, tmp_path):
    def stop(*_):
        raise ValueError("a row nobody may see")
    code, said = _whole(monkeypatch, tmp_path, "measure", stop)
    assert code == 1 and "ValueError" in said and "nobody" not in said


def test_a_leak_found_in_the_lines_stops_them_all(monkeypatch, tmp_path):
    def leak(*_):
        raise ci_seeds.NotPublic("a gate's name")
    said = []
    monkeypatch.setattr(ci_seeds.public_failures, "planted_on", lambda _root: [*one_job.DISASTERS, "seed_lot_errors.LOT_ERRORS_ON"])
    monkeypatch.setattr(ci_seeds, "refuse_stale", lambda *_: None)
    monkeypatch.setattr(ci_seeds, "refuse_a_leak", leak)
    monkeypatch.setattr(seed_runs, "_platform_gates", _gates)
    assert one_job.whole("close", tmp_path / "p", run=lambda *_: _record(), say=said.append) == 1
    assert said == ["stopped, nothing sent: a gate's name"]


OFF = "a512_fill_failure[y2]"


def _off_record():
    rec = _record()
    rec.verdicts[OFF] = {"kind": "mean", "passed": True, "mean": 1.2361924508, "band": [1.0, 2.0]}
    return rec


def test_with_both_disasters_off_the_means_of_its_own_list_leave_and_nothing_else(monkeypatch, tmp_path):
    code, said = _whole(monkeypatch, tmp_path, "measure", lambda *_: _off_record(), planted=("seed_lot_errors.LOT_ERRORS_ON",))
    first, *rest = said.splitlines()
    assert code == 0 and first.startswith("both disasters off: commit c, 2 worlds") and f"  mean of 2 worlds: {OFF} 1.2362" in rest
    for hidden in (FILL, "world 0", "world 1", "fail", "0.736", TEST, "whole_world"):
        assert hidden not in "\n".join(rest).replace(OFF, "").replace("a512_fill_failure", ""), hidden
    assert not re.search(r"[0-9a-f]{64}", said)


@pytest.mark.parametrize("key", [f"{FILL}[y1]", f"{FILL}[y2]", "a101_wholesale_invoiced[y3]", "order_season_slope[all]", "a401_operational_share[y1]", "a419_residual_share",
                                 "deduction_types[labels]", "Walmart 2025, built share, %", f"{OFF} world 0"])
def test_a_mean_off_the_second_list_is_refused(key):
    with pytest.raises(one_job.NotAllowed):
        one_job.check_off({"commit": "c", "judged": 2, "means": {key: FIGURE}})


@pytest.mark.parametrize("more", [{"worlds": {"0": {}}}, {"gates": {}}, {"hash": "a" * 64}])
def test_a_world_a_word_or_a_hash_is_refused_with_the_disasters_off(more):
    with pytest.raises(one_job.NotAllowed):
        one_job.check_off({"commit": "c", "judged": 2, "means": {}, **more})


def test_the_two_lists_share_no_key_and_name_only_gates_the_run_has():
    assert not one_job.MEANS & one_job.OFF_MEANS
    assert one_job.OFF_MEANS <= {g.name for g in seed_runs._platform_gates()}


@pytest.mark.parametrize("one", sorted(one_job.DISASTERS))
def test_one_disaster_without_the_other_is_refused_before_a_world_is_built(monkeypatch, tmp_path, one):
    code, said = _whole(monkeypatch, tmp_path, "measure", lambda *_: pytest.fail("a world was built"), planted=(one,))
    assert code == 1 and said == "stopped, nothing sent: one disaster without the other"


def test_a_build_without_the_misprints_is_refused(monkeypatch, tmp_path):
    code, said = _whole(monkeypatch, tmp_path, "measure", lambda *_: pytest.fail("a world was built"), planted=())
    assert code == 1 and said == "stopped, nothing sent: a build without the misprints"


def test_a_world_that_waits_on_the_owner_makes_it_a_rehearsal():
    import harness
    waits, small = ({1: harness.CALENDAR_WORDS[i]} for i in (1, 0))
    assert _sent(calendar=waits)["waits on the owner"] and not _sent(calendar=small)["waits on the owner"]


@pytest.mark.parametrize("on, refused", [("seed_case_pack.CASE_PACK_ON", True), ("seed_price_inversion.INVERSION_ON", True), ("seed_lot_errors.LOT_ERRORS_ON", False), ("", False)])
def test_the_lanes_refuse_a_build_with_a_disaster_on(monkeypatch, capsys, on, refused):
    """Every step of the lanes' workflow, before a world is built. The planted fault is the switch."""
    monkeypatch.setattr(ci_seeds.public_failures, "planted_on", lambda _root: [on] if on else [])
    ran = []
    for step in ("lane", "truth", "judge"):
        monkeypatch.setattr(ci_seeds, step, lambda *_a, step=step: ran.append(step) or 0)
    codes = [ci_seeds.main(argv) for argv in (["plan", "--tier", "measure"], ["lane", "--number", "1", "--seeds", "0", "--repeat", "false"],
                                              ["truth", "--tier", "close", "--folder", "."], ["judge", "--tier", "close", "--folder", "."])]
    assert (codes, ran) == (([1] * 4, []) if refused else ([0] * 4, ["lane", "truth", "judge"]))
    assert ("refused" in capsys.readouterr().err) == refused


def test_the_one_job_uploads_nothing_and_checks_the_calibration_first():
    job = yaml.safe_load((ROOT / ".github" / "workflows" / "seed-runs.yml").read_text(encoding="utf-8"))["jobs"]["whole"]
    assert not any("artifact" in s.get("uses", "") or "cache@" in s.get("uses", "") for s in job["steps"]) and job["timeout-minutes"] < 360
    runs = [s.get("run", "") for s in job["steps"]]
    assert ["calibrated" in r for r in runs].index(True) < ["ci_seeds.py whole" in r for r in runs].index(True)
