"""What January and February read on bucket 3 alone in a right world, offline (owner queue 20261223-2358, point 7, for owner review). PYTEST_DONT_REWRITE

    python tests/spike_expectation.py --try FILE   # the same on two spent seeds, into FILE
    python tests/spike_expectation.py           # writes tests/fixtures/spike_expectation.json, about half an hour; reads no database

Bucket 3 keeps off every order where its type really happened, and those orders do not fall evenly over the year. Until 2026-12-24 that moved
its days, and a right world read off A7.19's multiple. The day is now drawn once (seed_deductions.land), so a centre should sit at the multiple.
It is still drawn and not assumed. Each world here is the two wholesale seeders' own main() on made-up sales (tests/po_world.py) that
follow the season, on seeds no close run uses. Their bucket 3 is then drawn again REDRAWS times, on fresh streams, on the orders that
world left it. A world's reading is the mean of those, so what is left between worlds is the events. Loads ship over in each at A5.13's rates, by the
step the build takes: the built worlds have them, and what goes short after one bunches in time (ruling 20261226-2350).

What it cannot see: the built world's own sales. Which sizes run out, and when, differ there, and no standard error here covers that.
Drawn once, last: after U10 closes, on the code the 30-seed run will use, before that run is read, and with FIRST_SEED's block registered in DECISIONS.
Which orders carry a real event, and the room left on each, still change until then. Never drawn again after a gate has read a built world.
Until then the gates wait (`waiting`): they read no world and neither pass nor fail. The fixture still holds seeds 3100 to 3163, whose worlds drew
the day again (owner queue 20261224-0155). They are spent and judge nothing.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import os
import random
import statistics
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
PATH = ROOT / "tests" / "fixtures" / "spike_expectation.json"
FIRST_SEED = 1870  # contract: not a registry value -- fresh seeds, registered before they are drawn; a close run's are 0 to 29
WORLDS = 64  # contract: not a registry value -- made-up worlds
REDRAWS = 30  # contract: not a registry value -- draws of bucket 3 in each
AT_ONCE = 4  # contract: not a registry value -- worlds built side by side
FAMILY = "bucket3_alone"  # 17(a)'s: these gates widen no other's


def seasonal_plan(accounts, price) -> list:
    """po_world's made-up sales with a pace a size, A10.16's spread, and the season on them: every size an account can take, until it leaves the catalogue."""
    import realism_bundle
    import seed_orders
    from seed_config import ALL_SKUS, CLUB_SKUS, DISCONTINUED, init_rng, takes
    from seed_season import week_index
    sigma, out = realism_bundle.load().constant("group10_floors", "SIGMA_VELOCITY"), []
    for i, a in enumerate(accounts):
        skus, pace = [p for p in ALL_SKUS + CLUB_SKUS if takes(a, p)], init_rng(FIRST_SEED + i)
        units = {}
        for p in skus:
            rate = 500 * pace.lognormvariate(0, sigma)      # made up: seed_orders scales an account to its dollars
            units[p["sku"]] = {w: rate * week_index(p["sku"], w) for w in seed_orders.week_ends()
                               if p["available_from"] < w < DISCONTINUED.get(p["sku"], date.max)}
        sales = seed_orders.Sales(a, units, {p["sku"]: p["available_from"] for p in skus},
                                  {p["sku"]: DISCONTINUED[p["sku"]] for p in skus if p["sku"] in DISCONTINUED})
        out += [(a, po) for po in seed_orders.plan_account(init_rng(100 + i), a, sales, lambda s, d, a=a: price(a, s, d))]
    return sorted(out, key=lambda x: (x[1].day, x[0], x[1].ship_to))


def _replay() -> dict[str, float]:
    """{gate: the reading expected of it} in the made-up world at CINDERHAVEN_RUN_SEED, in this process."""
    import bucket3
    import po_world
    import pytest
    import realism_bundle
    import seed_config
    import seed_deductions
    b, asked, drawn = realism_bundle.load(), [], seed_deductions.structural

    def kept(rng, *args):
        asked.append([list(x) if isinstance(x, list) else x for x in args])     # the seeder adds to its list of charges afterwards
        return drawn(rng, *args)
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(io.StringIO()):
        mp.setattr(po_world, "_plan", seasonal_plan)
        mp.setattr(po_world, "settle", po_world.settle_loaded)     # loads ship over at the rows' own rates, as in the build (ruling 20261226-2350)
        mp.setattr(seed_deductions, "structural", kept)
        po_world.build(mp)
        got = defaultdict(list)
        for i in range(REDRAWS):
            rows = {c: [r[1:] for r in drawn(random.Random(f"{seed_config.RUN_SEED}:{c}:{i}"), *args)]
                    for c, args in zip(bucket3.CARRIERS, asked, strict=True)}
            for name, v in bucket3.alone_spikes(b, rows).items():
                got[name].append(v)
    return {name: round(statistics.fmean(v), 5) for name, v in got.items()}


def _world(seed: int) -> dict:
    r = subprocess.run([sys.executable, __file__, "--world"], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise RuntimeError(f"seed {seed}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def waiting() -> str:
    """Why the spike gates may not read a world yet, or "" once the fixture holds FIRST_SEED's worlds."""
    drawn = list(load()["worlds"]) == [str(s) for s in range(FIRST_SEED, FIRST_SEED + WORLDS)]
    return "" if drawn else f"waiting for centres: seeds {FIRST_SEED} to {FIRST_SEED + WORLDS - 1} are not drawn"


def centres(found: dict | None = None) -> dict[str, tuple[float, float]]:
    """{gate: (centre, its se)}: the mean over the fixture's worlds."""
    worlds = list((found or load())["worlds"].values())
    read = {k: [w[k] for w in worlds] for k in worlds[0]}
    return {k: (statistics.fmean(v), statistics.stdev(v) / math.sqrt(len(v))) for k, v in read.items()}


def main(first: int, worlds: int, out: Path) -> None:
    seeds = range(first, first + worlds)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = {"redraws": REDRAWS, "worlds": dict(zip(map(str, seeds), pool.map(_world, seeds)))}
    for name, (c, se) in centres(found).items():
        print(f"  {name:<52}{c:.4f}  se {se:.4f}")
    out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a fixture over made-up worlds")
    if sys.argv[1:] == ["--world"]:
        print(json.dumps(_replay()))
    elif sys.argv[1:2] == ["--try"]:             # the script itself, on two spent seeds: writes where it is told, never the fixture
        main(3100, 2, Path(sys.argv[2]))
    else:
        main(FIRST_SEED, WORLDS, PATH)
