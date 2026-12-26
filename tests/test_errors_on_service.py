"""tests/errors_on_service.py's words, on made-up series (ruling 20261226-1730). No database."""
from __future__ import annotations

import datetime as dt

import pytest

import errors_on_service as service

DAY = dt.date(2025, 1, 1)
SERIES = {("A", "fill"): [(DAY, DAY, 97.0)], ("B", "in-full"): [(DAY, DAY, 96.0)], ("B", "on-time"): [(DAY, DAY, 95.0)],
          ("C", "sell-through"): [(DAY, DAY, 90.0)], ("S", "days past terms"): [(DAY, DAY, 3)]}


def test_each_kind_of_line_gets_its_own_word():
    same = service.words(SERIES, dict(SERIES))
    assert same == ["fill or in full: same", "on time: same", "sell-through: same", "supplier days: same by construction: paid dates are the ledger's"]
    for n, key in enumerate(SERIES):
        kind = max(0, n - 1)
        for other in ({**SERIES, key: [(DAY, DAY, 1.0)]}, {k: v for k, v in SERIES.items() if k != key}):       # another value, or a line gone
            got = service.words(SERIES, other)
            assert got[kind].endswith(": not the same") and [w for i, w in enumerate(got) if i != kind] == [w for i, w in enumerate(same) if i != kind]


def test_a_kind_with_no_line_or_a_line_of_no_kind_stops():
    with pytest.raises(RuntimeError, match="on time: no line"):
        service.words(*[{k: v for k, v in SERIES.items() if k[1] != "on-time"}] * 2)
    with pytest.raises(RuntimeError, match="no kind of line"):
        service.words({**SERIES, ("A", "shrink"): []}, SERIES)


def test_the_kinds_are_the_lines_the_check_reads():
    import realism_bundle
    import survivability_check as sc
    read = {x.metric for x in sc.lines(realism_bundle.load()) if x.drop is not None and sc.DURATIONS[x.duration] is not None}
    assert read == {m for names in service.KINDS.values() for m in names}


def test_it_refuses_a_disaster_and_a_world_without_what_it_compares():
    service.refuse({"disaster 1": False, "disaster 2": False})
    with pytest.raises(SystemExit, match="disaster 2: on"):
        service.refuse({"disaster 1": False, "disaster 2": True})
    service.check_there("pre_injection", {"the hold": 4, "the errors": 0})
    service.check_there("pre_corruption", {"the hold": 4, "the errors": 9})
    for world, hold, errors in (("pre_injection", 0, 0), ("pre_injection", 4, 9), ("pre_corruption", 4, 0), ("pre_corruption", 0, 9)):
        with pytest.raises(RuntimeError, match=world):
            service.check_there(world, {"the hold": hold, "the errors": errors})
