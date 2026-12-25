"""The owner's table for the co-packers' hold (A10.07), read off worlds built with it in (U10): the levels the cross-seed gates read, the
own site's dollars against A8.01, and how far the exact checks the hold moves stand from their rows. Raw and costing only. Nothing is judged."""
from collections import defaultdict
from datetime import timedelta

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
#: What each account's stores sold of a size, by week; and its stores' units by year, in every other size.
SOLD = """SELECT coalesce(s.retailer_id, s.distributor_id), d.week_ending, d.units_sold FROM raw.scan_data d JOIN raw.stores s USING (store_id)
    WHERE d.sku = %s AND d.units_sold > 0"""
OTHERS = """SELECT coalesce(s.retailer_id, s.distributor_id), extract(year FROM d.week_ending)::int, sum(d.units_sold)::float8
    FROM raw.scan_data d JOIN raw.stores s USING (store_id) WHERE d.sku <> ALL(%s) AND d.week_ending < '2026-01-01' GROUP BY 1, 2"""


def early_by_account(lines, sold, arrival_days) -> dict:
    """{account: units its stores sold in weeks ending before its first PO line of the size arrived}. `lines` [(account, PO date)] of the
    lines not cut to nothing; `sold` [(account, week ending, units)]; an account that sold with no such line sold all of it early."""
    first, out = {}, defaultdict(float)
    for a, day in lines:
        first[a] = min(day, first.get(a, day))
    for a, week, units in sold:
        out[a] += float(units) if a not in first or week < first[a] + timedelta(days=arrival_days(a)) else 0.0
    return dict(out)


def as_built(cur, bundle) -> dict:
    """The world as it is built, the hold's moves in it, beside each figure the order plan's checks hold it to (ruling 20261225-1700)."""
    from acceptance import test_generator_parity as parity
    got, want = parity._wholesale(cur.connection, bundle), parity.ladder_dollars(bundle)
    out = {f"as built, {a} {y}, $K off A1.01's ladder": (got.get(a, [0.0] * 3)[t] - v[t]) / 1000
           for a, v in want.items() for t, y in enumerate(parity.YEARS)}
    table, row = parity.account_table(got), parity.account_table(want)
    for t, y in enumerate(parity.YEARS):
        out[f"as built, A5.38's {y} shares, the most any account is off, points"] = max(abs(table[a][t] - row[a][t]) for a in row)
        out |= {f"as built, DSO {y}, days": parity.mix_dso(bundle, got)[t], f"DSO {y}, the row's": parity.mix_dso(bundle, want)[t]}
    for what, world in (("as built", got), ("the row's", want)):
        for t, y in enumerate(parity.YEARS):
            gross = sum(v[t] for v in world.values()) / (1 - bundle.constant("group9_ledger", "S_DTC"))
            out[f"receivables {y}, {what}, $K"] = gross * parity.mix_dso(bundle, world)[t] / 365 / 1000
    out["as built, A9.12's three receivable lines off"] = len(parity.receivable_problems(bundle, got))
    return out


def measure(cur) -> dict:
    import importlib

    import order_plan as op
    import own_site as site
    import realism_bundle
    import seed_costing
    import seed_orders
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
    left = plant.unrefilled(*rule, waiting=waiting, **plant.read_hold(cur))
    bare = plant.unrefilled(*rule, waiting=waiting)
    held = seed_costing.slip_windows(bundle, products)
    first, last = min(on for on, _ in held.values()), max(until for _, until in held.values())
    inside = [x for x in left if x.split()[0] in held and str(first) <= x.split()[1] <= str(last)]
    out |= {"empty size-weeks the hold accounts for": len(bare) - len(left),
            "empty size-weeks with no refill, held sizes in the hold": len(inside), "the same, any other": len(left) - len(inside)}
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
    # the same, account by account, for each launch its co-packer's hold makes late
    waited = sorted(s for s, (on, until) in held.items() if on <= products[s]["available_from"] < until)
    early = defaultdict(float)
    for sku in waited:
        cur.execute(SOLD, (sku,))
        for a, n in early_by_account([(x[0], x[2]) for x in lines if x[3] == sku and x[4] > 0], cur.fetchall(),
                                     lambda a: seed_orders._arrival_days(op.ACCOUNT[a])).items():
            early[a] += n
    out |= {"held launches": len(waited), "accounts that sell one": len(early), "accounts that sold one before their first PO of it arrived": sum(
        n > 0 for n in early.values()), "units they sold before it": sum(early.values())}
    cur.execute(OTHERS, (waited,))
    out |= {f"scan units of every other size, {a} {y}": n for a, y, n in cur.fetchall()}
    out |= as_built(cur, bundle)
    return {k: round(float(v), 4) for k, v in out.items()}
