"""The promo calendar, without a database (plan U11 slice 4): this run seed's own calendar keeps A7.18, A3.10, A3.24 and A4.13
(tests/promo_calendar.py), and every check goes red on a calendar broken for it. tests/acceptance/test_promo_calendar_in_the_world.py runs
the same checks on the built world."""
from __future__ import annotations

import random
import re
from collections import Counter
from datetime import date, timedelta
from itertools import product
from types import SimpleNamespace

import pytest
import yaml

import promo_calendar as pc
import realism_bundle
import seed_case_pack
import seed_orders
import seed_promo_calendar as cal
import seed_shared
import seed_trade_claims as tc

B = realism_bundle.load()
WEEK = timedelta(days=7)


@pytest.fixture(scope="module", autouse=True)
def _without_disaster_1():
    """The ordinary calendar's rows. Sprouts' price match beside them is test_disaster_1_link.py's."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(seed_case_pack, "CASE_PACK_ON", False)
        yield


@pytest.fixture(scope="module")
def world():
    return pc.offline(B)


def test_this_seeds_calendar_keeps_every_row(world):
    assert {k: v[:3] for k, v in pc.problems(world, B).items() if v} == {}


def test_the_same_seed_writes_the_same_calendar(world):
    assert pc.offline(B)["events"] == world["events"] and pc.offline(B)["windows"] == world["windows"]


# ---------------------------------------------------------------- every check goes red
def _event(w, test, **changes):
    """The world with the first event that passes `test` changed."""
    out, done = [], False
    for row in w["events"]:
        e = dict(zip(pc.EVENT, row))
        if not done and test(e):
            e, done = {**e, **{k: v(e) if callable(v) else v for k, v in changes.items()}}, True
        out.append(tuple(e[k] for k in pc.EVENT))
    assert done
    return {**w, "events": out}


def _window(w, i=0, **changes):
    x = dict(zip(pc.WINDOW, w["windows"][i])) | changes
    return {**w, "windows": [*w["windows"][:i], tuple(x[k] for k in pc.WINDOW), *w["windows"][i + 1:]]}


def _all(w, **changes):
    return {**w, "events": [tuple((e | {k: v(e) for k, v in changes.items()})[k] for k in pc.EVENT) for e in pc.events(w)]}


def at(account):
    return lambda e: e["account"] == account


def _costco(w):
    return _event(w, at("RET-WALMART"), account="RET-COSTCO")


def _drop(w, n, account):
    gone = [e for e in w["events"] if e[2] == account][:n]
    return {**w, "events": [e for e in w["events"] if e not in gone]}


PLANTED = [
    ("types", _costco),
    ("types", lambda w: _event(w, at("RET-WALMART"), type="TPR")),
    ("types", lambda w: _event(w, at("RET-KROGER"), type="BOGO")),
    ("types", lambda w: {**w, "events": [e for e in w["events"] if e[2] != "RET-SPROUTS"]}),
    ("counts", lambda w: _drop(w, 40, "RET-KROGER")),
    ("counts", lambda w: {**w, "events": w["events"] + [e for e in w["events"] if e[2] == "RET-WHOLEFOODS"]}),
    ("lengths", lambda w: _event(w, lambda e: e["type"] == "feature", last=lambda e: e["last"] + WEEK)),
    ("lengths", lambda w: _event(w, lambda e: e["type"] == "TPR", first=lambda e: e["first"] + timedelta(days=1),
                                 last=lambda e: e["last"] + timedelta(days=1))),
    ("lengths", lambda w: {**w, "events": w["events"] + [("PROMO-X", *w["events"][0][1:])]}),
    ("promoted weeks", lambda w: _all(w, last=lambda e: e["first"] + WEEK * (1 if e["type"] == "feature" else 4)
                                      - timedelta(days=1))),
    ("cycles", lambda w: _event(w, at("RET-KROGER"), first=lambda e: e["first"] + WEEK)),
    ("cycles", lambda w: _event(w, at("RET-WHOLEFOODS"), first=lambda e: e["first"] + 2 * WEEK)),
    ("listings", lambda w: _event(w, at("RET-SPROUTS"), first=date(2023, 12, 31))),
    ("listings", lambda w: _event(w, at("RET-KROGER"), sku="CHP-NO-SIZE")),
    ("depths", lambda w: _all(w, depth=lambda e: random.Random(e["promo_id"]).uniform(0.05, 0.30))),   # the retired draw
    ("depths", lambda w: _all(w, depth=lambda e: 0.1901 if e["type"] == "TPR" and e["depth"] < 0.2 else e["depth"])),
    ("depths", lambda w: _event(w, lambda e: e["type"] == "feature", depth=0.15)),
    ("depths", lambda w: _event(w, at("RET-WALMART"), depth=0.45)),
    ("funding", lambda w: _all(w, funding=lambda e: "billback")),
    ("funding", lambda w: _event(w, at("RET-KROGER"), funding="MCB")),
    ("windows", lambda w: {**w, "windows": w["windows"][1:]}),
    ("windows", lambda w: {**w, "windows": w["windows"] + [("MCB-X", *w["windows"][0][1:])]}),
    ("windows", lambda w: _window(w, first=date(2023, 1, 15))),
    ("windows", lambda w: _window(w, next(i for i, x in enumerate(w["windows"]) if x[2] == "DIST-DPI"), first=date(2024, 3, 1))),
    ("windows", lambda w: {**w, "windows": [x for x in w["windows"] if x[2] != "DIST-KEHE"]}),
    ("windows", lambda w: _window(w, last=None)),
    ("windows", lambda w: _window(w, last=date(2023, 1, 14))),
    ("windows", lambda w: _window(w, last=date(2026, 12, 31))),
    ("rates", lambda w: _window(w, rate=0.21)),
    ("rates", lambda w: {**w, "windows": [(*x[:5], 0.10) for x in w["windows"]]}),
    ("costs", lambda w: _event(w, lambda e: True, cost=1200.0)),
]


@pytest.mark.parametrize("check,plant", PLANTED, ids=[f"{k}-{i}" for i, (k, _) in enumerate(PLANTED)])
def test_a_broken_calendar_fails_its_check(world, check, plant):
    assert pc.problems(plant(world), B)[check]


#: the generator itself broken, one mechanism at a time
BROKEN = [("counts", "EVENTS", {**cal.EVENTS, "Kroger": (9, 10)}),
          ("promoted weeks", "PROMOTED_WEEKS", {**cal.PROMOTED_WEEKS, "Regional": (21, 30)}),
          ("lengths", "WEEKS", {**cal.WEEKS, "feature": (2, 2)}),
          ("cycles", "AD_CYCLE", {"Kroger": 3}),
          ("depths", "DEPTHS", {**cal.DEPTHS, "TPR": (70, 10, 20), "feature": (20, 20, 30)}),
          ("funding", "FUNDING", {"billback": 50, "off_invoice": 50}),
          ("windows", "MCB_WINDOWS", 5)]


@pytest.mark.parametrize("check,name,value", BROKEN, ids=[n for _, n, _ in BROKEN])
def test_a_broken_generator_fails_its_check(monkeypatch, check, name, value):
    monkeypatch.setattr(cal, name, value)
    cal.ways.cache_clear()
    try:
        assert pc.problems(pc.offline(B), B)[check]
    finally:
        cal.ways.cache_clear()


def test_rows_that_cannot_fit_stop_the_seeder(monkeypatch):
    """Three events a place cannot fill twelve weeks when some are one-week features: stop, not search for ever."""
    monkeypatch.setattr(cal, "EVENTS", {**cal.EVENTS, "Kroger": (3, 3)})
    monkeypatch.setattr(cal, "TRIES", 50)
    with pytest.raises(RuntimeError, match="promoted weeks"):
        cal.account_year("RET-KROGER", 2024)


def test_a_list_counts_only_from_the_chains_first_doors(monkeypatch):
    """Sprouts' list is planned from 2023 and its doors open in 2024: an event in the week of 31 December 2023 has no shelf. Run
    seeds 1 to 8 each wrote one before the list was held to the doors (2026-12-22)."""
    before = cal.places("Sprouts", 2024, date(2023, 1, 1))
    after = cal.places("Sprouts", 2024, date(2024, 1, 1))
    assert min(p[0][1] for p in before) < date(2024, 1, 1) == min(p[0][1] for p in after)


# ---------------------------------------------------------------- events over the year's end (owner queue 20261224-0705)
ALWAYS = [("S", date(2020, 1, 1), date.max)]
ROLLBACKS, MIXED = ("rollback",) * 4, ("TPR",) * 5 + ("feature",) * 3


def inside_the_year(rng, banner, weeks, runs):
    """The rule before 2026-12-24: every layout of the events and the free weeks alike, and all of them inside the year."""
    slots = sorted(rng.sample(range(len(weeks) - sum(runs) + len(runs)), len(runs)))
    return [slot - k + sum(runs[:k]) for k, slot in enumerate(slots)]


def uneven(banner: str, kinds: tuple[str, ...], n: int = 2000) -> float:
    """How far apart a place's most and least promoted weeks of the year are, in standard errors of a week's count: `n` years, a size always listed."""
    weeks, rng, on = cal.year_weeks(2024), random.Random(7), Counter()
    for _ in range(n):
        for _sku, first, last, _k in cal.lay_out(rng, banner, weeks, ALWAYS, kinds, {}):
            on.update((weeks.index(first) + i) % len(weeks) for i in range(((last - first).days + 1) // 7))
    assert len(on) == len(weeks)
    p = sum(on.values()) / len(weeks) / n
    return (max(on.values()) - min(on.values())) / (n * p * (1 - p)) ** 0.5


@pytest.mark.parametrize("banner, kinds", [("Walmart", ROLLBACKS), ("Regional", MIXED)])
def test_every_week_of_the_year_is_as_likely_to_be_promoted(banner, kinds, monkeypatch):
    """52 even counts lie within about 4.5 standard errors of each other. The old rule kept events off the year's two ends."""
    assert uneven(banner, kinds) < 7
    monkeypatch.setattr(cal, "starts", inside_the_year)
    assert uneven(banner, kinds) > 14


def test_an_event_starts_after_its_sizes_last_one_of_the_year_before(monkeypatch):
    weeks, last = cal.year_weeks(2024), cal.year_weeks(2024)[0] + timedelta(days=5 * 7 - 1)
    first = lambda tails: min(cal.lay_out(random.Random(i), "Walmart", weeks, ALWAYS, ROLLBACKS, tails)[0][1] for i in range(200))  # noqa: E731
    assert first({"S": last}) > last
    assert first({}) < last and first({"ANOTHER": last}) < last          # so the tail is what holds them off


def _years(monkeypatch, seeds):
    """The events of some run seeds' calendars, without the shelf: enough for the length check."""
    import seed_config
    for s in seeds:
        monkeypatch.setattr(seed_config, "RUN_SEED", s)
        yield {"events": cal.promotions()}


def test_events_cross_the_years_end_and_count_in_the_year_they_open_in(monkeypatch):
    """Kroger's and Whole Foods' open with their cycle and month, and end inside the year."""
    crossing = []
    for w in _years(monkeypatch, range(3)):
        assert pc.length_problems(w) == []
        over = [e for e in pc.events(w) if e["last"].year > pc.year_of(e["first"])]
        crossing += over
        assert over and {e["account"] for e in over} <= {"RET-WALMART", "RET-SPROUTS", "RET-REGIONAL"}
        assert {pc.year_of(e["first"]) for e in pc.events(w)} == set(pc.YEARS)
    monkeypatch.setattr(cal, "starts", inside_the_year)
    assert crossing and not [e for w in _years(monkeypatch, range(3)) for e in pc.events(w) if e["last"].year > pc.year_of(e["first"])]


def test_a_year_that_forgets_the_last_ones_tail_runs_into_it(monkeypatch):
    kept = cal.lay_out
    monkeypatch.setattr(cal, "lay_out", lambda *a: kept(*a[:-1], {}))
    assert any("runs into" in x for w in _years(monkeypatch, range(3)) for x in pc.length_problems(w))


# ---------------------------------------------------------------- the draws
def test_lengths_are_even_among_every_set_the_row_allows():
    kinds, low, high = ("TPR", "TPR", "TPR", "feature"), 8, 9
    allowed = {x for x in product((2, 3, 4), (2, 3, 4), (2, 3, 4), (1,)) if low <= sum(x) <= high}
    assert cal.ways(kinds, low, high) == len(allowed)
    rng, n = random.Random(1), 400 * len(allowed)
    got = Counter(tuple(cal.lengths(rng, kinds, low, high)) for _ in range(n))
    assert set(got) == allowed and max(got.values()) < 1.3 * min(got.values())


def test_a_mix_is_dealt_to_within_one():
    for n in range(1, 60):
        got = Counter(cal.split({"TPR": 60, "feature": 30, "deep": 10}, n))
        assert sum(got.values()) == n
        assert all(abs(got[k] - n * v / 100) < 1 for k, v in {"TPR": 60, "feature": 30, "deep": 10}.items())


def test_one_accounts_year_moves_no_other():
    """Every draw is keyed by the account and the year, so a year's events are the same whatever else is written."""
    alone = cal.account_year("RET-KROGER", 2025)
    everyone = [(e[1], e[2], *e[3:5], e[5], e[6], e[8]) for e in cal.promotions()
                if e[2] == "RET-KROGER" and pc.year_of(e[3]) == 2025]
    assert sorted(alone) == sorted(everyone)


def test_the_retired_random_draw_is_gone():
    import seed_config
    import seed_shared
    assert "promotions" not in seed_config.SHARED_STREAMS and not hasattr(seed_shared, "seed_promotions")


# ---------------------------------------------------------------- slice 9: the events that went wrong
def test_the_marks_are_off_and_leave_the_calendar_alone(world, monkeypatch):
    assert not cal.MARKS_ON and cal.marks(world["events"], world["windows"], B) == {}
    monkeypatch.setattr(cal, "MARKS_ON", True)
    monkeypatch.setattr(seed_shared.truth_writer, "populate_truth", lambda *a: None)
    monkeypatch.setattr(pc, "spans", lambda *a: {})
    class Cur:
        connection = None
    kept = seed_shared.seed_promo_tables
    monkeypatch.setattr(seed_shared, "seed_promo_tables", lambda _cur, *a: kept(Cur, *a))
    again = pc.offline(B)
    assert (again["events"], again["windows"]) == (world["events"], world["windows"])


@pytest.fixture
def marked(world, monkeypatch):
    monkeypatch.setattr(cal, "MARKS_ON", True)
    monkeypatch.delenv("CINDERHAVEN_WORLD", raising=False)
    return cal.marks(world["events"], world["windows"], B)


def test_only_an_event_somebody_claims_for_is_marked_and_the_world_before_errors_has_none(world, marked, monkeypatch):
    claimed = {e["promo_id"] for e in pc.events(world) if e["funding"] == "billback"} | {w[0] for w in world["windows"]}
    assert marked and set(marked) <= claimed
    monkeypatch.setenv("CINDERHAVEN_WORLD", "pre_injection")
    assert cal.marks(world["events"], world["windows"], B) == {}


def test_an_events_mark_does_not_turn_on_its_number_or_on_the_others(world, marked):
    few = [("PROMO-9999", *e[1:]) for e in world["events"] if e[0] in marked][:1]
    assert list(cal.marks(few, [], B).values()) == [marked[next(e[0] for e in world["events"] if e[1:] == few[0][1:])]]


def test_marks_come_at_a4_18s_middle_rates():
    """On made-up events, and against the row's own text: 3-6% phantom, 2-4% funded twice."""
    text = " ".join(next(r["value"] for r in yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
                         if r["anchor_id"] == "A4.18").split())
    n = 40_000
    got = Counter(cal.mark(f"S{i}", "RET-KROGER", date(2024, 1, 7), B) for i in range(n))
    for what, name in (("phantom promotions", cal.PHANTOM), ("double-funding", cal.DOUBLE_FUNDED)):
        low, high = map(int, re.search(what + r" (\d+)-(\d+)%", text).groups())
        p = (low + high) / 200
        assert abs(got[name] / n - p) < pc.SIGMAS * (p * (1 - p) / n) ** 0.5


def _costed(w):
    """The calendar as the claims leave it: each event at a cost of its own."""
    due = {e["promo_id"]: 10.004 + i for i, e in enumerate(pc.events(w))}
    return {**_all(w, cost=lambda e: round(due[e["promo_id"]], 2)), "costs": due}


def test_with_the_claims_on_every_event_carries_its_own_cost_and_with_them_off_none_does(world):
    on = _costed(world)
    assert pc.cost_problems(world) == [] == pc.cost_problems(on)
    assert pc.cost_problems({**on, "costs": None}) and pc.cost_problems({**world, "costs": on["costs"]})
    assert len(pc.cost_problems(_event(on, lambda e: True, cost=None))) == 1
    assert len(pc.cost_problems(_event(on, lambda e: True, cost=lambda e: e["cost"] + 0.01))) == 1


def test_a_built_worlds_costs_are_event_costs_on_what_each_account_paid(monkeypatch):
    """$200 invoiced on 100 units sold at $2.00 wholesale: a dollar paid for each dollar sold. 40 of them on deal, billed back."""
    class Cur:
        def execute(self, sql, *_):
            self.rows = ([("RET-KROGER", date(2024, 3, 1), 150), ("RET-KROGER", date(2024, 5, 1), 50)] if "date_trunc" in sql else
                         [("P1", date(2024, 3, 9), 40)] if "on_deal" in sql else
                         [("P1", "RET-KROGER", "S", date(2024, 3, 3), date(2024, 3, 9), tc.BILLBACK)])

        def fetchall(self):
            return self.rows
    assert pc.costs(Cur(), B) is None
    monkeypatch.setattr(tc, "CLAIMS_ON", True)
    monkeypatch.setattr(seed_orders, "load_sales", lambda _cur: {"RET-KROGER": SimpleNamespace(units={"S": {date(2024, 3, 9): 100.0}})})
    monkeypatch.setattr(tc, "wholesale_price", lambda *_: 2.0)
    monkeypatch.setattr(tc.bought, "__defaults__", (lambda *_: 2.0,))
    want = sum(tc.event_cost(tc.Event("P1", "RET-KROGER", "S", None, None, tc.BILLBACK, 80.0), B).values())
    assert pc.costs(Cur(), B) == pytest.approx({"P1": want})
