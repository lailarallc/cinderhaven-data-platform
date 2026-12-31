"""What follows an own-site order on the built world (tests/own_site_after.py; planted failures in
tests/test_own_site_after.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

from datetime import timedelta

import pytest

import channel_inversion
import own_site_after as after
import realism_bundle
import seed_price_inversion
from seed_config import ALL_SKUS, LAUNCH_SKUS, SKU_PACKAGING, WINDOW_END

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]


def _query(db, sql):
    with db.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


@pytest.fixture(scope="module")
def reg():
    return after.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS, SKU_PACKAGING)


@pytest.fixture(scope="module")
def world(db):
    return after.read(lambda sql: _query(db, sql))


def _none(bad):
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])


def test_own_site_customers_live_where_a8_20_puts_them(world, reg):
    _none(after.state_problems(world, reg))


def test_own_site_cards_are_a8_21s_mix(world, reg):
    _none(after.card_problems(world, reg))


def test_own_site_disputes_are_group_8s_by_month_and_network(world, reg):
    print("not written: {:.0f} disputes in the window's first month, on orders from before it; {:.0f} after its last "
          "full month, on that month's orders".format(*reg["unseen"]))
    _none(after.chargeback_problems(world, reg))


def test_own_site_refunds_are_a8_14s(world, reg):
    late = sum(WINDOW_END - o["day"] < timedelta(days=after.REFUND_DAYS) for o in world["orders"].values())
    print(f"left out of the rates: {late:,} orders whose {after.REFUND_DAYS} days run past the window")
    for y, (glass, broke) in after.glass_by_year(world, reg).items():
        print(f"{y}: {glass:.1%} of orders are glass orders, so breakage is {broke:.1%} of refunds")
    _none(after.refund_problems(world, reg, WINDOW_END))


def test_an_own_site_order_costs_its_parcel_and_3pl(world, reg):
    _none(after.cost_problems(world, reg))


def test_own_site_parcels_and_3pl_are_the_ledgers_by_year(world, reg):
    _none(after.bill_problems(world, reg))


def test_no_own_site_order_collects_sales_tax(world):
    _none(after.tax_problems(world))


def test_every_own_site_order_shipped(world):
    _none(after.sent_problems(world))


def test_an_own_site_order_pays_a8_11s_card_fee_and_no_other(world, reg):
    gap = sum(o["fee"] - reg["payment"] * o["subtotal"] for o in world["orders"].values())
    print(f"rounding each order's fee to the cent: ${float(gap) / 100:+,.2f} over the window")
    _none(after.fee_problems(world, reg))


def test_the_code_the_other_checks_leave_out_is_on_the_disasters_orders_alone(db):
    rows = _query(db, f"SELECT email, created_at::date FROM raw.shopify_orders WHERE discount_code = '{after.CODE}'")
    _none(channel_inversion.code_problems([dict(email=e, day=d) for e, d in rows], seed_price_inversion.active()))
