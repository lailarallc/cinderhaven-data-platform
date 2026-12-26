"""seed_payment_carry.record on the harness world, rolled back. No built world on main carries anything, so the two writes are proven here."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import seed_payment_carry as pc  # noqa: E402

pytestmark = pytest.mark.db


@pytest.mark.parametrize("channel", ["retailer", "distributor"])
def test_a_carried_deduction_changes_its_payment_in_raw_and_truth_keeps_the_first(db, channel):
    with db.cursor() as cur:
        try:
            cur.execute(f"SELECT deduction_id, remittance_id FROM raw.{channel}_deductions WHERE remittance_id IS NOT NULL ORDER BY 1 LIMIT 2")
            (one, first), (two, second) = cur.fetchall()
            cur.execute(f"SELECT max(remittance_id) FROM raw.{channel}_remittances WHERE remittance_id NOT IN (%s, %s)", (first, second))
            to = cur.fetchone()[0]
            carry = lambda row, kind, raised, taken: pc.Carry(pc.Item("2024-01-01", ("x",), 1234, kind, row), raised, taken)  # noqa: E731
            pc.record(db, cur, channel, [carry((one,), "deduction", first, to), carry((two,), "deduction", second, None),
                                         carry(("2024-01-01", "A", "late_delivery", None, 12.34), "chargeback", first, to)])
            cur.execute(f"SELECT deduction_id, remittance_id FROM raw.{channel}_deductions WHERE deduction_id IN (%s, %s) ORDER BY 1", (one, two))
            moved = cur.fetchall()
            cur.execute("SELECT kind, item, amount::float8, raised_against, taken_by FROM truth.payment_carries ORDER BY carry_id")
            kept = cur.fetchall()
        finally:
            db.rollback()
    assert moved == [(one, to), (two, None)]
    assert kept[-3:] == [("deduction", one, 12.34, first, to), ("deduction", two, 12.34, second, None),
                         ("chargeback", "2024-01-01|A|late_delivery|None", 12.34, first, to)]
