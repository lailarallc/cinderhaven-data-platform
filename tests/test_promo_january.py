"""docs/sizing/promo_january.py counts layouts instead of drawing them. Here each layout of a small year goes through the seeder's own `starts` and
`lay_out`, one by one, and the counted chances must be the same. No seed, no database."""
from __future__ import annotations

import itertools
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "generation"), str(ROOT / "tests")]
import promo_january as pj  # noqa: E402
import seed_promo_calendar as cal  # noqa: E402

WEEKS = 10                                                     # contract: not a registry value -- a year short enough to list every layout of
OPEN = ((date.min, date.max),)


class Told:
    """A random source that is told its answers: lengths by `choices`, slots by `sample`, the turn by `randrange`."""
    def __init__(self, lengths, slots, turn):
        self.lengths, self.slots, self.turn = iter(lengths), slots, turn

    def choices(self, options, weights):
        return [next(self.lengths)]

    def sample(self, _pool, _n):
        return list(self.slots)

    def randrange(self, _n):
        return self.turn


class Refused(Exception):
    pass


def listed(spells, tail: int, weeks) -> tuple[list[float], list[float]]:
    """(cover, tails) of the small year by the seeder's own code, every layout of every hand once."""
    held = [(f"S{i}", since, until) for i, (since, until) in enumerate(spells)]
    tails = {held[0][0]: weeks[0] + timedelta(weeks=tail, days=-1)} if tail else {}
    cover, after = [0.0] * len(weeks), [0.0] * 4
    for n in (1, 2):
        good, ways = [], 0
        for lengths in itertools.product((2, 3), repeat=n):
            pool = range(len(weeks) - sum(lengths) + n)
            layouts = [(s, t) for s in itertools.combinations(pool, n) for t in range(len(weeks))]
            for slots, turn in layouts:
                try:
                    out = cal.lay_out(Told(lengths, slots, turn), "Walmart", weeks, held, ("rollback",) * n, tails)
                except (RuntimeError, StopIteration):          # refused: the seeder asks for another
                    continue
                good.append((1 / len(layouts), out))
        total = sum(p for p, _ in good)
        for p, out in good:
            for _s, first, last, _k in out:
                for i, w in enumerate(weeks):
                    cover[i] += p / total / 2 * (first <= w <= last)
            after[max(0, max((last - weeks[-1]).days // 7 for _s, _f, last, _k in out))] += p / total / 2
    return cover, after


@pytest.mark.parametrize("tail", [0, 1, 2])
@pytest.mark.parametrize("cut", [None, 4])
def test_counted_chances_are_the_seeders_own(monkeypatch, tail, cut):
    weeks = cal.year_weeks(2024)[:WEEKS]
    monkeypatch.setattr(cal, "year_weeks", lambda y: weeks)
    monkeypatch.setattr(cal, "EVENTS", {**cal.EVENTS, "Walmart": (1, 2)})
    monkeypatch.setattr(cal, "WEEKS", {**cal.WEEKS, "rollback": (2, 3)})
    pj.hands.cache_clear()
    spells = OPEN if cut is None else ((date.min, weeks[cut] - timedelta(days=1)), (weeks[cut], date.max))
    try:
        got = pj.Year("Walmart", 2024, 1, spells, (tail,))
    finally:
        pj.hands.cache_clear()
    cover, after = listed(spells, tail, weeks)
    assert list(got.cover[tail]) == pytest.approx(cover)
    assert list(got.after[tail])[:len(after)] == pytest.approx(after)


def test_every_layout_is_counted_once():
    for banner, places in (("Walmart", 7), ("Sprouts", 12), ("Kroger", 11), ("WF", 14)):
        assert pj.Year(banner, 2024, places, OPEN).accepted[0] == pytest.approx(1)


def test_a_year_on_its_own_circle_misses_its_first_weeks():
    alone = pj.place_share("Walmart", ((date(2023, 1, 1), None),), (6, 7, 8))
    assert alone[2023][0] < alone[2025][0] < alone[2025][20]


def test_every_place_of_a_chain_has_a_history():
    for banner in pj.BANNERS:
        assert sum(pj.lists(banner).values()) == pytest.approx(max(pj.c.ASSORTMENT_COUNTS[banner]))


def kroger(spells, weeks) -> list[float]:
    """The cover of one Kroger place's small year by the seeder's own code: every count, every deal, every set of lengths and every pick of cycles once."""
    held, cover = [(f"S{i}", since, until) for i, (since, until) in enumerate(spells)], [0.0] * len(weeks)
    low, high = cal.EVENTS["Kroger"]
    for n in range(low, high + 1):
        tiers = cal.split({k: v[0] for k, v in cal.DEPTHS.items()}, n)
        deals = [tuple(cal.event_type("Kroger", t) for t in d) for d in itertools.permutations(tiers)]
        deals = [d for d in deals if cal.ways(d, *cal.PROMOTED_WEEKS["Kroger"])]
        for kinds in deals:                                    # the hand is dealt before the first layout is tried, and stays
            good, ways = [], 0
            for lengths in itertools.product(*(range(a, b + 1) for a, b in (cal.WEEKS[k] for k in kinds))):
                if not cal.PROMOTED_WEEKS["Kroger"][0] <= sum(lengths) <= cal.PROMOTED_WEEKS["Kroger"][1]:
                    continue
                for slots in itertools.combinations(range(0, len(weeks), cal.AD_CYCLE["Kroger"]), n):
                    try:
                        good.append(cal.lay_out(Told(lengths, slots, 0), "Kroger", weeks, held, kinds, {}))
                    except (RuntimeError, StopIteration):      # refused: the seeder asks for another
                        continue
            for out in good:
                for _s, first, last, _k in out:
                    for i, w in enumerate(weeks):
                        cover[i] += (first <= w <= last) / len(good) / len(deals) / (high + 1 - low)
    return cover


@pytest.mark.parametrize("since", [date.min, date(2024, 1, 1)])
def test_kroger_is_counted_as_the_seeder_lays_it_out(monkeypatch, since):
    """Ruling 20261224-1200, item 6. The year's first scan week opens on Sunday 31 December 2023: a size listed on 1 January misses that cycle whole.
    A size that leaves inside the year is the docstring's third stand-in, and is not held here."""
    weeks = cal.year_weeks(2024)[:20]
    monkeypatch.setattr(cal, "year_weeks", lambda y: weeks)
    monkeypatch.setattr(cal, "EVENTS", {**cal.EVENTS, "Kroger": (1, 3)})
    monkeypatch.setattr(cal, "PROMOTED_WEEKS", {**cal.PROMOTED_WEEKS, "Kroger": (2, 8)})
    pj.hands.cache_clear()
    try:
        got = list(pj.Year("Kroger", 2024, 1, ((since, date.max),)).cover[0])
    finally:
        pj.hands.cache_clear()
    assert got == pytest.approx(kroger(((since, date.max),), weeks))
    assert weeks[0] < date(2024, 1, 1) and (got[0] == 0) == (since > date.min) and (got[4] > 0)
