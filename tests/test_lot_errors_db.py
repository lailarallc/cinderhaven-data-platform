"""The co-packer's lot errors in the harness's built world (plan U11 slice 13). Every check is pass or fail: a failure says which, never a count, a key or
a value. While the switch is off the record is empty, and the checks run on a lot planted here, in a transaction that is rolled back."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import seed_lot_errors as lots  # noqa: E402
from test_item_setup_db import MISPRINTED, holds  # noqa: E402

pytestmark = pytest.mark.db

CHECKS = {
    "a misprinted lot is no co-packed run that costing made": """SELECT NOT EXISTS (SELECT 1 FROM truth.lot_errors m WHERE NOT EXISTS (
        SELECT 1 FROM costing.fct_production_runs r WHERE (r.sku, r.scheduled_date, r.run_reason, r.completed_date, r.supplier_id)
          = (m.sku, m.scheduled_date, m.run_reason, m.completed_date, m.supplier_id) AND r.supplier_id LIKE 'SUP-COPACK%'))""",
    "a lot is dated after the ledger's last day": "SELECT NOT EXISTS (SELECT 1 FROM truth.lot_errors WHERE completed_date > '2025-12-31')",
    "a retailer's label charge names no attribute and its line is from no misprinted lot": """SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_chargebacks b
        WHERE b.reason = 'label_fine' AND b.triggered_by_field IS NULL AND NOT """ + MISPRINTED.format(ch="retailer") + ")",
}
#: {the check: a change that must turn it red}
BREAKS = {
    "a misprinted lot is no co-packed run that costing made": "UPDATE truth.lot_errors SET scheduled_date = scheduled_date - 1",
    "a lot is dated after the ledger's last day": "UPDATE truth.lot_errors SET completed_date = '2026-01-01'",
    "a retailer's label charge names no attribute and its line is from no misprinted lot": "DELETE FROM truth.lot_errors",
}
#: a co-packed run that filled a retailer's line on a load that arrived, and the charge that line would draw
RUN = """CREATE TEMP TABLE planted ON COMMIT DROP AS SELECT r.*, f.order_id, s.shipment_id, date_trunc('month', s.delivery_date)::date AS month, o.retailer_id
    FROM costing.fct_production_runs r JOIN costing.dim_inventory_lots i USING (run_id) JOIN costing.fct_lot_shipments f USING (lot_code)
    JOIN raw.retailer_shipments s ON s.order_id = f.order_id JOIN raw.retailer_orders o ON o.order_id = f.order_id
    WHERE f.channel = 'retailer' AND r.supplier_id LIKE 'SUP-COPACK%' AND s.delivery_date IS NOT NULL AND r.completed_date <= '2025-12-31' LIMIT 1"""


@pytest.fixture
def one_lot(db):
    if not lots.LOT_ERRORS_ON:
        try:
            with db.cursor() as cur:
                cur.execute(RUN)
                cur.execute("INSERT INTO truth.lot_errors (sku, scheduled_date, run_reason, completed_date, supplier_id, error_type) "
                            "SELECT sku, scheduled_date, run_reason, completed_date, supplier_id, 'label_misprint' FROM planted")
                cur.execute("INSERT INTO raw.retailer_chargebacks (month, retailer_id, reason, sku, amount, order_id, shipment_id) "
                            "SELECT month, retailer_id, 'label_fine', sku, 1, order_id, shipment_id FROM planted")
        except Exception as e:
            raise RuntimeError(f"the lot could not be planted ({type(e).__name__})") from None
    yield
    db.rollback()


def test_the_record_is_empty_while_the_switch_is_off(db):
    if not lots.LOT_ERRORS_ON:
        assert holds(db, "SELECT NOT EXISTS (SELECT 1 FROM truth.lot_errors)"), "a lot is recorded with the switch off"


@pytest.mark.parametrize("wrong", sorted(CHECKS))
def test_the_record_and_costing_agree_and_each_check_sees_a_break(db, one_lot, wrong):
    assert holds(db, CHECKS[wrong]), wrong
    try:
        with db.cursor() as cur:
            cur.execute(BREAKS[wrong])
    except Exception as e:
        raise RuntimeError(f"the change was refused ({type(e).__name__})") from None
    assert not holds(db, CHECKS[wrong]), "the check passes on a broken world"
