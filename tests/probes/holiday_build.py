"""How much of A9.12's 40% Q4 build the plant really makes, and what takes the rest (owner, 2026-12-26: "a real limit or a fault in the
build"). The world's own sales go through the production walk twice, with the 40% and without it; the difference is the build, free of when
runs happen to land. Again with no stockout week, and with none from August to October. Beside the plan's build on the same weeks, in days
of the year's cost of what sold. Raw data only. Nothing is written, nothing is judged."""
from collections import defaultdict

YEARS = (2023, 2024, 2025)
MONTHS = (7, 8, 9, 10, 11, 12)
MAKING = (8, 9, 10)


def by_month(snaps, cost) -> dict:
    held, weeks = defaultdict(float), defaultdict(set)
    for w, sku, on_hand, *_ in snaps:
        held[w.year, w.month] += on_hand * cost[sku]
        weeks[w.year, w.month].add(w)
    return {k: v / len(weeks[k]) for k, v in held.items()}


def measure(cur) -> dict:
    import psycopg2.extras
    import seed_costing as c
    import seed_plant_stockouts as stockouts
    # the calendar lives in the process that built the world; a finished world shows it as the weeks a size ends with none on hand
    cur.execute("SELECT sku, snapshot_date, units_on_hand FROM costing.fct_inventory_snapshot")
    built, empty = {(s, d): n for s, d, n in cur.fetchall()}, defaultdict(set)
    for (sku, day), n in built.items():
        if n == 0 and stockouts.can_be_out(sku, day):
            empty[sku].add(day)
    stockouts.settle(empty, {})
    stockouts.check = lambda _sales: None               # settled on no orders above: the orders are the world's own, read after its shorts
    dicts = cur.connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    products, demand, _shipped, _units, outs, slug, _stores, sales = c.load_inputs(dicts)
    cur.execute("SELECT sku, cogs_per_unit::float8 FROM raw.sku_costs")
    cost = dict(cur.fetchall())
    # the walk's own weeks, the same for every size (load_inputs)
    weeks = c.week_ends({w for d in demand.values() for w in d}, max(x["sold_on"] for v in sales.values() for x in v))
    products = {s: p for s, p in products.items() if sales.get(s)}
    policy, least = c.stock_policy(), {s: c.A529_MIN_RUN_UNITS[c.MODE[s]] for s in products}
    share = policy.build_share
    cases = {"as built": outs, "never out": {}, "never out August to October":
             {s: {w for w in ws if w.month not in MAKING} for s, ws in outs.items()}}
    out, walks, refused = {}, {}, set()
    for name, dark in cases.items():
        for build in (share, 0.0):
            policy.build_share = build
            snaps = []
            try:
                for sku in products:
                    try:
                        snaps += c.simulate({sku: products[sku]}, demand, {sku: sales[sku]}, {sku: dark.get(sku, set())}, slug,
                                            {sku: least[sku]}, weeks=weeks)[3]
                    except RuntimeError:
                        refused.add(sku)
            finally:
                policy.build_share = share
            walks[name, build] = snaps
    out["sizes left out: a walk refused one of them"] = len(refused)
    ours = {(x[1], x[0]): x[2] for x in walks["as built", share] if x[1] not in refused}
    out["the walk's stock against the world's own, % apart"] = 100 * sum(abs(n - built.get(k, 0)) for k, n in ours.items()) / sum(ours.values())
    sold = defaultdict(float)
    for sku, rows in sales.items():
        for x in rows if sku not in refused else ():
            sold[x["sold_on"].year] += x["units"] * cost[sku]
    months = {k: by_month([x for x in v if x[1] not in refused], cost) for k, v in walks.items()}
    for y in YEARS:
        a_day = sold[y] / 365
        plan = {m: sum(policy.safety(w) - c.SAFETY_DAYS for w in ws) / len(ws) for m in MONTHS for ws in [[w for w in weeks if (w.year, w.month) == (y, m)]]}
        for name in cases:
            made = {m: (months[name, share][y, m] - months[name, 0.0][y, m]) / a_day for m in MONTHS}
            for m in MONTHS[1:]:
                out[f"{y} {name}: build in month {m}, % of the plan's"] = 100 * made[m] / plan[m]
            for build, words in ((share, "with"), (0.0, "without")):
                got = months[name, build]
                out[f"{y} {name}, {words} the 40%: October less July, % of the plan's"] = 100 * (got[y, 10] - got[y, 7]) / a_day / (plan[10] - plan[7])
    return {k: round(float(v), 2) for k, v in out.items()}
