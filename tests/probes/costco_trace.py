"""Why Costco's clubs sell a size ahead of its arrivals (ruling 20261226-0015's addendum): each size's fill, its orders beside what shipped and when
it came, the weeks it is ahead, and the plant's first runs of it. Raw and costing only. Nothing is judged."""
from datetime import timedelta

from probes.costco_stock import CAME, END, SOLD

LINES = """SELECT l.sku, o.po_date, o.requested_ship_date, l.units_originally_requested::float8, l.units_ordered::float8, coalesce(sum(s.units_shipped), 0)::float8,
        min(h.ship_date), min(h.delivery_date) FROM raw.retailer_orders o JOIN raw.retailer_order_lines l USING (order_id)
    LEFT JOIN raw.retailer_shipments h USING (order_id) LEFT JOIN raw.retailer_shipment_lines s ON s.shipment_id = h.shipment_id AND s.sku = l.sku
    WHERE o.retailer_id = 'RET-COSTCO' GROUP BY o.order_id, l.sku, o.po_date, o.requested_ship_date, l.units_originally_requested, l.units_ordered
    ORDER BY 1, 2"""
RUNS = "SELECT sku, completed_date, units_produced::float8 FROM costing.fct_production_runs WHERE sku = ANY(%s) ORDER BY 1, 2"


def day(d) -> float:
    return float(d.strftime("%Y%m%d")) if d else 0.0


def measure(cur) -> dict:
    cur.execute(LINES)
    lines, out = cur.fetchall(), {}
    cur.execute(CAME)
    came = cur.fetchall()
    cur.execute(SOLD)
    sold = sorted((r for r in cur.fetchall() if r[1] <= END + timedelta(days=6)), key=lambda r: r[1])
    skus = sorted({r[0] for r in lines})
    cur.execute(RUNS, (skus,))
    runs = cur.fetchall()
    for i, sku in enumerate(skus, 1):
        mine = [r for r in lines if r[0] == sku]
        asked, ordered, shipped = (sum(r[k] for r in mine) for k in (3, 4, 5))
        out |= {f"size {i}: asked": asked, f"size {i}: ordered": ordered, f"size {i}: shipped": shipped, f"size {i}: fill, %": 100 * shipped / ordered}
        for n, r in enumerate(mine, 1):
            out |= {f"size {i} line {n:02d}, {w}": v for w, v in zip(("PO", "ship by", "asked", "ordered", "shipped", "left", "arrived"),
                                                                 (day(r[1]), day(r[2]), *r[3:6], day(r[6]), day(r[7])))}
        total = 0.0
        for _, week, n in (r for r in sold if r[0] == sku):
            total += n
            out[f"size {i} week {week:%Y%m%d}, in hand"] = sum(k for s, d, k in came if s == sku and d <= week) - total
        for n, (_, done, units) in enumerate((r for r in runs if r[0] == sku), 1):
            out |= {f"size {i} run {n:02d}, done": day(done), f"size {i} run {n:02d}, units": units}
    return {k: round(float(v), 1) for k, v in out.items()}
