"""The order volume writer (plan U13): every account lands on the ladder to the cent, in both pipelines."""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_ladder as lv  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config  # noqa: E402
import seed_distributor  # noqa: E402
import seed_retailer  # noqa: E402


def _targets(ids):
    return {(a, y): c for a in ids for y, c in lv.account_targets(a).items()}


def _by_year(orders, value):
    got = defaultdict(int)
    for o in orders:
        got[o[1], int(o[3][:4])] += lv.cents(o[value])
    return dict(got)


@pytest.fixture(scope="module")
def retailer():
    orders, lines = seed_retailer.generate_orders_and_lines(seed_config.init_rng(100))
    return seed_retailer.stale_price_own_file(orders, lines)


@pytest.fixture(scope="module")
def distributor():
    return seed_distributor.generate_orders_and_lines(seed_config.init_rng(200))


def test_every_retailer_year_is_on_the_ladder_after_the_underbilled_lines(retailer):
    orders, _, ledger = retailer
    assert ledger, "no underbilled line, so this proves nothing about them"
    assert _by_year(orders, 6) == _targets([r["retailer_id"] for r in seed_config.RETAILERS])


def test_every_distributor_year_is_on_the_ladder(distributor):
    assert _by_year(distributor[0], 5) == _targets([d["distributor_id"] for d in seed_config.DISTRIBUTORS])


def test_order_totals_are_their_lines(retailer, distributor):
    for orders, lines, units, value in ((*retailer[:2], 5, 6), (*distributor, 4, 5)):
        u, v = defaultdict(int), defaultdict(int)
        for oid, _sku, n, price, total in lines:
            assert n >= 1 and lv.cents(total) == n * lv.cents(price)
            u[oid] += n
            v[oid] += lv.cents(total)
        assert {o[0]: (o[units], lv.cents(o[value])) for o in orders} == {k: (u[k], v[k]) for k in u}


def test_order_numbers_run_in_date_order(retailer, distributor):
    for orders in (retailer[0], distributor[0]):
        assert [o[0] for o in orders] == sorted(o[0] for o in orders)
        assert [o[3] for o in orders] == sorted(o[3] for o in orders)


def test_no_closing_order_stands_out_by_size(retailer):
    """A closing order's units are the drawn shape's, moved by the fewest units: none passes the largest shape."""
    assert max(o[5] for o in retailer[0]) <= 2 * 7 * 144  # contract: not a registry value -- twice the largest shape


def test_an_account_off_the_roster_orders_nothing():
    off = {(a, y) for a in lv.SHARE_ACCOUNT for y in (2023, 2024, 2025)} - set(_targets(lv.SHARE_ACCOUNT))
    assert ("RET-COSTCO", 2023) in off and ("DIST-DPI", 2024) in off


def test_a_moved_share_moves_the_target():
    b = realism_bundle.load()
    share = dict(b.constant("group9_ledger", "SHARE"), Walmart=[31, 31, 31])
    moved = lv.account_targets("RET-WALMART", b.patched(("constant", "group9_ledger", "SHARE"), share))
    assert moved[2023] > lv.account_targets("RET-WALMART")[2023]


@pytest.mark.parametrize("left", [100_001, 123_457, 250_000])
def test_a_closing_order_takes_exactly_what_is_left(left):
    price = {"a": 440, "b": 594, "c": 383}
    got = lv.close_exactly([("a", 48), ("b", 96), ("c", 24)], price, left)
    assert sum(u * price[s] for s, u in got) == left and all(u >= 1 for _, u in got)


def test_prices_that_cannot_reach_the_remainder_are_refused():
    assert lv.close_exactly([("a", 48), ("b", 96)], {"a": 440, "b": 660}, 100_001) is None


def test_days_stay_inside_their_year():
    days = lv.order_days(lambda: 1.0)
    assert all(d.year == y for y, (ds, _) in days.items() for d in ds) and date(2023, 1, 1) in days[2023][0]
