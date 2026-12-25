"""What the rule for Walmart's on-time quarters moves (U10 slice 9's sizing, ruling 20261225-2130): on time by year as A5.11 counts it, its
spread by account and month (A5.17), late cancels, and what every order holds. Raw only. Nothing is judged."""
import statistics
from collections import defaultdict

SHIPS = " UNION ALL ".join(f"""SELECT o.{who}, o.po_date, (s.ship_date > o.requested_ship_date)::int FROM raw.{c}_shipments s
    JOIN raw.{c}_orders o USING (order_id)""" for c, who in (("retailer", "retailer_id"), ("distributor", "distributor_id")))
CANCELS = """SELECT extract(year FROM o.po_date)::int, count(DISTINCT o.order_id), coalesce(sum(l.units_originally_requested * l.unit_price), 0)::float8
    FROM raw.po_revisions r JOIN raw.retailer_orders o ON o.order_id = r.order_id JOIN raw.retailer_order_lines l ON l.order_id = o.order_id
    WHERE r.reason_code = 'late_cancel' AND r.revision_type = 'cancel_order' AND o.retailer_id = 'RET-WALMART' GROUP BY 1"""
UNITS = "SELECT count(*), coalesce(sum(units_ordered), 0)::bigint, md5(string_agg(order_id || sku || units_ordered, ',' ORDER BY order_id, sku)) FROM raw.{}_order_lines l JOIN raw.{}_orders o USING (order_id) WHERE {}"


def measure(cur) -> dict:
    out, month = {}, defaultdict(list)
    cur.execute(SHIPS)
    for who, day, late in cur.fetchall():
        month[who, day.year, day.month].append(1 - late)
    for y in (2023, 2024, 2025):
        mine = {k: v for k, v in month.items() if k[1] == y}
        every = [x for v in mine.values() for x in v]
        out[f"on time {y}, every account, %"] = 100 * sum(every) / len(every)
        walmart = [x for k, v in mine.items() if k[0] == "RET-WALMART" for x in v]
        out[f"on time {y}, Walmart, %"] = 100 * sum(walmart) / len(walmart)
        out[f"on time {y}, spread by account and month, points"] = statistics.pstdev(100 * sum(v) / len(v) for v in mine.values())
        out |= {f"Walmart late cancels {y}, orders": 0, f"Walmart late cancels {y}, $": 0}
    cur.execute(CANCELS)
    for y, n, dollars in cur.fetchall():
        out |= {f"Walmart late cancels {y}, orders": n, f"Walmart late cancels {y}, $": dollars}
    for name, c, where in (("Walmart", "retailer", "o.retailer_id = 'RET-WALMART'"), ("other retailers", "retailer", "o.retailer_id <> 'RET-WALMART'"),
                           ("distributors", "distributor", "true")):
        cur.execute(UNITS.format(c, c, where))
        lines, units, digest = cur.fetchone()
        out |= {f"{name}, lines": lines, f"{name}, units": units, f"{name}, fingerprint": int(digest[:8], 16)}
    return {k: round(float(v), 4) for k, v in out.items()}
