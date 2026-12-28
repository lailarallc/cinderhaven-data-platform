"""Order volume on the revenue ladder (plan U13; A1.01 through A5.38's shares, over A5.11's fill).

A1.01 is shipped and invoiced gross (owner, 2026-12-21). Each account's shipped dollars in each window year are group
9's, read through the bundle: the ladder less the direct-to-consumer share, times the account's share. Its orders are
derived from those dollars and the fill row, never typed (order_dollars). One closing order takes what the others
leave, to the cent, so the year's orders land exactly. An account with no share in a year places no order in it
(A1.10's roster). seed_orders plans the retailers' and distributors' orders, seed_small_accounts the small shops'.
"""
from __future__ import annotations

from datetime import date, timedelta
from itertools import accumulate
from math import gcd

from seed_config import WINDOW_END, WINDOW_START
from seed_season import order_level

#: order-table account -> its name in group 9's SHARE
SHARE_ACCOUNT = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-SPROUTS": "Sprouts",
                 "RET-REGIONAL": "Regional", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE",
                 "DIST-DPI": "DPI"}
CENTS, PERCENT, MILLION = 100, 100.0, 1e6
#: units a closing order's third line may move either way
NUDGE = 24


def cents(dollars) -> int:
    return round(float(dollars) * CENTS)


def account_dollars(name: str, t: int, b) -> float:
    """A5.38's account `name`, as group 9's SHARE names it, on A1.01's ladder less direct-to-consumer, window year t: the
    dollars it is shipped and invoiced."""
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    return g9("GROSS_SHOWN")[t] * (1 - g9("S_DTC")) * g9("SHARE")[name][t] / PERCENT * MILLION


def order_dollars(name: str, t: int, b) -> float:
    """What account `name` orders in window year t, $: its A1.01 dollars over A5.11's registered internal fill.

    A1.01 is what ships and is invoiced. A line ships its units_current unless its size is out at the plant in its PO's
    week (seed_plant_stockouts, A5.21), so what ships is what stands at the internal fill, A5.11's measure: shipped over
    units_current. For shipped dollars to stand on A1.01's ladder at that fill, the orders stand above it by the fill:

        ordered[a, t] = A1.01[t] x (1 - S_DTC) x SHARE[a, t] / f[t]      f[t] = A5.11's internal fill, y(t+1), / 100
        shipped[a, t] = ordered[a, t] x the realised fill                 = account_dollars(a, t) when the fill is f[t]

    f is the registered row (group10_floors.A511_INTERNAL), never a measured or typed factor. A5.02's PO counts do not
    move: seed_orders keeps every PO and grows its lines (units ordered a unit sold), so only the size of an order
    grows. Where the realised fill misses A5.11's, shipped dollars miss the ladder by the same share: a finding, not
    tuned. Each sale stays on its own stream (principle 11): the order plan's, the stockout draw's and the fill's."""
    return account_dollars(name, t, b) / (b.constant("group10_floors", "A511_SHOWN")[t] / PERCENT)


def account_targets(account_id: str, bundle=None) -> dict[int, int]:
    """{window year: ordered cents} for the years the account is on the roster (order_dollars)."""
    import realism_bundle  # deferred, as in seed_config
    b = bundle or realism_bundle.load()
    out = {WINDOW_START.year + t: cents(order_dollars(SHARE_ACCOUNT[account_id], t, b))
           for t in range(len(b.constant("group9_ledger", "GROSS")))}
    return {y: c for y, c in out.items() if c}


def order_days(noise) -> dict[int, tuple[list[date], list[float]]]:
    """{year: (days, cumulative weights)}: each week draws one level from `noise`, times each day's season (A7.19)."""
    days, start = {}, WINDOW_START
    while start <= WINDOW_END:
        level = max(0.0, noise())
        for d in range(timedelta(weeks=1).days):
            day = start + timedelta(days=d)
            if day <= WINDOW_END:
                days.setdefault(day.year, []).append((day, level * order_level(day)))
        start += timedelta(weeks=1)
    return {y: ([d for d, _ in rows], list(accumulate(w for _, w in rows))) for y, rows in days.items()}


def close_exactly(lines: list[tuple[str, int]], price_cents: dict[str, int], left: int):
    """`lines` rescaled to `left` cents, then moved by the fewest units that make it exact: two lines, and a third by
    up to NUDGE, since two prices alone can need hundreds of units. None when nothing reaches `left`."""
    value = sum(u * price_cents[s] for s, u in lines)
    units = [max(1, u * left // value) for _, u in lines]
    price = [price_cents[s] for s, _ in lines]
    gap, best = left - sum(u * p for u, p in zip(units, price)), None
    for i, j in [(i, j) for i in range(len(lines)) for j in range(i + 1, len(lines))]:
        g = gcd(price[i], price[j])
        step = price[j] // g                     # moving line i by one step keeps line j whole
        inverse = pow(price[i] // g, -1, step)
        for k in [k for k in range(len(lines)) if k not in (i, j)] or [None]:
            for dk in range(-NUDGE, NUDGE + 1) if k is not None else (0,):
                rest = gap - (dk * price[k] if dk else 0)
                if rest % g:
                    continue
                first = rest // g * inverse % step
                for di in (first, first - step):
                    move = {i: di, j: (rest - di * price[i]) // price[j], k: dk}
                    size = sum(abs(d) for d in move.values())
                    if (best is None or size < best[0]) and all(units[n] + d >= 1 for n, d in move.items() if d):
                        best = size, move
    if best is None:
        return None
    return [(s, u + best[1].get(n, 0)) for n, ((s, _), u) in enumerate(zip(lines, units))]
