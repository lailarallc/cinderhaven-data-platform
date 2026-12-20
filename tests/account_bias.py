"""The account sigma's own bias at the planted factor (ruling 20261221-0030, condition 4, for owner review). PYTEST_DONT_REWRITE

    python tests/account_bias.py        # writes tests/fixtures/account_bias.json; reads no database, builds no world

`scan_draws.two_way` reads the account factor from the y1 (size, banner) cells' log mean rates, on the residual degrees of
freedom of a two-way fit. Its square root reads low on a layout this small. The bias is measured on the window-start y1
layouts of the close run's 30 seeds, from the seeders' own offline shelf plan: cells and their door counts, never-stocked
pairs out (they have no rows to read), Costco and the launches out, as `scan_draws.y1_pairs` takes them. No sales and no
truth are read. Each redraw puts sizes at A10.16's sigma, the factor at A11.21's solved sigma, and doors at A11.27's, and
reads it with the gate's own estimator. ACCOUNT_BIAS (tests/scan_draws.py) is that reading's mean miss, registered before any
gate reads it, and applied in the reported figure only."""
from __future__ import annotations

import json
import math
import os
import random
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
PATH = ROOT / "tests" / "fixtures" / "account_bias.json"
SEEDS = range(30)  # contract: not a registry value -- the close run's seeds
REDRAWS = 67  # contract: not a registry value -- redraws a layout; 30 layouts give the ruling's 2,000 and more
BASE_SEED = 20261221  # contract: not a registry value -- a random seed
AT_ONCE = 6  # contract: not a registry value -- layouts worked out side by side on this PC


def factor_sigma(b=None) -> float:
    """A11.21's solved factor, read by name (ruling 20261220-2345, condition 2)."""
    import realism_bundle
    return (b or realism_bundle.load()).printed("group11_compliance", "A11.21",
                                                "the factor on the window and the spread it leaves, row")[0]


def layout(seed: int) -> dict:
    """{banner: [[size, door-SKUs]]} for one run seed's window-start y1 cells, in its own process."""
    from datetime import date

    import seed_config as c
    import seed_shared
    import seed_void_patterns as voids
    assert c.RUN_SEED == seed
    rows = {}
    seed_shared.copy_rows = lambda cur, table, cols, data: rows.__setitem__(table, data)
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    day = lambda x: x if x is None or isinstance(x, date) else date.fromisoformat(x)  # noqa: E731
    pairs = [(r[0], r[1], day(r[2]), day(r[3])) for r in rows["raw.distribution_log"]]
    never = voids.never_stocked(pairs, {s["store_id"]: (s["retailer_id"], s["region"], s["state"]) for s in stores})
    banner, launch = {s["store_id"]: s["banner"] for s in stores}, {p["sku"] for p in c.LAUNCH_SKUS}
    first: dict = {}
    for sku, store, since, _gone in pairs:
        first[sku, store] = min(first.get((sku, store), since), since)
    cells: dict = {}
    for (sku, store), since in first.items():
        if since <= c.WINDOW_START and sku not in launch and banner[store] != "Costco" and (sku, store) not in never:
            cells[sku, banner[store]] = cells.get((sku, banner[store]), 0) + 1
    out: dict = {}
    for (sku, bn), n in sorted(cells.items()):
        out.setdefault(bn, []).append([sku, n])
    return out


def redraw(cells: dict, factor: float, catalogue: float, door: float, rng: random.Random) -> float:
    """two_way's raw account reading of one layout redrawn at the given sigmas."""
    import scan_draws
    sizes = sorted({s for v in cells.values() for s, _n in v})
    size = {s: rng.gauss(-catalogue ** 2 / 2, catalogue) for s in sizes}
    rates = {}
    for bn, row in sorted(cells.items()):
        for s, n in row:
            f = rng.gauss(-factor ** 2 / 2, factor)
            for d in range(n):
                rates[s, f"{bn}-{d}"] = (bn, math.exp(size[s] + f + rng.gauss(-door ** 2 / 2, door)))
    return scan_draws.two_way(rates, door)[0]


def _layout_in_its_own_process(seed: int) -> dict:
    r = subprocess.run([sys.executable, __file__, "--layout", str(seed)], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise RuntimeError(f"seed {seed}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def main() -> None:
    if sys.argv[1:2] == ["--layout"]:
        print(json.dumps(layout(int(sys.argv[2]))))
        return
    import realism_bundle
    b = realism_bundle.load()
    F = lambda n: b.constant("group10_floors", n)  # noqa: E731
    factor, catalogue, door = factor_sigma(b), F("SIGMA_VELOCITY"), F("SIGMA_DOOR")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        layouts = dict(zip(SEEDS, pool.map(_layout_in_its_own_process, SEEDS)))
    reads = {s: [redraw(cells, factor, catalogue, door, random.Random(BASE_SEED * 100 + 100 * s + i)) for i in range(REDRAWS)]
             for s, cells in layouts.items()}
    every = [x for v in reads.values() for x in v]
    found = {"factor": factor, "draws": len(every), "mean": statistics.fmean(every),
             "se": statistics.stdev(every) / math.sqrt(len(every)), "bias": statistics.fmean(every) - factor,
             "cells": {str(s): sum(len(v) for v in c.values()) for s, c in layouts.items()}}
    PATH.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({k: v for k, v in found.items() if k != "cells"}, "cells a layout:", min(found["cells"].values()), "to",
          max(found["cells"].values()))


if __name__ == "__main__":
    main()
