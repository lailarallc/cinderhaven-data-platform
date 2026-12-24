"""tests/everyday_sales.py on a made-up chain, each fault planted (owner queue 20261224-0145-U11-season-and-promotions). The seeder's own scan,
replayed with the response on, is read with `python tests/season_expectation.py --promoted`; the figures are in docs/sizing/promo_slice9_plan.md,
section 12. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import random
import re
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache

import pytest

import everyday_sales as es
import season as s
import season_expectation as e
import seed_promo_response as r

REG = s.registry()
WEEKS = [date(2023, 1, 7) + timedelta(weeks=i) for i in range(156)]
SKU, SISTER, OTHER = "A", "B", "C"
CATEGORY = {SKU: "sauces", SISTER: "gifting", OTHER: "flat"}
PACE = {SKU: 400.0, SISTER: 300.0, OTHER: 100.0}          # big shelves, so a week's own noise is small beside a fault
STORES = {f"S{i:03d}": "CHAIN" for i in range(40)}
SHELF, CUT = 1000, 800                                     # cents
SPANS = {SKU: [(8, 3), (34, 4), (61, 3), (90, 4), (113, 3), (140, 4)], SISTER: [(20, 4), (75, 3), (125, 4)], OTHER: []}
EVENTS = [(k, "CHAIN", WEEKS[i] - timedelta(6), WEEKS[i + n - 1]) for k, xs in SPANS.items() for i, n in xs]
flat = lambda sku, account, week: 1.0  # noqa: E731


@lru_cache(maxsize=None)
def world(lift: float = 1.0, dip: float = 1.0, month=None, on: bool = True) -> es.Sales:
    """A7.17 worked by hand on a made-up chain: 70% of the stores run an event, shown A7.16's five ways."""
    rng, rates = random.Random(7), es.rates()
    out = es.Sales(WEEKS, STORES)
    calm = {k: [PACE[k] * s.week_rate(REG, CATEGORY[k], w) * (month(k, w) if month else 1.0) for w in WEEKS] for k in PACE}
    gain = lift * ((CUT / SHELF) ** rates["elasticity"] - 1)
    for store in STORES:
        sold, price = {k: list(v) for k, v in calm.items()}, defaultdict(lambda: SHELF)
        for k, spans in SPANS.items() if on else ():
            for start, n in spans:
                if rng.random() > 0.7:
                    continue
                for i in range(start, start + n):
                    more = calm[k][i] * gain * rng.choices((1.0, *r.A717_TIMES.values(), 1.0), (60, 15, 10, 5, 10))[0]
                    sold[k][i] += more
                    price[k, i] = CUT
                    rest = sum(calm[x][i] for x in PACE if x != k)
                    for x in PACE:
                        if x != k:
                            sold[x][i] -= more * rates["own"] * calm[x][i] / rest
                for i in range(start + n, start + n + rates["dip weeks"]):
                    sold[k][i] -= dip * more * rates["dip"] / rates["dip weeks"]
        for k in PACE:
            for i, w in enumerate(WEEKS):
                u = max(0, round(rng.gauss(sold[k][i], sold[k][i] ** 0.5)))
                out.add(k, store, w, u, u * price[k, i])
    return out


def read(sales: es.Sales, events=EVENTS) -> tuple[es.Everyday, dict, dict]:
    judged = set(sales.units)
    fair = es.Everyday(sales, events, judged, CATEGORY, 0.0)
    cells = defaultdict(lambda: [0, 0])
    for (sku, store), units in sales.units.items():
        for w, u in zip(WEEKS, units):
            cells[sku, "CHAIN", w][0] += u
            cells[sku, "CHAIN", w][1] += u * u
    rows = [(*k, *v) for k, v in cells.items()]
    units, var = s.scan_cells(fair.cells(rows), CATEGORY, flat, 0.0)
    return fair, rows, {"units": {**units, "condiments": {w: s.week_rate(REG, "condiments", w) for w in WEEKS}}, "var": var}


def problems(got: dict) -> list[str]:
    return s.scan_problems(REG, got["units"])


def test_the_rates_are_the_rows_and_the_seeders():
    got = es.rates()
    assert (got["elasticity"], got["dip"] * 100, got["dip weeks"], got["own"] * 100) == (r.A717_ELASTICITY, r.A717_DIP, r.A717_DIP_WEEKS, r.A717_OWN)
    assert got["shown"] == pytest.approx(sum(p * t for p, t in zip(r.A716_SHOWN.values(), r.TIMES[1:])) / 100)


def test_near_nothing_the_mean_is_over_the_ways_and_not_the_floor_of_the_mean():
    ways = es.rates()["ways"]
    assert sum(p for _, p in ways) == pytest.approx(1)
    mean, var = es.left((-0.3, 0.5), ways)
    assert mean == pytest.approx(1 + 0.2 * es.rates()["shown"]) and var == pytest.approx(0.34 * es.rates()["shown var"])
    floored = sum(p * max(0, 1 - 0.8 * x) for x, p in ways)
    assert es.left((-0.8,), ways)[0] == pytest.approx(floored) and floored > 1 - 0.8 * es.rates()["shown"]
    assert es.left((-3.0,), ways) == (0, 0)


def test_it_calls_no_seeder_function():
    code = (e.ROOT / "tests" / "everyday_sales.py").read_text(encoding="utf-8")
    assert re.findall(r"^\s*(?:import|from) (\w+)", code, re.M) == ["__future__", "math", "re", "array", "bisect", "collections", "datetime",
                                                                    "functools", "itertools", "yaml", "season"]


def test_a_world_on_the_rows_reads_as_everyday_sales_and_fails_as_scanned():
    fair, rows, got = read(world())
    assert problems(got) == [] and es.response_problems(fair.response(flat)) == []
    bare = s.scan_cells(rows, CATEGORY, flat, 0.0)[0]
    assert problems({"units": {**bare, "condiments": got["units"]["condiments"]}})                 # no tilt taken out


def test_with_no_price_cut_every_row_comes_back_as_it_was():
    fair, rows, _ = read(world(on=False))
    assert fair.events == [] and fair.cells(rows) is rows and fair.response(flat) == {}


def test_a_month_the_season_does_not_have_fails_the_season_check():
    got = read(world(month=lambda k, w: 1.05 if (k, w.month) == (SKU, 3) else 1.0))[2]
    assert [x[:10] for x in problems(got)] == ["sauces Mar"]


def test_gifting_without_its_lift_fails_the_season_check():
    got = read(world(month=lambda k, w: 1 / 1.25 if k == SISTER and w.month > 10 else 1.0))[2]
    assert any(x.startswith("gifting Dec") for x in problems(got)) and any(x.startswith("gifting Q4/Q1") for x in problems(got))


def test_another_calendar_fails_the_season_check():
    moved = [(k, a, first + timedelta(weeks=9), last + timedelta(weeks=9)) for k, a, first, last in EVENTS]
    assert problems(read(world(), moved)[2])


@pytest.mark.parametrize("fault, part", [({"lift": 1.2}, "lift"), ({"dip": 0.0}, "dip")])
def test_a_response_off_the_row_fails_the_response_check(fault, part):
    bad = es.response_problems(read(world(**fault))[0].response(flat))
    assert any(x.startswith(part) for x in bad), bad


def test_a_small_size_beside_a_big_one_on_promotion_is_never_divided_by_nothing():
    """Its sales can be left near nothing in a store. The size's week at the chain is divided, not the store's."""
    sales = es.Sales(WEEKS, STORES)
    for store in STORES:
        for i, w in enumerate(WEEKS):
            cut = 20 <= i < 24
            sales.add(SKU, store, w, 1500 if cut else 400, (1500 if cut else 400) * (CUT if cut else SHELF))
            sales.add(OTHER, store, w, 0 if cut else 4, 0 if cut else 4 * SHELF)
    fair = es.Everyday(sales, [(SKU, "CHAIN", WEEKS[20], WEEKS[23])], set(sales.units), CATEGORY, 0.0)
    for w, n, n2, more in ((x[2], *x[3:]) for x in fair.cells([(OTHER, "CHAIN", w, 1, 1) for w in WEEKS]) if len(x) == 6):
        assert n >= 0 and n2 >= 0 and more >= 0, w


class Cursor:
    """raw as a made-up world holds it, by the query that asks."""

    def __init__(self, sales: es.Sales, cut: bool):
        self.rows = {es.CUT_SQL: [(1,)] if cut else [], es.JUDGED_SQL: list(sales.units), es.EVENTS_SQL: EVENTS,
                     es.ROWS_SQL: [(k, store, w, u, u * p) for (k, store), units in sales.units.items()
                                   for w, u, p in zip(WEEKS, units, sales.price[k, store])]}

    def execute(self, sql, args=()):
        self.asked, self.found = getattr(self, "asked", []) + [sql], list(self.rows.get(sql, STORES.items()))

    def fetchall(self):
        return self.found

    def fetchmany(self, n):
        out, self.found = self.found[:n], self.found[n:]
        return out


def test_a_built_world_reads_the_same_and_reads_no_row_with_no_price_cut():
    got = es.read(cur := Cursor(world(), True), WEEKS, [], WEEKS[0], CATEGORY, 0.0)
    want = read(world())[0]
    assert (got.events, got.move) == (want.events, want.move) and es.ROWS_SQL in cur.asked
    off = es.read(cur := Cursor(world(on=False), False), WEEKS, [], WEEKS[0], CATEGORY, 0.0)
    assert cur.asked == [es.CUT_SQL] and off.cells(rows := [("A", "CHAIN", WEEKS[0], 1, 1)]) is rows
