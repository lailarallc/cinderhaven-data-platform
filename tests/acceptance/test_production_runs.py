"""A5.29's minimum economic run and A5.21's plant stockout share, on the built world. PYTEST_DONT_REWRITE

The minimum is per run and per size (owner, 2026-12-21, ruling 20261221-0230): 2,000 units in-house, 5,000 co-packed,
launch builds included. A5.29's run floor, two of those a year on a recipe's sizes together, is the catalogue's rule and is
not read here. A5.21's share is every size-week with nothing on hand; it sits on the expected-red list until U10 builds the
manufacturer's outages and judges it across seeds.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ANCHORS = Path(__file__).resolve().parents[2] / "vendor" / "realism" / "anchors.yml"
ROOM = 0.0025  # contract: not a registry value -- half of A5.21's own printed step, half a point


def _row(anchor: str) -> str:
    return next(r["value"] for r in yaml.safe_load(ANCHORS.read_text(encoding="utf-8")) if r["anchor_id"] == anchor)


def minimum_runs() -> dict[str, int]:
    """{mode: units}, from A5.29's text."""
    a, b = re.search(r"Minimum economic run: in-house ([\d,]+) units.*?co-pack ([\d,]+) units", _row("A5.29"), re.S).groups()
    return {"in": int(a.replace(",", "")), "co": int(b.replace(",", ""))}


def stockout_row() -> list[float]:
    """A5.21's share of size-weeks, y1 to y3, from its text."""
    found = re.search(r"Plant stockout, y1 / y2 / y3: ([\d.]+)% / ([\d.]+)% / ([\d.]+)%", _row("A5.21"))
    return [float(x) / 100 for x in found.groups()]


def small_runs(rows, mode_of: dict, minimum: dict) -> list[str]:
    """rows: (run id, size, units)."""
    return [f"{rid} {sku}: {units}" for rid, sku, units in rows if units < minimum[mode_of[sku]]]


def stockout_gaps(shares: list[float], row: list[float]) -> list[str]:
    return [f"y{y}: {got:.1%} against {want:.1%}" for y, (got, want) in enumerate(zip(shares, row), 1)
            if abs(got - want) > ROOM]


def _modes() -> dict[str, str]:
    import seed_config
    return {p["sku"]: p["mode"] for p in seed_config.ALL_PRODUCTS}


def _first_year() -> int:
    import seed_config
    return seed_config.WINDOW_START.year


def test_a_one_unit_run_fails():
    """Seed 3 wrote one before the minimum (DECISIONS 2026-12-17)."""
    least, modes = minimum_runs(), {"a": "in", "b": "co"}
    assert small_runs([("R1", "a", least["in"]), ("R2", "b", least["co"])], modes, least) == []
    assert small_runs([("R1", "a", 1), ("R2", "b", least["in"])], modes, least) == ["R1 a: 1", f"R2 b: {least['in']}"]


def test_a_stockout_share_half_a_point_off_the_row_fails():
    row = stockout_row()
    assert stockout_gaps(row, row) == []
    assert [g[:2] for g in stockout_gaps([row[0] - 0.005, row[1], row[2] + 0.005], row)] == ["y1", "y3"]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_no_production_run_is_under_a529s_minimum(db):
    with db.cursor() as cur:
        cur.execute("SELECT run_id, sku, units_produced FROM costing.fct_production_runs")
        rows = cur.fetchall()
    assert rows, "not yet generated: costing"
    small = small_runs(rows, _modes(), minimum_runs())
    assert not small, f"{len(small)} runs under A5.29's minimum: {small[:5]}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_plants_stockout_share_is_a521s(db):
    with db.cursor() as cur:
        cur.execute("SELECT extract(year FROM snapshot_date)::int, avg((units_on_hand = 0)::int)::float8 "
                    "FROM costing.fct_inventory_snapshot WHERE snapshot_date < '2026-01-01' GROUP BY 1 ORDER BY 1")
        shares = dict(cur.fetchall())
    row = stockout_row()
    years = [_first_year() + t for t in range(len(row))]
    assert set(shares) == set(years), "not yet generated: costing"
    gaps = stockout_gaps([shares[y] for y in years], row)
    assert not gaps, f"A5.21's plant stockout share, owed with the manufacturer's outages: {'; '.join(gaps)}"
