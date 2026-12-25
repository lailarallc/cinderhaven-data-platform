"""Seed generator for the DTC (Shopify) pipeline.

Tables generated:
  - shopify_subscriptions, shopify_subscription_cancellations, shopify_orders and shopify_order_lines (planned in seed_own_site.py)
  - shopify_transactions, shopify_payouts, shopify_refunds and shopify_chargebacks (planned in seed_own_site_after.py)

Requires seed_shared.py to have been run first: it reads the products and the doors.

Usage:
    python generation/seed_dtc.py
"""
from __future__ import annotations

import io
import psycopg2
from dataclasses import replace
from datetime import date, datetime, timedelta

from collections import defaultdict

import realism_bundle
import seed_error_injection as injection
import seed_marketplace
import seed_own_site
import seed_own_site_after
import seed_case_pack
import seed_price_inversion
from seed_config import ALL_SKUS, DATABASE_URL, LAUNCH_SKUS, WINDOW_END, init_rng
from seed_ladder import CENTS

PAYOUT_SEED = 988                        # when each payout lands: its own stream
DISPUTE_STREAM = "card_dispute"
#: A lost dispute costs its order's total, as the row says. The bank's $15 fee is in no raw row and is owed, so it is not here
LOST_SQL = """SELECT c.chargeback_id, c.order_id, c.reason, o.created_at::date, c.chargeback_date::date, c.chargeback_amount
    FROM raw.shopify_chargebacks c JOIN raw.shopify_orders o USING (order_id) WHERE c.outcome = 'lost' ORDER BY 1"""


def copy_rows(cur, table: str, columns: list[str], rows: list[tuple]):
    buf = io.StringIO()
    for row in rows:
        line = "\t".join("\\N" if v is None else str(v) for v in row)
        buf.write(line + "\n")
    buf.seek(0)
    cols = ", ".join(columns)
    sql = f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT text, NULL '\\N')"
    cur.copy_expert(sql, buf)


def dollars(c: int) -> str:
    return f"{c / CENTS:.2f}"


def orders_and_lines(planned):
    """seed_own_site's orders as this pipeline's rows. Every one is settled and shipped, and none collects sales tax (A8.19:
    registered in no state; ruling 20261220-0005)."""
    orders, lines = [], []
    names = {p["sku"]: p["product_name"] for p in ALL_SKUS + LAUNCH_SKUS}
    for o in planned:
        orders.append((
            o["order_id"], o["number"], str(o["at"]), o["email"], o["state"], o["status"], "fulfilled",
            dollars(o["subtotal"]), dollars(o["shipping"]), dollars(0), dollars(o["total"]),
            o["code"], dollars(o["discount"]), o["subscription"], dollars(o["shipped"]),
        ))
        lines += [(o["order_id"], sku, names[sku], q, dollars(price), dollars(q * price)) for sku, q, price in o["lines"]]
    return orders, lines


def transactions(planned):
    """One card payment an order. A8.11's fee is the only fee a row registers, so platform_fee is 0."""
    return [(f"TXN-{i:07d}", o["order_id"], str(o["at"]), dollars(o["total"]), dollars(o["fee"]), dollars(0),
             dollars(o["total"] - o["fee"]), "shopify_payments", o["card"]) for i, o in enumerate(planned, 1)]


def generate_payouts(transactions):
    """Bi-weekly payouts grouping transactions. The days are drawn afresh each time, so orders left out later move no payout's day."""
    rng = init_rng(PAYOUT_SEED)
    by_period = defaultdict(list)
    for txn in transactions:
        txn_date = datetime.fromisoformat(txn[2]).date()
        period_start = txn_date - timedelta(days=txn_date.weekday())
        bi_week = period_start - timedelta(days=period_start.day % 14)
        by_period[bi_week].append(txn)

    payouts = []
    payout_num = 0
    for period, period_txns in sorted(by_period.items()):
        payout_num += 1
        gross = sum(float(t[3]) for t in period_txns)
        fees = sum(float(t[4]) for t in period_txns)
        net = round(gross - fees, 2)
        payout_date = period + timedelta(days=rng.randint(14, 18))
        if payout_date > WINDOW_END:
            payout_date = WINDOW_END

        payouts.append((
            f"PO-{payout_num:05d}", str(payout_date),
            round(gross, 2), round(fees, 2), round(net, 2), "paid",
        ))
    return payouts


def lost_disputes(rows) -> list[injection.Named]:
    """The ledger's errors behind LOST_SQL's rows, all four reasons (owner, 2026-12-24). The bank's notice is the finding, so A6.07, A6.09, A6.10 and
    A6.30 divide none of them; `lag` is a word the frame asks for and nothing here reads. One disputed after the ledger's last day is not in it."""
    return [injection.Named(injection.Error(
                DISPUTE_STREAM, ordered, "dtc_customer", DISPUTE_STREAM, "shopify_order", order, float(amount), DISPUTE_STREAM, "pricing",
                "cinderhaven", actor_detail=reason, always_found=told, announced=True),
                (injection.Consequence("raw.shopify_chargebacks", {"chargeback_id": number}, float(amount)),))
            for number, order, reason, ordered, told, amount in rows if told <= injection.LEDGER_END]


def named_disputes(conn) -> list[injection.Named]:
    with conn.cursor() as cur:
        cur.execute(LOST_SQL)
        return lost_disputes(cur.fetchall())


def settle_disputes(_conn, drawn):
    """Lost, and told by the bank for the customer: A6.30's word for them is `consumer`. A customer is no defect that strikes again."""
    return [(replace(fate, detected_by="consumer", resolution="disputed_lost", recurs_on=None), n.consequences) for n, fate in drawn]


DOORS_SQL = ("SELECT s.retailer_id, s.state, min(d.authorized_date) FROM raw.distribution_log d "
             "JOIN raw.stores s USING (store_id) GROUP BY 1, 2 ORDER BY 1, 2")


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()


    print("\nGenerating Shopify orders and lines...")
    bundle = realism_bundle.load()
    cur.execute(DOORS_SQL)
    site = seed_case_pack.own_site(seed_own_site.plan(bundle, cur.fetchall()))        # disaster 1, off: orders that land later, before any draw on them
    planned = site["orders"]
    after = seed_own_site_after.plan(bundle, planned)
    if seed_price_inversion.active():             # disaster 2, off: nothing the plan drew moves but the order numbers after its first order
        planned = seed_price_inversion.own_site(bundle, planned)
    orders, lines = orders_and_lines(planned)
    txns = transactions(planned)
    for table, columns, rows in (
            ("subscriptions", seed_own_site.SUBSCRIPTION_COLUMNS, site["subscriptions"]),
            ("subscription_cancellations", seed_own_site.CANCELLATION_COLUMNS, site["cancellations"]),
            ("orders", ["order_id", "order_number", "created_at", "email", "ship_to_state", "financial_status",
                        "fulfillment_status", "subtotal", "shipping_cost", "total_tax", "total", "discount_code",
                        "discount_amount", "subscription_id", "fulfillment_cost"], orders),
            ("order_lines", ["order_id", "sku", "product_name", "quantity", "unit_price", "line_total"], lines),
            ("transactions", ["transaction_id", "order_id", "transaction_date", "order_amount", "processing_fee",
                              "platform_fee", "net_amount", "gateway", "card_brand"], txns),
            ("payouts", ["payout_id", "payout_date", "gross_amount", "fees_amount", "net_amount", "status"],
             generate_payouts(txns)),
            ("refunds", ["refund_id", "order_id", "refund_date", "refund_amount", "reason"],
             [(f"REF-{i:05d}", r["order"]["order_id"], str(r["at"]), dollars(r["cents"]), r["reason"])
              for i, r in enumerate(after["refunds"], 1)]),
            ("chargebacks", ["chargeback_id", "order_id", "chargeback_date", "chargeback_amount", "reason", "outcome"],
             [(f"CB-{i:05d}", c["order"]["order_id"], str(c["day"]), dollars(c["order"]["total"]), c["reason"], c["outcome"])
              for i, c in enumerate(after["disputes"], 1)])):
        copy_rows(cur, f"raw.shopify_{table}", columns, rows)
        print(f"  shopify_{table}: {len(rows)} rows")

    print("Generating Amazon's orders and fees...")
    for table, rows in seed_marketplace.plan(bundle).items():
        copy_rows(cur, table, seed_marketplace.COLUMNS[table], rows)
        print(f"  {table}: {len(rows)} rows")

    conn.commit()
    print("\nDTC pipeline committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
