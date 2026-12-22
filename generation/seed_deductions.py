"""Bucket 3, the valid structural deductions with no injection-ledger row (plan U10, origin-R3; ruling 20261220-0030).

A channel's bucket-3 dollars in a year are A4.01's rate on its invoiced dollars, times bucket 3's share of that pool
(group 10's bucket_split), split by type on within_bucket_mix()'s b3. A type's count is its dollars over A10.17's mean,
its amounts a log-normal of A10.17's width, closed to the type's dollars. Deductions fall by day on A7.19's spike, January
and February at 1.4 times the monthly average, on an order invoiced (shipped) A4.24's lag before. An order is picked by its dollars,
may carry several, and never more than its value.

2022's orders are not in the data, so a type's first-year dollars fall on the days an order can stand behind; the
first-year spike, which follows Q4 2022's shipments, is not shown. No order takes a bucket-3 row of a type its own short,
late or miscounted shipment already drew (those event rows stand in for buckets 1 and 2 until U11's A6.22), so no event is
counted twice.

The pool is drawn on gross invoiced: what shipped, at its lines' prices (A1.01, owner 2026-12-21), not what was ordered.
The plant's short-ships, deductions and chargebacks together, are inside it (in_pool): A4.05's short_ship share of the pool
at A4.32's Cinderhaven-caused weight, whatever the number of shorts.
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from itertools import accumulate

from seed_config import WINDOW_END, WINDOW_START
from seed_ladder import CENTS, PERCENT, cents

DEDUCTION_SEED = 1020                   # retailers' rows, distributors' rows, then the retailers' reason codes
DISTRIBUTOR_SEED = 1021
CODE_SEED = 1022
#: A4.24: days from the order to the deduction, by family
SHORTAGE, COMPLIANCE, POST_AUDIT = (20, 45), (30, 90), (180, 540)
LAG = {"late_otif": COMPLIANCE, "label_pallet_asn": COMPLIANCE, "pricing_error": COMPLIANCE, "post_audit": POST_AUDIT}
SPIKE_MONTHS = (1, 2)
TRIES = 10_000                          # draws before a deduction is refused as impossible to place
MONTHS = range(1, 13)


#: the bucket-3 types an event row of each type stands for on its order
EVENT_HOLDS = {"short_ship": ("short_ship", "receiving_miscount"), "late_otif": ("late_otif",)}
#: the old draw's type that stays until its own writer lands: U11's trade claims
KEPT = ("promo_billback",)


def plant_short_share(b) -> list[float]:
    """The share of gross invoiced, by window year, that plant short-ships carry inside A4.01's pool (owner, 2026-12-21:
    inside the pool, not on top of it): A4.01's rate x A4.05's short_ship share of the pool x A4.32's bucket-2 weight for
    short_ship, the Cinderhaven-caused part. Bucket 1, the retailer's own error, is U11's; bucket 3 is structural()'s."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    share = g10("A405_SHARE")["short_ship"] / PERCENT * g10("A432_WEIGHTS")["short_ship"][1] / PERCENT
    return [rate * share for rate in g10("OPDED")]


def in_pool(rows: list[tuple[date, float]], invoiced: dict[int, float], b) -> list[float]:
    """Plant short-ship deductions and chargebacks, [(day, dollars)], put inside A4.01's pool: each window year's rows
    rescaled to plant_short_share() of that year's gross invoiced, `invoiced` {year: dollars shipped}. Which shipments
    carry one, and their sizes against each other, stay the events'; a short adds no dollar to the pool. To the cent: a
    year's rounding goes on its largest row. Returns the new dollars, in `rows`' order."""
    share, out = plant_short_share(b), [cents(v) for _, v in rows]
    for t, rate in enumerate(share):
        y = WINDOW_START.year + t
        mine = [i for i, (d, _) in enumerate(rows) if d.year == y]
        if not mine:
            continue
        budget, drawn = cents(invoiced.get(y, 0.0) * rate), sum(out[i] for i in mine)
        if not drawn:
            continue
        for i in mine:
            out[i] = out[i] * budget // drawn
        out[max(mine, key=lambda i: out[i])] += budget - sum(out[i] for i in mine)
    return [c / CENTS for c in out]


def structural(rng, orders, others, b) -> list[tuple]:
    """A channel's bucket-3 rows beside `others`, the (order id, type, dollars) rows already drawn, with the counts printed."""
    used = defaultdict(float)
    for order_id, _, amount in others:
        used[order_id] += amount
    taken = {(o, held) for o, kind, _ in others for held in EVENT_HOLDS.get(kind, ())}
    rows = bucket3(rng, orders, taken, used, b)
    for y in range(WINDOW_START.year, WINDOW_END.year + 1):
        mine = [r[2] for r in rows if r[3].year == y]
        print(f"  structural deductions {y}: {len(mine):,} rows, ${sum(mine):,.0f}")
    return rows


def _day_weight(d: date, spike: float) -> float:
    """A day's part of the year: the spike months at `spike` times the average month, the others sharing the rest."""
    rest = (len(MONTHS) - spike * len(SPIKE_MONTHS)) / (len(MONTHS) - len(SPIKE_MONTHS))
    return (spike if d.month in SPIKE_MONTHS else rest) / monthrange(d.year, d.month)[1]


def amounts(rng, dollars: int, mean: float, band, z: float) -> list[int]:
    """`dollars` cents as a whole number of deductions near `mean`, log-normal at the band's width, to the cent."""
    n = max(1, round(dollars / cents(mean)))
    sigma = math.log(band[1] / band[0]) / z
    raw = [rng.lognormvariate(0, sigma) for _ in range(n)]
    out = [max(1, int(dollars * x / sum(raw))) for x in raw]
    out[out.index(max(out))] += dollars - sum(out)
    return sorted(out, reverse=True)     # the largest finds its order first


def bucket3(rng, orders, taken, used, b) -> list[tuple]:
    """[(order id, type, dollars, day)]. `orders` is [(order id, placed, shipped, dollars)] for one channel; `taken` the
    (order id, type) pairs an event row already holds; `used` {order id: dollars its other rows already deduct}."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mix, share = g10("within_bucket_mix")()["mix"]["b3"], g10("bucket_split")()["operational"][-1]
    orders = sorted(orders, key=lambda o: (o[2], o[0]))
    shipped, value = [o[2] for o in orders], [cents(o[3]) for o in orders]
    room, upto = [v - cents(used.get(o[0], 0)) for o, v in zip(orders, value)], [0, *accumulate(value)]
    year = defaultdict(int)
    for o, v in zip(orders, value):
        year[o[1].year] += v
    out = []
    for t, rate in enumerate(g10("OPDED")):
        y = WINDOW_START.year + t
        pool = year[y] * rate * share / PERCENT
        days = [date(y, 1, 1) + timedelta(days=i) for i in range((min(date(y + 1, 1, 1), WINDOW_END + timedelta(days=1))
                                                                  - date(y, 1, 1)).days)]
        for kind, part in mix.items():
            lo, hi = LAG.get(kind, SHORTAGE)
            span = [(bisect_left(shipped, d - timedelta(days=hi)), bisect_right(shipped, d - timedelta(days=lo)))
                    for d in days]
            weight = [_day_weight(d, g10("A719_SPIKE")) if j > i else 0.0 for d, (i, j) in zip(days, span)]
            for amount in amounts(rng, round(pool * part / PERCENT), g10("A1017_MEAN")[kind], g10("A1017_BAND")[kind],
                                  g10("P10_P90_Z")):
                for _ in range(TRIES):
                    n = rng.choices(range(len(days)), weights=weight)[0]
                    i, j = span[n]
                    k = bisect_right(upto, rng.uniform(upto[i], upto[j]), i, j) - 1
                    if room[k] >= amount and (orders[k][0], kind) not in taken:
                        break
                else:
                    raise RuntimeError(f"{y} {kind}: no order can carry a ${amount / CENTS:,.2f} deduction")
                room[k] -= amount
                out.append((orders[k][0], kind, amount / CENTS, days[n]))
    return sorted(out, key=lambda r: (r[3], r[0], r[1], r[2]))
