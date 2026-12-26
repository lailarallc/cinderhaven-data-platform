"""Wholesale orders that follow what each account sells (plan U10, origin-R5; ruling 20261220-0030).

A5.02's PO counts and A5.38's dollars hold, and the cases are the result. Each ship-to point (A5.32) orders on its own
cadence, and a PO covers its ship-to's sales from its own arrival (A5.06's lead and transit, at their middles) to the next
PO's. What a PO leaves out is owed on the next. An account's ship-tos share its sales evenly; no table names them.

Not covered, by rule: sales before a ship-to's first arrival, which 2022's orders supplied (or, at a new account, nobody's).
At the window's end each size's last four full weeks carry on along A7.19's index. UNFI serves Whole Foods' leg of A7.30,
in units. raw.stores tags DPI's doors KeHE, its distributor since 2024, so a fixed fifth of them is DPI's in 2023.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from math import gcd

import seed_case_pack
from seed_config import ALL_PRODUCTS, CLUB_FROM, WINDOW_END, WINDOW_START, init_rng
from seed_ladder import SHARE_ACCOUNT, account_targets, cents, close_exactly
from seed_season import WEEK, week_index

ORDER_SEED = 1010                       # and the next eight: one stream an account
STREAMS = {a: ORDER_SEED + i for i, a in enumerate(SHARE_ACCOUNT)}
#: A5.06: order to requested ship, and requested ship to arrival, days
LEAD = {"Walmart": (5, 7), "Kroger": (7, 14), "WF": (10, 14), "Sprouts": (10, 14), "Regional": (5, 10),
        "Costco": (14, 21), "UNFI": (7, 10), "KeHE": (7, 10), "DPI": (7, 10)}
TWO_THREE = (2, 3)  # mirror-exempt: A5.06 prints it; the bundle series it matches is another quantity
TRANSIT = {"Walmart": TWO_THREE, "Kroger": TWO_THREE, "WF": TWO_THREE, "Sprouts": (2, 4), "Regional": (1, 2),
           "Costco": (3, 5), "UNFI": (1, 2), "KeHE": (1, 2), "DPI": (1, 2)}
LINES_LOG_SD = 0.5                      # A5.37: the spread of lines a PO, in log space
HORIZON_WEEKS = 12                      # weeks past the last scan the sales run on: past any PO's cover
CARRY_WEEKS = 4                         # the weeks a size's sales carry on from at the window's end
PALLET_CHANNEL = {"Walmart": "walmart", "Costco": "club"}   # A2.07; every other banner takes grocery's
DISTRIBUTORS = ("UNFI", "KeHE", "DPI")  # A2.15: one case a line; a direct retailer, a layer
SEARCH_STEPS = 40                       # halvings to the year's dollars
SATURDAY = 5
ROTATION_ENDS = {"Costco": date(WINDOW_END.year, 1, 1)}   # A10.05: not renewed after December y3, so no order covers a day from here on

PRODUCT = {p["sku"]: p for p in ALL_PRODUCTS}


@dataclass
class Sales:
    """One account's demand: {size: {week ending: units}}, the day each size first has a shelf, and the day the last
    door closed for a size none carries now."""
    account: str
    units: dict
    first: dict
    closes: dict = field(default_factory=dict)
    waited: frozenset = frozenset()      # the sizes the co-packers' hold kept off the shelves until an opening PO


@dataclass
class PO:
    day: date
    arrives: date
    until: date                          # the next arrival at the same ship-to
    ship_to: int
    share: float                         # the ship-to's part of the account's sales
    asked: int                           # A5.37's lines, before the cap at the sizes owed
    lines: list = field(default_factory=list)
    first: dict = field(default_factory=dict)       # its account's Sales.first, shared by all its POs
    opens: frozenset = frozenset()       # the sizes that wait on this PO


@lru_cache(maxsize=None)
def week_ends() -> tuple[date, ...]:
    from seed_scan_data import get_week_endings  # deferred: the scan seeder loads a good deal
    return tuple(w for w in get_week_endings(WINDOW_START, WINDOW_END) if w <= WINDOW_END)


LAST_FULL_WEEK = week_ends()[-1]


def _middle(days) -> float:
    return sum(days) / len(days)


def reach(name: str) -> int:
    """The longest a PO takes to arrive, days."""
    return LEAD[name][1] + TRANSIT[name][1]


def _arrival_days(name: str) -> int:
    return round(_middle(LEAD[name]) + _middle(TRANSIT[name]))


def _bundle():
    import realism_bundle  # deferred, as in seed_ladder
    return realism_bundle.load()


def _year_days(t: int) -> tuple[date, int]:
    start = date(WINDOW_START.year + t, 1, 1)
    return start, (date(start.year + 1, 1, 1) - start).days


def _span(name: str, t: int, b) -> tuple[date, int]:
    """(the first day an account orders, the days its orders are spread over): the year, but for Costco. Its clubs sell from the day its packs
    exist (A7.26), three quarters of a year, and order as many days ahead of them as the last depot's first order may need: its turn in the
    cycle, then the longest of A5.06's lead and transit (ruling 20261226-0015: a club cannot sell what has not reached it)."""
    start, days = _year_days(t)
    if name == "Costco":
        days -= (CLUB_FROM - start).days
        depots = ship_tos(name, t, b)
        turn = days * (depots - 1) / b.constant("group10_floors", "POS")[name][t]
        return CLUB_FROM - timedelta(days=math.ceil(turn) + reach(name)), days
    return start, days


def lag(name: str, b=None) -> int:
    """Days from a PO to the middle of the sales it covers."""
    b = b or _bundle()
    t = next(t for t, n in enumerate(b.constant("group10_floors", "POS")[name]) if n)
    return round(_arrival_days(name) + _middle((0, _cycle(name, t, b))))


def ship_tos(name: str, t: int, b) -> int:
    """A5.32's ship-to points; group 10 keeps Walmart's apart."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    return g10("WM_DCS")[t] if name == "Walmart" else g10("dcs")(name, t)


def _cycle(name: str, t: int, b) -> float:
    return _span(name, t, b)[1] * ship_tos(name, t, b) / b.constant("group10_floors", "POS")[name][t]


def leg_units(b) -> list[float]:
    """UNFI's share of Whole Foods' units by window year: A7.30's leg of A5.38's dollars, each over its A3.04 price."""
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    share, price, out = g9("SHARE"), g9("PRICE"), []
    for t, leg in enumerate(b.constant("group10_floors", "wf_leg_share")()):
        via, direct = float(leg) * share["UNFI"][t] / price["UNFI"], share["WF"][t] / price["WF"]
        out.append(via / (via + direct))
    return out


def _weekday(day: date, year: int) -> date:
    if day.weekday() >= SATURDAY:
        back = day - timedelta(days=day.weekday() - SATURDAY + 1)
        day = back if back.year == year else day + timedelta(days=WEEK - day.weekday())
    return day


def schedule(rng, name: str, b) -> dict[int, list[PO]]:
    """{year: A5.02's POs}, each ship-to evenly spaced and the ship-tos staggered through the cycle. With no
    `rng`, their dates alone."""
    lines = b.constant("group10_floors", "A537_LINES")[name]
    by_ship_to = defaultdict(list)
    for t, count in enumerate(b.constant("group10_floors", "POS")[name]):
        if not count:
            continue
        dcs = ship_tos(name, t, b)
        start, cycle = _span(name, t, b)[0], _cycle(name, t, b)
        for i in range(count):
            turn, j = divmod(i, dcs)
            day = _weekday(start + timedelta(days=int((turn + j / dcs) * cycle)), start.year)
            if day < start:                                     # a span that opens on a weekend
                day = start + timedelta(days=WEEK - start.weekday())
            asked = 0 if rng is None else max(1, round(rng.lognormvariate(
                math.log(lines) - _middle((0, LINES_LOG_SD * LINES_LOG_SD)), LINES_LOG_SD)))
            arrives = day + timedelta(days=_arrival_days(name))
            by_ship_to[j].append(PO(day, arrives, arrives + timedelta(days=round(cycle)), j, 1 / dcs, asked))
    out = defaultdict(list)
    for pos in by_ship_to.values():
        for this, following in zip(pos, pos[1:] + [None]):
            if following and following.arrives < this.until + (this.until - this.arrives):
                this.until = following.arrives
            if following is None and name in ROTATION_ENDS:
                this.until = ROTATION_ENDS[name]
            out[this.day.year].append(this)
    return {y: sorted(v, key=lambda p: (p.day, p.ship_to)) for y, v in sorted(out.items())}


@lru_cache(maxsize=None)
def _dates(name: str, b) -> tuple[PO, ...]:
    return tuple(sorted((po for v in schedule(None, name, b).values() for po in v), key=lambda p: (p.day, p.ship_to)))


def first_po(name: str, after: date, listed: date, b) -> PO | None:
    """An account's first PO dated later than `after` that arrives on `listed` or later."""
    return next((po for po in _dates(name, b) if po.day > after and po.arrives >= listed), None)


def running_sales(sales: Sales) -> dict:
    """{size: cumulative units by day from the window's start}, past the last scan on A7.19's index."""
    ends = list(week_ends())
    horizon = ends + [ends[-1] + timedelta(weeks=i + 1) for i in range(HORIZON_WEEKS)]
    out = {}
    for sku, by_week in sales.units.items():
        last = ends[-CARRY_WEEKS:]
        level = sum(by_week.get(w, 0) for w in last) / sum(week_index(sku, w) for w in last)
        if sku in sales.closes:
            level = 0.0
        total = [0.0]
        for w in horizon:
            units = by_week.get(w, 0) if w <= ends[-1] else level * week_index(sku, w)
            for _ in range(WEEK):
                total.append(total[-1] + units / WEEK)
        out[sku] = total
    return out


def plan_account(rng, account_id: str, sales: Sales, price, b=None, surge=None) -> list[PO]:
    """Every PO of one account with its lines, [(size, units)]: A5.02's count a year, and the year's dollars to the cent. `surge`: disaster 1's one
    order, ((its day, its ship-to), the size), which carries the size at A3.16's times its line; what follows it orders that much less."""
    b = b or _bundle()
    name = SHARE_ACCOUNT[account_id]
    years, targets = schedule(rng, name, b), account_targets(account_id, b)
    total = running_sales(sales)
    origin = week_ends()[0] - timedelta(days=WEEK - 1)
    at = lambda sku, d: total[sku][min(max(0, (d - origin).days), len(total[sku]) - 1)]  # noqa: E731
    channel = PALLET_CHANNEL.get(name, "grocery")
    least = {s: PRODUCT[s]["case_pack_qty"] * (1 if name in DISTRIBUTORS else PRODUCT[s]["pallet"][channel][0])
             for s in sales.units}
    weekly = {s: sum(w.values()) / max(1, sum(1 for n in w.values() if n)) or 1 for s, w in sales.units.items()}
    opens = min(sales.first.values())                           # before it an account has no shelf: its orders are its opening stock
    owed = defaultdict(float)                                   # (ship-to, size): units of sales not yet ordered
    out = []
    for s in sales.waited & sales.units.keys():
        opening = next((po for y in years.values() for po in y if po.arrives >= sales.first[s]), None)
        if opening:
            opening.opens |= {s}
    for year, pos in years.items():
        cover = [{s: (at(s, po.until) - at(s, po.arrives)) * po.share for s in sales.units} for po in pos]
        cost = [{s: cents(price(s, po.day)) for s in sales.units} for po in pos]

        def run(factor: float):
            """The year at `factor` units ordered a unit sold: (lines by PO, cents, what is still owed)."""
            left, lines, spent = defaultdict(float, owed), [], 0
            for po, need, at_cents in zip(pos, cover, cost):
                for s, n in need.items():
                    left[po.ship_to, s] += n
                open_ = []
                for s in need:
                    if sales.first[s] > max(po.arrives, opens):
                        continue
                    if s in sales.closes and po.day > sales.closes[s]:
                        left[po.ship_to, s] = 0.0
                        continue
                    open_.append((left[po.ship_to, s] / weekly[s], s))
                open_.sort(reverse=True)
                new = sorted(po.opens & {s for _, s in open_})     # a size the shelves wait on comes first
                old = [x for x in open_ if x[1] not in new]
                take = new + [s for _, s in old[:max(0, po.asked - len(new))] if left[po.ship_to, s] * factor >= _middle((0, least[s]))]
                more = surge[1] if surge and (po.day, po.ship_to) == surge[0] else None
                if more and more not in take:
                    take.append(more)
                got = []
                for s in take or [s for _, s in open_[:1]]:
                    pack = PRODUCT[s]["case_pack_qty"]
                    units = max(least[s], round(left[po.ship_to, s] * factor / pack) * pack)
                    if s == more:
                        units *= seed_case_pack.SCRIPTED.order_times
                    left[po.ship_to, s] -= units / factor
                    spent += units * at_cents[s]
                    got.append((s, units))
                lines.append(got)
            return lines, spent, left

        target = targets[year]
        sold = sum(n * c[s] for need, c in zip(cover, cost) for s, n in need.items())
        low, high = 0.0, target / sold
        while run(high)[1] < target:
            high += high
        best, at_best = None, 0.0
        for _ in range(SEARCH_STEPS):
            mid = _middle((low, high))
            got = run(mid)
            if got[1] <= target:
                low = mid
                if best is None or got[1] > best[1]:
                    best, at_best = got, mid
            else:
                high = mid
        lines, spent, owed = best
        held = next((i for i, po in enumerate(pos) if surge and (po.day, po.ship_to) == surge[0]), None)      # its lines stay as ordered
        _close(lines, cost, target - _top_up(lines, cost, target - spent, spent, held), held)
        for po, got in zip(pos, lines):
            po.lines, po.first = got, sales.first
        print(f"    {name} {year}: {len(pos)} POs, {sum(map(len, lines)) / len(pos):.1f} lines, "
              f"{at_best * sold / target:.2f} of the need a dollar bought, {at_best:.3f} units ordered a unit sold")
        out += pos
    return out


def _top_up(lines, cost, gap: int, spent: int, held=None) -> int:
    """Spread the dollars left over the year's largest lines, a case each, until none fits; returns the cents spent."""
    rank = sorted(((u * cost[i][s], i, k) for i, got in enumerate(lines) if i != held for k, (s, u) in enumerate(got)), reverse=True)
    added = True
    while added:
        added = False
        for _, i, k in rank:
            sku, units = lines[i][k]
            case = PRODUCT[sku]["case_pack_qty"]
            if case * cost[i][sku] <= gap:
                lines[i][k] = sku, units + case
                gap -= case * cost[i][sku]
                spent += case * cost[i][sku]
                added = True
    return spent


def _close(lines, cost, gap: int, held=None) -> None:
    """Put the year's last cents on one order, the nearest to the year's mean that can take them. Where every price is the same (Costco's two
    packs), the year lands on the nearest pack."""
    worth = lambda i: sum(u * cost[i][s] for s, u in lines[i])  # noqa: E731
    mean = _middle([worth(i) for i in range(len(lines))])
    order = sorted(range(len(lines)), key=lambda i: abs(worth(i) - mean))
    prices = {cost[i][s] for i in order for s, _ in lines[i]}
    step = gcd(*prices)
    gap = round(gap / step) * step
    for i in order:
        if len(lines[i]) > 1 and i != held:
            done = close_exactly(lines[i], cost[i], worth(i) + gap)
            if done:
                lines[i] = done
                return
    raise RuntimeError("no order can close the year")


def dpi_doors(kehe: list[str], opened: set, b) -> set[str]:
    """The doors tagged KeHE that DPI served in the window's first year: its part of the two's dollars. `kehe` in store order;
    `opened` holds every door open that year."""
    share = b.constant("group9_ledger", "SHARE")
    part = share["DPI"][0] / (share["DPI"][0] + share["KeHE"][0])
    return {s for i, s in enumerate(s for s in kehe if s in opened) if int((i + 1) * part) > int(i * part)}


def load_sales(cur) -> dict[str, Sales]:
    """{account: Sales} from the scans and the shelf log."""
    b = _bundle()
    cur.execute("SELECT store_id, coalesce(retailer_id, distributor_id) FROM raw.stores ORDER BY store_id")
    seller = dict(cur.fetchall())
    kehe = [s for s, a in seller.items() if a == "DIST-KEHE"]
    cur.execute("SELECT store_id FROM raw.distribution_log GROUP BY 1 HAVING min(authorized_date) < %s",
                (_year_days(1)[0],))
    opened = {r[0] for r in cur.fetchall()}
    dpi = dpi_doors(kehe, opened, b)

    units = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    leg = leg_units(b)
    cur.execute("SELECT store_id IN (SELECT unnest(%s::text[])), coalesce(retailer_id, distributor_id), sku, week_ending,"
                " sum(units_sold) FROM raw.scan_data JOIN raw.stores USING (store_id) GROUP BY 1, 2, 3, 4"
                " ORDER BY 1, 2, 3, 4", ([str(s) for s in sorted(dpi)],))
    for is_dpi, account, sku, week, n in cur.fetchall():
        t, n = min(len(leg) - 1, week.year - WINDOW_START.year), float(n)
        if account == "RET-WHOLEFOODS":
            units["DIST-UNFI"][sku][week] += n * leg[t]
            units[account][sku][week] += n * (1 - leg[t])
        elif is_dpi:
            units["DIST-DPI"][sku][week] += n
            if t:                                               # KeHE took the account's line over in 2024
                units[account][sku][week] += n
        else:
            units[account][sku][week] += n

    first, closes = defaultdict(dict), defaultdict(dict)
    cur.execute("SELECT store_id, sku, min(authorized_date), bool_or(deauthorized_date IS NULL), max(deauthorized_date)"
                " FROM raw.distribution_log GROUP BY 1, 2 ORDER BY 1, 2")
    for store, sku, since, still, until in cur.fetchall():
        for account in ({seller[store]} | ({"DIST-UNFI"} if seller[store] == "RET-WHOLEFOODS" else set())
                        | ({"DIST-DPI"} if store in dpi else set())):
            first[account][sku] = min(since, first[account].get(sku, since))
            end = date.max if still else until
            closes[account][sku] = max(end, closes[account].get(sku, end))
    import seed_plant_hold  # deferred: it loads this module
    waits = seed_plant_hold.shelf_waits({(a, s): d for a in first for s, d in first[a].items()}, b)
    for (a, s), day in waits.items():
        first[a][s] = day or date.max
    return {a: Sales(a, {s: dict(w) for s, w in sorted(units[a].items())}, first[a],
                     {s: d for s, d in closes[a].items() if d != date.max}, frozenset(s for x, s in waits if x == a))
            for a in SHARE_ACCOUNT if units[a]}


def wholesale_orders(cur, accounts, price, sales=None, surge=None) -> list[tuple[str, PO]]:
    """[(account, PO)] for `accounts`, in date order; `price(account, size, day)` is what the invoice carries. Each
    account draws on its own stream, so one account's plan moves no other's. `sales`: load_sales' where the caller has them. `surge(account)`:
    plan_account's, the settled disaster's by default."""
    sales, surge, out = sales or load_sales(cur), surge or seed_case_pack.surge, []
    streams = {a: init_rng(seed) for a, seed in STREAMS.items()}
    for account in accounts:
        rng = streams[account]
        out += [(account, po) for po in plan_account(rng, account, sales[account],
                                                     lambda s, d, a=account: price(a, s, d), surge=surge(account))]
    return sorted(out, key=lambda x: (x[1].day, x[0], x[1].ship_to))
