"""The assessment in the harness's built world (plan U11 slice 6a). Every check is pass or fail; a failure says which check, never a
count, a key or a value (DECISIONS 2026-11-09). tests/test_assessment.py proves the same rules can fail, with no database."""
from __future__ import annotations

from datetime import date

import pytest

import r7_ledger_check
from test_item_setup_db import holds

pytestmark = pytest.mark.db

FINES, SHORT, SHIPMENTS = (" UNION ALL ".join(sql.format(ch) for ch in ("retailer", "distributor")) for sql in (
    "SELECT shipment_id, sku, reason FROM raw.{}_chargebacks",
    "SELECT shipment_id, sku FROM raw.{}_shipment_lines WHERE shortfall_reason IS NOT NULL",
    "SELECT shipment_id, delivery_date FROM raw.{}_shipments"))

#: the list price in effect on the PO's day. Empty on an order placed ahead of a launch
LIST = """SELECT h.wholesale_price FROM raw.price_history h WHERE h.sku = l.sku AND h.retailer_id = o.retailer_id AND h.effective_date <= o.po_date
            ORDER BY h.effective_date DESC LIMIT 1"""
#: {what is wrong when it is false: the check}
CHECKS = {
    "a PO below the list in effect draws no stale-file deduction, or not its real difference": f"""WITH old AS (
        SELECT l.order_id, sum((l.unit_price - l.po_unit_price) * least(s.units_ordered, s.units_shipped)) AS short
        FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id)
        LEFT JOIN raw.retailer_shipments x USING (order_id) LEFT JOIN raw.retailer_shipment_lines s ON s.shipment_id = x.shipment_id AND s.sku = l.sku
        WHERE l.po_unit_price < ({LIST})
          AND NOT EXISTS (SELECT 1 FROM truth.deduction_errors k JOIN raw.retailer_deductions kd USING (deduction_id)
            WHERE k.error_type = 'case_pack_keystroke' AND kd.order_id = l.order_id AND k.sku = l.sku)     -- disaster 1's own line: a wrong cost, not an old file
        GROUP BY 1),
      named AS (SELECT d.order_id, d.amount FROM truth.deduction_errors JOIN raw.retailer_deductions d USING (deduction_id)
        WHERE error_type = 'stale_price_retailer_file')
        SELECT NOT EXISTS (SELECT 1 FROM old FULL JOIN named USING (order_id) WHERE old.short IS NULL OR named.amount IS NULL OR abs(short - amount) > 0.01)
          AND EXISTS (SELECT 1 FROM named)""",
    "a line with a stale PO price was not invoiced at the list in effect": f"""SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_order_lines l
        JOIN raw.retailer_orders o USING (order_id) WHERE l.po_unit_price < ({LIST}) AND l.unit_price <> ({LIST}))""",
    "a late fine names no late load at Walmart, Kroger or Regional, or another month": """SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_chargebacks c
        WHERE c.reason IN ('late_delivery', 'late_fee') AND NOT EXISTS (SELECT 1 FROM raw.retailer_shipments s JOIN raw.retailer_orders o USING (order_id)
            WHERE s.shipment_id = c.shipment_id AND s.order_id = c.order_id AND o.retailer_id = c.retailer_id
              AND o.retailer_id = ANY (CASE c.reason WHEN 'late_fee' THEN ARRAY['RET-REGIONAL'] ELSE ARRAY['RET-WALMART', 'RET-KROGER'] END) AND s.delivery_date > o.requested_ship_date
              AND date_trunc('month', s.delivery_date) = c.month))""",
    "a notice fine on a load whose notice was good": """SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_chargebacks c
        LEFT JOIN raw.retailer_shipments s USING (shipment_id) WHERE c.reason = 'asn_fine'
          AND (s.shipment_id IS NULL OR s.order_id <> c.order_id OR (s.asn_sent AND NOT coalesce(s.asn_sent_late, false))))""",
    "a short-case fine names no line that was short": f"""SELECT NOT EXISTS (SELECT 1 FROM ({FINES}) c WHERE c.reason = 'short_case_fine' AND NOT EXISTS (
        SELECT 1 FROM ({SHORT}) l WHERE l.shipment_id = c.shipment_id AND l.sku = c.sku))""",
    "a load is fined twice for one thing": f"""SELECT NOT EXISTS (SELECT 1 FROM ({FINES}) c
        WHERE reason IN ('late_delivery', 'late_fee', 'short_case_fine', 'asn_fine') GROUP BY shipment_id, reason HAVING count(*) > 1)""",
    "a distributor fines a late load": """SELECT NOT EXISTS (SELECT 1 FROM raw.distributor_chargebacks
        WHERE reason IN ('late_delivery', 'late_fee', 'asn_fine'))""",
    "a short load is charged back and not only fined": f"SELECT NOT EXISTS (SELECT 1 FROM ({FINES}) c WHERE c.reason = 'short_ship')",
    "something after the ledger's last day is an error or is fined": f"""SELECT NOT EXISTS (SELECT 1 FROM ({FINES}) c JOIN ({SHIPMENTS}) s USING (shipment_id)
        WHERE c.reason IN ('late_delivery', 'late_fee', 'short_case_fine', 'asn_fine') AND s.delivery_date > DATE '2025-12-31')
        AND NOT EXISTS (SELECT 1 FROM truth.deduction_errors WHERE occurred_date > DATE '2025-12-31')""",
    "a fined late load also draws a late deduction": """SELECT NOT EXISTS (SELECT 1 FROM raw.retailer_deductions d
        JOIN raw.retailer_chargebacks c USING (order_id) WHERE d.deduction_type = 'late_otif' AND c.reason IN ('late_delivery', 'late_fee'))""",
    "an error names no deduction of its type, or the wrong party": """SELECT NOT EXISTS (SELECT 1 FROM truth.deduction_errors p LEFT JOIN (
        SELECT deduction_id, deduction_type, 'retailer' AS partner FROM raw.retailer_deductions
        UNION ALL SELECT deduction_id, deduction_type, 'distributor' FROM raw.distributor_deductions) d USING (deduction_id)
        WHERE d.deduction_type IS DISTINCT FROM CASE p.error_type WHEN 'carrier_damage' THEN 'damaged_unsaleables'
                  WHEN 'wrong_tier' THEN 'pricing_error' WHEN 'stale_price_retailer_file' THEN 'pricing_error'
                  WHEN 'case_pack_keystroke' THEN 'pricing_error' WHEN 'over_ship' THEN 'overage' WHEN 'short_dated' THEN 'spoilage_shortdated' WHEN 'phantom_promotion' THEN 'promo_billback' WHEN 'double_funded_event' THEN 'promo_billback'
                  WHEN 'wrong_rate_claim' THEN 'promo_billback' ELSE p.error_type END
           OR p.actor <> CASE p.error_type WHEN 'carrier_damage' THEN 'carrier' WHEN 'wrong_tier' THEN 'cinderhaven_staff'
                  WHEN 'case_pack_keystroke' THEN 'cinderhaven_staff' WHEN 'over_ship' THEN 'cinderhaven_staff' WHEN 'short_dated' THEN 'cinderhaven_staff' ELSE d.partner END)""",
    "a receipt and its deduction disagree": """SELECT NOT EXISTS (SELECT 1 FROM truth.deduction_errors p
        JOIN raw.retailer_deductions d USING (deduction_id)
        JOIN raw.retailer_shipment_lines l ON l.shipment_id = p.shipment_id AND l.sku = p.sku
        JOIN raw.retailer_receipt_lines r ON r.shipment_id = p.shipment_id AND r.sku = p.sku
        JOIN raw.retailer_order_lines ol ON ol.order_id = d.order_id AND ol.sku = p.sku
        WHERE p.error_type IN ('receiving_miscount', 'carrier_damage')
          AND (r.discrepancy_reason IS DISTINCT FROM p.error_type
               OR abs((l.units_shipped - r.units_received) * ol.unit_price - d.amount) > 0.01))""",
    "an event is both charged and listed as drawing no charge": f"""SELECT NOT EXISTS (SELECT 1 FROM truth.uncharged_events u WHERE
        EXISTS (SELECT 1 FROM ({FINES}) c WHERE c.shipment_id = u.row_key[1] AND CASE u.event_type WHEN 'late_shipment' THEN c.reason IN ('late_delivery', 'late_fee')
            WHEN 'asn_error' THEN c.reason = 'asn_fine' ELSE false END)
        OR EXISTS (SELECT 1 FROM truth.deduction_errors e LEFT JOIN raw.retailer_deductions d USING (deduction_id)
            WHERE e.sku = u.row_key[2] AND (u.event_type, u.row_key[1]) IN ((e.error_type, e.shipment_id), (replace(e.error_type, 'wrong_tier', 'price_tier'), d.order_id))))""",
    "raw shows an event that is neither charged nor listed, or a listed one that raw does not show": f"""WITH seen AS (
        SELECT 'receiving_miscount' AS kind, r.shipment_id AS a, r.sku AS b FROM raw.retailer_receipt_lines r WHERE r.discrepancy_reason = 'receiving_miscount'
            AND NOT EXISTS (SELECT 1 FROM truth.deduction_errors e WHERE e.error_type = 'receiving_miscount' AND e.shipment_id = r.shipment_id AND e.sku = r.sku)
        UNION ALL SELECT 'asn_error', s.shipment_id, NULL FROM raw.retailer_shipments s WHERE NOT (s.asn_sent AND NOT coalesce(s.asn_sent_late, false))
            AND s.ship_date <= DATE '2025-12-31' AND NOT EXISTS (SELECT 1 FROM raw.retailer_chargebacks c WHERE c.reason = 'asn_fine' AND c.shipment_id = s.shipment_id)
        UNION ALL SELECT 'price_tier', l.order_id, l.sku FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id)
            WHERE l.unit_price > l.po_unit_price AND l.unit_price IS DISTINCT FROM ({LIST})      -- a stale file's line is invoiced at the list
            AND NOT EXISTS (SELECT 1 FROM truth.deduction_errors e JOIN raw.retailer_deductions d USING (deduction_id)
                WHERE e.error_type = 'wrong_tier' AND d.order_id = l.order_id AND e.sku = l.sku)),
      listed AS (SELECT event_type AS kind, row_key[1] AS a, row_key[2] AS b FROM truth.uncharged_events
        WHERE event_type <> 'late_shipment' AND target_table LIKE 'raw.retailer%')
        SELECT NOT EXISTS (SELECT * FROM seen EXCEPT SELECT * FROM listed) AND NOT EXISTS (SELECT * FROM listed EXCEPT SELECT * FROM seen)""",
    "a load listed as late was not, or an event listed is after the last day": """SELECT NOT EXISTS (SELECT 1 FROM truth.uncharged_events u
        LEFT JOIN raw.retailer_shipments r ON r.shipment_id = u.row_key[1] LEFT JOIN raw.retailer_orders ro ON ro.order_id = r.order_id
        LEFT JOIN raw.distributor_shipments d ON d.shipment_id = u.row_key[1] LEFT JOIN raw.distributor_orders o ON o.order_id = d.order_id
        WHERE u.occurred_date > DATE '2025-12-31' OR (u.event_type = 'late_shipment' AND coalesce(r.delivery_date > ro.requested_ship_date,
            d.delivery_date > o.requested_ship_date, false) IS NOT TRUE))""",
    "an overbill's deduction is not the price keyed less the list, on what was invoiced": """SELECT NOT EXISTS (SELECT 1 FROM truth.deduction_errors e
        JOIN raw.retailer_deductions d USING (deduction_id) JOIN raw.retailer_order_lines ol ON ol.order_id = d.order_id AND ol.sku = e.sku
        JOIN raw.retailer_shipment_lines l ON l.shipment_id = e.shipment_id AND l.sku = e.sku WHERE e.error_type = 'wrong_tier'
          AND abs((ol.unit_price - ol.po_unit_price) * least(l.units_ordered, l.units_shipped) - d.amount) > 0.01)""",
    "a structural deduction, or a partner's own error, stands on an order where that really happened": """WITH real AS (
        SELECT order_id, 'late_otif' AS kind FROM raw.retailer_chargebacks WHERE reason IN ('late_delivery', 'late_fee')
        UNION ALL SELECT s.order_id, CASE u.event_type WHEN 'late_shipment' THEN 'late_otif' ELSE u.event_type END FROM truth.uncharged_events u
            JOIN (SELECT shipment_id, order_id FROM raw.retailer_shipments UNION ALL SELECT shipment_id, order_id FROM raw.distributor_shipments) s
              ON s.shipment_id = u.row_key[1] WHERE u.event_type IN ('late_shipment', 'receiving_miscount')
        UNION ALL SELECT order_id, 'label_pallet_asn' FROM raw.retailer_shipments WHERE NOT (asn_sent AND NOT coalesce(asn_sent_late, false))
        UNION ALL SELECT s.order_id, CASE r.discrepancy_reason WHEN 'receiving_miscount' THEN 'receiving_miscount' ELSE 'damaged_unsaleables' END
            FROM raw.retailer_receipt_lines r JOIN raw.retailer_shipments s USING (shipment_id) WHERE r.discrepancy_reason IS NOT NULL
        UNION ALL SELECT order_id, 'pricing_error' FROM raw.retailer_order_lines WHERE unit_price > po_unit_price
        UNION ALL SELECT d.order_id, d.deduction_type FROM truth.deduction_errors e JOIN raw.distributor_deductions d USING (deduction_id)
            WHERE e.shipment_id IS NOT NULL),
      rows AS (SELECT deduction_id, order_id, deduction_type FROM raw.retailer_deductions
        UNION ALL SELECT deduction_id, order_id, deduction_type FROM raw.distributor_deductions)
        SELECT NOT EXISTS (SELECT 1 FROM rows d JOIN real ON real.order_id = d.order_id AND real.kind = d.deduction_type
            LEFT JOIN truth.deduction_errors e USING (deduction_id)
            WHERE e.shipment_id IS NULL AND e.error_type IS DISTINCT FROM 'stale_price_retailer_file')""",
    "a short claimed in error on an order that was short": """SELECT NOT EXISTS (SELECT 1 FROM truth.deduction_errors p
        JOIN raw.retailer_deductions d USING (deduction_id) JOIN raw.retailer_shipments s USING (order_id)
        JOIN raw.retailer_shipment_lines l ON l.shipment_id = s.shipment_id WHERE p.error_type = 'short_ship' AND l.shortfall_reason IS NOT NULL)""",
}


@pytest.mark.parametrize("wrong", sorted(CHECKS))
def test_the_built_charges_and_what_stands_behind_them_agree(db, wrong):
    assert holds(db, CHECKS[wrong]), wrong


def test_the_partners_errors_were_recorded(db):
    assert holds(db, "SELECT count(DISTINCT actor) = 2 FROM truth.deduction_errors WHERE actor IN ('retailer', 'distributor')"), "a channel recorded none of its partners' errors"


def test_what_nobody_charged_for_is_listed_and_the_scorer_reads_it(db):
    listed = r7_ledger_check.read_uncharged(db)
    found = r7_ledger_check.judged(listed, [r7_ledger_check.Row("L1", r7_ledger_check.SCORED, date(2024, 5, 6), None, 1.0, "")], {}, listed)
    ok = bool(listed) and found.no_cost == listed and not found.false and found.share == (0, 0)
    assert ok, "nothing is listed, or a finding on a listed event is not true with no cost"
