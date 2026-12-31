"""The assessment: how a partner's charges follow from what happened to its loads (plan U11 slice 6a; A6.22, A10.11, A10.17).

The two wholesale seeders call it beside their shipments, because the remittance nets the charges off. Built here:

- `late_fines`: a late load at Walmart or Kroger draws one `late_delivery` chargeback on A10.11's published schedule, and one at Regional a
  flat `late_fee`.
- `short_fines`: a load that left short at Walmart, Costco, UNFI or KeHE draws one `short_case_fine` chargeback, on what did not ship.
- `notice_fines`: a retailer load whose ship notice never came or came late draws one `asn_fine` chargeback.
- `short_pays`: a line that shipped short is short-paid, one `short_ship` deduction a line, put inside A4.01's pool by its caller.
- `damages` and `miscounts`: a line spoiled on the road, or counted wrong by the partner. The retailer's receipt line says so.
- `wrong_tiers` and `overbills`: a line keyed at the price tier next to its account's, and the deduction an overbill draws.
- `stale_files`: a PO priced, on some of its lines, off the retailer's own file of last year's list, and the difference it short-pays.
- `overage_fees`: the handling fee on every line that shipped over. On with seed_over_ship.ON (`OVERAGE_FEE_ON`).
- `short_dated`: an order that arrives with less shelf life left than its partner accepts (A2.12). On (`SHORT_DATED_ON`).
- `own_errors`: the deductions a partner takes in error with nothing behind them, A4.32's bucket 1.

Whether an event is charged is A6.22's STARTING value, never its bound's edge, and nothing is moved to reach A4.01. A schedule A6.22 names no
chance for is charged every time, as A10.11 computes it (owner queue 20261223-1456: a reading, for the close table). A load that has not
arrived is not charged, and nor is a line that shipped nothing. Nothing that happened after LEDGER_END is an error or draws a charge
(20261223-1530). Every event draws on its own stream, so one more moves no other's.

Not here: a misprinted lot's label charges (seed_lot_errors). Nothing is refused on quality: A6.21 splits every receipt that
differs and has no share for one (owner queue 20261224-1235).

`errors` names what stands behind each charge for the last ledger step (seed_error_ledger). It draws no fate and writes nothing.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import accumulate

import realism_bundle
import seed_case_pack
import seed_deductions
import seed_error_injection as injection
import seed_over_ship
import seed_trade_claims
from seed_config import (
    A619_KEYED_PRICE, A622_LIFT, A622_LIFTED, A622_START, ALL_PRODUCTS, ASSESSMENT_SEED, PRICE_ACCOUNT, WHOLESALE_BY_YEAR, WINDOW_END,
    WINDOW_START, keyed_rng, wholesale_price, window_year,
)
from seed_error_injection import Consequence, Error, Named
from seed_ladder import CENTS, MILLION, PERCENT, SHARE_ACCOUNT, cents

LATE, NOTICE = "late_delivery", "asn_fine"                  # the chargeback tables' own names for what each fine is for
LATE_FEE, SHORT_FINE = "late_fee", "short_case_fine"
TYPE = {LATE: "late_otif", LATE_FEE: "late_otif", SHORT_FINE: "late_otif", NOTICE: "label_pallet_asn"}     # as A4.05's types
MISCOUNT, DAMAGE = "receiving_miscount", "carrier_damage"   # the receipt's own names
SHORT, WRONG_TIER, SLIP = "short_ship", "wrong_tier", seed_over_ship.STREAM
STALE_FILE = "stale_price_retailer_file"                    # the owner's name for it (2026-12-02)
SHORT_DATED = "short_dated"
DEDUCTED_AS = {MISCOUNT: MISCOUNT, DAMAGE: "damaged_unsaleables", SHORT: SHORT, WRONG_TIER: "pricing_error", STALE_FILE: "pricing_error",
               SLIP: "overage", SHORT_DATED: "spoilage_shortdated"}
BEHIND = {DAMAGE: "carrier", WRONG_TIER: "cinderhaven_staff", SLIP: "cinderhaven_staff", SHORT_DATED: "cinderhaven_staff"}     # whose error it was; the rest are the partner's
A604_MISCOUNT = {"retailer": 0.010, "distributor": 0.015}   # A6.04: of the lines received, by who counts them
A604_DAMAGE = 0.008                                         # A6.04: of shipments, spoiled by the carrier
A604_CARRIER_LATE = 0.30                                    # A6.04: of all late shipments, the carrier's doing
A602_KEYSTROKE = 0.4                                        # A6.02: % of keyed values mistyped at Cinderhaven's desk; a price is one
A321_STALE_FILE = (2, 4)                                    # A3.21: % of the deductions of a year whose list went up; the owner's 2 to 4%
LATE_LOAD, SHIP_NOTICE, PARTNER = "late_load", "ship_notice", "partner_deduction"
STREAMS = (LATE_LOAD, SHIP_NOTICE, PARTNER, WRONG_TIER, STALE_FILE)     # as the last ledger step names them
#: The switch on the half of the wrong tiers that underbills: lost revenue, outside A4.01's pool, so it waits for its own hold test
UNDERBILL_ON = False
#: The overage fee's switch, on with the loads it is charged on (ruling 20261226-2340). It acts only when seed_over_ship.ON is on too
OVERAGE_FEE_ON = True
#: Short-dated deductions (slice 6b): on by the owner's word, 2026-12-25. They are added to the pool, and nothing shrinks to make room (DECISIONS)
SHORT_DATED_ON = True
#: P(deduction | an order arrives short-dated): the owner's, 2026-12-24. A6.22 names none. It is never solved or moved to fit A4.01's pool
SHORT_DATED_CHANCE = 0.80
A212_LIFE_LEFT = {"national": 0.75, "regional": 0.66}       # A2.12: the least share of its shelf life a jar may have left at receipt
REGIONAL = ("RET-REGIONAL", "DIST-UNFI", "DIST-KEHE", "DIST-DPI")       # who takes A2.12's "regional/distributor"; the rest are national
#: bucket 1's types written elsewhere: the miscounts are events, and pricing is the retailer's stale file (stale_files)
NOT_OWN = (MISCOUNT, "pricing_error")
OWN_RETAILER_SEED, OWN_DISTRIBUTOR_SEED = 1106, 1107      # own_errors' one stream a channel
TRUTH_COLUMNS = ("deduction_id", "actor", "error_type", "occurred_date", "shipment_id", "sku")
UNCHARGED_COLUMNS = ("event_type", "actor", "occurred_date", "target_table", "key_columns", "row_key", "cost")


@dataclass(frozen=True)
class Load:
    """One shipment that left. `lines` [(size, ordered, shipped)], `price` {size: dollars a unit}, `late` the days past due."""
    account: str
    order_id: str
    shipment_id: str
    shipped: date
    arrived: date | None
    late: int
    lines: tuple
    price: dict
    name: str = ""       # what its order is (seed_deductions.order_names): loads() always gives it, a test's made-up load need not

    @property
    def drawn_on(self) -> str:
        """What every draw about the load is keyed on. Never its numbers where it has a name: they are its place among every account's."""
        return self.name or self.shipment_id

    def sent(self) -> list[tuple[str, int]]:
        return [(sku, units) for sku, _ordered, units in self.lines if units]

    def value(self, sku: str, units: int) -> float:
        return units * self.price[sku]

    def largest(self) -> str:
        """The size a whole load's charge is filed under: the most dollars on it."""
        return max(self.sent(), key=lambda x: self.value(*x))[0]

    def short(self) -> list[tuple[str, int]]:
        return [(sku, ordered - units) for sku, ordered, units in self.lines if units < ordered]

    def chargeable(self) -> bool:
        """It arrived with something on it, by the last day an error or a charge can fall on."""
        return bool(self.arrived and self.arrived <= injection.LEDGER_END and self.sent())


@dataclass(frozen=True)
class Fine:
    load: Load
    reason: str
    amount: float

    @property
    def row(self) -> tuple:
        """Month, account, reason, size, dollars, then the order and the shipment."""
        sku = max(self.load.short(), key=lambda x: self.load.value(*x))[0] if self.reason == SHORT_FINE else self.load.largest()
        return (str(self.load.arrived.replace(day=1)), self.load.account, self.reason, sku, self.amount,
                self.load.order_id, self.load.shipment_id)


@dataclass(frozen=True)
class Claim:
    """A line a partner found wrong. `units` are the ones not there, spoiled or priced wrong; `amount` what it short-pays, or None where
    nobody deducted it by LEDGER_END; `occurred` the day it went wrong. A stale price file's covers several lines, so it names no `sku` and lists
    them in `old` as (size, last year's price)."""
    load: Load
    sku: str | None
    reason: str
    units: int
    amount: float | None
    day: date
    occurred: date
    old: tuple = ()


def claim(load: Load, sku: str, reason: str, units: int, dollars: float, charged: bool, rng, occurred: date,
          lag=seed_deductions.SHORTAGE) -> Claim:
    day = load.shipped + timedelta(days=rng.randint(*lag))
    return Claim(load, sku, reason, units, cents(dollars) / CENTS if charged and day <= injection.LEDGER_END else None, day, occurred)


def loads(shipments, lines, orders: dict[str, tuple], price: dict, names: dict[str, str]) -> list[Load]:
    """The seeders' rows as loads. `orders` {order: (account, days past due)}, `price` {(order, size): dollars}, `names`
    seed_deductions.order_names' of the channel's orders."""
    out = []
    for shipment_id, order_id, shipped, arrived in (s[:4] for s in shipments):
        account, late = orders[order_id]
        mine = tuple(ln[:3] for ln in lines[shipment_id])
        out.append(Load(account, order_id, shipment_id, date.fromisoformat(shipped), date.fromisoformat(arrived) if arrived else None,
                        late, mine, {sku: price[order_id, sku] for sku, *_ in mine}, names[order_id]))
    return out


def chance(trigger: str, account: str) -> float:
    """A6.22's starting P(deduction | event), lifted where the retailer deducts by machine. Its late value is already the
    "auto-deduct retailer"'s, so it is not lifted twice. A short-dated order's is SHORT_DATED_CHANCE, lifted as the others are."""
    lifted = account in A622_LIFTED and trigger != "late_shipment"
    start = short_dated_chance() if trigger == SHORT_DATED else A622_START[trigger]
    return min(1.0, start * (A622_LIFT if lifted else 1))


def size(rng, kind: str, b) -> float:
    """One charge's dollars: a log-normal with A10.17's mean, as wide as its band."""
    low, high = b.constant("group10_floors", "A1017_BAND")[kind]
    sigma = math.log(high / low) / b.constant("group10_floors", "P10_P90_Z")
    return rng.lognormvariate(math.log(b.constant("group10_floors", "A1017_MEAN")[kind]) - sigma * sigma * injection.HALF, sigma)


def schedule(load: Load, b) -> float | None:
    """What A10.11's schedule charges for this late load; None where the account has none, or a flat fee."""
    name = SHARE_ACCOUNT[load.account]
    if name == "Walmart":                 # 3% of the value of the cases that came late, which is all of them. Those that did not ship are short_fines'
        return b.constant("group10_floors", "WM_FINE") * sum(load.value(sku, seed_over_ship.invoiced(units, ordered))
                                                            for sku, ordered, units in load.lines)
    if name == "Kroger":
        return b.constant("group10_floors", "KROGER_PER_DAY") * load.late
    return None


def late_fines(loads: Iterable[Load], b) -> list[Fine]:
    out = []
    for load in loads:
        if not load.chargeable() or load.late <= 0:
            continue
        rng = keyed_rng(ASSESSMENT_SEED, LATE, load.drawn_on)
        if SHARE_ACCOUNT[load.account] == "Regional":     # A5.15's $100 to $250 a late PO. A6.22 names no chance here, so every one
            out.append(Fine(load, LATE_FEE, cents(rng.uniform(*b.constant("group10_floors", "REGIONAL_LATE"))) / CENTS))
        elif (dollars := schedule(load, b)) and rng.random() < chance("late_shipment", load.account):
            out.append(Fine(load, LATE, cents(dollars) / CENTS))
    return out


def short_fines(loads: Iterable[Load], b) -> list[Fine]:
    """A5.15's and A5.16's rates on the value of what did not ship, every time: A6.22 names no chance. It stands beside short_pays' deduction
    of the same line (two types, ruling 20261223-0015) and is never rescaled with it."""
    rates = {"Walmart": b.constant("group10_floors", "WM_FINE"), **b.constant("group10_floors", "FINE_SHORT")}
    out = []
    for load in loads:
        rate = rates.get(SHARE_ACCOUNT[load.account])
        dollars = cents(rate * sum(load.value(*x) for x in load.short())) if rate and load.chargeable() else 0
        if dollars:
            out.append(Fine(load, SHORT_FINE, dollars / CENTS))
    return out


def notice_fines(loads: Iterable[Load], failed: set[str], b) -> list[Fine]:
    """`failed` the shipments whose notice was never sent or was sent late, which raw.retailer_shipments shows."""
    out = []
    for load in loads:
        if load.shipment_id not in failed or not load.chargeable():
            continue
        rng = keyed_rng(ASSESSMENT_SEED, NOTICE, load.drawn_on)
        if rng.random() < chance("asn_error", load.account):
            out.append(Fine(load, NOTICE, cents(size(rng, "label_pallet_asn", b)) / CENTS))
    return out


def short_pays(loads: Iterable[Load]) -> list[Claim]:
    """The short lines a partner short-pays, each at what is missing, and one load's no further than what it was invoiced: there is no more
    to pay short. The caller puts them inside A4.01's pool (seed_deductions.in_pool), so these dollars only size them against each other."""
    out = []
    for load in loads:
        left = sum(load.value(sku, seed_over_ship.invoiced(units, ordered)) for sku, ordered, units in load.lines)
        for sku, units in load.short():
            rng = keyed_rng(ASSESSMENT_SEED, SHORT, load.drawn_on, sku)
            c = claim(load, sku, SHORT, units, min(left, load.value(sku, units)), rng.random() < chance("short_line", load.account), rng,
                      load.shipped)
            if c.amount:
                out.append(c)
                left -= c.amount
    return out


def countable(load: Load, spoken_for) -> list[tuple[str, int]]:
    """The lines a receipt can call wrong: not one it already gives a reason for, nor one with units over, which is slice 5's to explain."""
    over = {sku for sku, ordered, units in load.lines if units > ordered}
    return [(sku, units) for sku, units in load.sent() if sku not in over and (load.shipment_id, sku) not in spoken_for]


def units_for(dollars: float, price: float, came: int) -> int:
    """A10.17 prices the claim: its dollars over the line's price are the units, whole, at least one and never more than came. The deduction
    is those units at that price, so the receipt and the money agree. The cap lowers the mean; the draw is never raised for it."""
    return min(came, max(1, round(dollars / price)))


def damages(loads: Iterable[Load], b) -> list[Claim]:
    """The loads a carrier spoiled, deducted or not: one line of each, picked by its share of the units."""
    if not injection.injecting():
        return []
    out = []
    for load in loads:
        rng = keyed_rng(ASSESSMENT_SEED, DAMAGE, load.drawn_on)
        if not load.chargeable() or rng.random() >= A604_DAMAGE or not (lines := countable(load, ())):
            continue
        sku, came = rng.choices(lines, weights=[units for _, units in lines])[0]
        charged = rng.random() < chance("unsaleable_at_receipt", load.account)
        units = units_for(size(rng, DEDUCTED_AS[DAMAGE], b), load.price[sku], came)
        out.append(claim(load, sku, DAMAGE, units, load.value(sku, units), charged, rng, load.arrived))
    return out


def miscounts(loads: Iterable[Load], channel: str, b, spoken_for=frozenset()) -> list[Claim]:
    """The lines a partner counted wrong, deducted or not. `spoken_for` {(shipment, size)}: the lines whose receipt already gives another
    reason."""
    if not injection.injecting():
        return []
    out = []
    for load in loads:
        for sku, came in countable(load, spoken_for) if load.chargeable() else ():
            rng = keyed_rng(ASSESSMENT_SEED, MISCOUNT, load.drawn_on, sku)
            if rng.random() >= A604_MISCOUNT[channel]:
                continue
            charged = rng.random() < chance("miscount", load.account)
            units = units_for(size(rng, MISCOUNT, b), load.price[sku], came)
            out.append(claim(load, sku, MISCOUNT, units, load.value(sku, units), charged, rng, load.arrived))
    return out


def overage_fees(loads: Iterable[Load], b) -> list[Claim]:
    """One fee for every line that shipped over: from A5.12's wording, the overage units "are charged back" (owner, 2026-12-23). No chance is
    typed, and a real rate, if one is found, comes as a restatement. The fee is A4.05's "unauthorized overage handling" at A10.17's
    dollars, whatever the units: nobody was invoiced for those (seed_over_ship.invoiced), so there is nothing to take back for them."""
    if not (OVERAGE_FEE_ON and seed_over_ship.active()):
        return []
    out = []
    for load in loads:
        for sku, ordered, units in load.lines:
            if units > ordered and load.chargeable():
                rng = keyed_rng(ASSESSMENT_SEED, SLIP, load.drawn_on, sku)
                out.append(claim(load, sku, SLIP, units - ordered, size(rng, DEDUCTED_AS[SLIP], b), True, rng, load.shipped))
    return out


# ---------------------------------------------------------------- the short-dated order
def short_dating() -> bool:
    return SHORT_DATED_ON and injection.injecting()


def short_dated_chance() -> float:
    if not 0 < SHORT_DATED_CHANCE <= 1:
        raise RuntimeError("seed_assessment.SHORT_DATED_CHANCE holds no chance: the owner gives it, nobody solves it")
    return SHORT_DATED_CHANCE


def least_life(account: str) -> float:
    return A212_LIFE_LEFT["regional" if account in REGIONAL else "national"]


def life_left(made: date, expires: date, day: date) -> float:
    """A2.12's own measure: what is left of the shelf life on `day`, over all of it."""
    return (expires - day).days / (expires - made).days


def short_dated(loads: Iterable[Load], filled: dict, b) -> list[Claim]:
    """The orders that arrived with a lot under their partner's cut, deducted or not: one event an order, at the line with the least life left
    (ruling 20261225-1130). `filled` {(order, size): [(made, expires, units)]}, seed_lot_errors.filled()'s. Nothing is refused and nothing comes
    back: A2.12 says a partner may. The deduction is A10.17's dollars, never more than its line was invoiced."""
    if not short_dating():
        return []
    out, seen = [], set()
    for load in loads:
        if load.order_id in seen:
            raise RuntimeError("an order arrived in two loads: no ruling says which of them carries its short date")
        seen.add(load.order_id)
        if not load.chargeable():
            continue
        left = [(life_left(made, expires, load.arrived), sku, units) for sku, _ in load.sent() for made, expires, units in filled.get((load.order_id, sku), ())]
        under = [x for x in left if x[0] < least_life(load.account)]
        if not under:
            continue
        sku = min(under)[1]
        rng = keyed_rng(ASSESSMENT_SEED, SHORT_DATED, load.drawn_on)
        charged = rng.random() < chance(SHORT_DATED, load.account)
        billed = next(seed_over_ship.invoiced(units, ordered) for size_, ordered, units in load.lines if size_ == sku)
        out.append(claim(load, sku, SHORT_DATED, sum(units for _, size_, units in under if size_ == sku),
                         min(size(rng, DEDUCTED_AS[SHORT_DATED], b), load.value(sku, billed)), charged, rng, load.arrived))
    return out


# ---------------------------------------------------------------- the wrong price tier
def next_tiers(account: str, sku: str, day: date) -> tuple[float | None, float | None]:
    """The list prices just under and just over this account's for the size, on A3.04's list. None past either end of it, or for a club pack."""
    prices = {wholesale_price(a, sku, day) for a, tier in PRICE_ACCOUNT.items() if (sku, tier, window_year(day)) in WHOLESALE_BY_YEAR}
    mine = wholesale_price(account, sku, day)
    return max((p for p in prices if p < mine), default=None), min((p for p in prices if p > mine), default=None)


def hand_keyed(account: str, day: date) -> bool:
    name = SHARE_ACCOUNT[account]
    return name not in seed_over_ship.EDI and not (name == seed_over_ship.EDI_FROM_Y3 and window_year(day) == window_year(WINDOW_END))


def wrong_tiers(orders, lines) -> dict[tuple[str, str], tuple[float, float]]:
    """{(order, size): (the right price, the one keyed)}. 0.28% of hand-keyed lines (A6.02's keystroke x A6.19's tier confusion; owner,
    2026-12-23), one tier up or down at even chance, which NO ROW REGISTERS; at an end of the list the slip goes the one way there is.
    A line already at last year's list is stale_price_own_file's and keeps that. An underbill is left out while its switch is off."""
    if not injection.injecting():
        return {}
    rate, out = A602_KEYSTROKE / PERCENT * A619_KEYED_PRICE["tier_confusion"] / PERCENT, {}
    placed = {o[0]: (o[1], date.fromisoformat(o[3])) for o in orders}
    names = seed_deductions.order_names((o[0], o[1], o[3]) for o in orders)
    for order_id, sku, units, price, _total in lines:
        account, day = placed[order_id]
        if not units or day > injection.LEDGER_END or not hand_keyed(account, day) or price != wholesale_price(account, sku, day):
            continue
        rng = keyed_rng(ASSESSMENT_SEED, WRONG_TIER, names[order_id], sku)
        if rng.random() >= rate:
            continue
        under, over = next_tiers(account, sku, day)
        up = rng.random() < injection.HALF
        keyed = (over or under) if up else (under or over)
        if keyed and (keyed > price or UNDERBILL_ON):
            out[order_id, sku] = (price, keyed)
    return out


def at_keyed_price(orders, lines, wrong: dict) -> tuple[list, list]:
    """The orders and lines with each wrong tier's price on them: the PO is invoiced at what was keyed."""
    moved, out = dict.fromkeys((o for o, _ in wrong), 0.0), []
    for order_id, sku, units, price, total in lines:
        if (order_id, sku) in wrong:
            price = wrong[order_id, sku][1]
            was, total = total, cents(units * price) / CENTS
            moved[order_id] += total - was
        out.append((order_id, sku, units, price, total))
    return [(*o[:6], cents(o[6] + moved[o[0]]) / CENTS) if o[0] in moved else o for o in orders], out


def overbills(loads: Iterable[Load], wrong: dict, placed: dict[str, date]) -> list[Claim]:
    """The overbilled lines a partner matched against its PO, deducted at the difference on what it was invoiced. An underbill draws
    nothing. `placed` {order: its PO's day}, the day it was keyed."""
    out = []
    for load in loads:
        for sku, ordered, units in load.lines:
            right, keyed = wrong.get((load.order_id, sku), (0, 0))
            if keyed > right and units and load.chargeable():
                rng = keyed_rng(ASSESSMENT_SEED, "overbill", load.drawn_on, sku)
                billed = seed_over_ship.invoiced(units, ordered)
                out.append(claim(load, sku, WRONG_TIER, billed, billed * (keyed - right), rng.random() < chance("price_mismatch", load.account),
                                 rng, placed[load.order_id], seed_deductions.COMPLIANCE))
    return out


# ---------------------------------------------------------------- the retailer's stale price file
def last_years_price(account: str, sku: str, day: date) -> float | None:
    """The list price this account paid for the size until A3.22's last increase. None where nothing went up: the first year, and a size
    with no list the year before."""
    since = next(p["available_from"] for p in ALL_PRODUCTS if p["sku"] == sku)
    if since.year >= day.year or day.year <= WINDOW_START.year:
        return None
    old = WHOLESALE_BY_YEAR[sku, PRICE_ACCOUNT[account], window_year(day) - 1]
    return old if old < wholesale_price(account, sku, day) else None


def stale_deductions(b) -> list[float]:
    """How many a stale retailer's file is expected to draw, by window year: the middle of A3.21's band of the year's deductions, which are
    A4.01's dollars split by A4.05 over A10.17's means. The first year has none: no list went up (A3.22)."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    a_dollar = sum(share / PERCENT / g10("A1017_MEAN")[kind] for kind, share in g10("A405_SHARE").items())
    rate = sum(A321_STALE_FILE) / len(A321_STALE_FILE) / PERCENT
    return [rate * gross * MILLION * pool * a_dollar if t else 0.0 for t, (gross, pool) in enumerate(zip(g10("GROSS"), g10("OPDED")))]


def nearest(steps: list[int], goal: int) -> int:
    """How many of `steps`, from the front, add up nearest `goal`: at least one, and all of them where they cannot reach it."""
    upto = list(accumulate(steps))
    return min(range(len(upto)), key=lambda i: abs(upto[i] - goal)) + 1


def stale_files(loads: Iterable[Load], placed: dict[str, date], b) -> list[Claim]:
    """The POs a retailer priced, in part, off last year's list, each with the one deduction it takes: the invoice's price less its own, on
    what those lines were invoiced (owner queue 20261223-1700, ruled by the reviewer). Any PO after an increase is as likely as another,
    whatever its size, and a year's expected number is stale_deductions'. HOW MANY LINES IS NOT REGISTERED, IT IS A RESULT: A10.17's draw is
    the goal, whole lines in an order of their own come nearest it, and the draw is written nowhere. A line already at a wrong tier or at the
    brand's own stale price keeps that. `placed` {order: its PO's day}. One PO is one error."""
    if not injection.injecting():
        return []
    may = defaultdict(list)
    for load in loads:
        day = placed[load.order_id]
        lines = [(sku, old, cents(billed * (load.price[sku] - old))) for sku, ordered, units in load.lines
                 if (billed := seed_over_ship.invoiced(units, ordered)) and load.price[sku] == wholesale_price(load.account, sku, day)
                 and (old := last_years_price(load.account, sku, day))]
        rng = keyed_rng(ASSESSMENT_SEED, STALE_FILE, load.drawn_on)
        deducted = load.shipped + timedelta(days=rng.randint(*seed_deductions.COMPLIANCE))
        if lines and load.chargeable() and deducted <= injection.LEDGER_END:
            may[window_year(day)].append((load, day, deducted, lines, rng))
    out = []
    for t, due in enumerate(stale_deductions(b)):
        for load, day, deducted, lines, rng in may[t]:
            if rng.random() >= due / len(may[t]):
                continue
            goal = cents(size(rng, DEDUCTED_AS[STALE_FILE], b))
            rng.shuffle(lines)
            mine = lines[:nearest([short for *_, short in lines], goal)]
            units = sum(seed_over_ship.invoiced(units, ordered) for sku, ordered, units in load.lines if sku in {x[0] for x in mine})
            out.append(Claim(load, None, STALE_FILE, units, sum(short for *_, short in mine) / CENTS, deducted, day,
                             tuple((sku, old) for sku, old, _ in mine)))
    return out


def po_prices(orders, lines, stale: Iterable[Claim]) -> list[float]:
    """The price on the retailer's own PO, one a line of `lines`: the list in effect, or last year's where its file is stale. What was
    invoiced stays on the line's other price, which a wrong tier or the brand's own stale file moves and this never does."""
    old = {(c.load.order_id, sku): price for c in stale for sku, price in c.old}
    placed = {o[0]: (o[1], date.fromisoformat(o[3])) for o in orders}
    return [old.get((order_id, sku)) or wholesale_price(placed[order_id][0], sku, placed[order_id][1]) for order_id, sku, *_ in lines]


def receipts(rows: list[tuple], claims: Iterable[Claim]) -> list[tuple]:
    """raw.retailer_receipt_lines with the damage and the miscounts on them. A line that shipped over keeps its units over and no reason."""
    wrong = {(c.load.shipment_id, c.sku): c for c in claims}
    return [(s, sku, units - wrong[s, sku].units, wrong[s, sku].reason) if (s, sku) in wrong else (s, sku, units, reason)
            for s, sku, units, reason in rows]


def happened(loads: Iterable[Load], claims: Iterable[Claim] = (), failed=(), fines=(), wrong=()) -> set[tuple[str, str]]:
    """{(order, type)} of what really went wrong, charged or not: the one list both bucket 3 and the partners' own errors keep off (owner queue
    20261223-2015). A row of the type there would read as the event's own charge. `claims` are every damage, miscount, stale PO and short-dated order drawn,
    `wrong` wrong_tiers' lines, `failed` shipments. Whatever was fined is real."""
    out = {(f.load.order_id, TYPE[f.reason]) for f in fines} | {(c.load.order_id, DEDUCTED_AS[c.reason]) for c in claims}
    out |= {(order_id, DEDUCTED_AS[WRONG_TIER]) for order_id, _ in wrong}
    for load in loads:
        out |= {(load.order_id, kind) for kind, real in (
            ("short_ship", bool(load.short())), ("late_otif", load.late > 0),
            ("label_pallet_asn", load.shipment_id in failed),
            ("overage", any(units > ordered for _, ordered, units in load.lines))) if real}
    return out


def event_types() -> set[str]:
    """The types happened() can name and this run charges for. In raw, a row of one may follow its event's day and not A7.19's calendar."""
    fee = OVERAGE_FEE_ON and seed_over_ship.active()
    return ({*TYPE.values(), *(kind for reason, kind in DEDUCTED_AS.items() if reason != SHORT_DATED or short_dating())}
            - (set() if fee else {DEDUCTED_AS[SLIP]}))


def own_errors(rng, orders, taken: set, used: dict, base: dict, b) -> list[tuple]:
    """[(order id, type, dollars, day)]: A4.32's bucket-1 dollars of each type but NOT_OWN and seed_deductions.EVENTS_ONLY, drawn as bucket 3 is. The error is the
    deduction, so no chance is drawn (owner queue 20261222-2300). It falls on no order in `taken`, where the thing charged for is real."""
    return seed_deductions.bucket_rows(rng, orders, taken, used, base, b, "b1", NOT_OWN) if injection.injecting() else []


def late_by(drawn_on: str) -> str:
    """Who made a load late, on the load's own draw (Load.drawn_on)."""
    return "carrier" if keyed_rng(ASSESSMENT_SEED, "who", drawn_on).random() < A604_CARRIER_LATE else "cinderhaven_staff"


def uncharged(channel: str, loads: Iterable[Load], fines: Iterable[Fine], claims: Iterable[Claim], failed=frozenset(), wrong: dict | None = None,
              placed: dict[str, date] | None = None) -> list[tuple]:
    """truth.uncharged_events' rows: what went wrong by LEDGER_END and drew no charge by then, each with the raw row that shows it (owner
    queue 20261223-1900). It cost nothing and nobody caught it, so it is no ledger row, and none is A6.09's `corrected`. A distributor sends
    no receipt, so its miscount is keyed to the line it counted, where raw shows nothing wrong. A carrier's uncharged damage is not here: it waits
    for A6.12's caught cost, with the charged, and so does a short-dated order (ruling 20261223-0130). `failed`, `wrong` and `placed` as notice_fines, wrong_tiers and overbills have them."""
    if not injection.injecting():
        return []
    out = []

    def event(kind, actor, day, table, **key):
        out.append((kind, actor, str(day), f"raw.{channel}_{table}", list(key), list(key.values()), 0))
    fined = {(f.reason, f.load.shipment_id) for f in fines}
    for load in loads:
        s = load.shipment_id
        if load.late > 0 and load.arrived and load.arrived <= injection.LEDGER_END and not fined & {(LATE, s), (LATE_FEE, s)}:
            event("late_shipment", late_by(load.drawn_on), load.arrived, "shipments", shipment_id=s)
        if s in failed and load.shipped <= injection.LEDGER_END and (NOTICE, s) not in fined:
            event("asn_error", "cinderhaven_staff", load.shipped, "shipments", shipment_id=s)
    paid_short = {(c.load.order_id, c.sku) for c in claims if c.reason == WRONG_TIER and c.amount}
    for c in claims:
        if c.reason == MISCOUNT and not c.amount:
            event(MISCOUNT, channel, c.occurred, "receipt_lines" if channel == "retailer" else "shipment_lines", shipment_id=c.load.shipment_id, sku=c.sku)
    for (order_id, sku), (right, keyed) in (wrong or {}).items():
        if keyed > right and (order_id, sku) not in paid_short:
            event("price_tier", BEHIND[WRONG_TIER], placed[order_id], "order_lines", order_id=order_id, sku=sku)
    return out


# ---------------------------------------------------------------- the errors behind them, for the last ledger step
#: both channels' fines an error stands behind, one a shipment, with the days the error and the charge turn on. A short load is the plant's
#: stockout and no error; Regional's late load is one like the others
FINES_SQL = """SELECT 'raw.{ch}_chargebacks', c.chargeback_id, c.reason, c.shipment_id, c.amount, s.ship_date, s.delivery_date, s.order_id
    FROM raw.{ch}_chargebacks c JOIN raw.{ch}_shipments s USING (shipment_id)
    WHERE c.reason IN ('late_delivery', 'late_fee', 'asn_fine') ORDER BY 2"""
DEDUCTIONS_SQL = """SELECT e.deduction_id, d.channel, e.actor, e.error_type, e.occurred_date, e.shipment_id, e.sku, d.order_id, d.amount
    FROM truth.deduction_errors e
    JOIN (SELECT deduction_id, 'retailer' AS channel, order_id, amount FROM raw.retailer_deductions
          UNION ALL SELECT deduction_id, 'distributor', order_id, amount FROM raw.distributor_deductions) d USING (deduction_id) ORDER BY 1, 4"""

#: the lines of each PO a stale file priced, with what finds the old ones among them
STALE_LINES_SQL = """SELECT d.deduction_id, l.sku, d.retailer_id, o.po_date, l.po_unit_price
    FROM truth.deduction_errors e JOIN raw.retailer_deductions d USING (deduction_id)
    JOIN raw.retailer_orders o ON o.order_id = d.order_id JOIN raw.retailer_order_lines l ON l.order_id = d.order_id
    WHERE e.error_type = 'stale_price_retailer_file' ORDER BY 1, 2"""


def check_days(fines: Iterable[Fine], claims: Iterable[Claim]) -> None:
    """Every charge about to be written, by the day its error carries: the window's shared rule (owner queue 20261223-1530)."""
    injection.check_charge_days("assessment", [*(f.load.shipped if f.reason == NOTICE else f.load.arrived for f in fines),
                                               *(c.occurred for c in claims if c.amount)])


def fine_error(reason: str, shipment_id: str, amount: float, shipped: date, arrived: date, *, name: str) -> Error:
    """The error behind one fine. `name` is its order's, in seed_deductions.order_names, which its draws are made on."""
    if reason == NOTICE:
        return Error(SHIP_NOTICE, shipped, "cinderhaven_staff", "asn_error", "shipment", shipment_id, amount, "label_pallet_asn",
                     "asn_label", "cinderhaven", drawn_on=name)
    # PROVISIONAL: the 45 days are borrowed from A6.10's ASN/label class. The row names no lag for a late fine (owner queue 20261223-1456)
    return Error(LATE_LOAD, arrived, late_by(name), "late_shipment", "shipment", shipment_id, amount,
                 "late_otif", "asn_label", "cinderhaven", drawn_on=name)


def deduction_error(deduction_id: str, channel: str, actor: str, reason: str, occurred: date, shipment_id, sku, order_id: str,
                    amount: float, old: Iterable[str] = (), *, key: str) -> Named:
    """The error behind one deduction. `key` is its key in seed_deductions.deduction_keys, which every one of them is drawn on."""
    rows = [Consequence(f"raw.{channel}_deductions", {"deduction_id": deduction_id}, amount)]
    if reason == WRONG_TIER:
        rows.append(Consequence(f"raw.{channel}_order_lines", {"order_id": order_id, "sku": sku}))
        return Named(Error(WRONG_TIER, occurred, actor, "price_tier", "order_line", f"{order_id}|{sku}", amount, DEDUCTED_AS[WRONG_TIER], "pricing",
                     "cinderhaven", drawn_on=key), tuple(rows))
    if reason == STALE_FILE:       # one PO, one error, whatever its lines: A3.21 counts deductions, and the retailer takes one a PO
        rows += [Consequence("raw.retailer_order_lines", {"order_id": order_id, "sku": s}) for s in old]
        return Named(Error(STALE_FILE, occurred, actor, STALE_FILE, "retailer_order", order_id, amount, DEDUCTED_AS[STALE_FILE], "pricing",
                           "cinderhaven", drawn_on=key), tuple(rows))
    if reason == MISCOUNT and channel == "retailer":
        rows.append(Consequence("raw.retailer_receipt_lines", {"shipment_id": shipment_id, "sku": sku}))
    kind = seed_trade_claims.KIND if reason in seed_trade_claims.REASONS else reason       # a trade claim says what went wrong, not its type
    return Named(Error(PARTNER, occurred, actor, reason, "deduction", deduction_id, amount, kind, "duplicate_deduction",
                 "cinderhaven", drawn_on=key), tuple(rows))


def by_error(rows: Iterable[tuple], bundle) -> list[tuple]:
    """DEDUCTIONS_SQL's rows with what each error cost. A trade claim's errors share its row, and one at the wrong rate cost its excess
    alone (seed_trade_claims.parts); any other error cost its whole deduction."""
    over, found = seed_trade_claims.overbilled(bundle), defaultdict(list)
    for r in rows:
        if r[3] in seed_trade_claims.REASONS:
            found[r[0]].append(r[3])
    return [(*r[:-1], seed_trade_claims.parts(float(r[-1]), found[r[0]], over)[r[3]]) if r[0] in found else r for r in rows]


def errors(cur) -> list[Named]:
    """Every error this module's charges answer to, with its rows in raw, in a fixed order. An event nobody charged is not here: it
    cost nothing, and `uncharged` lists it. Nor is damage: A6.12 has no caught cost for goods
    that are lost either way, and the frame refuses it (owner queue 20261223-0130); a short-dated order waits with it. Nor is an overage fee: it is one more cost of the load that shipped over, which
    seed_over_ship names. Hold the result; never print it."""
    if not injection.injecting():
        return []
    out = []
    for channel in ("retailer", "distributor"):
        names = seed_deductions.read_names(cur, channel)
        cur.execute(FINES_SQL.format(ch=channel))
        for table, i, reason, shipment_id, amount, shipped, arrived, order_id in cur.fetchall():
            out.append(Named(fine_error(reason, shipment_id, float(amount), shipped, arrived, name=names[order_id]),
                             (Consequence(table, {"chargeback_id": i}, float(amount)),)))
    cur.execute(DEDUCTIONS_SQL)
    deductions, old = by_error(cur.fetchall(), realism_bundle.load()), defaultdict(list)
    cur.execute(STALE_LINES_SQL)
    for i, sku, account, day, price in cur.fetchall():
        if float(price) < wholesale_price(account, sku, day):
            old[i].append(sku)
    keys = seed_deductions.read_keys(cur, "retailer") | seed_deductions.read_keys(cur, "distributor")
    return out + [deduction_error(*row[:-1], float(row[-1]), old[row[0]], key=keys[row[0]]) for row in deductions if row[3] not in (DAMAGE, SLIP, SHORT_DATED, seed_case_pack.STREAM)]


def named(stream: str):
    """The last ledger step's reader of one of STREAMS."""
    def read(conn) -> list[Named]:
        with conn.cursor() as cur:
            return [n for n in errors(cur) if n.error.stream == stream]
    return read
