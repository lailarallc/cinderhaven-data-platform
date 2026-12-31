"""Disputes in the harness's built world (plan U11 slice 7). Every check is pass or fail; a failure says which check, never a count, a key
or a value (DECISIONS 2026-11-09). tests/test_seed_disputes.py proves the same rules can fail, with no database."""
from __future__ import annotations

import pytest

import seed_disputes as sd
from test_item_setup_db import holds

pytestmark = pytest.mark.db


def types(*factors: str) -> str:
    return ", ".join(f"'{k}'" for k, f in sorted(sd.CLAIM_FACTOR.items()) if f in factors)


#: every dispute with its deduction's type and whether the deduction was the partner's own mistake
DISPUTES = """SELECT p.*, d.deduction_type AS kind, e.deduction_id IS NOT NULL AS invalid FROM (
        SELECT dispute_id, deduction_id, evidence_quality FROM raw.retailer_disputes
        UNION ALL SELECT dispute_id, deduction_id, evidence_quality FROM raw.distributor_disputes) p
    JOIN (SELECT deduction_id, deduction_type FROM raw.retailer_deductions UNION ALL
          SELECT deduction_id, deduction_type FROM raw.distributor_deductions) d USING (deduction_id)
    LEFT JOIN (SELECT DISTINCT deduction_id FROM truth.deduction_errors WHERE actor IN ('retailer', 'distributor')) e
        ON e.deduction_id = p.deduction_id"""
#: {what is wrong when it is false: the check}
CHECKS = {
    "a true claim was fought on better than weak evidence": f"""SELECT NOT EXISTS (SELECT 1 FROM ({DISPUTES}) x WHERE NOT invalid
        AND evidence_quality <> 'weak')""",
    "no dispute of a partner's own mistake ever had strong evidence": f"""SELECT EXISTS (SELECT 1 FROM ({DISPUTES}) x WHERE invalid
        AND evidence_quality = 'strong')""",
    "a dispute with no delivery proof is better than weak, whoever was wrong": f"""SELECT NOT EXISTS (SELECT 1 FROM ({DISPUTES}) x
        JOIN raw.retailer_dispute_evidence v USING (dispute_id) WHERE v.evidence_type = 'POD' AND NOT v.was_submitted
          AND x.evidence_quality <> 'weak')""",
    "two disputes about one load show two proofs of delivery": """SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_dispute_evidence v
        JOIN raw.retailer_disputes USING (dispute_id) JOIN raw.retailer_deductions USING (deduction_id)
        JOIN raw.retailer_shipments s USING (order_id) WHERE v.evidence_type = 'POD' GROUP BY s.shipment_id
        HAVING count(DISTINCT (v.was_submitted, coalesce(v.notes, ''))) > 1)""",
    "a proof of delivery is on file for a load that has not arrived": """SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_dispute_evidence v
        JOIN raw.retailer_disputes USING (dispute_id) JOIN raw.retailer_deductions USING (deduction_id)
        JOIN raw.retailer_shipments s USING (order_id) WHERE v.evidence_type = 'POD' AND v.was_submitted AND s.delivery_date IS NULL)""",
    "a true claim's delivery proof is never on file, which would give it away": f"""SELECT EXISTS (SELECT 1 FROM ({DISPUTES}) x
        JOIN raw.retailer_dispute_evidence v USING (dispute_id) WHERE NOT x.invalid AND x.kind IN ({types("pod")})
          AND v.evidence_type = 'POD' AND v.was_submitted AND v.notes IS NULL)""",
    "a dispute is for more than its deduction, or for part of one that is no trade claim": """SELECT NOT EXISTS (SELECT 1 FROM (
        SELECT deduction_id, disputed_amount FROM raw.retailer_disputes UNION ALL SELECT deduction_id, disputed_amount FROM raw.distributor_disputes) p
        JOIN (SELECT deduction_id, deduction_type, amount FROM raw.retailer_deductions UNION ALL
              SELECT deduction_id, deduction_type, amount FROM raw.distributor_deductions) d USING (deduction_id)
        WHERE disputed_amount > amount OR (disputed_amount <> amount AND deduction_type <> 'promo_billback'))""",
    "raw has a column that names validity": """SELECT NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'raw'
        AND (table_name LIKE '%deductions' OR table_name LIKE '%dispute%') AND column_name ~ 'valid|actor|bucket')""",
}


@pytest.mark.parametrize("wrong", sorted(CHECKS))
def test_a_disputes_evidence_follows_whether_the_claim_was_true(db, wrong):
    assert holds(db, CHECKS[wrong]), wrong
