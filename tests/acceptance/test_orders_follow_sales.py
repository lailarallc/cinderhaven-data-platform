"""Wholesale orders follow each account's sales, on the built world (tests/order_plan.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

from collections import defaultdict

import pytest

import order_plan as op
import realism_bundle
import seed_orders as so
from seed_config import ALL_PRODUCTS, WINDOW_START

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
PRODUCT = {p["sku"]: p for p in ALL_PRODUCTS}
SELLER = "coalesce(s.retailer_id, s.distributor_id)"


def _query(db, sql):
    with db.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def _none(bad):
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])


@pytest.fixture(scope="module")
def lines(db):
    """[(account, order, PO date, size, units, cancelled)]"""
    return _query(db, """
        SELECT o.retailer_id, order_id, o.po_date, l.sku, l.units_ordered, l.is_cancelled
        FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id) UNION ALL
        SELECT o.distributor_id, order_id, o.po_date, l.sku, l.units_ordered, l.is_cancelled
        FROM raw.distributor_order_lines l JOIN raw.distributor_orders o USING (order_id)""")


@pytest.fixture(scope="module")
def sold(db):
    """[(account, size, week ending, units)], Whole Foods' units split between its own orders and UNFI's."""
    leg = op.leg_units(realism_bundle.load())
    out = []
    for a, sku, week, n in _query(db, f"""
            SELECT {SELLER}, d.sku, d.week_ending, sum(d.units_sold) FROM raw.scan_data d JOIN raw.stores s USING (store_id)
            GROUP BY 1, 2, 3"""):
        if a == "RET-WHOLEFOODS":
            via = leg[min(2, week.year - 2023)]
            out += [("DIST-UNFI", sku, week, float(n) * via), (a, sku, week, float(n) * (1 - via))]
        else:
            out.append((a, sku, week, float(n)))
    return out


def test_each_account_places_a5_02s_orders(lines):
    got = defaultdict(set)
    for a, order, day, *_ in lines:
        got[a, day.year].add(order)
    _none(op.count_problems({k: len(v) for k, v in got.items()}, realism_bundle.load().constant("group10_floors", "POS")))


def test_every_size_ordered_is_one_the_account_carries(db, lines):
    first, last = {}, {}
    for a, sku, since, until in _query(db, f"""
            SELECT {SELLER}, d.sku, min(d.authorized_date),
                   CASE WHEN bool_or(d.deauthorized_date IS NULL) THEN NULL ELSE max(d.deauthorized_date) END
            FROM raw.distribution_log d JOIN raw.stores s USING (store_id) GROUP BY 1, 2"""):
        first[a, sku], last[a, sku] = since, until
        if a == "RET-WHOLEFOODS":                              # UNFI stocks what it delivers to Whole Foods
            first["DIST-UNFI", sku] = min(since, first.get(("DIST-UNFI", sku), since))
    reach = {k: so.reach(k) for k in op.ACCOUNT.values()}
    cycle = realism_bundle.load().constant("group10_floors", "A502_CYCLE_DAYS")
    opened = {a: min(d for (x, _), d in first.items() if x == a) for a in {a for a, _ in first}}
    opens = {a: (d, cycle[op.ACCOUNT[a]]) for a, d in opened.items() if d > WINDOW_START and op.ACCOUNT.get(a) in cycle}
    _none(op.carried_problems([x[:4] for x in lines], first, last, reach, opens))


def test_units_ordered_by_size_follow_units_sold(lines, sold):
    o, s = defaultdict(float), defaultdict(float)
    for a, _, _, sku, n, _ in lines:
        o[op.JOIN.get(a, a), sku] += n
    for a, sku, _, n in sold:
        s[a, sku] += n
    _none(op.size_problems(o, s))


def test_orders_are_whole_cases(lines):
    _none(op.case_problems(lines, {k: p["case_pack_qty"] for k, p in PRODUCT.items()}))


def test_order_months_follow_the_sales_they_cover(db):
    """The season reaches orders through the stores' sales, whose own season tests/season.py checks."""
    import hold_undone
    undone = hold_undone.read(db)
    with db.cursor() as cur:
        _none(op.month_problems(*op.units_by_month(cur, undone)))


def test_nothing_is_authorized_before_it_exists(db):
    early = [(s, str(d)) for s, d in _query(db, "SELECT sku, min(authorized_date) FROM raw.distribution_log GROUP BY 1")
             if d < PRODUCT[s]["available_from"]]
    assert early == []


def test_a_distributor_lists_the_sizes_it_orders_and_no_other(db):
    listed = set(_query(db, "SELECT distributor_id, sku FROM raw.sku_distributors"))
    ordered = set(_query(db, "SELECT DISTINCT distributor_id, sku FROM raw.distributor_orders "
                             "JOIN raw.distributor_order_lines USING (order_id)"))
    assert listed == ordered, f"listed, never ordered: {len(listed - ordered)}; ordered, not listed: {len(ordered - listed)}"


def test_a_promotion_runs_at_a_chain_that_carries_the_size(db):
    """Booked where the size was never stocked, its cost fell on the little the size sold elsewhere (DECISIONS 2026-12-20)."""
    away = _query(db, """
        SELECT p.promo_id, p.sku, p.retailer_id FROM raw.promotions p WHERE NOT EXISTS (
            SELECT 1 FROM raw.distribution_log d JOIN raw.stores s USING (store_id)
            WHERE d.sku = p.sku AND s.retailer_id = p.retailer_id AND d.authorized_date <= p.end_week)""")
    assert _query(db, "SELECT count(*) FROM raw.promotions")[0][0] > 0
    assert away == []
