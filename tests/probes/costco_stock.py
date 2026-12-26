"""Can Costco's year of deliveries cover its year of sales (U10, ruling 20261225-2130, condition 15)? Its units ordered, shipped, arrived by
the window's end and sold, by size, and the most its clubs have sold ahead of what had arrived, from any week on. Raw only. Nothing is judged."""
from datetime import date, timedelta

END = date(2025, 12, 31)
EARLIER = (0, 21, 30, 45, 60)      # days every delivery is moved ahead, to see how far timing alone goes
ORDERED = """SELECT l.sku, sum(l.units_ordered)::float8, sum(l.units_ordered * l.unit_price)::float8 FROM raw.retailer_orders o
    JOIN raw.retailer_order_lines l USING (order_id) WHERE o.retailer_id = 'RET-COSTCO' GROUP BY 1"""
CAME = """SELECT l.sku, coalesce(s.delivery_date, s.ship_date), sum(l.units_shipped)::float8 FROM raw.retailer_shipments s
    JOIN raw.retailer_shipment_lines l USING (shipment_id) JOIN raw.retailer_orders o USING (order_id) WHERE o.retailer_id = 'RET-COSTCO'
    GROUP BY 1, 2"""
SOLD = """SELECT d.sku, d.week_ending, sum(d.units_sold)::float8 FROM raw.scan_data d JOIN raw.stores s USING (store_id)
    WHERE s.retailer_id = 'RET-COSTCO' GROUP BY 1, 2"""


DAYS = "SELECT min(po_date), max(po_date), count(*) FROM raw.retailer_orders WHERE retailer_id = 'RET-COSTCO'"


def ahead(sold: list, came: list) -> float:
    """The units on hand the clubs would need when they open for sales never to pass arrivals: the most sold to date over arrived to date."""
    worst = total = 0.0
    for week, n in sorted(sold):
        total += n
        worst = max(worst, total - sum(k for day, k in came if day <= week))
    return worst


def measure(cur) -> dict:
    out = {}
    cur.execute(ORDERED)
    ordered = {sku: (units, usd) for sku, units, usd in cur.fetchall()}
    cur.execute(CAME)
    came = cur.fetchall()
    cur.execute(SOLD)
    sold = [r for r in cur.fetchall() if r[1] <= END + timedelta(days=6)]
    for i, sku in enumerate([None, *sorted(ordered)]):
        what = f"size {i}" if i else "both sizes"
        mine = lambda rows: [(d, n) for s, d, n in rows if sku in (None, s)]  # noqa: E731
        took, gone = mine(came), mine(sold)
        out |= {f"{what}: units ordered": sum(u for s, (u, _) in ordered.items() if sku in (None, s)),
                f"{what}: $ ordered": sum(v for s, (_, v) in ordered.items() if sku in (None, s)),
                f"{what}: units shipped": sum(n for _, n in took),
                f"{what}: units arrived by the end": sum(n for d, n in took if d <= END),
                f"{what}: units sold": sum(n for _, n in gone),
                f"{what}: most sold ahead of arrivals": ahead(gone, took)}
        for days in EARLIER:
            moved = [(d - timedelta(days=days), n) for d, n in took]
            out[f"{what}: {days} days earlier, most sold ahead"] = ahead(gone, moved)
            out[f"{what}: {days} days earlier, weeks ahead"] = sum(
                sum(n for w, n in gone if w <= week) > sum(n for d, n in moved if d <= week) for week, _ in gone)
    cur.execute("""SELECT extract(quarter FROM s.ship_date)::int, sum(l.units_shipped * o.unit_price)::float8 FROM raw.retailer_shipments s
        JOIN raw.retailer_shipment_lines l USING (shipment_id) JOIN raw.retailer_orders r USING (order_id)
        JOIN raw.retailer_order_lines o ON o.order_id = r.order_id AND o.sku = l.sku WHERE r.retailer_id = 'RET-COSTCO'
        AND s.ship_date <= '2025-12-31' GROUP BY 1""")
    out |= {f"$ shipped, quarter {q} of 2025": usd for q, usd in cur.fetchall()}
    cur.execute(DAYS)
    [(first, last, orders)] = cur.fetchall()
    out |= {"POs": orders, "first PO, yyyymmdd": int(first.strftime("%Y%m%d")), "last PO, yyyymmdd": int(last.strftime("%Y%m%d"))}
    return {k: round(float(v), 2) for k, v in out.items()}
