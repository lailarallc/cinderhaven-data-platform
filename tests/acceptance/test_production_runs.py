"""A5.29's minimum economic run and A5.21's plant stockout share, on the built world. PYTEST_DONT_REWRITE

The minimum is per run and per size (owner, 2026-12-21, ruling 20261221-0230): 2,000 units in-house, 5,000 co-packed,
launch builds included. A5.29's run floor, two of those a year on a recipe's sizes together, is the catalogue's rule and is
not read here. A5.21's share is every size-week with nothing on hand; it sits on the expected-red list until U10 builds the
manufacturer's outages and judges it across seeds.
"""
from __future__ import annotations

import re
from datetime import timedelta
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


#: A PO whose every size is out writes no shipment, so its lines carry no shortfall: they are what still stands on an order
#: that never shipped. An order that could still ship after the window is none: asked for later than the longest a shipment
#: of its channel has run behind its asked date, counted back from the window's end.
NEVER_SHIPPED = " UNION ALL ".join(f"""
    SELECT l.sku, o.po_date FROM raw.{c}_orders o JOIN raw.{c}_order_lines l USING (order_id)
    WHERE l.units_current > 0 AND NOT EXISTS (SELECT 1 FROM raw.{c}_shipments s WHERE s.order_id = o.order_id)
      AND o.requested_ship_date + (SELECT max(s.ship_date - x.requested_ship_date) FROM raw.{c}_shipments s
                                   JOIN raw.{c}_orders x USING (order_id)) < '2026-01-01'"""
                                   for c in ("retailer", "distributor", "small_account"))
#: Every wholesale line shorted at the plant, with the week of its PO date (generation/seed_plant_stockouts.py's week).
SHORTED = f"""
    SELECT DISTINCT sku, po_date + ((13 - extract(isodow FROM po_date)::int) % 7) AS week FROM ({NEVER_SHIPPED}) n UNION
    SELECT DISTINCT l.sku, o.po_date + ((13 - extract(isodow FROM o.po_date)::int) % 7) AS week
    FROM (SELECT s.order_id, l.sku, l.shortfall_reason FROM raw.retailer_shipment_lines l JOIN raw.retailer_shipments s USING (shipment_id)
          UNION ALL SELECT s.order_id, l.sku, l.shortfall_reason FROM raw.distributor_shipment_lines l
                    JOIN raw.distributor_shipments s USING (shipment_id)
          UNION ALL SELECT s.order_id, l.sku, l.shortfall_reason FROM raw.small_account_shipment_lines l
                    JOIN raw.small_account_shipments s USING (shipment_id)) l
    JOIN (SELECT order_id, po_date FROM raw.retailer_orders UNION ALL SELECT order_id, po_date FROM raw.distributor_orders
          UNION ALL SELECT order_id, po_date FROM raw.small_account_orders) o USING (order_id)
    WHERE l.shortfall_reason IS NOT NULL"""

#: Every (size, week) a unit left the plant's shelf in, on any channel.
SOLD = """
    SELECT DISTINCT l.sku, s.sold_on + ((13 - extract(isodow FROM s.sold_on)::int) % 7) AS week
    FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code)"""


def unstocked_misses(shorted, empty) -> list[str]:
    """(size, week) pairs a line was shorted in where the shelf did not end empty: A5.21's data defects."""
    return [f"{s} {w}" for s, w in sorted(set(shorted) - set(empty))]


def unrefilled(empty, received, last_week, gone, sold, shorted) -> list[str]:
    """Empty (size, week)s, while the size is made and the window runs, that no run and no outage accounts for.

    An empty week is accounted for when a run of the size completes in it: a run completes at a week's end and is
    received for the next (seed_costing.simulate). Or when it is the start of an outage: every week after it ends empty
    with nothing of the size sold or shorted, up to a week the size is shorted in, which ends empty too and has the run
    completing in it. The size sold out, and its refill was late by the outage. Any other empty week is a defect.

    `sold` and `shorted` are the (size, week)s with a unit off the shelf and with a line shorted at the plant. PROPOSED,
    waiting for the owner (DECISIONS, 2026-12-22): it was a run in every empty week."""
    empty, sold, shorted = set(empty), set(sold), set(shorted)

    def run_in(s, w) -> bool:
        return any(w - timedelta(days=6) <= d <= w for d in received.get(s, ()))

    def starts_an_outage(s, w) -> bool:
        w += timedelta(days=7)
        while (s, w) in empty and (s, w) not in sold and (s, w) not in shorted and w < last_week:
            w += timedelta(days=7)
        return (s, w) in empty and (s, w) in shorted and (s, w) not in sold and (run_in(s, w) or w == last_week)
    return [f"{s} {w}" for s, w in sorted(empty) if w < last_week and (s not in gone or w < gone[s])
            and not run_in(s, w) and not starts_an_outage(s, w)]


def test_a_fill_miss_in_a_week_with_stock_fails():
    from datetime import date
    empty = [("a", date(2024, 1, 6))]
    assert unstocked_misses([("a", date(2024, 1, 6))], empty) == []
    assert unstocked_misses([("a", date(2024, 1, 13))], empty) == ["a 2024-01-13"]


def test_an_empty_shelf_left_empty_fails():
    from datetime import date
    w = date(2024, 1, 6)
    assert unrefilled([("a", w)], {"a": [w]}, date(2025, 12, 27), {}, (), ()) == []
    assert unrefilled([("a", w)], {"a": [w + timedelta(days=7)]}, date(2025, 12, 27), {}, (), ()) == [f"a {w}"]
    assert unrefilled([("a", w)], {}, date(2025, 12, 27), {"a": w}, (), ()) == []


def test_empty_weeks_before_a_stockout_week_are_its_outage_and_no_others_are():
    """Sold out, two quiet weeks, then a week the size is shorted in with the run at its end: one outage. Each planted
    break of it leaves the weeks before the break unaccounted for."""
    from datetime import date
    w = [date(2024, 1, 6) + timedelta(days=7 * i) for i in range(4)]
    empty, last = [("a", x) for x in w[:3]], date(2025, 12, 27)

    def left(empty=empty, runs=(w[2],), sold=(("a", w[0]),), shorted=(("a", w[2]),)):
        return unrefilled(empty, {"a": list(runs)}, last, {}, sold, shorted)
    first, second, third = (f"a {x}" for x in w[:3])
    assert left() == []
    assert left(shorted=()) == [first, second], "no outage after them"
    assert left(shorted=[("b", w[2])]) == [first, second], "another size's outage"
    assert left(runs=()) == [first, second, third], "the outage's own end has no run"
    assert left(runs=(w[3],)) == [first, second, third], "the run comes a week after the outage"
    assert left(sold=[("a", w[0]), ("a", w[1])]) == [first], "the size sold in between"
    assert left(empty=[("a", w[0]), ("a", w[2])]) == [first], "a week with stock in between"
    assert left(shorted=[("a", w[1]), ("a", w[2])]) == [first], "a line shorted in between, in a week with no run at its end"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_plant_short_falls_in_a_week_the_shelf_ends_empty(db):
    """A5.21: a fill miss without a stockout week is a data defect. Read from the data alone: the lines shorted, the weeks
    the plant's shelf ended empty."""
    with db.cursor() as cur:
        cur.execute(SHORTED)
        shorted = cur.fetchall()
        cur.execute("SELECT sku, snapshot_date FROM costing.fct_inventory_snapshot WHERE units_on_hand = 0")
        empty = cur.fetchall()
    assert shorted, "not yet generated: no line shorted at the plant"
    missed = unstocked_misses(shorted, empty)
    assert not missed, f"{len(missed)} of {len(set(shorted))} shorted size-weeks with stock on the shelf: {missed[:5]}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_stockout_weeks_reconcile_to_production_timing(db):
    """Carry-forward row "Out of stocks -- manufacturer": every week the shelf ends empty while the size is made, a run of
    the size completes in it, received the week after, or the week starts an outage that ends so (`unrefilled`)."""
    import seed_config
    with db.cursor() as cur:
        cur.execute("SELECT sku, snapshot_date FROM costing.fct_inventory_snapshot WHERE units_on_hand = 0")
        empty = cur.fetchall()
        cur.execute("SELECT max(snapshot_date) FROM costing.fct_inventory_snapshot")
        last = cur.fetchone()[0]
        cur.execute("SELECT sku, completed_date FROM costing.fct_production_runs")
        received = {}
        for s, d in cur.fetchall():
            received.setdefault(s, []).append(d)
        cur.execute(SOLD)
        sold = cur.fetchall()
        cur.execute(SHORTED)
        shorted = cur.fetchall()
    assert last and sold, "not yet generated: costing"
    left = unrefilled(empty, received, last, dict(seed_config.DISCONTINUED), sold, shorted)
    assert not left, f"{len(left)} empty size-weeks with no run completing in them and no outage they start: {left[:5]}"
