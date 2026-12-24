"""U11 slice 11: can every run seed's own site carry disaster 1's part? (Ruling 20261224-2330, details 4 and 6, and the plan's section 5.)

    python docs/sizing/keystroke_site.py 0-29                     on a runner, under a minute a seed

Seeds 0 to 29 are the worlds the close builds and signs. The site's plan is drawn by run seed from its own streams: no world is built and no database
read. Four questions a seed, each one a check that stops that world's build:

1. Are there 12 subscriptions of the size whose 2024 cancellation can move into 12 to 18 August without crossing one of their own box days?
2. Does the three weeks' window hold enough one-time orders of the size to make the 30%?
3. Does the site alone lose no more than the 2,000 jars it shares with Amazon? Amazon's part waits for build c, so this is half the question.
4. Does each moved order have a later day in the year on which its sizes are still sold?

It names seeds and prints no count of a seed's own, and never the item. No scripted value is changed after it runs. Exit 1 if a seed fails one, or
could not be read."""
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
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation")]
AT_ONCE = 4
ASKS = {"cancels": "fewer than 12 subscriptions can be cancelled in the week", "orders": "too few one-time orders of the size to make the 30%",
        "jars": "the site alone loses more than 2,000 jars", "landing": "a moved order has no later day its sizes are still sold on"}


def failed(site: dict, sku: str) -> list[str]:
    """Which of ASKS this site fails. `site`: seed_own_site.plan's; its orders move."""
    import seed_case_pack as k
    out = []
    try:
        k.lost_orders(site["orders"], sku)
    except k.ComesBack:
        out.append("orders")
    else:
        try:
            k.move_orders(site["orders"], sku)
        except k.ComesBack as e:
            out.append("jars" if "jars" in str(e) else "landing")
    if len(k.movable(site["cancellations"], site["subscriptions"], site["orders"], sku)) < k.SCRIPTED.cancels:
        out.append("cancels")
    return out


def one() -> list[str]:
    """This process's run seed."""
    import realism_bundle
    import seed_case_pack as k
    import seed_own_site
    from price_inversion_shops import doors
    sku = k.item()[1]
    return failed(seed_own_site.plan(realism_bundle.load(), doors()), sku) if sku else []


def read(seed: int) -> list[str] | None:
    r = subprocess.run([sys.executable, __file__, "--one"], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    return json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else None


def said(found: dict[int, list | None]) -> list[str]:
    seeds = lambda some: ", ".join(map(str, some)) or "none"  # noqa: E731
    return [f"{len(found)} run seeds", *(f"{what}: {seeds(s for s, v in found.items() if v and ask in v)}" for ask, what in ASKS.items()),
            f"could not be read: {seeds(s for s, v in found.items() if v is None)}"]


def main(args: list[str]) -> int:
    seeds = [n for a in args for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    if not seeds:
        raise SystemExit("name the run seeds")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = dict(zip(seeds, pool.map(read, seeds)))
    print("\n".join(said(found)), flush=True)
    return int(any(v is None or v for v in found.values()))


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--one"]:
        with contextlib.redirect_stdout(io.StringIO()):
            got = one()
        print(json.dumps(got))
        sys.exit()
    sys.exit(main(sys.argv[1:]))
