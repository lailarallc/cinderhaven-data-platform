"""docs/sizing/error_ceiling.py's search and its two starting lines, on made-up readings. The ledger itself runs only in the sizing."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "docs" / "sizing"))
import error_ceiling as e  # noqa: E402


def _crosses_at(hundredths: int):
    return lambda p: (45 if p >= hundredths else 30, "materials", False)


@pytest.mark.parametrize("first_past", [101, 140, 187, 300])
def test_it_finds_the_last_hundredth_that_passes(first_past):
    found, _ = e.search(_crosses_at(first_past), 45)
    assert found.startswith(f"{(first_past - 1) / 100:.2f};") and "materials, 45 days" in found


@pytest.mark.parametrize("first_past, said", [(100, "already past at 1.00"), (301, "none up to 3.00")])
def test_an_answer_outside_the_range_is_said_and_not_searched_for(first_past, said):
    found, seen = e.search(_crosses_at(first_past), 45)
    assert found.startswith(said) and [p for p, _ in seen] == list(e.POINTS)


def test_days_that_fall_as_errors_grow_stop_it():
    assert e.search(lambda p: (50 if p == 180 else 30, "materials", False), 45)[0].startswith("STOP")


def test_growth_of_one_is_errors_growing_with_sales():
    lines = (("a", (100, 7, 7)), ("b", (300, 7, 7)))
    assert e.grown(lines, (10, 20, 30), 1.0) == pytest.approx([400e-6, 800e-6, 1200e-6])
    assert e.grown(lines, (10, 20, 30), 2.0) == pytest.approx([400e-6, 1600e-6, 4800e-6])


@pytest.mark.parametrize("hold, note, ebitda, right", [
    ("2024-11-15", "6.099 on 2024-12-01", "-0.6123 / -1.0274 / -1.2355", True), ("2024-11-28", "6.099 on 2024-12-01", "-0.6123 / -1.0274 / -1.2355", False),
    ("2024-11-15", "6.102 on 2024-12-01", "-0.6123 / -1.0274 / -1.2355", False), ("2024-11-15", "6.099 on 2024-12-01", "-0.6123 / -1.0274 / -1.2299", False)])
def test_only_the_hold_tables_line_6_lets_the_search_start(hold, note, ebitda, right):
    assert e.is_line_6(("x", hold, note, ebitda)) is right
