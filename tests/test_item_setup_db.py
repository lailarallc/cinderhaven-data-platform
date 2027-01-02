"""The setup errors in the harness's built world (plan U11 slice 6a): what raw shows, and what truth says caused it. Every check
is pass or fail; a failure says which check, never a count, a key or a value (DECISIONS 2026-11-09).

With the last ledger step on in the world (seed_error_injection.LEDGER_ON) its rows are there already. Off, the checks on its rows run it here, on the world's own
rows, inside a transaction that is rolled back."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_error_ledger  # noqa: E402
import seed_item_setup as setup  # noqa: E402

pytestmark = pytest.mark.db

SHIPPED = """SELECT NOT EXISTS (SELECT 1 FROM raw.{ch}_chargebacks b WHERE b.reason = 'label_fine' AND NOT EXISTS (
    SELECT 1 FROM raw.{ch}_shipments s JOIN raw.{ch}_shipment_lines l USING (shipment_id) JOIN raw.{ch}_orders o ON o.order_id = s.order_id
    WHERE s.shipment_id = b.shipment_id AND s.order_id = b.order_id AND o.{ch}_id = b.{ch}_id AND l.sku = b.sku AND l.units_shipped > 0
      AND date_trunc('month', s.delivery_date) = b.month))"""
ONCE = """SELECT NOT EXISTS (SELECT 1 FROM raw.{ch}_chargebacks WHERE reason = 'label_fine' GROUP BY shipment_id, sku HAVING count(*) > 1)"""
RETIRED = "SELECT NOT EXISTS (SELECT 1 FROM raw.{ch}_chargebacks WHERE reason IN ('damaged', 'pricing_error'))"
#: a label charge on a line filled from a misprinted lot, which is no setup error's (slice 13; no lot is misprinted while its switch is off)
MISPRINTED = """EXISTS (SELECT 1 FROM costing.fct_lot_shipments f JOIN costing.dim_inventory_lots i USING (lot_code) JOIN costing.fct_production_runs r
      USING (run_id) JOIN truth.lot_errors m ON (m.sku, m.scheduled_date, m.run_reason) = (r.sku, r.scheduled_date, r.run_reason)
      WHERE f.channel = '{ch}' AND f.order_id = b.order_id AND f.sku = b.sku)"""
#: every label charge falls on a line shipped while the record says its size was wrong there
WHILE_WRONG = """SELECT NOT EXISTS (SELECT 1 FROM raw.{ch}_chargebacks b JOIN raw.{ch}_shipments s USING (shipment_id)
    WHERE b.reason = 'label_fine' AND NOT EXISTS (SELECT 1 FROM truth.setup_errors e WHERE e.account_id = b.{ch}_id AND e.sku = b.sku
      AND s.ship_date >= e.live_date AND s.ship_date < e.file_corrected_date
      AND (b.to_field IS NULL OR b.to_field = ANY (e.attributes))) AND NOT """ + MISPRINTED + ")"
#: the lines the seeders charged for a misprint. They keep the list in memory, and these tests read the world in a process of their own, so it is
#: read back here. A retailer's names no attribute; a distributor's file never does, so there a setup error wrong that day comes first
CHARGED = """SELECT b.shipment_id, b.sku FROM raw.{ch}_chargebacks b JOIN raw.{ch}_shipments s USING (shipment_id)
    WHERE b.reason = 'label_fine' AND {only} AND """ + MISPRINTED
ONLY = {"retailer": "b.triggered_by_field IS NULL", "distributor": """NOT EXISTS (SELECT 1 FROM truth.setup_errors e WHERE e.account_id = b.distributor_id
      AND e.sku = b.sku AND s.ship_date >= e.live_date AND s.ship_date < e.file_corrected_date)"""}
#: {what is wrong when it is false: the check}
RECORD = {
    "a ledger row and its setup error do not name each other": """SELECT NOT EXISTS (SELECT 1 FROM truth.injection_ledger l
        FULL JOIN (SELECT * FROM truth.setup_errors WHERE injection_id IS NOT NULL) e USING (injection_id)
        WHERE (l.error_type = 'item_setup' OR l.injection_id IS NULL)
          AND (e.sku IS NULL OR l.injection_id IS NULL OR l.entity_id <> e.account_id || '|' || e.sku OR l.occurred_date <> e.live_date))""",
    "a label charge or a data_defect revision with no consequence row": """SELECT NOT EXISTS (
        (SELECT 'raw.retailer_chargebacks', chargeback_id::text FROM raw.retailer_chargebacks b WHERE reason = 'label_fine'
           AND (triggered_by_field IS NOT NULL OR NOT """ + MISPRINTED.format(ch="retailer") + """)
         UNION ALL SELECT 'raw.distributor_chargebacks', chargeback_id::text FROM raw.distributor_chargebacks b WHERE reason = 'label_fine'
           AND NOT """ + MISPRINTED.format(ch="distributor") + """
         UNION ALL SELECT 'raw.po_revisions', revision_id::text FROM raw.po_revisions WHERE reason_code = 'data_defect')
        EXCEPT ALL (SELECT target_table, row_key[1] FROM truth.injection_consequences JOIN truth.injection_ledger USING (injection_id)
                    WHERE error_type = 'item_setup'))""",
    "an error's cost is not what its charges add up to": """SELECT NOT EXISTS (SELECT 1 FROM truth.injection_ledger l JOIN
        (SELECT injection_id, sum(amount) AS paid FROM truth.injection_consequences GROUP BY 1) x USING (injection_id)
        WHERE l.error_type = 'item_setup' AND l.expected_cost <> x.paid)""",
    "an error with no charge is in the ledger or was found": """SELECT NOT EXISTS (SELECT 1 FROM raw.error_events v
        LEFT JOIN truth.injection_ledger l ON l.error_event_id = v.error_id WHERE v.error_type = 'item_setup' AND l.injection_id IS NULL)""",
    "an error nobody could catch first says corrected": """SELECT NOT EXISTS (SELECT 1 FROM truth.injection_ledger
        WHERE resolution = 'corrected' AND (error_type = 'item_setup' OR actor IN ('retailer', 'distributor')))""",
    "a found error and raw.error_events disagree": """SELECT NOT EXISTS (SELECT 1 FROM truth.injection_ledger l
        LEFT JOIN raw.error_events v ON v.error_id = l.error_event_id
        WHERE l.error_type = 'item_setup' AND (l.detected_date IS NOT NULL) IS DISTINCT FROM (v.detected_date IS NOT DISTINCT FROM l.detected_date
              AND v.error_id IS NOT NULL))""",
}
FILE = {
    "a snapshot and the product file disagree": """SELECT NOT EXISTS (SELECT 1 FROM raw.product_master_history h JOIN raw.product_master p USING (sku)
        WHERE h.gtin14_present <> (p.gtin14 IS NOT NULL) OR h.case_dims_present <> (p.case_length_in IS NOT NULL)
           OR NOT h.upc_present OR NOT h.case_weight_present)""",
    "a dimension is blank and another is not": """SELECT NOT EXISTS (SELECT 1 FROM raw.product_master
        WHERE num_nulls(case_length_in, case_width_in, case_height_in) NOT IN (0, 3))""",
    "a field with no A2.14 class is blank": """SELECT NOT EXISTS (SELECT 1 FROM raw.product_master
        WHERE num_nulls(upc, case_pack_qty, unit_weight_lbs, case_weight_lbs, brand_owner, country_of_origin, subcategory) > 0)""",
}


@pytest.fixture
def misprints(db, monkeypatch):
    """seed_lot_errors.charged() as the seeders held it."""
    lines = set()
    try:
        with db.cursor() as cur:
            for channel, only in ONLY.items():
                cur.execute(CHARGED.format(ch=channel, only=only))
                lines |= set(cur.fetchall())
    except Exception as e:
        raise RuntimeError(f"the misprints' charges could not be read ({type(e).__name__})") from None
    monkeypatch.setattr(setup.seed_lot_errors, "charged", lambda: lines)


@pytest.fixture
def ledger(db, monkeypatch, misprints):
    """The last ledger step for item setup alone, run on the built world; the suite rolls it back. Its rows are already there once it
    is switched on. Alone, because with U9's always-hidden entries and no other stream A6.07 cannot hold (DECISIONS 2026-12-23)."""
    if not inj.LEDGER_ON:
        monkeypatch.setattr(inj, "STREAMS", (setup.STREAM,))
        try:
            seed_error_ledger.run(db, [s for s in seed_error_ledger.STREAMS if s.name == setup.STREAM])
        except Exception as e:
            raise RuntimeError(f"the last ledger step failed on this world ({type(e).__name__})") from None


def test_the_record_carries_no_ledger_id_until_the_step_is_on(db):
    assert holds(db, "SELECT NOT EXISTS (SELECT 1 FROM truth.setup_errors WHERE injection_id IS NOT NULL)") != inj.LEDGER_ON


def holds(db, sql) -> bool:
    try:
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchone()[0]
    except Exception as e:                       # by name, `from None`: a driver message can carry a row
        raise RuntimeError(f"the check could not be read ({type(e).__name__})") from None


@pytest.mark.parametrize("channel, field", [("retailer", "triggered_by_field"), ("distributor", None)])
def test_a_label_charge_falls_on_a_line_shipped_while_its_size_was_wrong(db, channel, field):
    assert holds(db, SHIPPED.format(ch=channel)), "a label charge names a line that did not ship, or another month"
    assert holds(db, ONCE.format(ch=channel)), "a line was charged twice"
    assert holds(db, RETIRED.format(ch=channel)), "an old random chargeback is still written"
    sql = WHILE_WRONG.format(ch=channel).replace("b.to_field", f"b.{field}" if field else "NULL::text")
    assert holds(db, sql), "a label charge on a size that was right that day"


@pytest.mark.parametrize("wrong", sorted(RECORD))
def test_the_record_and_raw_agree(db, ledger, wrong):
    assert holds(db, RECORD[wrong]), wrong


@pytest.mark.parametrize("wrong", sorted(FILE))
def test_the_product_file_and_its_history_agree(db, wrong):
    assert holds(db, FILE[wrong]), wrong


def drawn(db) -> dict:
    with db.cursor() as cur:
        return setup.drawn(cur)


def recorded(db) -> set:
    with db.cursor() as cur:
        cur.execute("SELECT account_id, sku, live_date, attributes, file_corrected_date FROM truth.setup_errors")
        return {(a, s, live, tuple(what), until) for a, s, live, what, until in cur.fetchall()}


def test_every_drawn_error_is_in_the_record_charged_or_not(db):
    same = recorded(db) == {(e.account, e.sku, e.live, tuple(e.attributes), e.corrected) for e in drawn(db).values()}
    assert same, "truth.setup_errors is not the errors drawn"


def test_reading_the_rows_back_finds_each_one_its_error(db, misprints):
    errors = drawn(db)
    with db.cursor() as cur:
        charged, revised = setup.read(cur, errors)
    traced = set(charged) <= set(errors) and set(revised) <= set(charged)
    assert traced, "a charge or a revision answers to no error"


#: {the check: a change that must turn it red}, rolled back
BREAKS = {
    ("retailer", SHIPPED): "UPDATE raw.retailer_chargebacks SET month = '2020-01-01' WHERE reason = 'label_fine'",
    ("retailer", RETIRED): "UPDATE raw.retailer_chargebacks SET reason = 'damaged'",
    ("retailer", ONCE): "INSERT INTO raw.retailer_chargebacks (month, retailer_id, reason, sku, amount, order_id, shipment_id) "
                        "SELECT month, retailer_id, reason, sku, amount, order_id, shipment_id FROM raw.retailer_chargebacks WHERE reason = 'label_fine'",
    ("retailer", WHILE_WRONG.replace("b.to_field", "b.triggered_by_field")): "UPDATE truth.setup_errors SET live_date = '2020-01-01', file_corrected_date = '2020-01-02'",
    (None, "a ledger row and its setup error do not name each other"): "UPDATE truth.setup_errors SET injection_id = NULL",
    (None, "a label charge or a data_defect revision with no consequence row"): "DELETE FROM truth.injection_consequences",
    (None, "an error's cost is not what its charges add up to"): "UPDATE truth.injection_ledger SET expected_cost = expected_cost + 0.01",
    (None, "an error with no charge is in the ledger or was found"):
        "INSERT INTO raw.error_events (occurred_date, actor, error_type, entity_type, entity_id, detected_date, detected_by, resolution, financial_impact) "
        "VALUES ('2024-01-01', 'cinderhaven_staff', 'item_setup', 'account_sku', 'x', '2024-02-01', 'retailer', 'written_off', 1)",
    (None, "an error nobody could catch first says corrected"): "UPDATE truth.injection_ledger SET resolution = 'corrected'",
    (None, "a found error and raw.error_events disagree"): "UPDATE truth.injection_ledger SET error_event_id = NULL, detected_date = coalesce(detected_date, '2025-12-31'), "
                                                          "never_detected = false, resolution = NULL WHERE error_type = 'item_setup'",
    (None, "a snapshot and the product file disagree"): "UPDATE raw.product_master SET gtin14 = NULL",
    (None, "a dimension is blank and another is not"): "UPDATE raw.product_master SET case_length_in = NULL, case_width_in = 1",
    (None, "a field with no A2.14 class is blank"): "UPDATE raw.product_master SET subcategory = NULL",
}


@pytest.mark.parametrize("i", range(len(BREAKS)))
def test_each_check_fails_on_a_broken_world(db, ledger, i):
    (channel, name), broken = list(BREAKS.items())[i]
    sql = name.format(ch=channel) if channel else {**RECORD, **FILE}[name]
    assert holds(db, sql)
    try:
        with db.cursor() as cur:
            cur.execute(broken)
    except Exception as e:
        raise RuntimeError(f"the change was refused ({type(e).__name__})") from None
    assert not holds(db, sql), "the check passes on a broken world"


def test_the_window_holds_no_error_dated_after_it(db):
    with db.cursor() as cur:
        cur.execute("SELECT NOT EXISTS (SELECT 1 FROM truth.setup_errors WHERE live_date > %s OR live_date < %s)", (c.WINDOW_END, date(2022, 1, 1)))
        assert cur.fetchone()[0], "a setup error is dated outside the frame"
