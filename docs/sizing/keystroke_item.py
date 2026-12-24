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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / d) for d in ("generation", "vendor/realism")]
from seed_case_pack import CHAINS, ORIGINAL, STEPS, item, on_all_through, pick  # noqa: E402, F401  the rule itself lives with the disaster

AT_ONCE = 4


def one() -> int:
    """This process's run seed: its step."""
    return item()[0]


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
