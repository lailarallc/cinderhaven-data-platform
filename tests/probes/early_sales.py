"""How much do stores sell before a size's first delivery to its account (owner, 2026-12-27: units and dollars a year, on 30 datasets)? Raw only. Nothing is
judged and the build is not changed. A size already on an account's shelf when the window opens was stocked before it, so it is not counted. Dollars are the
stores' own sales. A size that sells and never has a delivery is counted whole and named apart."""
from collections import defaultdict
from datetime import date, timedelta

ARRIVED = """
    SELECT o.retailer_id, l.sku, min(coalesce(s.delivery_date, s.ship_date)) FROM raw.retailer_shipments s
    JOIN raw.retailer_shipment_lines l USING (shipment_id) JOIN raw.retailer_orders o USING (order_id) WHERE l.units_shipped > 0 GROUP BY 1, 2 UNION ALL
    SELECT o.distributor_id, l.sku, min(coalesce(s.delivery_date, s.ship_date)) FROM raw.distributor_shipments s
    JOIN raw.distributor_shipment_lines l USING (shipment_id) JOIN raw.distributor_orders o USING (order_id) WHERE l.units_shipped > 0 GROUP BY 1, 2"""
SOLD = """SELECT coalesce(s.retailer_id, s.distributor_id), d.sku, d.week_ending, sum(d.units_sold)::float8, sum(d.dollars_sold)::float8
    FROM raw.scan_data d JOIN raw.stores s USING (store_id) GROUP BY 1, 2, 3 HAVING sum(d.units_sold) > 0"""


def count(sold: list, first: dict, opens: date) -> dict:
    """`sold` [(account, sku, week ending, units, dollars)], `first` {(account, sku): the day its first units came}. A week counts when it ends before that day."""
    start: dict = {}
    for a, sku, week, _u, _d in sold:
        start[a, sku] = min(start.get((a, sku), week), week)
    out = defaultdict(float)
    for a, sku, week, u, d in sold:
        out[f"{week.year}: units, all"] += u
        out[f"{week.year}: dollars, all"] += d
        if start[a, sku] <= opens + timedelta(days=14):
            continue
        came = first.get((a, sku))
        if came is None or week < came:
            what = "never delivered" if came is None else "early"
            for key, n in (("units", u), ("dollars", d)):
                out[f"{week.year}: {key}, {what}"] += n
                out[f"{a}: {key}, {what}"] += n
    pairs = [k for k, w in start.items() if w > opens + timedelta(days=14)]
    out["sizes put on a shelf in the window"] = len(pairs)
    out["of them, sold before their first delivery"] = sum(first.get(k) is None or start[k] < first[k] for k in pairs)
    return dict(out)


def planted() -> None:
    """A size that sells 5 units a week before its first delivery must be counted, and the same size delivered in time must not."""
    opens, week = date(2023, 1, 1), date(2024, 3, 9)
    row = [("A", "x", week, 5.0, 10.0), ("A", "x", week + timedelta(days=7), 7.0, 14.0)]
    late, fine = count(row, {("A", "x"): date(2024, 3, 10)}, opens), count(row, {("A", "x"): date(2024, 3, 1)}, opens)
    if (late.get("2024: units, early"), late.get("2024: dollars, early"), fine.get("2024: units, early")) != (5.0, 10.0, None):
        raise RuntimeError("the planted early sale is not counted")


def measure(cur) -> dict:
    from seed_config import WINDOW_START
    planted()
    cur.execute(ARRIVED)
    first = {(a, sku): day for a, sku, day in cur.fetchall()}
    cur.execute(SOLD)
    return {k: round(float(v), 2) for k, v in count(cur.fetchall(), first, WINDOW_START).items()}
