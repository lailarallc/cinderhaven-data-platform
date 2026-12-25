"""U11 slice 11: how many Subscribe & Save cancellations can disaster 1 take, by five readings of the owner's 12? Sizes a question; it settles nothing.

    python docs/sizing/keystroke_cancels.py 0-29                  on a runner, a few seconds a seed, four at a time

The owner accepted 12 cancellations between 12 and 18 August, "out of the year's own". The ruled method takes subscriptions of the item's size, cancelled in
2024, whose cancellation can move into the week without crossing one of their own box days. Run 51664169890: no run seed of 0 to 29 has 12 that way.
Nothing here changes the 12, the week or the method. It prints counts, one row a seed, and never the size.

- **a** the size's subscriptions cancelled in 2024 at all;
- **b** of those, the ones that can move under the ruled method;
- **c** b, and the ones cancelled after the week, brought forward to it. The boxes they had after the week are dropped, so the year loses
  orders it is signed at (A8.02). Beside it: the boxes the nearest 12 drop, and what those boxes leave after goods, parcel, handling and card, at the
  registry's rate for a subscription order that year;
- **d** the ruled method with any size, the item's own first;
- **e** the ruled method with a longer window: the fewest days either side of 12 August, and the fewest days from 12 August on, that give 12. Before 12
  August no listing is up, so a cancellation there has no cause in the script.

**Which keep "out of the year's own":** b, d and e. Only a date moves: the year's cancellations, its boxes and its dollars all hold. c takes the
cancellations from the year's own, but not the boxes: the year is short of them, or others are made up to replace them."""
from __future__ import annotations

import contextlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation")]
import keystroke_site  # noqa: E402

HEAD = ("seed", "a: in 2024", "b: can move", "c: cut short too", "its 12 drop, boxes", "and margin, $", "d: any size", "e: days either side", "e: days from 12 Aug")


def fewest_days(can, longest: int, need: int) -> int | None:
    """The smallest n from 0 to `longest` for which `can(n)` is at least `need`."""
    return next((n for n in range(longest + 1) if can(n) >= need), None)


def counts(site: dict, sku: str, box: float) -> dict:
    """One world's. `site`: seed_own_site.plan's; `box`: what a subscription order leaves that year, $."""
    import seed_case_pack as k
    s, rows, subs, orders = k.SCRIPTED, site["cancellations"], site["subscriptions"], site["orders"]
    size = {i: x for i, _who, x, *_ in subs}
    began = {i: date.fromisoformat(day) for i, _who, _x, _every, day, _status in subs}
    mine = {sub: date.fromisoformat(on) for _i, sub, on, _why in rows if size[sub] == sku and date.fromisoformat(on).year == s.cancel_from.year}
    can = [sub for _away, sub, *_ in k.movable(rows, subs, orders, sku)]
    boxes: dict[str, list[date]] = {}
    for o in orders:
        if o["subscription"] in mine:
            boxes.setdefault(o["subscription"], []).append(o["at"].date())
    later = sorted((on, sub) for sub, on in mine.items() if on > s.cancel_to and began[sub] < s.cancel_to and sub not in can)
    taken = [sub for _on, sub in later][:max(0, s.cancels - len(can))]
    dropped = sum(day > s.cancel_to for sub in taken for day in boxes.get(sub, []))

    ours = [o for o in orders if o["subscription"] in mine]

    def within(first: date, last: date) -> int:
        return len(k.movable(rows, subs, ours, sku, replace(s, cancel_from=first, cancel_to=last)))
    day, year = s.cancel_from, timedelta(days=1)
    return {"a": len(mine), "b": len(can), "c": len(can) + len(later), "boxes": dropped, "margin": round(dropped * box),
            "d": sum(len(k.movable(rows, subs, orders, x)) for x in sorted(set(size.values()))),
            "either": fewest_days(lambda n: within(day - n * year, day + n * year), (k.year_end(day) - day).days, s.cancels),
            "on": fewest_days(lambda n: within(day, day + n * year), (k.year_end(day) - day).days, s.cancels)}


def one() -> dict:
    import realism_bundle
    import seed_case_pack as k
    import seed_own_site
    from price_inversion_shops import doors
    b, sku = realism_bundle.load(), k.item()[1]
    if not sku:
        return {}
    box = b.constant("group8_dtc", "contribution_per_order")("subscription", b.constant("group9_ledger", "CASE_RATE"), 0.0, k.SCRIPTED.keyed.year - k.WINDOW_START.year)
    return counts(seed_own_site.plan(b, doors()), sku, box)


def said(found: dict[int, dict | None]) -> list[str]:
    cell = lambda v: "none" if v is None else str(v)  # noqa: E731
    rows = [HEAD] + [(str(seed), *(map(cell, v.values()) if v else ["could not be read" if v is None else "no item"])) for seed, v in found.items()]
    wide = [len(h) for h in HEAD]
    return ["  ".join(f"{x:>{w}}" for x, w in zip(row, wide)) for row in rows]


def main(args: list[str]) -> int:
    seeds = [n for a in args for lo, _, hi in [a.partition("-")] for n in range(int(lo), int(hi or lo) + 1)]
    if not seeds:
        raise SystemExit("name the run seeds")
    with ThreadPoolExecutor(keystroke_site.AT_ONCE) as pool:
        found = dict(zip(seeds, pool.map(lambda seed: keystroke_site.read(seed, __file__), seeds)))
    print("\n".join(said(found)), flush=True)
    return int(any(v is None for v in found.values()))


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--one"]:
        with contextlib.redirect_stdout(io.StringIO()):
            got = one()
        print(json.dumps(got))
        sys.exit()
    sys.exit(main(sys.argv[1:]))
