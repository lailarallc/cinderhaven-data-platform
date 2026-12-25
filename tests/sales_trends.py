"""Carry-forward row "Peaks and valleys", read off the scans: A2.09's archetypes at their shares, its decliners falling, and each
chain's delist-risk and borderline sizes at its counts. PYTEST_DONT_REWRITE

A size's pace is its units a scanned door-week, at doors that carry it from the window's first week to its last. Set over the median
of the same chain's steady sizes, so a chain's own growth and the season drop out. A decliner loses A2.09's share of its pace a year:
its fall has to sit nearer its own rate than the other one, which is half the distance between the two.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import median

YEARS = (2023, 2024, 2025)  # contract: not a registry value -- the window's years
CLUB = "RET-COSTCO"         # A7.26 gives it two packs, so it cannot hold A2.09's counts (session call, 2026-12-09)
DELIST_COUNT, BORDERLINE_COUNT = (3, 4), (1, 2)    # A2.09: "Delist-risk 3-4 per retailer, borderline 1-2"

SQL = """
    WITH whole AS (SELECT sku, store_id FROM raw.distribution_log GROUP BY 1, 2
                   HAVING min(authorized_date) <= '2023-01-01' AND bool_and(deauthorized_date IS NULL))
    SELECT coalesce(s.retailer_id, 'independents'), d.sku, extract(year FROM d.week_ending)::int, avg(d.units_sold)::float8
    FROM raw.scan_data d JOIN whole USING (sku, store_id) JOIN raw.stores s USING (store_id)
    WHERE d.week_ending BETWEEN '2023-01-01' AND '2025-12-31' GROUP BY 1, 2, 3"""


def yearly(rows, steady) -> dict:
    """{(chain, size): (pace kept into 2024, into 2025)} over the chain's steady sizes. `steady(chain, size)` says which those are."""
    pace = defaultdict(dict)
    for chain, sku, year, units in rows:
        pace[chain, sku][year] = units
    kept = {k: [v[b] / v[a] for a, b in zip(YEARS, YEARS[1:])] for k, v in pace.items() if len(v) == len(YEARS) and all(v.values())}
    base = {}
    for chain in {c for c, _ in kept}:
        flat = [v for (c, s), v in kept.items() if c == chain and steady(c, s)]
        if flat:
            base[chain] = [median(x) for x in zip(*flat)]
    return {(c, s): [x / b for x, b in zip(v, base[c])] for (c, s), v in kept.items() if c in base}


def count_problems(archetypes: dict, want: dict, delist: dict, borderline: dict) -> list[str]:
    """A2.09's integers, one either way, and its per-retailer counts."""
    have = Counter(archetypes.values())
    bad = [f"{k}: {have[k]} sizes, A2.09 gives {n}" for k, n in want.items() if abs(have[k] - n) > 1 or not have[k]]
    for what, lists, (low, high) in (("delist-risk", delist, DELIST_COUNT), ("borderline", borderline, BORDERLINE_COUNT)):
        bad += [f"{r}: {len(v)} {what} sizes, A2.09 gives {low} to {high}" for r, v in lists.items()
                if r != CLUB and not low <= len(v) <= high]
    return bad


def trend_problems(kept: dict, declines: dict, stories: dict) -> list[str]:
    """`declines` {size: A2.09's share lost a year}; `stories` {(chain, size)} on a retailer's own trend, which must fall over
    the window. A decliner is read where no retailer's trend covers it."""
    room = (max(declines.values()) - min(declines.values())) / 2 if len(set(declines.values())) > 1 else math.inf
    bad = []
    for sku, rate in sorted(declines.items()):
        own = [v for (c, s), v in kept.items() if s == sku and (c, s) not in stories]
        if not own:
            bad.append(f"{sku}: on no shelf the whole window")
            continue
        for year, got in zip(YEARS[1:], (math.exp(sum(math.log(v[i]) for v in own) / len(own)) for i in range(2))):
            if got >= 1 or abs(1 - got - rate) >= room:
                bad.append(f"{sku}: loses {1 - got:.1%} of its pace into {year}, A2.09 gives {rate:.0%}")
    seen = {k: v[0] * v[1] for k, v in kept.items() if k in stories}
    bad += [f"{c} {s}: its pace does not fall, {x:.2f} of 2023's" for (c, s), x in sorted(seen.items()) if x >= 1]
    return bad if seen else [*bad, "no delist-risk or borderline size is read"]


def problems(query, bundle) -> list[str]:
    import seed_config as c
    import seed_scan_data
    rate = seed_scan_data.a209_decline()
    # the trial paces two of the seven itself, at the same rates
    declines = {s: rate[k] for s, k in c.SKU_ARCHETYPES.items() if k in rate}
    stories = {(r, s) for r, v in c.VOID_CURATED_SKUS.items() for s in v}          # the delist-risk and borderline lists together
    names = c._ARCHETYPE_NAME
    want = {names[k]: n for k, n in bundle.largest_remainder(bundle.constant("group11_compliance", "A209"), len(c.ALL_SKUS)).items()}
    kept = yearly(query(SQL), lambda chain, s: s not in declines and (chain, s) not in stories)
    return (count_problems(c.SKU_ARCHETYPES, want, c.DELIST_RISK_SKUS, c.BORDERLINE_SKUS)
            + trend_problems(kept, declines, stories))
