"""A7.32's derivation (tests/door_math.py), fast tier: the partial-quarter chain's invariants (owner, 2026-12-11)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
sys.path.insert(0, str(ROOT / "tests"))

import door_math  # noqa: E402
import realism_bundle  # noqa: E402


def test_each_quarters_dark_days_are_a_distribution_over_its_own_days():
    for t, weeks, dist in door_math._a732_dark_days():
        assert len(dist) == 7 * weeks + 1 and min(dist) >= 0 and abs(sum(dist) - 1) < 1e-9, (t, weeks)


def test_the_measures_quarters_are_the_window_years_weeks():
    weeks = [w for _t, w, _d in door_math._a732_dark_days()]
    assert weeks[:4] == [12, 13, 14, 13] and set(weeks[4:]) == {13}    # 2023 is short at its start, long in Q3


def test_dark_days_never_exceed_the_episodes_days_and_overlap_only_lowers_them():
    """Expected dark days in a quarter are at most the episodes' days if none overlapped: rate x mean days x days."""
    F = lambda name: realism_bundle.load().constant("group10_floors", name)  # noqa: E731
    eps = F("void_episodes")()
    for t, weeks, dist in door_math._a732_dark_days():
        expected = sum(d * p for d, p in enumerate(dist))
        bound = eps[t]["per_door_sku"] / 364 * eps[t]["mean_days"] * 7 * weeks
        assert 0 < expected <= bound, (t, expected, bound)


def test_the_partial_quarter_term_raises_each_years_stocked_share_above_the_13_week_chance():
    for (_v, stocked, _c), chance in zip(door_math.a732_derivation(), door_math.a732_chance()):
        assert stocked > chance
