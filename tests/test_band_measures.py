"""Every band test's measured value is saved at every seed whose models built (owner, 2026-11-14)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

import band_measures
import seed_runs
from seed_runs import Gate, Outcome, SeedNotBuilt

ROOT = Path(__file__).resolve().parent.parent


def _gates():
    return [Gate("hard_stub", "hard", lambda s: Outcome(passed=True))]


def _rows(v):
    return {"m": {"k": [v, 0.0, 1.0]}}


# ── fast tier ───────────────────────────────────────────────────────

def test_every_dbt_band_test_has_a_measure():
    band_tests = {f"cinderhaven/tests/{p.name}" for p in (ROOT / "cinderhaven" / "tests").glob("*_in_band.sql")}
    measured = {path for path, _ in band_measures.MEASURES.values()}
    assert band_tests, "no band tests found: the glob is wrong"
    assert band_tests <= measured, sorted(band_tests - measured)
    assert "tests/test_costing_integrity.sql" in measured  # its 2% invoices-vs-COGS band
    for path in measured:
        assert (ROOT / path).exists(), path


def test_measures_are_saved_for_built_seeds_and_for_a_seed_refused_only_by_dbt_tests(tmp_path):
    def rebuild(s):
        if s == 1:
            raise SeedNotBuilt({"guard": "void_deletion", "retailer": "R", "loss": 0.02, "limit": 0.015})
        if s == 2:
            raise SeedNotBuilt({"guard": "dbt_tests", "tests": ["t"]})
    progress = tmp_path / "p.jsonl"
    rec = seed_runs.run([0, 1, 2], rebuild, _gates(), progress, measure=lambda s: _rows(0.1 * s))
    assert sorted(rec.measures) == [0, 2]  # the void trip stopped before any model built
    saved = [json.loads(line) for line in progress.read_text().splitlines()[1:]]
    assert ["measures" in e for e in saved] == [True, False, True]


def test_resumed_seeds_keep_their_saved_measures(tmp_path):
    progress = tmp_path / "p.jsonl"
    seed_runs.run([0, 1], lambda s: None, _gates(), progress, measure=lambda s: _rows(0.5))
    rec = seed_runs.run([0, 1], lambda s: pytest.fail("finished seeds must not rebuild"), _gates(), progress,
                        measure=lambda s: pytest.fail("finished seeds must not re-measure"))
    assert rec.measures == {0: _rows(0.5), 1: _rows(0.5)}


def test_the_spread_reports_the_observed_range_and_the_seeds_out_of_band():
    entries = [{"seed": 0, "measures": _rows(0.5)}, {"seed": 3, "measures": _rows(1.2)},
               {"seed": 4, "measures": _rows(-0.1)}]
    s = band_measures.spread(entries)["m"]["k"]
    assert s == {"min": -0.1, "max": 1.2, "band": [0.0, 1.0], "seeds": 3, "out_of_band_seeds": [3, 4]}


def test_the_seed_band_is_the_rule_worked_by_hand():
    # centre 0.5 from the registry; values 1, 2, 3 have sd 1: half = 1.96
    assert band_measures.seed_band(0.5, [1.0, 2.0, 3.0]) == (round(0.5 - 1.96, 5), round(0.5 + 1.96, 5))


def test_the_recovery_centre_is_a4_07_and_a6_20s_and_never_the_runs_mean():
    centres = band_measures.registry_centre("dispute_recovery_rate")
    assert centres == {"strong": 0.625, "moderate": 0.275, "weak": 0.125}  # won + partial x 50%, pending at 0
    for tier, by_seed in band_measures.SEED_VALUES["values"]["dispute_recovery_rate"].items():
        lo, hi = band_measures.restated("dispute_recovery_rate")[tier]
        assert abs((lo + hi) / 2 - centres[tier]) < 1e-5
        assert abs((lo + hi) / 2 - sum(by_seed.values()) / len(by_seed)) > 1e-5, tier


def test_the_runner_can_load_the_measures_as_a_script_does():
    """seed_runs.py runs as `python tests/seed_runs.py`: only tests/ is on its path, not pytest's pythonpath."""
    import subprocess
    import sys
    # -E -P, not -I: drop PYTHONPATH and the cwd as the runner's own path does, but keep site-packages wherever the
    # interpreter installs them. -I also drops user site-packages, which is where a per-user (Microsoft Store) Python
    # keeps every package, so the test failed locally and passed in CI on the same code (owner, 2026-12-08).
    r = subprocess.run([sys.executable, "-E", "-P", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import band_measures",
                        str(ROOT / "tests")], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-800:]


def test_a_measure_with_no_registered_centre_has_none():
    with pytest.raises(KeyError, match="no registry centre"):
        band_measures.registry_centre("supplier_fees_vs_goods")


BANDED = sorted(set(band_measures.SEED_VALUES["values"]) | set(band_measures.SANITY_BOUNDS))


@pytest.mark.parametrize("name", BANDED)
def test_the_band_a_test_types_is_the_rules(name):
    text = (ROOT / band_measures.MEASURES[name][0]).read_text(encoding="utf-8")
    for key, (lo, hi) in band_measures.restated(name).items():
        want = f"('{key}', {lo}, {hi})" if name == "dispute_recovery_rate" else f"BETWEEN {lo:.5f} AND {hi:.5f}"
        assert want in text, f"{name}[{key}]: the test does not hold {want}"


def test_the_recovery_test_records_a_seeds_miss_and_never_fails_the_build():
    text = (ROOT / band_measures.MEASURES["dispute_recovery_rate"][0]).read_text(encoding="utf-8")
    assert text.lstrip().startswith("{{ config(severity='warn') }}")


@pytest.mark.parametrize("name", BANDED)
def test_a_value_just_outside_a_band_is_out(name):
    for key, (lo, hi) in band_measures.restated(name).items():
        for moved in (lo - 1e-4, hi + 1e-4):
            assert band_measures.out_of_band({name: {key: [moved, lo, hi]}}) == {name: [key]}


def test_a_missing_value_counts_as_out_of_band():
    assert band_measures.out_of_band({"m": {"k": [None, 0.0, 1.0], "j": [0.5, 0.0, 1.0]}}) == {"m": ["k"]}


def test_the_record_carries_the_spread(tmp_path):
    rec = seed_runs.run([0, 1], lambda s: None, _gates(), measure=lambda s: _rows(0.2 + s))
    data = json.loads(seed_runs.write_record(rec, tmp_path).read_text())
    assert data["band_spread"]["m"]["k"]["out_of_band_seeds"] == [1]
    assert data["measures"]["0"] == _rows(0.2)


# ── database tier: each measure agrees with its own test ────────────

@pytest.mark.db
@pytest.mark.parametrize("name", sorted(band_measures.MEASURES))
def test_a_measure_is_out_of_band_exactly_where_its_test_fails(db, name):
    """On the harness's world, the keys a measure puts out of band are as many as the rows its test
    returns. Reads the dbt test as dbt last compiled it (the harness build writes target/)."""
    path, _ = band_measures.MEASURES[name]
    measured = band_measures.measure(db)[name]
    assert measured, f"{name} measured no rows"
    bad = band_measures.out_of_band({name: measured}).get(name, [])
    with db.cursor() as cur:
        if path.startswith("cinderhaven/"):
            compiled = ROOT / "cinderhaven" / "target" / "compiled" / "cinderhaven" / "tests" / Path(path).name
            assert compiled.exists(), f"{compiled} missing: rebuild the harness world first"
            cur.execute(compiled.read_text(encoding="utf-8"))
            failing = cur.fetchall()
            assert len(failing) == len(bad), (failing, bad)
        else:
            cur.execute((ROOT / path).read_text(encoding="utf-8"))
            checks = [r[0] for r in cur.fetchall()]
            line = {"lot_cost_vs_cogs": "lot cost of units sold vs COGS outside 0.01pct",
                    "supplier_fees_vs_goods": "supplier fees vs goods outside band"}[name]
            assert (line in checks) == bool(bad), (checks, bad)
    db.rollback()


def test_amazons_margin_bounds_and_the_small_accounts_trade_rate_are_the_registrys():
    """A restated A11.32 band, or trade rate, that the SQL does not follow fails here (plan U13)."""
    sys.path.insert(0, str(ROOT / "generation"))
    import realism_bundle
    bundle = realism_bundle.load()
    band = bundle.printed("group9_ledger", "A11.32", "A11.32's window band, A11.30's ACoS band by A2.20's weights")
    text = (ROOT / "cinderhaven/tests/assert_channel_contribution_margin_in_band.sql").read_text(encoding="utf-8")
    for sql in (text, band_measures.MEASURES["channel_contribution_margin"][1]):
        got = re.findall(r"channel = 'Amazon' then (-?[\d.]+)", sql)
        assert [round(float(x) * 100, 4) for x in got] == [round(v, 1) for v in band]
    mart = (ROOT / "cinderhaven/models/marts/mart_channel_contribution.sql").read_text(encoding="utf-8")
    rates = re.findall(r"select ([\d.]+) \* gross_revenue from invoiced where channel_type = 'small_account'", mart)
    assert [float(x) for x in rates] == [bundle.constant("group9_ledger", "TRADE")]


def test_the_trade_leakage_rate_is_on_invoiced_dollars_in_the_test_and_its_mirror():
    """A1.01 is shipped and invoiced gross (owner, 2026-12-21): the leakage rate's denominator is shipped units at their
    order lines' price, in the dbt test and in the measure that restates it."""
    path, sql = band_measures.MEASURES["trade_leakage_rate"]
    test = (ROOT / path).read_text(encoding="utf-8")
    for text in (sql, test.split("with leakage as", 1)[1]):
        assert "total_value" not in text and text.count("least(l.units_shipped, ol.units_current) * ol.unit_price") == 2
