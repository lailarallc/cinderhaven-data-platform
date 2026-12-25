"""The owner's table for the co-packers' hold (A10.07), read off worlds built with it in (U10): the levels the cross-seed gates read, the
own site's dollars against A8.01, and how far the exact checks the hold moves stand from their rows. Raw and costing only. Nothing is judged."""
from collections import defaultdict

MODULES = ("plant_terms", "scored_terms", "stock_terms", "invoiced_terms", "po_terms", "trade_terms", "copack_terms")
LINES = """
    SELECT o.retailer_id, order_id, o.po_date, l.sku, l.units_ordered, l.is_cancelled
    FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id) UNION ALL
    SELECT o.distributor_id, order_id, o.po_date, l.sku, l.units_ordered, l.is_cancelled
    FROM raw.distributor_order_lines l JOIN raw.distributor_orders o USING (order_id)"""
#: Units the stores sold of a size before the plant first shipped any to them, by size.
UNSHIPPED = """
    WITH first AS (SELECT sku, min(sold_on) AS day FROM costing.fct_lot_shipments WHERE channel NOT IN ('dtc', 'amazon') GROUP BY 1)
    SELECT d.sku, sum(d.units_sold)::float8, count(DISTINCT d.week_ending) FROM raw.scan_data d JOIN first f USING (sku)
    WHERE d.week_ending < f.day GROUP BY 1"""


def measure(cur) -> dict:
    import importlib

    import order_plan as op
    import own_site as site
    import realism_bundle
    import seed_costing
    import trial_and_stock
    from acceptance import test_production_runs as plant
    from seed_config import ALL_PRODUCTS, ALL_SKUS, LAUNCH_SKUS
    bundle, products = realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}

    def rows(sql):
        cur.execute(sql)
        return cur.fetchall()
    out = {}
    for name in MODULES:
        out |= importlib.import_module(name).measure(cur)
    # the own site against A8.01
    world, reg = site.read(rows), site.registry(bundle, ALL_SKUS + LAUNCH_SKUS)
    got = defaultdict(int)
    for y, kind, subtotal, *_ in world["orders"].values():
        got[y, kind] += subtotal
    for (y, kind), want in sorted(reg["dollars"].items()):
        out[f"own site {y} {kind}, $ under A8.01"] = float(want - got[y, kind]) / 100
    out["own site, sizes a unit or more off their share"] = len(site.unit_problems(world, reg))
    # whole cases, and the months orders fall in
    lines, pack = rows(LINES), {k: p["case_pack_qty"] for k, p in products.items()}
    broken, half = defaultdict(set), 0
    for a, order, day, sku, units, cancelled in lines:
        half += cancelled != (units == 0)
        if units % pack[sku]:
            broken[a, day.year].add(order)
    out |= {"lines cancelled with units, or at zero and not cancelled": half, "account-years with more than one order breaking a case": sum(
        len(o) > 1 for o in broken.values())}
    ordered, sold = op.units_by_month(cur)
    out["months orders miss the sales they cover by over 15%"] = len(op.month_problems(ordered, sold))
    o, s = op._by_month(ordered, "all"), op._by_month(sold, "all")
    for m in (11, 12, 1, 2, 3):
        out[f"month {m}, orders a unit sold against the window's"] = o[m] / s[m] / (sum(o.values()) / sum(s.values()))
    # what the plant's shelf and the stores show while the hold runs
    rule, waiting = plant.read_rule(cur)
    left = plant.unrefilled(*rule, waiting=waiting)
    held = seed_costing.slip_windows(bundle, products)
    first, last = min(on for on, _ in held.values()), max(until for _, until in held.values())
    inside = [x for x in left if x.split()[0] in held and str(first) <= x.split()[1] <= str(last)]
    out |= {"empty size-weeks with no refill, held sizes in the hold": len(inside), "the same, any other": len(left) - len(inside)}
    builds = defaultdict(list)
    for sku, done in rows(trial_and_stock.SQL_BUILDS):
        builds[sku].append(done)
    late = {p["sku"]: (min(builds[p["sku"]]) - p["available_from"]).days for p in LAUNCH_SKUS if builds[p["sku"]]}
    out |= {"launches built after they go on sale": sum(d > 0 for d in late.values()), "the latest, days": max(late.values())}
    ahead = rows(UNSHIPPED)
    launched = {p["sku"] for p in LAUNCH_SKUS}
    for what, some in (("a launch", [x for x in ahead if x[0] in launched]), ("another size", [x for x in ahead if x[0] not in launched])):
        out |= {f"{what} sold in stores before any shipped: sizes": len(some), f"{what}, units": sum(x[1] for x in some),
                f"{what}, weeks, the longest": max([x[2] for x in some], default=0)}
    return {k: round(float(v), 4) for k, v in out.items()}
