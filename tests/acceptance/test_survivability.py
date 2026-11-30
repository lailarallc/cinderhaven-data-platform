"""The survivability suite (plan U7): `tests/survivability_check.py`'s pytest wrapper. PYTEST_DONT_REWRITE

The planted cases run on in-memory series and chains, so they hold in the fast
tier. The lines are synthetic: these tests prove the check's logic, not the
registry's levels, which the world run reads from the vendored bundle.
"""
from __future__ import annotations

from datetime import date

import pytest

import survivability_check as sc

QUARTERS = [(date(2025, m, 1), date(2025, m + 2, 28)) for m in (1, 4, 7, 10)]
LINE = sc.Line("Acct", "in-full", "pct", 98, 90, 85, "two consecutive quarters", "reduced orders, then delist")
DAYS = sc.Line("supplier", "days past terms", "days", 0, 15, 45, "days past terms", "credit hold")


def series(values):
    return [(s, e, v) for (s, e), v in zip(QUARTERS, values)]


def test_one_quarter_below_the_drop_is_not_a_two_quarter_breach():
    assert sc.breaches(LINE, series([88, 84, 88, 88])) == []


def test_two_consecutive_quarters_below_the_drop_are_one_breach():
    got = sc.breaches(LINE, series([88, 84, 83, 88]))
    assert [(b.start, b.end) for b in got] == [(QUARTERS[1][0], QUARTERS[2][1])]


def test_a_planted_breach_with_no_consequence_fails():
    ok, binding, problems = sc.evaluate([LINE], {("Acct", "in-full"): series([88, 84, 83, 88])}, [])
    assert not ok and binding == "Acct in-full" and "no consequence follows" in problems[0]


def test_a_breach_answered_after_the_window_passes():
    """A10.12: the account has entered the consequence state; the stage itself may fall after 2025-12-31."""
    chain = [("Acct", "in-full", QUARTERS[2][0], QUARTERS[3][1], date(2026, 2, 1))]
    ok, _, problems = sc.evaluate([LINE], {("Acct", "in-full"): series([88, 88, 84, 83])}, chain)
    assert ok, problems


def test_a_consequence_for_another_breach_does_not_answer_this_one():
    chain = [("Acct", "on-time", QUARTERS[1][0], QUARTERS[2][1], date(2025, 11, 1))]
    ok, _, _ = sc.evaluate([LINE], {("Acct", "in-full"): series([88, 84, 83, 88])}, chain)
    assert not ok


def test_a_day_count_breaches_upward():
    day = [(date(2025, 1, d), date(2025, 1, d), v) for d, v in ((1, 10), (2, 46))]
    assert [b.start for b in sc.breaches(DAYS, day)] == [date(2025, 1, 2)]


def test_a_line_with_a_drop_and_no_series_fails_unmeasured():
    ok, binding, problems = sc.evaluate([LINE], {}, [])
    assert not ok and "not yet measured" in problems[0]


def test_a_line_with_no_drop_in_window_needs_no_series():
    regional = sc.Line("Regional", "fill", "pct", (90, 95), 85, None, "none in window", "fees only")
    assert sc.evaluate([regional], {}, []) == (True, None, [])


def test_an_unread_duration_wording_fails_loudly():
    odd = sc.Line("Acct", "in-full", "pct", 98, 90, 85, "three fortnights", "x")
    with pytest.raises(ValueError, match="three fortnights"):
        sc.breaches(odd, series([80, 80, 80, 80]))
