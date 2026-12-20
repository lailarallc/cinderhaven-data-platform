"""The launches and exits on the built world: what each launch listing sold beside its chain's bar, and no online sale off the
catalogue's days (R4; rulings 20261220-0110 conditions 9 and 13). PYTEST_DONT_REWRITE"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import realism_bundle
import seed_config as c
import seed_scan_data as scan
import trial_lists

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
REVIEW = timedelta(days=90)   # contract: not a registry value -- A7.13's 90-day check
CHAIN_ID = {b: r for b, (r, *_x) in c.STORE_BANNERS.items() if r}


def _query(db, sql, args=()):
    with db.cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def off_sale(sold, spans) -> list[str]:
    """`sold`: (where, size, first day sold, last day sold); `spans`: {size: (first day on sale, first day off)}."""
    return [f"{where} {sku}: sold {lo} to {hi}, on sale {spans[sku][0]} to {spans[sku][1]}" for where, sku, lo, hi in sold
            if not spans[sku][0] <= lo <= hi < spans[sku][1]]


@pytest.mark.seed_independent
def test_a_sale_a_day_early_or_on_the_day_it_goes_fails():
    spans = {"a": (date(2023, 4, 1), date(2024, 1, 1))}
    assert off_sale([("x", "a", date(2023, 4, 1), date(2023, 12, 31))], spans) == []
    assert off_sale([("x", "a", date(2023, 3, 31), date(2023, 12, 31))], spans)
    assert off_sale([("x", "a", date(2023, 4, 1), date(2024, 1, 1))], spans)


def test_neither_online_channel_sells_a_size_off_the_catalogues_days(db):
    sold = _query(db, "SELECT 'Amazon', l.sku, min(o.order_date), max(o.order_date) FROM raw.amazon_order_lines l "
                      "JOIN raw.amazon_orders o USING (order_id) GROUP BY 2 UNION ALL "
                      "SELECT 'own site', l.sku, min(o.created_at::date), max(o.created_at::date) FROM raw.shopify_order_lines l "
                      "JOIN raw.shopify_orders o USING (order_id) GROUP BY 2")
    assert {w for w, *_ in sold} == {"Amazon", "own site"}
    bad = off_sale(sold, trial_lists.spans(realism_bundle.load(), c.ALL_SKUS + c.LAUNCH_SKUS))
    assert bad == [], "; ".join(bad[:4])


def test_every_launch_listing_is_printed_beside_its_bar(db):
    """Findings, with no pass mark: the trial decides what failed. A listing that failed while it sold above its bar, or stayed
    below it, is a finding and nothing is tuned. Pace is in 12 oz sauce units a door-week, as A7.13 reads it."""
    b = realism_bundle.load()
    bars, real = b.constant("group10_floors", "A713_BARS"), scan.real_per_sauce_unit(b)
    print("real units to a sauce unit: " + ", ".join(f"{p['sku']} {real[p['sku']]:.2f}" for p in c.LAUNCH_SKUS))
    seen = 0
    for x in b.trial()["listings"]:
        if x["id"] not in c.LAUNCH_CODE:
            continue
        sku = c.LAUNCH_CODE[x["id"]]
        for chain, q0, left, why in x["listings"]:
            day = trial_lists.quarter_day(q0)
            [(units, weeks)] = _query(db, "SELECT sum(units_sold), count(*) FROM raw.scan_data d JOIN raw.stores s USING (store_id) "
                                          "WHERE d.sku = %s AND s.retailer_id = %s AND d.week_ending >= %s AND d.week_ending < %s",
                                      (sku, CHAIN_ID[chain], day, day + REVIEW))
            assert weeks, f"{sku} never scanned at {chain}"
            pace = float(units) / real[sku] / weeks
            end = "still listed" if left is None else f"{why} after quarter {left}"
            odd = (left is not None and left <= q0 and why != "cut" and pace >= bars[chain]) or (left is None and pace < bars[chain])
            print(f"{sku} {chain:8s} from {day}: {pace:5.2f} against {bars[chain]:.1f}, {end}" + ("  <- finding" if odd else ""))
            seen += 1
    assert seen == 27   # contract: not a registry value -- nine launches at three launch accounts (A10.18)
