"""Disaster 2's own reads and writes on the built seed-0 world (database tier), on planted shops, in one transaction that is rolled back."""
from __future__ import annotations

import sys
from pathlib import Path

import psycopg2
import pytest

import harness

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import channel_inversion as ci  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_price_inversion as p  # noqa: E402

UNITS, PRICE = 12, 5.00                  # contract: a case of A2.07's, at A3.17's tier 3


@pytest.fixture
def planted(monkeypatch):
    """Three shops, each with its one wholesale order and its two orders on the code."""
    monkeypatch.setattr(p, "INVERSION_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    conn = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)
    cur = conn.cursor()
    for table in ("map_violations", "map_price_monitor", "map_policy", "marketplace_events"):
        cur.execute(f"DELETE FROM raw.{table}")
    # the built world has the disaster's own three shops and their orders on the code: here they are ordinary ones
    cur.execute("UPDATE raw.small_accounts SET origin = 'inbound', dtc_customer_id = NULL, rep = NULL WHERE origin = 'converted_from_dtc'")
    cur.execute("""UPDATE raw.shopify_orders SET discount_code = NULL, subtotal = subtotal + discount_amount, total = total + discount_amount,
        discount_amount = 0 WHERE discount_code = %s""", (p.CODE,))
    for i, day in enumerate(("2025-05-25", "2025-05-27"), 1):                # an ordinary refund on each side of the complaint
        cur.execute("INSERT INTO raw.marketplace_events (event_id, marketplace_account_id, event_date, event_type) "
                    "VALUES (%s, 'MKT-AMAZON', %s, 'customer_return_refund')", (f"MKE-{i:05d}", day))
    for i, slot in enumerate(p.script()):
        who = f"{i:012x}@planted-shop-{i}.example"
        cur.execute("""INSERT INTO raw.small_accounts (small_account_id, name, account_type, origin, dtc_customer_id, rep, price_tier, first_order_date,
            last_order_date, banner_type) VALUES (%s, 'x', 'gift shop', 'converted_from_dtc', %s, 'x', 'x', %s, %s, 'independent')""",
                    (f"SA-T{i}", who, slot.moved, slot.moved))
        cur.execute("""INSERT INTO raw.small_account_orders (order_id, small_account_id, ordering_channel, po_date, total_units, total_value, order_status)
            VALUES (%s, %s, 'direct', %s, 36, 180, 'shipped')""", (f"SAO-T{i}", f"SA-T{i}", slot.moved))
        for sku in slot.sizes:
            cur.execute("INSERT INTO raw.small_account_order_lines VALUES (%s, %s, 12, 12, NULL, 0, FALSE, %s, 60)", (f"SAO-T{i}", sku, PRICE))
        for k, at in enumerate(slot.resale):
            oid, listed = f"SO-T{i}{k}", UNITS * sum(p.PRICES[sku] for sku in slot.sizes) / 100
            net = round(listed * (100 - p.OFF) / 100, 2)
            cur.execute("""INSERT INTO raw.shopify_orders (order_id, order_number, created_at, email, ship_to_state, financial_status, subtotal, total,
                discount_code, discount_amount, fulfillment_cost) VALUES (%s, 1, %s, %s, 'VT', 'paid', %s, %s, %s, %s, 20)""",
                        (oid, at, who, net, net, p.CODE, round(listed - net, 2)))
            cur.execute("""INSERT INTO raw.shopify_transactions (transaction_id, order_id, transaction_date, order_amount, processing_fee, net_amount)
                VALUES (%s, %s, %s, %s, 5, %s)""", (f"TXN-T{i}{k}", oid, at, net, net - 5))
            for sku in slot.sizes:
                cur.execute("INSERT INTO raw.shopify_order_lines VALUES (%s, %s, 'x', %s, %s, %s)",
                            (oid, sku, UNITS, p.PRICES[sku] / 100, UNITS * p.PRICES[sku] / 100))
    yield conn
    conn.rollback()
    conn.close()


def test_the_shops_are_read_back_by_their_orders_times(planted):
    with planted.cursor() as cur:
        got = p.converted(cur)
    assert [who.partition("@")[2] for who, _, _ in got] == [f"planted-shop-{i}.example" for i in range(ci.SHOPS)]
    assert [name for _, name, _ in got] == [f"Planted Shop {i}" for i in range(ci.SHOPS)] and [s for *_, s in got] == p.script()


def test_the_policy_flags_the_codes_lines_and_the_ledger_takes_one_error(planted):
    p.write(planted)
    sold = {(f"SO-T{i}{k}", sku) for i, slot in enumerate(p.script()) for k in range(ci.RESALE) for sku in slot.sizes}
    with planted.cursor() as cur:
        cur.execute("SELECT order_id, sku FROM raw.map_violations")
        flagged = set(cur.fetchall())
        assert flagged == sold, "the flags are not the lines sold on the code"
        cur.execute("SELECT event_id, event_type, event_date, resolution FROM raw.marketplace_events ORDER BY 1")
        events = cur.fetchall()
        assert events[1] == ("MKE-00002", "channel_conflict_complaint", ci.COMPLAINT, "declined"), "the complaint's id tells it apart"
        assert [(i, kind) for i, kind, *_ in (events[0], events[2])] == [(i, "customer_return_refund") for i in ("MKE-00001", "MKE-00003")]
    n, = p.named(planted)
    by_table = {t: sum(q.table == t for q in n.consequences) for t in ("raw.shopify_orders", "raw.small_accounts", "raw.map_violations")}
    owed = {q.key["small_account_id"]: q for q in n.consequences if q.table == "raw.small_accounts"}
    goods, _ = p._jar(p.realism_bundle.load())
    for i, slot in enumerate(p.script()):                      # each shop's own orders alone come off its sum: the planted ones left the same
        gone, listed = p.never_placed(p.realism_bundle.load(), max(slot.moved, ci.CALLED)), UNITS * sum(p.PRICES[sku] for sku in slot.sizes) / 100
        left = ci.RESALE * (round(listed * (100 - p.OFF) / 100, 2) - 25 - UNITS * len(slot.sizes) * goods)
        assert abs(owed[f"SA-T{i}"].amount - (gone - left)) < 0.02, "a shop's sum is not its own orders'"
    assert by_table == {"raw.shopify_orders": ci.SHOPS * ci.RESALE, "raw.small_accounts": ci.SHOPS + 1, "raw.map_violations": len(sold)}
    assert n.error.occurred == ci.MOVED and (n.error.cost > 0), "the error costs nothing"
