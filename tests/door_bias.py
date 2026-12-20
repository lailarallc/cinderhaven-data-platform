"""Door sigma's own bias, across 30 built worlds (ruled by the reviewer 2026-12-19, for owner review). PYTEST_DONT_REWRITE

    gh workflow run seed-runs.yml --ref <branch> -f tier=bias      (tests/ci_seeds.py bias, beside tests/week_bias.py)

A world gives a layout: each (SKU, banner) cell's mean y1 rate over all its door-SKUs, the ones that sold nothing among
them, and each door-SKU's weeks and known factors. No truth is read, so every week is in and the figure may be public.
Units are redrawn by the generator's law, Poisson(c m d e): d the door term, ONE log-normal at the sigma drawn, mean one,
and e the week term at SIGMA_WEEK. sigma_door reads them with the raw week figure, as the gate does.

A door's own rate, its ACV and the seeder's split of SIGMA_DOOR between ACV and an independent draw never enter the
redraw: a generator with the wrong split or the wrong ACV spread would then sit on both sides and cancel. What each world's
stores carry of ACV spread is read beside it (`acv_spread`), against A7.01's, and never feeds the figure.

Beside the bias: one draw a world at each of PLANTED, judged by the close run's own rule, must fail; and one draw a world
with weeks dropped at random at A7.14's supplier-caused rate, a disclosure, since the gate leaves outage weeks out and
this cannot. DOOR_BIAS is registered before any gate reads it.
"""
from __future__ import annotations

import math
import random
import statistics
from types import SimpleNamespace

BASE_SEED = 20261219
DRAWS = 7  # redraws a world at SIGMA_DOOR
PLANTED = (0.50, 0.53, 0.57, 0.60)


def layout(pairs) -> list:
    """[((sku, banner), the cell's mean rate, [known factor])], a door-SKU a row."""
    import scan_draws
    cells: dict = {}
    for (sku, store), r in sorted(scan_draws.pair_rates(pairs).items()):
        cells.setdefault((sku, r[0]), []).append(r[1])
    mean = {k: statistics.fmean(v) for k, v in cells.items()}
    return [((sku, bn), mean[sku, bn], sorted(c for _u, c in obs)) for (sku, _store), (bn, obs) in sorted(pairs.items())]


def redraw(rows, door: float, week: float, rng: random.Random, drop: float = 0.0, drop_rng: random.Random | None = None) -> float:
    """The estimator's raw reading of one layout redrawn at `door` and `week`; each week left out at odds `drop`."""
    import scan_draws
    from seed_scan_data import poisson
    pairs = {}
    for i, ((sku, bn), mean, cs) in enumerate(rows):
        m = mean * rng.lognormvariate(-door * door / 2, door)
        obs = [(poisson(rng, c * m * rng.lognormvariate(-week * week / 2, week)), c) for c in cs]
        if drop:
            obs = [o for o in obs if drop_rng.random() >= drop]
        pairs[sku, i] = (bn, obs)
    rates = scan_draws.pair_rates(pairs)
    return scan_draws.sigma_door(rates, scan_draws.sigma_week(pairs, rates))


def acv_spread(pairs, acv: dict) -> float:
    """The log-sd of store ACV within a cell, on the door-SKUs and the degrees of freedom sigma_door pools."""
    import scan_draws
    cells: dict = {}
    for (sku, store), r in scan_draws.pair_rates(pairs).items():
        if r[1] > 0:
            cells.setdefault((sku, r[0]), []).append(math.log(acv[store]))
    cells = {k: v for k, v in cells.items() if len(v) > 1}
    return math.sqrt(sum(statistics.variance(v) * (len(v) - 1) for v in cells.values())
                     / sum(len(v) - 1 for v in cells.values()))


def readings(seed: int, door: float, week: float, drop: float) -> dict:
    """One world: its redraws as [seed, the sigma drawn at, the reading], the one with weeks dropped, its ACV spread."""
    import scan_draws
    import seed_runs
    seed_runs.own_trends(seed)
    with seed_runs._reader_conn() as conn, conn.cursor() as cur:  # a role that cannot read truth
        pairs = scan_draws.y1_pairs(cur, outages_out=False)
        cur.execute("SELECT store_id, acv_musd FROM raw.stores")
        acv = {s: float(a) for s, a in cur.fetchall()}
    rows = layout(pairs)
    stream = lambda sigma, i: random.Random(f"door:{BASE_SEED}:{seed}:{sigma}:{i}")  # noqa: E731
    return {"draws": [[seed, sigma, redraw(rows, sigma, week, stream(sigma, i))]
                      for sigma, i in [(door, i) for i in range(DRAWS)] + [(x, 0) for x in PLANTED]],
            "dropped": [seed, drop, redraw(rows, door, week, stream(door, 0), drop, random.Random(f"drop:{BASE_SEED}:{seed}"))],
            "acv": [seed, acv_spread(pairs, acv)]}


def summary(worlds: list[dict], door: float, acv_sd: float, k: int) -> dict:
    """The bias over the worlds, the independent unit; what the corrected gate says of each planted sigma, under the close
    run's rule with `k` gates in the family; and the two readings that never feed the bias."""
    import seed_runs
    got = [r for w in worlds for r in w["draws"]]
    by = {s: [v for t, x, v in got if t == s and x == door] for s in sorted({r[0] for r in got})}
    means = [statistics.fmean(v) for v in by.values()]
    mean, root = statistics.fmean(means), len(means) ** 0.5
    bias = mean - door
    gate = SimpleNamespace(centre=door)
    judged = {x: seed_runs.judge_mean(gate, [v - bias for _s, y, v in got if y == x], k) for x in PLANTED}
    moved = [w["dropped"][2] - by[w["dropped"][0]][0] for w in worlds]   # against the same draw with its weeks in
    acv = [w["acv"][1] for w in worlds]
    acv_se = statistics.stdev(acv) / root
    return {"base_seed": BASE_SEED, "worlds": len(means), "draws": DRAWS * len(means), "mean": mean,
            "se": statistics.stdev(means) / root, "bias": bias, "between_worlds_sd": statistics.stdev(means),
            "planted": {str(x): {"corrected_mean": v["mean"], "fails": not v["passed"]} for x, v in judged.items()},
            "weeks_dropped": {"rate": worlds[0]["dropped"][1], "moves_the_reading_by": statistics.fmean(moved),
                              "se": statistics.stdev(moved) / root},
            "store_acv_log_sd": {"registered": acv_sd, "mean": statistics.fmean(acv), "se": acv_se,
                                 "off_by_more_than_2_se": abs(statistics.fmean(acv) - acv_sd) > 2 * acv_se}}
