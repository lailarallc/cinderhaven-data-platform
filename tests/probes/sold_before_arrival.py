"""Do stores sell what has not reached them (U10, ruling 20261225-2130 conditions 15 and 16)? Every retailer and distributor and every size it
buys inside the window: its first scan week against its first arrival, and all it has sold against all that has arrived, week by week.
Raw only. Nothing is judged."""
from collections import defaultdict
from datetime import date, timedelta

ARRIVED = """
    SELECT o.retailer_id, l.sku, coalesce(s.delivery_date, s.ship_date), sum(l.units_shipped)::float8 FROM raw.retailer_shipments s
    JOIN raw.retailer_shipment_lines l USING (shipment_id) JOIN raw.retailer_orders o USING (order_id) GROUP BY 1, 2, 3 UNION ALL
    SELECT o.distributor_id, l.sku, coalesce(s.delivery_date, s.ship_date), sum(l.units_shipped)::float8 FROM raw.distributor_shipments s
    JOIN raw.distributor_shipment_lines l USING (shipment_id) JOIN raw.distributor_orders o USING (order_id) GROUP BY 1, 2, 3"""
SOLD = """SELECT coalesce(s.retailer_id, s.distributor_id), d.sku, d.week_ending, sum(d.units_sold)::float8 FROM raw.scan_data d
    JOIN raw.stores s USING (store_id) GROUP BY 1, 2, 3 HAVING sum(d.units_sold) > 0"""
WEEK = timedelta(days=6)


def ahead(sold: list, came: list) -> tuple[int, float, float, int]:
    """(days from the first sale week's start to the first arrival, units sold before it, the most sold to date over arrived to date, weeks
    in which it was over). `sold` [(week ending, units)], `came` [(day, units)]: one account's of one size."""
    sold, came = sorted(sold), sorted((d, n) for d, n in came if n)
    if not came:
        return 9999, sum(n for _, n in sold), sum(n for _, n in sold), len(sold)
    first, out, worst, over = came[0][0], 0.0, 0.0, 0
    before = sum(n for w, n in sold if w < first)
    for w, n in sold:
        out += n
        gap = out - sum(k for d, k in came if d <= w)
        worst, over = max(worst, gap), over + (gap > 0)
    return (first - (sold[0][0] - WEEK)).days, before, worst, over


def measure(cur) -> dict:
    from seed_config import ALL_PRODUCTS, WINDOW_START
    listed = {p["sku"]: p["available_from"] for p in ALL_PRODUCTS}
    cur.execute(ARRIVED)
    came = defaultdict(list)
    for a, sku, day, n in cur.fetchall():
        came[a, sku].append((day, n))
    cur.execute(SOLD)
    sold = defaultdict(list)
    for a, sku, week, n in cur.fetchall():
        sold[a, sku].append((week, n))
    out, starts = defaultdict(float), defaultdict(lambda: date.max)
    for (a, _), weeks in sold.items():
        starts[a] = min(starts[a], min(w for w, _ in weeks))
    for (a, sku), weeks in sold.items():
        start = min(w for w, _ in weeks)
        # a pair on the shelf when the window opens was stocked before it: nothing shows that stock, so it is counted apart
        kind = ("open at the window's start" if start <= WINDOW_START + timedelta(days=14) else "an account's own first weeks"
                if start == starts[a] else "a launch" if listed[sku] > WINDOW_START else "a later listing")
        days, before, _worst, over = ahead(weeks, came[a, sku])
        name = f"{a}, {kind}"
        out[f"{name}: sizes"] += 1
        out[f"{name}: sizes sold before any arrived"] += before > 0
        out[f"{name}: units sold before any arrived"] += before
        out[f"{name}: units sold in all"] += sum(n for _, n in weeks)
        out[f"{name}: size-weeks sold to date over arrived"] += over
        out[f"{name}: size-weeks"] += len(weeks)
        out[f"{name}: longest wait, days"] = max(out[f"{name}: longest wait, days"], days)
    return {k: round(float(v), 2) for k, v in out.items()}
