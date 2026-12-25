"""The trial's items and first-seen customers on the built world (tests/trial_and_stock.py; planted failures in
tests/test_trial_and_stock.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import realism_bundle
import seed_config as c
import trial_and_stock as t

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
B = realism_bundle.load()


def _query(db, sql):
    with db.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def test_the_trials_launches_and_exits_are_in_the_world_item_by_item(db):
    history = {s: (lo, hi) for s, lo, hi in _query(db, t.SQL_HISTORY)}
    listed = {(chain, s): tuple(x) for chain, s, *x in _query(db, t.SQL_LISTED)}
    bad = t.trial_problems(B, c, history, listed, _query(db, t.SQL_BUILDS), dict(_query(db, t.SQL_SEEN)))
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])


def test_each_year_shows_at_least_a8_02s_new_customers(db):
    want = [round(B.constant("group8_dtc", "new_customers")(y)) for y in range(len(t.YEARS))]
    assert t.customer_problems(want, dict(_query(db, t.SQL_FIRST_ORDERS))) == []
