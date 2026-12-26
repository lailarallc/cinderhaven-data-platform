"""Over-shipped loads (A5.13; plan U11, slice 5): which wholesale lines ship more than was ordered, by how much, and when the
extra comes back. ON in U11's branches (`ON`). Off, nothing here is drawn, read or written, and every table is as it was.

A line ships over in one of two ways. A5.13's "other 10%" has no size in any row and is not drawn.
- One case too many. Any line may; the partner keeps the case and Cinderhaven bears its cost.
- Cases keyed as eaches: the line times the size's own case pack (A6.19, A2.05). Spread by the line error rate of each
  account's entry channel (A6.02 keyed, A6.32 EDI), A5.13's count unchanged. The partner's dock finds it and the goods come back
  at Cinderhaven's freight (owner, 2026-12-23), A5.40 by weight, on top of outbound.
The invoice is the smaller of what shipped and the PO's current quantity (`invoiced`): nobody is billed for the extra.

Stock. A load takes no more than the shelf holds at the end of the week it leaves in. What leaves is gone until it is back:
until it is found (`found_on`), the wait for a pickup, transit back; then it is received as a production run is, for the
week after. A wholesale order the shelf cannot fill meanwhile ships short, a fill failure (owner, 2026-12-23), the week's last
orders first. An online order ships before any wholesale one and is never cut: where even it finds nothing it waits, and leaves
from the first stock received after (owner queue 20261223-1345, for owner review). Nothing is held back for other orders: that
was refused. The plant's plan counts the goods as its own throughout:
on the books until they are found, due back after. `seed_costing.simulate` walks all of it, on a `Walk`.

`main` writes the goods that came back, raw.wholesale_returns: an ordinary warehouse log, which names no reason. The slips' rows
in the injection ledger are named here (`named`) and written by the last ledger step, seed_error_ledger.py, which has a switch
of its own: no row until both are on (owner queue 20261223-1700).

Two numbers are read from the vendored bundle and nowhere else (`wait_days`, `return_rate`). Until the bundle holds them the
run is refused. Never type either here, nor a default.

What was drawn is truth's: never print, log or save a count or a share of it. `expected` prints the registry's expectation.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

import psycopg2
from psycopg2.extras import execute_values

import realism_bundle
import seed_error_injection
import seed_plant_stockouts as plant
from seed_config import A610_LAG_DAYS, ALL_PRODUCTS, DATABASE_URL, WINDOW_END, WINDOW_START, keyed_rng
from seed_deductions import order_names, read_names
from seed_ladder import CENTS, PERCENT, cents

#: The switch. On in U11's branches for the joint table (owner, 2026-12-26; ruling 20261226-2340). NOT ON MAIN, and nothing recorded or printed there,
#: until the owner signs U11's close table.
ON = True

OVER_SHIP_SEED = 1104               # each line's own stream: this seed, what its order is and its size (principle 11)
A513_LINES = (0.3, 0.5)             # A5.13: % of lines shipped over, y1 and y3; y2 is the midpoint
A513_MIX = {"one_case": 60, "own_pack": 30, "other": 10}    # A5.13, %; "other" is never drawn
ONE_CASE, OWN_PACK = "one_case", "own_pack"
EDI = ("Walmart", "Kroger", "UNFI", "KeHE", "DPI")          # A6.03: orders by EDI in every year; Costco from y3
EDI_FROM_Y3 = "Costco"
DESK = "character"                  # A6.02's desk: rushed and untrained, Cinderhaven's own
SHOP, PARTNER = "small", "partner"  # A5.41's two classes: small shops; retailers and distributors
#: where the two numbers will be, in the vendored group10_floors: A5.41's days from the day a load is found to the day it starts
#: back, {class: days}, and A5.40's $ a hundredweight by window year
WAIT, RETURN_RATE = "RETURN_WAIT_DAYS", "RETURN_CWT"
CWT = 100                           # pounds in a hundredweight
ORDER_PREFIX = {"retailer": "RO", "distributor": "DO", "small_account": "SAO"}

PRODUCT = {p["sku"]: p for p in ALL_PRODUCTS}


class Unregistered(RuntimeError):
    """A number no vendored row holds yet, or a case no row or ruling settles."""


def active() -> bool:
    """Does this run ship anything over? Not while the switch is off, and never in the pre-injection world."""
    return ON and seed_error_injection.injecting()


def _registered(name: str, what: str, b):
    try:
        return b.constant("group10_floors", name)
    except AttributeError:
        raise Unregistered(f"the vendored bundle has no group10_floors.{name}: {what}. An over-shipped load cannot come back "
                           "without it; register it and vendor the bundle, never type it here") from None


def wait_days(b) -> dict:
    """{SHOP or PARTNER: days a load found over waits there before it starts back}, A5.41."""
    days = _registered(WAIT, "A5.41, how long returned goods wait at a small shop and at a retailer or distributor", b)
    if set(days) != {SHOP, PARTNER}:
        raise Unregistered(f"group10_floors.{WAIT} must give days for {SHOP!r} and {PARTNER!r}, one each")
    return days


def return_rate(b) -> tuple:
    return _registered(RETURN_RATE, "A5.40, return freight by the hundredweight", b)


def order_id(channel: str, number: int) -> str:
    """The id a wholesale writer gives its `number`th order, from 1."""
    return f"{ORDER_PREFIX[channel]}-{number:06d}"


def _year(day: date) -> int:
    return min(day.year, WINDOW_END.year - 1) - WINDOW_START.year


def lines_over(year: int) -> float:
    """A5.13's share of lines shipped over in window year `year`, %."""
    first, last = A513_LINES
    return (first, (first + last) / len(A513_LINES), last)[year]


# ---------------------------------------------------------------- which lines, and by how much
@dataclass(frozen=True)
class Candidate:
    """A line that may ship over, with its chance of each kind of slip."""
    order: str
    sku: str
    year: int
    edi: bool
    buyer: str                       # SHOP or PARTNER
    sold_on: date                    # its PO date, the week costing takes the order off the shelf
    left: date
    door: date                       # the day it reaches the partner
    units: int                       # the PO's current quantity
    price: int                       # cents
    chance: dict = field(hash=False)
    name: str = ""                   # what its order is (order_names); candidates() always gives it

    def extra(self, kind: str) -> int:
        pack = PRODUCT[self.sku]["case_pack_qty"]
        return pack if kind == ONE_CASE else seed_error_injection.cases_as_eaches(self.units, pack) - self.units


@dataclass(frozen=True)
class Load:
    order: str
    sku: str
    kind: str
    sold_on: date
    left: date
    back: date | None                # None: the partner keeps it
    wanted: int                      # what the slip would send; the shelf may hold less
    found: date | None               # found_on's day, for a load that comes back; None: the partner keeps it, and its day is drawn


def candidates(orders: Iterable[tuple], b) -> list[Candidate]:
    """Every line of `orders`, [(account, order id, seed_po_revisions.Order)], that is due to leave by the ledger's last day, with
    its chances. READING of A5.13 (owner queue 20261223-1530, for owner review): its base is the lines that leave in the calendar year, and
    2026 is no year of it, so no line that leaves on the window's two January days ships over. A size out at the plant ships none of its line, over or not: that is the walk's to say (`Walk.leaving`)."""
    keyed = b.constant("group10_floors", "manual_line")(DESK)
    edi_rate = b.constant("group10_floors", "A632_EDI")[1]
    orders, found, weight = list(orders), [], defaultdict(list)
    names = order_names((oid, account, o.day) for account, oid, o in orders)
    for account, oid, o in orders:
        if o.cancel or o.ship > seed_error_injection.LEDGER_END:
            continue
        year = _year(o.day)
        edi = account in EDI or account == EDI_FROM_Y3 and year == _year(WINDOW_END)
        for ln in o.lines:
            if not ln.cancelled and ln.current > 0:
                found.append((oid, ln.sku, year, edi, SHOP if account == "small" else PARTNER, o.day, o.ship, o.arrives, ln.current, ln.price))
                weight[year].append(edi_rate if edi else keyed)
    mean = {y: sum(w) / len(w) for y, w in weight.items()}
    out = []
    for row in found:
        year, edi = row[2:4]
        rate = lines_over(year) / PERCENT
        out.append(Candidate(*row, {ONE_CASE: rate * A513_MIX[ONE_CASE] / PERCENT,
                                    OWN_PACK: rate * A513_MIX[OWN_PACK] / PERCENT * (edi_rate if edi else keyed) / mean[year]}, names[row[0]]))
    return out


def found_on(left: date, door: date) -> date:
    """The day the partner finds a load that comes back: the later of the day it arrives, `door`, and A6.10's median days for a
    unit slip after it ships (ruled by the reviewer, 2026-12-23, for owner review). Fixed, never drawn, and every such load is
    found. The one place the day is worked out: the return's clock starts on it, and the ledger's row for the load occurs on
    `left` and takes this as its seed_error_injection.Error.always_found."""
    return max(door, left + timedelta(days=A610_LAG_DAYS["uom_keying"]))


def returns_on(left: date, door: date, wait: int) -> date:
    """The day a load is back: found, the wait, and the transit it came with again."""
    return found_on(left, door) + timedelta(days=wait) + (door - left)


def draw(lines: Iterable[Candidate], b) -> list[Load]:
    """The slips. One draw a line on its own stream, so another order or line moves none; a line ships over one way or not at all."""
    wait, out = wait_days(b), []
    for x in lines:
        at = keyed_rng(OVER_SHIP_SEED, x.name or x.order, x.sku).random()
        kind = ONE_CASE if at < x.chance[ONE_CASE] else OWN_PACK if at < x.chance[ONE_CASE] + x.chance[OWN_PACK] else None
        if kind:
            back, found = (returns_on(x.left, x.door, wait[x.buyer]), found_on(x.left, x.door)) if kind == OWN_PACK else (None, None)
            out.append(Load(x.order, x.sku, kind, x.sold_on, x.left, back, x.extra(kind), found))
    return out


def after_the_hold(loads: Iterable[Load], lines: Iterable[Candidate]) -> list[Load]:
    """`loads`, drawn on the orders as they stood before the co-packers' hold, on the lines it left (`lines`): a slip is drawn once and the hold draws none.
    A line it cut to nothing ships nothing over, and cases keyed as eaches follow the quantity the line now has."""
    now = {(x.order, x.sku): x for x in lines}
    return [replace(x, wanted=now[x.order, x.sku].extra(x.kind)) for x in loads if (x.order, x.sku) in now]


# ---------------------------------------------------------------- the shelf they leave
class Walk:
    """What one walk of the plant's shelf (seed_costing.simulate) makes of the loads: what each takes, and what goes short."""

    def __init__(self, loads: Iterable[Load]):
        self.loads = defaultdict(list)
        for x in sorted(loads, key=lambda x: (x.left, x.order)):
            self.loads[x.sku].append(x)
        self.sent: dict = {}         # {(order, size): units over}
        self.kept: dict = {}         # the part of `sent` that never comes back
        self.short: Counter = Counter()      # {(order, size): units the shelf could not fill}
        self.emptied: set = set()    # {(size, week end)} the shelf ended empty with goods of the size gone on a load
        self.unserved: set = set()   # {(order, size)} the lines served first that would have to wait: such a world comes back
        self.owing: dict = {}        # {(size, week end): units online orders still wait for there}, where any do
        self._waiting: dict = {}     # {size: [online sale]} a load left with nothing to ship, oldest first
        self._gone: set = set()

    def owed(self, sku: str) -> int:
        """The units online orders are waiting for."""
        return sum(int(x["units"]) for x in self._waiting.get(sku, ()))

    def leaving(self, sku: str, week: date, dark) -> list[Load]:
        """The loads of a size that leave in the week ending `week`: none on a line that shipped short, or none of it."""
        return [x for x in self.loads.get(sku, ()) if plant.week_ending(x.left) == week
                and plant.week_ending(x.sold_on) not in dark and (x.order, sku) not in self.short]

    def left(self, load: Load, units: int) -> None:
        key = load.order, load.sku
        self.sent[key] = units
        if load.back is None:
            self.kept[key] = units
        self._gone.add(load.sku)

    def fill(self, sku: str, sales: list[dict], held: int, opens: date) -> list[dict]:
        """The week's sales as the shelf can fill them, `opens` its first day. Online orders ship first, those that waited before
        the rest, and a unit that waited carries `opens` as the day it left. Only wholesale lines go short, the last ordered
        first, and each ships what is there. What online orders still lack waits, the last ordered first, an order whole where
        the count allows. A line served first (disaster 1's Walmart) is never cut, and is the last to wait: `unserved` names one
        that would. No size goes short here before a load of it has left."""
        waited = [dict(x, ship_date=opens) for x in self._waiting.pop(sku, ())]
        over = sum(int(x["units"]) for x in (*waited, *sales)) - held
        if over <= 0 or sku not in self._gone:
            return waited + sales
        cut = {}
        for x in sorted((x for x in sales if x["channel"] in plant.WHOLESALE and not plant.first(x, sku)),
                        key=lambda x: (x["sold_on"], x["channel"], x["order_id"]), reverse=True):
            take = min(over, int(x["units"]))
            if not take:
                break
            cut[id(x)] = take
            self.short[x["order_id"], sku] += take
            over -= take
        rest = waited + [x for x in sales if x["channel"] not in plant.WHOLESALE or plant.first(x, sku)]
        served = [x for x in rest if plant.first(x, sku)]
        for some in ([x for x in rest if not plant.first(x, sku)], served):
            for whole in (True, False):
                for x in reversed(some):
                    n = int(x["units"])
                    if over and id(x) not in cut and (n <= over or not whole):
                        cut[id(x)] = min(n, over)
                        over -= cut[id(x)]
        self.unserved |= {(x["order_id"], sku) for x in served if id(x) in cut}
        if late := [dict(x, units=cut[id(x)]) for x in rest if id(x) in cut]:
            self._waiting[sku] = late
            self.owing[sku, plant.week_ending(opens)] = self.owed(sku)
        return [y for y in (dict(x, units=int(x["units"]) - cut[id(x)]) if id(x) in cut else x for x in waited + sales) if y["units"]]


# ---------------------------------------------------------------- the run's own loads, settled with the plant's calendar
_SETTLED: tuple | None = None        # (loads, the Walk of the settled calendar)


def _all_sent(done: Walk) -> None:
    """Stop where an online order is still waiting once every run and load the plant had coming is in: its sale would be lost, and
    no row or ruling lets one be."""
    if done._waiting:
        raise Unregistered("an over-shipped load left an online order that no later stock can fill, so a sale would be lost (owner "
                           "queue 20261223-1345, point 1)")


def settle(loads: list[Load], walk: Walk) -> None:
    global _SETTLED
    _all_sent(walk)
    _SETTLED = loads, walk


def _settled() -> tuple:
    if _SETTLED is None:
        raise RuntimeError("the over-shipped loads are not settled: seed_all.py runs seed_plant_calendar before the orders")
    return _SETTLED


def shipped(order: str, sku: str, units: int) -> int:
    """What a line of `units` ships, its size not being out at the plant."""
    if not active():
        return units
    walk = _settled()[1]
    return units + walk.sent.get((order, sku), 0) - walk.short.get((order, sku), 0)


def refused(order: str, sku: str) -> int:
    """The units of a load on this line that go back, by the window's end or after it."""
    if not active():
        return 0
    done = _settled()[1]
    return done.sent.get((order, sku), 0) - done.kept.get((order, sku), 0)


def invoiced(sent: int, ordered: int) -> int:
    """The units a line bills: never more than the PO's current quantity."""
    return min(sent, ordered)


def walk() -> Walk | None:
    """A fresh Walk of the settled loads, for costing; None while nothing ships over."""
    return Walk(_settled()[0]) if active() else None


def sold_less(sku: str) -> Counter:
    """{order: units} to take off what its orders asked of `sku`: short, less the cases the partners keep."""
    out: Counter = Counter()
    if active():
        done = _settled()[1]
        for some, sign in ((done.short, 1), (done.kept, -1)):
            for (order, size), n in some.items():
                if size == sku:
                    out[order] += sign * n
    return out


def check(done: Walk | None) -> None:
    """Stop the run unless costing's walk took and shorted what the writers were told."""
    if done is not None:
        _all_sent(done)
        told = _settled()[1]
        if (done.sent, done.kept, done.short, done.unserved, done.owing) != (told.sent, told.kept, told.short, told.unserved, told.owing):
            raise RuntimeError("costing's shelf does not fill the orders the writers wrote: the over-shipped loads were settled on "
                               "another walk")


OVER_SQL = " UNION ALL ".join(f"""SELECT s.order_id, l.sku, l.units_shipped - ol.units_current FROM raw.{c}_shipment_lines l
    JOIN raw.{c}_shipments s USING (shipment_id) JOIN raw.{c}_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku
    WHERE l.units_shipped > ol.units_current""" for c in ORDER_PREFIX)


def check_shipped(over: Iterable[tuple], done: Walk) -> None:
    """Stop the run unless the lines raw ships over, OVER_SQL's rows, are the lines the settled walk sent over, by the units it sent
    (ruling 20261227-1100). Asked in the build, not on a finished world: Costco's clubs are held to their stock after the orders are
    placed, so a finished world cannot be settled again. It names no line and no count."""
    told = {k: n - done.short.get(k, 0) for k, n in done.sent.items() if n > done.short.get(k, 0)}
    if {(order, sku): int(n) for order, sku, n in over} != told:
        raise RuntimeError("the lines shipped over are not the lines the over-shipped loads were settled on")


# ---------------------------------------------------------------- what the return costs
def pounds(sku: str, units: int) -> float:
    """What `units` weigh, to the hundredth of a pound, as raw.wholesale_returns holds it."""
    p = PRODUCT[sku]
    return cents(units / p["case_pack_qty"] * p["case_weight_lbs"]) / CENTS


def return_freight(sku: str, units: int, back: date, b) -> float:
    """A5.40's rate for the year the goods come back in, on the weight that comes back, dollars. On top of outbound freight.
    2026's first days read the window's last year."""
    return cents(pounds(sku, units) / CWT * return_rate(b)[_year(back)]) / CENTS


def returned(loads: Iterable[Load], done: Walk, b) -> list[tuple]:
    """[(order, size, units, day back, pounds, freight $)] of the loads back by the window's end, in the order they came."""
    return [(x.order, x.sku, n, x.back, pounds(x.sku, n), return_freight(x.sku, n, x.back, b))
            for x in sorted(loads, key=lambda x: (x.back or date.max, x.order, x.sku))
            if x.back and x.back <= WINDOW_END and (n := done.sent.get((x.order, x.sku), 0))]


RETURN_COLUMNS = ("return_id", "retailer_shipment_id", "distributor_shipment_id", "small_account_shipment_id", "sku",
                  "units_returned", "received_date", "weight_lbs", "return_freight")


def return_rows(back: list[tuple], shipment: dict) -> list[tuple]:
    """raw.wholesale_returns' rows of returned()'s, with {order: its shipment}. The key of the order's own channel is set."""
    return [(f"WR-{i:06d}", *(shipment[order] if order.startswith(f"{prefix}-") else None for prefix in ORDER_PREFIX.values()),
             sku, units, day, lbs, freight) for i, (order, sku, units, day, lbs, freight) in enumerate(back, 1)]


def freight_problems(rows: Iterable[tuple], load) -> list[str]:
    """What is wrong with raw.wholesale_returns' (size, units, day, pounds, freight) rows, by kind and never by row. `load` gives the
    bundle, asked only when there is a row."""
    bad, b = set(), None
    for sku, units, day, lbs, freight in rows:
        b = b or load()
        if cents(lbs) != cents(pounds(sku, units)):
            bad.add("the weight is not the units'")
        if cents(freight) != cents(float(lbs) / CWT * return_rate(b)[_year(day)]):
            bad.add("the freight is not A5.40's rate on the weight")
    return sorted(bad)


def shipments(cur) -> dict:
    """{order: its shipment}, every wholesale channel. An order ships once."""
    cur.execute(" UNION ALL ".join(f"SELECT order_id, shipment_id FROM raw.{c}_shipments" for c in ORDER_PREFIX))
    return dict(cur.fetchall())


# ---------------------------------------------------------------- what the injection ledger says of a slip
STREAM = "over_ship"
TO_COME = "the load was still out on 2025-12-31: return freight to come, at 2025's rate"


def unit_cost(sku: str, day: date, b) -> float:
    """A unit at manufactured cost in the year of `day`: its standard on costing's own cost path."""
    from seed_costing import cost_path       # costing imports this module
    return float(PRODUCT[sku]["cogs_per_unit"]) * cost_path(b)[_year(day)]


def slips(loads: Iterable[Load], done: Walk, shipment: dict, b, fees: dict | None = None, names: dict | None = None) -> list[seed_error_injection.Named]:
    """Every slip that shipped something, as the last ledger step takes an error. `shipment` is {order: its shipment}.

    It happens the day it ships and Cinderhaven bears it. A kept case costs the case (ruling 20261223-0030), and its shipment
    line shows it. A load that comes back costs its return freight, which its row in raw.wholesale_returns carries; it is always
    found, on found_on's day. A load still out at the window's end has no such row: its shipment line stands for it, at the
    freight to come at 2025's rate, marked as in no raw row (ruling 20261223-1700). `fees` {(shipment, size): (deduction, dollars)}: what
    the partner charged for the overage (seed_assessment.overage_fees), one more cost of the same slip. `names` {order: what it is}: what becomes of a slip is
    drawn on it."""
    frame, out = seed_error_injection, []
    returns = {(order, sku): (f"WR-{i:06d}", freight)
               for i, (order, sku, _units, _day, _lbs, freight) in enumerate(returned(loads, done, b), 1)}
    for x in loads:
        units = done.sent.get((x.order, x.sku), 0)
        if not units:
            continue
        channel = next(c for c, prefix in ORDER_PREFIX.items() if x.order.startswith(f"{prefix}-"))
        line = f"raw.{channel}_shipment_lines", {"shipment_id": shipment[x.order], "sku": x.sku}
        if x.back is None:
            cost = cents(units * unit_cost(x.sku, x.left, b)) / CENTS
            shows = (frame.Consequence(*line, cost),)
        elif (x.order, x.sku) in returns:
            number, cost = returns[x.order, x.sku]
            shows = frame.Consequence(*line), frame.Consequence("raw.wholesale_returns", {"return_id": number}, cost)
        else:
            cost = return_freight(x.sku, units, x.back, b)
            shows = (frame.Consequence(*line, cost, not_in_raw=TO_COME),)
        if fee := (fees or {}).get((shipment[x.order], x.sku)):
            cost = cents(cost + fee[1]) / CENTS
            shows += (frame.Consequence(f"raw.{channel}_deductions", {"deduction_id": fee[0]}, fee[1]),)
        out.append(frame.Named(frame.Error(STREAM, x.left, "cinderhaven_staff", STREAM, "order_line", f"{x.order}/{x.sku}", cost,
                                           "overage", "uom_keying", "cinderhaven", magnitude=units, always_found=x.found,
                                           drawn_on=f"{(names or {}).get(x.order, x.order)}/{x.sku}"), shows))
    return out


FEES_SQL = """SELECT e.shipment_id, e.sku, d.deduction_id, d.amount FROM truth.deduction_errors e
    JOIN (SELECT deduction_id, amount FROM raw.retailer_deductions UNION ALL SELECT deduction_id, amount FROM raw.distributor_deductions) d
    USING (deduction_id) WHERE e.error_type = %s"""


def _names(cur) -> dict:
    """{order: what it is} of every wholesale channel, the small accounts as the one account they are drawn as."""
    cur.execute("SELECT order_id, 'small', po_date FROM raw.small_account_orders ORDER BY order_id")
    return order_names(cur.fetchall()) | read_names(cur, "retailer") | read_names(cur, "distributor")


def named(conn) -> list[seed_error_injection.Named]:
    """The stream's errors, for the last ledger step. None, and nothing is read, while nothing ships over."""
    if not active():
        return []
    with conn.cursor() as cur:
        cur.execute(FEES_SQL, (STREAM,))
        fees = {(shipment, sku): (number, float(amount)) for shipment, sku, number, amount in cur.fetchall()}
        return slips(*_settled(), shipments(cur), realism_bundle.load(), fees, _names(cur))


# ---------------------------------------------------------------- printing
def expected(lines: Iterable[Candidate], on_hand: dict, out=plant.out) -> list[str]:
    """What the registry's rates expect of `lines`, by year, for a run's log: slips by kind and by entry channel, and the goods
    they send at invoice price, capped at the shelf and not. `on_hand` is {size: {week end: units}} on the orders alone, no load
    drawn. Nothing drawn is read, so nothing here is truth's."""
    count, goods, capped, by, n = Counter(), Counter(), Counter(), Counter(), Counter()
    for x in lines:
        if out(x.sku, x.sold_on):
            continue
        n[x.year, x.edi] += 1
        held = on_hand.get(x.sku, {}).get(plant.week_ending(x.left), 0)
        for kind, p in x.chance.items():
            count[x.year, kind] += p
            by[x.year, x.edi] += p
            goods[x.year, kind] += p * x.extra(kind) * x.price / CENTS
            capped[x.year, kind] += p * min(x.extra(kind), held) * x.price / CENTS
    say = []
    for y in sorted({y for y, _ in n}):
        say += [f"  y{y + 1} {kind}: {count[y, kind]:.1f} slips expected (A5.13), ${goods[y, kind]:,.0f} of goods at invoice price, "
                f"${capped[y, kind]:,.0f} capped at the shelf" for kind in (ONE_CASE, OWN_PACK)]
        say += [f"  y{y + 1} {name} lines: {PERCENT * by[y, e] / n[y, e]:.3f}% expected over" for e, name in ((True, "EDI"), (False, "keyed"))
                if n[y, e]]
    return ["over-shipped lines, the registry's expectation and never what was drawn"] + say


def main():
    """Write what came back. Nothing, while nothing ships over."""
    if not active():
        return
    conn = psycopg2.connect(DATABASE_URL)
    with conn, conn.cursor() as cur:
        loads, done = _settled()
        cur.execute(OVER_SQL)
        check_shipped(cur.fetchall(), done)
        seed_error_injection.check_charge_days(STREAM, (x.left for x in loads))
        rows = return_rows(returned(loads, done, realism_bundle.load()), shipments(cur))
        if rows:
            execute_values(cur, f"INSERT INTO raw.wholesale_returns ({', '.join(RETURN_COLUMNS)}) VALUES %s", rows)
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
