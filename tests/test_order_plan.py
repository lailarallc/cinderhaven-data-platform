"""tests/order_plan.py's checks, each proven able to fail, and the builder on a made-up account."""
from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import order_plan as op  # noqa: E402
import realism_bundle  # noqa: E402
import seed_ladder as lv  # noqa: E402
import seed_orders as so  # noqa: E402
from seed_config import ALL_SKUS, CLUB_SKUS, wholesale_price  # noqa: E402

B = realism_bundle.load()
POS = B.constant("group10_floors", "POS")
DAY = date(2024, 3, 4)


def test_the_whole_foods_leg_in_units_is_the_rulings():
    assert [round(x, 3) for x in op.leg_units(B)] == [0.216, 0.348, 0.473]
    assert so.leg_units(B) == pytest.approx(op.leg_units(B))


def test_a_missing_po_fails():
    good = {(a, 2023 + t): n for a, k in op.ACCOUNT.items() for t, n in enumerate(POS[k]) if n}
    assert op.count_problems(good, POS) == []
    assert op.count_problems({**good, ("RET-KROGER", 2024): 155}, POS) == ["RET-KROGER 2024: 155 POs, A5.02 gives 156"]


def test_a_size_never_carried_not_yet_carried_or_dropped_fails():
    reach = {v: 10 for v in op.ACCOUNT.values()}
    first = {("RET-KROGER", "a"): DAY, ("RET-KROGER", "b"): DAY + timedelta(days=11), ("RET-KROGER", "c"): DAY}
    last = {("RET-KROGER", "c"): DAY - timedelta(days=1)}
    got = op.carried_problems([("RET-KROGER", "1", DAY, k) for k in "abcd"], first, last, reach)
    assert [x.split(" ")[3].strip(",") for x in got] == ["b", "c", "d"]


def test_a_size_ordered_out_of_step_with_its_sales_fails():
    sold = {("A", "x"): 1000, ("A", "y"): 100, ("A", "tiny"): 5}
    assert op.size_problems(dict(sold), sold) == []
    assert len(op.size_problems({("A", "x"): 550, ("A", "y"): 550}, sold)) == 2


def test_a_second_broken_case_in_a_year_fails():
    pack = {"a": 12}
    one = [("A", "1", DAY, "a", 24), ("A", "2", DAY, "a", 25)]
    assert op.case_problems(one, pack) == []
    assert op.case_problems(one + [("A", "3", DAY, "a", 13)], pack) == ["A 2024: 2 orders break a case"]


def test_a_flat_december_fails_the_months():
    sold = {("all", y, m): 100 * (1.25 if m in (11, 12) else 1) for y in (2023, 2024, 2025) for m in range(1, 13)}
    assert op.month_problems(dict(sold), sold) == []
    assert {x.split(":")[0] for x in op.month_problems(dict.fromkeys(sold, 100), sold)} == {"all month 11", "all month 12"}


# ---------------------------------------------------------------- the builder on made-up sales
def _sales(acct, rates, opens=None, closes=None, until=so.LAST_FULL_WEEK):
    """Flat weekly units by size, from the size's first day."""
    units, first = {}, {}
    for sku, n in rates.items():
        start = (opens or {}).get(sku, so.WINDOW_START)
        first[sku] = start
        end = min(until, (closes or {}).get(sku, until))
        units[sku] = {w: n for w in so.week_ends() if start <= w - timedelta(days=6) and w <= end}
    return so.Sales(acct, units, first, closes or {})


RATES = {p["sku"]: 4000 - 450 * i for i, p in enumerate(ALL_SKUS[:8])}


def _plan(sales, acct="RET-WALMART", seed=5):
    return so.plan_account(so.init_rng(seed), acct, sales, lambda s, d: wholesale_price(acct, s, d), B)


@pytest.fixture(scope="module")
def walmart():
    return _plan(_sales("RET-WALMART", RATES))


def test_the_builder_lands_the_count_the_dollars_and_whole_cases(walmart):
    pack = {p["sku"]: p["case_pack_qty"] for p in ALL_SKUS}
    n, cents = {}, {}
    for po in walmart:
        n[po.day.year] = n.get(po.day.year, 0) + 1
        cents[po.day.year] = cents.get(po.day.year, 0) + sum(
            u * lv.cents(wholesale_price("RET-WALMART", s, po.day)) for s, u in po.lines)
    assert n == dict(zip((2023, 2024, 2025), POS["Walmart"]))
    # to the cent, or as near as these eight sizes' prices come where they share a divisor
    step = {y: math.gcd(*(lv.cents(wholesale_price("RET-WALMART", s, date(y, 6, 1))) for s in RATES)) for y in n}
    assert all(abs(cents[y] - c) <= step[y] / 2 for y, c in lv.account_targets("RET-WALMART").items())
    assert op.case_problems([("W", i, po.day, s, u) for i, po in enumerate(walmart) for s, u in po.lines], pack) == []
    assert all(len({s for s, _ in po.lines}) == len(po.lines) and po.day.weekday() < 5 for po in walmart)


def test_the_builder_orders_each_size_as_it_sells(walmart):
    got = {}
    for po in walmart:
        for s, u in po.lines:
            got["W", s] = got.get(("W", s), 0) + u
    assert op.size_problems(got, {("W", s): n * 156 for s, n in RATES.items()}) == []


def test_a_size_is_not_ordered_before_it_arrives_on_shelf_nor_after_it_is_dropped():
    late, gone = ALL_SKUS[0]["sku"], ALL_SKUS[1]["sku"]
    opens, closes = {late: date(2024, 6, 2)}, {gone: date(2024, 9, 14)}
    plan = _plan(_sales("RET-WALMART", RATES, opens, closes))
    days = {k: [po.day for po in plan for s, _ in po.lines if s == k] for k in (late, gone)}
    assert min(days[late]) >= opens[late] - timedelta(days=so.reach("Walmart"))
    assert min(days[late]) < opens[late]                       # the order precedes the shelf
    assert max(days[gone]) <= closes[gone]


def test_decembers_orders_do_not_shrink_because_the_scans_stop(walmart):
    units = {}
    for po in walmart:
        units[po.day.year, po.day.month] = units.get((po.day.year, po.day.month), 0) + sum(u for _, u in po.lines)
    assert units[2025, 12] > 0.8 * units[2025, 11]


def test_costco_orders_its_two_packs_from_april():
    packs = {p["sku"]: 2600 for p in CLUB_SKUS}
    opens = dict.fromkeys(packs, date(2025, 4, 1))
    plan = _plan(_sales("RET-COSTCO", packs, opens), "RET-COSTCO")
    assert len(plan) == 36 and {s for po in plan for s, _ in po.lines} == set(packs)
    assert min(po.day for po in plan) >= date(2025, 4, 1)


def test_the_same_seed_gives_the_same_plan(walmart):
    assert [(p.day, p.lines) for p in _plan(_sales("RET-WALMART", RATES))] == [(p.day, p.lines) for p in walmart]
