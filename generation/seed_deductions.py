"""Bucket 3, the valid structural deductions with no injection-ledger row (plan U10, origin-R3; ruling 20261220-0030).

A channel's bucket-3 dollars in a year are A4.01's rate on the dollars it carries, times bucket 3's share of that pool
(group 10's bucket_split), split by type on within_bucket_mix()'s b3. A type's count is its dollars over A10.17's mean,
its amounts a log-normal of A10.17's width, closed to the type's dollars. Deductions fall by day on A7.19's spike, January
and February at 1.4 times the monthly average, on an order invoiced (shipped) A4.24's lag before. The day is drawn once and the order
after it, by its dollars, among those that can carry it: the calendar is the day's, so an order that is refused moves no deduction to
another month (owner queue 20261224-0155). An order may carry several, and never more than its value.

Each deduction picks its order on draws of its own, a race (land; ruling 20261224-1830): one order more or fewer that can carry it moves
the deductions that order wins or gives up, and rarely a later one: an order that loses a deduction keeps the room it would have taken, and may
then carry one it could not. An order that opens a day no other can carry a type on has the type's days that year dealt again. Nothing else
moves (ruling 20261226-0600). A deduction or an order is keyed on what it is, never on an id: ids are places in a list,
and one row more shifts them (order_names, deduction_keys). The dollars stay shared on purpose: a type's year is a share of what the
whole channel invoiced, so an account that orders more resizes every row of its channel (ruling 20261226-0500).

2022's orders are not in the data, so a type's first-year dollars fall on the days an order can stand behind; the
first-year spike, which follows Q4 2022's shipments, is not shown. No order takes a bucket-3 row of a type that really went wrong
on it, charged or not (seed_assessment.happened), so A6.22's chance of a charge is the only one an event has.

The pool is A4.01's rate on gross invoiced of every channel (A1.03; ruling 20261223-0015): what shipped, at its lines' prices
(A1.01, owner 2026-12-21), not what was ordered. The retailers and the distributors carry all of it, in proportion to what they
are invoiced; small accounts, own site and Amazon carry none (pool_base).
The plant's short-pays are inside it (in_pool): A4.05's short_ship share of the pool at A4.32's Cinderhaven-caused weight, whatever the
number of shorts. The fines on a short load are late_otif, and are not rescaled (ruling 20261223-1456).
No late_otif is drawn here, in either bucket (EVENTS_ONLY): every one is a fine on a load that was late or short.
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from calendar import monthrange
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from hashlib import blake2b

from seed_config import WINDOW_END, WINDOW_START, keyed_rng
from seed_ladder import CENTS, PERCENT, cents

DEDUCTION_SEED = 1020                   # retailers' rows, distributors' rows, then what a retailer's row says of itself
DISTRIBUTOR_SEED = 1021
CODE_SEED = 1022
WAIT_BYTES = 8                          # of a hash, for one order's draw in the race
WAITS = 256 ** WAIT_BYTES               # how many draws those bytes can give
#: A4.24: days from the order to the deduction, by family
SHORTAGE, COMPLIANCE, POST_AUDIT = (20, 45), (30, 90), (180, 540)
LAG = {"late_otif": COMPLIANCE, "label_pallet_asn": COMPLIANCE, "pricing_error": COMPLIANCE, "post_audit": POST_AUDIT}
SPIKE_MONTHS = (1, 2)
MONTHS = range(1, 13)


#: the old draw's type that stays until its own writer lands: U11's trade claims
KEPT = ("promo_billback",)
#: types real events carry whole, so bucket_rows draws none (owner, 2026-12-27; ruling 20261227-2200): A10.11's schedules on late and short loads come to
#: all of A4.05's late share, and A4.32's other 43% of it was drawn on top. The other types' dollars are not made larger for it
EVENTS_ONLY = ("late_otif",)
TERMS = (*KEPT, "slotting")              # agreed charges: no event stands behind them
#: built before the wholesale seeders run (seed_all.py), A8.01's dollars by year: own site after its codes, Amazon
ONLINE_SQL = """select y, sum(v) from (select extract(year from created_at)::int as y, subtotal as v from raw.shopify_orders
    union all select extract(year from order_date)::int, total_value from raw.amazon_orders) o group by 1"""
#: who carries the pool, by group 10's account lists
CARRIERS = {"retailer": "A110_RETAILERS", "distributor": "A110_DISTRIBUTORS"}


def online_gross(cur, b) -> dict[int, float]:
    """{window year: the own site's and Amazon's built dollars}. A year with none stops the run: seed_dtc comes first."""
    cur.execute(ONLINE_SQL)
    got = {int(y): float(v) for y, v in cur.fetchall()}
    out = {y: got.get(y, 0.0) for y in (WINDOW_START.year + t for t, _ in enumerate(b.constant("group10_floors", "OPDED")))}
    if empty := [y for y, v in out.items() if not v]:
        raise RuntimeError(f"no own-site or Amazon dollars in {empty}: A4.01's pool is on every channel's gross, so seed_dtc "
                           "runs first")
    return out


def pool_base(invoiced: dict[int, float], online: dict[int, float], channel: str, b) -> dict[int, float]:
    """{window year: the part of all-channel gross invoiced whose deductions `channel` carries}. The two carriers' parts add to
    every channel's gross. `invoiced` is the channel's own built dollars, `online` online_gross()'s. The small accounts and the
    other carrier are not built when a channel's deductions are drawn, so they come from A5.38: the small tier's share grosses
    up the channel's own dollars, and the built online dollars are split at the two carriers' registered shares."""
    share, out = b.constant("group10_floors", "SHARE"), {}
    for t, y in enumerate(sorted(online)):
        part = {c: sum(share[a][t] for a in b.constant("group10_floors", names)) for c, names in CARRIERS.items()}
        carried, everyone = sum(part.values()), sum(s[t] for s in share.values())
        out[y] = invoiced.get(y, 0.0) * everyone / carried + online[y] * part[channel] / carried
    return out


def plant_short_share(b) -> list[float]:
    """The share of gross invoiced on every channel, by window year, that plant short-ships carry inside A4.01's pool
    (owner, 2026-12-21: inside the pool, not on top of it): A4.01's rate x A4.05's short_ship share of the pool x A4.32's bucket-2 weight for
    short_ship, the Cinderhaven-caused part. Bucket 1, the retailer's own error, is U11's; bucket 3 is structural()'s."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    share = g10("A405_SHARE")["short_ship"] / PERCENT * g10("A432_WEIGHTS")["short_ship"][1] / PERCENT
    return [rate * share for rate in g10("OPDED")]


def in_pool(rows: list[tuple[date, float]], base: dict[int, float], b) -> list[float]:
    """The plant's short-pays (`short_ship` deductions only, never a chargeback or a fine), [(day, dollars)], put inside A4.01's pool: each window year's rows
    rescaled to plant_short_share() of that year's `base`, pool_base()'s dollars. Which shipments
    carry one, and their sizes against each other, stay the events'; a short adds no dollar to the pool. To the cent: a
    year's rounding goes on its largest row. Returns the new dollars, in `rows`' order."""
    share, out = plant_short_share(b), [cents(v) for _, v in rows]
    for t, rate in enumerate(share):
        y = WINDOW_START.year + t
        mine = [i for i, (d, _) in enumerate(rows) if d.year == y]
        if not mine:
            continue
        budget, drawn = cents(base.get(y, 0.0) * rate), sum(out[i] for i in mine)
        if not drawn:
            continue
        for i in mine:
            out[i] = out[i] * budget // drawn
        out[max(mine, key=lambda i: out[i])] += budget - sum(out[i] for i in mine)
    return [c / CENTS for c in out]


def structural(rng, orders, others, real, base, b) -> list[tuple]:
    """A channel's bucket-3 rows on its `base` (pool_base), beside `others`, the (order id, type, dollars) of the deductions and
    fines already drawn, and on no order in `real`, seed_assessment.happened()'s, with the counts printed."""
    if missed := {kind for o, kind, _ in others if kind not in TERMS and (o, kind) not in real}:
        raise RuntimeError(f"{sorted(missed)}: charged for an event seed_assessment.happened does not name")
    used = defaultdict(float)
    for order_id, _, amount in others:
        used[order_id] += amount
    rows = bucket3(rng, orders, real, used, base, b)
    for y in range(WINDOW_START.year, WINDOW_END.year + 1):
        mine = [r[2] for r in rows if r[3].year == y]
        print(f"  structural deductions {y}: {len(mine):,} rows, ${sum(mine):,.0f}")
    return rows


def order_names(orders: Iterable[tuple]) -> dict[str, str]:
    """{order id: what the order is}: its account, the day it was placed and its number among that account's orders of the day. `orders`: every
    order of a channel as (id, account, day placed), in id order. An order that joins renames none but that account's later ones of its day."""
    seen, out = Counter(), {}
    for order_id, account, day in orders:
        seen[account, str(day)] += 1
        out[order_id] = f"{account}:{day}:{seen[account, str(day)]}"
    return out


def reason_code(key: str, codes: list):
    """One of the retailer's codes for the type, on the deduction's own draw (ruling 20261224-1830); None where it has none."""
    return keyed_rng(CODE_SEED, key).choice(codes) if codes else None


def deduction_keys(names: dict[str, str], rows: Iterable[tuple]) -> dict[str, str]:
    """{deduction id: its key} for a channel's deductions as (id, order id, type, day, dollars), in id order. The key is what every draw about a
    written deduction is made on: its order's name, which starts with the partner, its type, its day, and its rank among the rows alike in those,
    the largest first and rows equal to the cent in id order (ruling 20261225-0030). Never its dollars: a pool's rows are resized with the
    year's gross, by cents, and would all be drawn again. Never its id: that is its place among the channel's, so one more shifts every later one."""
    alike = defaultdict(list)
    for i, order, kind, day, dollars in rows:
        alike[f"{names[order]}:{kind}:{day}"].append((-cents(dollars), i))
    return {i: f"{what}:{rank}" for what, twins in alike.items() for rank, (_, i) in enumerate(sorted(twins, key=lambda t: t[0]), 1)}


def read_names(cur, channel: str) -> dict[str, str]:
    """order_names off raw's own rows in id order: the names the seeder drew on."""
    cur.execute(f"SELECT order_id, {channel}_id, po_date FROM raw.{channel}_orders ORDER BY order_id")
    return order_names(cur.fetchall())


def read_keys(cur, channel: str) -> dict[str, str]:
    """{deduction id: its key}, off raw's own rows in id order."""
    names = read_names(cur, channel)
    cur.execute(f"SELECT deduction_id, order_id, deduction_type, deduction_date, amount FROM raw.{channel}_deductions ORDER BY deduction_id")
    return deduction_keys(names, cur.fetchall())


def _day_weight(d: date, spike: float) -> float:
    """A day's part of the year: the spike months at `spike` times the average month, the others sharing the rest."""
    rest = (len(MONTHS) - spike * len(SPIKE_MONTHS)) / (len(MONTHS) - len(SPIKE_MONTHS))
    return (spike if d.month in SPIKE_MONTHS else rest) / monthrange(d.year, d.month)[1]


def amounts(rng, dollars: int, mean: float, band, z: float) -> list[tuple[int, int]]:
    """`dollars` cents as a whole number of deductions near `mean`, log-normal at the band's width, to the cent: [(its number in the draw,
    cents)], the largest first. One deduction more takes the next number and leaves every other's."""
    n = max(1, round(dollars / cents(mean)))
    sigma = math.log(band[1] / band[0]) / z
    raw = [rng.lognormvariate(0, sigma) for _ in range(n)]
    out = [max(1, int(dollars * x / sum(raw))) for x in raw]
    out[out.index(max(out))] += dollars - sum(out)
    return sorted(enumerate(out), key=lambda x: (-x[1], x[0]))     # the largest finds its order first


def bucket3(rng, orders, taken, used, base, b) -> list[tuple]:
    """[(order id, type, dollars, day)]. `orders` is [(order id, placed, shipped, dollars, its order_names name)] for one channel; `taken` the
    (order id, type) pairs where that really went wrong; `used` {order id: dollars its other rows already deduct};
    `base` pool_base()'s dollars by year."""
    return bucket_rows(rng, orders, taken, used, base, b, "b3")


def wait(row: tuple, order: str, dollars: float) -> float:
    """How long the order `order` waits for the deduction `row`: exponential, at a rate of its dollars, on the two's own draw. The draw is never
    0, which has no logarithm."""
    drawn = int.from_bytes(blake2b(":".join(map(str, (*row, order))).encode(), digest_size=WAIT_BYTES).digest(), "big") + 1
    return -math.log(drawn / WAITS) / dollars


def land(rng, weight, span, value, fits, row: tuple, names) -> tuple[int, int] | None:
    """(day, order) for the deduction `row`, as indexes: a day by `weight`, then of the orders in its `span` that `fits` the one with the shortest
    wait, which each wins as often as its share of their `value`. Another day only when no order in the first can carry it; None when none on any
    day can. `rng` is the deduction's own stream, so its day and its second look move no other's."""
    left = list(weight)
    while any(left):
        n = rng.choices(range(len(left)), weights=left)[0]
        if free := [k for k in range(*span[n]) if fits(k)]:
            return n, min(free, key=lambda k: wait(row, names[k], value[k]))
        left[n] = 0.0
    return None


def bucket_rows(rng, orders, taken, used, base, b, bucket: str, skip=()) -> list[tuple]:
    """bucket3's rows for either bucket whose dollars come from the pool and not from events: "b3", or "b1", a partner's own errors
    (seed_assessment.own_errors), less the types in `skip` and EVENTS_ONLY. A row is told by its stream (`rng`'s only draw), type, year and number in the
    draw of the type's amounts that year. The amounts are on a stream for each type and year and the day on the row's own, so a pool that
    makes one row more touches its own type and year (ruling 20261225-0030)."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mix, share = g10("within_bucket_mix")()["mix"][bucket], g10("bucket_split")()["operational"][("b1", "b2", "b3").index(bucket)]
    orders = sorted(orders, key=lambda o: (o[2], o[0]))
    shipped, value = [o[2] for o in orders], [cents(o[3]) for o in orders]
    room = [v - cents(used.get(o[0], 0)) for o, v in zip(orders, value)]
    names, stream = [o[4] for o in orders], rng.random()
    out = []
    for t, rate in enumerate(g10("OPDED")):
        y = WINDOW_START.year + t
        pool = base[y] * CENTS * rate * share / PERCENT
        days = [date(y, 1, 1) + timedelta(days=i) for i in range((min(date(y + 1, 1, 1), WINDOW_END + timedelta(days=1))
                                                                  - date(y, 1, 1)).days)]
        for kind, part in mix.items():
            if kind in skip or kind in EVENTS_ONLY:
                continue
            lo, hi = LAG.get(kind, SHORTAGE)
            span = [(bisect_left(shipped, d - timedelta(days=hi)), bisect_right(shipped, d - timedelta(days=lo)))
                    for d in days]
            weight = [_day_weight(d, g10("A719_SPIKE")) if j > i else 0.0 for d, (i, j) in zip(days, span)]
            for number, amount in amounts(keyed_rng(stream, kind, y, "amounts"), round(pool * part / PERCENT), g10("A1017_MEAN")[kind],
                                          g10("A1017_BAND")[kind], g10("P10_P90_Z")):
                row = stream, kind, y, number
                at = land(keyed_rng(*row, "day"), weight, span, value, lambda k: room[k] >= amount and (orders[k][0], kind) not in taken, row, names)
                if at is None:
                    raise RuntimeError(f"{y} {kind}: no order can carry a ${amount / CENTS:,.2f} deduction")
                n, k = at
                room[k] -= amount
                out.append((orders[k][0], kind, amount / CENTS, days[n]))
    return sorted(out, key=lambda r: (r[3], r[0], r[1], r[2]))
