"""What placing each structural deduction on a draw of its own would do (owner queue 20261224-1830). Nothing here is built: no seeder reads this.

seed_deductions.land draws a deduction's day, then picks its order off a list of the orders that can carry it, weighted by their dollars. One order
more or fewer on that list moves every pick past it, so freeing one load redeals the deductions of its type for as long as the load can
be charged. The proposal keeps the day's draw as it is and picks the order by a keyed race: each order that can carry the deduction gets
its own exponential draw, divided by its dollars, and the lowest wins. The chances are the same, dollars over dollars. An order that joins can
only win a deduction for itself, and one that leaves gives up its own.

Both are run on the rows the two seeders place on tests/po_world.py's made-up sales, bucket 3's and the partners' own errors, with nothing changed
and then with a few loads freed, one after another.

    seed=5000 docs/sizing/placement_keys.py        by hand on GitHub: single errors are placed, so never a built seed
"""
from __future__ import annotations

import contextlib
import io
import math
import random
import sys
import time
from collections import Counter, defaultdict
from hashlib import blake2b
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import seed_deductions as sd  # noqa: E402

FREED = 10          # loads freed in turn, spread over the list
KIND = "damaged_unsaleables"
LAND = sd.land


def waits(key: str, order: str, dollars: float) -> float:
    """How long `order` waits for the deduction `key`: exponential, at a rate of its dollars. The shortest wait takes it."""
    u = (int.from_bytes(blake2b(f"{key}:{order}".encode(), digest_size=8).digest(), "big") + 0.5) / 2 ** 64
    return -math.log(u) / dollars


def raced(name: str, orders: list):
    """land() with the order picked by the race. The day keeps its draw, and the old pick's draw is burnt so that no later day moves. A
    deduction is told by its place in the run of its year and type, which a load freed or taken never changes."""
    number = iter(range(10 ** 9))

    def land(rng, weight, span, value, fits):
        n, left = next(number), list(weight)
        day, _ = rng.choices(range(len(left)), weights=left)[0], rng.random()
        again = random.Random(f"{name}:{n}:day")
        while True:
            if free := [k for k in range(*span[day]) if fits(k)]:
                return day, min(free, key=lambda k: waits(f"{name}:{n}", orders[k][0], value[k]))
            left[day] = 0.0
            if not any(left):
                return None
            day = again.choices(range(len(left)), weights=left)[0]
    return land


def placed(call: dict, taken: set, own_draw: bool) -> tuple[list[tuple], list[tuple]]:
    """([(order, day) of each row, in the order they were placed], bucket_rows' rows)."""
    orders, out = sorted(call["orders"], key=lambda o: (o[2], o[0])), []
    land = raced(call["name"], orders) if own_draw else LAND

    def watch(rng, weight, span, value, fits):
        out.append(land(rng, weight, span, value, fits))
        return out[-1]
    rng = random.Random()
    rng.setstate(call["state"])
    sd.land = watch
    try:
        rows = sd.bucket_rows(rng, call["orders"], taken, call["used"], call["base"], call["b"], call["bucket"], call["skip"])
    finally:
        sd.land = LAND
    return [(orders[k][0], day) for day, k in out], rows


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


def redealt(call: dict, own_draw: bool, kind: str = KIND, freed: int = FREED) -> tuple[list[int], int]:
    """(how many rows sit on another order, for each load freed of `kind`, rows in all). A day that moves counts too."""
    loads = sorted(o for o, k in call["taken"] if k == kind)
    before = placed(call, call["taken"], own_draw)[0]
    out = []
    for o in loads[:: max(1, len(loads) // freed)][:freed]:
        after = placed(call, call["taken"] - {(o, kind)}, own_draw)[0]
        out.append(sum(a != b for a, b in zip(before, after, strict=True)))
    return out, len(before)


def shape(rows) -> tuple:
    """What no row's place may change: each type's rows and cents by year, and the day of every row."""
    sums, days = defaultdict(int), Counter()
    for _, kind, dollars, day in rows:
        sums[kind, day.year] += round(100 * dollars)
        days[kind, day, round(100 * dollars)] += 1
    return dict(sums), days


def main() -> None:
    for call in calls():
        (_, now), t0 = placed(call, call["taken"], False), time.time()
        _, then = placed(call, call["taken"], True)
        took = time.time() - t0
        same = shape(now) == shape(then)
        moved = sum((Counter(now) - Counter(then)).values())
        print(f"{call['name']}: {len(now)} rows, {took:.1f} s keyed; types, dollars and days the same: {same}; on another order once: {moved}")
        value = {o[0]: o[3] for o in call["orders"]}
        mean = lambda rows: sum(value[o] for o, *_ in rows) / len(rows)  # noqa: E731
        print(f"  mean dollars of the order a row sits on: today ${mean(now):,.0f}, keyed ${mean(then):,.0f}")
        for own_draw, say in ((False, "today"), (True, "keyed")):
            got, n = redealt(call, own_draw)
            print(f"  rows moved by freeing one load of {KIND}, {say}: {got} of {n}")


if __name__ == "__main__":
    main()
