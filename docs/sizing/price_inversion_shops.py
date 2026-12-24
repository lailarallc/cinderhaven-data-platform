"""U11 slice 12: does every run seed's own site have the shops disaster 2's script asks for? (Ruling 20261224-1930, sections 3 and 7.)

    python docs/sizing/price_inversion_shops.py 0-29              on a runner, under a minute a seed

Seeds 0 to 29 are the worlds the close builds and signs, so that is where the four orders must hold.

The site's plan is drawn by run seed from its own streams, with the disaster's orders in it: no world is built and no database read. Two questions a seed:

1. Did the first shop place more than the owner's four orders before it moved to wholesale? A seed that is over is a STOP before the switch goes on.
2. Does one of the three shops also order without the code once the first window opens? Then no better shop was there to take.

It names seeds and prints no count of a seed's own. Nothing is picked again to make a seed pass. Exit 1 if any seed is over four, or could not be read."""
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
sys.path.insert(0, str(ROOT / "generation"))
AT_ONCE = 4


def verdict(orders, slots, s) -> dict[str, bool]:
    """`orders`: seed_price_inversion.own_site's; `slots`: script()'s."""
    import seed_price_inversion as p
    at = {o["at"]: o["email"] for o in orders if o["code"] == p.CODE}
    shops = [at[slot.resale[0]] for slot in slots]
    before = sum(o["email"] == shops[0] and o["at"].date() < slots[0].moved for o in orders)
    later = any(o["email"] in shops and o["code"] != p.CODE and o["at"].date() >= s.windows[0][0] for o in orders)
    return {"over": before > s.before, "under": before < s.before, "later": later}


def doors() -> list[tuple]:
    """seed_dtc's own query, (retailer, state, first authorized day), on the rows seed_shared would write."""
    import seed_config as c
    import seed_shared
    seed_shared.copy_rows = lambda *_a: None
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    listed = seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    where, first = {st["store_id"]: (st["retailer_id"], st["state"]) for st in stores}, {}
    for _sku, store, since, _gone in listed:
        first[where[store]] = min(since, first.get(where[store], since))
    # Postgres sorts an independent's empty retailer last
    return [(*k, d) for k, d in sorted(first.items(), key=lambda x: (x[0][0] is None, x[0][0] or "", x[0][1]))]


def one() -> dict[str, bool]:
    """This process's run seed."""
    import realism_bundle
    import seed_own_site
    import seed_own_site_after
    import seed_price_inversion as p
    b = realism_bundle.load()
    orders = seed_own_site.plan(b, doors())["orders"]
    seed_own_site_after.plan(b, orders)
    return verdict(p.own_site(b, orders), p.script(), p.SCRIPTED)


def read(seed: int) -> dict[str, bool] | None:
    r = subprocess.run([sys.executable, __file__, "--one"], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    return json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else None


def said(found: dict[int, dict | None]) -> list[str]:
    seeds = lambda some: ", ".join(map(str, some)) or "none"  # noqa: E731
    which = lambda k: [seed for seed, v in found.items() if v and v[k]]  # noqa: E731
    return [f"{len(found)} run seeds",
            f"the first shop placed more than four orders before it moved: {seeds(which('over'))}",
            f"fewer than four: {seeds(which('under'))}",
            f"a shop also orders without the code after the first window opens: {len(which('later'))} seeds ({seeds(which('later'))})",
            f"could not be read: {seeds(seed for seed, v in found.items() if v is None)}"]


def main(args: list[str]) -> int:
    seeds = [n for a in args for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    if not seeds:
        raise SystemExit("name the run seeds")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = dict(zip(seeds, pool.map(read, seeds)))
    print("\n".join(said(found)), flush=True)
    return int(any(v is None or v["over"] or v["under"] for v in found.values()))


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--one"]:
        with contextlib.redirect_stdout(io.StringIO()):
            got = one()
        print(json.dumps(got))
        sys.exit()
    sys.exit(main(sys.argv[1:]))
