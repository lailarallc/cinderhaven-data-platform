"""Check 1 of the costing checks, the stock roll-forward by lot in dollars (owner, 2026-11-14; a standing test 2026-12-02;
restated 2026-12-10, DECISIONS#u2-guard-trips).

PYTEST_DONT_REWRITE. The units arm is `test_costing_reconciliation.py`. Dollars catch what units cannot: a run put into
stock, or a month of sales costed, at the wrong cost while every unit closes.

Production into stock at lot cost = COGS + closing stock at lot cost, SKU by SKU, with no adjusting term. A run's lot
cost is `fct_production_runs.lot_cost`, not a supplier bill: co-packers bill finished goods and in-house runs are billed
only their materials, so the identity "goods billed = COGS + change in stock" was retired (owner, 2026-12-10); the
bills reconcile to the daily ledger's purchases instead (test_generator_parity). Units leave oldest first, so closing
stock (on hand and in transit) is the newest lots' units at their cost. Opening stock is zero: the launch build is the
first run. A unit an online order is waiting for is in COGS already, so it is no closing stock (ruling 20261227-1700).
Room: half a cent a lot, and half of COGS's fourth decimal a unit sold. The helpers keep their names: a
"bill" below is a lot's cost.

A version that revalued stock at each month's cost closed on today's bills, but it took up any wrong cost in a month
with no run, 1,556 of the 1,850 SKU-months, so it could not fail there.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

import pytest

from test_costing_reconciliation import WAITING, WRITTEN_OFF, not_yet_sold

CENT, UNIT = Decimal("0.005"), Decimal("0.00005")


def closing_at_cost(bills, held: int) -> Decimal:
    """`held` units at the newest bills' cost. bills: (day, units, dollars). Units nobody made take the oldest bill's."""
    value, left = Decimal(0), held
    for _, u, g in sorted(bills, reverse=True):
        take = min(left, u)
        value += g * take / u
        left -= take
    return value + left * min(bills)[2] / min(bills)[1]


def dollar_gaps(runs, costs, held: dict) -> dict:
    """{sku: goods billed - COGS - closing stock at cost}, the SKUs that do not close.

    runs: (sku, day, units, goods billed), one a run; costs: (sku, month, units sold, cost a unit); held: {sku: units}."""
    bills, cogs, sold = defaultdict(list), defaultdict(Decimal), defaultdict(int)
    for s, d, u, g in runs:
        bills[s].append((d, u, Decimal(g)))
    for s, _, u, c in costs:
        cogs[s] += u * Decimal(c)
        sold[s] += u
    out = {}
    for s in sorted(set(bills) | set(sold) | set(held)):
        if s not in bills:
            raise ValueError(f"{s} was sold or held and never billed")
        gap = sum(g for _, _, g in bills[s]) - cogs[s] - closing_at_cost(bills[s], held.get(s, 0))
        if abs(gap) > CENT * len(bills[s]) + UNIT * sold[s]:
            out[s] = gap
    return out


J, F, M = date(2023, 1, 1), date(2023, 2, 1), date(2023, 3, 1)
RUNS = [("a", J, 10, "20.00"), ("a", F, 5, "11.00")]
#: 11 sold: ten of January's at $2.00, one of February's at $2.20. Four of February's are left.
COSTS = [("a", J, 4, "2.00"), ("a", F, 6, "2.00"), ("a", M, 1, "2.20")]


def test_a_sku_whose_cost_moves_closes_in_dollars():
    assert dollar_gaps(RUNS, COSTS, {"a": 4}) == {}


@pytest.mark.parametrize("what,runs,costs,held", [
    ("a run billed two cents over", [("a", J, 10, "20.02"), RUNS[1]], COSTS, 4),
    ("a run never billed", [RUNS[0], ("a", F, 5, "0")], COSTS, 4),
    ("a month of COGS at the wrong cost", RUNS, [COSTS[0], ("a", F, 6, "2.30"), COSTS[2]], 4),
    ("a month with no run at the wrong cost", RUNS, [*COSTS[:2], ("a", M, 1, "2.23")], 4),
    ("COGS at the month's own cost, not the bill's", RUNS, [COSTS[0], ("a", F, 6, "2.20"), COSTS[2]], 4),
    ("one more unit sold", RUNS, [*COSTS[:2], ("a", M, 2, "2.20")], 4),
    ("one unit missing from stock", RUNS, COSTS, 3),
    ("stock nobody made", RUNS, COSTS, 5),
])
def test_each_side_of_the_dollar_identity_can_fail_it(what, runs, costs, held):
    assert dollar_gaps(runs, costs, {"a": held}), what


def test_a_wrong_bill_fails_the_dollars_while_the_units_close():
    from test_costing_reconciliation import unit_gaps
    assert unit_gaps({"a": 15}, {"a": 11}, {"a": 4}) == {}
    assert set(dollar_gaps([("a", J, 10, "25.00"), RUNS[1]], COSTS, {"a": 4})) == {"a"}


def test_closing_stock_is_the_newest_bills():
    assert closing_at_cost([(J, 10, Decimal(20)), (F, 5, Decimal(11))], 7) == Decimal("15.00")


def test_a_sku_never_billed_is_an_error_not_a_pass():
    with pytest.raises(ValueError, match="never billed"):
        dollar_gaps([], [], {"a": 1})


def test_rounding_each_bill_to_the_cent_still_closes():
    assert dollar_gaps([("a", J, 3, "3.01")], [("a", J, 3, "1.0049")], {}) == {}


def _q(db, sql):
    with db.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


#: a run less what of it dated out and was written off, at its lot's cost
RUN_ROWS = f"""SELECT r.sku, r.completed_date, r.units_produced - coalesce(w.units, 0),
    r.lot_cost * (r.units_produced - coalesce(w.units, 0)) / r.units_produced
    FROM costing.fct_production_runs r LEFT JOIN {WRITTEN_OFF} w USING (run_id) WHERE r.units_produced > coalesce(w.units, 0)"""
COST_ROWS = "SELECT sku, cost_period, units_basis::int, manufactured_cost_per_unit FROM costing.fct_product_costs"
HELD = ("SELECT sku, (units_on_hand + units_in_transit)::int FROM costing.fct_inventory_snapshot "
        "WHERE snapshot_date = (SELECT max(snapshot_date) FROM costing.fct_inventory_snapshot)")


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_production_at_lot_cost_equals_cogs_plus_the_change_in_stock(db):
    runs, costs, held = _q(db, RUN_ROWS), _q(db, COST_ROWS), dict(_q(db, HELD))
    assert runs and costs and held, "not yet generated: costing"
    gaps = dollar_gaps(runs, costs, not_yet_sold(held, dict(_q(db, WAITING))))
    assert not gaps, f"{len(gaps)} SKUs do not close, ${sum(gaps.values()):,.2f} in all"

