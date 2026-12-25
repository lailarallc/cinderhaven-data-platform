"""Why the built hold step finds other unplaced online orders than the first sizing did (owner, 2026-12-25: explain it before the merge).
From tests/probes/hold_cut.py's sizing to seed_plant_calendar.settle_hold, one rule at a time, on the same world with no hold in it. Each step's
units are printed, so each gap has one cause. Nothing is written, nothing is judged."""
from datetime import timedelta

from probes import hold_cut

WRITTEN_OFF = """SELECT l.sku, sum(l.units_produced - coalesce(s.units, 0))::float8 FROM costing.dim_inventory_lots l
    LEFT JOIN (SELECT lot_code, sum(units) AS units FROM costing.fct_lot_shipments GROUP BY 1) s USING (lot_code)
    WHERE l.expiry_date < %s GROUP BY 1"""


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing
    import seed_plant_calendar as cal
    import seed_plant_hold as ph
    from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS
    conn, bundle, products = cur.connection, realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
    line, least = {s: p["product_line"] for s, p in products.items()}, {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
    slip = seed_costing.slip_windows(bundle, products)
    hold = ph.window(slip)
    on, start = min(a for a, _ in slip.values()), hold.first - timedelta(days=6)

    def lines(day):
        cur.execute(cal.ONLINE_LINES, dict(a=day, b=hold.last))
        return cur.fetchall()

    def made_less_sold(day):
        cur.execute(hold_cut.STOCK, (day, day))
        made = dict(cur.fetchall())
        return {s: made.get(s, 0.0) for s in slip}

    def unplaced(web, stock, gone=True):
        kept = ph.DISCONTINUED
        ph.DISCONTINUED = kept if gone else {}
        try:
            return ph.swap(web, stock, ph.families(set(slip)))[2]
        finally:
            ph.DISCONTINUED = kept
    # the sizing: its own rule, on stock made less sold at the hold's first day
    web_rows = [x + (1.0,) for x in lines(on)]
    kind = {s: (products[s]["kind"], products[s]["size_index"]) for s in slip}
    family = {k: sorted(x for x in slip if x != k and kind[x] == kind[k] and kind[k][1] is not None) for k in slip}
    sizing = hold_cut.swapped(web_rows, made_less_sold(on), family, set(slip))[2]
    # the built step, its stock taken as it hands it to swap()
    seen, real = {}, ph.swap
    ph.swap = lambda web, stock, fam: seen.update(stock=dict(stock), family=fam) or real(web, stock, fam)
    orders = cal.accounts_of(conn)
    sales, scan_weeks, slug = cal.read(conn, tuple([o for _, o in orders[c]] for c in ph.WHOLESALE))
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    try:
        built = cal.settle_hold(orders, lines(start), sales, weeks, slug, line, least, hold, ph.ranks(bundle), cal.seed_small_accounts._fits)[1]
    finally:
        ph.swap = real
    units = lambda rows: sum(x[4] for x in rows)  # noqa: E731
    shelf = made_less_sold(start)
    cur.execute("SELECT max(snapshot_date) FROM costing.fct_lot_balances WHERE snapshot_date < %s", (start,))
    before = cur.fetchone()[0]
    cur.execute("SELECT sku, sum(units_remaining)::float8 FROM costing.fct_lot_balances WHERE snapshot_date = %s GROUP BY 1", (before,))
    counted = dict(cur.fetchall())
    cur.execute("SELECT sku, sum(units_produced)::float8 FROM costing.fct_production_runs WHERE completed_date = %s GROUP BY 1", (before,))
    landed = dict(cur.fetchall())
    cur.execute(WRITTEN_OFF, (start,))
    expired = dict(cur.fetchall())
    table = {s: counted.get(s, 0.0) + landed.get(s, 0.0) for s in slip}
    gap = {s: shelf.get(s, 0.0) - seen["stock"].get(s, 0) for s in slip}
    out = {"1 the sizing": units(sizing),
           "2 the same, by the built step's swap()": units(unplaced(lines(on), made_less_sold(on), gone=False)),
           "3 and no flavour that has left the catalogue": units(unplaced(lines(on), made_less_sold(on))),
           "4 and online served first from the week's Sunday": units(unplaced(lines(start), shelf)),
           "5 and the stock the built step counts": units(unplaced(lines(start), seen["stock"])),
           "6 the built step": units(built),
           "stock the sizing counts and the built step does not, units": sum(max(0.0, g) for g in gap.values()),
           "of it, units past their date, written off": sum(expired.get(s, 0.0) for s in slip),
           "the other way, units": sum(max(0.0, -g) for g in gap.values()),
           "sizes where they differ": sum(abs(g) > 0.5 for g in gap.values()),
           "of them, sizes the built step holds at none": sum(abs(g) > 0.5 and not seen["stock"].get(s, 0) for s, g in gap.items()),
           "of them, sizes not sold before the week": sum(abs(g) > 0.5 and products[s]["available_from"] >= start for s, g in gap.items()),
           "built stock less costing's own table, units": sum(seen["stock"].get(s, 0) - table[s] for s in slip),
           "the same, sizes that differ": sum(abs(seen["stock"].get(s, 0) - table[s]) > 0.5 for s in slip)}
    for k, s in enumerate(sorted((s for s in gap if abs(gap[s]) > 0.5), key=lambda s: -abs(gap[s]))[:3], 1):
        out |= {f"gap {k}, units": gap[s], f"gap {k}, built stock": seen["stock"].get(s, 0), f"gap {k}, table": table[s]}
    return {k: round(float(v), 2) for k, v in out.items()}
