"""A4.01's level check (tests/rate_queries.a401_gaps) can pass and can fail: planted years, no database."""
from __future__ import annotations

import pytest

import rate_queries as rq
import realism_bundle

B = realism_bundle.load()
ROW = B.constant("group10_floors", "OPDED")
TYPES = frozenset(B.constant("group10_floors", "A405_SHARE"))
FIRST = 2023  # contract: not a registry value -- the planted world's first year
KIND = sorted(TYPES)[0]


def world(rates):
    gross = {FIRST + t: 1_000_000.0 for t in range(len(rates))}
    return {y: [(KIND, g * r)] for (y, g), r in zip(gross.items(), rates)}, gross


def test_a_world_on_a4_01_passes():
    assert rq.a401_gaps(*world(ROW), ROW, TYPES, FIRST) == []


def test_a_world_just_inside_the_room_passes_and_just_outside_fails():
    assert rq.a401_gaps(*world([r - rq.ROOM * 0.99 for r in ROW]), ROW, TYPES, FIRST) == []
    assert len(rq.a401_gaps(*world([r + rq.ROOM * 1.01 for r in ROW]), ROW, TYPES, FIRST)) == len(ROW)


@pytest.mark.parametrize("year", range(3))
def test_each_year_is_judged_on_its_own(year):
    rates = list(ROW)
    rates[year] = ROW[year] / 2
    assert [g.split(":")[0] for g in rq.a401_gaps(*world(rates), ROW, TYPES, FIRST)] == [f"y{year + 1}"]


def test_a_year_with_no_gross_fails():
    rows, gross = world(ROW)
    del gross[FIRST + 1]
    assert rq.a401_gaps(rows, gross, ROW, TYPES, FIRST) == ["y2: no gross"]


def test_a_type_outside_a4_05_is_not_counted():
    rows, gross = world(ROW)
    rows = {y: r + [("slotting", gross[y])] for y, r in rows.items()}
    assert rq.a401_gaps(rows, gross, ROW, TYPES, FIRST) == []
