"""U11 slice 11: in how many run seeds does the case-pack disaster have an item to happen to? (Ruling 20261224-2130, S1.)

    python docs/sizing/keystroke_item.py 0-29                     on a runner, a few seconds a seed

Which sizes a chain carries is drawn by run seed, so a rule picks the item. The ruling wrote the order down before this count was run, and it is not
changed after. An item packs 12, is made in-house and stays on each chain's list for all of weeks 32 to 39 of 2024. The first step with one is the
world's, and the lowest code inside it is the item:

1. the original item, AS-001 in 12 oz, at Walmart, Kroger and Sprouts;
2. another size at all three;
3. a size at Walmart and Kroger;
4. a size at Walmart and Sprouts;
5. a size at Walmart alone;
6. none: that world has no such disaster.

The original item has the lowest code there is, so it is also first inside steps 3 to 5. Only the shelf plan is drawn, a process a seed: no world is
built and no database read. It prints counts and seeds, never the item. Exit 1 if a seed could not be read."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / d) for d in ("generation", "vendor/realism")]
AT_ONCE = 4
ORIGINAL = "CHP-AS-001-S"                # A3.14's item
PACK = 12                                # A3.14: 144 is a dozen cases of a dozen
FIRST, LAST = date(2024, 8, 5), date(2024, 9, 28)      # week 32's Monday, the Saturday that ends week 39
CHAINS = ("Walmart", "Kroger", "Sprouts")
STEPS = ("AS-001 at all three chains", "another size at all three", "Walmart and Kroger", "Walmart and Sprouts", "Walmart alone", "none")


def on_all_through(shelf) -> set[str]:
    """The sizes of one chain's list, [(size, first day, first day off it or None, ...)], that are on it from FIRST to LAST."""
    return {size for size, since, gone, *_ in shelf if since <= FIRST and (gone is None or gone > LAST)}


def pick(on: dict[str, set[str]], fits: set[str]) -> tuple[int, str | None]:
    """(the step in STEPS, the item). `on`: each chain's sizes; `fits`: the sizes that pack 12 and are made in-house."""
    walmart, kroger, sprouts = (on[c] & fits for c in CHAINS)
    everywhere = walmart & kroger & sprouts
    if ORIGINAL in everywhere:
        return 0, ORIGINAL
    for step, sizes in enumerate((everywhere, walmart & kroger, walmart & sprouts, walmart), 1):
        if sizes:
            return step, min(sizes)
    return len(STEPS) - 1, None


def one() -> int:
    """This process's run seed: its step."""
    import shelf_plan
    from seed_config import ALL_SKUS, LAUNCH_SKUS
    fits = {p["sku"] for p in ALL_SKUS + LAUNCH_SKUS if p["case_pack_qty"] == PACK and p["mode"] == "in"}
    return pick({c: on_all_through(shelf_plan.chain_shelf(c)) for c in CHAINS}, fits)[0]


def read(seed: int) -> int | None:
    r = subprocess.run([sys.executable, __file__, "--one"], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    return json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else None


def said(found: dict[int, int | None]) -> list[str]:
    def line(name, step):
        seeds = [s for s, got in found.items() if got == step]
        return f"{name}: {len(seeds)} ({', '.join(map(str, seeds)) or 'no seed'})"
    return [f"{len(found)} run seeds", *(line(name, i) for i, name in enumerate(STEPS)), line("could not be read", None)]


def main(args: list[str]) -> int:
    seeds = [n for a in args for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    if not seeds:
        raise SystemExit("name the run seeds")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = dict(zip(seeds, pool.map(read, seeds)))
    print("\n".join(said(found)), flush=True)
    return int(None in found.values())


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--one"]:
        with contextlib.redirect_stdout(io.StringIO()):
            got = one()
        print(json.dumps(got))
        sys.exit()
    sys.exit(main(sys.argv[1:]))
