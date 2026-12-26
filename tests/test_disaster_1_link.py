"""tests/disaster_1_linked.py without a database: at a run seed already used up, the site's plan and the calendar with the disaster's switch on pass with
the link and fail without it, and each planted fault goes red with it. No assertion holds a figure of the disaster's. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import contextlib
import io
import pickle
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache

import pytest

import disaster_1_linked as linked
import own_site as site
import promo_calendar as pc
import realism_bundle
import seed_case_pack as k
import seed_config as c
import seed_dtc
import seed_error_injection as inj
import seed_own_site as own
import shelf_plan

B = realism_bundle.load()
SPENT = 2600                              # a run seed already used up
DOORS = [(None, "KY", own.WINDOW_START)]


def fresh():
    shelf_plan.chain_shelf.cache_clear()
    shelf_plan.velocity.cache_clear()


@pytest.fixture(scope="module")
def on():
    with pytest.MonkeyPatch.context() as m:
        m.setattr(k, "CASE_PACK_ON", True)
        m.delenv(inj.WORLD_VAR, raising=False)
        m.delenv(k.OFF, raising=False)
        m.setattr(c, "RUN_SEED", SPENT)
        fresh()
        plan = pickle.dumps(own.plan(B, DOORS))            # one plan, handed out fresh each time: the orders are moved where they stand
        m.setattr(own, "plan", lambda b, doors: pickle.loads(plan))
        m.setattr(site, "whole", lru_cache(maxsize=None)(site.whole))       # the same cents over and over: most of the time these tests take
        for of, products in ((site, (c.ALL_SKUS + c.LAUNCH_SKUS,)), (linked.after, (c.ALL_SKUS + c.LAUNCH_SKUS, c.SKU_PACKAGING))):
            m.setattr(of, "registry", lambda *_, reg=of.registry(B, *products): reg)         # the rows, read once
        yield m
    fresh()


@pytest.fixture(scope="module")
def placed(on):
    """The site's orders as the switch-on world holds them."""
    with contextlib.redirect_stdout(io.StringIO()):
        return k.own_site(own.plan(B, DOORS))["orders"]


def asked(orders):
    """`query` on a world whose site has these orders."""
    d = lambda x: f"{x / 100:.2f}"  # noqa: E731
    kind = lambda o: "subscription" if o["subscription"] else "one_time"  # noqa: E731
    answers = {site.ORDERS_SQL: [(o["order_id"], o["at"].year, kind(o), d(o["subtotal"]), d(o["shipping"]), d(0), d(o["total"]), d(o["discount"])) for o in orders],
               site.LINES_SQL: [(o["order_id"], s, q, d(p), d(q * p)) for o in orders for s, q, p in o["lines"]],
               site.CODES_SQL: [(o["order_id"], o["code"], o["email"], o["at"]) for o in orders],
               linked.WHO_SQL: [(o["order_id"], o["at"], o["email"], d(o["subtotal"])) for o in orders], seed_dtc.DOORS_SQL: DOORS}
    return answers.__getitem__


def failed(orders) -> set[str]:
    return set(linked.site_failed(asked(orders), B))


@pytest.fixture(scope="module")
def link(placed):
    return linked.site_link(B, DOORS)


def test_the_site_passes_with_the_link_and_fails_without_it(placed, link):
    moved, unsent = link
    assert moved and unsent
    assert failed(placed) == set()
    alone = linked.read_site(asked(placed))
    w, days, _ = linked.put_back(alone, [], [])
    red = {name for name, found in linked.site_problems(w, days, B).items() if found}
    assert red == set(linked.SITE), f"read without the link, still green: {set(linked.SITE) - red}"


def test_a_part_of_the_link_left_out_is_found(placed, link):
    moved, unsent = link
    names = lambda *x: {n for n, found in linked.site_problems(*linked.put_back(linked.read_site(asked(placed)), *x)[:2], B).items() if found}  # noqa: E731
    assert names([], unsent) == {"orders by month and type"}                    # the orders on the days they landed
    assert {"orders by type", "dollars"} <= names(moved, unsent[1:])         # one box not put back. A month has room for under one order, a year has none


def _less(orders, test):
    n = next(i for i, o in enumerate(orders) if test(o))
    return [*orders[:n], *orders[n + 1:]]


def _with(orders, test, change):
    n = next(i for i, o in enumerate(orders) if test(o))
    return [*orders[:n], {**orders[n], **change(orders[n])}, *orders[n + 1:]]


def test_another_fault_of_the_disasters_year_does_not_hide_behind_it(placed):
    one, box = (lambda o: o["at"].year == 2024 and not o["subscription"]), (lambda o: o["at"].year == 2024 and o["subscription"])
    assert {"orders by type", "dollars"} <= failed(_less(placed, one)) and {"orders by type", "dollars"} <= failed(_less(placed, box))
    assert failed(_with(placed, lambda o: one(o) and o["at"].month == 3, lambda o: {"at": o["at"].replace(month=5, day=1)})) == {"orders by month and type"}
    assert failed(_with(placed, one, lambda o: {"subtotal": o["subtotal"] + 1})) == {"dollars"}
    more = lambda o: {"lines": [(s, q + 60 * (n == 0), p) for n, (s, q, p) in enumerate(o["lines"])]}  # noqa: E731
    assert {"parcels and 3PL", "size shares", "jars"} <= failed(_with(placed, one, more))


def test_an_order_that_landed_later_and_is_not_there_is_found(placed, link):
    (at, email, _cents), _day = link[0][0]
    assert linked.LANDED in failed(_less(placed, lambda o: (o["at"], o["email"]) == (at, email)))


# ---------------------------------------------------------------- the calendar
@pytest.fixture
def calendar(on, monkeypatch):
    """The used-up seed's calendar, with the script on a made-up size: one Sprouts lists all through, above the price it matches."""
    size = min(s for s in k.on_all_through(shelf_plan.chain_shelf("Sprouts")) if c.shelf_price("Sprouts", s, 1) > k.SCRIPTED.match)
    monkeypatch.setattr(k, "item", lambda: (1, size))
    return pc.offline(B)


def alone(w) -> set[str]:
    return {name for name, found in pc.problems(w, B).items() if found} & set(linked.CALENDAR)


def _is_the_match(e):
    return (e[1], e[2], e[3]) == (k.item()[1], k.SPROUTS, k.SCRIPTED.match_from)


def test_the_calendar_passes_with_the_event_set_aside(calendar):
    assert sum(map(_is_the_match, calendar["events"])) == 1
    assert linked.calendar_failed(calendar, B) == []
    # the same event again on a size that has the row's most: read alone, the event is one too many and its weeks run over
    full, spans = _with_a_full_year(calendar), {"counts", "promoted weeks"}
    assert spans <= alone(full) and not spans & set(linked.calendar_failed(full, B))           # the filler's depths are no draw, so they are not asked about


def _with_a_full_year(calendar):
    """The calendar with the match on a size whose ordinary year is as full as A7.18 lets it be."""
    ordinary, _ = linked.ordinary(calendar["events"])
    size, (_, most), (_, weeks) = k.item()[1], pc.rows()["events"]["Sprouts"], pc.rows()["promoted"]["Sprouts"]
    mine = [e for e in ordinary if (e[1], e[2]) == (size, k.SPROUTS) and pc.year_of(e[3]) == 2024]
    room = weeks - sum(pc.weeks_of(e) for e in pc.events({"events": mine}))
    first = date(2024, 2, 4)
    extra = [(f"filler {n}", size, k.SPROUTS, first, first + timedelta(weeks=(room if n == 0 else 0)) - timedelta(days=1), .1, "TPR", None, "billback")
             for n in range(most - len(mine))]
    if not extra:
        mine_last = mine[-1]
        extra, ordinary = [(*mine_last[:4], mine_last[4] + timedelta(weeks=room), *mine_last[5:])], [e for e in ordinary if e is not mine_last]
    match = [e for e in calendar["events"] if _is_the_match(e)]
    return {**calendar, "events": [*(e for e in ordinary if not e[0].startswith("gave way")), *extra, *match]}


def test_what_gave_way_is_put_back(calendar, monkeypatch):
    """An ordinary event of the size, laid over the match's first day: gone from the world, and back in the ordinary calendar."""
    import seed_promo_calendar as cal
    size, start = k.item()[1], k.SCRIPTED.match_from
    drawn = [e for e in cal.account_year(k.SPROUTS, 2024) if e[0] == size and e[3] < start]
    drawn[0] = (*drawn[0][:2], start - timedelta(weeks=1), start + timedelta(days=6), *drawn[0][4:])
    monkeypatch.setattr(cal, "account_year", lambda account, year: drawn if year == 2024 else [])
    rows = lambda events: [(f"P{n}", *e[:6], None, e[6]) for n, e in enumerate(events)]  # noqa: E731
    built, whole = rows(k.match_event(drawn)), Counter(e[1:] for e in rows(drawn))
    assert len(built) == len(drawn) and Counter(e[1:] for e in built) != whole
    back, bad = linked.ordinary(built)
    assert bad == [] and Counter(e[1:] for e in back) == whole


def test_a_fault_of_the_ordinary_calendar_does_not_hide_behind_the_event(calendar):
    size = next(e[1] for e in calendar["events"] if e[2] == "RET-KROGER")
    broken = {**calendar, "events": [e for e in calendar["events"] if (e[1], e[2]) != (size, "RET-KROGER")]}
    assert {"counts", "promoted weeks"} <= set(linked.calendar_failed(broken, B))
    without = {**calendar, "events": [e for e in calendar["events"] if not _is_the_match(e)]}
    assert linked.EVENT in linked.calendar_failed(without, B)


def test_the_disasters_event_can_be_what_puts_a_tier_out_and_the_link_takes_it_out(calendar):
    """Sprouts' year rewritten on the row's mix, with events added in the match's own tier until the match is the one too many."""
    match, depths = next(e for e in calendar["events"] if _is_the_match(e)), pc.rows()["depth"]
    others = [e for e in calendar["events"] if e[2] != k.SPROUTS or pc.year_of(e[3]) != 2024 or e is match]
    middle = {name: (low + high) / 200 for name, (_, low, high) in depths.items()}
    even = [name for name, (share, _, _) in depths.items() for _ in range(share // 10)]                # ten events: 6, 3 and 1

    def world(names):
        first = lambda n: date(2024, 1, 7) + timedelta(weeks=n)  # noqa: E731
        return {**calendar, "events": [*others, *((f"filler {n}", k.item()[1], k.SPROUTS, first(n), first(n) + timedelta(days=6), middle[name],
                                                   "feature" if name == "feature" else "TPR", None, "billback") for n, name in enumerate(names))]}
    tier = pc.tier(float(match[5]))
    tips = [n for n in range(6 if tier else 1) if "depths" in alone(world(even + [tier] * n)) and "depths" not in linked.calendar_failed(world(even + [tier] * n), B)]
    assert tips, "the match never makes the difference"


@pytest.mark.parametrize("chain", ["RET-KROGER", k.SPROUTS])
def test_one_wrong_depth_in_the_ordinary_calendar_is_found(calendar, chain):
    """One TPR at a feature's depth, at the disaster's chain and at another: the reader's own rule, with its limit as it was."""
    low, high = pc.rows()["depth"]["feature"][1:]
    n, e = next((n, e) for n, e in enumerate(calendar["events"]) if e[2] == chain and e[6] == "TPR" and pc.year_of(e[3]) == 2024 and not _is_the_match(e))
    wrong = [*calendar["events"][:n], (*e[:5], (low + high) / 200, *e[6:]), *calendar["events"][n + 1:]]
    assert linked.calendar_failed({**calendar, "events": wrong}, B) == ["depths"]


def test_a_world_without_the_disaster_is_read_alone(calendar, placed, monkeypatch):
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    assert linked.site_link(B, DOORS) == ([], []) and linked.ordinary(calendar["events"]) == (calendar["events"], [])
    assert set(linked.SITE) == failed(placed)                    # the switch off and the boxes gone: nothing excuses them


def test_no_problem_holds_a_figure():
    assert not any(ch.isdigit() for name in (*linked.CALENDAR, *linked.SITE, *linked.SEASON, linked.LANDED, linked.EVENT) if name != "parcels and 3PL" for ch in name)
