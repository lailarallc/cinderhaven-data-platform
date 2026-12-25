"""Scan revenue's linked check (tests/disaster_1_linked.py, ruling 20261225-1300) on made-up rows: seed_case_pack.scans' own surge passes with truth's units
read at the right price, and each planted fault goes red. No database. PYTEST_DONT_REWRITE"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from random import Random

import pytest

import disaster_1_linked as linked
import scan_revenue as sr
import seed_case_pack as k
import seed_config as c
import seed_error_injection as inj

SKU = c.ALL_SKUS[0]["sku"]
BANNER, WEEK = c.RETAILER_BANNER[k.WALMART], k.SURGE_WEEK
SHELF, WRONG = (round(100 * v) for v in (c.shelf_price(BANNER, SKU, 1), k.wrong_shelf(SKU)))
WEEKS = [WEEK + timedelta(weeks=n) for n in range(-20, 18)]
STORES = [f"S{i:03d}" for i in range(200)]
CENTER = STORES[:100]


@pytest.fixture(autouse=True)
def here(monkeypatch):
    monkeypatch.setattr(k, "CASE_PACK_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.delenv(k.OFF, raising=False)
    monkeypatch.setattr(c, "RUN_SEED", 2600)                                   # a run seed already used up
    monkeypatch.setattr(k, "item", lambda: (1, SKU))


def surged(price=SHELF):
    """({(store, week): (units, cents)}, {store: the units truth names})."""
    rng = Random(5)
    rows = {(s, w): (n := rng.randint(0, 6), n * (price if w == WEEK else SHELF)) for s in STORES for w in WEEKS}
    changed, paid = k.scans(rows, CENTER, CENTER[:60], date(2024, 9, 4), SHELF, WRONG)
    return {**rows, **changed}, paid


def failed(rows, paid, deal=None):
    """The check, on these rows as scan_revenue.read and the two queries give them."""
    sold = defaultdict(lambda: [0, 0])
    for (_store, w), (n, cents) in rows.items():
        at = sold[w, cents / n if n else None]
        at[0], at[1] = at[0] + n, at[1] + cents
    world = dict(stray=[], pairs={}, never=set(), year_of=[1], dark_range=(1, 2), closed={}, shelf=c.shelf_price,
                 deals={(SKU, BANNER, WEEK): deal / 100} if deal else {}, sold=[(SKU, BANNER, 1, w, n, d / 100) for (w, _), (n, d) in sold.items()])
    asked = {linked.NAMED_SQL: [(len(paid),)], linked.SURGE_SQL: [(n, d / 100, paid.get(s)) for (s, w), (n, d) in rows.items() if w == WEEK]}
    return linked.scan_failed(world, lambda sql, _args: asked[sql]), sr.world_problems(world)


@pytest.mark.parametrize("price", [SHELF, SHELF - 150], ids=["at the shelf", "in an event's week"])
def test_the_surge_passes_with_the_link_and_fails_without_it(price):
    link, alone = failed(*surged(price), None if price == SHELF else price)
    assert link == [] and alone != []


def test_a_surge_row_at_raws_price_is_found():
    rows, paid = surged()
    store = next(s for s, n in paid.items() if n)
    rows[store, WEEK] = rows[store, WEEK][0], rows[store, WEEK][0] * SHELF
    assert failed(rows, paid)[0] == [linked.PRICES]


@pytest.mark.parametrize("at", [(STORES[-1], WEEK), (CENTER[0], WEEKS[0]), (STORES[-1], WEEKS[-1])], ids=["another center, that week", "the center, another week", "neither"])
def test_an_ordinary_row_at_the_scripts_price_is_found(at):
    rows, paid = surged()
    rows[at] = 3, 3 * WRONG
    assert failed(rows, paid)[0] == [linked.PRICES]


def test_a_unit_more_or_less_than_truth_names_is_found():
    rows, paid = surged()
    store = next(s for s, n in paid.items() if n > 1)
    assert linked.PRICES in failed(rows, {**paid, store: paid[store] - 1})[0]
    assert linked.PRICES in failed(rows, {s: n for s, n in paid.items() if s != store})[0]


def test_a_store_named_that_sold_nothing_there_and_a_surge_of_none_are_found():
    rows, paid = surged()
    assert failed(rows, {**paid, "S999": 4})[0] == [linked.SURGE]
    assert linked.SURGE in failed(rows, {})[0]


def test_with_the_switch_off_the_check_reads_the_world_alone(monkeypatch):
    rows, paid = surged()
    ordinary = {at: (n, n * SHELF) for at, (n, _) in rows.items()}
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    assert failed(ordinary, {})[0] == [] and failed(rows, {})[0] == [linked.PRICES] and failed(ordinary, paid)[0] == [linked.SURGE]


def test_truth_is_told_what_each_surged_store_sold():
    found = k.Settled(SKU, 1, (WEEK, 0), WEEK, ("S1", "S2"), ("S1",), (), (("S1", 9), ("S2", 0)))
    assert k.at_the_wrong_price(found) == [("S1", SKU, WEEK, 9), ("S2", SKU, WEEK, 0)]
