"""Check 1 of the restated invoices-vs-COGS band (owner, 2026-11-14): goods billed = COGS + change in inventory at cost.

PYTEST_DONT_REWRITE. Exact, SKU by SKU, in units; `test_costing_dollars.py` is the dollars arm. It does not close in
today's world (platform DECISIONS 2026-12-02), so the world test is red until U9 regenerates costing. Units leave the
cost out of it: if the units do not close, no cost basis can.
"""
from __future__ import annotations

import pytest


def unit_gaps(made: dict, sold: dict, held: dict) -> dict:
    """{sku: units made - units sold - units on hand and in transit at the end}, the SKUs that do not close. Opening
    stock is zero: the launch build is the window's first run."""
    gaps = {s: made.get(s, 0) - sold.get(s, 0) - held.get(s, 0) for s in set(made) | set(sold) | set(held)}
    return {s: g for s, g in sorted(gaps.items()) if g}


def test_a_balanced_sku_closes_and_one_unit_off_does_not():
    assert unit_gaps({"a": 10}, {"a": 7}, {"a": 3}) == {}
    assert unit_gaps({"a": 10}, {"a": 7}, {"a": 4}) == {"a": -1}
    assert unit_gaps({}, {"a": 7}, {}) == {"a": -7}


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_goods_made_equal_goods_sold_plus_the_change_in_stock(db):
    def q(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return {s: int(n) for s, n in cur.fetchall()}
    made = q("SELECT sku, sum(units_produced) FROM costing.fct_production_runs GROUP BY 1")
    sold = q("SELECT sku, sum(units_basis) FROM costing.fct_product_costs GROUP BY 1")
    held = q("SELECT sku, units_on_hand + units_in_transit FROM costing.fct_inventory_snapshot "
             "WHERE snapshot_date = (SELECT max(snapshot_date) FROM costing.fct_inventory_snapshot)")
    assert made and sold and held, "not yet generated: costing"
    gaps = unit_gaps(made, sold, held)
    assert not gaps, f"{len(gaps)} SKUs do not close, {sum(gaps.values())} units in all"
