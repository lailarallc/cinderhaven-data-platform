"""A11.29's card and A4.14's 14% on the built world (tests/trade_share.py; planted failures in tests/test_trade_share.py).
PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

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
def test_every_remittance_carries_a11_29s_card_on_its_months_orders(db, reg):
    bad, floored = ts.remittance_problems(_read(db), reg)
    for a, m, dollars in floored:
        print(f"floored: {a} {m:%Y-%m}, ${float(dollars):,.2f} under the card")
    print(f"floored rows: {len(floored)}")
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_small_accounts_carry_a11_29s_card(db, reg):
    with db.cursor() as cur:
        cur.execute("SELECT count(*) FROM raw.small_account_remittances")
        rows = cur.fetchone()[0]
    problem = ts.small_problem(_read(db), reg, rows)
    assert problem is None, problem


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_recorded_trade_is_a4_14s_share_of_all_gross(db, reg):
    problem = ts.share_problem(_read(db), reg)
    assert problem is None, problem
