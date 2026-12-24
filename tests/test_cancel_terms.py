"""tests/cancel_terms.py: each A5.07 reading can pass, and each can fail."""
from __future__ import annotations

import pytest

import cancel_terms as ct
import realism_bundle
import seed_runs

B = realism_bundle.load()


class Rows:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql):
        pass

    def fetchall(self):
        return self.rows


def world(skip=(), late=8):
    """One cancel on every floor but `skip`, and `late` of the small accounts' order cancels late."""
    rows = [("RET-W" if a == "Walmart" else a, ct.KINDS[k], "demand_change", y or 1, 1) for a, k, y in ct.floors(B) if (a, k, y) not in skip]
    return rows + [("small", "cancel_order", "late_cancel", 1, late)] * bool(late)


def read(rows):
    return ct.measure(Rows(rows), B, {"RET-W": "Walmart"})


def test_every_floor_met_counts_none_and_each_floor_left_empty_counts_one():
    assert read(world()) == {ct.FLOORS: 0.0, ct.LATE: 8.0}
    for floor in ct.floors(B):
        assert read(world(skip=[floor], late=0))[ct.FLOORS] == 1.0, floor


def test_a_floor_is_by_year_only_where_the_row_expects_three():
    kinds = {(a, k): {y for x, j, y in ct.floors(B) if (x, j) == (a, k)} for a, k, _y in ct.floors(B)}
    assert kinds["Walmart", "order_retailer"] == set(ct.YEARS) and kinds["Kroger", "order_retailer"] == {None}


def test_no_cancels_or_an_unknown_account_is_an_error():
    with pytest.raises(RuntimeError, match="nothing to read"):
        read([])
    with pytest.raises(RuntimeError, match="does not name"):
        read([("RET-X", "cancel_order", "demand_change", 1, 1)])


def test_the_mean_passes_at_the_odds_and_fails_with_no_rare_cancels_or_twice_the_late_ones():
    n = seed_runs.RULED_SEED_COUNT
    lo, hi = ct.floor_band(B, n)
    assert lo < sum(ct.floors(B).values()) < hi
    window = [f for f in ct.floors(B) if f[2] is None]
    assert not lo <= read(world(skip=window))[ct.FLOORS] <= hi, "every window floor empty in every seed"
    assert not lo <= 0 <= hi, "no floor ever missed is a fixed count, not a draw"
    mean = ct.late_mean(B)
    lo, hi = seed_runs.poisson_band(mean, n)
    assert lo < mean < hi and not lo <= 2 * mean <= hi and not lo <= mean / 2 <= hi
