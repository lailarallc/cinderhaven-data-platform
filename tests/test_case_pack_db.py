"""Disaster 1's own reads and writes on the built seed-0 world (database tier), in one transaction that is rolled back. A failure names no size and no count."""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import psycopg2
import pytest

import harness

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import seed_case_pack as k  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_plant_stockouts as plant  # noqa: E402

S = k.SCRIPTED


class Held:
    """A connection whose commits do nothing, so that main() runs whole and is rolled back."""

    def __init__(self, conn):
        self.conn = conn

    def __getattr__(self, name):
        return getattr(self.conn, name)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def commit(self):
        pass

    close = commit


@pytest.fixture
def conn(monkeypatch):
    monkeypatch.setattr(k, "CASE_PACK_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    for name in ("_SETTLED", "_READY", "_CUTS", "_DEDUCTION"):
        monkeypatch.setattr(k, name, getattr(k, name))
    real = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)
    yield real
    real.rollback()
    real.close()


def one(cur, sql, args=()):
    cur.execute(sql, args)
    return cur.fetchone()


YEAR_SQL = """SELECT sum(units_sold) FROM raw.scan_data JOIN raw.stores USING (store_id)
    WHERE retailer_id = %s AND sku = %s AND extract(year FROM week_ending) = 2024"""


def test_the_step_writes_the_stores_weeks_and_holds_the_year(conn, monkeypatch):
    held, (step, sku) = Held(conn), k.item()
    with conn.cursor() as cur:
        for table in ("outage_episodes WHERE cause = %s", "surge_sales WHERE %s IS NOT NULL"):
            cur.execute(f"DELETE FROM truth.{table}", (k.STREAM,))        # the built world's own: the step runs a second time here, on its scans
        before = one(cur, YEAR_SQL, (k.WALMART, sku))
        monkeypatch.setattr(psycopg2, "connect", lambda *_a, **_k: held)
        k.main()
        found = k.settled()
        same_year = one(cur, YEAR_SQL, (k.WALMART, sku)) == before
        assert same_year, "the chain's year of units moved"
        cur.execute("SELECT store_id, start_date, end_date, scripted FROM truth.outage_episodes WHERE cause = %s", (k.STREAM,))
        rows = cur.fetchall()
        sixty = len(rows) == S.dry and {r[0] for r in rows} == set(found.dry) <= set(found.surged)
        assert sixty and all(r[1:] == (k.SURGE_WEEK + timedelta(days=1), found.arrives - timedelta(days=1), True) for r in rows), "the episodes are not the sixty stores'"
        cur.execute("SELECT store_id, sku, week_ending, units FROM truth.surge_sales")
        same_sales = sorted(cur.fetchall()) == sorted(k.at_the_wrong_price(found)) and {s for s, _ in found.paid} == set(found.surged)
        assert same_sales, "truth's units at the wrong price are not the surged stores'"
        sold = one(cur, "SELECT coalesce(sum(units_sold), 0) FROM raw.scan_data WHERE sku = %s AND store_id = ANY(%s) AND week_ending > %s AND week_ending < %s",
                   (sku, list(found.dry), k.SURGE_WEEK, plant.week_ending(found.arrives)))[0]
        assert not sold, "an empty shelf sold something"


def without_its_own(cur, sku):
    """The built world's own disaster out of the size's rows, where the ledger would read them beside the ones made up here. Rolled back with the rest."""
    cur.execute("UPDATE raw.retailer_order_lines SET po_unit_price = po_unit_price + 1 WHERE sku = %s AND po_unit_price = %s", (sku, k.wrong_cost(sku)))
    cur.execute("DELETE FROM raw.promotions WHERE retailer_id = %s AND sku = %s AND start_week = %s", (k.SPROUTS, sku, S.match_from))
    found = [(table, key) for table, key in k.on_amazon_rows(cur, sku) if table != "raw.amazon_buy_box"]
    for table, key in reversed(found):        # a reading names its listing, so the listings go last
        (column, value), = key.items()
        cur.execute(f"DELETE FROM {table} WHERE {column} = %s", (value,))


def test_the_ledger_reads_its_rows_back(conn, monkeypatch):
    with conn.cursor() as cur:
        order, day, sku = one(cur, """SELECT order_id, po_date, sku FROM raw.retailer_orders o JOIN raw.retailer_order_lines l USING (order_id)
            WHERE retailer_id = %s AND po_date BETWEEN %s AND %s AND l.units_current > 0 AND sku IN (
                SELECT l2.sku FROM raw.retailer_orders o2 JOIN raw.retailer_order_lines l2 USING (order_id) WHERE o2.retailer_id = %s
                AND o2.po_date BETWEEN %s AND %s AND l2.units_current > 0)
            AND sku IN (SELECT d.sku FROM raw.scan_data d JOIN raw.stores USING (store_id) WHERE stores.retailer_id = %s AND d.week_ending BETWEEN %s AND %s AND d.units_sold > 0)
            ORDER BY po_date, order_id, sku LIMIT 1""",
                              (k.WALMART, S.ordered_from, S.ordered_from + timedelta(days=30), k.KROGER, S.plant_week - timedelta(days=6), S.plant_week,
                               k.SPROUTS, S.match_from, S.match_from + timedelta(days=13)))      # a match nobody bought at costs nothing, so Sprouts sells the size
        without_its_own(cur, sku)
        cur.execute("UPDATE raw.retailer_order_lines SET po_unit_price = %s WHERE order_id = %s AND sku = %s", (k.wrong_cost(sku), order, sku))
        cur.execute("INSERT INTO raw.retailer_deductions (deduction_id, retailer_id, order_id, deduction_type, amount, deduction_date) VALUES ('RD-T1', %s, %s, %s, 1000, %s)",
                    (k.WALMART, order, k.DEDUCTED_AS, S.deducted))
        cur.execute("""INSERT INTO raw.retailer_disputes (dispute_id, deduction_id, filed_date, evidence_quality, outcome, recovered_amount, labor_hours, disputed_amount)
            VALUES ('RDISP-T1', 'RD-T1', %s, 'weak', 'partial', 100, 1, 1000)""", (S.filed,))
        cur.execute("INSERT INTO raw.promotions (promo_id, sku, retailer_id, start_week, end_week, discount_depth_pct, promo_type, funding_mechanism)"
                    " VALUES ('PROMO-T1', %s, %s, %s, %s, 0.3, 'TPR', 'billback')", (sku, k.SPROUTS, S.match_from, S.match_from + timedelta(days=13)))
        kroger, units = one(cur, """SELECT order_id, units_current FROM raw.retailer_orders JOIN raw.retailer_order_lines USING (order_id) WHERE retailer_id = %s AND sku = %s
            AND po_date BETWEEN %s AND %s AND units_current > 0 ORDER BY 1 LIMIT 1""", (k.KROGER, sku, S.plant_week - timedelta(days=6), S.plant_week))
        cur.execute("""INSERT INTO raw.po_revisions (order_id, sku, revision_number, revision_date, initiated_by, revision_type, units_before, units_after, reason_code,
            days_before_requested_ship) VALUES (%s, %s, 99, %s, 'cinderhaven', 'cut', %s, %s, %s, 1)""", (kroger, sku, S.plant_week, 2 * units, units, k.CUT_REASON))
        shipment = one(cur, "SELECT shipment_id FROM raw.retailer_shipments WHERE order_id = %s", (kroger,))[0]
        cur.execute("UPDATE raw.retailer_shipment_lines SET units_shipped = 0 WHERE shipment_id = %s AND sku = %s", (shipment, sku))
        cur.execute("""SELECT o.created_at, o.subtotal, o.discount_amount, l.quantity, l.unit_price, o.order_id FROM raw.shopify_orders o JOIN raw.shopify_order_lines l
            USING (order_id) WHERE l.sku = %s AND o.created_at BETWEEN %s AND %s ORDER BY o.order_id LIMIT 2""", (sku, S.site_to, k.year_end(S.site_to)))
        site = cur.fetchall()
        lost = [dict(at=at, subtotal=round(sub * 100), discount=round(off * 100), lines=[(sku, q, round(price * 100))]) for at, sub, off, q, price, _ in site]
        cur.execute("SELECT order_id FROM raw.amazon_orders ORDER BY 1 LIMIT 2")
        online = [i for i, in cur.fetchall()]
        cur.execute("INSERT INTO raw.amazon_3p_listings (listing_id, sku, seller_name, listed_date, delisted_date, listed_price) VALUES"
                    " ('LST-T1', %(sku)s, 'Reseller T1', %(day)s, NULL, %(price)s), ('LST-T2', %(sku)s, 'Reseller T2', %(day)s, NULL, %(price)s),"
                    " ('LST-T3', %(sku)s, 'Reseller T3', %(day)s, NULL, 9.99)", dict(sku=sku, day=S.site_from, price=S.match))
        cur.execute("INSERT INTO raw.map_price_monitor (reading_id, sku, reading_date, basis, observed_price, reference_price, listing_id, fired) VALUES"
                    " ('MPR-T1', %(sku)s, '2024-08-17', '3p_vs_dtc', 5.49, 9.99, 'LST-T1', true), ('MPR-T3', %(sku)s, '2024-08-17', '3p_vs_dtc', 9.99, 9.99, 'LST-T3', false)",
                    dict(sku=sku))
        cur.execute("INSERT INTO raw.marketplace_events (event_id, marketplace_account_id, event_date, event_type, sku, notes) VALUES"
                    " ('MKE-T1', 'MKT-AMAZON', %(day)s, 'buy_box_loss', %(sku)s, 'Buy Box lost to listing LST-T2'),"
                    " ('MKE-T3', 'MKT-AMAZON', %(day)s, 'buy_box_loss', %(sku)s, 'Buy Box lost to listing LST-T3')", dict(sku=sku, day=S.site_from))
        weeks = one(cur, "SELECT count(*) FROM raw.amazon_buy_box WHERE sku = %s AND week_ending BETWEEN '2024-08-17' AND '2024-09-07'", (sku,))[0]
        stopped = one(cur, "SELECT cancellation_id, subscription_id FROM raw.shopify_subscription_cancellations ORDER BY 1 LIMIT 1")
        unsent = [dict(at=lost[0]["at"], subtotal=2712, subscription=stopped[1])] * 2                 # made up: two boxes of one subscriber
    monkeypatch.setattr(k, "lost_on_the_site", lambda _cur, _b: (lost, unsent))
    monkeypatch.setattr(k, "lost_on_amazon", lambda _b, _sku: [(i, 1) for i in online])
    monkeypatch.setattr(k, "amazon_margin", lambda *_a: 1.5)
    k.settle_on(k.Settled(sku, 1, (day, 0), S.site_to, (), ()))
    k._CUTS = S.plant_week
    monkeypatch.setattr(k, "_LINES", {kroger: 99})
    k.took_as("RD-T1")
    n, = k.named(conn)
    got = {table: [q for q in n.consequences if q.table == table] for table in {q.table for q in n.consequences}}
    assert [q.key["order_id"] for q in got["raw.shopify_orders"]] == [x[-1] for x in site], "the moved orders are not found by their times"
    assert (got["raw.retailer_deductions"][0].amount, got["raw.retailer_disputes"][0].amount) == (1000, -100)
    assert got["raw.po_revisions"][0].key == {"order_id": kroger, "sku": sku, "revision_number": 99} and got["raw.po_revisions"][0].amount > 0
    rest = [q for q in got["raw.retailer_shipment_lines"]]
    assert [q.key for q in rest] == [{"shipment_id": shipment, "sku": sku}] and rest[0].amount == got["raw.po_revisions"][0].amount, "the short of the rest is not named once"
    boxes = [q for q in got["raw.shopify_subscription_cancellations"] if q.not_in_raw]
    assert [q.key for q in boxes] == [{"cancellation_id": stopped[0]}] * 2 and all(q.amount > 0 and "2712 cents" in q.not_in_raw for q in boxes)
    assert [(q.key, q.amount) for q in got["raw.amazon_orders"]] == [({"order_id": i}, 1.5) for i in online] and len(online) == 2
    assert [q.key for q in got["raw.amazon_3p_listings"]] == [{"listing_id": "LST-T1"}, {"listing_id": "LST-T2"}], "the listings named are not the script's two"
    assert [q.key for q in got["raw.map_price_monitor"]] == [{"reading_id": "MPR-T1"}] and [q.key for q in got["raw.marketplace_events"]] == [{"event_id": "MKE-T1"}]
    assert len(got.get("raw.amazon_buy_box", [])) == weeks, "the weeks the Buy Box was lost are not the script's"
    assert len(got["raw.promotions"]) == 1 and got["raw.promotions"][0].amount > 0
    assert n.error.cost == pytest.approx(sum(q.amount for q in n.consequences))
