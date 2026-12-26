"""One number an account that changes when any of its orders does (ruling 20261226-0015, condition 3): to set two versions side by side. Its orders as
planned (day, size, units first asked, price), and as they stand after every change. Order numbers are left out: they run on across accounts.
Raw only. Nothing is judged."""
import hashlib

LINES = """SELECT o.retailer_id, o.po_date, l.sku, l.units_originally_requested, l.units_current, l.unit_price FROM raw.retailer_orders o
    JOIN raw.retailer_order_lines l USING (order_id) UNION ALL
    SELECT o.distributor_id, o.po_date, l.sku, l.units_originally_requested, l.units_current, l.unit_price FROM raw.distributor_orders o
    JOIN raw.distributor_order_lines l USING (order_id)"""
SCANS = "SELECT count(*), sum(hashtext(d::text)::bigint) FROM raw.scan_data d"
DIGITS = 12         # hex digits kept: a float holds them exactly


def fingerprints(rows: list) -> dict:
    seen = {}
    for account, day, sku, asked, stands, price in rows:
        seen.setdefault((account, "planned"), []).append((str(day), sku, int(asked), str(price)))
        seen.setdefault((account, "as they stand"), []).append((str(day), sku, int(stands), str(price)))
    return {f"{a} {what}": float(int(hashlib.sha256(repr(sorted(v)).encode()).hexdigest()[:DIGITS], 16)) for (a, what), v in seen.items()}


def measure(cur) -> dict:
    cur.execute(LINES)
    out = fingerprints(cur.fetchall())
    cur.execute(SCANS)
    [(n, total)] = cur.fetchall()
    return out | {"store sales, rows": float(n), "store sales, sum of row hashes": float(total)}
