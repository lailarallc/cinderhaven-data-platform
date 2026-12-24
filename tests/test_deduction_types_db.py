"""raw.deduction_type_changes in the harness's built world (plan U11 slice 7). Every check is pass or fail; a failure says which check, never
a count, a key or a value (DECISIONS 2026-11-09). tests/test_deduction_types.py proves the rules with no database."""
import pytest

from test_item_setup_db import holds

pytestmark = pytest.mark.db

DEDUCTIONS = """(SELECT deduction_id, deduction_type, amount, deduction_date FROM raw.retailer_deductions UNION ALL
    SELECT deduction_id, deduction_type, amount, deduction_date FROM raw.distributor_deductions)"""
BAD = "SELECT NOT EXISTS (SELECT 1 FROM raw.deduction_type_changes c LEFT JOIN " + DEDUCTIONS + " d USING (deduction_id) WHERE {})"
#: {what is wrong when it is false: the check}
CHECKS = {
    "the table is empty": "SELECT EXISTS (SELECT 1 FROM raw.deduction_type_changes)",
    "a change names a deduction that does not exist, or a type that is not its own": BAD.format("d.deduction_type IS DISTINCT FROM c.type_after"),
    "a change starts from something but unitemized, or ends in other": BAD.format("c.type_before <> 'unitemized' OR c.type_after = 'other'"),
    "a change is under $250": BAD.format("d.amount < 250"),
    "a change is not 60 to 120 days on": BAD.format("c.changed_on - d.deduction_date NOT BETWEEN 60 AND 120"),
    "a change is not on a month's end inside the window": BAD.format(
        "extract(day FROM c.changed_on + 1) <> 1 OR c.changed_on > '2025-12-31'"),
    "a deduction table shows unitemized": f"SELECT NOT EXISTS (SELECT 1 FROM {DEDUCTIONS} d WHERE deduction_type = 'unitemized')",
}


@pytest.mark.parametrize("wrong", sorted(CHECKS))
def test_a_deduction_typed_later_shows_what_a11_11_says(db, wrong):
    assert holds(db, CHECKS[wrong]), wrong
