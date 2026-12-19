"""Week sigma's own bias, across saved worlds (ruled by the reviewer 2026-12-19, for owner review). PYTEST_DONT_REWRITE

    python tests/week_bias.py --worlds output/world_cache/<key> --out output/week_bias.json

Each saved world gives a design: its y1 weeks, every one (no truth is read, so the figure may be public), each door-SKU's rate, and the known factors under that world's own
run seed. Units are redrawn on that design by the generator's own law, Poisson(c m e) with e log-normal, mean one, and read by
scan_draws' own estimator. The world's own noise is never used. `draws` at SIGMA_WEEK give the bias; one draw a world at
each of PLANTED proves the corrected gate fails a generator off 0.30. WEEK_BIAS is registered before any gate reads it.
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import queue
import random
import statistics
import subprocess
import sys
import threading
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation")]

BASE_SEED = 20261219
PLANTED = (0.298, 0.302)


def design(seed: int, worlds: Path, out: Path) -> None:
    """In a process holding this world's run seed, on HARNESS_PG_PORT's database."""
    import harness
    import scan_draws
    import seed_runs
    import world_cache
    seed_runs.own_trends(seed)
    vals = harness.harness_values()
    harness.guard(vals)
    harness.apply_roles(vals)
    key = json.loads((worlds / f"seed-{seed}.json").read_text(encoding="utf-8"))["key"]
    world_cache.WorldCache(vals, key, worlds.parent).restore(seed, seed_runs._hash_world)
    with seed_runs._reader_conn() as conn, conn.cursor() as cur:  # a role that cannot read truth
        pairs = scan_draws.y1_pairs(cur, outages_out=False)
    rates = scan_draws.pair_rates(pairs)
    out.write_bytes(pickle.dumps([(bn, rates[k][1], [c for _u, c in obs]) for k, (bn, obs) in sorted(pairs.items())]))


def redraw(rows, sigma: float, rng: random.Random) -> float:
    """The estimator's raw reading of one world redrawn on `rows`, [(banner, rate, [known factor])], at `sigma`."""
    import scan_draws
    from seed_scan_data import poisson
    pairs = {i: (bn, [(poisson(rng, c * m * rng.lognormvariate(-sigma * sigma / 2, sigma)), c) for c in cs])
             for i, (bn, m, cs) in enumerate(rows)}
    return scan_draws.sigma_week(pairs, scan_draws.pair_rates(pairs))


def one(path: str, seed: int, sigma: float, i: int) -> tuple[int, float, float]:
    rows = pickle.loads(Path(path).read_bytes())
    return seed, sigma, redraw(rows, sigma, random.Random(f"{BASE_SEED}:{seed}:{sigma}:{i}"))


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--worlds", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--draws", type=int, default=7, help="redraws a world at SIGMA_WEEK")
    p.add_argument("--lanes", type=int, default=2)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--design", type=int, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.design is not None:
        design(a.design, a.worlds, a.out)
        return 0
    import harness
    import realism_bundle
    import seed_runs
    centre = realism_bundle.load().constant("group10_floors", "SIGMA_WEEK")
    seeds = sorted(int(f.stem.split("-")[1]) for f in a.worlds.glob("seed-*.json"))
    vals = harness.harness_values()
    ports = [seed_runs.lane_port(i, vals) for i in range(a.lanes)]
    seed_runs._check_lane_databases(ports)
    tmp = a.out.parent / "week_bias"
    tmp.mkdir(parents=True, exist_ok=True)
    todo: queue.SimpleQueue = queue.SimpleQueue()
    for s in seeds:
        todo.put(s)
    failed, jobs = [], []
    with ProcessPoolExecutor(a.workers) as pool:
        def lane(port: str) -> None:
            while not failed:
                try:
                    s = todo.get_nowait()
                except queue.Empty:
                    return
                f = tmp / f"design-{s}.pickle"
                r = subprocess.run([sys.executable, __file__, "--worlds", str(a.worlds), "--out", str(f), "--design", str(s)],
                                   cwd=ROOT, env={**os.environ, "HARNESS_PG_PORT": port, "CINDERHAVEN_RUN_SEED": str(s)})
                if r.returncode:
                    failed.append(s)
                    return
                jobs.extend(pool.submit(one, str(f), s, centre, i) for i in range(a.draws))
                jobs.extend(pool.submit(one, str(f), s, x, 0) for x in PLANTED)
                print(f"seed {s}: design read", flush=True)
        threads = [threading.Thread(target=lane, args=(port,)) for port in ports]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if failed:
            print(f"stopped at {failed}", file=sys.stderr)
            return 1
        got = sorted(j.result() for j in jobs)
    at = [(s, v) for s, x, v in got if x == centre]
    by = {s: statistics.fmean(v for t, v in at if t == s) for s in seeds}
    v = [x for _s, x in at]
    se = statistics.stdev(by.values()) / len(by) ** 0.5  # worlds are the independent unit
    bias = statistics.fmean(v) - centre
    res = {"base_seed": BASE_SEED, "worlds": len(seeds), "draws": len(v), "mean": statistics.fmean(v), "se": se, "bias": bias,
           "between_worlds_sd": statistics.stdev(by.values()), "by_world": by,
           "planted": {str(x): {s: r for s, y, r in got if y == x} for x in PLANTED}}
    a.out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print({k: res[k] for k in ("worlds", "draws", "mean", "se", "bias", "between_worlds_sd")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
