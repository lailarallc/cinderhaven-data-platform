"""docs/sizing/short_dated_hold.py: what it adds to the ledger, and that it stops where the signed line does not come back. No ledger is run."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))


def test_each_reading_is_added_after_section_1a_and_alone():
    import short_dated_hold as m
    before = tuple(c for _, c in m.EARLIER)
    got = m.jobs()
    assert got[0][1] == before and [j[1] for j in got[1:3]] == [(*before, over) for _, over in m.OVER]
    assert [j[1] for j in got[3:]] == [(over,) for _, over in m.OVER] and all(not dated for *_, dated in got)
