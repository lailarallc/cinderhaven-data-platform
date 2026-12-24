"""What stock cover and lead time do to a built world (owner's ruling 1, 2026-12-24: cover reads A9.12, lead reads A5.29).
Each policy replays the world's own standing orders through the plant calendar and the production walk. Nothing is written."""
from collections import defaultdict
from datetime import date

YEARS = (2023, 2024, 2025)
TODAY = "today (5-week lead, 28-week cover)"
COVERS = (28, 13, 8, 6, 4)       # weeks a run covers, with A5.29's lead by where a size is made


def policies() -> dict:
    return {TODAY: (None, 28), **{f"A5.29 lead, {n}-week cover": (True, n) for n in COVERS}}


def replay(c, cal, plant, sizes, sales, weeks, slug, unit_cost, by_mode, cover) -> dict:
    """One policy on every size. `sizes`: {sku: catalogue row}."""
    held, sold, short, asked, made, co_made = (defaultdict(float) for _ in range(6))
    found = defaultdict(float)
    was = c.LEAD_TIME_DAYS, c.COVERAGE_WEEKS
    try:
        c.COVERAGE_WEEKS = cover
        for sku, rows in sorted(sales.items()):
            p = sizes[sku]
            mode, line, least = p["mode"], p["product_line"], c.A529_MIN_RUN_UNITS[p["mode"]]
            c.LEAD_TIME_DAYS = 7 * c.A529_LEAD_WEEKS[mode] if by_mode else was[0]
            for x in rows:
                if x["channel"] in plant.WHOLESALE:
                    asked[x["sold_on"].year] += x["units"]
            try:
                verdicts = cal.resolve({sku: rows}, weeks, slug, {sku: line}, {sku: least}).get(sku, {})
                dark = {w for w, why in verdicts.items() if why is None}
                kept = [x for x in rows if not (x["channel"] in plant.WHOLESALE and plant.week_ending(x["sold_on"]) in dark)]
                runs, lots, _b, snaps, issues = c.simulate({sku: {"product_line": line}}, {}, {
                    sku: [{**x, "order_id": str(i)} for i, x in enumerate(kept)]}, {sku: dark}, slug, {sku: least}, weeks=weeks)
            except RuntimeError:             # an order no lot can hold: the walk refuses the policy for this size
                found["sizes the walk refuses"] += 1
                continue
            found["stockout weeks drawn"] += len(verdicts)
            found["stockout weeks that happen"] += len(dark)
            for x in rows:
                if x["channel"] in plant.WHOLESALE and plant.week_ending(x["sold_on"]) in dark:
                    short[x["sold_on"].year] += x["units"]
            cost = unit_cost[sku]
            for x in kept:
                sold[x["sold_on"].year] += x["units"] * cost
            for w, _s, on_hand, *_ in snaps:
                held[w] += on_hand * cost
            expiry = {lot: ends for lot, _s, _r, _d, ends, _u in lots}
            found["units sold after expiry"] += sum(n for lot, _s, x, n in issues if x["sold_on"] > expiry[lot])
            for _r, _s, _x, _o, done, units, _why in runs:
                if done.year in YEARS:
                    made[done.year] += units * cost
                    co_made[done.year] += units * cost * (mode == "co")
                    found["runs"] += 1
                    found["runs at the minimum"] += units == least
    finally:
        c.LEAD_TIME_DAYS, c.COVERAGE_WEEKS = was
    for y in YEARS:
        ends = {w: v for w, v in held.items() if w.year == y}
        mean = sum(ends.values()) / len(ends)
        at = lambda day: ends[max(w for w in ends if w <= day)]  # noqa: E731
        found |= {f"{y} finished goods $": mean, f"{y} finished goods days": mean / (sold[y] / 365),
                  f"{y} end of September over the year's mean": at(date(y, 9, 30)) / mean,
                  f"{y} plant shorts, % of wholesale units": 100 * short[y] / asked[y],
                  f"{y} co-packed share of run cost": co_made[y] / made[y]}
    return found


def measure(cur) -> dict:
    import seed_costing as c
    import seed_plant_calendar as cal
    import seed_plant_stockouts as plant
    from seed_config import ALL_PRODUCTS
    sales, scan_weeks, slug = cal.read(cur.connection)
    weeks = c.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    cur.execute("SELECT sku, cogs_per_unit::float8 FROM raw.sku_costs")
    unit_cost = dict(cur.fetchall())
    sizes = {p["sku"]: p for p in ALL_PRODUCTS}
    return {f"{name}: {k}": round(float(v), 4) for name, (by_mode, cover) in policies().items()
            for k, v in sorted(replay(c, cal, plant, sizes, sales, weeks, slug, unit_cost, by_mode, cover).items())}
