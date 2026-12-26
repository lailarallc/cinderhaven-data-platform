"""tests/online_waits.py: two words, and nothing that could be a count (ruling 20261227-0500, condition 2)."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import online_waits as ow  # noqa: E402

FIRST, LAST = date(2024, 11, 30), date(2025, 2, 1)        # made up: the hold's first and last week, by their Saturdays
SLIP = {"held": None}


def said(sku, sold, left):
    """The words on one order placed on `sold` that left in the week opening on `left`."""
    got = ow.words([(sku, sold, left)], SLIP, FIRST, LAST)
    assert set(got.values()) <= {"yes", "no"}
    return got[ow.INSIDE], got[ow.OVER]


def test_a_wait_counts_from_inside_the_hold_when_the_order_is_still_waiting_at_one_of_its_week_ends():
    assert said("held", date(2024, 12, 10), date(2024, 12, 15))[0] == "yes"
    assert said("held", date(2024, 11, 20), date(2024, 12, 1))[0] == "yes"            # placed before, still waiting at the first week's end
    assert said("held", date(2024, 11, 20), date(2024, 11, 24))[0] == "no"            # gone within the hold's first week
    assert said("held", date(2025, 2, 3), date(2025, 2, 9))[0] == "no"
    assert said("not held", date(2024, 12, 10), date(2024, 12, 15))[0] == "no"


def test_a_wait_of_three_weeks_is_not_over_three_and_four_is():
    sold = date(2023, 5, 3)
    opens = date(2023, 5, 7)                                                          # the first day of the week after
    assert said("any", sold, opens + timedelta(weeks=2))[1] == "no" and said("any", sold, opens + timedelta(weeks=3))[1] == "yes"


def test_a_world_where_nothing_waits_says_no_twice():
    assert set(ow.words([], SLIP, FIRST, LAST).values()) == {"no"}
