"""A7.19 on the built world (tests/season.py; planted failures in tests/test_season.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

from collections import defaultdict

import pytest

import season
import season_expectation
from seed_config import ALL_PRODUCTS, ALL_SKUS, LAUNCH_SKUS, WINDOW_END, WINDOW_START
from seed_scan_data import get_week_endings, story_trend

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
CATEGORY = {p["sku"]: season.category(p) for p in ALL_PRODUCTS}
LAST_YEAR = 2025  # contract: not a registry value -- the last whole window year


def _query(db, sql, args=()):
    with db.cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def _none(bad):
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])


def scan_units(db):
    """(units, var) on the rows the check judges (season.SCAN_SQL), story trends divided out."""
    import realism_bundle
    weeks = get_week_endings(WINDOW_START, WINDOW_END)

    def trend(sku, rid, week):
        return story_trend(sku, rid, (week - weeks[0]).days // 7 / len(weeks))
    rows = _query(db, season.SCAN_SQL, ([p["sku"] for p in LAUNCH_SKUS], WINDOW_START, WINDOW_START.replace(year=LAST_YEAR + 1)))
    return season.scan_cells(rows, CATEGORY, trend, realism_bundle.load().constant("group10_floors", "SIGMA_WEEK"))


def test_scan_units_by_category_and_month_follow_the_row(db):
    """Shelves open from the window's first day to its last. A launch listed on the first day is out: its ramp is no season.
    A thin category's month is judged at its own noise (ruling 20261221-0400), every month around the outage tilt all worlds
    share (ruling 20261221-0700)."""
    units, var = scan_units(db)
    _none(season.scan_problems(season.registry(), units, season.month_se(units, var), season_expectation.tilt()))


def test_small_shops_orders_by_month_follow_the_row(db):
    """Retailers' and distributors' months are their stores' sales (test_orders_follow_sales.py), not the index itself."""
    rows = _query(db, """SELECT extract(year FROM po_date)::int, extract(month FROM po_date)::int, count(*)
                         FROM raw.small_account_orders WHERE po_date < %s GROUP BY 1, 2""",
                  (WINDOW_START.replace(year=LAST_YEAR + 1),))
    _none(season.order_month_problems(season.registry(), ALL_SKUS, {(y, m): n for y, m, n in rows}))


def test_the_products_on_a_small_shops_order_follow_their_lifts(db):
    lines, through = defaultdict(int), {p["sku"] for p in season.kept(ALL_SKUS)}
    for sku, month, n in _query(db, """
            SELECT l.sku, extract(month FROM o.po_date)::int, count(*) FROM raw.small_account_order_lines l
            JOIN raw.small_account_orders o USING (order_id) GROUP BY 1, 2"""):
        if sku in through:
            lines[CATEGORY[sku], month] += n
    _none(season.line_mix_problems(season.registry(), lines))
