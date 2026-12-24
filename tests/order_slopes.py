"""What tests/order_plan.py's season slope reads when orders follow the season, and when they follow half of it (ruling
20261220-1230, for owner review). PYTEST_DONT_REWRITE

    python tests/order_slopes.py        # writes tests/fixtures/order_slopes.json, a few minutes; reads no database

The ruler does not read 1 for an honest world: door growth moves both sides, and one average lag an account misplaces the
same months at every seed, September high and October low. So the expected readings come from seed_orders' own planner on
made-up sales: A5.38's dollars, the season, sizes spread as A10.16 spreads them. In each made-up world the orders are planned
on sales carrying all of the season, or half of it, and both are read against sales carrying all of it.

The rule, set before any run was judged: the lower edge is halfway between the two readings, the upper as far above the full
one. A series whose two readings sit under APART standard errors of a close run's mean from each other is recorded, not judged.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
PATH = ROOT / "tests" / "fixtures" / "order_slopes.json"
WORLDS = 120  # contract: not a registry value -- made-up worlds at each strength; the ruling asks for at least 100
HALF = 0.5  # contract: not a registry value -- the fault the band must catch: half the season missing
APART = 6  # contract: not a registry value -- the ruling's: standard errors between the two readings of a judged series
CLOSE_RUN = 30  # contract: not a registry value -- seeds in a close run
FIRST_SEED = 900  # contract: not a registry value -- a random seed
DISTRIBUTOR_SIZES = 35  # contract: not a registry value -- independents draw their own sets, so a distributor sells nearly all 39
ACCOUNT_SPREAD, WEEK_NOISE = 0.5, 0.02  # contract: not a registry value -- made-up sales' scatter by account and week


def bands(found: dict) -> dict:
    """{series: (low, high), or None where it is not judged}."""
    out = {}
    for what, r in found["series"].items():
        (full, sd_full), (half, sd_half) = r["full"], r["half"]
        se = max(sd_full, sd_half) / math.sqrt(CLOSE_RUN)
        low = (full + half) / 2
        out[what] = (low, full + (full - low)) if full - half >= APART * se else None
    return out


def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def _level(targets: dict, start):
    """An account's dollars a year on any day: straight lines between its years' middles."""
    points = [(y - start.year + 0.5, c) for y, c in sorted(targets.items())]

    def at(day) -> float:
        x = (day - start).days / 365.25
        if len(points) == 1:
            return points[0][1]
        (x0, c0), (x1, c1) = points[:2] if x <= points[1][0] else points[-2:]
        return max(0.3 * c0, c0 + (c1 - c0) * (x - x0) / (x1 - x0))
    return at


def world(job: tuple[int, float]) -> dict:
    """{series: its slope} for one made-up world whose orders are planned on `strength` of the season."""
    import order_plan as op
    import realism_bundle
    import season
    import seed_orders as so
    from seed_config import ALL_SKUS, BANNER_ASSORTMENT, CLUB_FROM, CLUB_SKUS, WINDOW_START, wholesale_price
    from seed_ladder import SHARE_ACCOUNT, account_targets
    from seed_season import week_index
    seed, strength = job
    b, g = realism_bundle.load(), random.Random(FIRST_SEED + seed)
    category = {p["sku"]: season.category(p) for p in ALL_SKUS + CLUB_SKUS}
    sigma, weeks = b.constant("group10_floors", "SIGMA_VELOCITY"), so.week_ends()
    pace = {p["sku"]: g.lognormvariate(0, sigma) for p in ALL_SKUS + CLUB_SKUS}
    ordered, sold = defaultdict(float), defaultdict(float)
    for account, name in SHARE_ACCOUNT.items():
        sizes = (sorted(BANNER_ASSORTMENT[name]) if name in BANNER_ASSORTMENT
                 else g.sample([p["sku"] for p in ALL_SKUS], DISTRIBUTOR_SIZES))
        start = CLUB_FROM if name == "Costco" else WINDOW_START
        targets = account_targets(account, b)
        level = _level(targets, WINDOW_START)
        rate = {s: pace[s] * g.lognormvariate(0, ACCOUNT_SPREAD) for s in sizes}
        units, seen = {}, {}
        for s in sizes:
            index = {w: week_index(s, w) for w in weeks}
            mean = statistics.fmean(index.values())
            flat = {w: rate[s] / sum(rate.values()) * level(w) * g.lognormvariate(0, WEEK_NOISE) / 1e5 for w in weeks
                    if w - timedelta(days=so.WEEK - 1) >= start}
            units[s] = {w: n * index[w] / mean for w, n in flat.items()}
            seen[s] = {w: n * (1 + strength * (index[w] / mean - 1)) for w, n in flat.items()}
        sales = so.Sales(account, seen, dict.fromkeys(sizes, start), {})
        with contextlib.redirect_stdout(io.StringIO()):
            plan = so.plan_account(so.init_rng(so.STREAMS[account] + FIRST_SEED * (seed + 1)), account, sales,
                                   lambda s, d: wholesale_price(account, s, d), b)
        # what was sold has to be on the orders' own scale before accounts are added up
        scale = sum(u for po in plan for _, u in po.lines) / sum(
            n for by_week in units.values() for w, n in by_week.items() if w.year in targets)
        for po in plan:
            for s, n in po.lines:
                for what in ("all", category[s]):
                    ordered[what, po.day.year, po.day.month] += n
        lag = so.lag(op.ACCOUNT[op.JOIN.get(account, account)], b)          # DPI's doors are tagged KeHE
        for s, by_week in units.items():
            for w, n in by_week.items():
                if w.year in targets:
                    for what in ("all", category[s]):
                        sold[(what, *op.placed(w, lag))] += n * scale
    return op.season_slopes(ordered, sold) | {"_months": len(op.month_problems(ordered, sold))}


def main() -> None:
    jobs = [(seed, k) for k in (1.0, HALF) for seed in range(WORLDS)]
    with ProcessPoolExecutor(4) as pool:
        got = list(pool.map(world, jobs, chunksize=4))
    read = {"full": got[:WORLDS], "half": got[WORLDS:]}
    print(f"made-up worlds that fail the month check: {sum(r['_months'] > 0 for r in read['full'])} of {WORLDS} with the season, "
          f"{sum(r['_months'] > 0 for r in read['half'])} with half of it")
    series = sorted(k for k in got[0] if not k.startswith("_"))
    found = {"worlds": WORLDS, "series": {
        what: {k: [round(f([r[what] for r in v]), 4) for f in (statistics.fmean, statistics.stdev)] for k, v in read.items()}
        for what in series}}
    for what, band in bands(found).items():
        print(f"  {what:11s} {found['series'][what]}  " + ("not judged" if band is None else f"{band[0]:.4f} to {band[1]:.4f}"))
    PATH.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a fixture")
    main()
