"""Slotting stays out of A4.01's and A4.14's rates (plan U7, U18 Q5). PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import rate_queries as rq

ROWS = [("short_ship", 30.0), ("promo_billback", 14.0)]


@pytest.fixture(scope="module")
def a405():
    import realism_bundle
    return frozenset(realism_bundle.load().constant("group10_floors", "A405_SHARE"))


def test_neither_rate_counts_slotting(a405):
    assert not rq.slotting_counted(rq.deduction_rate, ROWS, 100.0, a405)
    assert not rq.slotting_counted(rq.trade_rate, ROWS, 100.0, rq.TRADE_TYPES)


def test_a_query_that_counts_slotting_is_caught(a405):
    assert rq.slotting_counted(rq.deduction_rate, ROWS, 100.0, a405 | {"slotting"})
    assert rq.slotting_counted(rq.trade_rate, ROWS, 100.0, rq.TRADE_TYPES | {"slotting"})


def test_the_rates_never_share_a_type(a405):
    assert not a405 & rq.TRADE_TYPES
