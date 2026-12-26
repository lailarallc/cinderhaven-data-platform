"""The linked checks of ruling 20261226-0200 on made-up rows (tests/disaster_1_linked.py): the disaster's cut is put back and nothing else is, and the cause of
the promotions test's red is read as its reader reads an event. Each planted fault goes red. No database. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "acceptance"))
import disaster_1_linked as linked
import realism_bundle
import seed_case_pack as k
import seed_config as c
import seed_error_injection as inj
import test_generator_parity as parity

SKU, DAY, PRICE = c.ALL_SKUS[0]["sku"], k.SCRIPTED.plant_week - timedelta(days=3), 4.25
OURS = ("cinderhaven", "cut", k.CUT_REASON)


@pytest.fixture(autouse=True)
def here(monkeypatch):
    monkeypatch.setattr(k, "CASE_PACK_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.delenv(k.OFF, raising=False)
    monkeypatch.setattr(c, "RUN_SEED", 2600)                                   # a run seed already used up
    monkeypatch.setattr(k, "item", lambda: (1, SKU))


def line(order, before=240, left=None, day=DAY, who=OURS):
    """One of CUT_LINES_SQL's rows: a line the disaster cut, or cut to `left`."""
    left = k.cut_to(order, before) if left is None else left
    return order, day, left, PRICE, *who, before, left


def uncut(order, units=240, day=DAY):
    return order, day, units, PRICE, None, None, None, None, None


def test_each_line_the_disaster_cut_is_put_back_at_its_right_price():
    rows = [line("O1"), line("O2", 480), uncut("O3", 12), uncut("O4", day=DAY + timedelta(weeks=1))]      # a line of one case is not cut, nor another week's
    undone, bad = linked.cut_back(lambda *_: rows, {("O2", SKU): 500})
    one, two = (n - k.cut_to(o, n) for o, n in (("O1", 240), ("O2", 480)))
    assert bad == [] and undone == [("O1", SKU, one, one * 425), ("O2", SKU, two, two * 500)] and one > 0 < two


@pytest.mark.parametrize("fault", [line("O2", left=k.PACK * 19 if k.cut_to("O2", 240) != k.PACK * 19 else k.PACK * 18),
                                   line("O2", who=("retailer", "cut", k.CUT_REASON)), line("O2", who=("cinderhaven", "cut", "another")), uncut("O2")])
def test_a_cut_the_script_does_not_make_is_left_as_it_is_and_said(fault):
    undone, bad = linked.cut_back(lambda *_: [line("O1"), fault], {})
    assert [u[0] for u in undone] == ["O1"] and bad == [linked.CUTS]
    assert linked.cut_back(lambda *_: [fault], {}) == ([], [])                 # no cut of the disaster's in the world: an ordinary one is no fault


def test_with_nothing_to_put_back_the_world_is_read_alone(monkeypatch):
    def refused(*_):
        raise AssertionError("the switch is off, and the lines were read")
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    assert linked.cut_back(refused, {}) == ([], [])


@pytest.mark.parametrize("cases", [-1, 1])
def test_one_case_too_few_or_too_many_put_back_is_red(cases):
    b = realism_bundle.load()
    good = {(a, y): parity.ordered(b, a, t) for a in b.constant("group9_ledger", "SHARE") if a != "small" for t, y in enumerate(parity.YEARS)}
    (_, _, _, cents), = linked.cut_back(lambda *_: [line("O1")], {})[0]
    as_built = {**good, ("Kroger", 2024): good["Kroger", 2024] - cents / 100}
    assert parity.wholesale_gross_problems(b, as_built) == ["Kroger 2024: off"]
    assert parity.wholesale_gross_problems(b, {**as_built, ("Kroger", 2024): as_built["Kroger", 2024] + cents / 100}) == []
    assert parity.wholesale_gross_problems(b, {**as_built, ("Kroger", 2024): as_built["Kroger", 2024] + cents / 100 + cases * k.PACK * PRICE}) == ["Kroger 2024: off"]


# ---------------------------------------------------------------- the promotions reader
def test_the_surges_sales_are_read_at_the_shelf_and_nothing_else_is_touched():
    asked = []

    class Cur:
        def execute(self, sql, args=None):
            asked.append((sql, args))

        def fetchall(self):
            return ["as the world says"]
    cur = linked.AtTheShelf(Cur(), SKU)
    cur.execute("SELECT 1 FROM raw.scan_data d WHERE d.week_ending < %s", (DAY,))
    cur.execute("SELECT sku FROM raw.promotions")
    more = round(c.shelf_price("Walmart", SKU, 1) - k.wrong_shelf(SKU), 2)
    assert f"coalesce(t.units, 0) * {more:.2f} AS dollars_sold" in asked[0][0] and asked[0][0].endswith("t.week_ending) = (x.store_id, x.sku, x.week_ending)) d WHERE d.week_ending < %s")
    assert asked[0][1] == (DAY,) and asked[1] == ("SELECT sku FROM raw.promotions", None) and cur.fetchall() == ["as the world says"]
    assert more > 0 and asked[0][0].count("%") == 1


@pytest.mark.parametrize("first,last,covered", [(-13, -7, False), (-13, -6, True), (0, 0, True), (0, 13, True), (1, 14, False)])
def test_an_event_covers_the_surge_week_as_the_reader_counts_its_weeks(first, last, covered):
    """In days from the week's end. everyday_sales takes the scan weeks from the first that ends on or after the event's first day to the first that ends on or after its last."""
    from bisect import bisect_left
    weeks = [k.SURGE_WEEK + timedelta(weeks=n) for n in range(-4, 5)]
    a, z = (k.SURGE_WEEK + timedelta(days=n) for n in (first, last))
    assert (4 in range(bisect_left(weeks, a), bisect_left(weeks, z) + 1)) == covered == linked.covers_the_surge([(a, z)])
    assert not linked.covers_the_surge([])


@pytest.mark.parametrize("response,event,same", [({"lift": (1.0, .1)}, True, True), ({}, False, True), ({}, True, False), ({"lift": (1.0, .1)}, False, False)])
def test_a_world_where_the_red_and_its_cause_part_is_found(monkeypatch, response, event, same):
    import season_expectation

    class Cur:
        def execute(self, *_):
            pass

        def fetchall(self):
            return [(k.SURGE_WEEK - timedelta(days=6), k.SURGE_WEEK)] if event else []
    monkeypatch.setattr(season_expectation, "built", lambda _cur: {"response": response})
    assert linked.cause_agrees(Cur()) is same
    assert linked.promotions_failed(Cur()) is bool(response)


# ---------------------------------------------------------------- the season
class SmallWorld:
    """Four sizes, one of each category, at twelve Walmart stores: raw's answers to the season reader, on A7.19 with the outage tilt. Half the stores sold
    the surge week at the wrong price. `event`: weeks from the surge week to the size's one event there. `wrong`: {(size, month): times}."""
    STORES = [f"S{n:02d}" for n in range(12)]

    def __init__(self, event: int, wrong: dict | None = None):
        import season
        import season_expectation
        import seed_scan_data as g
        weeks = g.get_week_endings(c.WINDOW_START, c.WINDOW_END)
        reg, tilt = season.registry(), season_expectation.tilt()
        of = {p["sku"]: season.category(p) for p in c.ALL_SKUS}
        sizes = {of[SKU]: SKU} | {cat: next(s for s in of if of[s] == cat) for cat in reg["lift"] if cat != of[SKU]}
        self.scans, first = [], k.SURGE_WEEK + timedelta(weeks=event, days=-6)
        self.events = [(SKU, k.WALMART, first, first + timedelta(days=6))]
        for cat, sku in sizes.items():
            for i, w in enumerate(weeks):
                if w.year > c.WINDOW_START.year + 2:
                    continue
                units = round(4000 * season.week_rate(reg, cat, w) * tilt[f"{cat} {w:%b}"] * g.story_trend(sku, k.WALMART, (w - weeks[0]).days // 7 / len(weeks))
                              * (wrong or {}).get((sku, w.month), 1))
                shelf = round(c.shelf_price("Walmart", sku, w.year - c.WINDOW_START.year) * 100)
                for n, store in enumerate(self.STORES):
                    surged = units // 2 if (sku, w) == (SKU, k.SURGE_WEEK) and n % 2 else 0
                    self.scans.append((sku, store, w, units, units * shelf - surged * (shelf - round(k.wrong_shelf(SKU) * 100)), surged))

    def execute(self, sql, args=None):
        import re

        import everyday_sales as es
        import season
        put = re.search(re.escape(linked.AT_THE_SHELF).replace(re.escape("{more}"), r"(-?[\d.]+)"), sql)
        more = round(float(put[1]) * 100) if put else 0
        rows = [(sku, store, w, units, cents + surged * more) for sku, store, w, units, cents, surged in self.scans]
        squares = {}
        for sku, _store, w, units, _cents in rows:
            n, n2 = squares.get((sku, w), (0, 0.0))
            squares[sku, w] = n + units, n2 + float(units) ** 2
        doors = sorted({(sku, store) for sku, store, *_ in rows})
        self.rows = {season.SCAN_SQL: [(sku, k.WALMART, w, *x) for (sku, w), x in squares.items()], es.CUT_SQL: [(1,)], es.JUDGED_SQL: doors, es.EVENTS_SQL: self.events,
                     "SELECT store_id, retailer_id FROM raw.stores WHERE retailer_id IS NOT NULL": [(s, k.WALMART) for s in self.STORES],
                     es.ROWS_SQL: rows}[sql.replace(put[0], "raw.scan_data") if put else sql]

    def fetchall(self):
        out, self.rows = self.rows, []
        return out

    def fetchmany(self, _n):
        return self.fetchall()


def test_the_season_is_read_at_the_shelf_where_an_event_covers_the_surge_week():
    import season_expectation
    small = SmallWorld(event=0)
    assert season_expectation.built(small)["response"] and not season_expectation.built(linked.at_the_shelf(small))["response"]       # a price cut as scanned, none at the shelf
    assert linked.season_failed(small) == []
    assert linked.season_failed(SmallWorld(event=0, wrong={(SKU, 3): 1.5})) == list(linked.SEASON)


def test_with_no_event_over_the_surge_week_the_link_changes_no_reading():
    import season_expectation
    for wrong in (None, {(SKU, 3): 1.5}):
        small = SmallWorld(event=8, wrong=wrong)
        alone, at = season_expectation.built(small), season_expectation.built(linked.at_the_shelf(small))
        assert alone == at and alone["units"] == alone["scanned"], "a unit was taken out"
        assert linked.season_failed(small) == (list(linked.SEASON) if wrong else [])
