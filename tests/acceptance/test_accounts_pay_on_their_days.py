"""A9.11's days to pay on the built world (tests/payment_days.py; planted failures in tests/test_payment_days.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import payment_days as pd
import realism_bundle

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]


@pytest.fixture(scope="module")
def days():
    return pd.terms(realism_bundle.load())


@pytest.fixture(scope="module")
def world(db):
    def query(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    return pd.read(query)


def test_every_payment_lands_on_its_accounts_day_and_none_is_written_past_the_window(world, days):
    late = pd.unpaid(world, days)
    print(f"open at the window's end: {len(late)} of {len(world['months'])} account-months, "
          f"${sum(float(v) for k in late for _, v in world['months'][k]):,.0f}")
    for channel in ("RET", "DIST"):       # what a days-to-collect figure leaves out, by the PO's year
        for year in sorted({m.year for _, m in world["months"]}):
            mine = [k for k in late if k[0].startswith(channel) and k[1].year == year]
            print(f"  {channel} orders of {year} still unpaid: {sum(world['orders'][k] for k in mine)}, "
                  f"${sum(float(v) for k in mine for _, v in world['months'][k]):,.0f}")
    bad = pd.problems(world, days)
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])


def test_each_accounts_days_from_shipping_to_payment_are_a9_11s(world, days):
    off = []
    for a, (got, held) in pd.built(world, days).items():
        print(f"{a}: {got:.2f} days against A9.11's {days[pd.ACCOUNTS[a]]}; {held} payments held to their last shipment")
        if not abs(got - days[pd.ACCOUNTS[a]]) <= float(pd.HALF):
            off.append(a)
    assert off == []
