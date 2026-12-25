"""How often the built worlds cross A10.02's drop lines (U10 slice 9's sizing): the scored fill and the on-time share of each account that has
one, quarter by quarter, or week by week at the two distributors, and the runs below the line that are long enough to count. Raw and
staging only. Nothing is judged."""
from collections import defaultdict
from datetime import date, timedelta

#: On time is A5.15's window at a retailer: the requested ship date, the longest transit, the window's days.
ARRIVED = """SELECT o.retailer_id, o.requested_ship_date, s.delivery_date FROM raw.retailer_orders o JOIN raw.retailer_shipments s
    USING (order_id) WHERE s.delivery_date IS NOT NULL AND o.requested_ship_date <= '2025-12-31'"""


def period(day: date, kind: str) -> tuple[date, date]:
    """The calendar quarter, or the week from Monday, that `day` is in."""
    if kind == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    start = date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)
    after = date(start.year + (start.month == 10), (start.month + 2) % 12 + 1, 1)
    return start, after - timedelta(days=1)


def filled(rows, kind: str) -> dict:
    """{(account, period): scored in-full %}, from (requested ship date, account, asked, cuts, fill failure, reset units, reset increases):
    scored_terms.scores' arithmetic, one account and period at a time."""
    sums = defaultdict(lambda: [0.0] * 5)
    for day, account, *units in rows:
        for i, n in enumerate(units):
            sums[account, period(day, kind)][i] += float(n)
    return {k: 100 * (1 - (cuts + ff - reset) / (a - reset + up)) for k, (a, cuts, ff, reset, up) in sums.items() if a - reset + up > 0}


def arrived(rows, late_after) -> dict:
    """{(account, quarter): % of shipments on time}, from (account, requested ship date, delivery date)."""
    n, good = defaultdict(int), defaultdict(int)
    for account, asked, came in rows:
        k = account, period(asked, "quarter")
        n[k] += 1
        good[k] += came <= asked + timedelta(days=late_after[account])
    return {k: 100 * good[k] / n[k] for k in n}


def measure(cur) -> dict:
    import realism_bundle
    import scored_terms
    import seed_retailer
    import survivability_check as sc
    from seed_config import RETAILER_OTIF_WINDOW_DAYS
    from seed_orders import TRANSIT
    bundle = realism_bundle.load()
    ids = sc.account_ids(bundle)
    old = "extract(year from o.po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders) + 1 as y"
    if scored_terms.SQL.count(old) != 1:
        raise RuntimeError("scored_terms.SQL no longer reads its year as this probe expects")
    cur.execute(scored_terms.SQL.replace(old, "o.requested_ship_date as y"), [list(c) for c in zip(*scored_terms.rules(bundle))])
    units = [r[:7] for r in cur.fetchall()]
    keys = seed_retailer.RETAILER_KEY
    after = {r: TRANSIT[seed_retailer.ACCOUNT_OF_KEY[k]][1] + RETAILER_OTIF_WINDOW_DAYS[k] for r, k in keys.items()}
    cur.execute(ARRIVED)
    on_time = arrived(cur.fetchall(), after)
    out = {}
    for line in sc.lines(bundle):
        if line.metric not in ("fill", "in-full", "on-time") or line.drop is None:
            continue
        rule = sc.DURATIONS[line.duration]
        weekly = rule[1] == "week"
        found = on_time if line.metric == "on-time" else filled(units, "week" if weekly else "quarter")
        series = sorted((p[0], p[1], v) for (a, p), v in found.items() if a == ids[line.account])
        name = f"{line.account} {line.metric}"
        runs = sc.breaches(line, series)
        for year in (2023, 2024, 2025):
            mine = [v for start, _, v in series if start.year == year]
            out |= {f"{name} {year}, periods": len(mine), f"{name} {year}, below the drop": sum(line.below(v) for v in mine),
                    f"{name} {year}, lowest": min(mine, default=-1), f"{name} {year}, mean": sum(mine) / len(mine) if mine else -1,
                    f"{name} {year}, breaches that end in it": sum(b.end.year == year for b in runs)}
    return {k: round(float(v), 3) for k, v in out.items()}
