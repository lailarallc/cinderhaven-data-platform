"""The purchase order's life after it is placed (plan U10, origin-R6; spec 05): its dates, its revisions, its cancels.

One mechanic for the retailers, the distributors and the small accounts. A PO as seed_orders plans it is the PO as it
ends: its units are units_current and its dollars are the ladder's (A5.14: the ladder is the shipped-basis demand).
The original is found by walking the PO's revisions back from there. So revisions move no invoiced dollar.

A cancelled PO or line bills nothing. What it held is ordered again on the account's next PO that carries the size at the
same price in the same year, so the year's dollars and A5.02's count both hold. A PO or line nobody can take over is not
cancelled.

Dates, one clock at every account (A5.11): the requested ship date is A5.06's lead past the order, the due date A5.06's
longest transit and the account's window past that. A month's on-time share is drawn about A5.11's year at A5.17's
spread; a late PO arrives A10.11's days past due, having left that much later. One more than A5.07's cap late is the
retailer's late_cancel: it ships nothing and earns no fine.

Not written here, by rule: a Cinderhaven revision that draws A5.10's data_defect (U11 traces each to its ledger row), so
Cinderhaven's side runs that share light until then; 2% keying on the 855, over-ship and disaster 1's cuts (U11).
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

import realism_bundle
from seed_config import ALL_PRODUCTS, WINDOW_END, WINDOW_START, keyed_rng
from seed_ladder import PERCENT, SHARE_ACCOUNT, cents
from seed_orders import LEAD, TRANSIT

#: one stream a mechanism, each keyed by the PO (or the account's month), so no draw here moves another's
TIMING_SEED, REVISION_SEED, LATE_SEED = 1030, 1031, 1032
CINDERHAVEN_CUT = 35                    # A5.04: the median Cinderhaven cut, % of the line; the ends are the retailer's
PUSH_OUT, PULL_IN = (3, 14), (-5, -1)   # A5.09: days a date change moves the ship date, out or in
PUSH_SHARE = 80                         # A5.09: % of date changes that push out
AT_ACKNOWLEDGMENT = 60                  # A5.19: % of Cinderhaven's revisions raised on the 855; the rest are 865s
RETAILER_REASONS = {"forecast_change": 37, "overstock_at_dc": 22, "seasonal_reset": 13, "promo_cancelled": 12,
                    "assortment_change": 10, "store_closure": 3, "credit_hold": 3}                       # A5.10
CINDERHAVEN_REASONS = {"allocation_shortage": 30, "production_shortfall": 20, "data_defect": 20,
                       "ingredient_shortage": 10, "capacity_constraint": 8, "minimum_order_not_met": 7,
                       "credit_risk": 5}                                                                 # A5.10
WHOLE_SHARE = 20                        # A5.08: whole-order rows, % of all
RETAILER, CINDERHAVEN = "retailer", "cinderhaven"      # a distributor's or a shop's own change is 'retailer'
PACK = {p["sku"]: p["case_pack_qty"] for p in ALL_PRODUCTS}
COLUMNS = ["order_id", "distributor_order_id", "n37_order_id", "sku", "revision_number", "revision_date", "initiated_by",
           "revision_type", "units_before", "units_after", "requested_ship_before", "requested_ship_after", "reason_code",
           "days_before_requested_ship"]


@dataclass(eq=False)
class Row:
    day: date
    who: str
    kind: str
    reason: str
    line: "Line | None" = None           # None: the whole order
    band: str = "late"                   # A5.05's
    on_855: bool = False                 # raised at acknowledgment
    before: int | None = None
    after: int | None = None
    ship_before: date | None = None
    ship_after: date | None = None
    number: int = 0
    days_before: int = 0


@dataclass(eq=False)
class Line:
    sku: str
    planned: int                         # what stands on the line before any cancel
    price: int                           # cents
    current: int = 0
    original: int = 0
    acknowledged: int | None = None
    revisions: int = 0
    cancelled: bool = False
    placed: int = 0                      # the plan's own units, before any cancelled line was added: what the
                                         # writers' other draws are sized on, so a cancel moves none of them

    def __post_init__(self):
        self.placed = self.planned

    @property
    def columns(self) -> tuple:
        """units_originally_requested, units_current, units_acknowledged, revision_count, is_cancelled."""
        return self.original, self.current, self.acknowledged, self.revisions, self.cancelled


@dataclass(eq=False)
class Order:
    """One PO through its life. `asked` is the ship date first requested, `requested` the one in force at the end."""
    day: date
    ship_to: int
    lines: list
    asked: date | None = None
    transit: int = 0
    requested: date | None = None
    due: date | None = None
    ship: date | None = None
    arrives: date | None = None
    late: int = 0                        # days past due
    rows: list = field(default_factory=list)
    cancel: Row | None = None

    @property
    def columns(self) -> tuple:
        """order_status, cancelled_date, cancelled_by."""
        if self.cancel:
            return "cancelled", str(self.cancel.day), self.cancel.who
        if self.ship <= WINDOW_END:
            return "shipped", None, None
        if any(ln.cancelled for ln in self.lines):
            return "partially_cancelled", None, None
        return "revised" if self.rows else "open", None, None


def rates(name: str, t: int, b) -> dict:
    """What an account's POs do in window year t, as counts a PO.

    A5.07's order cancels are A5.08's 5% of rows, which sets the rows a PO; A5.01 says how many POs share them. Late
    cancels sit inside the retailer's 1.0%, so they come off its rate at the account's own expected count."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mix, by, by_line = g10("A508_MIX"), g10("A507_RATE"), g10("A507_LINE_SPLIT")["line_retailer"] / PERCENT
    cancels = sum(by.values())
    a_point = cancels / mix["cancel_order"]                     # rows a PO for each point of the mix
    pos = g10("POS")[name][t]
    late = g10("late_cancels")(t)["by_account"][name] / pos if pos else 0.0
    own = max(0.0, by["order_retailer"] - late)
    whole_dates = WHOLE_SHARE - mix["cancel_order"]             # points: the whole-order rows that are not cancels
    line = {"cut": mix["cut"], "date_change": mix["date_change"] - whole_dates, "increase": mix["increase"],
            "cancel_line": mix["cancel_line"]}
    per_line = g10("A508_PER_LINE")
    # A5.03's share of all rows, less the increases (all the retailer's) and the cancels A5.07 splits, falls to the rest
    first, last = g10("A503_RETAILER")
    share = first + (last - first) * t / (len(g10("POS")[name]) - 1)
    rest = ((share - mix["increase"] - mix["cancel_line"] * by_line - mix["cancel_order"] * by["order_retailer"] / cancels)
            / (mix["cut"] + mix["date_change"]))
    return {"revised": g10("A501_REVISED")[g10("A501_CHANNEL")[name]] / PERCENT,
            "cancel": own + by["order_cinderhaven"], "whole_dates": whole_dates * a_point,
            "lines": sum(line.values()) * a_point * PERCENT / sum(n * w for n, w in per_line.items()),
            "line": line, "per_line": per_line, "increase_of_retailer": mix["increase"] / share,
            "retailer": {"cancel_order": own / (own + by["order_cinderhaven"]), "cancel_line": by_line, "increase": 1,
                         "cut": rest, "date_change": rest}}


def _pick(rng, weights: dict):
    return rng.choices(list(weights), weights=[float(w) for w in weights.values()])[0]


def _count(rng, mean: float) -> int:
    """A whole number at `mean` on average, one of the two beside it."""
    return int(mean) + (rng.random() < mean - int(mean))


def _reason(rng, who: str, kind: str, r: dict) -> str:
    """A5.10's mix. An increase is always a forecast_change, which the retailer's other rows then draw less often."""
    if who == CINDERHAVEN:
        return _pick(rng, CINDERHAVEN_REASONS)
    if kind == "increase":
        return "forecast_change"
    left = RETAILER_REASONS["forecast_change"] - r["increase_of_retailer"] * sum(RETAILER_REASONS.values())
    return _pick(rng, {**RETAILER_REASONS, "forecast_change": max(0.0, left)})


def _days_before(rng, who: str, lead: int, b) -> tuple[int, str]:
    """(days before the requested ship date, A5.05's band), in whole days. A lead with no whole day in its middle band
    gives that band's draw to the early one."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    late_top, early_from = g10("A505_LATE_DAYS"), g10("A505_EARLY") * lead
    band = _pick(rng, dict(zip(("early", "mid", "late"), g10("A505_MIX")[who])))
    if band == "late":
        return rng.randint(0, late_top), band
    middle = [d for d in range(late_top + 1, lead + 1) if g10("A505_MID") * lead <= d <= early_from]
    if band == "mid" and middle:
        return rng.choice(middle), band
    return rng.randint(min(lead, max(late_top, math.floor(early_from)) + 1), lead), "early"


def _on_855(rng, row: Row, b) -> bool:
    """A5.19's 60%: every early Cinderhaven row, and enough of the middle ones to make it up."""
    if row.who != CINDERHAVEN or row.band == "late":
        return False
    early, middle, _ = b.constant("group10_floors", "A505_MIX")[row.who]
    return row.band == "early" or rng.random() < (AT_ACKNOWLEDGMENT / PERCENT - early) / middle


def _draw(rng, o: Order, r: dict, b) -> list[Row]:
    """A PO's own revisions, dated, before any quantity is set. At most one is for the whole order."""
    if rng.random() >= r["revised"]:
        return []
    lead = (o.asked - o.day).days
    cancel, dates = r["cancel"] / r["revised"], r["whole_dates"] / r["revised"]
    first = _pick(rng, {"cancel_order": cancel, "date_change": dates, None: 1 - cancel - dates})
    more = _count(rng, max(0.0, r["lines"] / r["revised"] - (1 - cancel - dates)))
    out = []

    def make(kind, line=None):
        who = RETAILER if rng.random() < r["retailer"][kind] else CINDERHAVEN
        d, band = _days_before(rng, who, lead, b)
        return Row(o.asked - timedelta(days=d), who, kind, _reason(rng, who, kind, r), line, band)

    for ln in rng.sample(o.lines, min(len(o.lines), (first is None) + more)):
        kinds = [_pick(rng, r["line"]) for _ in range(_pick(rng, r["per_line"]))]
        if "cancel_line" in kinds:                              # one at most, and nothing follows it
            kinds = ["cut" if k == "cancel_line" else k for k in kinds]
            kinds.remove("cut")
            kinds.append("cancel_line")
        mine = [make(k, ln) for k in kinds]
        when = sorted({x.day: x.band for x in mine}.items())    # one row a day on a line
        for row, (row.day, row.band) in zip(mine[-len(when):], when):
            out.append(row)
    if first:
        whole = make(first)
        if first == "cancel_order" and out:                     # nothing follows it
            whole.day, whole.band = max([(whole.day, whole.band)] + [(x.day, x.band) for x in out])
        out.append(whole)
    for row in out:
        row.on_855 = _on_855(rng, row, b)
    # the whole order's row is the day's last: it acts on what its lines' own rows leave
    return sorted((x for x in out if x.day <= WINDOW_END and x.reason != "data_defect"),
                  key=lambda x: (x.day, x.line is None))


def _set_dates(rng, o: Order, reach: int) -> None:
    """Each date change against the date in force, then the due date and a shipment on time."""
    o.requested = o.asked
    for row in o.rows:
        if row.kind != "date_change":
            continue
        push, pull = rng.randint(*PUSH_OUT), rng.randint(*PULL_IN)
        out = rng.random() < PUSH_SHARE / PERCENT
        row.ship_before, row.ship_after = o.requested, o.requested + timedelta(days=push if out else pull)
        if row.ship_after <= row.day or row.ship_after < o.rows[-1].day:   # the PO still has changes to come: a push
            row.ship_after = o.requested + timedelta(days=push)
        if row.line is None:                                    # a line's own change ships with its PO
            o.requested = row.ship_after
    o.due = o.requested + timedelta(days=reach)
    o.ship, o.arrives = o.requested, o.requested + timedelta(days=o.transit)


def _run_late(o: Order, days: int) -> None:
    o.late, o.arrives = days, o.due + timedelta(days=days)
    o.ship = o.arrives - timedelta(days=o.transit)


def _lateness(name: str, key: str, orders: list[Order], b) -> None:
    """Which POs run late, and by how much, on the brand's own shipments. A PO already cancelled is not in the count."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    cap = g10("LATE_CANCEL_DAYS")
    stop = 1 / g10("LATE_MEAN").get(name, g10("LATE_MEAN")["Kroger"])       # A10.11: the rest run at Kroger's
    months = defaultdict(list)
    for o in orders:
        if not any(x.kind == "cancel_order" for x in o.rows):
            months[o.day.year, o.day.month].append(o)
    for (y, m), pos in sorted(months.items()):
        rng = keyed_rng(LATE_SEED, key, y, m)
        on_time = min(1.0, max(0.0, rng.gauss(g10("ONTIME")[y - WINDOW_START.year], g10("SD_ONTIME")) / PERCENT))
        for o in rng.sample(pos, _count(rng, len(pos) * (1 - on_time))):
            days = 1
            while rng.random() >= stop:
                days += 1
            _run_late(o, days)
            called = o.due + timedelta(days=cap + 1)
            if days > cap and called <= WINDOW_END:
                o.rows.append(Row(called, RETAILER, "cancel_order", "late_cancel"))


def _rehome(row: Row, o: Order, takers: dict, fits) -> bool:
    """Order a cancelled PO's or line's units again on POs that already carry the size at its price in its year: the
    next at the same ship-to, else the account's next, else its last before. All of it moves, or none does."""
    moved = []
    for ln in [row.line] if row.line else [x for x in o.lines if not x.cancelled]:
        pack = PACK[ln.sku] if fits else ln.planned             # with a limit an order, a case at a time
        options = sorted((c for c in takers[o.day.year, ln.sku, ln.price] if c[0] is not o),
                         key=lambda c: (c[0].day < o.day, c[0].ship_to != o.ship_to or c[0].day < row.day,
                                        abs((c[0].day - o.day).days), c[0].ship_to))
        left = ln.planned
        while left and left % pack == 0:
            took = next(((t, x) for t, x in options if not fits or fits(t, pack, ln.price)), None)
            if not took:
                break
            took[1].planned += pack
            moved.append((took[1], pack))
            left -= pack
        if left:
            for x, n in moved:
                x.planned -= n
            return False
    return True


def _settle_cancels(orders: list[Order], fits, cap: int) -> None:
    """Keep each cancel another PO can take over; the rest become a cut, or a PO that ships."""
    asks = [(x.day, x.line is None, i, x) for i, o in enumerate(orders) for x in o.rows if x.kind in ("cancel_line", "cancel_order")]
    closing = {id(x.line) for *_, x in asks if x.line}
    ending = {i for _, whole, i, _ in asks if whole}
    takers = defaultdict(list)
    for i, o in enumerate(orders):
        for ln in o.lines:
            if i not in ending and id(ln) not in closing:
                takers[o.day.year, ln.sku, ln.price].append((o, ln))
    for _, whole, i, row in sorted(asks, key=lambda a: a[:3]):
        o = orders[i]
        spare = whole or sum(not x.cancelled for x in o.lines) > 1          # a PO keeps a line
        if spare and _rehome(row, o, takers, fits):
            if whole:
                o.cancel = row
            else:
                row.line.cancelled = True
        elif not whole:
            row.kind = "cut"
        else:
            o.rows.remove(row)
            if row.reason == "late_cancel":                                 # it ships at the cap instead
                _run_late(o, cap)


def _before(rng, row: Row, after: int, b) -> int:
    """The units a cut or an increase started from, in whole cases (A5.04)."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    pack = PACK[row.line.sku]
    low, median, high = g10("CUT_DEPTH")
    if row.kind == "increase":
        least, most = (x / PERCENT for x in g10("A504_INCREASE"))
        up = rng.uniform(least, most)
        cases = max(1, round((after - after / (1 + up)) / pack))
        cases += cases * pack < least * (after - cases * pack)
        if cases * pack <= most * (after - cases * pack):
            return after - cases * pack
        row.kind = "cut"                                        # too few cases on the line to be raised by one
    if row.who == CINDERHAVEN:
        median = CINDERHAVEN_CUT / PERCENT
    deep = rng.uniform(*((low, median) if rng.random() < high else (median, high)))     # half the cuts either side
    cases = max(1, round(after * deep / (1 - deep) / pack))
    cases += cases * pack < low * (after + cases * pack)
    while cases > 1 and cases * pack > high * (after + cases * pack):
        cases -= 1
    return after + cases * pack


def _write_lines(rng, o: Order, edi: bool, b) -> None:
    """Each line from its last quantity back to its first, then the rows' numbers in date order."""
    for ln in o.lines:
        at = ln.current = 0 if ln.cancelled else ln.planned
        mine = [x for x in o.rows if x.line is ln]
        for row in reversed(mine):
            row.after = at
            row.before = (at if row.kind == "date_change" else ln.planned if row.kind == "cancel_line"
                          else _before(rng, row, at, b))
            at = row.before
        ln.original = ln.acknowledged = at
        whole = [x for x in o.rows if x.line is None and not (ln.cancelled and x.day >= mine[-1].day)]
        ln.revisions = len(mine) + len(whole)
        for row in [x for x in o.rows if x in mine or x in whole]:
            if not row.on_855:
                break
            ln.acknowledged = 0 if row is o.cancel else ln.acknowledged if row.line is None else row.after
        if not edi:
            ln.acknowledged = None
        if o.cancel and not ln.cancelled:
            ln.current, ln.cancelled = 0, True
    in_force = o.asked
    for n, row in enumerate(o.rows, 1):
        row.number, row.days_before = n, (in_force - row.day).days
        if row.line is None and row.kind == "date_change":
            in_force = row.ship_after


def live(name: str, orders: list[Order], b, lead=None, transit=None, window: int = 0, reach: int | None = None,
         edi: bool = True, fits=None, key: str | None = None) -> list[Order]:
    """Run one account's POs, in date order, through their life. A PO that comes with its requested date keeps it, else
    A5.06's `lead` and `transit` are drawn. `fits(order, units, price)` limits what an order may take over. `key` names
    the streams where one account's POs come in more than one list."""
    key = key or name
    r = [rates(name, t, b) for t in range(len(b.constant("group10_floors", "POS")[name]))]
    for n, o in enumerate(orders):
        clock, rng = keyed_rng(TIMING_SEED, key, n), keyed_rng(REVISION_SEED, key, n)
        if o.asked is None:
            o.asked, o.transit = o.day + timedelta(days=clock.randint(*lead)), clock.randint(*transit)
        o.rows = _draw(rng, o, r[o.day.year - WINDOW_START.year], b)
        _set_dates(rng, o, (transit[1] if transit else reach) + window)
    _lateness(name, key, orders, b)
    _settle_cancels(orders, fits, b.constant("group10_floors", "LATE_CANCEL_DAYS"))
    for n, o in enumerate(orders):
        _write_lines(keyed_rng(REVISION_SEED, key, n, "units"), o, edi, b)
    return orders


def wholesale(plan, price, b=None, window=None) -> list[tuple[str, Order]]:
    """[(account, Order)] for seed_orders' plan, in its order. `window` holds the days past due an account allows."""
    b = b or realism_bundle.load()
    by_account = defaultdict(list)
    out = []
    for account, po in plan:
        o = Order(po.day, po.ship_to, [Line(s, u, cents(price(account, s, po.day))) for s, u in po.lines])
        by_account[account].append(o)
        out.append((account, o))
    for account, orders in by_account.items():
        name = SHARE_ACCOUNT[account]
        live(name, orders, b, LEAD[name], TRANSIT[name], (window or {}).get(account, 0))
    return out


def table_rows(key: str, orders) -> list[tuple]:
    """raw.po_revisions' rows for [(order id, Order)], under the channel's key column."""
    at = COLUMNS.index(key)
    keys = COLUMNS.index("sku")
    return [(*[oid if i == at else None for i in range(keys)], x.line.sku if x.line else None, x.number, str(x.day), x.who,
             x.kind, x.before, x.after, str(x.ship_before) if x.ship_before else None,
             str(x.ship_after) if x.ship_after else None, x.reason, x.days_before) for oid, o in orders for x in o.rows]
