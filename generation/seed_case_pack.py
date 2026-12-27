"""Disaster 1, the case-pack keystroke (plan U11, slice 11; spec 07 and scripted-disasters.md): a 12 is typed as 144 for one size at one Walmart center.

Everything there is priced by the case, so the size's shelf price and its cost on file both come out twelve times too low. Online orders at that center's
stores run at 40 times for four days, sixty of its stores sell out, and the center orders four times its usual. The plant runs dry the week after and Walmart
is served first, so Kroger and Sprouts are cut, and what is left on their lines ships short. Buyers flip the jars at $5.49: two resellers take the Buy Box on Amazon
for three weeks, and the own site loses three weeks of the size's orders. Walmart pays the
big order at the wrong cost and takes the rest as a deduction.

ON since 2026-12-25 (CASE_PACK_ON; rulings 20261225-1230, -1300 and -1500, and the owner on the worlds without it). One switch for all of it. seed_marketplace.py
writes the Amazon leg's rows, among the ordinary ones. Printed figures stay "without the disaster", with the others beside them (owner, 2026-12-24).

SCRIPTED below is the one place a scripted value lives, each beside its source. "Accepted" is the owner's word of 2026-12-24: "scripted for the disaster,
not measured". "Ruled" is ruling 20261224-2330, by the reviewer, for owner review.

What the script cannot do in a world stops that world's build and names its run seed and why (ComesBack, WHY). Run seed 0 stays stopped: it is the printed
world. Any other is built again with the disaster wholly off (OFF; tests/harness.py), and the run says so in its first lines and in its table of legs. A run
with such a world in it is a rehearsal, but for the four the owner accepted (case_pack_why.ACCEPTED). The handling was fixed before any world was built with the switch on (ruling 20261225-0100, section 4)."""
from __future__ import annotations

import os
import contextlib
import io
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import cache
from pathlib import Path

import seed_config
import seed_error_injection as injection
import seed_plant_stockouts as plant
import shelf_plan
from case_pack_why import ACCEPTED, WHY
from seed_config import ALL_SKUS, LAUNCH_SKUS, WINDOW_START, keyed_rng, on_sale, shelf_price, wholesale_price
from seed_ladder import CENTS, PERCENT, cents

CASE_PACK_ON = False
CASE_PACK_SEED = 1210


@dataclass(frozen=True)
class Script:
    keyed: date
    found: date
    surge_days: int
    online: float
    surge: int
    ordered_from: date
    order_times: int
    dry: int
    site_from: date
    site_to: date
    site_share: float
    most_jars: int
    resellers: int
    cancels: int
    cancel_from: date
    cancel_to: date
    leave_early_to: date
    plant_week: date
    deducted: date
    filed: date
    match_from: date
    match: float


#: Scripted for the disaster, not measured. No row outside A3.14 to A3.16 gives any of these
SCRIPT = {
    # A3.16's own cascade
    "surge_days": 4,                      # days 0 to 3
    "online": 0.08,                       # the online share of the size's Walmart units on an ordinary day
    "surge": 40,                          # times that
    "order_times": 4,                     # the center's order, against the line the same order would carry
    "dry": 60,                            # stores that sell out
    "site_share": 0.30,                   # of the own site's orders that hold the size
    "most_jars": 2000,                    # A3.16's 3P sellers: the site and Amazon together lose no more (accepted, 3A)
    "resellers": 2,                       # ruled, 1: the fewest "3P sellers" allows. Between them they list the 2,000, half each
    "match": 5.49,                        # what they list at, and what Sprouts matches
    # its days
    "keyed": date(2024, 8, 5),            # start-ruling 21
    "found": date(2024, 8, 8),            # A3.16's three days, by a retailer's buyer
    "ordered_from": date(2024, 8, 6),     # accepted, 1: the center is the first to order the size on or after it
    "site_from": date(2024, 8, 12),       # ruled, 8
    "site_to": date(2024, 9, 1),          # accepted, 3: the listings end, and the Buy Box loss with them
    "cancels": 12,                        # accepted, 4: Subscribe & Save, out of the year's own
    "cancel_from": date(2024, 8, 12), "cancel_to": date(2024, 8, 18),      # ruled, 6
    "leave_early_to": date(2024, 12, 31),  # owner, 2026-12-24: the size's subscribers who would have left up to then leave that week, their later boxes with them
    "plant_week": date(2024, 8, 17),      # accepted, 5: the scan week the size's own nearest stockout week moves to. Walmart is served first (ruled, 7)
    "deducted": date(2024, 9, 9), "filed": date(2024, 10, 7),              # start-ruling 19
    "match_from": date(2024, 9, 22),      # ruled, 8: the scan week that holds spec 07's 09-23
}
SCRIPTED = Script(**SCRIPT)

ORIGINAL = "CHP-AS-001-S"                 # A3.14's item
PACK = 12                                 # A3.14: 144 is a dozen cases of a dozen
KEYED_PACK = PACK * PACK
FIRST, LAST = date(2024, 8, 5), date(2024, 9, 28)      # week 32's Monday, the Saturday that ends week 39
CHAINS = ("Walmart", "Kroger", "Sprouts")
STEPS = ("AS-001 at all three chains", "another size at all three", "Walmart and Kroger", "Walmart and Sprouts", "Walmart alone", "none")
KROGERS, SPROUTS_ = (0, 1, 2), (0, 1, 3)   # the steps in STEPS whose item the chain lists
WALMART, KROGER, SPROUTS = "RET-WALMART", "RET-KROGER", "RET-SPROUTS"
STREAM, KIND, CONTROL = "case_pack_keystroke", "uom_confusion", "item_setup_preflight"
DEDUCTED_AS, CUT_REASON = "pricing_error", "allocation_shortage"
MATCH_FUNDED = "billback"
SERVED = plant.SERVED                       # Walmart's sales of the moved week as the plant's walk reads them: they leave a shelf that ends empty
NEVER_ORDERED = "the units were never ordered again"
BOX_NEVER_SENT = "its subscriber had left, so this box was never sent"        # its day and its cents follow
CANON = Path(__file__).resolve().parents[1] / "sql" / "canonical_gather.sql"
YEAR_HELD = "the orders landed later in the year, whose print is held: the loss is what the year would have been above it"
DEPTH_PLACES = 4                         # a cut is kept to a hundredth of a point
A_MONTH_ON = timedelta(days=32)          # from a month's first day, always in the next month
ACCOUNT, ORDER, TYPE, AMOUNT, DAY = 1, 2, 4, 6, 7    # where a row of seed_retailer's `deduction` has them
TRIES = 6                                 # plans made before a center's order is said not to settle


#: The environment variable that holds the disaster off in one world: the key in WHY it came back for. tests/harness.py sets it and clears a stray one
OFF = "CINDERHAVEN_DISASTER_1_OFF"
GUARD = "disaster_1"                      # what seed_all.py reports a world that came back as
CANCELLED = "its order of the size is cancelled in the world without the surge"
BY_THE_SURGE = "the surge itself cancels its order: the script's rule, not the world's"


class ComesBack(RuntimeError):
    """The script cannot be carried out in this world as it was ruled. It goes back to the owner queue; no value here is moved to fit. `why`: a key of WHY."""

    def __init__(self, why: str):
        self.why = why
        super().__init__(f"disaster 1 at run seed {seed_config.RUN_SEED} comes back: {WHY[why]}")

    def __reduce__(self):                 # it crosses from the online stores' process, and is raised there
        return ComesBack, (self.why,)


def held_off() -> str | None:
    """Why this world is built with the disaster wholly off, a key of WHY; None in every other world."""
    why = os.environ.get(OFF) or None
    if why and (why not in WHY or seed_config.RUN_SEED == 0):
        raise RuntimeError(f"{OFF} is set to no reason the script has, or at run seed 0, which is never built with the disaster off")
    return why


def active() -> bool:
    """The disaster is an injected error: the world with no errors has none of it, switch or no switch. Nor has a world it came back from."""
    return CASE_PACK_ON and injection.injecting() and not held_off()


def first_line() -> str | None:
    """What a build says before anything else in a world the disaster came back from."""
    why = held_off() if CASE_PACK_ON else None
    return f"DISASTER 1 IS WHOLLY OFF IN THIS WORLD. Run seed {seed_config.RUN_SEED} came back: {WHY[why]}." + (
        "" if ACCEPTED.get(seed_config.RUN_SEED) == why else " A run that holds this world is a rehearsal.") if why else None


def year_end(day: date) -> date:
    return date(day.year + 1, 1, 1) - timedelta(days=1)


def stream(*key):
    return keyed_rng(CASE_PACK_SEED, *key)


# ---------------------------------------------------------------- the item and its prices
def on_all_through(shelf) -> set[str]:
    """The sizes of one chain's list, [(size, first day, first day off it or None, ...)], that are on it from FIRST to LAST."""
    return {size for size, since, gone, *_ in shelf if since <= FIRST and (gone is None or gone > LAST)}


def pick(on: dict[str, set[str]], fits: set[str]) -> tuple[int, str | None]:
    """(the step in STEPS, the item). `on`: each chain's sizes; `fits`: the sizes that pack 12 and are made in-house. The order was ruled before the
    count was run (ruling 20261224-2130, S1) and is not changed after."""
    walmart, kroger, sprouts = (on[c] & fits for c in CHAINS)
    everywhere = walmart & kroger & sprouts
    if ORIGINAL in everywhere:
        return 0, ORIGINAL
    for step, sizes in enumerate((everywhere, walmart & kroger, walmart & sprouts, walmart), 1):
        if sizes:
            return step, min(sizes)
    return len(STEPS) - 1, None


def item() -> tuple[int, str | None]:
    """This run seed's step and size, off the shelf plan alone. The size is a built world's own, so it is never printed."""
    fits = {p["sku"] for p in ALL_SKUS + LAUNCH_SKUS if p["case_pack_qty"] == PACK and p["mode"] == "in"}
    return pick({c: on_all_through(shelf_plan.chain_shelf(c)) for c in CHAINS}, fits)


def check_not_held(sizes) -> None:
    """Stop if the disaster's size is one of the co-packers' held `sizes` (A10.07): the two were joined on their never meeting (`item` takes in-house sizes)."""
    if active() and item()[1] in set(sizes):
        raise RuntimeError("disaster 1's size is one the co-packers' hold holds: the two are not worked out together")


def legs(step: int) -> dict[str, bool]:
    """Which chains the disaster reaches, from the item's own step. No test reads a typed list of seeds."""
    return {KROGER: step in KROGERS, SPROUTS: step in SPROUTS_}


def wrong_shelf(sku: str) -> float:
    """The shelf price the wrong pack makes: a case's price over 144, to the cent."""
    return cents(shelf_price("Walmart", sku, SCRIPTED.keyed.year - WINDOW_START.year) * PACK / KEYED_PACK) / CENTS


def wrong_cost(sku: str) -> float:
    """The cost the wrong pack puts on Walmart's file, to the cent: raw.retailer_order_lines holds cents."""
    return cents(wholesale_price(WALMART, sku, SCRIPTED.keyed) * PACK / KEYED_PACK) / CENTS


def under_the_shelf(sku: str, step: int, price: float = SCRIPTED.match) -> bool:
    """A3.16: $5.49 is below every grocery shelf the size is on. Walmart lists it in every step (pick)."""
    t = SCRIPTED.keyed.year - WINDOW_START.year
    names = {WALMART: "Walmart", KROGER: "Kroger", SPROUTS: "Sprouts"}
    return all(price < shelf_price(names[a], sku, t) for a, there in {WALMART: True, **legs(step)}.items() if there)


# ---------------------------------------------------------------- the center and its stores
def runs(stores: Iterable[tuple[str, str, str]], centers: int) -> list[list[str]]:
    """Each center's stores, the centers in the order their ship-to points have (seed_orders). `stores`: (region, state, store id) of Walmart's. In that
    order they are cut into as many equal runs as there are centers (ruled, 2): a rule, with nothing drawn and no number typed."""
    order = [s for *_, s in sorted(stores)]
    return [order[k * len(order) // centers:(k + 1) * len(order) // centers] for k in range(centers)]


def dry_stores(carry: Iterable[str]) -> list[str]:
    """The stores that sell out, drawn from those of the center that carry the size."""
    carry = sorted(carry)
    if len(carry) < SCRIPTED.dry:
        raise ComesBack("stores")
    return sorted(stream("dry").sample(carry, SCRIPTED.dry))


# ---------------------------------------------------------------- the stores' week, the empty shelves and the chain's year
SURGE_WEEK = plant.week_ending(SCRIPTED.keyed)       # the four days are all in it


def _poisson(rng, mean: float) -> int:
    from seed_scan_data import poisson               # deferred: the scan seeder loads a good deal
    return poisson(rng, mean)


def _some(rng, n: int, share: float) -> int:
    return sum(rng.random() < share for _ in range(n))


def days_back(week: date, arrives: date) -> int:
    """How many of the scan week's seven days have the center's order behind them."""
    return min(plant.WEEK_DAYS, max(0, (week - arrives).days + 1))


def scans(rows: Mapping[tuple[str, date], tuple[int, int]], center: Sequence[str], dry: Sequence[str], arrives: date, shelf: int,
          wrong: int, s: Script = SCRIPTED) -> tuple[dict[tuple[str, date], tuple[int, int]], dict[str, int]]:
    """({(store, week): (units, cents)} of each row that changes, {store: its units paid at the wrong price}).
    `rows`: the size's Walmart rows of the year, every one; `shelf` and `wrong` in cents.

    - The surge: the online part of a store's own ordinary week, on the surge's days, times the surge. Every online unit of those days is paid for at the
      wrong price (ruled, 10). Units taken at the shelf that week keep theirs.
    - The empty shelf: a dry store sells nothing from the next week until the center's order arrives, and that week's units in the share of its days left.
    - The chain's year of units holds: what the two add is taken from the size's other rows of the year, each unit as likely as another; what they
      lack is put there."""
    rng, center, dry, out, paid = stream("scans"), sorted(center), set(dry), {}, {}
    if not dry <= set(center):
        raise ValueError("a store that sells out is another center's")
    ordinary, part = defaultdict(list), s.surge_days / plant.WEEK_DAYS
    for (store, _week), (units, _dollars) in rows.items():
        ordinary[store].append(units)
    for store in center:
        at = store, SURGE_WEEK
        if at not in rows:
            continue
        units, dollars = rows[at]
        online = _some(rng, units, s.online * part)
        extra = _poisson(rng, (s.surge - 1) * s.online * part * sum(ordinary[store]) / len(ordinary[store]))
        out[at] = units + extra, dollars - round(online * (dollars / units if units else shelf)) + (online + extra) * wrong
        paid[store] = online + extra
    for store in sorted(dry):
        for week in sorted(w for at, w in rows if at == store and w > SURGE_WEEK and days_back(w, arrives) < plant.WEEK_DAYS):
            units, dollars = rows[store, week]
            left = _some(rng, units, days_back(week, arrives) / plant.WEEK_DAYS)
            out[store, week] = left, round(dollars * left / units) if units else 0
    others = sorted(k for k in rows if k not in out)
    added = sum(units - rows[k][0] for k, (units, _) in out.items())
    if added > 0:
        pool = [k for k in others for _ in range(rows[k][0])]
        if added > len(pool):
            raise ComesBack("year_units")
        moved, sign = rng.sample(pool, added), -1
    else:
        moved, sign = rng.choices(others, weights=[rows[k][0] for k in others], k=-added) if added else [], 1
    count = defaultdict(int)
    for k in moved:
        count[k] += sign
    for k, n in count.items():
        units, dollars = rows[k]
        out[k] = units + n, round(dollars * (units + n) / units)
    return out, paid


# ---------------------------------------------------------------- what the run settled on
@dataclass(frozen=True)
class Settled:
    sku: str
    step: int
    order: tuple[date, int]              # the center's order: its day and its ship-to point
    arrives: date
    surged: tuple[str, ...]              # the center's stores that carry the size
    dry: tuple[str, ...]                 # of those, the ones that sell out
    passed: tuple[tuple[date, int, str], ...] = ()       # each earlier order of the size passed over: its day, its ship-to point, and why
    paid: tuple[tuple[str, int], ...] = ()               # what each surged store sold at the wrong price, in units


_SETTLED: Settled | None = None
_READY = False                           # main() has run, whether or not this world has an item
_CUTS: date | None = None                # the moved stockout week, once the plant's calendar has taken it
_LINES: dict[str, int | None] = {}       # {the id of each order of Kroger's or Sprouts' with the size in that week: the number of its cut's revision row}
_TOOK: dict[str, int] = {}               # {an order of _LINES: the units its cut took}
_DEDUCTION: str | None = None            # the deduction's id, once the retailers' step has numbered it


def settle_on(found: Settled | None) -> None:
    global _SETTLED, _READY, _CUTS, _DEDUCTION
    _SETTLED, _READY, _CUTS, _DEDUCTION = found, True, None, None
    _LINES.clear()
    _TOOK.clear()


def settled() -> Settled | None:
    """The run's disaster; None while it is off, or in a world no size fits."""
    if not active():
        return None
    if not _READY:
        raise RuntimeError("disaster 1 is not settled: seed_all.py runs seed_case_pack after the scans and before any order")
    return _SETTLED


def record() -> dict | None:
    """What the finished run says of the disaster; None while it is switched off. `legs` is for the run's public table: yes or no, and a reason of WHY.
    `kept` says which center was taken and which were passed over, and why: that is the answer key, so it stays on the runner and in the private reading."""
    if not CASE_PACK_ON or not injection.injecting():
        return None
    why, found = held_off(), settled()
    at = legs(found.step) if found else {}
    return {"legs": {"why": why, "disaster 1": bool(found), "Kroger": at.get(KROGER, False), "Sprouts": at.get(SPROUTS, False), "cuts": bool(_LINES),
                     "Amazon": bool(found) and sold_on_amazon(found.sku),
                     "a center passed over by the script's rule": bool(found) and any(w == BY_THE_SURGE for *_, w in found.passed)},
            "kept": {"center": [str(found.order[0]), found.order[1]], "passed": [[str(day), to, w] for day, to, w in found.passed]} if found else {}}


def surge(account: str) -> tuple[tuple[date, int], str] | None:
    """What seed_orders.plan_account is to order four times of: ((the PO's day, its ship-to), the size). None at every other account."""
    found = settled() if account == WALMART else None
    return (found.order, found.sku) if found else None


def _stands(o, sku: str) -> bool:
    """Does this order still carry the size after every revision?"""
    return not o.cancel and any(ln.sku == sku and not ln.cancelled for ln in o.lines)


def choose(sku: str, step: int, life: Callable, stores: Sequence[tuple[str, str, str]], centers: int, rows: Mapping) -> tuple[Settled, dict]:
    """(what the run settles on, the scan rows that change). `life(rows, surge)`: Walmart's POs, seed_po_revisions.Orders in date order, once the stores
    sell `rows` and `surge` is ordered four times over.

    The center is the first with an order of the size placed on or after the day the wrong pack went live that stands: a cancelled one ships nothing.
    Its stores are empty until that order arrives, and what they do not sell is in the sales the order is planned on, so the plan is made again
    until the arrival it gives is the one it was made with."""
    shelf, wrong = (cents(v) for v in (shelf_price("Walmart", sku, SCRIPTED.keyed.year - WINDOW_START.year), wrong_shelf(sku)))
    centre, passed = runs(stores, centers), []
    for o in life(rows, None):
        if o.day < SCRIPTED.ordered_from:
            continue
        if not _stands(o, sku):
            passed += [(o.day, o.ship_to, CANCELLED)] if any(ln.sku == sku for ln in o.lines) else []
            continue
        at, arrives = (o.day, o.ship_to), o.arrives
        for _ in range(TRIES):
            if arrives <= SURGE_WEEK + timedelta(days=1):
                raise ComesBack("early")
            mine = [s for s in centre[o.ship_to] if (s, SURGE_WEEK) in rows]
            dry = dry_stores(s for s in mine if all((s, w) in rows for w in _weeks_to(arrives)))
            changed, paid = scans(rows, mine, dry, arrives, shelf, wrong)
            again = next(x for x in life({**rows, **changed}, (at, sku)) if (x.day, x.ship_to) == at)
            if not _stands(again, sku):
                passed.append((*at, BY_THE_SURGE))
                break
            if again.arrives == arrives:
                return Settled(sku, step, at, arrives, tuple(mine), tuple(dry), tuple(passed), tuple(sorted(paid.items()))), changed
            arrives = again.arrives
        else:
            raise ComesBack("arrival")
    raise ComesBack("no_center")


def _weeks_to(arrives: date) -> list[date]:
    weeks, w = [], SURGE_WEEK
    while w < plant.week_ending(arrives):
        w += timedelta(days=plant.WEEK_DAYS)
        weeks.append(w)
    return weeks


# ---------------------------------------------------------------- the center's order at the wrong cost
def surge_order(plan: Sequence[tuple[str, object]], orders: Sequence[tuple]) -> tuple[str, str] | None:
    """(the center's order id, the size) in the retailers' plan; None while the disaster is off. The order must be the one the stores' weeks were settled on."""
    found = settled()
    if not found:
        return None
    for (account, o), row in zip(plan, orders, strict=True):
        if account == WALMART and (o.day, o.ship_to) == found.order and _stands(o, found.sku) and o.arrives == found.arrives:
            return row[0], found.sku
    raise RuntimeError("the retailers' plan does not hold the center's order as the stores' weeks were settled on it")


def po_prices(prices: Sequence[float], lines: Sequence[tuple], at: tuple[str, str] | None) -> list[float]:
    """seed_assessment.po_prices' list with the wrong cost on the center's line. What was invoiced stays the list."""
    return [wrong_cost(at[1]) if at and (order_id, sku) == at else price for price, (order_id, sku, *_) in zip(prices, lines, strict=True)]


# ---------------------------------------------------------------- the plant's week
def cut_to(order_id: str, planned: int) -> int:
    """What Cinderhaven's cut leaves of a line of `planned` units: an ordinary cut in whole cases, its depth drawn by A5.04's rule on the disaster's stream,
    keyed by the order. The plant's calendar and `cut` both ask, and get one answer. A line of one case has no case to give up and is not cut."""
    import realism_bundle
    from seed_po_revisions import CINDERHAVEN, cut_share           # deferred: it reads seed_orders, which reads this module
    b = realism_bundle.load()
    if planned <= PACK:
        return planned
    low, _median, high = b.constant("group10_floors", "CUT_DEPTH")
    cases = max(1, round(planned * cut_share(stream("cut", order_id), CINDERHAVEN, b) / PACK))
    cases += cases * PACK < low * planned
    while cases > 1 and cases * PACK > high * planned:
        cases -= 1
    return planned - cases * PACK


def move_the_week(verdicts: dict, sales: dict, who: Mapping[str, str], again: Callable) -> tuple[dict, dict, dict, frozenset]:
    """(the calendar's verdicts, the orders as they stand, the same as the walk reads them, the lines served first), with the size's own nearest
    stockout week of the year moved to mid-August. `who`: {a retailer order's id: its account}; `again(sku, sales, drawn)`: the size's verdicts,
    seed_plant_calendar.resolve's.

    Walmart's lines of that week ship. Kroger's and Sprouts' are cut by `cut`, so they stand at what it leaves, and that ships none: an ordinary plant
    short. The size has as many stockout weeks as it had. If it has none that year, or the plant's own rule refuses the moved one on the orders as they are,
    the ordinary calendar stands and there are no cuts: that is ruled (accepted, 5), and it is said. If the plant takes the week and then cannot short what is
    left once Walmart is served first, the script cannot be carried out, and it comes back (ruling 20261225-0100)."""
    global _CUTS
    found, _CUTS = settled(), None
    if not found:
        return verdicts, sales, sales, frozenset()
    sku, week = found.sku, SCRIPTED.plant_week
    kept = {w for w, why in verdicts.get(sku, {}).items() if why is None}
    near = [w for w in kept if w.year == week.year]
    if near:
        moved = min(near, key=lambda w: (abs((w - week).days), w))
        def in_it(x): return x["channel"] == "retailer" and plant.week_ending(x["sold_on"]) == week  # noqa: E704
        def drawn(s, w): return w == week or (w != moved and plant.drawn(s, w))  # noqa: E704
        def takes(out): return {w for w, why in out.items() if why is None} == kept - {moved} | {week}  # noqa: E704
        if takes(again(sku, sales[sku], drawn)):
            first = frozenset((x["order_id"], sku) for x in sales[sku] if in_it(x) and who[x["order_id"]] == WALMART)
            standing = [dict(x, units=cut_to(x["order_id"], x["units"])) if in_it(x) and who[x["order_id"]] in (KROGER, SPROUTS) else x for x in sales[sku]]
            walked = [dict(x, channel=SERVED) if (x["order_id"], sku) in first else x for x in standing]
            out = again(sku, walked, drawn)
            if not takes(out):
                raise ComesBack("short")
            _CUTS = week
            print("  disaster 1: the plant's week moved to mid-August, and Walmart is served first")
            return {**verdicts, sku: out}, {**sales, sku: standing}, {**sales, sku: walked}, first
    print("  disaster 1: no plant week to move, or the plant's own rule refuses it: no lines are cut")
    return verdicts, sales, sales, frozenset()


def took() -> dict[tuple[str, str], int]:
    """{(order, size): the units the disaster's cut took} for every line it left unshipped, 0 where the line had no case to give up. The script's own, for truth:
    raw calls these cuts what it calls any other."""
    found = settled()
    return {(order_id, found.sku): _TOOK.get(order_id, 0) for order_id in _LINES} if found else {}


def cut(plan: Sequence[tuple[str, object]]) -> int:
    """Cinderhaven cuts Kroger's and Sprouts' lines of the size in the moved week, on the orders as they stand, by `cut_to`. One revision row a line, the last
    on it. What is left stays on the PO, and the retailers' step ships none of it, as in any week the size is out. Returns how many are cut."""
    import seed_over_ship
    from seed_po_revisions import CINDERHAVEN, Row         # deferred: it reads seed_orders, which reads this module
    found, n = settled(), 0
    if not found or not _CUTS:
        return n
    for i, (account, o) in enumerate(plan, 1):
        order_id = seed_over_ship.order_id("retailer", i)
        ln = next((x for x in o.lines if x.sku == found.sku), None)
        if account not in (KROGER, SPROUTS) or o.cancel or not ln or ln.cancelled or plant.week_ending(o.day) != _CUTS:
            continue
        _LINES[order_id], left = None, cut_to(order_id, ln.planned)
        if left == ln.planned:
            continue
        before = [j for j, x in enumerate(o.rows) if x.line is ln]
        day = max([o.day] + [o.rows[j].day for j in before])
        row = Row(day, CINDERHAVEN, "cut", CUT_REASON, ln, before=ln.planned, after=left)
        o.rows.insert(max([j + 1 for j in before] + [sum(x.day <= day for x in o.rows)]), row)
        ln.planned = ln.current = left
        ln.revisions += 1
        in_force = o.asked
        for number, x in enumerate(o.rows, 1):
            x.number, x.days_before = number, (in_force - x.day).days
            if x.line is None and x.kind == "date_change":
                in_force = x.ship_after
        _LINES[order_id], _TOOK[order_id] = row.number, row.before - left
        n += 1
    return n


# ---------------------------------------------------------------- the deduction, inside its year's pool
def shortfall(sku: str, invoiced: float, received: int) -> float:
    """What Walmart takes back: the invoice's price less the wrong cost, on the units it RECEIVED on that one order."""
    return (cents(invoiced) - cents(wrong_cost(sku))) * received / CENTS


def net(pools: Sequence[list[tuple]], amount: float, s: Script = SCRIPTED) -> tuple[list[list[tuple]], list[tuple]]:
    """(The pool's drawn rows less `amount`, what was taken). It comes out of Walmart's rows of the deduction's year, so the year deducts what it did and
    no month is emptied (ruling 20261225-0100, section 3). `pools`: rows of seed_retailer's `deduction`, the lists no event stands behind (buckets 1 and
    3). They go whole, in a drawn order, and the last is cut to the cent. What was taken: [(its list's place in `pools`, the row as it was, the cents
    taken, the row that holds the rest or None)]. A year too small stops the build: the deduction is never capped (slice 11, section 6)."""
    year = [(i, k) for i, rows in enumerate(pools) for k, d in enumerate(rows)
            if d[ACCOUNT] == WALMART and date.fromisoformat(d[DAY]).year == s.deducted.year]
    left = cents(amount)
    if left > sum(cents(pools[i][k][AMOUNT]) for i, k in year):
        raise ComesBack("pool")
    # the order is drawn on what each row says, so the lists' own order moves nothing
    year.sort(key=lambda at: tuple(map(str, pools[at[0]][at[1]][1:])))
    stream("net").shuffle(year)
    out, taken = [list(rows) for rows in pools], []
    for i, k in year:
        had = cents(pools[i][k][AMOUNT])
        took = min(had, left)
        left -= took
        row = list(pools[i][k])
        row[AMOUNT] = (had - took) / CENTS
        out[i][k] = tuple(row) if had > took else None
        taken.append((i, pools[i][k], took, out[i][k]))
        if not left:
            break
    return [[d for d in rows if d] for rows in out], taken


DISPLACED_COLUMNS = ("pool", "order_id", "deduction_type", "deduction_date", "amount", "deduction_id")
POOLS = ("structural", "own")            # the lists seed_retailer hands net, in its order


def displaced(taken: Iterable[tuple], number: Mapping[int, str]) -> list[tuple]:
    """truth.displaced_deductions' rows of net's `taken`. `number`: {id(a row as it is written): its deduction id}."""
    return [(POOLS[i], row[ORDER], row[TYPE], row[DAY], took / CENTS, number[id(rest)] if rest else None) for i, row, took, rest in taken]


def at_the_wrong_price(found: Settled) -> list[tuple]:
    """truth.surge_sales' rows: (store, size, scan week, units)."""
    return [(store, found.sku, SURGE_WEEK, units) for store, units in found.paid]


def took_as(deduction_id: str) -> None:
    """Keep the deduction's id for the disputes and the ledger. In memory only: no log may name it."""
    global _DEDUCTION
    _DEDUCTION = deduction_id


def filed_on_its_day(d: dict) -> dict:
    """seed_disputes' deduction, with this one ready on the script's day whatever its draw said. The rest of its dispute is drawn like any other's."""
    return dict(d, ready=SCRIPTED.filed) if _DEDUCTION and d["id"] == _DEDUCTION else d


# ---------------------------------------------------------------- Sprouts' match
def match_event(events: Sequence[tuple]) -> list[tuple]:
    """seed_promo_calendar's events with Sprouts' price match among them, where Sprouts lists the size: a TPR of A7.18's length, drawn on the
    disaster's own stream, at the depth that makes $5.49. The brand pays a billback and the chain carries the rest of the cut (start-ruling 2; owner,
    2026-12-23): it is never an off-invoice allowance, which A3.24's split would draw for some. An ordinary event the match overlaps gives way (gives_way)."""
    import seed_promo_calendar as calendar
    import seed_promo_response
    if not active():
        return list(events)
    step, sku = item()
    if not sku or not legs(step)[SPROUTS]:
        return list(events)
    if seed_promo_response.RESPONSE_ON:
        raise ComesBack("lift")
    s, rng = SCRIPTED, stream("match")
    last = s.match_from + timedelta(weeks=rng.randint(*calendar.WEEKS["TPR"])) - timedelta(days=1)
    depth = round(1 - s.match / shelf_price("Sprouts", sku, s.match_from.year - WINDOW_START.year), DEPTH_PLACES)
    gone = gives_way(events, sku, last)
    return [*(e for e in events if e not in gone), (sku, SPROUTS, s.match_from, last, depth, "TPR", MATCH_FUNDED)]


def gives_way(events: Sequence[tuple], sku: str, last: date, s: Script = SCRIPTED) -> list[tuple]:
    """The ordinary Sprouts events of the size that a match running to `last` overlaps. A size has one price at a time."""
    return [e for e in events if e[0] == sku and e[1] == SPROUTS and e[2] <= last and e[3] >= s.match_from]


# ---------------------------------------------------------------- what the moved orders may not cross
@cache
def printed_periods() -> frozenset[tuple[date, date]]:
    """(first day, last day) of every period the canon's figures are read over, from its own SQL."""
    pairs = re.findall(r"DATE '([0-9-]{10})'(?:,| AND) DATE '([0-9-]{10})'", CANON.read_text(encoding="utf-8"))
    return frozenset((date.fromisoformat(a), date.fromisoformat(b)) for a, b in pairs)


def held(was: date, day: date) -> date:
    """`day`, where an order of `was` lands. No printed month, quarter or year of the own site or of Amazon may move (slice 11, section 5)."""
    if any((a <= was <= b) != (a <= day <= b) for a, b in printed_periods()):
        raise ComesBack("printed")
    return day


# ---------------------------------------------------------------- the own site
def lost_orders(orders: Sequence[dict], sku: str, s: Script = SCRIPTED) -> list[dict]:
    """The orders the site loses: 30% of those that hold the size, subscriptions counted, taken from the one-time ones, since a subscription ships on its
    day. A buyer's first order stays where a later one of theirs would come before it."""
    def holds(o): return any(x == sku for x, *_ in o["lines"])  # noqa: E704
    hit = [o for o in orders if s.site_from <= o["at"].date() <= s.site_to and holds(o)]
    seen = defaultdict(list)
    for o in orders:
        seen[o["email"]].append(o["at"])
    free = [o for o in hit if not o["subscription"] and not (o["first"] and len(seen[o["email"]]) > 1)]
    n = round(s.site_share * len(hit))
    if n > len(free):
        raise ComesBack("orders")
    return stream("site").sample(sorted(free, key=lambda o: o["at"]), n)


def move_orders(orders: list[dict], sku: str, s: Script = SCRIPTED, amazon: int = 0) -> list[dict]:
    """The site's plan with the lost orders placed later in the year, each whole, on days after the window in proportion to each day's own orders, and
    numbered again in time order. None is added or lost. Call it before anything is drawn on the plan: cards, parcels, refunds and disputes follow
    the day an order was placed. `amazon`: the jars Amazon loses, which share the script's most with the site's."""
    lost, rng = lost_orders(orders, sku, s), stream("landing")
    if sum(q for o in lost for x, q, *_ in o["lines"] if x == sku) + amazon > s.most_jars:
        raise ComesBack("jars")
    by = defaultdict(int)
    for o in orders:
        by[o["at"].date()] += s.site_to < o["at"].date() <= year_end(s.site_to)
    days = sorted(d for d, n in by.items() if n)
    catalogue = {p["sku"]: p for p in ALL_SKUS + LAUNCH_SKUS}
    for o in lost:
        open_ = [d for d in days if all(on_sale(catalogue[x], d) for x, *_ in o["lines"])]
        if not open_:
            raise ComesBack("landing")
        day = held(o["at"].date(), rng.choices(open_, [by[d] for d in open_])[0])
        o["at"] = o["at"].replace(year=day.year, month=day.month, day=day.day)
    return numbered(orders)


def numbered(orders: Sequence[dict]) -> list[dict]:
    """The orders in time order, numbered again from their first number with no gap, so that no number says one moved or is missing."""
    first = min((o["number"] for o in orders), default=0)
    out = sorted(orders, key=lambda o: o["at"])
    for number, o in enumerate(out, first):
        o["order_id"], o["number"] = f"SO-{number:07d}", number
    return out


def movable(cancels: Sequence[tuple], subscriptions: Sequence[tuple], orders: Sequence[dict], sku: str, s: Script = SCRIPTED) -> list[tuple[int, str, date, date]]:
    """[(days away, subscription, first day, last day)] of the size's subscriptions cancelled that year whose cancellation can fall in the week without
    crossing one of their own box days: after the last box they got, and up to the day the next was due. Nearest first."""
    started = {i: date.fromisoformat(day) for i, _who, size, _every, day, _status in subscriptions if size == sku}
    last: dict[str, date] = {}
    for o in orders:
        if o["subscription"] in started:
            last[o["subscription"]] = max(o["at"].date(), last.get(o["subscription"], date.min))
    out = []
    for _i, sub, on, _why in cancels:
        day = date.fromisoformat(on)
        if sub not in started or day.year != s.cancel_from.year:
            continue
        box = started[sub].day
        due = day.replace(day=box) if day.day <= box else (day.replace(day=1) + A_MONTH_ON).replace(day=box)
        before = (due.replace(day=1) - timedelta(days=1)).replace(day=box)
        low = max(s.cancel_from, max(before, last.get(sub, before)) + timedelta(days=1))
        high = min(s.cancel_to, due)
        if low <= high:
            out.append((max(0, (low - day).days, (day - high).days), sub, low, high))
    return sorted(out)


def early(cancels: Sequence[tuple], subscriptions: Sequence[tuple], orders: Sequence[dict], sku: str, s: Script = SCRIPTED) -> list[str]:
    """The size's subscriptions begun before the week and cancelled after it that year, that `movable` cannot move: the nearest in date first, ties by
    subscription (owner, 2026-12-24; ruling 20261225-0230, condition 1)."""
    started = {i: date.fromisoformat(day) for i, _who, size, _every, day, _status in subscriptions if size == sku}
    can = {sub for _away, sub, *_ in movable(cancels, subscriptions, orders, sku, s)}
    return [sub for _on, sub in sorted((date.fromisoformat(on), sub) for _i, sub, on, _why in cancels if sub in started and sub not in can
                                       and started[sub] < s.cancel_from and s.cancel_to < date.fromisoformat(on) <= s.leave_early_to)]


def leave(cancels: Sequence[tuple], subscriptions: Sequence[tuple], orders: Sequence[dict], sku: str, s: Script = SCRIPTED) -> tuple[list[dict], list[tuple], list[dict]]:
    """(the orders, raw.shopify_subscription_cancellations, the boxes never sent) with twelve of the year's own cancellations in the week.

    First the ones that can move and cross no box of their own, the nearest in date first (ruled, 6). Then `early`'s, to make twelve: every box after the
    day one leaves goes, one inside the week too, and nothing is made up in its place. Which day each leaves is drawn, never one of its own box days,
    since a cancellation falls after the last box. A customer left, so the reason is that one."""
    from seed_own_site import REASONS
    can = movable(cancels, subscriptions, orders, sku, s)[:s.cancels]
    cut = early(cancels, subscriptions, orders, sku, s)[:s.cancels - len(can)]
    if len(can) + len(cut) < s.cancels:
        raise ComesBack("cancels")
    rng, moved, boxes = stream("cancels"), {}, defaultdict(set)
    for _away, sub, low, high in can:
        moved[sub] = low + timedelta(days=rng.randint(0, (high - low).days))
    for o in orders:
        boxes[o["subscription"]].add(o["at"].date())
    week = [s.cancel_from + timedelta(days=i) for i in range((s.cancel_to - s.cancel_from).days + 1)]
    for sub in cut:
        moved[sub] = rng.choice([day for day in week if day not in boxes[sub]])
    gone = [o for o in orders if o["subscription"] in cut and o["at"].date() > moved[o["subscription"]]]
    lost = {o["order_id"] for o in gone}
    gone, kept = [dict(o) for o in gone], [o for o in orders if o["order_id"] not in lost]
    rows = sorted((moved.get(sub, date.fromisoformat(on)), sub, REASONS[1] if sub in moved else why) for _i, sub, on, why in cancels)
    return numbered(kept), [(f"SCN-{i:06d}", sub, str(day), why) for i, (day, sub, why) in enumerate(rows, 1)], gone


def boxes_agree(before: Sequence[dict], after: Sequence[dict], cancels: Sequence[tuple], gone: Sequence[dict]) -> bool:
    """The build's own count: the plan is short of exactly the boxes never sent, each once and each after its subscriber left, and nobody who left has a
    box after that day."""
    left = {sub: date.fromisoformat(day) for _i, sub, day, _why in cancels}
    key = lambda o: (o["at"], o["email"], o["subscription"], o["subtotal"])  # noqa: E731
    return (sorted(map(key, before), key=str) == sorted(map(key, [*after, *gone]), key=str)
            and all(o["subscription"] in left and o["at"].date() > left[o["subscription"]] for o in gone)
            and not any(o["subscription"] in left and o["at"].date() > left[o["subscription"]] for o in after))


def own_site(site: dict) -> dict:
    """seed_own_site.plan's site with the disaster in it: the orders that land later, and the twelve who leave with the
    boxes they never got. The public log has its own count of those as pass or fail, never the count."""
    if not active():
        return site
    _step, sku = item()
    if not sku:
        return site
    import realism_bundle
    moved = move_orders(site["orders"], sku, amazon=sum(jars for _, jars in lost_on_amazon(realism_bundle.load(), sku)))
    orders, cancels, gone = leave(site["cancellations"], site["subscriptions"], moved, sku)
    if not boxes_agree(moved, orders, cancels, gone):
        raise RuntimeError("disaster 1's own count of the boxes never sent: fail")
    print("  disaster 1's own count of the boxes never sent: pass")
    return {**site, "orders": orders, "cancellations": cancels}


def site_moved(b, cur) -> list[tuple[str, date | None, date | None, int]]:
    """(size, the day planned, the day placed on, jars) where the site's jars of a size on a day are not the plan's: orders that landed later, and boxes
    never sent. One of the two days is None. The plan is made again, as lost_on_amazon does. seed_plant_calendar checks that they change no stockout week."""
    import seed_dtc
    import seed_own_site
    cur.execute(seed_dtc.DOORS_SQL)
    site = seed_own_site.plan(b, cur.fetchall())
    count = lambda orders: Counter(k for o in orders for x, q, *_ in o["lines"] for k in [(x, o["at"].date())] * q)  # noqa: E731
    planned = count(site["orders"])                # counted first: own_site moves the orders where they stand
    with contextlib.redirect_stdout(io.StringIO()):
        placed = count(own_site(site)["orders"])
    return [*((sku, day, None, n) for (sku, day), n in sorted((planned - placed).items())),
            *((sku, None, day, n) for (sku, day), n in sorted((placed - planned).items()))]


# ---------------------------------------------------------------- Amazon
def on_amazon() -> str | None:
    """The size whose Buy Box the resellers take in this world, or None: the switch is off, or no size fits."""
    return item()[1] if active() else None


def sold_on_amazon(sku: str) -> bool:
    """A size the brand does not sell there has no Amazon leg, and the run's table of legs says so."""
    import realism_bundle
    import seed_marketplace
    return (sku, 1) in seed_marketplace.pack_types(realism_bundle.load())


def resellers(found: Sequence, sku: str | None, sizes: Mapping, s: Script = SCRIPTED) -> tuple[list, list]:
    """(the ordinary listings that stay, the script's). `found`: seed_listings.draw's; `sizes`: every size the brand sells there. A size it does not sell
    there has no leg. An ordinary listing of the size under the brand's price that is up on any day of the script's gives way to them, whole, as an
    ordinary Sprouts event does to the match. One at or over the brand's price takes nothing, and stays.

    Each is an ordinary row in form. Raw leaves how many jars it lists empty, as on every other listing: a count on these two alone would mark them."""
    if sku not in sizes:
        return list(found), []
    from seed_listings import Listing
    price, brand = cents(s.match), sizes[sku].amazon
    if price >= brand:
        raise ComesBack("shelf")
    ours = Listing(s.site_from, sku, price, s.site_to + timedelta(days=1))
    clash = lambda x: x.sku == sku and x.cents < brand and x.first <= s.site_to and (x.gone is None or x.gone > s.site_from)  # noqa: E731
    return [x for x in found if not clash(x)], [ours] * s.resellers


def land_later(drawn: Sequence[tuple], days: Sequence[date], sku: str, open_: Sequence[date], peak: Callable[[date], bool], s: Script = SCRIPTED) -> list[date]:
    """The day each of Amazon's orders is placed on. The size sells none while its Buy Box is lost: those orders land after it, in proportion to each day's
    own orders. `drawn`: [(_, (size, jars), _)]; `days`: where each is without the disaster; `open_`: the size's days outside a week lost whole.
    `peak`: Amazon charges more to ship on its peak dates, so an order stays on its own side of them, as ordinary moves do, and the year's fees hold."""
    own, rng, out = Counter(days), stream("amazon"), list(days)
    for i, ((_, (size, _n), _), was) in enumerate(zip(drawn, days, strict=True)):
        if size != sku or not s.site_from <= was <= s.site_to:
            continue
        to = [d for d in open_ if s.site_to < d <= year_end(s.site_to) and own[d] and peak(d) == peak(was)]
        if not to:
            raise ComesBack("landing")
        out[i] = held(was, rng.choices(to, [own[d] for d in to])[0])
    return out


def lost_on_amazon(b, sku: str) -> list[tuple[str, int]]:
    """[(order id, its jars)] of the orders Amazon lost, at the ids they have on the days they landed. The plan is made again: no raw row may say which."""
    import seed_marketplace
    w = seed_marketplace.window(b, sku)
    return [(oid, w.drawn[i][1][1]) for oid, i in seed_marketplace.numbered_orders(w) if w.days[i] != w.ordinary[i]]


def landed_cost(b, sku: str, t: int) -> float:
    """What a unit costs, tariff in, in window year t."""
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    return next(p["cogs_per_unit"] for p in ALL_SKUS + LAUNCH_SKUS if p["sku"] == sku) * g9("_cost_index")()[t] * (1 + g9("TARIFF")[t])


def amazon_margin(b, sku: str, jars: int, t: int) -> float:
    """What an Amazon order of a pack of `jars` leaves outside the peak dates, after goods, the referral and Amazon's shipping, storage and inbound fees,
    before advertising. That is where the own site's stops too (site_margin). 0 for a size not sold there."""
    import seed_marketplace
    g9, v = (lambda n: b.constant("group9_ledger", n)), seed_marketplace.pack_types(b).get((sku, jars))
    if not v:
        return 0.0
    return (jars * v["price"] - v["referral"] - v["fee"]) / CENTS - jars * (g9("FBA_STORAGE_UNIT") + g9("FBA_INBOUND_UNIT") + landed_cost(b, sku, t))


# ---------------------------------------------------------------- the ledger's one error
def site_margin(b, t: int) -> float:
    """What a dollar of a one-time own-site order leaves after goods, parcel, handling and the card, before marketing (A8.10, A8.11), in window year t."""
    aov = b.constant("group9_ledger", "AOV")["one_time"]
    return b.constant("group8_dtc", "contribution_per_order")("one_time", b.constant("group9_ledger", "CASE_RATE"), 0.0, t) / aov


def box_margin(b, t: int) -> float:
    """What one subscription order leaves on the same terms, in window year t."""
    return b.constant("group8_dtc", "contribution_per_order")("subscription", b.constant("group9_ledger", "CASE_RATE"), 0.0, t)


def wholesale_margin(b, account: str, sku: str, day: date) -> float:
    """What a unit leaves at an account's list after its rate-card trade and its landed cost that year."""
    from seed_ladder import SHARE_ACCOUNT
    t = day.year - WINDOW_START.year
    kept = 1 - float(b.constant("group9_ledger", "trade_rate_card")(t)[SHARE_ACCOUNT[account]])
    return wholesale_price(account, sku, day) * kept - landed_cost(b, sku, t)


def error(sku: str, deduction: tuple[str, float], dispute: tuple[str, float] | None, moved: Sequence[tuple[str, float]], promo: tuple[str, float] | None,
          cuts: Sequence[tuple[str, dict, float]], silent: Sequence[tuple[str, dict]] = (),
          boxes: Sequence[tuple[str, date, int, float]] = (), amazon: Sequence[tuple[str, float]] = ()) -> injection.Named:
    """The keystroke, with one consequence for each raw row it made or moved, and its cost their sum. None is typed.

    - `deduction`: what Walmart took, less what the `dispute` won back;
    - `moved`: the margin on the size's units in each order the site lost. The orders are in raw, later: the year is held;
    - `amazon`: the same for each order Amazon lost, whose year is held as well;
    - `promo`: Sprouts' match at the rate its ordinary cuts are paid, inside the trade;
    - `cuts`: (table, key, margin) of each cut's revision row, on the units it took, and of the short that shipped none of the rest. A unit never ordered
      again is counted once, on the row that lost it;
    - `silent`: rows that cost Cinderhaven nothing: the surge order, whose loss is the deduction, the stores' weeks, the cancellations,
      and on Amazon the listings, the weeks the Buy Box was lost, the readings and the loss events. Its margin is on the orders;
    - `boxes`: (cancellation, the box's day, its cents, its margin) of each box never sent. No raw row holds it, so its subscriber's cancellation is
      named, and the box's own day and sale are in the reason."""
    row = injection.Consequence
    rows = [row("raw.retailer_deductions", {"deduction_id": deduction[0]}, deduction[1])]
    if dispute:
        rows.append(row("raw.retailer_disputes", {"dispute_id": dispute[0]}, -dispute[1]))
    rows += [row("raw.shopify_orders", {"order_id": i}, v, not_in_raw=YEAR_HELD) for i, v in moved]
    rows += [row("raw.amazon_orders", {"order_id": i}, v, not_in_raw=YEAR_HELD) for i, v in amazon]
    rows += [row("raw.promotions", {"promo_id": promo[0]}, promo[1])] if promo else []
    rows += [row(table, key, v, not_in_raw=NEVER_ORDERED) for table, key, v in cuts]
    rows += [row("raw.shopify_subscription_cancellations", {"cancellation_id": i}, v, not_in_raw=f"{BOX_NEVER_SENT}: {day}, {sold} cents") for i, day, sold, v in boxes]
    rows += [row(table, key) for table, key in silent]
    rows = [replace(r, amount=cents(r.amount) / CENTS) for r in rows]
    cost = sum(cents(r.amount) for r in rows) / CENTS
    return injection.Named(injection.Error(
        STREAM, SCRIPTED.keyed, "cinderhaven_staff", KIND, "retailer_item", f"{WALMART}|{sku}", cost, DEDUCTED_AS, "uom_keying", "cinderhaven",
        magnitude=float(KEYED_PACK // PACK), control=CONTROL, always_found=SCRIPTED.found), tuple(rows))


def settle(_conn, drawn):
    """A Kroger buyer saw it, so its finder is A6.30's `retailer`. A wrong pack put right does not come back."""
    return [(replace(fate, detected_by="retailer", recurs_on=None), n.consequences) for n, fate in drawn]


def lost_on_the_site(cur, b) -> tuple[list[dict], list[dict]]:
    """(the orders the site lost, as this run's plan had them moved; the boxes never sent). The plan is made again, since no raw row may say which."""
    import seed_dtc
    import seed_own_site
    cur.execute(seed_dtc.DOORS_SQL)
    site = seed_own_site.plan(b, cur.fetchall())
    _step, sku = item()
    lost = lost_orders(site["orders"], sku)
    moved = move_orders(site["orders"], sku)         # it moves the same orders it lost, in place
    return lost, leave(site["cancellations"], site["subscriptions"], moved, sku)[2]


def named(conn) -> list[injection.Named]:
    """The last ledger step's reader. Hold the result; never print it."""
    found = settled()
    if not found:
        return []
    import realism_bundle
    import seed_trade_claims as claims
    b, s, sku = realism_bundle.load(), SCRIPTED, found.sku
    t = s.keyed.year - WINDOW_START.year
    with conn.cursor() as cur:
        cur.execute("SELECT order_id FROM raw.retailer_orders o JOIN raw.retailer_order_lines l USING (order_id) WHERE retailer_id = %s AND po_date = %s"
                    " AND sku = %s AND po_unit_price = %s", (WALMART, found.order[0], sku, wrong_cost(sku)))
        (order_id,), = cur.fetchall()
        cur.execute("SELECT deduction_id, amount FROM raw.retailer_deductions WHERE deduction_id = %s AND order_id = %s", (_DEDUCTION, order_id))
        (deduction, took), = cur.fetchall()
        cur.execute("SELECT dispute_id, coalesce(recovered_amount, 0) FROM raw.retailer_disputes WHERE deduction_id = %s", (deduction,))
        dispute = cur.fetchone()
        moved, (lost, unsent) = [], lost_on_the_site(cur, b)
        for o in lost:
            # by its time and its dollars, never by its number: disaster 2 numbers the site's orders again
            cur.execute("SELECT min(order_id) FROM raw.shopify_orders WHERE created_at = %s AND subtotal = %s", (o["at"], o["subtotal"] / CENTS))
            paid = sum(q * price for x, q, price in o["lines"] if x == sku) / CENTS * o["subtotal"] / (o["subtotal"] + o["discount"])
            moved.append((cur.fetchone()[0], paid * site_margin(b, t)))
        cur.execute("SELECT subscription_id, cancellation_id FROM raw.shopify_subscription_cancellations WHERE subscription_id = ANY(%s)",
                    ([o["subscription"] for o in unsent],))
        left = dict(cur.fetchall())
        boxes = [(left[o["subscription"]], o["at"].date(), o["subtotal"], box_margin(b, t)) for o in unsent]
        promo = None
        if legs(found.step)[SPROUTS]:
            cur.execute("SELECT promo_id, end_week, funding_mechanism FROM raw.promotions WHERE retailer_id = %s AND sku = %s AND start_week = %s",
                        (SPROUTS, sku, s.match_from))
            (promo_id, last, funding), = cur.fetchall()
            cur.execute("SELECT coalesce(sum(units_sold), 0) FROM raw.scan_data JOIN raw.stores USING (store_id) WHERE retailer_id = %s AND sku = %s"
                        " AND week_ending BETWEEN %s AND %s", (SPROUTS, sku, s.match_from, last))
            value = float(cur.fetchone()[0]) * wholesale_price(SPROUTS, sku, s.match_from)
            promo = promo_id, sum(claims.event_cost(claims.Event(promo_id, SPROUTS, sku, s.match_from, last, funding, value), b).values())
        cuts = []
        for i, number in sorted(_LINES.items()):
            cur.execute("SELECT o.retailer_id, o.po_date, s.shipment_id, l.units_ordered - l.units_shipped FROM raw.retailer_orders o"
                        " JOIN raw.retailer_shipments s USING (order_id) JOIN raw.retailer_shipment_lines l USING (shipment_id)"
                        " WHERE order_id = %s AND l.sku = %s", (i, sku))
            (account, day, shipment, short), = cur.fetchall()
            unit = wholesale_margin(b, account, sku, day)
            if number:
                cur.execute("SELECT units_before - units_after FROM raw.po_revisions WHERE order_id = %s AND sku = %s AND revision_number = %s AND revision_type = 'cut'"
                            " AND reason_code = %s", (i, sku, number, CUT_REASON))
                (gone,), = cur.fetchall()
                cuts.append(("raw.po_revisions", {"order_id": i, "sku": sku, "revision_number": number}, gone * unit))
            cuts.append(("raw.retailer_shipment_lines", {"shipment_id": shipment, "sku": sku}, short * unit))
        silent = [("raw.retailer_order_lines", {"order_id": order_id, "sku": sku})]
        cur.execute("SELECT store_id, week_ending FROM raw.scan_data WHERE sku = %s AND units_sold = 0 AND store_id = ANY(%s) AND week_ending = ANY(%s)"
                    " ORDER BY 1, 2", (sku, list(found.dry), [w for w in _weeks_to(found.arrives) if not days_back(w, found.arrives)]))
        silent += [("raw.scan_data", {"sku": sku, "store_id": store, "week_ending": week}) for store, week in cur.fetchall()]
        silent += [("raw.scan_data", {"sku": sku, "store_id": store, "week_ending": SURGE_WEEK}) for store in found.surged]
        cur.execute("SELECT cancellation_id FROM raw.shopify_subscription_cancellations JOIN raw.shopify_subscriptions USING (subscription_id)"
                    " WHERE sku = %s AND cancelled_date BETWEEN %s AND %s ORDER BY 1", (sku, s.cancel_from, s.cancel_to))
        silent += [("raw.shopify_subscription_cancellations", {"cancellation_id": i}) for i, in cur.fetchall()]
        silent += on_amazon_rows(cur, sku)
    amazon = [(i, amazon_margin(b, sku, jars, t)) for i, jars in lost_on_amazon(b, sku)]
    return [error(sku, (deduction, float(took)), (dispute[0], float(dispute[1])) if dispute else None, moved, promo, cuts, silent, boxes, amazon)]


def on_amazon_rows(cur, sku: str, s: Script = SCRIPTED) -> list[tuple[str, dict]]:
    """(table, key) of the two listings and of what follows from them in raw: their readings, their loss events and the weeks the Buy Box was lost."""
    cur.execute("SELECT listing_id FROM raw.amazon_3p_listings WHERE sku = %s AND listed_date = %s AND listed_price = %s ORDER BY 1", (sku, s.site_from, s.match))
    ids = [i for i, in cur.fetchall()]
    out = [("raw.amazon_3p_listings", {"listing_id": i}) for i in ids]
    if not ids:
        return out
    cur.execute("SELECT reading_id FROM raw.map_price_monitor WHERE listing_id = ANY(%s) ORDER BY 1", (ids,))
    out += [("raw.map_price_monitor", {"reading_id": i}) for i, in cur.fetchall()]
    cur.execute("SELECT event_id FROM raw.marketplace_events WHERE event_type = 'buy_box_loss' AND split_part(notes, 'listing ', 2) = ANY(%s) ORDER BY 1", (ids,))
    out += [("raw.marketplace_events", {"event_id": i}) for i, in cur.fetchall()]
    cur.execute("SELECT week_ending FROM raw.amazon_buy_box WHERE sku = %s AND week_ending BETWEEN %s AND %s ORDER BY 1",
                (sku, plant.week_ending(s.site_from), plant.week_ending(s.site_to)))
    return out + [("raw.amazon_buy_box", {"sku": sku, "week_ending": week}) for week, in cur.fetchall()]


# ---------------------------------------------------------------- the step
def main():
    """The stores' weeks, once the scans are in and before any order is planned: it settles which center, and when its order arrives."""
    if not active():
        settle_on(None)
        print("Disaster 1, the case-pack keystroke, is off: nothing is written.")
        return
    import contextlib
    import io

    import psycopg2
    from psycopg2.extras import execute_values

    import realism_bundle
    import seed_orders
    import seed_retailer
    import truth_writer
    from seed_config import DATABASE_URL
    b, (step, sku) = realism_bundle.load(), item()
    if not sku:
        settle_on(None)
        print("Disaster 1: no size fits in this world, so it does not happen here")
        return
    if not under_the_shelf(sku, step):
        raise ComesBack("shelf")
    year = SCRIPTED.keyed.year
    conn = psycopg2.connect(DATABASE_URL)
    with conn, conn.cursor() as cur:
        cur.execute("""SELECT s.region, s.state, s.store_id FROM raw.stores s WHERE s.retailer_id = %s AND EXISTS (SELECT 1 FROM raw.distribution_log d
            WHERE d.store_id = s.store_id AND d.authorized_date <= %s AND (d.deauthorized_date IS NULL OR d.deauthorized_date > %s))""",
                    (WALMART, SCRIPTED.keyed, SCRIPTED.keyed))
        stores = cur.fetchall()                      # a store that opens later is no center's yet
        cur.execute("SELECT store_id, week_ending, units_sold, dollars_sold FROM raw.scan_data JOIN raw.stores USING (store_id) WHERE retailer_id = %s"
                    " AND sku = %s AND week_ending BETWEEN %s AND %s", (WALMART, sku, date(year, 1, 1), year_end(SCRIPTED.keyed)))
        rows = {(store, week): (units, cents(float(dollars))) for store, week, units, dollars in cur.fetchall()}
        sales, drift = seed_orders.load_sales(cur)[WALMART], seed_retailer.stale_cells()

        def life(now, ordered):
            weeks = dict(sales.units[sku])
            for w in {w for _, w in now}:
                weeks[w] = 0
            for (_, w), (units, _) in now.items():
                weeks[w] += units
            with contextlib.redirect_stdout(io.StringIO()):      # the retailers' step prints the plan it writes
                return seed_retailer.standing_pos(cur, drift, [WALMART], surge=lambda _a: ordered,
                                                  sales={WALMART: replace(sales, units={**sales.units, sku: weeks})})
        found, changed = choose(sku, step, lambda now, ordered: [o for _, o in life(now, ordered)], stores,
                                seed_orders.ship_tos("Walmart", year - WINDOW_START.year, b), rows)
        execute_values(cur, """UPDATE raw.scan_data AS s SET units_sold = v.units, dollars_sold = v.cents::numeric / 100
            FROM (VALUES %s) AS v (sku, store, week, units, cents) WHERE s.sku = v.sku AND s.store_id = v.store AND s.week_ending = v.week::date""",
                       [(sku, store, str(week), units, c) for (store, week), (units, c) in sorted(changed.items())])
        truth_writer.populate_truth(conn, "outage_episodes", ("store_id", "sku", "start_date", "end_date", "cause", "scripted"),
                                    [(store, sku, SURGE_WEEK + timedelta(days=1), found.arrives - timedelta(days=1), STREAM, True) for store in found.dry])
        truth_writer.populate_truth(conn, "surge_sales", ("store_id", "sku", "week_ending", "units"), at_the_wrong_price(found))
    conn.close()
    settle_on(found)
    print("  disaster 1: the stores' weeks are written")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
