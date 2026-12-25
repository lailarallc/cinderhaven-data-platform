"""What A10.07's hold would cut in the worlds as they are built (U10, the co-packer hold; ruling 20261225-0130, condition 1). A held run
lands the week after the release plus A5.29's lead. Until then a size ships what was made before the hold: what online will take is kept
back, then the week's wholesale lines are served, the largest account first (A5.26). A drawn stockout week inside the window is read as
refused, so its lines ask for their units too. Nothing is written, nothing is judged."""
from collections import defaultdict
from datetime import date, timedelta

LINES = """
    WITH shipped AS (SELECT order_id, sku, sum(units)::float8 AS units FROM costing.fct_lot_shipments GROUP BY 1, 2),
    line AS (SELECT o.retailer_id AS account, 0 AS small, o.order_id, o.po_date, l.sku, l.units_current, l.units_originally_requested, l.unit_price
             FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id)
             UNION ALL SELECT o.distributor_id, 0, o.order_id, o.po_date, l.sku, l.units_current, l.units_originally_requested, l.unit_price
             FROM raw.distributor_order_lines l JOIN raw.distributor_orders o USING (order_id)
             UNION ALL SELECT 'small accounts', 1, o.order_id, o.po_date, l.sku, l.units_current, l.units_originally_requested, l.unit_price
             FROM raw.small_account_order_lines l JOIN raw.small_account_orders o USING (order_id))
    SELECT account, small, order_id, po_date, sku, units_current::float8, unit_price::float8, coalesce(s.units, 0)
    FROM line LEFT JOIN shipped s USING (order_id, sku) WHERE po_date BETWEEN %s AND %s AND units_current > 0"""
ASKED = """SELECT y, sum(u)::float8, sum(d)::float8 FROM (
    SELECT extract(year FROM o.po_date)::int AS y, l.units_originally_requested AS u, l.units_current * l.unit_price AS d
    FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id)
    UNION ALL SELECT extract(year FROM o.po_date)::int, l.units_originally_requested, l.units_current * l.unit_price
    FROM raw.distributor_order_lines l JOIN raw.distributor_orders o USING (order_id)
    UNION ALL SELECT extract(year FROM o.po_date)::int, l.units_originally_requested, l.units_current * l.unit_price
    FROM raw.small_account_order_lines l JOIN raw.small_account_orders o USING (order_id)) x GROUP BY 1"""
RANK = """SELECT account, sum(d) FROM (
    SELECT o.retailer_id AS account, l.units_current * l.unit_price AS d
    FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id) WHERE extract(year FROM o.po_date) = 2024
    UNION ALL SELECT o.distributor_id, l.units_current * l.unit_price
    FROM raw.distributor_order_lines l JOIN raw.distributor_orders o USING (order_id) WHERE extract(year FROM o.po_date) = 2024) x GROUP BY 1"""
STOCK = """SELECT r.sku, sum(r.units_produced)::float8 - coalesce((SELECT sum(units) FROM costing.fct_lot_shipments s
           WHERE s.sku = r.sku AND s.sold_on < %s), 0)::float8 FROM costing.fct_production_runs r WHERE r.completed_date < %s GROUP BY r.sku"""
ONLINE = """SELECT sku, sold_on, sum(units)::float8 FROM costing.fct_lot_shipments WHERE channel IN ('dtc', 'amazon')
            AND sold_on BETWEEN %s AND %s GROUP BY 1, 2"""
DRAWN = """SELECT extract(year FROM revision_date)::int, sum(units_before - units_after)::float8,
                  sum(units_before - units_after) FILTER (WHERE sku = ANY(%s) AND revision_date BETWEEN %s AND %s)::float8,
                  count(*) FILTER (WHERE sku IS NULL)
           FROM raw.po_revisions WHERE reason_code = 'allocation_shortage' AND initiated_by = 'cinderhaven' GROUP BY 1"""


def saturday(d: date) -> date:
    return d + timedelta(days=(5 - d.weekday()) % 7)


def cuts(lines, online, stock: dict, rank: dict, sizes, until: date) -> tuple[list, float]:
    """([(po date, account, units cut, price)], online units that find nothing) for `sizes`, up to the week a held run is received."""
    out, bare = [], 0.0
    by_week = defaultdict(list)
    for account, small, order, day, sku, units, price, _sent in lines:
        if sku in sizes and day <= until:
            by_week[sku, saturday(day)].append((small, -rank.get(account, 0.0), day, order, account, units, price))
    web = defaultdict(float)
    for sku, day, units in online:
        if sku in sizes and day <= until:
            web[sku] += units
    left = {}
    for sku in sizes:
        left[sku] = max(0.0, stock.get(sku, 0.0) - web[sku])
        bare += max(0.0, web[sku] - stock.get(sku, 0.0))
    for sku, week in sorted(by_week, key=lambda k: (k[1], k[0])):
        for _s, _r, day, _o, account, units, price in sorted(by_week[sku, week]):
            served = min(units, left[sku])
            left[sku] -= served
            if served < units:
                out.append((day, account, units - served, price))
    return out, bare


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing
    from seed_config import ALL_PRODUCTS
    windows = seed_costing.slip_windows(realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS})
    held = set(windows)
    hold, back = min(on for on, _ in windows.values()), max(off for _, off in windows.values())
    release = back - timedelta(weeks=seed_costing.A529_LEAD_WEEKS["co"])
    until = saturday(back)

    def read(sql, *a):
        cur.execute(sql, a)
        return cur.fetchall()
    lines, online = read(LINES, hold, until), read(ONLINE, hold, until)
    stock, rank = dict(read(STOCK, hold, hold)), {k: float(v) for k, v in read(RANK)}
    asked = {y: (u, d) for y, u, d in read(ASKED)}
    got, bare = cuts(lines, online, stock, rank, held, until)
    out = {"online units with nothing to ship": bare}
    for y in (2024, 2025):
        units, dollars = (sum(f(c) for c in got if c[0].year == y) for f in (lambda c: c[2], lambda c: c[2] * c[3]))
        out |= {f"{y} wholesale cut $K": dollars / 1000, f"{y} cut, % of wholesale units first asked for": 100 * units / asked[y][0],
                f"{y} cut, % of wholesale invoiced $": 100 * dollars / asked[y][1]}
    out["cut, share falling on the three largest accounts, %"] = 100 * sum(c[2] for c in got if c[1] in sorted(rank, key=rank.get)[-3:]) / max(
        1.0, sum(c[2] for c in got))
    out["accounts cut"] = len({c[1] for c in got})
    out["co-packed units a drawn stockout already shorts in the window"] = sum(u - s for _a, _s, _o, _d, k, u, _p, s in lines if k in held)
    sold = defaultdict(float)
    for sku, _day, units in online:
        sold[sku] += units
    share = [100 * sold[k] / stock[k] for k in held if stock.get(k, 0) > 0]
    out |= {"online in the window, % of a size's stock at the hold": sum(share) / len(share), "the same, highest size": max(share),
            "co-packed sizes over A5.27's 10%": sum(x > 10 for x in share)}
    whole = 0
    for y, units, inside, orders in read(DRAWN, list(held), hold, until):       # a last revision may fall in 2026
        whole += orders
        if y in (2024, 2025):
            out |= {f"{y} drawn allocation_shortage, % of units first asked for": 100 * (units or 0) / asked[y][0]}
            out["drawn allocation_shortage, co-packed, in the window, units"] = out.get(
                "drawn allocation_shortage, co-packed, in the window, units", 0.0) + (inside or 0.0)
    out["drawn allocation_shortage rows on a whole order, all years"] = whole
    in_house = {p["sku"] for p in ALL_PRODUCTS} - held
    for weeks in (2, 3):
        c, _ = cuts(lines, online, stock, rank, in_house, saturday(release + timedelta(weeks=weeks)))
        out[f"in-house sizes held {weeks} weeks, cut $K"] = sum(x[2] * x[3] for x in c) / 1000
    return {k: round(float(v), 3) for k, v in out.items()}
