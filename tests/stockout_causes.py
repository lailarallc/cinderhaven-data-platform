"""Plant stockouts from a cause, sized (owner, 2026-12-26; ruling 20261226-2200). PYTEST_DONT_REWRITE

    gh workflow run seed-runs.yml --ref u10-stockout-cause -f tier=plant [-f spec_commit=3, a trial on three worlds]        (tests/ci_seeds.py cause, on this branch only)

Main's 30 worlds: each one's standing orders, before any short, and its online orders go through tests/stockout_walk.py. No world is
finished, nothing is registered, no gate is judged. The rules are DECISIONS 2026-12-26, "Stockouts from a cause: the sizing's rules". Every figure
is "sizing on a probe; chance fitted on the same 30 worlds"."""
from __future__ import annotations

import contextlib
import io
import json
import math
import os
import random
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "generation", ROOT / "tests"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

SEEDS = range(30)
KEPT = ROOT / "output" / "runner_only"
FORECAST_STREAM, LATE_STREAM, INGREDIENT_STREAM = 1070, 1071, 1072
REDRAWS = 10                    # a world: both causes drawn afresh, the orders held
SLIP = {"in": 3, "co": 3}       # weeks: A5.29's 5-6 with an ingredient to order, against the 3 planned on; co-packed is a typed estimate, no row
BIAS = 1.08                     # A5.25's systematic over-forecast
YEARS = (2023, 2024, 2025)
LAST_DAY = date(2025, 12, 31)
CLOSE_ENOUGH, STEP, MOST, TRIALS = 0.005, 0.01, 50.0, 14
WITHOUT, WITHOUT_MOST = 6, 36.0     # weeks a recipe is without its ingredient: typed, no row; the chance a month at which the solver stops
MAPE_OFF = 0.005                # how far the built forecast error may sit from A5.25 before the run stops
WHAT_IT_TAKES = ("What it would take to reach A5.11. Built after a three-world trial. Its fill is the target by construction, not a finding. An ingredient runs out: "
                 "nothing ordered for 6 weeks (typed, no row), then the lead; up to 9 weeks in-house, 14 co-packed. A5.10 would restate. Store scans are untouched")
WIDTH = (0.513, 0.465, 0.435)   # A5.11's gate on main's last close (z 2.7729 on 30 worlds), written before the run
MAKING = (8, 9, 10)
# The safety days worked out from A5.25 and A5.11 (owner, 2026-12-26; ruling 20261227-0010): every line below was written before a figure
DAYS_TARGET = 4.7177            # points: the plain mean of A5.11's three yearly misses, 3.6367 / 4.7177 / 5.7986
DAYS_CURVE = range(0, 19, 2)    # the bounds are its ends, 0 and A5.42's own 18
DAYS_AT_18 = (99.70, 99.68, 99.27)      # option 1 as printed in run 51982602980
BOOK_DRAWS, BOOK_SEED = 40_000, 1       # the textbook route's own draws; no stream of the world's
DAYS_NAME = "safety days worked out"
OPTIONS = {"1 forecast": (True, False), "2 late runs": (False, True), "3 both": (True, True)}
SAID = "sizing on a probe; chance fitted on the same 30 worlds"


# ── one world, on its database ──────────────────────────────────────

def design(conn) -> dict:
    import realism_bundle
    import seed_config as sc
    import seed_costing as c
    import seed_distributor
    import seed_plant_calendar as cal
    import seed_retailer
    import seed_small_accounts
    from seed_ladder import SHARE_ACCOUNT
    b, cur = realism_bundle.load(), conn.cursor()
    with contextlib.redirect_stdout(io.StringIO()):
        pos = ([(SHARE_ACCOUNT[a], o) for a, o in seed_retailer.standing_pos(cur, seed_retailer.stale_cells())]
               + [(SHARE_ACCOUNT[a], o) for a, o in seed_distributor.standing_pos(cur)]
               + [("small", o) for _, _, o in seed_small_accounts.standing_pos(b)[2]])
    share = b.constant("group9_ledger", "SHARE")
    rank = {(a, t): i for t in range(3) for i, a in enumerate(sorted(share, key=lambda a: (-share[a][t], a)))}
    made = {p["sku"]: p for p in sc.ALL_PRODUCTS}
    cur.execute("SELECT sku, cogs_per_unit::float8 FROM raw.sku_costs")
    cost, orders, lines = dict(cur.fetchall()), defaultdict(list), []
    for account, o in pos:
        t = o.day.year - YEARS[0]
        for ln in o.lines:
            if ln.current > 0:
                orders[ln.sku].append([str(o.day), False, rank[account, min(t, 2)], len(lines), ln.current])
                lines.append([t, account, ln.current, ln.price, o.requested <= LAST_DAY, o.ship <= sc.WINDOW_END, ln.sku, o.day.month in MAKING])
    cur.execute(cal.ONLINE)
    for sku, day, _channel, units in cur.fetchall():
        orders[sku].append([str(day), True, -1, -1, int(units)])
    cur.execute("SELECT DISTINCT week_ending FROM raw.scan_data")
    scans = [r[0] for r in cur.fetchall()]
    weeks = c.week_ends(scans, max(date.fromisoformat(x[0]) for v in orders.values() for x in v))
    import psycopg2.extras
    slug = c.slug_sizes(conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor))
    return {"weeks": [str(w) for w in weeks], "slug": list(slug), "lines": lines,
            "sizes": {s: {"line": made[s]["product_line"], "mode": made[s]["mode"], "case": made[s]["case_pack_qty"], "cost": cost[s],
                          "least": sc.A529_MIN_RUN_UNITS[made[s]["mode"]], "orders": v, "lead": c.lead_weeks_of(s), "recipe": made[s]["base_product_id"],
                          "opens": str(c.opens_on(s, (date.fromisoformat(o[0]) for o in v))), "ends": str(sc.DISCONTINUED.get(s, ""))} for s, v in sorted(orders.items())}}


class World:
    def __init__(self, d: dict):
        self.weeks, self.slug, self.lines = [date.fromisoformat(w) for w in d["weeks"]], d["slug"], d["lines"]
        self.sizes = {s: {**x, "orders": [(date.fromisoformat(o[0]), *o[1:]) for o in x["orders"]],
                          "opens": date.fromisoformat(x["opens"]), "ends": date.fromisoformat(x["ends"]) if x["ends"] else None} for s, x in d["sizes"].items()}


def simulated(c, w: World, sku: str, dark: set) -> dict:
    """costing's own walk of one size with the wholesale lines of `dark` weeks shorted, in stockout_walk's shape."""
    import seed_plant_stockouts as plant
    x = w.sizes[sku]
    out = [o for o in x["orders"] if not o[1] and plant.week_ending(o[0]) in dark]
    kept = [dict(sold_on=o[0], channel="", order_id=str(i), units=o[4]) for i, o in enumerate(x["orders"])
            if o[1] or plant.week_ending(o[0]) not in dark]
    runs, lots, _b, snaps, issues = c.simulate({sku: {"product_line": x["line"]}}, {}, {sku: kept}, {sku: dark}, w.slug, {sku: x["least"]}, weeks=w.weeks)
    at, left = {k: i for i, k in enumerate(w.weeks)}, {lot[0]: lot[5] for lot in lots}
    held, need, off = [0] * len(w.weeks), [0] * len(w.weeks), defaultdict(int)
    for week, _s, on_hand, *_ in snaps:
        held[at[week]] = on_hand
    for lot, _s, _x, n in issues:
        left[lot] -= n
    for lot, _s, _r, _d, ends, _u in lots:
        i = (ends - w.weeks[0]).days // 7
        if left[lot] and 0 <= i < len(w.weeks):
            off[i] += left[lot]
    for o in x["orders"]:
        need[max(0, (o[0] - w.weeks[0]).days + 6) // 7] += o[4]
    return {"held": held, "short": [(at[plant.week_ending(o[0])], o[0], False, o[3], o[4]) for o in out], "off": off, "need": need, "plan": need,
            "start": at[min(s[0] for s in snaps)], "runs": [(r[3], r[4], r[4], r[5]) for r in runs]}


# ── what one set of walks says ──────────────────────────────────────

def figures(w: World, walks: dict) -> dict:
    f = defaultdict(float)
    n_weeks = defaultdict(int)
    for k in w.weeks:
        n_weeks[k.year] += 1
        n_weeks[k.year, k.month] += 1
    for t, account, units, price, counts, ships, sku, month_in in w.lines:
        y, mode = YEARS[0] + t, w.sizes[sku]["mode"]
        if counts:
            f[f"{y} asked"] += units
            f[f"{y} asked {account}"] += units
            f[f"{y} asked {mode}"] += units
            f[f"{y} asked Aug-Oct"] += units * month_in
            f[f"{y} missed"] += 0 if ships else units
            f[f"{y} missed {account}"] += 0 if ships else units
            f[f"{y} missed {mode}"] += 0 if ships else units
        f[f"{y} shipped $ {account}"] += units * price / 100 if ships else 0
    for sku, got in walks.items():
        x = w.sizes[sku]
        cost, mode, gone = x["cost"], x["mode"], x["ends"] or date.max
        for o in x["orders"]:
            f[f"{o[0]:%Y-%m} sold"] += o[4] * cost
            if o[1]:
                f[f"{o[0].year} online asked"] += o[4]
                f[f"{o[0].year} online asked {mode}"] += o[4]
        shorted = set()
        for i, day, online, key, units in got["short"]:
            f[f"{day:%Y-%m} sold"] -= units * cost
            if online:
                f[f"{day.year} online short"] += units
                continue
            shorted.add(i)
            t, account, _u, price, counts, ships, _s, _m = w.lines[key]
            y = YEARS[0] + t
            if counts and ships:
                f[f"{y} missed"] += units
                f[f"{y} missed {account}"] += units
                f[f"{y} missed {mode}"] += units
                f[f"{y} missed Aug-Oct"] += units * (day.month in MAKING)
            f[f"{y} shipped $ {account}"] -= units * price / 100 if ships else 0
            f[f"{y} short lines"] += 1
            f[f"{y} short $ {'small' if account == 'small' else 'distributor' if account in ('UNFI', 'KeHE', 'DPI') else 'retailer'}"] += units * price / 100
        spell = None
        for i in range(got["start"], len(w.weeks)):
            k = w.weeks[i]
            y, value = k.year, got["held"][i] * cost
            f[f"{y} stock"] += value / n_weeks[y]
            f[f"{y} stock {mode}"] += value / n_weeks[y]
            f[f"{k:%Y-%m} held"] += value / n_weeks[y, k.month]
            if k >= gone or y not in YEARS:
                spell = None
                continue
            empty = not got["held"][i]
            f[f"{y} size-weeks"] += 1
            f[f"{y} empty"] += empty
            f[f"{y} shorted"] += i in shorted
            f[f"{y} empty {mode}"] += empty
            f[f"{y} size-weeks {mode}"] += 1
            if k.month in MAKING:
                f[f"{y} size-weeks Aug-Oct"] += 1
                f[f"{y} shorted Aug-Oct"] += i in shorted
            if empty or i in shorted:
                if spell is None:
                    spell = y
                    f[f"{y} outages"] += 1
                f[f"{spell} outage weeks"] += 1
            else:
                spell = None
        for i, units in got["off"].items():
            f[f"{w.weeks[i].year} written off"] += units * cost
        for ordered, due, landed, units in got["runs"]:
            f[f"{due:%Y-%m} due"] += units
            f[f"{landed:%Y-%m} landed"] += units
            f[f"{due.year} runs"] += 1
            f[f"{due.year} runs late"] += landed > due
    return dict(f)


def forecast_sigma(mape: float) -> float:
    """The log-normal sigma at which forecast / actual has mean BIAS and E|forecast / actual - 1| is `mape` (R1)."""
    phi = statistics.NormalDist().cdf

    def built(s):
        a = (math.log(BIAS) + s * s / 2) / s
        return BIAS * (2 * phi(a) - 1) - (2 * phi(a - s) - 1)
    lo, hi = 0.05, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if built(mid) < mape else (lo, mid)
    return (lo + hi) / 2


def causes(seed: int, redraw: int, sku: str, mode: str, sigmas: list, rates: list | None):
    """(factor(week) or None, late(order week)) for one size, each on its own stream."""
    year = lambda day: min(max(day.year - YEARS[0], 0), 2)  # noqa: E731
    drawn: dict = {}

    def factor(w):
        k = w.year, w.month
        if k not in drawn:
            s = sigmas[year(w)]
            drawn[k] = BIAS * math.exp(s * random.Random(f"{FORECAST_STREAM}:{seed}:{redraw}:{sku}:{w.year}-{w.month}").gauss(0, 1) - s * s / 2)
        return drawn[k]

    def late(w):
        if not rates or not rates[year(w)]:
            return 0
        return SLIP[mode] if 100 * random.Random(f"{LATE_STREAM}:{seed}:{redraw}:{sku}:{w}").random() < rates[year(w)] else 0
    return (factor if sigmas else None), late, drawn


_WORLDS: dict = {}


def world(seed: int) -> World:
    if seed not in _WORLDS:
        _WORLDS[seed] = World(json.loads((KEPT / f"cause-{seed}.json").read_text(encoding="utf-8")))
    return _WORLDS[seed]


def without(seed: int, redraw: int, recipe: str, weeks: list, rates: list) -> set:
    """The week indexes in which `recipe` has no ingredient. One draw a calendar month; an outage starts in the month's first week and lasts
    WITHOUT weeks; a draw that falls inside one is ignored."""
    out, free = set(), 0
    for i, w in enumerate(weeks):
        if i and (weeks[i - 1].year, weeks[i - 1].month) == (w.year, w.month):
            continue
        rate = rates[min(max(w.year - YEARS[0], 0), 2)]
        if i >= free and 100 * random.Random(f"{INGREDIENT_STREAM}:{seed}:{redraw}:{recipe}:{w.year}-{w.month}").random() < rate:
            free = i + WITHOUT
            out |= set(range(i, min(free, len(weeks))))
    return out


def by_recipe(w: World, walks: dict, closed: dict, total: dict) -> None:
    """Weeks a recipe is without its ingredient, recipes hit, and weeks every size of a recipe being made is out."""
    sizes = defaultdict(list)
    for sku in walks:
        sizes[w.sizes[sku]["recipe"]].append(sku)
    for recipe, skus in sizes.items():
        mode, short = w.sizes[skus[0]]["mode"], {s: {x[0] for x in walks[s]["short"] if not x[2]} for s in skus}
        hit = set()
        for i, k in enumerate(w.weeks):
            live = [s for s in skus if walks[s]["start"] <= i and k < (w.sizes[s]["ends"] or date.max)]
            if not live or k.year not in YEARS:
                continue
            total[f"{k.year} recipe-weeks {mode}"] += 1
            total[f"{k.year} recipe out {mode}"] += all(not walks[s]["held"][i] or i in short[s] for s in live)
            total[f"{k.year} recipe without"] += i in closed.get(recipe, ())
            if i in closed.get(recipe, ()):
                hit.add(k.year)
        for y in {k.year for i, k in enumerate(w.weeks) if k.year in YEARS and any(walks[s]["start"] <= i and k < (w.sizes[s]["ends"] or date.max) for s in skus)}:
            total[f"{y} recipes"] += 1
            total[f"{y} recipes hit"] += y in hit


def replay(args) -> dict:
    """One world's figures, the mean over its redraws, at `rates` (points, by year; None for none): the chance a run is late, or with
    `ingredient` the chance a recipe's ingredient runs out in a month."""
    seed, forecast, rates, build, ingredient, *days = args          # days: the plant's safety days, 18 (A5.42) when not given
    import realism_bundle
    import seed_costing as c
    from stockout_walk import walk
    w, policy = world(seed), c.stock_policy()
    sigmas = [forecast_sigma(m) for m in realism_bundle.load().constant("group10_floors", "MAPE")] if forecast else None
    share, total, was = policy.build_share, defaultdict(float), (c.SAFETY_DAYS, policy.cover)
    policy.build_share = share if build else 0.0
    if days:
        c.SAFETY_DAYS = days[0]
        policy.cover = [c.RUNS_AROUND_THE_MEAN * (d - days[0]) for d in policy.goods]      # A9.12's days still aimed at, by StockPolicy's own rule
    try:
        for r in range(REDRAWS):
            walks, closed = {}, {}
            for sku, x in w.sizes.items():
                if ingredient and x["recipe"] not in closed:
                    closed[x["recipe"]] = without(seed, r, x["recipe"], w.weeks, rates)
                factor, late, drawn = causes(seed, r, sku, x["mode"], sigmas, None if ingredient else rates)
                walks[sku] = walk(c, sku, x["line"], x["orders"], w.weeks, x["least"], factor, late, x["case"], w.slug,
                                  x["opens"], x["ends"], x["lead"], closed.get(x["recipe"], ()))
                for (y, _m), v in drawn.items():
                    if y in YEARS:
                        total[f"{y} built months"] += 1
                        total[f"{y} built error"] += abs(v - 1)
                        total[f"{y} built bias"] += v - 1
            for k, v in figures(w, walks).items():
                total[k] += v
            by_recipe(w, walks, closed, total)
    finally:
        policy.build_share, (c.SAFETY_DAYS, policy.cover) = share, was
    return {k: v / REDRAWS for k, v in total.items()}


def child(conn, seed: int) -> dict:
    """On the world's own database: its design kept on the runner, as built, and the null test (R13)."""
    import seed_config as sc
    import seed_costing as c
    import seed_plant_calendar as cal
    from stockout_walk import walk
    d = design(conn)
    (KEPT / f"cause-{seed}.json").write_text(json.dumps(d), encoding="utf-8")
    w, policy = World(d), c.stock_policy()
    sales, scans, slug = cal.read(conn)
    verdicts = cal.resolve(sales, w.weeks, slug, {p["sku"]: p["product_line"] for p in sc.ALL_PRODUCTS},
                           {p["sku"]: sc.A529_MIN_RUN_UNITS[p["mode"]] for p in sc.ALL_PRODUCTS})
    dark = {s: {k for k, why in v.items() if why is None} for s, v in verdicts.items()}
    out, share = {"refused": 0, "apart": 0, "null short": 0}, policy.build_share
    for name, on in (("as built", dark), ("never out", {})):
        for build in (True, False):
            policy.build_share, walks = share if build else 0.0, {}
            for sku, x in w.sizes.items():
                try:
                    walks[sku] = simulated(c, w, sku, on.get(sku, set()))
                except RuntimeError:
                    out["refused"] += 1
                if name == "never out" and sku in walks:
                    ours = walk(c, sku, x["line"], x["orders"], w.weeks, x["least"], None, lambda _w: 0, x["case"], w.slug,
                                x["opens"], x["ends"], x["lead"])
                    out["null short"] += sum(s[4] for s in ours["short"])
                    out["apart"] += sum(a != b for a, b in zip(ours["held"], walks[sku]["held"]))
            out[name if build else f"{name}, no 40%"] = figures(w, walks)
    policy.build_share = share
    return out


# ── the solve, and the table ────────────────────────────────────────

def mean(worlds: list, key: str) -> float:
    return statistics.fmean(x.get(key, 0.0) for x in worlds)


def missed(worlds: list, what: str = "") -> list:
    return [statistics.fmean(100 * x.get(f"{y} missed{what}", 0.0) / x[f"{y} asked{what}"] for x in worlds if x.get(f"{y} asked{what}")) for y in YEARS]


def solve(read, want: list, say, most: float = MOST, first: float = 10.0) -> tuple[list, list]:
    """(rates, worlds at them): each year's late chance, the three years moving together, by secant on common draws. A year whose miss is reached
    with no late run stays at 0 (R8); one that needs more than `most` stops there (rule 7)."""
    at = [0.0] * 3
    worlds = read(at)
    got = floor = missed(worlds)
    say(at, got)
    free = [w > g for w, g in zip(want, got)]
    best = None
    last, seen = (at, got), [first if f else 0.0 for f in free]
    for _ in range(TRIALS):
        if not any(free):
            return at, worlds
        got = missed(read(seen))
        say(seen, got)
        off = [w - g if f else 0.0 for w, g, f in zip(want, got, free)]
        worst = max(abs(o) for o in off)
        if best is None or worst < best[0]:
            best = worst, seen
        if all(abs(o) <= CLOSE_ENOUGH or (r >= most and o > 0) for o, r in zip(off, seen)):
            break
        ahead = []
        for i, o in enumerate(off):
            slope = (got[i] - last[1][i]) / (seen[i] - last[0][i]) if seen[i] != last[0][i] else 0.0
            chord = (got[i] - floor[i]) / seen[i] if seen[i] else 0.0      # from no chance at all: steady where two near trials are only noise apart
            if chord > 1e-4 and not chord / 3 < slope < chord * 3:
                slope = chord
            step = o / slope if slope > 1e-4 else math.copysign(5.0, o)
            ahead.append(min(most, max(0.0, seen[i] + step)) if free[i] and abs(o) > 1e-9 else seen[i])
        last, seen = (seen, got), ahead
    else:
        seen = best[1]
        print(f"THE SOLVER DID NOT CONVERGE to {CLOSE_ENOUGH}: its nearest trial is off by {best[0]:.4f} points of fill at most", flush=True)
    seen = [round(round(r / STEP) * STEP, 2) for r in seen]
    worlds = read(seen)
    say(seen, missed(worlds))
    return seen, worlds


def scored(b, worlds: list) -> list:
    """A5.18's scored in-full by the registry's own rules, each account's fill failure the replay's."""
    F = b._m["group10_floors"]
    first, last = ({k: float(v) for k, v in F.__dict__[n].items()} for n in ("A512_Y1", "A512_Y3"))
    out = []
    for t, y in enumerate(YEARS):
        c = {k: first[k] + (last[k] - first[k]) * t / 2 for k in first}
        weight = {a: u for a, u in b._m["group9_ledger"].real_accounts(t).items() if u > 0}
        got = 0.0
        for a, u in weight.items():
            asked = sum(x.get(f"{y} asked {a}", 0.0) for x in worlds)
            miss = 100 * sum(x.get(f"{y} missed {a}", 0.0) for x in worlds) / asked if asked else 0.0
            got += u * F.scored_infull(t, {**c, "ff": miss * (100 - c["rr"] - c["cr"] + c["ri"]) / 100})[1][a]
        out.append(got / sum(weight.values()))
    return out


def table(b, worlds: list, bare: list) -> dict:
    r3 = lambda xs, k=2: [round(float(x), k) for x in xs]  # noqa: E731
    per = lambda a, n, scale=100.0: r3(scale * sum(x.get(f"{y} {a}", 0.0) for x in worlds) / max(1e-9, sum(x.get(f"{y} {n}", 0.0) for x in worlds)) for y in YEARS)  # noqa: E731
    each = lambda a, scale=1.0, k=2: r3((scale * mean(worlds, f"{y} {a}") for y in YEARS), k)  # noqa: E731
    fills = [[100 - 100 * x.get(f"{y} missed", 0.0) / x[f"{y} asked"] for x in worlds] for y in YEARS]
    a_day = [sum(mean(worlds, f"{y}-{m:02d} sold") for m in range(1, 13)) / 365 for y in YEARS]
    build = [mean(worlds, f"{y}-10 held") - mean(bare, f"{y}-10 held") for y in YEARS]
    accounts = sorted({k.split("asked ")[1] for x in worlds for k in x if " asked " in k} - {"in", "co", "Aug-Oct"})
    within = lambda y: statistics.fmean(100 * statistics.fmean(abs(x.get(f"{y}-{m:02d} landed", 0) - x[f"{y}-{m:02d} due"]) <= 0.25 * x[f"{y}-{m:02d} due"]  # noqa: E731
                                        for m in range(1, 13) if x.get(f"{y}-{m:02d} due")) for x in worlds)
    out = {
        "fill, %": r3(statistics.fmean(v) for v in fills), "fill, worst world": r3(min(v) for v in fills),
        "fill's spread over worlds, sd": r3(statistics.stdev(v) for v in fills),
        "fill in-house, %": r3(100 - v for v in missed(worlds, " in")), "fill co-packed, %": r3(100 - v for v in missed(worlds, " co")),
        "scored in-full, %": r3(scored(b, worlds)),
        "finished goods $M": each("stock", 1e-6, 3), "in-house $M": each("stock in", 1e-6, 3), "co-packed $M": each("stock co", 1e-6, 3),
        "days of what sold": r3((mean(worlds, f"{y} stock") / d for y, d in zip(YEARS, a_day)), 1),
        "October's 40% build $M": r3((v / 1e6 for v in build), 3), "October's 40% build, days": r3((v / d for v, d in zip(build, a_day)), 1),
        "October less July $M": r3(((mean(worlds, f"{y}-10 held") - mean(worlds, f"{y}-07 held")) / 1e6 for y in YEARS), 3),
        "size-weeks ending empty, %": per("empty", "size-weeks"), "size-weeks with a wholesale line shorted, %": per("shorted", "size-weeks"),
        "empty in-house, %": per("empty in", "size-weeks in"), "empty co-packed, %": per("empty co", "size-weeks co"),
        "shorted August to October, %": per("shorted Aug-Oct", "size-weeks Aug-Oct"),
        "outages a year": each("outages", 1, 1), "weeks an outage lasts": per("outage weeks", "outages", 1.0),
        "online units short": each("online short", 1, 0), "online units short, %": per("online short", "online asked"),
        "written off $K": each("written off", 1e-3, 1), "written off, % of finished goods held": r3(100 * mean(worlds, f"{y} written off") / mean(worlds, f"{y} stock") for y in YEARS),
        "fill August to October, %": r3(100 - 100 * sum(x.get(f"{y} missed Aug-Oct", 0.0) for x in worlds) / sum(x[f"{y} asked Aug-Oct"] for x in worlds) for y in YEARS),
        **{f"{what}, lowest and highest world": [[round(min(v), k), round(max(v), k)] for v in vs] for what, k, vs in (
            ("finished goods $M", 3, [[x[f"{y} stock"] / 1e6 for x in worlds] for y in YEARS]),
            ("October's 40% build $M", 3, [[(x[f"{y}-10 held"] - z[f"{y}-10 held"]) / 1e6 for x, z in zip(worlds, bare)] for y in YEARS]),
            ("size-weeks ending empty, %", 2, [[100 * x.get(f"{y} empty", 0.0) / x[f"{y} size-weeks"] for x in worlds] for y in YEARS]))},
        "months whose landed units are within 25% of what was due (lateness, not A5.34), %": r3((within(y) for y in YEARS), 1), "runs late, %": per("runs late", "runs"),
        "wholesale lines short": each("short lines", 1, 0),
        **{f"short $K {ch}": each(f"short $ {ch}", 1e-3, 0) for ch in ("retailer", "distributor", "small")},
        "wholesale shipped $M": r3((sum(mean(worlds, f"{y} shipped $ {a}") for a in accounts) / 1e6 for y in YEARS), 3),
        "fill by account, %": {a: [round(100 - 100 * sum(x.get(f"{y} missed {a}", 0.0) for x in worlds) / n, 1) if (n := sum(x.get(f"{y} asked {a}", 0.0) for x in worlds)) else None
                                   for y in YEARS] for a in accounts},
        "shipped $M by account": {a: each(f"shipped $ {a}", 1e-6, 3) for a in accounts}}
    if any(x.get("2023 built months") for x in worlds):
        out["the forecast's built MAPE, %"] = per("built error", "built months")
        out["the forecast's built bias, %"] = per("built bias", "built months")
    if any(x.get("2023 recipes") for x in worlds):
        out["weeks a year a recipe is without its ingredient"] = r3(52 * sum(x.get(f"{y} recipe without", 0.0) for x in worlds) / sum(x.get(f"{y} recipe-weeks {m}", 0.0) for x in worlds for m in ("in", "co")) for y in YEARS)
        out["recipes hit in the year, %"] = per("recipes hit", "recipes")
        for m, words in (("in", "in-house"), ("co", "co-packed")):
            out[f"weeks a year a whole recipe is out, {words}"] = per(f"recipe out {m}", f"recipe-weeks {m}", 52.0)
    return out


def stock_file(worlds: list) -> dict:
    """What generation/ledger_on_stock.py reads: 36 month means and 3 years' cost of what sold, $M, both at the same unit cost."""
    return {"held": [round(mean(worlds, f"{y}-{m:02d} held") / 1e6, 6) for y in YEARS for m in range(1, 13)],
            "sold": [round(sum(mean(worlds, f"{y}-{m:02d} sold") for m in range(1, 13)) / 1e6, 6) for y in YEARS]}


def ledger(args) -> dict:
    stock, how = args
    import ledger_on_stock as los
    import realism_bundle
    b = realism_bundle.load()
    F, G = b._m["group10_floors"], b._m["group9_ledger"]
    F._SOLVED["acct"] = b.solved_factor()
    with los.put(G, F, stock, how):
        return los.figures(G, F)


def textbook(b, worlds: list) -> dict:
    """The safety days by the reorder-point rule, with no walk read: a run is ordered to last the lead and one week on the forecast, plus the
    safety days at the forecast's average, and what the true sales then lack is lost, per run cover sold. The error is the walk's log-normal:
    weeks of a month share it, months are apart. Minimum runs are left out, which makes the days a little high. Decides nothing (S6)."""
    import seed_costing as c
    policy, mapes = c.stock_policy(), b.constant("group10_floors", "MAPE")
    span = {"in": 4, "co": 9}       # weeks: A5.29's lead and one planning week
    if any(c.A529_LEAD_WEEKS[m] + 1 != n for m, n in span.items()):
        raise RuntimeError(f"A5.29's leads are {c.A529_LEAD_WEEKS}, not the ones the ruling names")
    rng, ratio, spread = random.Random(BOOK_SEED), {}, {}
    for mode, n in span.items():
        shares = []
        for _ in range(BOOK_DRAWS):
            at, months = rng.random() * 365 / 12, defaultdict(int)
            for i in range(n):
                months[int((at + 7 * i) // (365 / 12))] += 1
            shares.append([v / n for v in months.values()])
        spread[mode] = round(math.sqrt(statistics.fmean(sum(x * x for x in v) for v in shares)), 3)
        gauss = [[rng.gauss(0, 1) for _ in v] for v in shares]
        for t, m in enumerate(mapes):
            sig = forecast_sigma(m)
            ratio[mode, t] = [BIAS * sum(x * math.exp(sig * g - sig * sig / 2) for x, g in zip(v, gs)) for v, gs in zip(shares, gauss)]
    asked = {(m, t): sum(x[f"{y} asked {m}"] for x in worlds) for t, y in enumerate(YEARS) for m in span}
    online = {(m, t): sum(x.get(f"{y} online asked {m}", 0.0) for x in worlds) for t, y in enumerate(YEARS) for m in span}

    def miss(days, mode, t):
        need = 7 * span[mode]
        short = statistics.fmean(max(0.0, need - need * a - BIAS * days) for a in ratio[mode, t])
        cover = c.RUNS_AROUND_THE_MEAN * (policy.goods[t] - days)
        return 100 * short / cover * (asked[mode, t] + online[mode, t]) / asked[mode, t]

    def over(days, modes):
        return statistics.fmean(sum(miss(days, m, t) * asked[m, t] for m in modes) / sum(asked[m, t] for m in modes) for t in range(3))

    def days_for(modes):
        if over(0.0, modes) <= DAYS_TARGET:
            return "does not reach at 0 days"
        lo, hi = 0.0, min(policy.goods) - 1
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if over(mid, modes) > DAYS_TARGET else (lo, mid)
        return round(hi, 1)
    return {"spread left of a month's": spread, "in-house days": days_for(["in"]), "co-packed days": days_for(["co"]), "both, one number": days_for(["in", "co"]),
            "its fill by year at 0, 7 and 18 days, %": {d: [round(100 - sum(miss(d, m, t) * asked[m, t] for m in span) / sum(asked[m, t] for m in span), 2) for t in range(3)] for d in (0, 7, 18)}}


def safety_days(b, built: list, fill: list, say) -> int:
    """One number of safety days for every size and year at which the forecast error alone gives A5.11's average miss (S1 to S8)."""
    import seed_costing as c
    seeds, policy, seen = SEEDS[:len(built)], c.stock_policy(), {}
    if abs(statistics.fmean(100 - f for f in fill) - DAYS_TARGET) > 5e-5:
        raise RuntimeError("the target written before the run is not A5.11's average miss")
    with ProcessPoolExecutor(4) as pool:
        def at(tenths, build=True):
            if (tenths, build) not in seen:
                seen[tenths, build] = list(pool.map(replay, [(s, True, None, build, False, tenths / 10) for s in seeds]))
                if build:
                    m = missed(seen[tenths, build])
                    say(f"{tenths / 10} days: fill {[round(100 - x, 4) for x in m]}, average miss {statistics.fmean(m):.4f}")
            return seen[tenths, build]
        off = lambda tenths: statistics.fmean(missed(at(tenths))) - DAYS_TARGET  # noqa: E731
        first = table(b, at(180), at(180, False))
        say("18 days, option 1 again:", first["fill, %"], first["finished goods $M"])
        if len(built) == len(SEEDS) and max(abs(a - z) for a, z in zip(first["fill, %"], DAYS_AT_18)) > 0.0051:
            say("18 days does not give option 1's printed fill again: stopped")
            return 1
        curve = [off(10 * d) for d in DAYS_CURVE]
        steady = all(x > y for x, y in zip(curve, curve[1:]))
        crossings = sum((x > 0) != (y > 0) for x, y in zip(curve, curve[1:]))
        say(f"the curve is steady: {steady}; it crosses the target {crossings} times")
        book = textbook(b, at(0))
        say("== the textbook route, which decides nothing\n" + json.dumps(book, indent=1))
        if curve[0] <= 0:
            say("DOES NOT REACH: at 0 safety days the fill is still above A5.11's")
            solved = 0
        elif not steady or crossings != 1:
            say("NOTHING SOLVED: the curve is not steady, or it does not cross the target once")
            return 0
        else:
            i = next(i for i, x in enumerate(curve) if x <= 0)
            lo, hi = 10 * DAYS_CURVE[i - 1], 10 * DAYS_CURVE[i]
            while hi - lo > 1:
                mid = (lo + hi) // 2
                lo, hi = (mid, hi) if off(mid) > 0 else (lo, mid)
            solved = min((lo, hi), key=lambda x: abs(off(x)))
        off(10 * round(solved / 10))
        worlds, t = at(solved), table(b, at(solved), at(solved, False))
        cover = [c.RUNS_AROUND_THE_MEAN * (g - solved / 10) for g in policy.goods]
        fills = [[100 - 100 * x.get(f"{y} missed", 0.0) / x[f"{y} asked"] for x in worlds] for y in YEARS]
        say(f"== {DAYS_NAME}: {solved / 10} days, one number, more likely low than high\n" + json.dumps(t, indent=1))
        say("inside A5.11's gate:", [abs(g - f) <= w for g, f, w in zip(t["fill, %"], fill, WIDTH)])
        say("runs a year:", [round(mean(worlds, f"{y} runs"), 1) for y in YEARS], "at 18 days", [round(mean(at(180), f"{y} runs"), 1) for y in YEARS])
        say("a run covers, days:", [round(x, 1) for x in cover], "half the shortest shelf life", min(c.SHELF_LIFE_MONTHS.values()) * 30 / 2)
        say("a world furthest from its year's average fill, points:", [round(max(abs(v - statistics.fmean(vs)) for v in vs), 2) for vs in fills])
        say("co-packed miss over in-house miss:", [round(a / z, 2) for a, z in zip(missed(worlds, " co"), missed(worlds, " in"))])
        stock = stock_file(worlds)
    say(f"STOCK {DAYS_NAME} {json.dumps(stock)}")
    with ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:
        for how, got in zip(("monthly", "average"), pool.map(ledger, [(stock, how) for how in ("monthly", "average")])):
            say(f"== the cash ledger on {DAYS_NAME}, {how}\n" + json.dumps(got, indent=1))
    return 0


def main(built: list) -> int:
    """`built`: each seed's child(), in order."""
    import realism_bundle
    say = lambda *x: print(*x, flush=True)  # noqa: E731
    b = realism_bundle.load()
    say("==", SAID)
    say("null test: sizes the walk refuses", sum(x["refused"] for x in built), "| units short with no cause", sum(x["null short"] for x in built),
        "| size-weeks whose stock is not simulate's", sum(x["apart"] for x in built))
    if any(x["null short"] or x["apart"] for x in built):
        return 1
    mapes = b.constant("group10_floors", "MAPE")
    say("forecast sigma", [round(forecast_sigma(m), 4) for m in mapes], "for MAPE", mapes, "and mean", BIAS)
    fill = [float(x) for x in b.constant("group10_floors", "A511_INTERNAL")]
    want = [100 - f for f in fill]
    say("A5.11", [round(f, 4) for f in fill], "gate +/-", WIDTH)
    tables = {n: (table(b, [x[n] for x in built], [x[f"{n}, no 40%"] for x in built]), stock_file([x[n] for x in built])) for n in ("as built", "never out")}
    for n, (t, _s) in tables.items():
        say(f"== {n}\n" + json.dumps(t, indent=1))
    if os.environ.get("STOCKOUT_SIZING") == "safety-days":
        return safety_days(b, built, fill, say)
    with ProcessPoolExecutor(4) as pool:
        # the null test again, in the pool's processes: they were started at one seed and replay thirty
        again = list(pool.map(replay, [(s, False, None, True, False) for s in SEEDS[:len(built)]]))
        apart = [s for s, x, y in zip(SEEDS, again, built) if any(abs(x.get(k, 0.0) - v) > 1e-6 * max(1.0, abs(v)) for k, v in y["never out"].items())]
        say("replayed with no cause, worlds that are not their own never-out world:", apart)
        if apart:
            return 1
        for name, (forecast, late) in {**OPTIONS, "what it would take": (True, True)}.items():
            ingredient = name == "what it would take"
            if ingredient:
                say("==", WHAT_IT_TAKES)
            read = lambda rates, build=True: list(pool.map(replay, [(s, forecast, rates, build, ingredient) for s in SEEDS[:len(built)]]))  # noqa: E731, B023
            rates = None
            if late:
                rates, worlds = solve(read, want, lambda r, m: say(f"{name}: chance {[round(x, 3) for x in r]} gives fill {[round(100 - x, 4) for x in m]}"),  # noqa: B023
                                      *((WITHOUT_MOST, 3.0) if ingredient else ()))
            else:
                worlds = read(None)
            t = table(b, worlds, read(rates, False))
            if forecast:
                off = [abs(m / 100 - a) for m, a in zip(t["the forecast's built MAPE, %"], mapes)] + [abs(m / 100 - (BIAS - 1)) for m in t["the forecast's built bias, %"]]
                if len(built) == len(SEEDS) and max(off) > MAPE_OFF:
                    say("the built forecast error is not A5.25's:", t["the forecast's built MAPE, %"], t["the forecast's built bias, %"])
                    return 1
            say(f"== {name}, chance {rates}\n" + json.dumps(t, indent=1))
            say("inside A5.11's gate:", [abs(g - f) <= w for g, f, w in zip(t["fill, %"], fill, WIDTH)])
            tables[name] = t, stock_file(worlds)
    for n, (_t, s) in tables.items():
        say(f"STOCK {n} {json.dumps(s)}")
    jobs = [(n, how) for n in tables for how in ("monthly", "average")]
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:
        for (n, how), got in zip(jobs, pool.map(ledger, [(tables[n][1], how) for n, how in jobs])):
            say(f"== the cash ledger on {n}, {how}\n" + json.dumps(got, indent=1))
    return 0
