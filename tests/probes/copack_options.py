"""Two ways to bill co-packers from a world's own lots with the ledger's yearly supplier spend unchanged (owner's ruling 2,
2026-12-24). `by run`: one bill a completed run. `by share`: the ledger's days, split at the world's own share of that spend.
In both, the materials suppliers bill the rest of each year. What moves is who is billed and when, never the year's total.
The hold line is reached on the day a bill turns A10.07's days past due still unpaid; `ledger` is the check on that reading."""
from collections import defaultdict
from datetime import date, timedelta

from probes.copack_bills import INVOICES, RUNS

YEARS = (2023, 2024, 2025)
HOLD_DAYS = 45      # A10.07's credit hold, days past due


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing as c
    bundle = realism_bundle.load()
    co = set(c.COPACKER_ID.values())
    cur.execute(RUNS)
    runs = [r for r in cur.fetchall() if r[1] in co and date(2023, 1, 1) <= r[2] <= date(2025, 12, 31)]
    cur.execute(INVOICES)
    ledger = [tuple(r) for r in cur.fetchall()]
    spend, lots = defaultdict(float), defaultdict(float)
    for r in ledger:
        spend[r[1] in co, r[3].year] += r[7]
    for _r, sid, day, cost in runs:
        lots[day.year] += cost
        lots[sid, day.year] += cost
    left = {y: (spend[True, y] + spend[False, y] - lots[y]) / spend[False, y] for y in YEARS}
    by_supplier = defaultdict(float)
    for r in ledger:
        by_supplier[r[1], r[3].year] += r[7]
    put = lambda r, goods: r[:7] + (round(goods, 2),) + r[8:]  # noqa: E731
    materials = [put(r, r[7] * left[r[3].year]) for r in ledger if r[1] not in co]
    ways = {"ledger": ledger,
            "by run": materials + [(f"LOT-{rid}", sid, rid, day, None, None, "copack", cost, 0.0, 0.0, 0.0)
                                   for rid, sid, day, cost in runs],
            "by share": materials + [put(r, r[7] * lots[r[1], r[3].year] / by_supplier[r[1], r[3].year])
                                     for r in ledger if r[1] in co]}
    found, paid = defaultdict(float), {}
    for y in YEARS:
        found[f"{y} materials bills, times the ledger's"] = left[y]
    for name, rows in ways.items():
        try:
            planned = c.plan(bundle, rows)
        except RuntimeError:
            found[f"{name}: a bill left unpaid"] = 1
            continue
        paid[name] = defaultdict(float)
        for r in planned:
            who, late, y = "co-packers" if r[1] in co else "materials", (r[5] - r[4]).days, r[5].year
            paid[name][r[5]] += r[7]
            if y in YEARS:
                k = f"{name}: {who} worst days past terms {y}"
                found[k] = max(found[k], late)
                found[f"{name}: {who} dollars paid past the hold line"] += r[7] * (late >= HOLD_DAYS)
            if late >= HOLD_DAYS:
                k, day = f"{name}: {who} first at the hold line, yyyymmdd", r[4] + timedelta(days=HOLD_DAYS)
                found[k] = min(found.get(k, float("inf")), int(day.strftime("%Y%m%d")))
    for name in ("by run", "by share"):
        gap, low, high = 0.0, 0.0, 0.0
        for day in sorted(set(paid.get(name, ())) | set(paid["ledger"])) if name in paid else ():
            gap += paid[name].get(day, 0.0) - paid["ledger"].get(day, 0.0)
            low, high = min(low, gap), max(high, gap)
            if day.year in YEARS:
                found[f"{name}: cash paid above the ledger at the end of {day.year}"] = gap
        found[f"{name}: cash paid above the ledger, lowest"], found[f"{name}: cash paid above the ledger, highest"] = low, high
    return {k: round(float(v), 4) for k, v in sorted(found.items())}
