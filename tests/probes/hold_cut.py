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


WEB_LINES = """
    SELECT o.created_at::date AS day, 'own site' AS channel, o.order_id, l.sku, l.quantity::float8, l.unit_price::float8
    FROM raw.shopify_order_lines l JOIN raw.shopify_orders o USING (order_id) WHERE o.created_at::date BETWEEN %s AND %s
    UNION ALL SELECT o.order_date, 'amazon', o.order_id, l.sku, l.quantity::float8, l.unit_price::float8
    FROM raw.amazon_order_lines l JOIN raw.amazon_orders o USING (order_id) WHERE o.order_date BETWEEN %s AND %s"""


def swapped(lines, stock: dict, family: dict, sizes) -> tuple[dict, list, list]:
    """One pass in order-date order: ({size: units online takes}, lines that take another flavour of their size, lines that find none).
    `family` {size: what it may be swapped for, in SKU order}. A line is (day, channel, order, size, units, price)."""
    left, took, moved, bare = dict(stock), defaultdict(float), [], []
    inside = defaultdict(set)
    for x in lines:
        inside[x[2]].add(x[3])
    for x in sorted(lines, key=lambda x: (x[0], x[2], x[3])):
        day, _channel, order, sku, units, _price = x
        if sku not in sizes:
            continue
        got = next((k for k in [sku, *(k for k in family.get(sku, ()) if k not in inside[order])] if left.get(k, 0.0) >= units), None)
        if got is None:
            bare.append(x)
            continue
        left[got] -= units
        took[got] += units
        if got != sku:
            inside[order].add(got)
            moved.append(x)
    return took, moved, bare


def saturday(d: date) -> date:
    return d + timedelta(days=(5 - d.weekday()) % 7)


def cuts(lines, online, stock: dict, rank: dict, sizes, until: date, web=None) -> tuple[list, float]:
    """([(po date, account, units cut, price)], online units that find nothing) for `sizes`, up to the week a held run is received."""
    out, bare = [], 0.0
    by_week = defaultdict(list)
    for account, small, order, day, sku, units, price, _sent in lines:
        if sku in sizes and day <= until:
            by_week[sku, saturday(day)].append((small, -rank.get(account, 0.0), day, order, account, units, price))
    if web is None:
        web = defaultdict(float)
        for sku, day, units in online:
            if sku in sizes and day <= until:
                web[sku] += units
    left = {}
    for sku in sizes:
        left[sku] = max(0.0, stock.get(sku, 0.0) - web.get(sku, 0.0))
        bare += max(0.0, web.get(sku, 0.0) - stock.get(sku, 0.0))
    for sku, week in sorted(by_week, key=lambda k: (k[1], k[0])):
        for _s, _r, day, _o, account, units, price in sorted(by_week[sku, week]):
            served = min(units, left[sku])
            left[sku] -= served
            if served < units:
                out.append((day, account, units - served, price))
    return out, bare


def built_step(cur) -> dict:
    """The same worlds read by the built step itself (seed_plant_calendar.settle_hold), nothing written: it must agree with the sizing."""
    import realism_bundle
    import seed_costing
    import seed_plant_calendar as cal
    import seed_plant_hold as ph
    from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS
    conn, bundle, products = cur.connection, realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
    line, least = {s: p["product_line"] for s, p in products.items()}, {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
    orders = cal.accounts_of(conn)
    sales, scan_weeks, slug = cal.read(conn, tuple([o for _, o in orders[c]] for c in ph.WHOLESALE))
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    hold = ph.window(seed_costing.slip_windows(bundle, products))
    own = conn.cursor()
    own.execute(cal.ONLINE_LINES, dict(a=hold.first - timedelta(days=6), b=hold.last))
    web = own.fetchall()
    _before, bare = cal.settle_hold(orders, web, sales, weeks, slug, line, least, hold, ph.ranks(bundle), cal.seed_small_accounts._fits)
    family = ph.families({s for s in hold.slip if s in sales})
    out = {"built: online units with no size to take": sum(x[4] for x in bare),
           "built: of those, the size's launch falls in the window": sum(x[4] for x in bare if hold.first <= products[x[3]]["available_from"]),
           "built: of those, the size has no sibling": sum(x[4] for x in bare if x[3] in family and not family[x[3]]),
           "built: cut units no later PO takes": sum(x[3] for x in hold.lost)}
    price = {}
    for table, orders_of in (("shopify", "raw.shopify_order_lines"), ("amazon", "raw.amazon_order_lines")):
        own.execute(f"SELECT order_id, sku, unit_price::float8 FROM {orders_of}")
        price |= {(oid, sku): p for oid, sku, p in own.fetchall()}
    for ch in ("dtc", "amazon"):
        for y in (2024, 2025):
            out[f"built: online with no size to take, {ch}, {y}, $K"] = sum(
                x[4] * price[x[2], x[3]] for x in bare if x[1] == ch and x[0].year == y) / 1000
    at_price = lambda c, at, s: next(x.price for x in orders[c][at][1].lines if x.sku == s)  # noqa: E731
    for y in (2024, 2025):
        out[f"built: cut no later PO takes, {y}, $K"] = sum(
            n * at_price(c, at, s) for c, at, s, n in hold.lost if orders[c][at][1].day.year == y) / 1e5
    left = [x for x in hold.lost if ph.DISCONTINUED.get(x[2])]
    out["built: cut no later PO takes, the size leaves the catalogue, $K"] = sum(n * at_price(c, at, s) for c, at, s, n in left) / 1e5
    out["built: cut no later PO takes, small shops, $K"] = sum(n * at_price(c, at, s) for c, at, s, n in hold.lost if c == ph.SMALL) / 1e5
    kept, ph.DISCONTINUED = ph.DISCONTINUED, {}
    again = ph.window(hold.slip)
    _b, loose = cal.settle_hold(orders, web, sales, weeks, slug, line, least, again, ph.ranks(bundle), cal.seed_small_accounts._fits)
    ph.DISCONTINUED = kept
    out["built, if a flavour that has left could be sent: units with no size to take"] = sum(x[4] for x in loose)
    for y in (2024, 2025):
        out[f"built: {y} wholesale cut, $K"] = sum(
            n * next(x.price for x in orders[c][at][1].lines if x.sku == s) for (c, at, s), n in hold.cuts.items()
            if orders[c][at][1].day.year == y) / 1e5
    return out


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
    kind = {p["sku"]: (p["kind"], p["size_index"]) for p in ALL_PRODUCTS if p["sku"] in held}
    family = {k: sorted(x for x in held if x != k and kind[x] == kind[k] and kind[k][1] is not None) for k in held}
    web_lines = read(WEB_LINES, hold, until, hold, until)
    took, moved, none = swapped(web_lines, stock, family, held)
    again, _ = cuts(lines, online, stock, rank, held, until, took)
    for y in (2024, 2025):
        out[f"{y} wholesale cut with the swap, $K"] = sum(c[2] * c[3] for c in again if c[0].year == y) / 1000
    for name, rows in (("swapped", moved), ("no size to swap to", none)):
        for ch in ("own site", "amazon"):
            mine = [x for x in rows if x[1] == ch]
            out |= {f"online {name}, {ch}: lines": len(mine), f"online {name}, {ch}: units": sum(x[4] for x in mine),
                    f"online {name}, {ch}: $K": sum(x[4] * x[5] for x in mine) / 1000}
        for y in (2024, 2025):
            out[f"online {name}, {y}: $K"] = sum(x[4] * x[5] for x in rows if x[0].year == y) / 1000
    out["co-packed sizes with nothing to swap to"] = sum(not family[k] for k in held)
    lone = [x for x in none if not family[x[3]]]
    out |= {"no size to swap to, sizes with no sibling: units": sum(x[4] for x in lone),
            "no size to swap to, sizes with no sibling: $K": sum(x[4] * x[5] for x in lone) / 1000}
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
    out |= built_step(cur)
    return {k: round(float(v), 3) for k, v in out.items()}
