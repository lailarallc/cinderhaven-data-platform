"""A4.31's wrong trade claims in the built world (generation/seed_trade_claims.py; owner queue 20261223-2022, ruled by the reviewer, for owner
review). PYTEST_DONT_REWRITE

The row's dollars take 9% of gross as the billback and MCB flow, and A7.18's calendar at A4.13's middle rates makes about half of that. So this
stays red: the figure is not reached by a rate, a base or a second claim an event. No failure prints a dollar or a count.
"""
from __future__ import annotations

import pytest

import bucket3 as b3
import company_character as cc
import realism_bundle

B = realism_bundle.load()
GROSS = {y: 40e6 for y in b3.YEARS}         # contract: not a registry value -- made up
DUE = B.constant("group10_floors", "INVALID_TRADE") * 40e6


def test_claims_at_the_rows_dollars_pass_and_half_of_them_or_none_fail():
    at = lambda part: {y: [part * DUE / 400] * 400 for y in b3.YEARS}  # noqa: E731
    assert b3.trade_claim_problems(B, at(1), GROSS) == []
    assert b3.trade_claim_problems(B, at(0.5), GROSS) == b3.trade_claim_problems(B, {y: [] for y in b3.YEARS}, GROSS) == ["y1", "y2", "y3"]


@pytest.mark.db
def test_the_wrong_trade_claims_come_to_a4_31s_dollars(db):
    with db.cursor() as cur:
        claims = b3.trade_claims(cur)
    by_channel = [cc.read_channel(db, c) for c in cc.CHANNELS]
    bad = b3.trade_claim_problems(B, claims, {y: float(sum(v[y] for v in by_channel)) for y in b3.YEARS})
    del claims, by_channel
    assert bad == [], "A4.31's dollars, by the 9% flow, are not in the world: " + ", ".join(bad)
