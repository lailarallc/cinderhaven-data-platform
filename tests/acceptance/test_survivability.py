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


# ---------------------------------------------------------------- A10.10's rule, planted
def test_a_flagged_row_with_no_lines_and_no_mean_blocks():
    bad = sc.fallback_problems({"A1", "A2", "A3"}, lined={"A1"}, at_mean={"A2"})
    assert [b.split(":")[0] for b in bad] == ["A3"] and "blocked" in bad[0]


def test_a_classed_row_that_lost_its_flag_fails():
    bad = sc.fallback_problems({"A1"}, lined={"A1", "A9"}, at_mean=set())
    assert bad == ["A9: classed for the check but not flagged survivability_metric"]


# ---------------------------------------------------------------- the vendored bundle
@pytest.fixture(scope="module")
def bundle():
    import realism_bundle
    return realism_bundle.load()


def test_every_vendored_line_reads_and_its_duration_has_a_reading(bundle):
    got = sc.lines(bundle)
    assert got, "group 10 printed no A10.02 lines"
    assert [ln.duration for ln in got if ln.duration not in sc.DURATIONS] == []


def test_the_flagged_set_is_classed_and_only_a4_12_blocks():
    """7(a): A4.12 registers no mean for open-dispute age, so it blocks until the registry gives it one."""
    assert [p.split(":")[0] for p in sc.fallback_problems(sc.flagged())] == ["A4.12"]


# ---------------------------------------------------------------- the world (U11's pre-corruption split)
@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_the_pre_corruption_world_survives(db, bundle):
    """Red by design until the world's series exist: the scored in-full and on-time series need U10's PO
    lifecycle tables, and the consequence chains U11's truth.consequence_chains. Until they land every line with
    a drop fails "not yet measured" and A4.12 blocks; nothing here skips."""
    measured, chains = {}, []
    ok, binding, problems = sc.run(bundle, measured, chains)
    assert ok, f"binding {binding}: " + "; ".join(problems)
