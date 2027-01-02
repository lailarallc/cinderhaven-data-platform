"""Fast tier: the harness itself, with no database connection."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import band_measures
import external_ref
import harness
import seed_runs
from seed_runs import Gate, Outcome

ROOT = Path(__file__).resolve().parent.parent


# ── pytest exit status ──────────────────────────────────────────────

def _pytest_on(tmp_path: Path, body: str) -> int:
    """Pytest's exit code on one planted module. Without --confcutdir, pytest also lists every folder above the module
    (AppData/Local/Temp and up) and dies with exit 2 when another process deletes a folder there mid-listing."""
    (tmp_path / "test_probe.py").write_text(body)
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-c", str(ROOT / "pytest.ini"),
                           "--rootdir", str(ROOT), "--confcutdir", str(tmp_path), str(tmp_path)], capture_output=True).returncode


def test_a_failing_assertion_exits_non_zero(tmp_path):
    assert _pytest_on(tmp_path, "def test_x():\n    assert 1 == 2\n") == 1  # a failed test; 2 is a crash


def test_a_skip_fails_the_run(tmp_path):
    assert _pytest_on(tmp_path, "import pytest\ndef test_x():\n    pytest.skip('absent')\n") == 1


def test_a_passing_probe_exits_zero(tmp_path):
    # Control for the two above: the probe mechanism itself passes a clean test.
    assert _pytest_on(tmp_path, "def test_x():\n    assert True\n") == 0


# ── credentials and the guard ───────────────────────────────────────

def test_missing_credentials_fail_with_the_generation_command(tmp_path, monkeypatch):
    monkeypatch.setattr(harness, "HARNESS_ENV", tmp_path / "absent.env")
    for k in harness.KEYS:
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(harness.HarnessError, match="make_harness_env.py"):
        harness.harness_values()


def test_child_env_drops_production_password_variables(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "x")
    monkeypatch.setenv("ALLOW_PROD_DB", "1")
    vals = {k: "v" for k in harness.KEYS}
    env = harness.child_env(vals)
    assert "POSTGRES_PASSWORD" not in env and "ALLOW_PROD_DB" not in env
    assert env["DATABASE_URL"].startswith("host=v port=v dbname=v")


@pytest.mark.parametrize("step", ["run_seed", "run_build"])
def test_every_connecting_step_stops_at_the_guard_before_running_anything(step, monkeypatch):
    # The guard's real CLI shells out to netstat; fake its verdict at the
    # subprocess boundary as a fly tunnel on the target port.
    monkeypatch.setattr(harness, "harness_values", lambda: {k: "1" for k in harness.KEYS})
    monkeypatch.setattr(harness.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1))
    ran = []
    monkeypatch.setattr(harness, "_run", lambda *a, **kw: ran.append(a))
    with pytest.raises(harness.HarnessError, match="prod_guard refused"):
        getattr(harness, step)()
    assert ran == []


def test_the_guard_is_handed_the_harness_host_and_port(monkeypatch):
    seen = []
    monkeypatch.setattr(harness.subprocess, "run",
                        lambda cmd, **kw: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    harness.guard({"HARNESS_PG_HOST": "127.0.0.1", "HARNESS_PG_PORT": "55432",
                   "HARNESS_PG_DB": "d", "HARNESS_PG_USER": "u", "HARNESS_PG_PASSWORD": "p"})
    assert seen[0][-1] == "127.0.0.1:55432" and seen[0][-2].endswith("prod_guard.py")


def test_the_run_seed_reaches_seed_all_and_defaults_to_zero(monkeypatch):
    monkeypatch.setenv("CINDERHAVEN_RUN_SEED", "7")  # a stray value in the shell
    vals = {k: "v" for k in harness.KEYS}
    assert harness.child_env(vals)["CINDERHAVEN_RUN_SEED"] == "0"
    assert harness.child_env(vals, 3)["CINDERHAVEN_RUN_SEED"] == "3"


def test_a_negative_run_seed_is_refused():
    with pytest.raises(harness.HarnessError, match=">= 0"):
        harness.run_seed(-1)


# ── the multi-seed runner ───────────────────────────────────────────

def _stub_gates(hard_miss_seed=None, draw_miss_seed=None, mean_stat=None, band=(0.0, 1.0)):
    return [
        Gate("hard", "hard", lambda s: Outcome(s != hard_miss_seed)),
        Gate("draw", "draw", lambda s: Outcome(s != draw_miss_seed), min_pass_rate=0.6),
        Gate("mean", "mean", lambda s: Outcome(True, mean_stat(s) if mean_stat else 0.5),
             band=lambda n: band),
    ]


def test_the_runner_records_one_outcome_per_gate_per_seed():
    built = []
    rec = seed_runs.run([0, 1, 2], built.append, _stub_gates())
    assert built == [0, 1, 2]
    assert {g: [o["seed"] for o in v] for g, v in rec.outcomes.items()} == \
        {"hard": [0, 1, 2], "draw": [0, 1, 2], "mean": [0, 1, 2]}
    assert rec.passed


def test_a_hard_gate_fails_the_run_on_one_seed():
    rec = seed_runs.run([0, 1, 2], lambda s: None, _stub_gates(hard_miss_seed=1))
    assert rec.verdicts["hard"] == {"kind": "hard", "passed": False, "failed_seeds": [1]}
    assert not rec.passed


def test_a_draw_gate_records_a_single_miss_without_failing():
    rec = seed_runs.run([0, 1, 2], lambda s: None, _stub_gates(draw_miss_seed=1))
    assert rec.outcomes["draw"][1]["passed"] is False
    assert rec.verdicts["draw"]["passed"] and rec.passed


def test_a_mean_gate_fails_outside_its_band_and_passes_inside():
    inside = seed_runs.run([0, 1, 2], lambda s: None, _stub_gates(mean_stat=lambda s: 0.4 + 0.1 * s))
    outside = seed_runs.run([0, 1, 2], lambda s: None, _stub_gates(mean_stat=lambda s: 1.0 + s))
    assert inside.verdicts["mean"]["passed"]
    assert not outside.verdicts["mean"]["passed"]


def test_a_17a_gate_centres_on_the_registry_and_takes_its_width_from_the_seeds():
    # stats 0.60 / 0.62 / 0.64: mean 0.62, sd 0.02, half = 1.96 * 0.02 / sqrt(3) = 0.02263
    stats = {0: 0.60, 1: 0.62, 2: 0.64}
    on = seed_runs.run([0, 1, 2], lambda s: None, [Gate("r", "mean", lambda s: Outcome(True, stats[s]), centre=0.625)])
    off = seed_runs.run([0, 1, 2], lambda s: None, [Gate("r", "mean", lambda s: Outcome(True, stats[s]), centre=0.65)])
    lo, hi = on.verdicts["r"]["band"]
    assert abs(hi - lo - 2 * seed_runs.family_z(1) * 0.02 / 3 ** 0.5) < 1e-9 and abs((lo + hi) / 2 - 0.625) < 1e-9
    assert on.verdicts["r"]["passed"] and not off.verdicts["r"]["passed"]  # 0.65 - 0.62 > 0.02263


def test_a_weak_tier_held_down_by_late_denials_across_the_seeds_fails_its_gate():
    """The reviewer's plant (2026-12-17): late filings back in the pool pull the weak tier to 9.5% on every seed."""
    centre = band_measures.registry_centre("dispute_recovery_rate")["weak"]
    for mean, passes in ((centre, True), (0.095, False)):   # contract: not a registry value -- the planted pool
        stats = {s: mean + d for s, d in enumerate((-0.01, 0.0, 0.01))}
        r = seed_runs.run(list(stats), lambda s: None, [Gate("w", "mean", lambda s: Outcome(True, stats[s]), centre=centre)])
        assert r.verdicts["w"]["passed"] is passes


def test_a_gate_judged_apart_counts_the_whole_family_and_widens_no_other_gate():
    """Scan revenue's three (the reviewer, 2026-12-18) and A4.07's blend: their width is the run's 17(a) family, the others' is without them."""
    stats = {0: 0.60, 1: 0.62, 2: 0.64}
    gate = lambda n, apart: Gate(n, "mean", lambda s: Outcome(True, stats[s]), centre=0.62, apart=apart)  # noqa: E731
    r = seed_runs.run([0, 1, 2], lambda s: None, [gate("a", False), gate("b", False), gate("c", True)])
    assert {n: r.verdicts[n]["family_k"] for n in "abc"} == {"a": 2, "b": 2, "c": 3}
    apart = {g.name.split("[")[0] for g in seed_runs._platform_gates() if g.apart}
    # the blend joined 2026-12-18 (owner asked for it), the spike by channel and year 2026-12-20 (ruling 20261220-1230)
    # A1.04 on the built shelves took its place 2026-12-20 (ruling 20261220-2200)
    # the 48 month gates joined 2026-12-21 (ruling 20261221-0400); they widen no other apart gate either (`Gate.alone`)
    assert apart == {"scan_revenue_on_built_shelves", "dispute_recovery_blended", "bucket3_spike", "a719_month_index"}


def test_17a_is_family_wise_over_the_gates_a_run_tests():
    # 17(a) amended (owner, 2026-12-05): z for 0.05 / k two-sided, k the 17(a) gates in the run
    assert abs(seed_runs.family_z(1) - 1.959964) < 1e-5 and abs(seed_runs.family_z(3) - 2.393980) < 1e-5
    stats = {0: 0.60, 1: 0.62, 2: 0.64}
    gates = [Gate(f"r{i}", "mean", lambda s: Outcome(True, stats[s]), centre=0.62) for i in range(3)]
    rec = seed_runs.run([0, 1, 2], lambda s: None, gates)
    v = rec.verdicts["r0"]
    lo, hi = v["band"]
    assert v["family_k"] == 3 and abs(hi - lo - 2 * seed_runs.family_z(3) * 0.02 / 3 ** 0.5) < 1e-9
    # a mean 2.1 standard errors under its centre: out at one test's 1.96, in at k = 3's 2.394
    off = Gate("o", "mean", lambda s: Outcome(True, 0.0), centre=0.62 + 2.1 * 0.02 / 3 ** 0.5)
    seeds = [{"passed": True, "statistic": x} for x in (0.60, 0.62, 0.64)]
    assert not seed_runs.judge(off, seeds, k=1)["passed"] and seed_runs.judge(off, seeds, k=3)["passed"]
    with pytest.raises(ValueError):
        seed_runs.family_z(0)


def test_a_17a_gate_never_fails_one_seed_and_is_never_centred_on_the_measurement():
    stats = {0: 0.9, 1: 0.61, 2: 0.62}  # seed 0 far out; the mean is judged, not the seed
    rec = seed_runs.run([0, 1, 2], lambda s: None, [Gate("r", "mean", lambda s: Outcome(True, stats[s]), centre=0.71)])
    assert all(o["passed"] for o in rec.outcomes["r"])
    assert rec.verdicts["r"]["band"] != [rec.verdicts["r"]["mean"]] * 2 and         abs(sum(rec.verdicts["r"]["band"]) / 2 - 0.71) < 1e-9


def test_a_mean_gate_takes_a_band_rule_or_a_centre_never_both():
    with pytest.raises(ValueError, match="not both"):
        Gate("m", "mean", lambda s: Outcome(True, 1.0), band=lambda n: (0, 1), centre=0.5)
    with pytest.raises(ValueError, match="not both"):
        Gate("m", "mean", lambda s: Outcome(True, 1.0))


def test_a_truth_reading_gate_cannot_record_a_statistic():
    g = Gate("ledger", "hard", lambda s: Outcome(True, 3.0), reads_truth=True)
    with pytest.raises(ValueError, match="reads truth"):
        seed_runs.run([0], lambda s: None, [g])


def test_a_mean_gate_that_reads_truth_needs_the_truth_side_store():
    g = Gate("m", "mean", lambda s: Outcome(True, 1.0), reads_truth=True, band=lambda n: (0, 1))
    with pytest.raises(ValueError, match="truth-side store"):
        seed_runs.run([0], lambda s: None, [g])


def test_a_run_with_no_gates_is_refused():
    with pytest.raises(ValueError, match="vacuously"):
        seed_runs.run([0], lambda s: None, [])


def test_a_seed_that_cannot_be_built_fails_the_run_loudly():
    def rebuild(s):
        if s == 1:
            raise harness.HarnessError("boom")
    with pytest.raises(harness.HarnessError):
        seed_runs.run([0, 1], rebuild, _stub_gates())


def test_the_record_is_written_with_commit_seeds_and_verdicts(tmp_path):
    rec = seed_runs.run([0, 1, 2], lambda s: None, _stub_gates())
    data = json.loads(seed_runs.write_record(rec, tmp_path).read_text())
    assert set(data) == {"commit", "inputs", "built_at", "mode", "seeds", "passed", "outcomes", "verdicts", "not_built", "measures", "acceptance", "failures",
                         "disaster_1", "plant_calendar", "band_spread"}
    assert data["seeds"] == [0, 1, 2]


# ── resuming the multi-seed run (a shutdown mid-run) ────────────────

def _interrupted(progress, seeds, stop_at):
    """A run cut off while rebuilding `stop_at`, as a shutdown would."""
    def rebuild(s):
        if s == stop_at:
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        seed_runs.run(seeds, rebuild, _stub_gates(hard_miss_seed=1), progress)


def test_each_finished_seed_is_saved_and_a_restart_skips_it(tmp_path):
    progress = tmp_path / "progress.jsonl"
    _interrupted(progress, [0, 1, 2, 3], stop_at=2)
    assert [json.loads(line)["seed"] for line in progress.read_text().splitlines()[1:]] == [0, 1]
    built = []
    rec = seed_runs.run([0, 1, 2, 3], built.append, _stub_gates(hard_miss_seed=1), progress)
    assert built == [2, 3], "a restart rebuilt a seed that had already finished"
    whole = seed_runs.run([0, 1, 2, 3], lambda s: None, _stub_gates(hard_miss_seed=1))
    assert rec.outcomes == whole.outcomes and rec.verdicts == whole.verdicts  # judged from saved results
    assert rec.verdicts["hard"]["failed_seeds"] == [1], "seed 1's saved failure was lost on resume"


def test_a_torn_last_line_is_dropped_and_that_seed_reruns(tmp_path):
    progress = tmp_path / "progress.jsonl"
    _interrupted(progress, [0, 1, 2], stop_at=2)
    text = progress.read_text()
    progress.write_text(text[: len(text) - 10])  # power cut mid-write of seed 1's line
    built = []
    seed_runs.run([0, 1, 2], built.append, _stub_gates(), progress)
    assert built == [1, 2]


@pytest.fixture
def inputs_repo(tmp_path, monkeypatch):
    """A repository holding every run input and one file that is none; seed_runs reads its commits."""
    repo = tmp_path / "repo"
    repo.mkdir()

    def write(path, text):
        f = repo / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8", newline="\n")

    def commit(path, text):
        write(path, text)
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", path], cwd=repo,
                       check=True, capture_output=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
    for p in seed_runs.RUN_INPUTS:
        write(p if Path(p).suffix else f"{p}/a.txt", "one")
    commit("DECISIONS.md", "one")
    real = seed_runs.inputs_key
    monkeypatch.setattr(seed_runs, "inputs_key", lambda: real(repo))
    monkeypatch.setattr(seed_runs, "ROOT", repo)
    return commit


@pytest.mark.parametrize("path", ["DECISIONS.md", "README.md", "docs/new.md"])
def test_a_commit_that_changes_no_run_input_keeps_the_finished_seeds(path, inputs_repo, tmp_path):
    progress, built = tmp_path / "progress.jsonl", []
    _interrupted(progress, [0, 1, 2], stop_at=2)
    before = seed_runs._commit()
    inputs_repo(path, "two")
    rec = seed_runs.run([0, 1, 2], built.append, _stub_gates(), progress)
    assert built == [2], "a finished seed was rebuilt"
    after = seed_runs._commit()
    assert after != before and rec.built_at == {0: before, 1: before, 2: after}


@pytest.mark.parametrize("path", seed_runs.RUN_INPUTS)
def test_a_commit_that_changes_a_run_input_voids_the_finished_seeds(path, inputs_repo, tmp_path):
    progress = tmp_path / "progress.jsonl"
    _interrupted(progress, [0, 1], stop_at=1)
    key = seed_runs.inputs_key()
    inputs_repo(path if Path(path).suffix else f"{path}/a.txt", "two")
    assert seed_runs.inputs_key() != key, "main() would name the same progress file"
    with pytest.raises(ValueError, match="not mixed"):
        seed_runs.run([0, 1], lambda s: pytest.fail("a seed was built"), _stub_gates(), progress)


def test_a_file_added_to_or_moved_within_an_input_voids_them(inputs_repo):
    keys = [seed_runs.inputs_key()]
    for path in ("generation/new.py", "cinderhaven/models/deep/new.sql"):
        inputs_repo(path, "one")
        keys.append(seed_runs.inputs_key())
    assert sorted(set(keys)) == sorted(keys)


def test_a_run_input_that_is_not_there_is_an_error(inputs_repo, monkeypatch):
    monkeypatch.setattr(seed_runs, "RUN_INPUTS", (*seed_runs.RUN_INPUTS, "gone.py"))
    with pytest.raises(ValueError, match="gone.py"):
        seed_runs.inputs_key()


def test_a_progress_file_keyed_on_its_commit_refuses(tmp_path):
    progress = tmp_path / "progress.jsonl"
    progress.write_text(json.dumps({"commit": seed_runs._commit(), "seeds": [0], "gates": [
        g.name for g in _stub_gates()]}) + "\n")
    with pytest.raises(ValueError, match="not mixed"):
        seed_runs.run([0], lambda s: None, _stub_gates(), progress)


def test_the_multi_seed_run_refuses_uncommitted_run_inputs(monkeypatch):
    monkeypatch.setattr(seed_runs, "_dirty_inputs", lambda: ["generation/seed_config.py"])
    monkeypatch.setattr(seed_runs, "run", lambda *a, **k: pytest.fail("the run started"))
    assert seed_runs.main(["--seeds", "2"]) == 2


# ── guard trips and the U2 run-seed verdict (owner, 2026-11-14) ─────

TRIP = {"guard": "void_deletion", "retailer": "RET-REGIONAL", "loss": 0.0163, "limit": 0.015}


def _tripping(trip_seed):
    def rebuild(s):
        if s == trip_seed:
            raise seed_runs.SeedNotBuilt(TRIP)
    return rebuild


def _world(s):  # a distinct, repeatable world per seed
    return {"raw.t": {"rows": 1, "hash": f"h{s}"}}


def test_a_guard_trip_is_that_seeds_result_and_the_run_goes_on(tmp_path):
    progress = tmp_path / "p.jsonl"
    rec = seed_runs.run([0, 1, 2], _tripping(1), _stub_gates(), progress, _world)
    assert rec.not_built == {1: TRIP}
    assert [o["seed"] for o in rec.outcomes["hard"]] == [0, 2], "gates judge the built seeds"
    assert sorted(rec.worlds) == [0, 2] and rec.repeat == {"repeat_of": 0, "world": _world(0)}
    built = []
    again = seed_runs.run([0, 1, 2], built.append, _stub_gates(), progress, _world)
    assert built == [] and again.not_built == {1: TRIP}, "a resume reran a saved seed, trip or repeat"


def test_repeat_mode_rebuilds_seed_zero_every_time():
    built = []
    rec = seed_runs.run([0, 0, 0], built.append, _stub_gates())
    assert built == [0, 0, 0] and len(rec.outcomes["hard"]) == 3


def test_the_u2_verdict_passes_deterministic_distinct_worlds_and_reports_trips_beside_it(tmp_path):
    rec = seed_runs.run([0, 1, 2], _tripping(1), _stub_gates(), None, _world)
    v = seed_runs.run_seed_machinery(rec, baseline=_world(0))
    assert v["passed"] and v["built"] == [0, 2] and v["guard_trips"] == {"1": TRIP}


def test_the_u2_verdict_fails_on_a_repeat_that_differs_twin_worlds_or_a_moved_seed_zero():
    worlds = iter([_world(0), _world(1), _world(9)])  # the repeat of seed 0 comes back different
    rec = seed_runs.run([0, 1], lambda s: None, _stub_gates(), None, lambda s: next(worlds))
    assert not seed_runs.run_seed_machinery(rec, _world(0))["deterministic"]
    rec = seed_runs.run([0, 1], lambda s: None, _stub_gates(), None, lambda s: _world(0))
    assert not seed_runs.run_seed_machinery(rec, _world(0))["distinct"]
    rec = seed_runs.run([0, 1], lambda s: None, _stub_gates(), None, _world)
    assert not seed_runs.run_seed_machinery(rec, _world(5))["seed0_is_baseline"]


def test_the_pre_u9_baseline_is_the_u2_baseline_plus_u8s_columns_and_empty_tables():
    """Fifty tables byte-identical, U8's five with new columns on the same rows, 21 new and empty: nothing else."""
    fx = seed_runs.ROOT / "tests" / "fixtures"
    old = json.loads((fx / "world_hashes_before_u2.json").read_text())["tables"]
    new = json.loads((fx / "world_hashes_before_u9.json").read_text())["tables"]
    assert {t for t in old if new[t] != old[t]} == {
        "raw.retailers", "raw.distributors", "raw.retailer_chargebacks", "raw.distributor_chargebacks",
        "raw.shopify_orders"}
    assert all(new[t]["rows"] == old[t]["rows"] for t in old)
    added = set(new) - set(old)
    assert len(added) == 21 and all(new[t]["rows"] == 0 for t in added)


#: The tables U9 moves on seed 0, against the pre-U9 baseline (DECISIONS 2026-12-04): costing only, every one named.
U9_MOVED = {"costing.dim_inventory_lots", "costing.fct_inventory_snapshot", "costing.fct_lot_balances",
            "costing.fct_lot_shipments", "costing.fct_product_costs", "costing.fct_production_runs",
            "costing.fct_supplier_invoices", "costing.dim_suppliers",
            # 5(a): partials recover A6.20's 40-60%; the same rows, their recovered dollars only
            "raw.distributor_disputes", "raw.retailer_disputes",
            # R1 step 1 (DECISIONS 2026-12-08): the 39-size catalogue moves every SKU-keyed table, and every table
            # drawn after a per-SKU draw on a shared stream: seed_shared's one rng runs product_master, then stores,
            # deduction codes and EDI requirements (the last two move rows, not only values). Step 3 re-streams.
            # R1 step 2 moves four already named here: product_master (A2.20 weights, A2.21 case, new columns),
            # retailer_shipments (A2.07 pallets), and costing's product costs and inventory snapshot, which read them.
            # R1 step 3a re-streams DEFECT_SEED (the check-digit plant has its own stream): product_master's missing
            # fields and quality scores move, and with them disputes, evidence, chargebacks and costing's two tables.
            # R1 step 3b adds the two club packs: product_master, copack config and history gain their rows.
            # R1 step 3c derives the SKU-keyed lists: A2.09's archetypes move distribution_log and scan_data (and, on
            # seed_shared's one rng, price_history and promotions), so costing moves; copack's three SKU tables move.
            # R1 step 3d gives every mechanism its own stream (seed_shared's eleven, history, Shopify orders, scan, DTC
            # cost) and budgets the went-dark pick under the guard: every table on a moved stream moves, product_master
            # does not. From here a catalogue change no longer moves stores, deduction codes or EDI requirements.
            # R5 part 1 (DECISIONS 2026-12-09) puts A7.04's doors, A7.26's authorizations and A7.03's velocity on
            # the full grid: stores, distribution_log, scan_data, voidfinder's addresses and costing move.
            # R5 part 2 re-plants the voids inside the assortments: distribution_log, scan_data and costing move.
            # The rulings of 2026-12-10 build A5.30's two co-packers and an ingredient supplier: costing's suppliers move.
            # The rulings of 2026-12-16 give DPI A9.11's net 30 (was 21): raw.distributors moves.
            "copack.production_schedule", "copack.sku_inventory", "copack.sku_production_config",
            "raw.distribution_log", "raw.distributor_chargebacks", "raw.distributor_deductions",
            "raw.distributor_order_lines", "raw.distributor_orders", "raw.distributor_remittances",
            "raw.distributor_shipment_lines", "raw.distributor_shipments", "raw.distributors", "raw.price_history",
            "raw.product_master",
            "raw.product_master_history", "raw.promotions", "raw.retailer_chargebacks",
            "raw.retailer_deduction_codes", "raw.retailer_deductions", "raw.retailer_dispute_evidence",
            "raw.retailer_edi_requirements", "raw.retailer_order_lines", "raw.retailer_orders",
            "raw.retailer_pack_records", "raw.retailer_post_audit_claims", "raw.retailer_receipt_lines",
            "raw.retailer_remittances", "raw.retailer_requirements", "raw.retailer_rules",
            "raw.retailer_shipment_lines", "raw.retailer_shipments", "raw.scan_data", "raw.shopify_chargebacks",
            "raw.shopify_order_lines", "raw.shopify_orders", "raw.shopify_payouts", "raw.shopify_refunds",
            "raw.shopify_transactions", "raw.sku_costs", "raw.sku_distributors", "raw.stores",
            "voidfinder.store_addresses"}


def test_u9s_baseline_moves_only_the_tables_it_names():
    """Same 76 tables; the seven costing tables, 5(a)'s two dispute tables and R1 step 1's tables moved, every other
    table identical."""
    fx = seed_runs.ROOT / "tests" / "fixtures"
    old = json.loads((fx / "world_hashes_before_u9.json").read_text())["tables"]
    new = json.loads((fx / "world_hashes_u9.json").read_text())["tables"]
    assert set(new) == set(old)
    assert {t for t in old if new[t] != old[t]} == U9_MOVED


#: The tables U13 moves on seed 0, against U9's baseline (DECISIONS 2026-12-17), every one named.
#: Step 1, wholesale volume on the ladder: orders and all that follows them, and costing on the units they ship.
U13_MOVED = {
    "copack.sku_inventory", "costing.dim_inventory_lots", "costing.fct_inventory_snapshot",
    "costing.fct_lot_balances", "costing.fct_lot_shipments", "costing.fct_product_costs",
    "costing.fct_production_runs", "costing.fct_supplier_invoices", "raw.amazon_fees",
    "raw.amazon_order_lines", "raw.amazon_orders", "raw.distributor_chargebacks",
    "raw.distributor_deductions", "raw.distributor_disputes", "raw.distributor_order_lines",
    "raw.distributor_orders", "raw.distributor_remittances", "raw.distributor_shipment_lines",
    "raw.distributor_shipments", "raw.marketplace_accounts", "raw.retailer_chargebacks",
    "raw.retailer_deductions", "raw.retailer_dispute_evidence", "raw.retailer_disputes",
    "raw.retailer_order_lines", "raw.retailer_orders", "raw.retailer_pack_records",
    "raw.retailer_post_audit_claims", "raw.retailer_receipt_lines", "raw.retailer_remittances",
    "raw.retailer_shipment_lines", "raw.retailer_shipments", "raw.sku_costs", "raw.small_account_order_lines",
    "raw.small_account_orders", "raw.small_account_receipt_lines", "raw.small_account_remittances",
    "raw.small_account_shipment_lines", "raw.small_account_shipments", "raw.small_accounts"}


def test_u13s_baseline_moves_only_the_tables_it_names():
    fx = seed_runs.ROOT / "tests" / "fixtures"
    old = json.loads((fx / "world_hashes_u9.json").read_text())["tables"]
    new = json.loads((fx / "world_hashes_u13.json").read_text())["tables"]
    assert set(new) == set(old)
    assert {t for t in old if new[t] != old[t]} == U13_MOVED


#: The tables U10's store sales move on seed 0, against U13's baseline (DECISIONS 2026-12-19). The re-vendored
#: bundle (A7.04's doors, the real units, the ledger): stores, their addresses and authorizations, scan data, costing and
#: Amazon's orders. Ship notices at A5.19's rate and distributors' proof of delivery: retailer shipments, both dispute
#: tables and their evidence. A11.29's trade: small accounts' remittances, and their orders' new trade_allowance column
#: (2026-12-19: that table alone moved, and its old columns hash as they did).
#: A7.19's seasonality moves every order table, what follows an order, and scan data again. Orders that follow sales
#: (2026-12-20) add the club packs' prices and costs, and A4.05's type names move the retailers' codes and rules.
#: Promotions run only where the size is carried (2026-12-20): raw.promotions.
#: tables U10 builds that no earlier baseline holds: A7.10's submissions and what a placement costs
U10_ADDED = {"raw.item_submissions", "raw.item_submission_lines", "raw.placement_costs",
             "raw.po_revisions"}  # the PO lifecycle (R6, 2026-12-21)
U10_MOVED = {
    "copack.production_schedule", "copack.sku_inventory", "copack.sku_production_config", "raw.product_master",
    "raw.product_master_history", "costing.dim_inventory_lots", "costing.fct_inventory_snapshot",
    "costing.fct_lot_balances", "costing.fct_lot_shipments", "costing.fct_product_costs",
    "costing.fct_production_runs", "costing.fct_supplier_invoices", "raw.amazon_fees", "raw.amazon_order_lines",
    "raw.amazon_orders", "raw.distribution_log", "raw.distributor_chargebacks", "raw.distributor_deductions",
    "raw.distributor_disputes", "raw.distributor_order_lines", "raw.distributor_orders",
    "raw.distributor_remittances", "raw.distributor_shipment_lines", "raw.distributor_shipments", "raw.price_history",
    "raw.promotions", "raw.retailer_chargebacks", "raw.retailer_deduction_codes", "raw.retailer_deductions", "raw.retailer_dispute_evidence",
    "raw.retailer_disputes", "raw.retailer_order_lines", "raw.retailer_orders", "raw.retailer_pack_records",
    "raw.retailer_post_audit_claims", "raw.retailer_receipt_lines", "raw.retailer_remittances", "raw.retailer_rules",
    "raw.retailer_shipment_lines", "raw.retailer_shipments", "raw.scan_data", "raw.shopify_chargebacks",
    "raw.shopify_order_lines", "raw.shopify_orders", "raw.shopify_payouts", "raw.shopify_refunds",
    "raw.shopify_subscriptions", "raw.shopify_transactions", "raw.sku_costs", "raw.sku_distributors",
    "raw.small_account_order_lines", "raw.small_account_orders", "raw.small_account_receipt_lines",
    "raw.small_account_remittances", "raw.small_account_shipment_lines", "raw.small_account_shipments",
    "raw.small_accounts", "raw.stores",
    "voidfinder.store_addresses"}


def test_u10s_baseline_moves_only_the_tables_it_names():
    fx = seed_runs.ROOT / "tests" / "fixtures"
    old = json.loads((fx / "world_hashes_u13.json").read_text())["tables"]
    new = json.loads((fx / "world_hashes_u10.json").read_text())["tables"]
    assert set(new) - set(old) == U10_ADDED and not set(old) - set(new)
    assert {t for t in old if new[t] != old[t]} == U10_MOVED


#: The tables U11 moves on seed 0, against U10's baseline. Slice 2 planted nothing and moved none. A4.01's pool on every
#: channel's gross (DECISIONS 2026-12-22, "A4.01's base on seed 0", which says why each one follows) moves twelve; slice 4's promo calendar
#: moves raw.promotions; slice 3's written revisions move the orders, what follows them and costing; slice 6a corrects
#: the product file and its history and plants the setup errors (DECISIONS 2026-12-23).
U11_MOVED = {
    "copack.sku_inventory", "costing.dim_inventory_lots", "costing.fct_inventory_snapshot", "costing.fct_lot_balances",
    "costing.fct_lot_shipments", "costing.fct_product_costs", "costing.fct_production_runs",
    "costing.fct_supplier_invoices", "raw.distributor_chargebacks", "raw.distributor_deductions",
    "raw.distributor_disputes", "raw.distributor_order_lines", "raw.distributor_orders", "raw.distributor_remittances",
    "raw.distributor_shipment_lines", "raw.distributor_shipments", "raw.placement_costs", "raw.po_revisions", "raw.product_master", "raw.product_master_history",
    "raw.promotions", "raw.retailer_chargebacks", "raw.retailer_deductions", "raw.retailer_dispute_evidence",
    "raw.retailer_disputes", "raw.retailer_order_lines", "raw.retailer_orders", "raw.retailer_pack_records",
    "raw.retailer_post_audit_claims", "raw.retailer_receipt_lines", "raw.retailer_remittances",
    "raw.retailer_shipment_lines", "raw.retailer_shipments", "raw.small_account_order_lines", "raw.small_account_orders",
    "raw.small_account_receipt_lines", "raw.small_account_remittances", "raw.small_account_shipment_lines",
    "raw.small_account_shipments",
    # slices 11 and 11a (DECISIONS 2026-12-24): other sellers on Amazon, the price policy and monitor, and subscriptions that end
    "raw.amazon_3p_listings", "raw.amazon_buy_box", "raw.amazon_fees", "raw.amazon_order_lines", "raw.amazon_orders", "raw.map_policy",
    "raw.map_price_monitor", "raw.marketplace_events", "raw.shopify_subscription_cancellations",
    # slice 12, disaster 2 (DECISIONS 2026-12-25): the shops' orders on the own site, their accounts, and the price policy's flags
    "raw.map_violations", "raw.shopify_chargebacks", "raw.shopify_order_lines", "raw.shopify_orders", "raw.shopify_payouts", "raw.shopify_refunds",
    "raw.shopify_transactions", "raw.small_accounts",
    # slice 11, disaster 1 (DECISIONS 2026-12-25): the center's stores sell out and sell at 40 times
    "raw.scan_data"}


def test_u11s_baseline_adds_four_tables_and_moves_only_the_tables_it_names():
    fx = seed_runs.ROOT / "tests" / "fixtures"
    old = json.loads((fx / "world_hashes_u10.json").read_text())["tables"]
    new = json.loads(seed_runs.U2_BASELINE.read_text())["tables"]
    assert set(new) - set(old) == {"raw.error_events", "raw.distributor_mcb_windows", "raw.wholesale_returns", "raw.deduction_type_changes"} and not set(old) - set(new)
    assert new["raw.error_events"]["rows"]           # the errors somebody found, since the last ledger step (2026-12-31)
    assert new["raw.wholesale_returns"]["rows"]      # loads ship over (slice 5), and a case-pack slip comes back
    assert {t for t in old if new[t] != old[t]} == U11_MOVED


def test_seed_all_exit_3_with_a_report_becomes_guard_tripped(monkeypatch):
    def fake_run(cmd, cwd=None, env=None):
        Path(env["CINDERHAVEN_GUARD_REPORT"]).write_text(json.dumps(TRIP))
        return subprocess.CompletedProcess(cmd, harness.GUARD_TRIP_EXIT)
    monkeypatch.setattr(harness.subprocess, "run", fake_run)
    with pytest.raises(harness.GuardTripped) as e:
        harness._run("seed_all.py", ["x"], {k: "v" for k in harness.KEYS}, ROOT, [], 9)
    assert e.value.detail == TRIP


CAME_BACK = {"guard": harness.DISASTER_1, "why": "cancels"}


def came_back(monkeypatch, seed):
    """run_seed with every process stubbed: each build's (disaster 1 held off?, what seed_all.py then does)."""
    ran = []

    def fake_run(cmd, cwd=None, env=None):
        off = env.get(harness.DISASTER_1_OFF)
        ran.append(off)
        if not off:
            Path(env["CINDERHAVEN_GUARD_REPORT"]).write_text(json.dumps(CAME_BACK))
            return subprocess.CompletedProcess(cmd, harness.GUARD_TRIP_EXIT)
        Path(env["CINDERHAVEN_LEGS_REPORT"]).write_text(json.dumps({"legs": {"why": off}}))
        return subprocess.CompletedProcess(cmd, 0)
    for name, stub in (("harness_values", lambda: {k: "v" for k in harness.KEYS}), ("guard", lambda _v: None), ("apply_roles", lambda _v: None),
                       ("plant_preserved", lambda _v: None), ("LEGS", {})):
        monkeypatch.setattr(harness, name, stub)
    monkeypatch.setattr(harness.subprocess, "run", fake_run)
    monkeypatch.setenv(harness.DISASTER_1_OFF, "jars")                 # a stray value in the shell never reaches a build
    try:
        harness.run_seed(seed)
        return ran, harness.LEGS
    except harness.GuardTripped as e:
        return ran, e.detail


def test_a_world_disaster_1_comes_back_from_is_built_again_without_it_and_run_seed_0_stops(monkeypatch):
    assert came_back(monkeypatch, 7) == ([None, "cancels"], {7: {"legs": {"why": "cancels"}}})
    # seed 12 has too few of the size to leave (ruling 20261225-0230, condition 5; the owner's yes of 2026-12-24)
    assert came_back(monkeypatch, 12) == ([None, "cancels"], {12: {"legs": {"why": "cancels"}}})
    assert came_back(monkeypatch, 0) == ([None], CAME_BACK)


@pytest.mark.parametrize("weeks, word", [(None, None), (1, 0), (2, 0), (3, 1)])
def test_a_world_whose_calendar_the_lost_weeks_changed_says_so_and_over_two_weeks_the_run_fails(monkeypatch, capsys, weeks, word):
    def fake_run(cmd, cwd=None, env=None):
        if weeks:
            Path(env["CINDERHAVEN_CALENDAR_REPORT"]).write_text(str(weeks))
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(harness, "CALENDAR", {})
    monkeypatch.setattr(harness.subprocess, "run", fake_run)
    monkeypatch.setattr(harness, "child_env", lambda *_a: {})
    harness._run("seed_all.py", ["x"], {}, Path("."), [], 14)
    said = {} if word is None else {14: harness.CALENDAR_WORDS[word]}
    assert harness.CALENDAR == said and str(weeks) not in "".join(said.values())
    assert seed_runs.RunRecord(commit="c", seeds=[14], calendar=said).passed is (word != 1)


def test_the_owner_accepted_world_19s_calendar_by_name_and_no_other_worlds():
    past, small = harness.CALENDAR_WORDS[1], harness.CALENDAR_WORDS[0]
    run = lambda **said: seed_runs.RunRecord(commit="c", seeds=list(range(30)), calendar={int(s[1:]): w for s, w in said.items()})  # noqa: E731
    assert run(s19=past, s2=small).passed and run(s19=past).past_the_calendars_limit == []
    assert not run(s19=past, s18=past).passed and run(s19=past, s18=past).past_the_calendars_limit == [18]
    assert harness.WEEKS_IT_MAY_CHANGE == 2, "the limit did not move for it"


def test_a_run_with_such_a_world_says_so_first_and_is_a_rehearsal(monkeypatch, capsys, tmp_path):
    at = {"disaster 1": True, "Kroger": True, "Sprouts": False}
    legs = {0: {"why": None, **at}, 4: {"why": "cancels", **dict.fromkeys(at, False)}}
    rec = seed_runs.RunRecord(commit="c", seeds=[0, 4], legs=legs)
    assert not rec.passed and rec.came_back == [4] and seed_runs.RunRecord(commit="c", seeds=[0], legs={0: legs[0]}).passed
    lines = seed_runs.legs_table(legs)
    assert lines[0].startswith("A REHEARSAL, NOT A CLOSE RUN") and lines[2].startswith("  seed 4: fewer subscriptions")
    assert lines[1].endswith("is wholly off in 1 of 2 worlds: an average of its figures is over 1 worlds")
    assert "  Kroger: seeds 0" in lines and "  Sprouts: seeds none" in lines and seed_runs.legs_table({}) == []


def test_the_four_worlds_the_owner_accepted_do_not_make_a_rehearsal_and_a_new_one_or_a_new_reason_does():
    off = {1: "cancels", 3: "shelf", 8: "shelf", 12: "cancels"}
    at = lambda gone: {s: {"why": gone.get(s), "disaster 1": s not in gone} for s in range(30)}  # noqa: E731
    run = lambda gone: seed_runs.RunRecord(commit="c", seeds=list(range(30)), legs=at(gone))  # noqa: E731
    assert run(off).passed and run(off).came_back == []
    assert seed_runs.legs_table(at(off))[0] == "disaster 1 is wholly off in 4 of 30 worlds: an average of its figures is over 26 worlds"
    for gone, back in (({**off, 7: "pool"}, [7]), ({**off, 26: "calendar"}, [26]), ({**off, 12: "shelf"}, [12])):
        assert not run(gone).passed and run(gone).came_back == back
        assert seed_runs.legs_table(at(gone))[0].startswith("A REHEARSAL, NOT A CLOSE RUN: disaster 1 came back in 1 worlds")


def test_the_void_guard_message_prints_the_limit_it_enforces():
    sys.path.insert(0, str(ROOT / "generation"))
    src = (ROOT / "generation" / "seed_void_patterns.py").read_text(encoding="utf-8")
    assert "MAX_RETAILER_REVENUE_DELETION = 0.015" in src
    ns: dict = {}
    cls_src = src[src.index("class DeletionGuardTripped"):src.index("def check_deletion_guard")]
    exec(cls_src, ns)
    msg = str(ns["DeletionGuardTripped"]("RET-REGIONAL", 0.0163, 0.015))
    assert "(limit 1.5%)" in msg and "1.63%" in msg, msg


def _seed_all_with_build_results(monkeypatch, fresh, tmp_path, statuses):
    monkeypatch.setenv("DATABASE_URL", "host=localhost port=5999 dbname=w user=g password=x")
    sys.path.insert(0, str(ROOT / "generation"))
    seed_all = fresh("seed_config", "seed_all")
    monkeypatch.setattr(seed_all, "DBT_PROJECT", tmp_path)
    (tmp_path / "target").mkdir()

    def failing_build(*args):
        rows = [{"unique_id": f"node.{i}", "status": s} for i, s in enumerate(statuses)]
        (tmp_path / "target" / "run_results.json").write_text(json.dumps({"results": rows}))
        raise seed_all.SeedError("dbt build failed (exit 1)")
    monkeypatch.setattr(seed_all, "run_dbt", failing_build)
    return seed_all


def test_a_dbt_build_whose_tests_fail_is_a_recorded_refusal(monkeypatch, fresh, tmp_path):
    seed_all = _seed_all_with_build_results(monkeypatch, fresh, tmp_path, ["pass", "fail", "skipped"])
    with pytest.raises(seed_all.DbtTestsFailed) as e:
        seed_all.full_build()
    assert e.value.tests == ["node.1"]


def test_a_dbt_build_with_an_error_fails_loudly(monkeypatch, fresh, tmp_path):
    seed_all = _seed_all_with_build_results(monkeypatch, fresh, tmp_path, ["fail", "error"])
    with pytest.raises(seed_all.SeedError) as e:
        seed_all.full_build()
    assert not isinstance(e.value, seed_all.DbtTestsFailed)


def test_poisson_band_is_the_ruled_rule():
    # U18 (2026-10-20): at 30 seeds a window mean of 7.84 holds within +/- 1.00.
    lo, hi = seed_runs.poisson_band(7.84, 30)
    assert round(hi - 7.84, 2) == 1.00 and round(7.84 - lo, 2) == 1.00
    # It moves with the count: four times the seeds halves the band.
    lo4, hi4 = seed_runs.poisson_band(7.84, 120)
    assert abs((hi4 - lo4) * 2 - (hi - lo)) < 1e-9


# ── cross-repo references ───────────────────────────────────────────

def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def pinned_repo(tmp_path):
    repo = tmp_path / "ext"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "gate.py").write_bytes(b"print('ok')\n")
    _git(repo, "add", "gate.py")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "pin")
    import hashlib
    sha = hashlib.sha256((repo / "gate.py").read_bytes()).hexdigest()
    return external_ref.ExternalRef(repo, _git(repo, "rev-parse", "HEAD"), "gate.py", sha)


def test_an_external_file_at_its_pin_resolves(pinned_repo):
    assert external_ref.resolve(pinned_repo).name == "gate.py"


def test_an_external_reference_with_no_checkout_fails_loudly(pinned_repo, tmp_path):
    ref = external_ref.ExternalRef(tmp_path / "nowhere", pinned_repo.commit, "gate.py", pinned_repo.sha256)
    with pytest.raises(external_ref.ExternalRefError, match="no checkout"):
        external_ref.resolve(ref)


def test_an_external_reference_at_another_commit_fails_loudly(pinned_repo):
    (pinned_repo.repo / "other.txt").write_text("x")
    _git(pinned_repo.repo, "add", "other.txt")
    _git(pinned_repo.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "move")
    with pytest.raises(external_ref.ExternalRefError, match="pinned"):
        external_ref.resolve(pinned_repo)


def test_an_external_file_edited_in_place_fails_loudly(pinned_repo):
    (pinned_repo.repo / "gate.py").write_text("print('changed')\n")
    with pytest.raises(external_ref.ExternalRefError, match="local changes"):
        external_ref.resolve(pinned_repo)


@pytest.mark.parametrize("guard,built", [("dbt_tests", [10]), ("void_deletion", [])])
def test_a_seed_whose_dbt_tests_failed_gets_its_skipped_models_before_it_is_measured(guard, built, monkeypatch):
    """dbt build skips every model below a failed test, so seed 10's marts were missing when it was measured (2026-12-02)."""
    def refuse(seed):
        raise harness.GuardTripped("seed_all.py", {"guard": guard})
    ran = []
    monkeypatch.setenv("CINDERHAVEN_WORLD_CACHE_OFF", "1")  # no database here: the build path alone
    monkeypatch.setattr(harness, "run_seed", refuse)
    monkeypatch.setattr(harness, "run_models", ran.append)
    with pytest.raises(seed_runs.SeedNotBuilt):
        seed_runs._platform_rebuild(10)
    assert ran == built
