"""A7.19 on the built world (tests/season.py; planted failures in tests/test_season.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

from collections import defaultdict

import pytest

import season
from seed_config import ALL_SKUS, WINDOW_END, WINDOW_START
from seed_scan_data import get_week_endings, story_trend

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
CATEGORY = {p["sku"]: season.category(p) for p in ALL_SKUS}
LAST_YEAR = 2025  # contract: not a registry value -- the last whole window year


def _query(db, sql, args=()):
    with db.cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def _none(bad):
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])


def test_scan_units_by_category_and_month_follow_the_row(db):
    weeks = get_week_endings(WINDOW_START, WINDOW_END)
    units = defaultdict(lambda: defaultdict(float))
    for sku, rid, week, n in _query(db, """
            WITH ws AS (SELECT sku, store_id FROM raw.distribution_log GROUP BY 1, 2 HAVING min(authorized_date) <= %s)
            SELECT d.sku, s.retailer_id, d.week_ending, sum(d.units_sold)
            FROM raw.scan_data d JOIN ws USING (sku, store_id) JOIN raw.stores s USING (store_id)
            WHERE d.week_ending < %s AND s.retailer_id IS DISTINCT FROM 'RET-COSTCO' GROUP BY 1, 2, 3""",
                                    (WINDOW_START, WINDOW_START.replace(year=LAST_YEAR + 1))):
        i = (week - weeks[0]).days // 7
        units[CATEGORY[sku]][week] += float(n) / story_trend(sku, rid, i / len(weeks))
    _none(season.scan_problems(season.registry(), units))


def test_order_dollars_by_month_follow_the_row(db):
    rows = _query(db, """
        SELECT extract(year FROM day)::int, extract(month FROM day)::int, sum(v) FROM (
            SELECT po_date AS day, total_value AS v FROM raw.retailer_orders UNION ALL
            SELECT po_date, total_value FROM raw.distributor_orders UNION ALL
            SELECT po_date, total_value FROM raw.small_account_orders) o
        WHERE day < %s GROUP BY 1, 2""", (WINDOW_START.replace(year=LAST_YEAR + 1),))
    _none(season.order_month_problems(season.registry(), ALL_SKUS, {(y, m): float(v) for y, m, v in rows}))


def test_the_products_on_an_order_follow_their_lifts(db):
    lines = defaultdict(int)
    for sku, month, n in _query(db, """
            SELECT sku, extract(month FROM day)::int, count(*) FROM (
                SELECT l.sku, o.po_date AS day FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id)
                UNION ALL SELECT l.sku, o.po_date FROM raw.distributor_order_lines l
                          JOIN raw.distributor_orders o USING (order_id)
                UNION ALL SELECT l.sku, o.po_date FROM raw.small_account_order_lines l
                          JOIN raw.small_account_orders o USING (order_id)) x GROUP BY 1, 2"""):
        if sku in CATEGORY:
            lines[CATEGORY[sku], month] += n
    _none(season.line_mix_problems(season.registry(), lines))
