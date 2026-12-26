"""No truth-derived value leaves a GitHub runner (owner, 2026-12-19): tests/ci_seeds.py and seed-runs.yml.

CANARY stands for a truth-derived value. It is planted everywhere one could sit, and looked for in every file and every
printed line that leaves.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import ci_seeds
import public_failures
import seed_runs
from seed_runs import Gate, Outcome

ROOT = Path(__file__).resolve().parent.parent
CANARY = 0.7361924508
WORKFLOW = ROOT / ".github" / "workflows" / "seed-runs.yml"
HASH = "a" * 32


def _gates(centre=CANARY):
    return [Gate("open", "mean", lambda s: Outcome(True, 1.5), centre=1.5),
            Gate("yes_or_no", "hard", lambda s: Outcome(True), reads_truth=True),
            Gate("spread", "mean", lambda s: Outcome(True, CANARY), centre=centre, reads_truth=True)]


def _entry(**more):
    return {"seed": 1, "commit": "c", "world": {"raw.stores": {"rows": 2, "hash": HASH}},
            "outcomes": {"open": {"seed": 1, "passed": True, "statistic": 1.5},
                         "yes_or_no": {"seed": 1, "passed": True, "statistic": None}},
            "measures": {"m": {"k": [1.0, None, 2]}}, "acceptance": {"tests/a.py::t": "passed"}, **more}


def test_a_lanes_line_passes_whole_when_nothing_in_it_is_truths():
    assert ci_seeds.public_entry(_entry(), _gates(), {"m"}) == _entry()


@pytest.mark.parametrize("planted", [
    {"outcomes": {"spread": {"seed": 1, "passed": True, "statistic": CANARY}}},
    {"outcomes": {"spread": {"seed": 1, "passed": True, "statistic": None}}},
    {"outcomes": {"yes_or_no": {"seed": 1, "passed": True, "statistic": CANARY}}},
    {"outcomes": {"open": {"seed": 1, "passed": True, "statistic": 1.0, "why": str(CANARY)}}},
    {"outcomes": {"open": {"seed": 1, "passed": True, "statistic": str(CANARY)}}},
    {"world": {"truth.outage_episodes": {"rows": 2, "hash": HASH}}},
    {"world": {"raw.stores": {"rows": 2, "hash": str(CANARY)}}},
    {"measures": {"outages": {"k": [CANARY]}}},
    {"measures": {"m": {"k": [str(CANARY)]}}},
    {"acceptance": {"tests/a.py::t": f"AssertionError: {CANARY}"}},
    {"not_built": {"guard": f"g{CANARY}"}},
    {"note": CANARY},
])
def test_a_truth_value_planted_in_a_lanes_line_stops_it_and_is_not_quoted(planted):
    with pytest.raises(ci_seeds.NotPublic) as e:
        ci_seeds.public_entry(_entry(**planted), _gates(), {"m"})
    assert str(CANARY) not in str(e.value)


PUBLIC_TEST = "tests/acceptance/test_generator_parity.py::test_wholesale_list_prices_by_sku_and_year_are_a3_04s"


def test_a_failed_public_tests_message_leaves_and_no_other(monkeypatch):
    monkeypatch.setattr(ci_seeds, "planted_on", list)
    ok = _entry(acceptance={PUBLIC_TEST: "failed"}, failures={PUBLIC_TEST: "AssertionError: WF 2023: 1.01 against 1.0"})
    assert ci_seeds.public_entry(ok, _gates(), {"m"}) == ok
    legs = {"why": None, "disaster 1": True, "Kroger": True, "Sprouts": False, "cuts": True, "Amazon": True, "a center passed over by the script's rule": False}
    for good in (legs, {**legs, "why": "cancels"}):
        assert ci_seeds.public_entry({**ok, "disaster_1": good}, _gates(), {"m"})["disaster_1"] == good
    for bad in ({**legs, "why": "because of 7"}, {**legs, "cuts": 3}, {**legs, "center": 2}):
        with pytest.raises(ci_seeds.NotPublic):
            ci_seeds.public_entry({**ok, "disaster_1": bad}, _gates(), {"m"})
    import harness
    for word in harness.CALENDAR_WORDS:
        assert ci_seeds.public_entry({**ok, "plant_calendar": word}, _gates(), {"m"})["plant_calendar"] == word
    with pytest.raises(ci_seeds.NotPublic):
        ci_seeds.public_entry({**ok, "plant_calendar": f"{harness.CALENDAR_WORDS[0]}: 2 of CB-001's"}, _gates(), {"m"})
    assert ci_seeds.public_refusal({"guard": "disaster_1", "why": "stores"}) == {"guard": "disaster_1", "why": "stores"}


def test_a_scan_world_that_comes_back_is_built_again_without_disaster_1_and_run_seed_0_stops(monkeypatch):
    import harness
    sys.path.append(str(ROOT / "generation"))
    import seed_case_pack as k
    import seed_config
    ran = []

    def build(modules, keys):
        ran.append(os.environ.get(harness.DISASTER_1_OFF))
        if not ran[-1]:
            raise k.ComesBack("stores")
    for name, stub in (("harness_values", dict), ("guard", lambda _v: None), ("apply_roles", lambda _v: None), ("dsn", lambda _v: "")):
        monkeypatch.setattr(harness, name, stub)
    monkeypatch.setattr(ci_seeds, "_run_modules", build)
    monkeypatch.setattr(ci_seeds, "_forget_the_seeders", lambda: ran.append("fresh"))
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv(harness.DISASTER_1_OFF, "jars")
    monkeypatch.setattr(seed_config, "RUN_SEED", 2600)                  # already used up
    ci_seeds._build_scan_world()
    assert ran == [None, "fresh", "stores"]
    ran.clear()
    monkeypatch.setattr(seed_config, "RUN_SEED", 0)
    with pytest.raises(k.ComesBack):
        ci_seeds._build_scan_world()
    assert ran == [None]
    truths = "tests/acceptance/test_r7_ledger.py::test_what_one_world_cannot_answer_yet_is_named"
    for acceptance, failures in (({truths: "failed"}, {truths: f"AssertionError: {CANARY}"}),
                                 ({PUBLIC_TEST: "passed"}, {PUBLIC_TEST: f"AssertionError: {CANARY}"}),
                                 ({PUBLIC_TEST: "failed"}, {PUBLIC_TEST: f"truth.outage_episodes {CANARY}"}),
                                 ({PUBLIC_TEST: "failed"}, {PUBLIC_TEST: f"two\nlines {CANARY}"}),
                                 ({PUBLIC_TEST: "failed"}, {PUBLIC_TEST: CANARY})):
        with pytest.raises(ci_seeds.NotPublic) as e:
            ci_seeds.public_entry(_entry(acceptance=acceptance, failures=failures), _gates(), {"m"})
        assert str(CANARY) not in str(e.value)


PLANTS = ["seed_case_pack.CASE_PACK_ON", "seed_price_inversion.INVERSION_ON", "seed_lot_errors.LOT_ERRORS_ON", "seed_over_ship.ON", "seed_error_injection.LEDGER_ON",
          "seed_assessment.UNDERBILL_ON", "seed_assessment.OVERAGE_FEE_ON", "seed_assessment.SHORT_DATED_ON", "seed_over_settlement.OVERSETTLE_ON",
          "seed_promo_calendar.MARKS_ON", "seed_trade_claims.CLAIMS_ON"]
NO_PLANT = {"seed_promo_response.RESPONSE_ON": "what shoppers buy on a promotion that ran as planned; it refuses to run without MARKS_ON, a plant",
            "seed_remittance_residual.RESIDUAL_ON": "how a payment's lines are lumped; every payment has it, and no row of it is an error's"}


def test_every_switch_is_a_plant_or_is_named_as_none():
    assert [f"{m}.{f}" for m, flags in public_failures.PLANTS.items() for f in flags] == PLANTS
    found = {f"{p.stem}.{f}" for p in (ci_seeds.ROOT / "generation").glob("seed_*.py")
             for f in re.findall(r"(?m)^((?:[A-Z_]+_)?ON) = (?:True|False)\b", p.read_text(encoding="utf-8"))}
    assert found == set(PLANTS) | set(NO_PLANT)


def _code(tmp_path, on: str = ""):
    """A checkout's generation/ with one switch on as a commit holds it: there is no diff to read."""
    (tmp_path / "generation").mkdir()
    for module, flags in public_failures.PLANTS.items():
        (tmp_path / "generation" / f"{module}.py").write_text("".join(f"{f} = {f'{module}.{f}' == on}   # said\n" for f in flags), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("on", PLANTS)
def test_no_message_reaches_a_lane_file_with_a_planted_switch_on(monkeypatch, tmp_path, on):
    failed = _entry(acceptance={PUBLIC_TEST: "failed"}, failures={PUBLIC_TEST: "AssertionError: a size and a count"})
    root = _code(tmp_path, on)
    assert public_failures.planted_on(root) == [on]
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: public_failures.planted_on(root))
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path / "public")
    monkeypatch.setattr(ci_seeds, "measure_names", lambda: {"m"})
    monkeypatch.setattr(seed_runs, "OUT_DIR", tmp_path)
    monkeypatch.setattr(seed_runs, "_platform_gates", _gates)
    monkeypatch.setattr(seed_runs, "database_lane", lambda *a: lambda seed, repeat: failed)
    monkeypatch.setattr("harness.harness_values", lambda: {"HARNESS_PG_PORT": "0"})
    monkeypatch.setenv("CINDERHAVEN_WORLD_CACHE_OFF", "1")
    monkeypatch.setenv(seed_runs.ON_GITHUB, "1")
    assert ci_seeds.lane(1, [1], False) == 0
    sent = (tmp_path / "public" / "lane-1.jsonl").read_text(encoding="utf-8")
    assert "a size and a count" not in sent and json.loads(sent)["acceptance"] == {PUBLIC_TEST: "failed"}


@pytest.mark.parametrize("on", ["", *PLANTS])
def test_no_message_reaches_record_json_or_the_verdict_with_a_planted_switch_on(monkeypatch, tmp_path, capsys, on):
    """The lanes' files hold one, as if a lane had let it by."""
    said = "AssertionError: a size and a count"
    (tmp_path / "lanes").mkdir()
    (tmp_path / "code").mkdir()
    root = _code(tmp_path / "code", on)
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: public_failures.planted_on(root))
    monkeypatch.setitem(seed_runs.TIERS, "mid", 1)
    line = _entry(acceptance={PUBLIC_TEST: "failed"}, failures={PUBLIC_TEST: said}, outcomes={})
    (tmp_path / "lanes" / "lane-1.jsonl").write_text(json.dumps({**line, "seed": 0}) + "\n" + json.dumps({"repeat_of": 0, "world": line["world"]}) + "\n")
    done, _ = ci_seeds.read_lanes("mid", tmp_path / "lanes")
    rec = seed_runs.RunRecord(commit="c", inputs="i", seeds=[0], outcomes={}, mode="mid")
    rec.acceptance = {0: done[0]["acceptance"]}
    rec.failures = {s: e["failures"] for s, e in done.items() if "failures" in e}
    rec.verdicts["acceptance"] = seed_runs.acceptance_verdict(rec)
    monkeypatch.setattr(seed_runs, "write_record", lambda r, write=seed_runs.write_record: write(r, tmp_path / "out"))
    seed_runs._report(rec)
    record = next((tmp_path / "out").glob("*.json")).read_text(encoding="utf-8")
    assert (said in record, said in capsys.readouterr().out) == ((False, False) if on else (True, True))
    assert PUBLIC_TEST in record


@pytest.mark.parametrize("on", PLANTS)
def test_with_a_plant_on_only_a_reviewed_probe_runs(monkeypatch, tmp_path, on):
    root = _code(tmp_path, on)
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: public_failures.planted_on(root))
    for run in (lambda: ci_seeds.seed0(["shelf_by_month"]), lambda: ci_seeds.probe([0], ["shelf_by_month", "dollars_a_door"]),
                lambda: ci_seeds.compare("a" * 40, [0], "receiving_change")):
        with pytest.raises(ci_seeds.NotPublic, match="with an error or a disaster on"):
            run()
    ci_seeds._refuse_levels(["dollars_a_door"])


@pytest.mark.parametrize("on", [*PLANTS, ""])
@pytest.mark.parametrize("repo", ["lailarallc/cinderhaven-data-platform", None])
def test_no_reading_by_type_runs_outside_the_private_repository(monkeypatch, tmp_path, repo, on):
    """Ruling 20261226-0100: on a commit that has disaster 1's switch, on or off, by each path a reading has."""
    root = _code(tmp_path, on)
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: public_failures.planted_on(root))
    monkeypatch.setattr(ci_seeds, "_each_world", lambda *_a, **_k: pytest.fail("it built a world"))
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    if repo:
        monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    for run in (ci_seeds.pool, lambda: ci_seeds.probe([0], ["deduction_types"]), lambda: ci_seeds.seed0(["dollars_a_door", "deduction_types"]),
                lambda: ci_seeds.compare("a" * 40, [0], "deduction_types")):
        with pytest.raises(ci_seeds.NotPublic, match="the pool by type, .*: it is read in"):
            run()
    for run in (lambda: ci_seeds.probe([0], ["pool_by_type"]), lambda: ci_seeds.seed0(["pool_by_type"])):
        with pytest.raises(ci_seeds.NotPublic):
            run()


def test_a_commit_without_disaster_1_may_be_read_by_type(monkeypatch, tmp_path):
    monkeypatch.setattr(ci_seeds, "planted_on", list)
    monkeypatch.setattr(ci_seeds, "DISASTER_1", tmp_path / "seed_case_pack.py")
    ci_seeds._refuse_levels(["deduction_types"])


def test_in_private_the_pool_is_one_average_and_never_with_disaster_1_off(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_REPOSITORY", ci_seeds.PRIVATE_REPO)
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: ["seed_case_pack.CASE_PACK_ON"])
    world = lambda s: {"deduction_types": {"2024 pool, $": 1_000_000.0 + 1_111 * s, "2024 other, points": 25.0}, "disaster_1": {"disaster 1": s > 2}}  # noqa: E731
    monkeypatch.setattr(ci_seeds, "_each_world", lambda seeds, *_a, **_k: {s: world(s) for s in seeds})
    assert ci_seeds.pool() == 0
    assert capsys.readouterr().out == 'POOL {"worlds": 30, "of them with disaster 1": 27, "2024 pool, $K": 1016, "2024 other, $K": 254}\n'
    monkeypatch.setattr(ci_seeds, "_each_world", lambda seeds, *_a, **_k: {s: world(s) if s else {"not_built": {"guard": "x"}} for s in seeds})
    assert ci_seeds.pool() == 1 and capsys.readouterr().out == "not averaged: seeds [0] did not build\n"
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: ["seed_assessment.SHORT_DATED_ON"])
    with pytest.raises(ci_seeds.NotPublic, match="with disaster 1 off"):
        ci_seeds.pool()


def test_with_no_plant_on_any_probe_runs_and_the_reviewed_ones_are_there(monkeypatch):
    monkeypatch.setattr(ci_seeds, "planted_on", list)
    ci_seeds._refuse_levels(["shelf_by_month"])
    with pytest.raises(ci_seeds.NotPublic):         # the switch goes on in the other checkout, where planted_on does not look
        ci_seeds._refuse_with_a_plant(["costing_moves"], "seed_price_inversion.INVERSION_ON")
    assert all((ci_seeds.ROOT / "tests" / "probes" / f"{n}.py").exists() for n in ci_seeds.WITH_A_PLANT)


@pytest.mark.parametrize("job, argv", [("seed0", ["seed0"]), ("probe", ["probe", "--seeds", "0", "--names", "x"]),
                                       ("judge", ["judge", "--tier", "close", "--folder", "."]), ("compare", ["compare", "--before", "x", "--seeds", "0", "--name", "x"]),
                                       ("lane", ["lane", "--number", "1", "--seeds", "0", "--repeat", "true"]), ("truth", ["truth", "--tier", "close", "--folder", "."]),
                                       ("costing", ["costing"]), ("worlds", ["worlds", "--seeds", "2"]), ("bias", ["bias"]), ("pool", ["pool"]), ("plant", ["plant", "--spec-commit", "x"]), ("switch", ["switch", "--name", "x"])])
def test_a_job_that_stops_says_where_and_never_the_message(monkeypatch, capfd, job, argv):
    def stop(*_a, **_k):
        raise ValueError("a row nobody may see")
    monkeypatch.setattr(ci_seeds, "refuse_lanes", lambda: None)        # its own test is in test_one_job.py
    monkeypatch.setattr(ci_seeds, job, stop)
    assert ci_seeds.main(argv) == 1
    said = "".join(capfd.readouterr())
    assert "ValueError" in said and "nobody" not in said


def test_a_switch_that_cannot_be_read_stops_it(tmp_path):
    root = _code(tmp_path)
    assert public_failures.planted_on(root) == []
    (root / "generation" / "seed_over_ship.py").write_text("ON = bool(1)\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="seed_over_ship.ON"):
        public_failures.planted_on(root)


def test_a_refused_build_sends_the_guards_name_and_no_figure():
    out = ci_seeds.public_refusal({"guard": "void_deletion", "retailer": "RET-KROGER", "loss": CANARY, "limit": 0.03})
    assert out == {"guard": "void_deletion"}


class _Store:
    """A truth-side store in memory, as tests/truth_store.py answers."""
    def __init__(self, stats):
        self.stats = stats

    def read(self, gate):
        return self.stats


@pytest.mark.parametrize("centre,passes", [(CANARY, True), (CANARY + 1, False)])
def test_only_pass_or_fail_comes_out_of_the_cross_seed_truth_mean(centre, passes):
    """The store's values judge the gate and no number comes out, in the verdict, the file or the final record."""
    gates = _gates(centre)
    stats = {s: CANARY + d for s, d in enumerate((-1e-4, 0, 1e-4))}
    v = seed_runs.judge(gates[2], [{"seed": s} for s in stats], _Store(stats), k=2)
    assert v == {"kind": "mean", "truth_side": True, "passed": passes}
    sent = ci_seeds.truth_file({"spread": v}, {s: {"raw.stores": {"rows": 2, "hash": HASH}} for s in stats})
    assert sent["passed"] == {"spread": passes} and "0.73" not in json.dumps(sent) and "0.73" not in json.dumps(v)

    rec = seed_runs.RunRecord(commit="c", seeds=[0, 1], outcomes={g.name: [] for g in gates})
    entries = [{**_entry(), "seed": s} for s in (0, 1)]
    rec = seed_runs._judged(rec, entries, None, gates, None, truth_verdicts=sent["passed"])
    assert rec.verdicts["spread"]["passed"] is passes and rec.outcomes["spread"] == []
    assert "0.73" not in json.dumps([rec.verdicts, rec.outcomes])


def test_a_truth_side_gate_still_counts_in_every_other_gates_width():
    gates = _gates()
    assert seed_runs.family_size(gates, gates[0]) == 2


def test_the_truth_job_finds_a_planted_value_at_any_rounding_to_8_digits():
    for text in (json.dumps({"x": CANARY}), f"{CANARY:.9f}", f"{CANARY * 100:.8f}%"):
        assert ci_seeds.leaked(f"0.5 {text} 12", [0.1234567891, CANARY]) == 1
    assert ci_seeds.leaked(json.dumps(_entry()), [CANARY]) == 0


def test_a_failed_childs_log_is_reduced_to_where_never_what():
    log = ('seed 4: 12 rows\nTraceback (most recent call last):\n  File "/w/tests/scan_draws.py", line 41, in measure\n'
           f'    raise ValueError({CANARY})\nValueError: outage at store S-1 {CANARY}\n')
    assert ci_seeds.where_it_failed(log) == ["scan_draws.py:41", "ValueError"]
    stopped = f"RuntimeError: seed 0: the acceptance run did not finish (pytest exit 2); {CANARY}"
    assert ci_seeds.where_it_failed(stopped) == ["RuntimeError, pytest exit 2"]


def test_a_build_step_that_stopped_is_named_by_its_own_line_and_not_only_the_harness():
    step = f'Traceback (most recent call last):\n  File "/w/generation/seed_costing.py", line 7, in main\nRuntimeError: lot {CANARY}\n'
    log = step + 'Traceback (most recent call last):\n  File "/w/tests/harness.py", line 117, in _run\nharness.HarnessError: seed_all.py failed (exit 1)\n'
    assert ci_seeds.where_it_failed(log) == ["seed_costing.py:7", "RuntimeError", "harness.py:117", "harness.HarnessError"]
    assert ci_seeds.where_it_failed(step + log[len(step):].replace("harness.HarnessError", "ValueError")) == ["harness.py:117", "ValueError"]


def test_every_job_that_loads_the_whole_test_folder_installs_what_it_imports():
    """A seed's own test run loads every test file. promo_january.py needs numpy: without it nothing ran and seed 0 stopped (2026-12-24)."""
    root = Path(ci_seeds.__file__).resolve().parent.parent / ".github" / "workflows"
    for name in ("seed-runs.yml", "by-hand.yml", "ci.yml"):
        for job, body in yaml.safe_load((root / name).read_text(encoding="utf-8"))["jobs"].items():
            runs = " ".join(s.get("run", "") for s in body.get("steps", []))
            if "tests/ci_seeds.py" in runs and "pip install" in runs or "ci_by_hand.py run" in runs:
                assert "numpy==2.4.6" in runs, f"{name}: {job}"


def test_a_failed_step_is_named_by_its_own_traceback_and_no_message():
    tb = "Traceback (most recent call last):\n"
    log = f'{tb}  File "generation/a.py", line 7\nRuntimeError: {CANARY}\n{tb}  File "tests/harness.py", line 108\nharness.HarnessError: exit 1\n'
    assert ci_seeds.where_it_failed(log) == ["a.py:7", "RuntimeError", "harness.py:108", "harness.HarnessError"]


def test_a_lane_that_fails_prints_no_message(monkeypatch, tmp_path, capsys):
    private = tmp_path / "private"
    private.mkdir()
    monkeypatch.setattr(ci_seeds, "PRIVATE", private)
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path / "public")
    monkeypatch.setattr(seed_runs, "OUT_DIR", private)
    monkeypatch.setattr(seed_runs, "_platform_gates", _gates)
    for k in ("CINDERHAVEN_WORLD_CACHE_OFF", seed_runs.ON_GITHUB):  # lane() sets them; put back after
        monkeypatch.setenv(k, "0")

    def lane(seed, repeat):
        (private / "lane1.log").write_text(f'Traceback (most recent call last):\n  File "a.py", line 1\nKeyError: {CANARY}\n')
        raise RuntimeError(f"seed {seed}: {CANARY}")
    monkeypatch.setattr(seed_runs, "database_lane", lambda *a: lane)
    import harness
    monkeypatch.setattr(harness, "harness_values", lambda: {"HARNESS_PG_PORT": "1"})
    assert ci_seeds.lane(1, [4], False) == 1
    said = capsys.readouterr()
    assert "seed 4 failed: a.py:1 > KeyError" in said.out and str(CANARY) not in said.out + said.err
    assert list((tmp_path / "public").iterdir()) == []


def test_every_recorded_statistic_is_read_by_a_role_that_cannot_read_truth(monkeypatch):
    """Each gate and the measures connect as the reader, but for the gates declared as reading truth."""
    roles = []

    class Stop(Exception):
        pass

    def conn(role):
        roles.append(role)
        raise Stop
    monkeypatch.setattr(seed_runs, "_harness_conn", conn)
    monkeypatch.setattr(seed_runs, "own_trends", lambda seed: None)
    import spike_expectation
    monkeypatch.setattr(spike_expectation, "waiting", lambda: "")     # a waiting gate connects to nothing: its role is read as it will be
    for g in seed_runs._platform_gates():
        roles.clear()
        with pytest.raises(Stop):
            g.check(0)
        assert roles == ["cinderhaven_validator" if g.reads_truth else "cinderhaven_reader"], g.name
    roles.clear()
    with pytest.raises(Stop):
        seed_runs._platform_measures(0)
    assert roles == ["cinderhaven_reader"]


def test_the_spreads_that_leave_out_planted_outages_are_truth_side():
    import inspect
    import scan_draws
    sides = {g.name: g.truth_side for g in seed_runs._platform_gates()}
    assert all(sides[k] for k in scan_draws.TRUTH_SIDE)
    for f in (scan_draws.measure, scan_draws.velocity_by_year, scan_draws.revenue_by_year):
        assert "truth." not in inspect.getsource(f)


def test_the_published_bias_is_calibrated_on_weeks_no_truth_table_chose():
    import inspect
    import scan_draws
    import week_bias
    asked = []

    class Cur:
        def execute(self, sql, *a): asked.append(sql)
        def fetchall(self): return []
    scan_draws.y1_pairs(Cur(), outages_out=False)
    scan_draws.y1_pairs(Cur())
    assert ["truth." in q for q in asked] == [False, True]
    body = inspect.getsource(week_bias.design)
    assert "y1_pairs(cur, outages_out=False)" in body and "_reader_conn()" in body


def test_the_workflow_sends_only_the_checked_files_and_is_started_by_hand():
    flow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert list(flow[True]) == ["workflow_dispatch"] and flow["permissions"] == {"contents": "read"}
    uploads, used = [], set()
    for job in flow["jobs"].values():
        assert "services" not in job and job["runs-on"] == "ubuntu-24.04"     # service logs are printed; standard runners
        for step in job["steps"]:
            used.add(step.get("uses", "").split("@")[0])
            if step.get("uses", "").startswith("actions/upload-artifact"):
                uploads.append(step["with"]["path"])
    assert uploads == ["output/public/seed0.json", "output/public/lane-${{ matrix.lane }}.jsonl", "output/public/truth.json",
                       "output/public/record.json"]
    assert used == {"", "actions/checkout", "actions/setup-python", "actions/upload-artifact", "actions/download-artifact"}
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "secrets." not in text and not re.search(r"\b(cat|tail|psql|pg_dump|docker logs)\b", "\n".join(
        s.get("run", "") for j in flow["jobs"].values() for s in j["steps"]))


@pytest.mark.parametrize("tier,seeds", [("mid", 6), ("close", 30), ("measure", 30)])
def test_the_plan_gives_every_seed_one_lane_and_seed_0_a_second_machine(tier, seeds):
    lanes = ci_seeds.plan(tier)["include"]
    built = [int(s) for x in lanes if x["repeat"] == "false" for s in x["seeds"].split()]
    assert built == list(range(seeds)) and [x["seeds"] for x in lanes if x["repeat"] == "true"] == ["0"]
    assert len({x["lane"] for x in lanes}) == len(lanes)


def _run(tmp_path, scan_hash=HASH, seeds=range(6), refused=(), truths=range(6)):
    world = {t: {"rows": 1, "hash": HASH} for t in ci_seeds.TRUTH_WORLD}
    (tmp_path / "lane-1.jsonl").write_text("".join(json.dumps({"seed": s, "world": world, **({"not_built": {}} if s in refused else {"outcomes": {}})}) + "\n" for s in seeds)
                                           + json.dumps({"repeat_of": 0, "world": world}) + "\n")
    side = {str(s): {t: {"rows": 1, "hash": scan_hash} for t in world} for s in truths}
    (tmp_path / "truth.json").write_text(json.dumps({"passed": {"spread": True}, "worlds": side}))
    return tmp_path


def test_the_judge_refuses_a_truth_job_that_read_other_worlds_or_a_missing_seed(tmp_path):
    assert ci_seeds.gather("mid", _run(tmp_path))[2] == {"spread": True}
    with pytest.raises(RuntimeError, match="another world"):
        ci_seeds.gather("mid", _run(tmp_path, scan_hash="b" * 32))
    with pytest.raises(RuntimeError, match=r"seeds \[5\] missing"):
        ci_seeds.gather("mid", _run(tmp_path, seeds=range(5)))
    with pytest.raises(RuntimeError, match="there twice"):
        ci_seeds.gather("mid", _run(tmp_path, seeds=[0, 1, 2, 3, 4, 5, 5]))


def test_the_truth_job_runs_seed_alls_steps_down_to_the_last_its_gates_read():
    """Every step in seed_all's order, none left out: a gate on a world short of one would read another world than the lanes built."""
    source = (ROOT / "generation" / "seed_all.py").read_text(encoding="utf-8")
    steps = lambda text: re.findall(r'(?:run|start)_generator\("(\w+)"\)', text)  # noqa: E731
    main, rest = source.split("def main(")[1].split("def seed_wholesale_and_the_rest(")
    first, wholesale = steps(main.split("seed_wholesale_and_the_rest()")[0]), steps(rest)
    want = first + wholesale[:wholesale.index(ci_seeds.TRUTH_STEPS[-1]) + 1]
    assert sorted(want) == sorted(ci_seeds.TRUTH_STEPS)
    # the online stores' step runs beside the scans, so only its place among those two is free
    assert [s for s in ci_seeds.TRUTH_STEPS if s != "seed_dtc"] == [s for s in want if s != "seed_dtc"]


def test_a_refused_seed_counts_in_no_cross_seed_truth_mean(tmp_path):
    """A refused build has no gate outcome on one machine, so its spread must not shift the mean here either."""
    folder = _run(tmp_path, refused=(3,), truths=[0, 1, 2, 4, 5])
    assert ci_seeds.built_seeds(ci_seeds.read_lanes("mid", folder)[0]) == [0, 1, 2, 4, 5]
    ci_seeds.gather("mid", folder)
    with pytest.raises(RuntimeError, match="other seeds"):
        ci_seeds.gather("mid", _run(tmp_path, refused=(3,)))


def test_the_tests_left_to_the_pc_are_the_marked_ones_and_no_other_may_be():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", "pc_only", "tests/acceptance"],
                       cwd=ROOT, capture_output=True, text=True)
    assert tuple(x for x in r.stdout.splitlines() if "::" in x) == seed_runs.PC_ONLY
    t = "tests/a.py::t"

    def verdict(name):
        rec = seed_runs.RunRecord(commit="c", seeds=[0, 1], outcomes={})
        rec.acceptance = {s: {name: "PC only", t: "passed"} for s in (0, 1)}
        return seed_runs.acceptance_verdict(rec)
    ok = verdict(seed_runs.PC_ONLY[0])
    assert ok["passed"] and ok["pc_only"] == [seed_runs.PC_ONLY[0]]
    assert not verdict("tests/b.py::other")["passed"]


def test_this_pc_builds_no_world(monkeypatch, capsys):
    monkeypatch.delenv(seed_runs.ON_GITHUB, raising=False)
    monkeypatch.setattr(seed_runs, "_main_run", lambda a: pytest.fail("a run started"))
    for args in (["--tier", "mid"], ["--seeds", "30"], ["--seeds", "1"], ["--repeat", "2"], []):
        assert seed_runs.main(args) == 2
    assert "seed-runs.yml" in capsys.readouterr().err


def test_seed_0_alone_is_judged_on_what_one_seed_can_show(monkeypatch):
    """Cross-seed means wait for GitHub; the world, the hard gates and every acceptance test do not."""
    base = json.loads(seed_runs.U2_BASELINE.read_text())["tables"]
    entry = {"seed": 0, "world": base, "outcomes": {"h": {"seed": 0, "passed": True, "statistic": None}},
             "acceptance": {"tests/a.py::t": "passed"}}
    gates = [SimpleNamespace(name="h", kind="hard")]
    assert seed_runs.seed0_problems(entry, gates) == []
    entry["acceptance"]["tests/a.py::t"] = "failed"
    entry["outcomes"]["h"]["passed"] = False
    entry["world"] = {**base, "raw.stores": {"rows": 1, "hash": HASH}}
    assert seed_runs.seed0_problems(entry, gates) == ["moved from the baseline: raw.stores", "gate failed: h",
                                                      "tests/a.py::t: failed"]


def test_a_probe_sends_names_and_numbers_only_and_reads_as_the_reader(monkeypatch):
    import inspect
    assert ci_seeds.public_figures({"a b": 1.5, "c": None}, "p") == {"a b": 1.5, "c": None}
    for bad in ("text", True, [1]):
        with pytest.raises(ci_seeds.NotPublic):
            ci_seeds.public_figures({"a": bad}, "p")
    monkeypatch.setattr(seed_runs, "_reader_conn", lambda: pytest.fail("a database was opened"))
    for name in ("../x", "os.path", "A", ""):
        with pytest.raises(ci_seeds.NotPublic):
            ci_seeds._probed([name])
    assert "_reader_conn()" in inspect.getsource(ci_seeds._probed) and "_reader_conn()" in inspect.getsource(ci_seeds._canon_keys)


def test_a_truth_value_in_a_probes_figures_stops_it_before_it_is_written(monkeypatch, tmp_path):
    monkeypatch.setattr(seed_runs, "_platform_rebuild_fresh", lambda seed: None)
    monkeypatch.setattr(ci_seeds, "_probed", lambda names: {"p": {"a": 0.123456789}})
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [(SimpleNamespace(name="g", pooled=False), [0.123456789])])
    out = tmp_path / "out.json"
    with pytest.raises(ci_seeds.NotPublic):
        ci_seeds._probe_child(3, out, ["p"])
    assert not out.exists()
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [(SimpleNamespace(name="g", pooled=False), [0.987654321])])
    assert ci_seeds._probe_child(3, out, ["p"]) == 0 and json.loads(out.read_text()) == {"p": {"a": 0.123456789}}


def test_a_probed_world_says_which_legs_it_has_and_no_other_word(monkeypatch, tmp_path):
    import harness
    monkeypatch.setattr(seed_runs, "_platform_rebuild_fresh", lambda seed: None)
    monkeypatch.setattr(ci_seeds, "_probed", lambda names: {"p": {"a": 1}})
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [])
    legs = {"why": None, "disaster 1": True, "Kroger": True, "Sprouts": True, "cuts": False, "Amazon": True, "a center passed over by the script's rule": False}
    out = tmp_path / "out.json"
    monkeypatch.setitem(harness.LEGS, 3, {"legs": legs})
    monkeypatch.setitem(harness.CALENDAR, 3, harness.CALENDAR_WORDS[0])
    assert ci_seeds._probe_child(3, out, ["p"]) == 0
    assert json.loads(out.read_text()) == {"p": {"a": 1}, "disaster_1": legs, "plant_calendar": harness.CALENDAR_WORDS[0]}
    out.unlink()
    monkeypatch.setitem(harness.LEGS, 3, {"legs": {**legs, "Amazon": 7}})
    with pytest.raises(ci_seeds.NotPublic):
        ci_seeds._probe_child(3, out, ["p"])
    monkeypatch.setitem(harness.LEGS, 3, {"legs": legs})
    monkeypatch.setitem(harness.CALENDAR, 3, "4 weeks changed")
    with pytest.raises(ci_seeds.NotPublic):
        ci_seeds._probe_child(3, out, ["p"])
    assert not out.exists()


MISPRINTS, DISASTER = "seed_lot_errors.LOT_ERRORS_ON", "seed_case_pack.CASE_PACK_ON"


@pytest.mark.parametrize("planted, sends", [([DISASTER, MISPRINTS], {"tables", "costing"}), ([MISPRINTS], {"keys"}), ([], {"tables", "keys", "probes", "costing"})])
def test_seed_0_sends_its_hashes_with_a_disaster_on_and_its_keys_with_both_off(monkeypatch, tmp_path, capsys, planted, sends):
    entry = {"seed": 0, "commit": "c", "world": {"raw.stores": {"rows": 1234, "hash": "h"}}, "outcomes": {}, "measures": {}, "acceptance": {"tests/a.py::t": "failed"}}
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path)
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: planted)
    monkeypatch.setattr(ci_seeds, "lane", lambda *a: (tmp_path / "lane-1.jsonl").write_text(json.dumps(entry)) * 0)
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: [])
    monkeypatch.setattr(ci_seeds, "_canon_keys", lambda: {"k": "987.65"})
    monkeypatch.setattr(ci_seeds, "_costing", lambda: {})
    monkeypatch.setattr(ci_seeds, "_online_waits", lambda: {})
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [])
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    code, said, sent = ci_seeds.seed0([]), capsys.readouterr().out, json.loads((tmp_path / "seed0.json").read_text())
    assert set(sent) - {"commit", "switched_on"} == sends and "987.65" not in said
    assert (code, "tests/a.py::t: failed" in said) == ((0, False) if sends == {"keys"} else (1, True))
    if planted:
        with pytest.raises(ci_seeds.NotPublic):
            ci_seeds.seed0(["dollars_a_door"])


def test_seed_0s_job_names_the_pc_only_tests_and_fails_on_any_other_test_that_did_not_run(monkeypatch, tmp_path, capsys):
    base = json.loads(seed_runs.U2_BASELINE.read_text())["tables"]
    entry = {"seed": 0, "commit": "c", "world": base, "outcomes": {}, "measures": {},
             "acceptance": {t: "PC only" for t in seed_runs.PC_ONLY}}
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path)
    monkeypatch.setattr(ci_seeds, "lane", lambda *a: (tmp_path / "lane-1.jsonl").write_text(json.dumps(entry)) * 0)
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: [])
    monkeypatch.setattr(ci_seeds, "_canon_keys", lambda: {})
    monkeypatch.setattr(ci_seeds, "_costing", lambda: {})
    monkeypatch.setattr(ci_seeds, "_online_waits", lambda: {})
    monkeypatch.setattr(ci_seeds, "planted_on", lambda: [])
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [(SimpleNamespace(name="g", pooled=False), [0.987654321])])
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    assert ci_seeds.seed0([]) == 0
    assert capsys.readouterr().out.count("not run here, it needs the PC") == len(seed_runs.PC_ONLY)
    entry["acceptance"]["tests/a.py::t"] = "PC only"
    assert ci_seeds.seed0([]) == 1
    entry["acceptance"]["tests/a.py::t"], entry["failures"] = "failed", {"tests/a.py::t": "a size and a count"}
    assert ci_seeds.seed0([]) == 1 and "a size and a count" in capsys.readouterr().out
    entry["failures"] = {}                                      # as public_entry leaves it with a disaster on: which test failed, and no more
    assert ci_seeds.seed0([]) == 1 and "tests/a.py::t: failed" in capsys.readouterr().out


def test_named_worlds_say_what_failed_by_name_alone(monkeypatch, tmp_path, capsys):
    gate = lambda name, kind, **kw: seed_runs.Gate(name, kind, None, **kw)      # noqa: E731
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: [gate("fill", "hard"), gate("a_mean", "mean", centre=1.0)])
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path)
    monkeypatch.setattr(ci_seeds, "lane", lambda *_a: 0)
    good = {"seed": 2, "outcomes": {"fill": {"passed": True}, "a_mean": {"passed": False}}, "acceptance": {"tests/a.py::t": "xfailed", seed_runs.PC_ONLY[0]: "PC only"}}
    bad = {"seed": 3, "outcomes": {"fill": {"passed": False, "statistic": 41.5}}, "acceptance": {"tests/a.py::t": "failed"}, "failures": {"tests/a.py::t": "a size"}}
    (tmp_path / "lane-1.jsonl").write_text(json.dumps(good) + "\n")
    assert ci_seeds.worlds([2]) == 0 and "WORLD 2: 0 not as expected" in capsys.readouterr().out
    (tmp_path / "lane-1.jsonl").write_text(json.dumps(good) + "\n" + json.dumps(bad) + "\n")
    assert ci_seeds.worlds([2, 3]) == 1
    said = capsys.readouterr().out
    assert "  gate failed: fill\n  tests/a.py::t: failed\n" in said and "41.5" not in said and "a size" not in said


def test_the_probe_tier_covers_the_ruled_seeds_once():
    lanes = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["probe"]["strategy"]["matrix"]["seeds"]
    assert [int(s) for x in lanes for s in x.split()] == list(range(seed_runs.TIERS["close"]))


def test_the_calibration_is_the_redraws_mean_miss_over_the_worlds_and_shows_both_planted_sigmas():
    import week_bias
    got = [(s, 0.30, 0.2986 + d) for s, d in ((0, -1e-4), (1, 1e-4)) for _ in range(week_bias.DRAWS)]
    got += [(s, x, x - 0.0014) for s in (0, 1) for x in week_bias.PLANTED]
    out = week_bias.summary(got, 0.30)
    assert out["bias"] == pytest.approx(-0.0014) and out["worlds"] == 2 and out["se"] == pytest.approx(1e-4)
    assert [p["mean"] for p in out["planted"].values()] == pytest.approx([0.2966, 0.3006])


# ---------------------------------------------------------------- DOOR_BIAS's calibration (tests/door_bias.py)
def _door_pairs(doors: int, units: float, cells: int = 8, spread: float = 1.0) -> dict:
    """Invented door-SKUs at `units` a year on average, half of each cell `spread` times the other half's rate."""
    up, down = 2 * spread / (1 + spread), 2 / (1 + spread)
    return {(f"K{c}", f"S{d:04d}"): ("B", [(units / 52 * (up if d % 2 else down), 1.0)] * 52)
            for c in range(cells) for d in range(doors)}


def _door_reads(pairs, n: int = 3) -> float:
    import random
    import statistics
    import door_bias
    rows = door_bias.layout(pairs)
    return statistics.fmean(door_bias.redraw(rows, 0.55, 0.30, random.Random(f"t{i}")) for i in range(n))


def test_the_door_calibration_never_sees_a_doors_own_rate_or_its_acv():
    import inspect
    import door_bias
    even, uneven = _door_pairs(40, 52.0), _door_pairs(40, 52.0, spread=3.0)
    assert len({o[0][0] for _b, o in uneven.values()}) == 2
    assert _door_reads(uneven) == pytest.approx(_door_reads(even), abs=1e-9)
    for f in (door_bias.layout, door_bias.redraw):
        assert "acv" not in inspect.getsource(f).lower() and "A702" not in inspect.getsource(f)
    assert "y1_pairs(cur, outages_out=False)" in inspect.getsource(door_bias.readings)
    assert "_reader_conn()" in inspect.getsource(door_bias.readings)


def test_the_door_estimator_reads_high_at_twenty_units_a_door_and_low_at_four():
    """The reviewer's two layouts (owner queue 20261219-2115): a method that cannot show both is not measuring the bias."""
    assert _door_reads(_door_pairs(500, 20.0)) > 0.56      # about 0.573
    assert _door_reads(_door_pairs(500, 4.0)) < 0.53       # 0.441 at five units


def test_a_door_that_sold_nothing_stays_in_its_cells_mean():
    import door_bias
    pairs = {("K", "a"): ("B", [(0, 1.0)] * 4), ("K", "b"): ("B", [(2, 1.0)] * 4)}
    assert [m for _k, m, _c in door_bias.layout(pairs)] == [1.0, 1.0]


def test_the_acv_spread_is_pooled_within_the_cells():
    import math
    import door_bias
    pairs = {("K", s): (bn, [(5, 1.0)]) for s, bn in (("a", "B"), ("b", "B"), ("c", "D"), ("d", "D"))}
    acv = {"a": math.exp(0.1), "b": math.exp(-0.1), "c": 100 * math.exp(0.1), "d": 100 * math.exp(-0.1)}
    assert door_bias.acv_spread(pairs, acv) == pytest.approx(0.2 / 2 ** 0.5)


def test_the_door_summary_fails_every_planted_sigma_and_flags_a_wrong_acv_spread():
    import door_bias
    def world(s, acv=0.35, shift=0.0):
        e = 1e-3 * (s % 3 - 1)
        return {"draws": [[s, 0.55, 0.545 + e]] * door_bias.DRAWS + [[s, x, x - 0.005 + e + shift] for x in door_bias.PLANTED],
                "dropped": [s, 0.03, 0.546 + e * 1.1], "acv": [s, acv + e]}
    out = door_bias.summary([world(s) for s in range(30)], 0.55, 0.35, 17)
    assert out["bias"] == pytest.approx(-0.005) and out["draws"] == 210
    assert all(p["fails"] for p in out["planted"].values())
    assert out["weeks_dropped"]["moves_the_reading_by"] == pytest.approx(0.001)
    assert out["store_acv_log_sd"]["off_by_more_than_2_se"] is False
    assert door_bias.summary([world(s, acv=0.36) for s in range(30)], 0.55, 0.35, 17)["store_acv_log_sd"]["off_by_more_than_2_se"]
    on_centre = door_bias.summary([world(s, shift=0.02) for s in range(30)], 0.55, 0.35, 17)["planted"]["0.53"]
    assert on_centre["fails"] is False      # the plant can pass, so its failing means something


def test_a_calibration_does_not_depend_on_the_order_the_database_returns_weeks_in(monkeypatch):
    """A parallel plan returns one world's weeks in a new order each read (found 2026-12-19: the week bias read -0.0014,
    then -0.0015, on the same worlds), and each redraw takes its random numbers in that order."""
    import contextlib
    import door_bias
    import scan_draws
    import week_bias
    pairs = {("K", "a"): ("B", [(3, 1.0), (1, 2.0), (2, 0.5)]), ("K", "b"): ("B", [(4, 0.7), (0, 1.1)])}
    other = {k: (bn, obs[::-1]) for k, (bn, obs) in reversed(pairs.items())}
    assert door_bias.layout(pairs) == door_bias.layout(other)
    monkeypatch.setattr(seed_runs, "own_trends", lambda seed: None)
    monkeypatch.setattr(seed_runs, "_reader_conn", lambda: contextlib.nullcontext(
        SimpleNamespace(cursor=lambda: contextlib.nullcontext(None))))
    got = []
    for world in (pairs, other):
        monkeypatch.setattr(scan_draws, "y1_pairs", lambda cur, outages_out: world)
        got.append(week_bias.design(0))
    assert got[0] == got[1]


# ---------------------------------------------------------------- a calibration older than the store sales it corrects
WORLD = {t: {"rows": 2, "hash": HASH} for t in (*ci_seeds.SCAN_WORLD, "raw.retailers")}


@pytest.mark.parametrize("table", ci_seeds.SCAN_WORLD)
def test_a_close_run_refuses_a_calibration_measured_on_other_store_sales(monkeypatch, table):
    import scan_draws
    monkeypatch.setattr(scan_draws, "CALIBRATED_ON", ci_seeds.calibration_key(WORLD))
    ci_seeds.refuse_stale("close", WORLD)
    ci_seeds.refuse_stale("close", {**WORLD, "raw.retailers": {"rows": 3, "hash": HASH}})    # not a store-sales table
    moved = {**WORLD, table: {"rows": 2, "hash": "b" * 32}}
    ci_seeds.refuse_stale("mid", moved)
    for tier in ("close", "measure"):
        with pytest.raises(RuntimeError, match="tier=bias"):
            ci_seeds.refuse_stale(tier, moved)


@pytest.mark.parametrize("where", ["scan_draws.sigma_week", "scan_draws.sigma_door", "week_bias.redraw", "door_bias.redraw"])
def test_a_close_run_refuses_a_calibration_of_another_estimator(monkeypatch, where):
    import importlib
    import scan_draws
    monkeypatch.setattr(scan_draws, "CALIBRATED_ON", ci_seeds.calibration_key(WORLD))
    module, name = where.split(".")
    monkeypatch.setattr(importlib.import_module(module), name, lambda *a: 0.0)
    with pytest.raises(RuntimeError, match="tier=bias"):
        ci_seeds.refuse_stale("close", WORLD)


@pytest.mark.parametrize("tier", ["close", "measure"])
def test_the_judge_checks_the_calibration_against_the_world_it_judges(monkeypatch, tmp_path, tier):
    monkeypatch.setattr(ci_seeds, "gather", lambda *a: ({0: {"seed": 0, "world": WORLD}}, {}, {}))
    with pytest.raises(RuntimeError, match="tier=bias"):
        ci_seeds.judge(tier, tmp_path)


def test_only_a_measurement_starts_while_the_spike_gates_wait_and_never_after(monkeypatch):
    """Ruling 20261226-0230: close is still stopped, measure alone is let through, and measure stops once the gates have their centres."""
    import spike_expectation
    monkeypatch.setattr(ci_seeds, "refuse_stale", lambda *_: None)
    monkeypatch.setattr(spike_expectation, "waiting", lambda: "waiting for centres")
    assert ci_seeds.main(["calibrated", "--tier", "measure"]) == 0
    with pytest.raises(RuntimeError, match="waiting for centres"):
        ci_seeds.main(["calibrated", "--tier", "close"])
    assert set(seed_runs.TIERS) == {"mid", "measure", "close"}       # a new 30-world tier is a new ruling
    monkeypatch.setattr(spike_expectation, "waiting", lambda: "")
    assert ci_seeds.main(["calibrated", "--tier", "close"]) == 0
    with pytest.raises(RuntimeError, match="run close"):
        ci_seeds.main(["calibrated", "--tier", "measure"])


@pytest.mark.parametrize("tier,code,last", [("measure", 1, ci_seeds.MEASURED), ("close", 0, "VERDICT: PASS")])
def test_a_measurement_with_every_gate_green_does_not_pass_and_reads_no_spike_gate(monkeypatch, tmp_path, capsys, tier, code, last):
    """The planted fault: the same green run passes as a close. The gate that waits has no reading, no stored value and no line but its reason."""
    def refused(_seed):
        raise AssertionError("a waiting gate was measured")
    gates = [Gate("green", "hard", lambda s: Outcome(True)),
             Gate("spike", "mean", refused, reads_truth=True, centre=1.0, waiting="waiting for centres: not drawn")]
    done = {0: {"seed": 0, "commit": "c", "world": WORLD, "outcomes": {"green": {"seed": 0, "passed": True, "statistic": None}}}}
    monkeypatch.setattr(ci_seeds, "gather", lambda *_: (done, {"repeat_of": 0, "world": WORLD}, {}))
    monkeypatch.setattr(ci_seeds, "refuse_stale", lambda *_: None)
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path / "public")
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: gates)
    monkeypatch.setattr(seed_runs, "_finish", lambda rec: rec)
    monkeypatch.setattr(seed_runs, "OUT_DIR", tmp_path / "runs")
    monkeypatch.setattr(seed_runs, "write_record", lambda rec, write=seed_runs.write_record: write(rec, tmp_path / "runs"))
    for quiet in ("_print_scan_terms", "_print_shelves", "_print_slowest"):
        monkeypatch.setattr(seed_runs, quiet, lambda *_: None)
    assert ci_seeds.judge(tier, tmp_path) == code
    said = capsys.readouterr().out.splitlines()
    assert said[-1] == last and (tier == "close") == any("VERDICT" in ln for ln in said)
    spike = [ln for ln in said if "spike" in ln]
    assert len(spike) == 1 and "waiting for centres" in spike[0] and ("not judged in this run" in spike[0]) == (tier == "measure")
    record = json.loads((tmp_path / "public" / "record.json").read_text(encoding="utf-8"))
    assert record["passed"] is (tier == "close") and record["outcomes"].get("spike", []) == []
    assert set(record["verdicts"]["spike"]) == {"kind", "truth_side", "passed", "waiting"} and record["verdicts"]["spike"]["passed"] is None


def test_the_workflow_checks_the_calibration_before_it_plans_a_seed():
    steps = [s.get("run", "") for s in yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["plan"]["steps"]]
    check = [i for i, s in enumerate(steps) if "ci_seeds.py calibrated --tier" in s]
    assert check and check[0] < [i for i, s in enumerate(steps) if "ci_seeds.py plan" in s][0]

def test_the_leak_search_reads_a_pooled_gate_and_passes_over_one_that_waits(monkeypatch, tmp_path):
    """The real _truth_read: the seed 0 tests above put their own in its place."""
    import truth_store
    from seed_runs import Gate, Outcome

    class Store:
        def __init__(self, *_):
            self.kept = {}

        def write(self, gate, seed, statistic):
            self.kept[gate] = {seed: json.loads(json.dumps(statistic))}

        def read(self, gate):
            return self.kept[gate]

    def refused(seed):
        raise RuntimeError("it may read no world")
    monkeypatch.setattr(truth_store, "TruthStore", Store)
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(ci_seeds.seed_runs, "_platform_gates", lambda: [
        Gate("share", "mean", lambda seed: Outcome(passed=True, statistic=(3, 7)), reads_truth=True, pooled=True, band=lambda n: (0, 1)),
        Gate("plain", "mean", lambda seed: Outcome(passed=True, statistic=.123456789), reads_truth=True, centre=.1),
        Gate("later", "mean", refused, reads_truth=True, waiting="no centres yet", centre=.1)])
    read = ci_seeds._truth_read(0)
    assert [g.name for g, _ in read] == ["share", "plain"]
    for text, named in (("0.123456789", "plain"), ('"share": 1', "share")):
        with pytest.raises(ci_seeds.NotPublic, match=f"^{named}$"):
            ci_seeds.refuse_a_leak(text, read)
    ci_seeds.refuse_a_leak("0.5551 and 0.42857142857", read)        # one world's 3 of 7: by the gate's name, not by its digits


POOLED = "errors_on_the_kept"


@pytest.mark.parametrize("planted, named", [
    ("0.123456789", "plain"),                       # one seed's plain statistic
    ("0.1617283945", "plain"),                      # its mean over the seeds
    (f"{4 / 9:.12f}", POOLED),                      # the pooled share across the seeds
    (f'"{POOLED}": [1, 2]', POOLED),                # a pooled gate by its name
    ("0.50000000", None),                           # one seed's 1 of 2, beside a public half
])
def test_the_truth_job_names_the_gate_that_is_out_and_passes_over_a_half(monkeypatch, tmp_path, capsys, planted, named):
    import truth_store
    from seed_runs import Gate
    kept = {"plain": {0: .123456789, 1: .2}, POOLED: {0: [3, 7], 1: [1, 2]}}
    monkeypatch.setattr(truth_store, "TruthStore", lambda path, _conn: SimpleNamespace(path=path, read=kept.__getitem__))
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path / "private")
    monkeypatch.setattr(ci_seeds, "PUBLIC", tmp_path / "public")
    monkeypatch.setattr(ci_seeds, "read_lanes", lambda *_: ({}, {}))
    monkeypatch.setattr(ci_seeds, "built_seeds", lambda _: [0, 1])
    monkeypatch.setattr(ci_seeds, "_each_world", lambda *_: {s: {"raw.stores": {"rows": 2, "hash": HASH}} for s in (0, 1)})
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: [
        Gate("plain", "mean", None, reads_truth=True, centre=.1), Gate(POOLED, "mean", None, reads_truth=True, pooled=True, band=lambda n: (0, 1))])
    monkeypatch.setattr(seed_runs, "judge", lambda *_, **__: {"passed": True})
    lanes = tmp_path / "lanes"
    lanes.mkdir()
    (lanes / "lane-1.jsonl").write_text(f"[{planted}]")
    monkeypatch.setattr(ci_seeds, "refuse_lanes", lambda: None)
    code = ci_seeds.main(["truth", "--tier", "close", "--folder", str(lanes)])
    said, sent = capsys.readouterr().out.strip(), tmp_path / "public" / "truth.json"
    if named:
        assert code == 1 and said == f"stopped, nothing more written: {named}" and not sent.exists()
    else:
        assert ci_seeds.leaked(f"[{planted}]", [1 / 2]) == 1, "the digits alone would have stopped it, as they did before the ruling"
        assert code == 0 and set(json.loads(sent.read_text())["passed"]) == {"plain", POOLED}


def test_one_seeds_share_is_still_looked_for_in_the_truth_jobs_own_output():
    gate = SimpleNamespace(name=POOLED, pooled=True)
    with pytest.raises(ci_seeds.NotPublic, match=f"^{POOLED}$"):
        ci_seeds.refuse_a_leak("", [(gate, [[3, 7], [1, 2]])], own=f"{3 / 7:.12f}")
    ci_seeds.refuse_a_leak("", [(gate, [[3, 7], [1, 2]])], own=json.dumps({"passed": {POOLED: True}}))      # its verdict goes out under its name


def test_a_pooled_gates_pair_of_counts_is_refused_in_a_lanes_line():
    gates = [*_gates(), Gate(POOLED, "mean", None, reads_truth=True, pooled=True, band=lambda n: (0, 1))]
    for counts in ([1, 2], (1, 2), None):
        with pytest.raises(ci_seeds.NotPublic):
            ci_seeds.public_entry(_entry(outcomes={POOLED: {"seed": 1, "passed": True, "statistic": counts}}), gates, {"m"})
