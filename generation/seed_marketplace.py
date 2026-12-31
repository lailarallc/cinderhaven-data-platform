"""Amazon's window (plan U13; N22): the marketplace accounts, Amazon's orders and lines, and its seven fee lines.

Everything is group 9's and group 10's, read through the bundle: the dollars (A11.01's share of A8.01's 10%), the
listed sizes and each one's share of them (A11.03, amazon_mix), the pack mix, A11.22's referral, A11.31's card and
A11.30's advertising. An order is one pack of one size at A3.18's price carried to the size by A3.30's list. Counts
are whole, so each year's orders are the mix rounded and then moved by the fewest orders that land its dollars, jars,
referral, fulfilment and returnless refunds exactly. seed_dtc.py writes the rows.

raw.marketplace_events shows each returnless refund again, as the event behind its fee row. The two are one refund: never add them.

Other sellers' listings, the Buy Box and the price monitor are seed_listings.py's. A size sells nothing here in a week whose Buy Box is lost from Sunday to
Saturday: those orders are placed on other days of the same month, on the same side of the peak dates, so no month, fee or total moves.

Disaster 1 (seed_case_pack, off): two more listings, and its size's orders of those weeks land later in the year. The monthly fees follow the orders, so the
months move and the year does not.
"""
from __future__ import annotations

from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import combinations_with_replacement
from typing import NamedTuple

import seed_case_pack
import seed_listings
from channel_mix import days_on_sale, jar_shares
from seed_config import ALL_SKUS, LAUNCH_SKUS, WINDOW_START, init_rng, on_sale
from seed_ladder import CENTS, MILLION, cents

AMAZON_SEED = 970
ACCOUNT_ID = "MKT-AMAZON"
ACCOUNTS = [(ACCOUNT_ID, "amazon", "Amazon", "marketplace"), ("MKT-FAIRE", "faire", "Faire", "marketplace")]
#: group 9's component -> raw.amazon_fees.fee_type
FEE_TYPE = {"referral": "referral", "fulfilment": "fba_fulfillment", "returnless": "returnless_refund",
            "storage": "storage", "inbound": "inbound_placement", "advertising": "advertising", "plan": "selling_plan"}
PEAK_FROM, PEAK_TO = (10, 15), (1, 14)     # A11.31: 15 October to 14 January


REFERRAL_LOW_TOP = 15.00    # A11.22: the low referral rate's top price
MONTHS = range(1, 13)
REACH = 3                   # orders one search step may move: two steps meet in the middle
COLUMNS = {
    "raw.marketplace_accounts": ["marketplace_account_id", "marketplace", "name", "banner_type"],
    "raw.amazon_orders": ["order_id", "marketplace_account_id", "order_date", "total_units", "total_value"],
    "raw.amazon_order_lines": ["order_id", "sku", "quantity", "unit_price", "line_total"],
    "raw.amazon_fees": ["fee_id", "marketplace_account_id", "order_id", "fee_type", "fee_date", "amount"],
    "raw.marketplace_events": ["event_id", "marketplace_account_id", "event_date", "event_type", "sku", "small_account_id", "amount", "resolution", "notes"],
    **seed_listings.COLUMNS,
}


def _days(year: int) -> list[date]:
    first = date(year, 1, 1)
    return [first + timedelta(days=d) for d in range((date(year + 1, 1, 1) - first).days)]


def in_peak(day: date) -> bool:
    return (day.month, day.day) >= PEAK_FROM or (day.month, day.day) <= PEAK_TO


def mix_averages(b, t: int, per_jar: dict[str, tuple]) -> tuple:
    """A jar's average of each figure in `per_jar` on group 10's amazon_mix: a listed size's dollar share over its price, the
    average trial's launches spread over the listed sizes made where they are."""
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    g10 = lambda n: b.constant("group10_floors", n)    # noqa: E731
    lists = g10("A330_LIST")
    off = {(kind, g10("A203_SIZE")[kind].index(oz)) for kind, oz in g10("amazon_unlisted")()}
    live = [p for p in ALL_SKUS if (p["kind"], p["size_index"]) not in off]
    jars = defaultdict(float)
    for key, w in g9("REAL_UNITS")["amazon_slots"].items():
        year, slot = key.split("|")
        if int(year) != t:
            continue
        if slot.startswith("launch_"):
            to = [p for p in live if p["mode"] == slot.removeprefix("launch_")]
        else:
            to = [p for p in (ALL_SKUS[int(slot)],) if p in live]
        for p in to:
            jars[p["sku"]] += w / len(to) * float(lists["sauce"][0]) / float(lists[p["kind"]][p["size_index"]])
    return tuple(sum(j * v for j, v in zip(jars.values(), col)) / sum(jars.values())
                 for col in zip(*(per_jar[s] for s in jars)))


def listed_jars(b, t: int, types: dict) -> dict[str, float]:
    """{sku: share of the year's jars}: the trial's listed sizes on sale, each on its days, holding amazon_mix's average price,
    referral and fee a jar (channel_mix)."""
    lists, mix = b.constant("group10_floors", "A330_LIST"), b.constant("group9_ledger", "PACK_MIX")
    at = {p["sku"]: (p["kind"], p["size_index"]) for p in ALL_SKUS + LAUNCH_SKUS}
    per_jar = {s: (types[s, 1]["price"], *(sum(m * types[s, n][f] / n for n, m in mix.items()) for f in ("referral", "fee")))
               for s, n in types if n == 1}
    flat = {s: days / float(lists[at[s][0]][at[s][1]]) for s, days in days_on_sale(t).items() if s in per_jar}
    return jar_shares(flat, per_jar, mix_averages(b, t, per_jar))


def pack_types(b) -> dict[tuple[str, int], dict]:
    """{(sku, jars in the pack): price a jar, referral, card fee and peak uplift, in cents}."""
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    g10 = lambda n: b.constant("group10_floors", n)    # noqa: E731
    lists, lb, rate = g10("A330_LIST"), g9("PACK_LB"), g9("REFERRAL_BY_PACK")
    off = {(kind, g10("A203_SIZE")[kind].index(oz)) for kind, oz in g10("amazon_unlisted")()}
    out = {}
    for p in ALL_SKUS + LAUNCH_SKUS:
        kj = (p["kind"], p["size_index"])
        if kj in off:
            continue
        exact = g9("AMAZON_PRICE") * float(lists[kj[0]][kj[1]]) / float(lists["sauce"][0])
        filled = g10("A220_WEIGHT")[kj][2]
        for n in g9("PACK_MIX"):
            over = lb[n] * CENTS / cents(n * lb[1])        # A11.03: a multipack's own packaging over its bare jars
            # the 12 oz sauce at A11.03's pack weights; any other size's as amazon_mix weighs it, to 0.01 lb
            pounds = lb[n] if kj == ("sauce", 0) else cents(n * filled * over) / CENTS
            fee, uplift = g9("fba_large_standard")(pounds, exact * n)
            share = min(rate.values()) if exact * n <= REFERRAL_LOW_TOP else max(rate.values())
            out[p["sku"], n] = dict(price=cents(exact), referral=round(n * cents(exact) * share), fee=cents(fee), uplift=cents(uplift))
    return out


def close(counts: Counter, vector: dict, target: tuple, ceiling=None) -> None:
    """Move `counts` ({type: whole orders}) in place by a few orders until the sum of each type's `vector` equals
    `target` in every component. Types that share a vector take the moves in turn, the one with the most room first.
    No count leaves 0 to `ceiling`'s."""
    alike = defaultdict(list)
    for k in sorted(vector):
        alike[vector[k]].append(k)
    moves = [(0, None)] + [(s, v) for v in alike for s in (1, -1)]
    vec = lambda ms: tuple(sum(s * v[d] for s, v in ms if s) for d in range(len(target)))  # noqa: E731
    steps = {}                                    # every sum three or fewer orders can make
    for ms in combinations_with_replacement(moves, REACH):
        steps.setdefault(vec(ms), ms)
    scale = [max(abs(v[d]) for v in alike) for d in range(len(target))]
    minus = lambda r, v: tuple(a - c for a, c in zip(r, v))  # noqa: E731
    size = lambda r: sum((x / s) * (x / s) for x, s in zip(r, scale))  # noqa: E731

    def take(ms):
        for s, v in ms:
            if s:
                room = (lambda k: counts[k]) if s < 0 or not ceiling else (lambda k: ceiling[k] - counts[k])
                k = max(alike[v], key=room)
                if not room(k):
                    raise RuntimeError(f"no order of {alike[v]} left to move")
                counts[k] += s

    r = minus(target, vec([(n, vector[k]) for k, n in counts.items()]))
    while any(r):
        finish = next((ms + steps[minus(r, v)] for v, ms in steps.items() if minus(r, v) in steps), None)
        if finish:
            return take(finish)
        v, ms = min(steps.items(), key=lambda x: size(minus(r, x[0])))
        if size(minus(r, v)) >= size(r):
            raise RuntimeError(f"no six orders make up {r} of {target}")
        take(ms)
        r = minus(r, v)


def sale_days(sku: str, t: int) -> tuple[list[date], list[date]]:
    """The days of window year t the size is on sale: (inside the peak window, outside it)."""
    p = next(p for p in ALL_SKUS + LAUNCH_SKUS if p["sku"] == sku)
    days = [d for d in _days(WINDOW_START.year + t) if on_sale(p, d)]
    return [d for d in days if in_peak(d)], [d for d in days if not in_peak(d)]


def year_counts(b, t: int, types: dict) -> tuple[Counter, Counter, Counter]:
    """(orders, those placed in the peak window, those refunded without a return) by (sku, pack), for window year t."""
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    fees, dollars = g9("marketplace_fees")(t), g9("amazon_dollars")(t)
    units = round(g9("real_amz")(t))
    jars = listed_jars(b, t, types)
    share = {k: v for k, v in types.items() if k[0] in jars}
    orders = Counter({(s, n): round(units * j * mix / n) for s, j in jars.items()
                      for n, mix in g9("PACK_MIX").items()})
    close(orders, {k: (k[1], k[1] * v["price"], v["referral"]) for k, v in share.items()},
          (units, cents(dollars), cents(fees["referral"] * MILLION)))
    if sum(map(in_peak, _days(WINDOW_START.year))) != g9("FBA_PEAK_DAYS"):
        raise RuntimeError("the peak window's days are not group 9's")
    sale = {s: sale_days(s, t) for s in jars}
    peak = Counter({k: round(n * len(sale[k[0]][0]) / sum(map(len, sale[k[0]]))) for k, n in orders.items()})
    base = sum(n * share[k]["fee"] for k, n in orders.items())
    close(peak, {k: (v["uplift"],) for k, v in share.items()}, (cents(fees["fulfilment"] * MILLION) - base,),
          ceiling=Counter({k: n if sale[k[0]][0] else 0 for k, n in orders.items()}))
    back = Counter({k: round(n * g9("RETURNLESS_SHARE")) for k, n in orders.items()})
    close(back, {k: (k[1] * v["price"],) for k, v in share.items()}, (cents(fees["returnless"] * MILLION),), ceiling=orders)
    return orders, peak, back


def _by_month(total: int, base: list[int]) -> list[int]:
    """`total` cents over the months on `base`, each the running share rounded, so they sum to `total`."""
    run, out, seen = 0, [], 0
    for x in base:
        run += x
        out.append(round(total * run / sum(base)) - seen)
        seen += out[-1]
    return out


def numbered(events) -> list[tuple]:
    """raw.marketplace_events' rows from `events` with no id yet, numbered by day. Every event is numbered here, so an id says nothing but the day's order."""
    return [(f"MKE-{i:05d}", *e) for i, e in enumerate(sorted(events, key=lambda e: (str(e[1]), e[0], e[7] or "")), 1)]


def refund_events(lines, fees) -> list[tuple]:
    """One event, with no id yet, for each returnless refund in `fees`: its account, day and dollars, and its order's size. Nothing is drawn."""
    size = {line[0]: line[1] for line in lines}
    return [(account, day, "customer_return_refund", size[oid], None, amount, None, f"returnless refund on order {oid}, charged as fee {fee}")
            for fee, account, oid, kind, day, amount in fees if kind == FEE_TYPE["returnless"]]


def span(day: date) -> tuple:
    """What an order may move inside: its month, on its side of the peak dates."""
    return day.year, day.month, in_peak(day)


def listed_sizes(b, types: dict) -> dict[str, seed_listings.Size]:
    """{size: its two prices and its days on sale in the window}, every size the brand sells here."""
    years = range(len(b.constant("group9_ledger", "GROSS")))
    return {p["sku"]: seed_listings.Size(types[p["sku"], 1]["price"], cents(p["msrp"]), sorted(d for t in years for some in sale_days(p["sku"], t) for d in some))
            for p in ALL_SKUS + LAUNCH_SKUS if (p["sku"], 1) in types}


def placed_on(placed: list[tuple], sizes: dict, listings) -> list[date]:
    """The day each of `placed` is on once no size sells in a week lost whole, in the same order."""
    lost = {sku: seed_listings.whole_weeks(days) for sku, days in seed_listings.lost_days(listings, sizes).items()}
    out, seen = [], Counter()
    for day, (sku, n), _refunded in placed:
        if day in lost[sku]:
            seen[sku, n, day] += 1
            day = seed_listings.new_day(sku, n, day, seen[sku, n, day], sizes[sku], lost[sku], span)
        out.append(day)
    return out


class Window(NamedTuple):
    """Every order and listing of the window. `days`: the day each of `drawn` is placed on. `ordinary`: the day it would be on had disaster 1 moved none."""
    types: dict
    sizes: dict
    listings: list
    refused: int
    drawn: list
    ordinary: list
    days: list


def window(b, item: str | None) -> Window:
    """`item`: disaster 1's size (seed_case_pack.on_amazon()), or None for the world without it."""
    types = pack_types(b)
    drawn, sizes = orders_drawn(b, types), listed_sizes(b, types)
    found = seed_listings.draw(sizes, span)
    listings, ours = seed_case_pack.resellers(found.listings, item, sizes)
    ordinary = placed_on(drawn, sizes, listings)
    days = ordinary
    if ours:
        full = seed_listings.whole_weeks(seed_listings.lost_days(listings, sizes)[item])
        days = seed_case_pack.land_later(drawn, ordinary, item, [d for d in sizes[item].days if d not in full], in_peak)
    return Window(types, sizes, [*listings, *ours], found.refused, drawn, ordinary, days)


def numbered_orders(w: Window) -> list[tuple[str, int]]:
    """[(order id, its place in w.drawn)], numbered by the day each is placed on."""
    return [(f"AZ-{num:07d}", i) for num, i in enumerate(sorted(range(len(w.days)), key=lambda i: (w.days[i], *w.drawn[i][1:])), 1)]


def days_moved(b, by_disaster_1: bool = False) -> list[tuple[str, date, date, int]]:
    """(size, the day drawn, the day it is placed on, jars) of each order that moves, which seed_plant_calendar reads. `by_disaster_1`: only the disaster's
    own moves, each from the day it would be on without them."""
    w = window(b, seed_case_pack.on_amazon())
    since = w.ordinary if by_disaster_1 else [day for day, *_ in w.drawn]
    return [(sku, was, day, n) for (_, (sku, n), _), was, day in zip(w.drawn, since, w.days) if day != was]


def orders_drawn(b, types: dict) -> list[tuple]:
    """[(day, (size, jars), refunded?)] of every order as drawn."""
    rng = init_rng(AMAZON_SEED)
    placed = []
    for t in range(len(b.constant("group9_ledger", "GROSS"))):
        orders, peak, back = year_counts(b, t, types)
        for k in sorted(orders):
            inside, outside = sale_days(k[0], t)
            refunded = set(rng.sample(range(orders[k]), back[k]))
            for i in rng.sample(range(orders[k]), orders[k]):     # the first peak[k] drawn fall in the peak window
                day = rng.choice(inside if i < peak[k] else outside)
                placed.append((day, k, i in refunded))
    return placed


def monthly_fees(b, w: Window) -> list[tuple]:
    """[(day, fee, cents)] of the fees no order carries: each year's total over its months, by what was sold in each."""
    monthly = []
    for t in range(len(b.constant("group9_ledger", "GROSS"))):
        year = WINDOW_START.year + t
        jars, value = [0 for _ in MONTHS], [0 for _ in MONTHS]
        for (_was, k, _refunded), day in zip(w.drawn, w.days):
            if day.year == year:
                jars[day.month - 1] += k[1]
                value[day.month - 1] += k[1] * w.types[k]["price"]
        fees = b.constant("group9_ledger", "marketplace_fees")(t)
        for name, base in (("storage", jars), ("inbound", jars), ("advertising", value), ("plan", [1 for _ in MONTHS])):
            for m, amount in enumerate(_by_month(cents(fees[name] * MILLION), base), 1):
                monthly.append((date(year, m, monthrange(year, m)[1]), name, amount))
    return monthly


def plan(b) -> dict[str, list[tuple]]:
    """The rows of raw.marketplace_accounts, amazon_orders, amazon_order_lines, amazon_fees, seed_listings' three tables and marketplace_events."""
    w = window(b, seed_case_pack.on_amazon())
    if w.refused:
        print(f"  Amazon listings refused: {w.refused}. Each would leave a size no day of a month, on one side of Amazon's peak dates, to sell on")
    others, losses = seed_listings.rows(w.listings, w.sizes, ACCOUNT_ID)

    orders, lines, fees = [], [], []
    for oid, i in numbered_orders(w):
        day, (_was, (sku, n), refunded) = w.days[i], w.drawn[i]
        v = w.types[sku, n]
        orders.append((oid, ACCOUNT_ID, str(day), n, n * v["price"] / CENTS))
        lines.append((oid, sku, n, v["price"] / CENTS, n * v["price"] / CENTS))
        charged = [("referral", v["referral"]), ("fulfilment", v["fee"] + (v["uplift"] if in_peak(day) else 0))]
        fees += [(oid, name, day, amount) for name, amount in charged + [("returnless", n * v["price"])] * refunded]
    fees += [(None, name, day, amount) for day, name, amount in monthly_fees(b, w)]
    charges = [(f"AZF-{i:07d}", ACCOUNT_ID, oid, FEE_TYPE[name], str(day), amount / CENTS) for i, (oid, name, day, amount) in enumerate(fees, 1)]
    return {"raw.marketplace_accounts": ACCOUNTS, "raw.amazon_orders": orders, "raw.amazon_order_lines": lines, "raw.amazon_fees": charges,
            **others, "raw.marketplace_events": numbered([*refund_events(lines, charges), *losses])}
