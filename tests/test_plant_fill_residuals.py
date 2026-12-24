"""docs/sizing/plant_fill.py's `residuals`: each size-week left red lands under the test it fails and the cause it shows."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "tests" / "acceptance")]
import plant_fill as pf  # noqa: E402

W = date(2024, 3, 2)
LEAST, MODES, LAST = {"in": 2000, "co": 5000}, {"a": "in", "b": "co"}, date(2025, 12, 27)


def test_a_short_with_stock_from_a_floor_run_is_the_minimum_runs_and_fails_the_shelf_test():
    got = pf.residuals([("a", W)], [], [("a", W - timedelta(days=21), 2000)], LAST, {}, MODES, LEAST, [])
    assert got == {pf.SHELF_TEST: {pf.FLOOR: {"a": {"2024": 1}}}, pf.RUN_TEST: {}}


def test_a_short_with_stock_from_a_larger_run_is_unexplained():
    got = pf.residuals([("b", W)], [], [("b", W - timedelta(days=21), 7000)], LAST, {}, MODES, LEAST, [])
    assert got[pf.SHELF_TEST] == {pf.OTHER: {"b": {"2024": 1}}}


def test_an_empty_week_before_a_stockout_week_with_the_run_at_its_end_is_that_outages():
    shorted, empty = [("a", W + timedelta(days=7))], [("a", W), ("a", W + timedelta(days=7))]
    got = pf.residuals(shorted, empty, [("a", W + timedelta(days=7), 2000)], LAST, {}, MODES, LEAST, [("a", W)])
    assert got == {pf.SHELF_TEST: {}, pf.RUN_TEST: {}}


def test_an_empty_week_before_a_stockout_week_with_no_run_at_its_end_is_early_and_fails_the_run_test():
    shorted, empty = [("a", W + timedelta(days=7))], [("a", W), ("a", W + timedelta(days=7))]
    got = pf.residuals(shorted, empty, [], LAST, {}, MODES, LEAST, [("a", W)])
    assert got == {pf.SHELF_TEST: {}, pf.RUN_TEST: {pf.EARLY: {"a": {"2024": 1}}, pf.OTHER: {"a": {"2024": 1}}}}


def test_an_empty_week_with_no_run_and_no_stockout_after_it_is_unexplained():
    got = pf.residuals([], [("a", W)], [], LAST, {}, MODES, LEAST, [])
    assert got[pf.RUN_TEST] == {pf.OTHER: {"a": {"2024": 1}}}


def test_an_empty_week_a_load_emptied_is_no_defect_and_another_sizes_is():
    assert pf.residuals([], [("a", W)], [], LAST, {}, MODES, LEAST, [], {("a", W)}) == {pf.SHELF_TEST: {}, pf.RUN_TEST: {}}
    got = pf.residuals([], [("a", W)], [], LAST, {}, MODES, LEAST, [], {("b", W), ("a", W - timedelta(days=7))})
    assert got[pf.RUN_TEST] == {pf.OTHER: {"a": {"2024": 1}}}


def test_a_run_completing_in_the_short_week_is_not_the_one_on_its_shelf():
    """A run completes at a week's end and is received the week after: the shelf in the week holds the run before it."""
    runs = [("a", W - timedelta(days=21), 2000), ("a", W, 9000)]
    got = pf.residuals([("a", W)], [], runs, LAST, {}, MODES, LEAST, [])
    assert got[pf.SHELF_TEST] == {pf.FLOOR: {"a": {"2024": 1}}}
