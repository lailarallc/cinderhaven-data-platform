"""A7.14's void rate where sizes leave their shelves: held in every year's population, offline and seed by seed."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_void_patterns as v  # noqa: E402

STORES = {f"S{i:04d}": ("RET-REGIONAL", "Northeast", ("NY", "NJ", "PA", "CT")[i % 4]) for i in range(400)}
STAYS, LEAVES = [f"A{i}" for i in range(12)], [f"Z{i}" for i in range(8)]


@pytest.fixture(autouse=True)
def no_curated_sizes(monkeypatch):
    monkeypatch.setattr(v, "VOID_CURATED_SKUS", {})


def shelves():
    """12 sizes that stay and 8 that leave at 2024's midpoint, all listed on the window's first day."""
    return [(k, s, date(2023, 1, 1), date(2024, 7, 1) if k in LEAVES else None) for k in STAYS + LEAVES for s in STORES]


def test_the_rate_holds_before_and_after_the_sizes_leave():
    pairs = shelves()
    never = v.never_stocked(pairs, STORES)
    for population in (pairs, [p for p in pairs if p[3] is None]):
        assert sum(p[:2] in never for p in population) == round(v.A714_VOID_RATE * len(population))


def test_the_went_dark_target_counts_only_voids_still_listed():
    pairs = shelves()
    never = v.never_stocked(pairs, STORES)
    assert v.still_listed(never, pairs) == round(v.A714_VOID_RATE * len(STAYS) * len(STORES)) < len(never)


def test_the_cohorts_are_the_year_listed_and_the_year_gone():
    assert v.cohort(date(2023, 5, 1), date(2024, 7, 1)) == (2023, 2024)
    assert v.cohort(date(2023, 5, 1), None) > v.cohort(date(2023, 5, 1), date(2025, 12, 31))
