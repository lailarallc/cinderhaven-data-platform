"""A11.29's card on the built world (tests/trade_share.py; planted failures in tests/test_trade_share.py). A4.14's 14% is
judged across seeds (tests/trade_terms.py; owner, 2026-12-21).
PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import seed_over_settlement
import trade_share as ts


@pytest.fixture(scope="module")
def reg():
    import realism_bundle
    return ts.registry(realism_bundle.load())


def _read(db) -> dict:
    def query(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    return ts.read(query)


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_order_accrues_a11_29s_card_on_what_it_invoiced(db, reg):
    bad = ts.order_problems(_read(db), reg)
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_remittance_takes_what_its_months_orders_accrued_and_a4_15s_excess(db, reg):
    w = _read(db)
    if seed_over_settlement.OVERSETTLE_ON:
        x, (low, high) = ts.excess(w, reg), reg["over"]
        print(f"A4.15: ${float(x['taken']):,.2f} taken over the ${float(x['on']):,.2f} that {x['months']} account-months accrued, "
              f"{float(x['taken'] / x['on']):.2%}; the signed P&L takes {float(reg['over mean']):.1%}")
        print(f"  no payment inside {reg['lag'][0]} to {reg['lag'][1]} days: {x['late']} of them, on ${float(x['late $']):,.2f}")
        print(f"  never taken, the ledger or the account's payments ending first: {x['never']} months that accrued ${float(x['never $']):,.2f}, "
              f"${float(low * x['never $']):,.2f} to ${float(high * x['never $']):,.2f} of excess")
    bad, floored = ts.remittance_problems(w, reg)
    for a, m, dollars in floored:
        print(f"floored: {a} {m:%Y-%m}, ${float(dollars):,.2f} under the card")
    print(f"floored rows: {len(floored)}")
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_small_accounts_carry_a11_29s_card(db, reg):
    w = _read(db)
    paid = {i.removeprefix("SAR-") for i, *_ in w["small_payments"]}
    unpaid = [o for o in w["small_orders"] if o[0].removeprefix("SAO-") not in paid]
    print(f"unpaid at the window's end: {len(unpaid)} of {len(w['small_orders'])} orders, ${float(sum(o[4] for o in unpaid)):,.2f} of trade")
    problem = ts.small_problem(w, reg)
    assert problem is None, problem


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_small_account_payment_takes_its_own_orders_trade(db, reg):
    bad = ts.small_payment_problems(_read(db), reg)
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])
