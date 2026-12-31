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

A5.10's 20 for data_defect is the weight a Cinderhaven row draws. The row keeps it only where its PO carries a size under an
item-setup error that day; any other takes another of Cinderhaven's reasons (ruled 2026-12-22). The rows that keep it are
held, not written, until U11's slice 6a plants them with their ledger rows.

Not written here, by rule: those held rows; 2% keying on the 855, over-ship and disaster 1's cuts (U11).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

import realism_bundle
import seed_error_injection
from seed_config import ALL_PRODUCTS, WINDOW_END, WINDOW_START, keyed_rng
from seed_ladder import PERCENT, SHARE_ACCOUNT, cents
from seed_orders import LEAD, TRANSIT

#: one stream a mechanism, each keyed by the PO (or the account's month), so no draw here moves another's
TIMING_SEED, REVISION_SEED, LATE_SEED = 1030, 1031, 1032
REASON_SEED = 1033                      # a row's second reason, keyed by the PO and the row
QUARTER_MONTHS, YEAR_QUARTERS = 3, 4    # contract: not a registry value -- the calendar's
REDRAWS = 100    # contract: not a registry value -- a stop, never reached: a quarter clears the line more often than not
CINDERHAVEN_CUT = 35                    # A5.04: the median Cinderhaven cut, % of the line; the ends are the retailer's
PUSH_OUT, PULL_IN = (3, 14), (-5, -1)   # A5.09: days a date change moves the ship date, out or in
PUSH_SHARE = 80                         # A5.09: % of date changes that push out
AT_ACKNOWLEDGMENT = 60                  # A5.19: % of Cinderhaven's revisions raised on the 855; the rest are 865s
RETAILER_REASONS = {"forecast_change": 37, "overstock_at_dc": 22, "seasonal_reset": 13, "promo_cancelled": 12,
                    "assortment_change": 10, "store_closure": 3, "credit_hold": 3}                       # A5.10
CINDERHAVEN_REASONS = {"allocation_shortage": 30, "production_shortfall": 20, "data_defect": 20,
                       "ingredient_shortage": 10, "capacity_constraint": 8, "minimum_order_not_met": 7,
                       "credit_risk": 5}                                                                 # A5.10
NEEDS_ERROR = "data_defect"             # the one reason a row may not carry without the error that caused it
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
    one_case: bool = False               # an increase no line of the PO could take inside A5.04's range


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
    opens: bool = False                  # the shelves wait on it: neither it nor its PO is cancelled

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
    lost: list = field(default_factory=list)     # (who, kind) of each row drawn that could not be kept as drawn
    # the next two come from the drawn errors, so they are truth's: in memory only, never in a log or a file
    wrong: dict = field(default_factory=dict)    # {size: its account's SetupError}, shared by all its POs
    held: list = field(default_factory=list)     # (row, the sizes in error it may answer to, its stream's key) of each data_defect row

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

    A5.07's order cancels are A5.08's 5% of rows, which sets y1's rows a PO; A5.01 says how many POs share them, read as
    y1's, and that share rises with the rows, so a revised PO is revised as often in every year. Late
    cancels sit inside the retailer's 1.0%, so they come off its rate at the account's own expected count."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mix, by, by_line = g10("A508_MIX"), g10("A507_RATE"), g10("A507_LINE_SPLIT")["line_retailer"] / PERCENT
    cancels = sum(by.values())
    a_point = cancels / mix["cancel_order"]                     # rows a PO for each point of the mix
    pos = g10("POS")[name][t]
    late = g10("late_cancels")(t)["by_account"][name] / pos if pos else 0.0
    own = max(0.0, by["order_retailer"] - late)
    # A5.08's points by initiator in y1: every increase the retailer's, the cancels A5.07's, the rest at A5.03's share
    first, last = g10("A503_RETAILER")
    share = first + (last - first) * t / (len(g10("POS")[name]) - 1)
    of_retailer = {"increase": 1, "cancel_line": by_line, "cancel_order": by["order_retailer"] / cancels}
    rest = (first - sum(mix[k] * x for k, x in of_retailer.items())) / (mix["cut"] + mix["date_change"])
    of_retailer |= {"cut": rest, "date_change": rest}
    retailer = {k: mix[k] * x for k, x in of_retailer.items()}
    ours = {k: mix[k] - x for k, x in retailer.items()}
    # A5.01 and A5.03: the retailer's rows a PO stay there and Cinderhaven's grow to its share. A5.07 holds both cancel
    # rates in every year, so the growth is all in cuts and date changes
    held = ours["cancel_line"] + ours["cancel_order"]
    grown = (first * (PERCENT - share) / share - held) / (PERCENT - first - held)
    ours |= {k: ours[k] * grown for k in ("cut", "date_change")}
    points = {k: retailer[k] + ours[k] for k in mix}
    whole = (WHOLE_SHARE - mix["cancel_order"]) / mix["date_change"]           # of date changes, for the whole order
    line = {**{k: points[k] for k in ("cut", "increase", "cancel_line")}, "date_change": points["date_change"] * (1 - whole)}
    per_line = g10("A508_PER_LINE")
    return {"revised": g10("A501_REVISED")[g10("A501_CHANNEL")[name]] / PERCENT * sum(points.values()) / PERCENT,
            "cancel": own + by["order_cinderhaven"], "whole_dates": points["date_change"] * whole * a_point,
            "lines": sum(line.values()) * a_point * PERCENT / sum(n * w for n, w in per_line.items()),
            # the fewest cases a line can end on after a rise of one whole case inside A5.04's range
            "raised": 1 + math.ceil(PERCENT / g10("A504_INCREASE")[1]),
            "line": line, "per_line": per_line, "increase_of_retailer": mix["increase"] / first,
            "retailer": {**{k: retailer[k] / points[k] for k in points},
                         "cancel_order": own / (own + by["order_cinderhaven"])},
            # rows a PO by kind and initiator, what the drawn ones are printed beside
            "expected": {(who, k): n * a_point for who, d in ((RETAILER, retailer), (CINDERHAVEN, ours)) for k, n in d.items()}}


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

    groups = []                                                 # each revised line's kinds
    for _ in range((first is None) + more):
        kinds = [_pick(rng, r["line"]) for _ in range(_pick(rng, r["per_line"]))]
        cancels = kinds.count("cancel_line")
        if cancels:                                             # nothing follows a cancel; a second one is another line's
            kinds = [k for k in kinds if k != "cancel_line"] + ["cancel_line"]
        groups += [kinds] + [["cancel_line"]] * (cancels - 1)
    spare = rng.sample(o.lines, len(o.lines))
    for kinds in groups[:len(spare)]:
        # an increase goes on a line it can raise a whole case inside A5.04's range, else on the line with most cases
        need = r["raised"] if "increase" in kinds else 0
        ln = next((x for x in spare if x.planned >= need * PACK[x.sku]),
                  None) or max(spare, key=lambda x: x.planned / PACK[x.sku])
        spare.remove(ln)
        mine = [make(k, ln) for k in kinds]
        if "cancel_line" in kinds:
            mine[-1].day, mine[-1].band = max((x.day, x.band) for x in mine)
        out += mine                                             # two on one day are told apart by revision_number
    if first:
        whole = make(first)
        if first == "cancel_order" and out:                     # nothing follows it
            whole.day, whole.band = max([(whole.day, whole.band)] + [(x.day, x.band) for x in out])
        out.append(whole)
    for row in out:
        row.on_855 = _on_855(rng, row, b)
    # the whole order's row is the day's last: it acts on what its lines' own rows leave
    return sorted((x for x in out if x.day <= WINDOW_END), key=lambda x: (x.day, x.line is None))


def _rename(row: Row, key: tuple) -> None:
    """Another of A5.10's Cinderhaven reasons, at their weights. Only the reason changes: no quantity and no date does."""
    row.reason = _pick(keyed_rng(REASON_SEED, *key), {k: n for k, n in CINDERHAVEN_REASONS.items() if k != NEEDS_ERROR})


def _can_move(o: Order, row: Row, line: Line) -> bool:
    """Nothing may follow a line's cancel, and a line is cancelled once."""
    mine = [x for x in o.rows if x is row or x.line is line]
    return all(x.kind != "cancel_line" for x in mine[:-1])


def _need_a_cause(o: Order, *key) -> None:
    """Each data_defect row whose PO carries a size under an uncorrected setup error that day goes on that size's line, its own if it is
    one of them. Any other takes another reason. A row with a cause keeps its reason only if the error ends in the ledger,
    which needs a charge: name_the_causes() settles that once the shipments are drawn."""
    for i, row in enumerate(o.rows):
        if row.reason != NEEDS_ERROR:
            continue
        causes = sorted(ln.sku for ln in o.lines if ln.sku in o.wrong and o.wrong[ln.sku].uncorrected(row.day))
        if row.line:
            line = row.line if row.line.sku in causes else next(
                (ln for s in causes for ln in o.lines if ln.sku == s and _can_move(o, row, ln)), None)
            row.line, causes = line or row.line, [line.sku] if line else []
        if causes:
            o.held.append((row, causes, (*key, i)))
        else:
            _rename(row, (*key, i))


def name_the_causes(plan, charged: set[tuple[str, str]]) -> None:
    """Keep `data_defect` on a row whose setup error was charged, so that it traces to a ledger row (A5.10); rename the rest.
    `plan` is [(account, Order)], `charged` the (account, size) pairs with a label charge."""
    for account, o in plan:
        for row, causes, key in o.held:
            if not any((account, s) in charged for s in causes):
                _rename(row, key)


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


def _late_days(key: str, y: int, m: int, attempt: int, pos: list[Order], share: float, spread: float, stop: float) -> dict:
    """{a PO's place in `pos`: its days late} for one month. Attempt 0 is the month's own draw; a later one is a stream of its own."""
    rng = keyed_rng(LATE_SEED, key, y, m, *([attempt] if attempt else []))
    on_time = min(1.0, max(0.0, rng.gauss(share, spread) / PERCENT))
    late = {}
    for n in rng.sample(range(len(pos)), _count(rng, len(pos) * (1 - on_time))):
        late[n] = 1
        while rng.random() >= stop:
            late[n] += 1
    return late


def _drop_line(name: str, b) -> float | None:
    """The on-time share A10.02 has an account act on after two quarters in a row below it, or None where it has no such line."""
    rows = b.printed("group10_floors", "A10.02", b.constant("group10_floors", "A1002_LINES_LABEL"))
    return next((drop for who, what, _u, _t, _tol, drop, lasts, _c in rows
                 if (who, what, lasts) == (name, "on-time", "two consecutive quarters")), None)


def _quarter(y: int, m: int) -> int:
    """A month's calendar quarter, counted on from year 0, so the one before is one less."""
    return y * YEAR_QUARTERS + (m - 1) // QUARTER_MONTHS


def _quarters(months: dict, late: dict, cap: int) -> dict:
    """{quarter of the requested ship date: % on time} over the POs that arrive inside the window, as the check reads them."""
    n, good = Counter(), Counter()
    for k, pos in months.items():
        for i, o in enumerate(pos):
            days = late[k].get(i, 0)
            called = days > cap and o.due + timedelta(days=cap + 1) <= WINDOW_END
            arrives = o.due + timedelta(days=days) if days else o.arrives
            if not called and arrives <= WINDOW_END and o.requested <= WINDOW_END:
                q = _quarter(o.requested.year, o.requested.month)
                n[q] += 1
                good[q] += not days
    return {q: PERCENT * good[q] / n[q] for q in sorted(n)}


def _pair(shares: dict, drop: float) -> int | None:
    """The later of the first two quarters running below the drop."""
    return next((q for q in shares if shares[q] < drop and shares.get(q - 1, PERCENT) < drop), None)


def _lateness(name: str, key: str, orders: list[Order], b) -> None:
    """Which POs run late, and by how much, on the brand's own shipments. A PO already cancelled is not in the count.

    Where A10.02 has the account act on two quarters running below a drop line, the registered trial draws none (U18 Q4), so the later
    quarter's months are drawn again until none is left. A world with no such pair keeps every draw."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    cap, drop = g10("LATE_CANCEL_DAYS"), _drop_line(name, b)
    stop = 1 / g10("LATE_MEAN").get(name, g10("LATE_MEAN")["Kroger"])       # A10.11: the rest run at Kroger's
    months = defaultdict(list)
    for o in orders:
        if not any(x.kind == "cancel_order" for x in o.rows):
            months[o.day.year, o.day.month].append(o)

    def draw(k, attempt):
        return _late_days(key, *k, attempt, months[k], g10("ONTIME")[k[0] - WINDOW_START.year], g10("SD_ONTIME"), stop)

    late, attempt = {k: draw(k, 0) for k in months}, Counter()
    while drop is not None and (q := _pair(_quarters(months, late, cap), drop)) is not None:
        attempt[q] += 1
        if attempt[q] > REDRAWS:
            raise RuntimeError(f"{name}: two quarters running stay below the drop line after {REDRAWS} draws")
        late |= {k: draw(k, attempt[q]) for k in months if _quarter(*k) == q}
    if drop is not None:
        print(f"  {name}: quarters drawn again: {len(attempt)}")      # ruling 20261228-0010, condition 3
    for k, pos in sorted(months.items()):
        for n, days in late[k].items():
            o = pos[n]
            _run_late(o, days)
            called = o.due + timedelta(days=cap + 1)
            if days > cap and called <= WINDOW_END:
                o.rows.append(Row(called, RETAILER, "cancel_order", "late_cancel"))


def _rehome(row: Row, o: Order, takers: dict, fits) -> bool:
    """Order a cancelled PO's or line's units again on POs that already carry the size at its price in its year: the
    next at the same ship-to, else the account's next, else its last before. All of it moves, or none does. The one PO a
    year that breaks cases keeps them together: a cancel that would leave part cases on two POs is not taken."""
    going = [row.line] if row.line else [x for x in o.lines if not x.cancelled]
    part = [x for x in o.lines if not x.cancelled and x.planned % PACK[x.sku]]
    if len(part) > 1 and any(x in going for x in part):
        return False
    moved = []
    for ln in going:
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
        spare = spare and not any(x.opens for x in ([row.line] if row.line else o.lines))
        if spare and _rehome(row, o, takers, fits):
            if whole:
                o.cancel = row
            else:
                row.line.cancelled = True
        elif not whole:
            o.lost.append((row.who, row.kind))
            row.kind = "cut"
        else:
            o.lost.append((row.who, row.kind))
            o.rows.remove(row)
            if row.reason == "late_cancel":                                 # it ships at the cap instead
                _run_late(o, cap)


def cut_share(rng, who: str, b) -> float:
    """The share of its line a cut takes (A5.04): half the cuts either side of the median, between the row's ends."""
    low, median, high = b.constant("group10_floors", "CUT_DEPTH")
    if who == CINDERHAVEN:
        median = CINDERHAVEN_CUT / PERCENT
    return rng.uniform(*rng.choice(((low, median), (median, high))))


def _before(rng, row: Row, after: int, b) -> int:
    """The units a cut or an increase started from, in whole cases (A5.04). An increase never becomes a cut: where the
    line is too small for a case inside A5.04's range it is one case, and is marked."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    pack = PACK[row.line.sku]
    low, _median, high = g10("CUT_DEPTH")
    if row.kind == "increase":
        least, most = (x / PERCENT for x in g10("A504_INCREASE"))
        up = rng.uniform(least, most)
        cases = max(1, round((after - after / (1 + up)) / pack))
        cases += cases * pack < least * (after - cases * pack)
        while cases > 1 and cases * pack > most * (after - cases * pack):
            cases -= 1
        row.one_case = cases * pack > most * (after - cases * pack)
        return after - cases * pack
    deep = cut_share(rng, row.who, b)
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
            if row.kind == "increase" and at <= PACK[ln.sku]:   # nothing to have risen from: not written, and counted
                o.lost.append((row.who, row.kind))
                o.rows.remove(row)
                continue
            row.after = at
            row.before = (at if row.kind == "date_change" else ln.planned if row.kind == "cancel_line"
                          else _before(rng, row, at, b))
            at = row.before
        mine = [x for x in mine if x in o.rows]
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
        _need_a_cause(o, key, n)
        _set_dates(rng, o, (transit[1] if transit else reach) + window)
    _lateness(name, key, orders, b)
    _settle_cancels(orders, fits, b.constant("group10_floors", "LATE_CANCEL_DAYS"))
    for n, o in enumerate(orders):
        _write_lines(keyed_rng(REVISION_SEED, key, n, "units"), o, edi, b)
    return orders


def as_placed(o: Order, reach: int, b) -> None:
    """One small-account PO that ships on the day it asked, with no change to it."""
    _set_dates(None, o, reach)
    _write_lines(None, o, False, b)


def wholesale(plan, price, b=None, window=None) -> list[tuple[str, Order]]:
    """[(account, Order)] for seed_orders' plan, in its order. `window` holds the days past due an account allows."""
    b = b or realism_bundle.load()
    by_account = defaultdict(list)
    out = []
    first, wrong = {account: po.first for account, po in plan}, defaultdict(dict)
    for e in seed_error_injection.setup_errors(seed_error_injection.setups(first)):
        wrong[e.account][e.sku] = e
    for account, po in plan:
        o = Order(po.day, po.ship_to, [Line(s, u, cents(price(account, s, po.day)), opens=s in po.opens) for s, u in po.lines], wrong=wrong[account])
        by_account[account].append(o)
        out.append((account, o))
    for account, orders in by_account.items():
        name = SHARE_ACCOUNT[account]
        live(name, orders, b, LEAD[name], TRANSIT[name], (window or {}).get(account, 0))
    return out


def report(lives, b) -> list[str]:
    """What was drawn beside what the registry's rates give, for the seeder's log: rows by year, initiator and type, then the
    cancels A5.07 registers, and every row not kept as drawn. `lives` [(seed_ladder's account name, Order)]. Late cancels
    are the retailer's cancel_order rows, inside its 1.0%. It reads the rows as written and never a reason, Order.wrong or held: a
    count of those is truth's, and this log is public."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    by_rate = g10("A507_RATE")
    want, got, lost, one = Counter(), Counter(), Counter(), Counter()
    pos, lines = Counter(), Counter()
    for name, o in lives:
        t = o.day.year - WINDOW_START.year
        pos[name] += 1
        lines[name] += len(o.lines)
        want.update({(t, *k): n for k, n in rates(name, t, b)["expected"].items()})
        got.update((t, x.who, x.kind) for x in o.rows)
        got.update((name, x.who, x.kind) for x in o.rows)
        lost.update((name, *k, o.day.year) for k in o.lost)
        one.update((name, o.day.year) for x in o.rows if x.one_case)
    out = ["PO revisions, year: initiator type drawn / expected"]
    for t, who, kind in sorted(k for k, n in want.items() if n):
        out.append(f"  y{t + 1} {who} {kind}: {got[t, who, kind]} / {want[t, who, kind]:.1f}")
    out.append("cancels kept / A5.07's count, by account: order retailer, order cinderhaven, line retailer, line cinderhaven")
    for name in sorted(pos):
        cells = []
        for who in (RETAILER, CINDERHAVEN):
            cells.append(f"{got[name, who, 'cancel_order']} / {pos[name] * by_rate[f'order_{who}']:.1f}")
        line = sum(by_rate.values()) * g10("A508_MIX")["cancel_line"] / g10("A508_MIX")["cancel_order"]
        for who in (RETAILER, CINDERHAVEN):
            cells.append(f"{got[name, who, 'cancel_line']} / {pos[name] * line * g10('A507_LINE_SPLIT')[f'line_{who}'] / PERCENT:.1f}")
        out.append(f"  {name} ({pos[name]} POs, {lines[name]} lines): " + ", ".join(cells))
    out += [f"  not kept as drawn: {name} {who} {kind} {y}: {n}" for (name, who, kind, y), n in sorted(lost.items())]
    out += [f"  increases of one case, outside A5.04's range: {name} {y}: {n}" for (name, y), n in sorted(one.items())]
    return out


def table_rows(key: str, orders) -> list[tuple]:
    """raw.po_revisions' rows for [(order id, Order)], under the channel's key column."""
    at = COLUMNS.index(key)
    keys = COLUMNS.index("sku")
    return [(*[oid if i == at else None for i in range(keys)], x.line.sku if x.line else None, x.number, str(x.day), x.who,
             x.kind, x.before, x.after, str(x.ship_before) if x.ship_before else None,
             str(x.ship_after) if x.ship_after else None, x.reason, x.days_before) for oid, o in orders for x in o.rows]
