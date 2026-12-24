"""The pinned trial's items and the own site's new customers, against the built world (slice 4 of U10's list).
PYTEST_DONT_REWRITE

The parity arms U15 registered and U10 owed. What each reads:
- the trial's launches and exits, item by item: raw.product_master_history, raw.distribution_log and the launch builds in
  costing.fct_production_runs. A decliner is only a size here; its falling pace is in the scans, not in these tables;
- A8.02's new customers: a customer's first order in the window. One from before the window looks new, so the built count can
  only stand above the row's; the exact count is checked on the seeder's plan (tests/test_own_site_after.py).
Planted failures: tests/test_trial_and_stock.py.
"""
from __future__ import annotations

from datetime import date, timedelta

import trial_lists

YEARS = (2023, 2024, 2025)  # contract: not a registry value -- the window's years
END = date(2026, 1, 1)

SQL_HISTORY = "select sku, min(snapshot_date), max(snapshot_date) from raw.product_master_history group by 1"
SQL_LISTED = ("select s.chain_name, d.sku, min(d.authorized_date), min(d.deauthorized_date), max(d.deauthorized_date), "
              "count(*) - count(d.deauthorized_date) from raw.distribution_log d join raw.stores s using (store_id) group by 1, 2")
SQL_BUILDS = "select sku, completed_date from costing.fct_production_runs where run_reason = 'launch_build'"
SQL_FIRST_ORDERS = ("select extract(year from first)::int, count(*) from (select lower(email), min(created_at) as first "
                    "from raw.shopify_orders group by 1) f group by 1")


def trial_problems(bundle, c, history, listed, builds) -> list[str]:
    """`history` {sku: (first, last snapshot)}; `listed` {(chain, sku): (first day, first day off, last day off, doors still on)};
    `builds` [(sku, completed)]."""
    trial, spans, bad = bundle.trial(), trial_lists.spans(bundle, c.ALL_SKUS + c.LAUNCH_SKUS), []
    launched = set(c.LAUNCH_CODE.values())
    for sku, (on, off) in sorted(spans.items()):
        first, last = history.get(sku, (None, None))
        if first is None:
            bad.append(f"{sku}: no history")
            continue
        if sku in launched and first != on:
            bad.append(f"{sku}: history opens {first}, launched {on}")
        if off < END and not last < off <= last + timedelta(days=31):
            bad.append(f"{sku}: history ends {last}, left the catalogue {off}")
        if off < END:
            bad += [f"{sku}: still listed at {ch} after {off}" for (ch, s), (_f, _a, z, still) in sorted(listed.items())
                    if s == sku and (still or z > off)]
    names = {b: v[1] for b, v in c.STORE_BANNERS.items()}
    for x in trial["listings"]:
        if x["id"] not in c.LAUNCH_CODE:
            continue
        sku = c.LAUNCH_CODE[x["id"]]
        for chain, q0, left, why in x["listings"]:
            got = listed.get((names[chain], sku))
            on = trial_lists.quarter_day(q0)
            off = None if left is None or left + (why != "cut") >= trial_lists.QUARTERS else trial_lists.quarter_day(left + (why != "cut"))
            if got is None:
                bad.append(f"{sku}: never listed at {chain}")
            elif got[0] != on or (off and (got[1], got[2], got[3]) != (off, off, 0)) or (off is None and got[3] == 0):
                bad.append(f"{sku} at {chain}: {got[0]} to {got[2]}, {got[3]} doors still on; the trial has {on} to {off}")
    made = {}
    for sku, done in builds:
        made.setdefault(sku, []).append(done)
    for sku in sorted(launched):
        if len(made.get(sku, [])) != 1 or made[sku][0] > spans[sku][0]:
            bad.append(f"{sku}: launch builds {[str(d) for d in made.get(sku, [])]}, on sale {spans[sku][0]}")
    return bad


def customer_problems(want: list[int], first_seen: dict[int, int]) -> list[str]:
    return [f"{y}: {first_seen.get(y, 0):,} customers first seen, under A8.02's {n:,} new" for y, n in zip(YEARS, want, strict=True)
            if first_seen.get(y, 0) < n]
