"""Week sigma's own bias, across 30 built worlds (ruled by the reviewer 2026-12-19, for owner review). PYTEST_DONT_REWRITE

    gh workflow run seed-runs.yml --ref <branch> -f tier=bias      (tests/ci_seeds.py bias)

Each world gives a design: its y1 weeks, every one (no truth is read, so the figure may be public), each door-SKU's rate, and the known factors under that world's own
run seed. Units are redrawn on that design by the generator's own law, Poisson(c m e) with e log-normal, mean one, and read by
scan_draws' own estimator. The world's own noise is never used. DRAWS at SIGMA_WEEK give the bias; one draw a world at
each of PLANTED proves the corrected gate fails a generator off 0.30. WEEK_BIAS is registered before any gate reads it.
"""
from __future__ import annotations

import random
import statistics

BASE_SEED = 20261219
PLANTED = (0.298, 0.302)
DRAWS = 7  # redraws a world at SIGMA_WEEK


def design(seed: int) -> list:
    """[(banner, rate, [known factor])] of the world this process's database holds, read under its own run seed."""
    import scan_draws
    import seed_runs
    seed_runs.own_trends(seed)
    with seed_runs._reader_conn() as conn, conn.cursor() as cur:  # a role that cannot read truth
        pairs = scan_draws.y1_pairs(cur, outages_out=False)
    rates = scan_draws.pair_rates(pairs)
    return [(bn, rates[k][1], sorted(c for _u, c in obs)) for k, (bn, obs) in sorted(pairs.items())]


def redraw(rows, sigma: float, rng: random.Random) -> float:
    """The estimator's raw reading of one world redrawn on `rows`, [(banner, rate, [known factor])], at `sigma`."""
    import scan_draws
    from seed_scan_data import poisson
    pairs = {i: (bn, [(poisson(rng, c * m * rng.lognormvariate(-sigma * sigma / 2, sigma)), c) for c in cs])
             for i, (bn, m, cs) in enumerate(rows)}
    return scan_draws.sigma_week(pairs, scan_draws.pair_rates(pairs))


def readings(seed: int, centre: float) -> list[tuple[int, float, float]]:
    """One world's redraws: (seed, the sigma drawn at, the estimator's reading)."""
    rows = design(seed)
    return [(seed, sigma, redraw(rows, sigma, random.Random(f"{BASE_SEED}:{seed}:{sigma}:{i}")))
            for sigma, i in [(centre, i) for i in range(DRAWS)] + [(x, 0) for x in PLANTED]]


def summary(got: list[tuple[int, float, float]], centre: float) -> dict:
    """The bias over the worlds, the independent unit, and where the estimator reads each planted sigma."""
    seeds = sorted({s for s, _x, _v in got})
    by = {s: statistics.fmean(v for t, x, v in got if t == s and x == centre) for s in seeds}
    mean = statistics.fmean(by.values())
    sd = statistics.stdev(by.values())
    return {"base_seed": BASE_SEED, "worlds": len(seeds), "draws": DRAWS * len(seeds), "mean": mean,
            "se": sd / len(seeds) ** 0.5, "bias": mean - centre, "between_worlds_sd": sd,
            "planted": {str(x): {"mean": statistics.fmean(v for _s, y, v in got if y == x),
                                 "sd": statistics.stdev(v for _s, y, v in got if y == x)} for x in PLANTED}}
