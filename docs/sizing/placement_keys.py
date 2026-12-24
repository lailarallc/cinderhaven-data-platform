"""What placing each structural deduction on draws of its own moved (rulings 20261224-1745 and 20261224-1830). seed_deductions.land beside the pick it
replaced, which is written out here (`in_turn`).

land draws a deduction's day, then its order among those that can carry it, by their dollars. Until the ruling one shared number pointed into the list of
those orders, so one order more or fewer on it moved every pick past it, and freeing one load redealt the deductions of its type. Now each order
has its own exponential draw for each deduction, over its dollars, and the shortest wait wins: the same chances, and an order that joins moves
only what it wins.

Both are run on the rows the two seeders place on tests/po_world.py's made-up sales, bucket 3's and the partners' own errors, with nothing changed
and then with a few loads freed, one after another. No type and no cent may differ, and a day only after a deduction found no order on its first
one: the second look used to take two more draws off the shared stream, so every later day moved with it.

    seed=5000 docs/sizing/placement_keys.py        by hand on GitHub: single errors are placed, so never a built seed
"""
from __future__ import annotations

import contextlib
import io
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import seed_deductions as sd  # noqa: E402

FREED = 10          # loads freed in turn, spread over the list
KIND = "damaged_unsaleables"
LAND = sd.land


def in_turn(rng, weight, span, value, fits, _row, _names):
    """land as it was until ruling 20261224-1830."""
    left = list(weight)
    while any(left):
        n = rng.choices(range(len(left)), weights=left)[0]
        if free := [k for k in range(*span[n]) if fits(k)]:
            return n, rng.choices(free, weights=[value[k] for k in free])[0]
        left[n] = 0.0
    return None


def placed(call: dict, taken: set, land) -> tuple[list[tuple], list[tuple]]:
    """([(order, day, its first day, type) of each row, in the order they were placed], bucket_rows' rows)."""
    orders, out = sorted(call["orders"], key=lambda o: (o[2], o[0])), []

    def watch(rng, weight, span, value, fits, row, names):
        state = rng.getstate()
        first = rng.choices(range(len(weight)), weights=weight)[0]
        rng.setstate(state)
        out.append((*land(rng, weight, span, value, fits, row, names), first, row[1]))
        return out[-1][:2]
    rng = random.Random()
    rng.setstate(call["state"])
    sd.land = watch
    try:
        rows = sd.bucket_rows(rng, call["orders"], taken, call["used"], call["base"], call["b"], call["bucket"], call["skip"])
    finally:
        sd.land = LAND
    return [(orders[k][0], day, first, kind) for day, k, first, kind in out], rows


def calls() -> list[dict]:
    """What the two seeders hand bucket_rows on the made-up sales: two channels, bucket 3 and the partners' own errors."""
    import po_world
    import pytest
    import seed_config
    if seed_config.RUN_SEED in range(30):
        raise SystemExit("a built world's run seed: start it with seed=5000")
    got, real = [], sd.bucket_rows

    def watch(rng, orders, taken, used, base, b, bucket, skip=()):
        channel = "distributor" if orders[0][0].startswith("DO") else "retailer"
        got.append(dict(name=f"{channel}:{bucket}", state=rng.getstate(), orders=list(orders), taken=set(taken), used=dict(used), base=dict(base),
                        b=b, bucket=bucket, skip=skip))
        return real(rng, orders, taken, used, base, b, bucket, skip)
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(io.StringIO()):
        mp.setattr(sd, "bucket_rows", watch)
        po_world.build(mp)
    return got


def redealt(call: dict, land, kind: str = KIND, freed: int = FREED) -> tuple[list[int], list[int], int]:
    """(how many rows sit on another order or day, for each load freed of `kind`; how many of those are post-audit's; rows in all)."""
    loads = sorted(o for o, k in call["taken"] if k == kind)
    before, out, audits = placed(call, call["taken"], land)[0], [], []
    for o in loads[:: max(1, len(loads) // freed)][:freed]:
        after = placed(call, call["taken"] - {(o, kind)}, land)[0]
        gone = [a[3] for a, b in zip(before, after, strict=True) if a[:2] != b[:2]]
        out.append(len(gone))
        audits.append(gone.count("post_audit"))
    return out, audits, len(before)


def sums(rows) -> dict:
    """Each type's cents by year, one by one: what no row's place may change."""
    out = defaultdict(list)
    for _, kind, dollars, day in rows:
        out[kind, day.year].append(round(100 * dollars))
    return {k: sorted(v) for k, v in out.items()}


def day_moves(was: list[tuple], now: list[tuple]) -> tuple[int, int, int]:
    """(rows whose day differs, of them those placed before any row had looked past its first day, rows that looked past it)."""
    again = [i for i, r in enumerate(was) if r[1] != r[2]]
    first = min([*again, *(i for i, r in enumerate(now) if r[1] != r[2])], default=len(was))
    moved = [i for i, (a, b) in enumerate(zip(was, now, strict=True)) if a[1] != b[1]]
    return len(moved), sum(i < first for i in moved), len(again)


def main() -> None:
    for call in calls():
        (then, was), t0 = placed(call, call["taken"], in_turn), time.time()
        at, now = placed(call, call["taken"], LAND)
        took = time.time() - t0
        moved, early, again = day_moves(then, at)
        print(f"{call['name']}: {len(now)} rows, {took:.1f} s; every type's rows and cents by year the same: {sums(was) == sums(now)}; on another order once: "
              f"{sum(a[0] != b[0] for a, b in zip(then, at))}")
        print(f"  on another day once: {moved}, of them before any row looked past its first day: {early}. Rows that did, before the ruling: {again}")
        value = {o[0]: o[3] for o in call["orders"]}
        mean = lambda rows: sum(value[o] for o, *_ in rows) / len(rows)  # noqa: E731
        print(f"  mean dollars of the order a row sits on: before ${mean(was):,.0f}, now ${mean(now):,.0f}")
        for land, say in ((in_turn, "before"), (LAND, "now")):
            got, audits, n = redealt(call, land)
            print(f"  rows moved by freeing one load of {KIND}, {say}: {got} of {n}; post-audit rows among them: {audits}")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
