"""U11 slice 11: which run seeds can carry disaster 1? Every check that needs no built world (rulings 20261224-2330, details 2, 4 and 6, and 20261225-0100,
section 4, point 2: they are counted, and their worlds ruled, before any world is built with the switch on).

    python docs/sizing/keystroke_site.py 0-29                     on a runner, under a minute a seed

Seeds 0 to 29 are the worlds the close builds and signs. The site's plan, Amazon's, the stores and the shelves are drawn by run seed from their own streams: no world
is built and no database read. Seven questions a seed, each one a check a world comes back on:

1. Are there 12 subscriptions of the size to leave in the week of 12 to 18 August: the ones whose 2024 cancellation can move into it without crossing one of
   their own box days, and the ones begun before it that would have left later in 2024 (owner, 2026-12-24)? Ruling 20261225-0230 expects run seed 12 alone
   to have too few. It then builds with disaster 1 off and says so, and its "1" here is no surprise. Any other seed is one, and comes back.
2. Does the three weeks' window hold enough one-time orders of the size to make the 30%?
3. Do the site and Amazon together lose no more than 2,000 jars?
4. Does each moved order, on the site and on Amazon, have a later day in the year on which its sizes are still sold?
5. Has every center 60 stores with the size on the shelf that week? Which center the disaster takes is known only once the orders are planned, so a seed
   named here comes back only if that center is a small one. A store the size never reached (A7.14's void) does not count.
6. Is the resellers' $5.49 under the size's shelf at Walmart, at Kroger and Sprouts where they list it, and under the brand's own price on Amazon?
7. Does no moved order, on the site or on Amazon, cross the first or last day of a period the canon prints? One that does moves a printed figure.

Not counted here, because they need the orders or the plant: whether an order stands and when it arrives, whether the plant can short what is left of the
cut lines, whether the year's pool holds the deduction, whether the chain's year holds the surge, and whether the plant decides a stockout week differently.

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
        "jars": "the site and Amazon together lose more than 2,000 jars", "landing": "a moved order has no later day its sizes are still sold on",
        "stores": "a center has fewer than 60 stores with the size on the shelf", "shelf": "$5.49 is not under every shelf the size is on",
        "printed": "a moved order crosses the edge of a period the canon prints"}


def failed(site: dict, sku: str, on_amazon=lambda: []) -> list[str]:
    """Which of ASKS this site fails. `site`: seed_own_site.plan's; its orders move. `on_amazon`: gives seed_case_pack.lost_on_amazon's."""
    import seed_case_pack as k
    out, amazon = [], 0
    try:
        amazon = sum(jars for _, jars in on_amazon())
    except k.ComesBack as e:
        out.append(e.why)
    try:
        k.lost_orders(site["orders"], sku)
    except k.ComesBack:
        out.append("orders")
    else:
        try:
            k.move_orders(site["orders"], sku, amazon=amazon)
        except k.ComesBack as e:
            out.append(e.why)
    try:
        k.leave(site["cancellations"], site["subscriptions"], site["orders"], sku)
    except k.ComesBack as e:
        out.append(e.why)
    return out


def fewest(sku: str, stores: list[dict], listed: list[tuple], centers: int) -> int:
    """The fewest stores with the size on the shelf that any of Walmart's centers serves. `stores`, `listed`: seed_shared's."""
    import seed_case_pack as k
    from seed_void_patterns import never_stocked
    day, week = k.SCRIPTED.keyed, k.SURGE_WEEK
    where = {s["store_id"]: (s["retailer_id"], s["region"], s["state"]) for s in stores}
    open_ = {store for _, store, since, gone in listed if where[store][0] == k.WALMART and since <= day and (gone is None or gone > day)}
    void = never_stocked(listed, where)
    has = {store for size, store, since, gone in listed if size == sku and since <= week and (gone is None or gone > k.LAST) and (size, store) not in void}
    return min(len(has & set(served)) for served in k.runs([(*where[s][1:], s) for s in open_], centers))


def shelves() -> tuple[list[dict], list[tuple]]:
    """This run seed's stores and listings, on the rows seed_shared would write."""
    import seed_config as c
    import seed_shared
    seed_shared.copy_rows = lambda *_a: None
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    return stores, seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)


def one() -> tuple[list[str], list[str]]:
    """This process's run seed: (what it fails, which of LEGS it has)."""
    import realism_bundle
    import seed_case_pack as k
    import seed_orders
    import seed_own_site
    from price_inversion_shops import doors
    b, (step, sku) = realism_bundle.load(), k.item()
    if not sku:
        return [], []
    centers = seed_orders.ship_tos("Walmart", k.SCRIPTED.keyed.year - k.WINDOW_START.year, b)
    site = failed(seed_own_site.plan(b, doors()), sku, lambda: k.lost_on_amazon(b, sku))
    return ([*dict.fromkeys(site), *["stores"] * (fewest(sku, *shelves(), centers) < k.SCRIPTED.dry),
             *["shelf"] * (not k.under_the_shelf(sku, step))], ["disaster", *["amazon"] * k.sold_on_amazon(sku)])


def read(seed: int, script: str = __file__):
    """What one run seed's process prints last, or None if it failed."""
    r = subprocess.run([sys.executable, script, "--one"], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    return json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else None


LEGS = {"disaster": "worlds with the disaster", "amazon": "worlds with its Amazon leg"}


def said(found: dict[int, tuple | None]) -> list[str]:
    seeds = lambda some: ", ".join(map(str, some)) or "none"  # noqa: E731
    return [f"{len(found)} run seeds", *(f"{what}: {seeds(s for s, v in found.items() if v and ask in v[0])}" for ask, what in ASKS.items()),
            *(f"{what}: {seeds(s for s, v in found.items() if v and leg in v[1])}" for leg, what in LEGS.items()),
            f"could not be read: {seeds(s for s, v in found.items() if v is None)}"]


def main(args: list[str]) -> int:
    seeds = [n for a in args for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    if not seeds:
        raise SystemExit("name the run seeds")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = dict(zip(seeds, pool.map(read, seeds)))
    print("\n".join(said(found)), flush=True)
    return int(any(v is None or v[0] for v in found.values()))


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--one"]:
        with contextlib.redirect_stdout(io.StringIO()):
            got = one()
        print(json.dumps(got))
        sys.exit()
    sys.exit(main(sys.argv[1:]))
