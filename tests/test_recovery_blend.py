"""The gate on A4.07's blended recovery, and the planted worlds it must fail (tests/recovery_blend.py)."""
from __future__ import annotations

import pytest

import recovery_blend as rb
import seed_runs
from seed_runs import Gate, Outcome

SPREAD = [-0.016, -0.008, 0.0, 0.008, 0.016] * 6  # about the 30 seeds' own 1.6 points
K = 17


def verdict(shift: float) -> bool:
    c = rb.registered()
    gate = Gate(rb.GATE, "mean", lambda s: Outcome(True), centre=c, apart=True)
    return seed_runs.judge(gate, [{"seed": i, "passed": True, "statistic": c + shift + d} for i, d in enumerate(SPREAD)], k=K)["passed"]


def test_a_world_on_the_rows_blend_passes():
    assert verdict(0.0)


@pytest.mark.parametrize("shift", [-0.032, 0.032], ids=["recovers 3.2 points less", "recovers 3.2 points more"])
def test_a_world_off_the_rows_blend_fails(shift):
    assert not verdict(shift)


@pytest.mark.parametrize("text", ["~34% recovery", "~34% DOLLAR recovery on disputed $, BLENDED ACROSS BUCKETS; "
                                  "~31% DOLLAR recovery on disputed $, BLENDED ACROSS BUCKETS"], ids=["none", "two"])
def test_a_row_without_exactly_one_blend_is_refused(text):
    with pytest.raises(ValueError, match="expected one"):
        rb.centre(text)


def test_the_run_judges_the_blend_against_the_vendored_row():
    gate = next(g for g in seed_runs._platform_gates() if g.name == rb.GATE)
    assert (gate.kind, gate.centre) == ("mean", rb.registered())


class Cursor:
    def __init__(self, row):
        self.row = row

    def execute(self, sql):
        pass

    def fetchone(self):
        return self.row


@pytest.mark.parametrize("row", [None, (0, None), (0, 0)], ids=["a dispute with no deduction", "no disputes", "no dollars"])
def test_a_world_with_nothing_to_measure_is_an_error(row):
    with pytest.raises(RuntimeError):
        rb.measure(Cursor(row))


@pytest.mark.db
def test_late_filings_count_at_zero(db):
    """The measure against the same sum taken the long way round: on-time recovery over all disputed dollars."""
    with db.cursor() as cur:
        got = rb.measure(cur)
        on_time = all_dollars = late = 0.0
        for ch in ("retailer", "distributor"):
            cur.execute(f"select p.filed_late, coalesce(p.recovered_amount, 0), d.amount from raw.{ch}_disputes p "
                        f"join raw.{ch}_deductions d using (deduction_id)")
            for is_late, recovered, amount in cur.fetchall():
                all_dollars += float(amount)
                late += float(amount) if is_late else 0.0
                on_time += 0.0 if is_late else float(recovered)
    assert late > 0 and got == pytest.approx(on_time / all_dollars)
