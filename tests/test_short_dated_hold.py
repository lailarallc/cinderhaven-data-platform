"""docs/sizing/short_dated_hold.py: what it adds to the ledger, and that it stops where the signed line does not come back. No ledger is run."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))


def test_each_reading_is_added_after_section_1a_and_alone():
    import short_dated_hold as m
    before = tuple(c for _, c in m.BEFORE)
    assert "short-dated" in m.EARLIER[-1][0] and not [name for name, _ in m.BEFORE if "short-dated" in name], "the row would be counted twice, or lost"
    got = m.jobs()
    assert got[0][1] == before and [j[1] for j in got[1:3]] == [(*before, over) for _, over in m.OVER]
    assert [j[1] for j in got[3:]] == [(over,) for _, over in m.OVER] and all(not dated for *_, dated in got)


def test_the_disasters_are_in_every_late_row_and_the_date_that_moves_is_named():
    import short_dated_hold as m
    dated, before = {"a day": 1.0}, tuple(c for _, c in m.BEFORE)
    assert [(j[1], j[2]) for j in m.late(dated)] == [(before, dated), *(((*before, over), dated) for _, over in m.OVER)]
    rows = [("signed", "2024-11-28")] + [(j[0], "2024-11-28") for j in (*m.jobs(), *m.late(dated))]
    assert m.verdict(rows) == "the first hold does not move in any run"
    for at, what in ((2, "after section 1a's costs"), (4, "alone"), (7, "after the disasters")):
        moved = [*rows[:at], (rows[at][0], "2024-11-27"), *rows[at + 1:]]
        assert m.verdict(moved) == f"the first hold moves with {m.OVER[0][0]}, {what}: it is the owner's"
