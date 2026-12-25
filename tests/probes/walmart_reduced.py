"""What A10.03's reduced orders at Walmart would take off 2025 wholesale, sized before anyone decides to build them (ruling 20261225-2130, question 1):
25% of one or two sizes' orders for one quarter of 2025. Which sizes is not registered, so the slowest, the middle and the best sellers are all
printed. Raw only. Nothing is judged."""
from collections import defaultdict

CUT = 0.25      # A5.04's median cut, the depth A10.03 reads
SQL = """SELECT extract(quarter FROM o.requested_ship_date)::int, l.sku, sum(s.units_shipped * l.unit_price)::float8
    FROM raw.retailer_orders o JOIN raw.retailer_shipments h USING (order_id) JOIN raw.retailer_shipment_lines s USING (shipment_id)
    JOIN raw.retailer_order_lines l ON l.order_id = o.order_id AND l.sku = s.sku
    WHERE o.retailer_id = 'RET-WALMART' AND extract(year FROM o.requested_ship_date) = 2025 GROUP BY 1, 2"""


def sized(rows) -> dict:
    """{reading: dollars}, from (quarter, size, dollars shipped)."""
    quarters, out = defaultdict(list), {}
    for q, _sku, usd in rows:
        quarters[q].append(usd)
    for q, usd in sorted(quarters.items()):
        usd, mid = sorted(usd), len(usd) // 2
        picks = {"slowest 1": usd[:1], "slowest 2": usd[:2], "middle 2": usd[mid - 1:mid + 1], "best 1": usd[-1:], "best 2": usd[-2:]}
        out |= {f"Q{q} 2025, {what}, $ off": round(CUT * sum(v), 2) for what, v in picks.items()}
        out[f"Q{q} 2025, Walmart sizes shipped"] = float(len(usd))
    return out


def measure(cur) -> dict:
    cur.execute(SQL)
    return sized(cur.fetchall())
