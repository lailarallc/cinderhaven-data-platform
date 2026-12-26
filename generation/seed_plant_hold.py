"""The co-packers' hold (A10.07): what the plant could not ship while they held its runs (U10, slice 8; rulings 20261225-0130 and
20261225-0530, for owner review).

A run that would complete at a held co-packer completes at the release plus A5.29's lead and is received the week after
(seed_costing.slip_windows). Until then a co-packed size ships what was made before the hold, line by line, whole cases:
- online first, as it sells. An online line whose size is gone takes another flavour of the same size, by SKU, that has stock and is not in
  the order already: its size and name change, nothing else. An order with a line that finds none is not placed (owner, 2026-12-25).
- then the week's wholesale lines, the largest account by A5.38's year first (A5.26), the small shops last.

What a line does not get is a Cinderhaven `allocation_shortage` revision, not a fill failure, and is ordered again on the account's next PO
after the held runs land that carries the size. Units no later PO can take are lost, and counted.

A run ordered before the hold is the one the plant ordered with no hold in sight (`Hold.replay`). No draw is made here. Nothing iterates:
no held run lands inside the window. seed_plant_calendar works this out once, the wholesale writers apply it to the same orders, and
costing walks the same slip and the same runs, all in seed_all.py's one process."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

import seed_orders
import seed_po_revisions as po
from seed_config import ALL_PRODUCTS, DISCONTINUED, WINDOW_START
from seed_ladder import SHARE_ACCOUNT
from seed_plant_stockouts import WEEK_DAYS, WHOLESALE, week_ending

REASON = "allocation_shortage"
RETAILER, DISTRIBUTOR, SMALL = WHOLESALE


@dataclass
class Hold:
    slip: dict                                    # {size: (hold, until)}: seed_costing.slip_windows()'s
    first: date                                   # the week that holds the first hold day, by its Saturday
    last: date                                    # the last week before a held run can ship
    replay: dict = field(default_factory=dict)    # {size: (hold, opening day, launch build, {order day: units})}: replayed()'s
    cuts: dict = field(default_factory=dict)      # {(channel, order's place, size): units not shipped}
    again: dict = field(default_factory=dict)     # {(channel, order's place, size): units ordered again there}
    lost: list = field(default_factory=list)      # (channel, order's place, size, units) no later PO could take
    moves: list = field(default_factory=list)     # order_again()'s: each cut, and where its units went
    swaps: list = field(default_factory=list)     # (channel, order, size asked for, size sent, units)


_HOLD: Hold | None = None                         # the run's own, once seed_plant_calendar has settled it
_WAITED: frozenset | None = None                  # the sizes the scan writer kept off the shelves, once it has run


def settle(hold: Hold | None) -> None:
    global _HOLD
    _HOLD = hold


def settled() -> Hold | None:
    return _HOLD


def window(slip: dict) -> Hold:
    """The weeks in which a held co-packer's sizes sell only what they had."""
    return Hold(slip, week_ending(min(on for on, _ in slip.values())), week_ending(max(until for _, until in slip.values())))


def ordered_ahead(listed: dict, bundle) -> dict:
    """{size: the first PO day of any account that carries it}, off `listed` as shelf_waits() reads it. An account with no shelf yet orders
    from its first PO (seed_orders.plan_account): Costco's first club packs go in weeks before the set (the later hold, 2026-12-26)."""
    first, out = {}, {}
    for (account, _sku), since in listed.items():
        first[account] = min(since, first.get(account, since))
    for (account, sku), since in listed.items():
        name = SHARE_ACCOUNT[account]
        po_ = seed_orders.first_po(name, date.min, date.min if since == first[account] else since, bundle)
        if po_:
            out[sku] = min(po_.day, out.get(sku, po_.day))
    return out


def late_launches(slip: dict, ahead: dict | None = None) -> frozenset:
    """The sizes whose launch build falls due while their co-packer is held: by the day they go on sale, or the first order `ahead` of it, as
    seed_costing.opens_on reads it off the orders."""
    opens = {p["sku"]: min(p["available_from"], (ahead or {}).get(p["sku"], date.max)) for p in ALL_PRODUCTS}
    return frozenset(s for s, (on, until) in slip.items() if on <= opens[s] < until)


def shelf_waits(listed: dict, bundle) -> dict:
    """{(account, size): the first day the size can be on its shelves, None for never}, each late launch only: the day its opening PO
    arrives, the account's first PO dated after the hold's last week (every earlier one is cut to nothing) that arrives once it is listed.
    `listed` {(account, size): the day it is first listed}. PO dates and arrivals are A5.02's and A5.06's, with no draw in them, so the
    scans know the day before any order is planned (ruling 20261225-1700)."""
    import seed_costing  # deferred: costing loads this module
    if not seed_costing.SLIP_HELD_RUNS:
        return {}
    slip = seed_costing.slip_windows(bundle, {p["sku"]: p for p in ALL_PRODUCTS})
    late, last = late_launches(slip, ordered_ahead(listed, bundle)), window(slip).last
    opening = {k: seed_orders.first_po(SHARE_ACCOUNT[k[0]], last, since, bundle) for k, since in listed.items() if k[1] in late}
    return {k: po_ and po_.arrives for k, po_ in opening.items()}


def scans_waited(sizes) -> None:
    global _WAITED
    _WAITED = frozenset(sizes)


def check_waited(runs: list, lead_weeks, slip: dict) -> None:
    """One rule, two readers: the sizes the scan writer kept back are the ones whose launch build costing finishes late. A size kept back
    only for an order ahead of its set is not one of them: its first order moves past the hold, and its launch build with it."""
    late = {r[1] for r in runs if r[6] == "launch_build" and r[4] - r[3] > timedelta(weeks=lead_weeks(r[1]))}
    if _WAITED is None or late != _WAITED & late_launches(slip):
        raise RuntimeError("the sizes the scans keep off the shelves are not the ones whose launch build the hold makes late")


def families(sizes) -> dict[str, list]:
    """{size: the other flavours of the same size, in SKU order}. A club pack has none: it is no shelf size."""
    of = {p["sku"]: (p["kind"], p["size_index"]) for p in ALL_PRODUCTS if p["sku"] in sizes}
    return {s: sorted(x for x, k in of.items() if x != s and k == of[s]) if of[s][1] is not None else [] for s in of}


def swap(lines: list, stock: dict, family: dict) -> tuple[dict, list, list]:
    """One pass over the window's online orders, by day then order, on their lines (day, channel, order, size, units). Returns ({size: units
    sent}, swaps, every line of the orders with a size that finds no flavour in stock). Such an order is not placed at all, so it takes
    nothing (owner, 2026-12-25). `stock` {size: units at the window's start}, every held size in it."""
    left, sent, swaps, unplaced, orders = dict(stock), defaultdict(int), [], [], defaultdict(list)
    for line in lines:
        orders[line[0], line[2]].append(line)
    for (day, order), mine in sorted(orders.items()):
        inside, took, moved = {x[3] for x in mine}, defaultdict(int), []
        for _day, channel, _order, sku, units in sorted(mine, key=lambda x: x[3]):
            if sku not in stock:
                continue
            others = (k for k in family.get(sku, ()) if k not in inside and day < DISCONTINUED.get(k, date.max))
            got = next((k for k in (sku, *others) if left.get(k, 0) - took[k] >= units), None)
            if got is None:
                unplaced += mine
                break
            took[got] += units
            if got != sku:
                inside.add(got)
                moved.append((channel, order, sku, got, units))
        else:
            swaps += moved
            for k, n in took.items():
                if n:
                    left[k] -= n
                    sent[k] += n
    return dict(sent), swaps, unplaced


def allocate(orders: dict, stock: dict, hold: Hold, rank: dict) -> dict:
    """{(channel, order's place, size): units cut}: each week's lines served from `stock`, what online left, in rank order.
    `orders` {channel: [(account, Order)]}; `rank` {(account, window year): its place, 0 the largest}."""
    weeks = defaultdict(list)
    for channel, those in orders.items():
        for place, (account, o) in enumerate(those):
            week = week_ending(o.day)
            if not hold.first <= week <= hold.last:
                continue
            at = rank.get((account, o.day.year - WINDOW_START.year), len(rank))
            for ln in o.lines:
                if ln.sku in stock and ln.current > 0:
                    weeks[week, ln.sku].append((at, o.day, channel, place, ln.current))
    left, cuts = dict(stock), {}
    for (_week, sku), lines in sorted(weeks.items()):
        for _at, _day, channel, place, units in sorted(lines):
            served = units if units <= left[sku] else left[sku] // po.PACK[sku] * po.PACK[sku]
            left[sku] -= served
            if served < units:
                cuts[channel, place, sku] = units - served
    return cuts


def order_again(orders: dict, cuts: dict, hold: Hold, fits=None) -> list[tuple]:
    """[(channel, the cut order's place, size, units, the place of the order that takes them, None when lost)]: a cut's units go on the
    account's next PO after the window that carries the size, the same ship-to first on the same day. `fits` limits what a small shop's
    order takes. It is asked for in whole cases: loose units, which only a year's last order carries, are not asked for again and are lost."""
    later = defaultdict(list)
    for channel, those in orders.items():
        for place, (account, o) in enumerate(those):
            if week_ending(o.day) > hold.last and not o.cancel:
                for ln in o.lines:
                    if ln.current > 0:
                        later[channel, account, ln.sku].append((o.day, o.ship_to, place, o, ln))
    again, moves = defaultdict(int), []
    for (channel, place, sku), units in sorted(cuts.items()):
        account, o = orders[channel][place]
        lost = units % po.PACK[sku]
        units -= lost
        for _day, _to, at, taker, ln in sorted(later[channel, account, sku], key=lambda x: (x[0], x[1] != o.ship_to, x[2])) if units else ():
            if channel != SMALL or fits is None or fits(taker, units + again[channel, at, sku], ln.price):
                again[channel, at, sku] += units
                moves.append((channel, place, sku, units, at))
                break
        else:
            lost += units
        if lost:
            moves.append((channel, place, sku, lost, None))
    return moves


def note_moves(hold: Hold, moves: list) -> None:
    again = defaultdict(int)
    for channel, _place, sku, units, at in moves:
        if at is not None:
            again[channel, at, sku] += units
    hold.moves, hold.again, hold.lost = moves, dict(again), [x[:4] for x in moves if x[4] is None]


def _cut(o, ln, units: int, edi: bool) -> None:
    """Take `units` off a line's last quantity: Cinderhaven's own revision, on the day of the line's last one or of the PO."""
    mine = [x for x in o.rows if x.line is ln]
    row = po.Row(max([o.day, *(x.day for x in mine)]), po.CINDERHAVEN, "cut", REASON, ln, before=ln.current, after=ln.current - units)
    if ln.current == units:
        row.kind, ln.cancelled = "cancel_line", True
    elif edi and not mine:                        # raised as the order is acknowledged
        row.on_855, ln.acknowledged = True, row.after
    o.rows.append(row)
    ln.current -= units
    ln.planned -= units
    ln.revisions += 1


def _renumber(o) -> None:
    """The PO's rows in date order again, a line's before the whole order's, each dated against the ship date then in force."""
    o.rows.sort(key=lambda x: (x.day, x.line is None))
    in_force = o.asked
    for n, row in enumerate(o.rows, 1):
        row.number, row.days_before = n, (in_force - row.day).days
        if row.line is None and row.kind == "date_change":
            in_force = row.ship_after


def _add(o, ln, units: int) -> None:
    """The line was asked for `units` more from the first."""
    for row in o.rows:
        if row.line is ln:
            row.before += units
            row.after += 0 if row.kind == "cancel_line" else units
    ln.planned, ln.current, ln.original = ln.planned + units, ln.current + units, ln.original + units
    if ln.acknowledged is not None:
        ln.acknowledged += units


def apply(channel: str, orders: list, hold: Hold | None = None) -> list:
    """Write the settled cuts and re-orders on a channel's orders, in standing_pos()'s own order. Returns the orders."""
    hold = hold or _HOLD
    if hold is None:
        return orders
    for (ch, place, sku), units in hold.again.items():
        if ch == channel:
            _add(orders[place], next(x for x in orders[place].lines if x.sku == sku), units)
    touched = defaultdict(list)
    for (ch, place, sku), units in hold.cuts.items():
        if ch == channel:
            touched[place].append((sku, units))
    for place, lines in touched.items():
        o = orders[place]
        for sku, units in lines:
            _cut(o, next(x for x in o.lines if x.sku == sku), units, edi=channel != SMALL)
        if all(x.cancelled for x in o.lines):     # nothing left on the PO: one row for the whole order, as any cancelled one
            gone = [x for x in o.rows if x.kind == "cancel_line" and x.reason == REASON]
            o.cancel = po.Row(max(x.day for x in o.rows), po.CINDERHAVEN, "cancel_order", REASON)
            o.rows = [x for x in o.rows if x not in gone] + [o.cancel]
        _renumber(o)
    return orders


def ranks(b) -> dict:
    """{(account, window year): its place by A5.38's share of wholesale, 0 the largest}."""
    share = b.constant("group9_ledger", "SHARE")
    return {(account, t): place for t in range(len(share["Walmart"]))
            for place, account in enumerate(sorted(SHARE_ACCOUNT, key=lambda a: (-share[SHARE_ACCOUNT[a]][t], a)))}


def replayed(runs: list, sku: str, on: date) -> tuple:
    """(hold, the day the size opened, launch build, {order day: units}) of the no-hold world's runs of `sku` ordered before `on`. The day
    stands though the hold cuts the orders that set it: they were asked for. A launch build ordered on or after `on` is None: it is
    sized with the hold known."""
    launch = next(r for r in runs if r[6] == "launch_build")
    return on, launch[4], launch[5] if launch[3] < on else None, {r[3]: r[5] for r in runs if r is not launch and r[3] < on}


def stock_at(runs: list, on_hand: dict, first: date) -> int:
    """Units of one size on hand as the window's first week starts: the shelf at the week end before it, and a run that completed there."""
    before = first - timedelta(days=WEEK_DAYS)
    return on_hand.get(before, 0) + sum(r[5] for r in runs if r[4] == before)
