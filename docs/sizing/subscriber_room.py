"""How near each seed comes to the own site's subscriber limit (owner, 2026-12-24: seed 3177 cannot be built). A subscriber's
box holds HELD of its own size, so a size's boxes in a year can ask for more than the year sells of it to subscribers, and
seed_own_site.plan refused, until make_room moved subscriptions off that size. The step itself runs on the seeder's own doors,
and is read from outside, as make_room finds each year and as it leaves it: no database, no world.

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/subscriber_room.py"

Only seeds already drawn are read. 3060 to 3089 are undrawn.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import NormalDist, mean, stdev

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
SEEDS = [*range(30), *range(3000, 3060), *range(3164, 3194)]


class _Done(Exception):
    """Every year's boxes are dealt; the customers and the orders' rows are not needed."""


def world() -> dict:
    """This process's run seed: {"year size": [units the year sells to subscribers, units their boxes hold, boxes, subscriptions that
    first ship that year]} before any moves, the moves, and what the step said if it refused."""
    import home_states
    import realism_bundle
    import seed_own_site as own
    units, ships, moved, said = [], [], [], None
    year_units, make_room = own.year_units, own.make_room

    def _units(*a):
        out = year_units(*a)
        units.append(out["subscription"])
        return out

    def _make_room(rng, sells, out, earlier, weights, year):
        was = {id(s): (s, s["sku"]) for s in out}
        ships.append((year - own.WINDOW_START.year, [(id(s), s["sku"]) for s in out]))
        make_room(rng, sells, out, earlier, weights, year)
        moved.extend(f"{year} {sku} to {s['sku']}" for s, sku in was.values() if s["sku"] != sku)

    def _customers(*_a):
        raise _Done
    own.year_units, own.make_room, own.customers = _units, _make_room, _customers
    where = home_states.doors()
    try:
        own.plan(realism_bundle.load(), where)
    except _Done:
        pass
    except ValueError as e:
        said = str(e)
    boxes, new, met = defaultdict(Counter), defaultdict(Counter), set()
    for t, out in ships:
        for i, sku in out:
            boxes[t][sku] += 1
            if i not in met:
                met.add(i)
                new[t][sku] += 1
    return {"said": said, "moved": moved, "room": {f"{own.WINDOW_START.year + t} {s}": [u.get(s, 0), own.HELD * boxes[t][s], boxes[t][s], new[t][s]]
                                   for t, u in enumerate(units) if t in boxes for s in sorted({*u, *boxes[t]})}}


def _read(seed: int) -> dict:
    r = subprocess.run([sys.executable, __file__, "--world"], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise RuntimeError(f"seed {seed}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def main(argv: list[str]) -> None:
    if argv == ["--world"]:
        print(json.dumps(world()))
        return
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        got = dict(zip(SEEDS, pool.map(_read, SEEDS)))
    share, whole = defaultdict(dict), [s for s, g in got.items() if not g["said"]]
    for seed, g in got.items():
        for k, (sells, holds, *_) in g["room"].items():
            if sells or holds:
                share[k][seed] = holds / sells if sells else 9.99
    print(f"{len(got)} seeds, {len(got) - len(whole)} refused")
    for seed, g in got.items():
        k = max((k for k in g["room"] if seed in share[k]), key=lambda k: share[k][seed])
        sells, holds, boxes, new = g["room"][k]
        print(f"seed {seed}: nearest {k}: sells {sells}, boxes hold {holds} ({share[k][seed]:.1%}), {boxes} boxes, {new} new; {g['said'] or 'builds'}"
              f"{', moving ' + '; '.join(g['moved']) if g['moved'] else ''}")
    print("size-years nearest the limit: mean share held, sd, highest, seeds over 90%, over 100%, chance of over 100% on a normal")
    for k, v in sorted(share.items(), key=lambda kv: -mean(kv[1].values()))[:25]:
        x = list(v.values())
        print(f"{k}: {mean(x):.1%} {stdev(x):.1%} {max(x):.1%} {sum(i > 0.9 for i in x)} {sum(i > 1 for i in x)} of {len(x)}"
              f" {1 - NormalDist(mean(x), stdev(x) or 1e-9).cdf(1):.2%}; sells {next(iter(got.values()))['room'].get(k, ['?'])[0]}")
    top = sorted(max(share[k][s] for k in g["room"] if s in share[k]) for s, g in got.items())
    print("each seed's highest share, sorted: " + " ".join(f"{x:.0%}" for x in top))


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main(sys.argv[1:])
