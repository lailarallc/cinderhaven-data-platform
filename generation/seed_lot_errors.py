"""Co-packer lot errors: a lot the co-packer labelled wrong (plan U11, slice 13; A6.04, A5.22, A5.30, A6.22, A10.17).

A6.04 gives a co-packer two errors. The label misprint, 0.5% of lots, is built here. The lot out of specification (A5.23's 2% of lots on hold) is not:
no row says what a rework costs or how long it takes, how the releases fall in their five days, or who pays for a lot that is destroyed
(DECISIONS 2026-12-24, for the owner).

SWITCHED OFF (LOT_ERRORS_ON). Off, nothing here draws, writes or prints.

- **The lots.** Costing makes the lots after the orders are written, and a charge has to be written with the orders. So once the plant's calendar is
  settled, `settle` walks the co-packed sizes with costing's own production walk (seed_costing.simulate) on the same orders, and draws which lots are
  misprinted. Costing then checks that it made those lots and filled those lines from them (`check`), or the build stops.
- **The charge.** A wholesale line with any unit from a misprinted lot may be charged as a label fault: the setup errors' chance (A6.22's label_fault)
  and amount (A10.17's), on the line's own stream. It is a `label_fine`, as theirs is, and names no attribute, for the partner's file is right.
  A line already charged for a setup error is not charged twice. A small shop, the own site and Amazon charge for no label.
- **The record.** truth.lot_errors holds every misprinted lot, charged or not. A charged lot is one error of the ledger, the supplier's.

The walk takes every size: seed_assessment's short-dated orders (slice 6b, off too) read what each line was filled from (`filled`). A misprint is
drawn on the co-packed lots alone, each on its own stream, so the other sizes move none.

A lot is known by its size, the day its run was scheduled and why: costing numbers the lots, and U11's corruption pass swaps the days of some.
What lot expiry will deal again when it lands: which lot each line leaves from, so which lines are charged and for how much. A run keeps its draw
unless lot expiry moves the day it is scheduled.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date

import psycopg2

import seed_assessment
import seed_error_injection as injection
import seed_over_ship
import seed_plant_stockouts as plant
from seed_config import ALL_PRODUCTS, DATABASE_URL, keyed_rng
from seed_error_injection import Consequence, Error, Named
from seed_ladder import CENTS, cents
from truth_writer import link_truth, populate_truth

LOT_ERRORS_ON = False
STREAM = "label_misprint"
LOT_ERROR_SEED = 1220                     # a lot's own stream, and a line's: this seed and what it is
A604_MISPRINT = 0.005                     # A6.04: of lots, labelled wrong by the co-packer
CHARGE_TYPE = seed_assessment.TYPE[seed_assessment.NOTICE]      # label_pallet_asn, A4.05's type
COLUMNS = ("sku", "scheduled_date", "run_reason", "completed_date", "supplier_id", "error_type")
LINE_OF = {p["sku"]: p["product_line"] for p in ALL_PRODUCTS if p["mode"] == "co"}      # the co-packed sizes
EVERY = {p["sku"]: p for p in ALL_PRODUCTS}


@dataclass(frozen=True, order=True)
class Lot:
    completed: date                       # the day it was labelled: the error's day
    sku: str
    scheduled: date
    reason: str


@dataclass(frozen=True)
class Charge:
    """One line's label charge, shaped as seed_item_setup.Charge is."""
    account: str
    sku: str
    month: str
    amount: float
    order_id: str
    shipment_id: str
    field: None = None                    # no attribute of the partner's file was wrong


@dataclass(frozen=True)
class Walked:
    """The lots and what they filled: {lot: units}, {(channel, order, size, lot): units} on the wholesale lines, and {lot: (made, expires)}."""
    lots: dict
    lines: dict
    dates: dict = field(default_factory=dict)


#: the run's own, fixed by settle(): the walk, the misprinted lots, {(order, size): the first of them it was filled from}
_WALKED: Walked | None = None
_WRONG: tuple[Lot, ...] = ()
_FROM: dict[tuple[str, str], Lot] = {}
_CHARGED: dict[tuple[str, str], Lot] = {}      # {(shipment, size): its lot}, each line charged


def active() -> bool:
    return LOT_ERRORS_ON and injection.injecting()


def walking() -> bool:
    """Whether anything in this run reads the lots before costing makes them."""
    return active() or seed_assessment.short_dating()


# ---------------------------------------------------------------- the lots
def of(runs: Iterable, lots: Iterable, issues: Iterable) -> Walked:
    """simulate()'s runs, lots and issues as a Walked."""
    run = {r[0]: Lot(r[4], r[1], r[3], r[6]) for r in runs}
    named = {code: run[rid] for code, _sku, rid, *_ in lots}
    units = {named[code]: made for code, *_, made in lots}
    if len(units) < len(named):
        raise RuntimeError("two lots share a size, a schedule day and a reason: they would draw the same error")
    lines: Counter = Counter()
    for code, sku, sale, n in issues:
        if sale["channel"] in plant.WHOLESALE:
            lines[sale["channel"], sale["order_id"], sku, named[code]] += n
    return Walked(units, dict(lines), {named[code]: (made_on, expires) for code, _sku, _rid, made_on, expires, _made in lots})


def walk(sales: dict, scan_weeks, slug: list, hold=None) -> Walked:
    """Costing's production walk of every size, before costing runs: `sales` are the orders as they stand, and the calendar is settled. `hold`:
    seed_plant_hold's, whose late runs and whose runs ordered before it costing walks too."""
    import seed_costing                   # deferred: it checks its walk against this module's
    from seed_config import A529_MIN_RUN_UNITS
    kept = {sku: [x for x in rows if not (x["channel"] in plant.WHOLESALE and plant.out(sku, x["sold_on"], x["order_id"]))]
            for sku, rows in sales.items()}
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for rows in kept.values() for x in rows))
    mine = {sku: {"product_line": EVERY[sku]["product_line"]} for sku in kept if kept[sku]}
    dark = {sku: {w for w in weeks if plant.out(sku, w)} for sku in mine}
    runs, lots, _balances, _snaps, issues = seed_costing.simulate(
        mine, {}, {sku: kept[sku] for sku in mine}, dark, slug, {sku: A529_MIN_RUN_UNITS[EVERY[sku]["mode"]] for sku in mine},
        hold and hold.slip, weeks, replay=hold and hold.replay, over=seed_over_ship.walk())
    return of(runs, lots, issues)


def misprinted(lots: Iterable[Lot]) -> tuple[Lot, ...]:
    """The co-packed lots labelled wrong, oldest first, each on its own stream. None is labelled after the ledger's last day."""
    return tuple(x for x in sorted(lots) if x.sku in LINE_OF and x.completed <= injection.LEDGER_END
                 and keyed_rng(LOT_ERROR_SEED, x.sku, x.scheduled, x.reason).random() < A604_MISPRINT)


def settle(sales: dict, scan_weeks, slug: list, hold=None) -> None:
    """Fix the run's lots, the misprinted ones and the lines they fill. Nothing while both switches are off."""
    global _WALKED, _WRONG, _FROM, _CHARGED
    if not walking():
        return
    if seed_assessment.short_dating():
        seed_assessment.short_dated_chance()          # refused here, before any order is written, while nobody has set one
    _WALKED, _CHARGED = walk(sales, scan_weeks, slug, hold), {}
    _WRONG = misprinted(_WALKED.lots) if active() else ()
    _FROM = {(order, sku): lot for (_channel, order, sku, lot) in sorted(_WALKED.lines, key=lambda k: k[-1], reverse=True) if lot in _WRONG}


def _settled() -> Walked:
    if _WALKED is None:
        raise RuntimeError("the lots are not settled: seed_all.py runs seed_plant_calendar before the orders")
    return _WALKED


def filled() -> dict[tuple[str, str], list[tuple[date, date, int]]]:
    """{(order, size): [(made, expires, units)]} of each wholesale line's lots, for seed_assessment.short_dated; nothing while no one reads it."""
    out = defaultdict(list)
    if seed_assessment.short_dating():
        for (_channel, order, sku, lot), units in _settled().lines.items():
            out[order, sku].append((*_settled().dates[lot], units))
    return dict(out)


def check(runs: Iterable, lots: Iterable, issues: Iterable) -> None:
    """Stop the run unless costing made the lots the errors were drawn on, and filled the same lines from them. It names no lot and no count."""
    if walking() and of(runs, lots, issues) != _settled():
        raise RuntimeError("costing's lots are not the ones the lot errors and the short-dated orders were drawn on")


# ---------------------------------------------------------------- the charges
def charges(loads: Iterable[seed_assessment.Load], already: set[tuple[str, str]], b) -> list[Charge]:
    """The label charges on the lines a misprinted lot filled. `already`: the (shipment, size) a setup error was charged on."""
    if not active():
        return []
    _settled()
    out = []
    for load in loads:
        for sku, _units in load.sent() if load.chargeable() else ():
            lot = _FROM.get((load.order_id, sku))
            if lot is None or (load.shipment_id, sku) in already:
                continue
            rng = keyed_rng(LOT_ERROR_SEED, CHARGE_TYPE, load.shipment_id, sku)
            if rng.random() < seed_assessment.chance("label_fault", load.account):
                out.append(Charge(load.account, sku, str(load.arrived.replace(day=1)),
                                  cents(seed_assessment.size(rng, CHARGE_TYPE, b)) / CENTS, load.order_id, load.shipment_id))
                _CHARGED[load.shipment_id, sku] = lot
    injection.check_charge_days(STREAM, (_CHARGED[c.shipment_id, c.sku].completed for c in out))
    return out


def beside(setups: list, misprints: list[Charge]) -> list:
    """Every label charge in one list. raw numbers them as they come, so a misprint's sit among the setups', in shipment order."""
    return sorted(setups + misprints, key=lambda c: (c.shipment_id, c.sku)) if misprints else setups


def happened(loads: Iterable[seed_assessment.Load]) -> set[tuple[str, str]]:
    """{(order, type)} of the loads that carried a misprinted lot, charged or not, for seed_assessment.happened's list."""
    return {(load.order_id, CHARGE_TYPE) for load in loads for sku, _ in load.sent() if (load.order_id, sku) in _FROM} if active() else set()


def charged() -> set[tuple[str, str]]:
    """The (shipment, size) of the label charges that are a misprint's, so no setup error is looked for behind them."""
    return set(_CHARGED) if active() else set()


# ---------------------------------------------------------------- the record
def supplier(sku: str) -> str:
    import seed_costing
    return seed_costing.COPACKER_ID[seed_costing.A530_COPACKER_OF_LINE[LINE_OF[sku]]]


def entity(lot: Lot) -> str:
    return f"{lot.sku}|{lot.scheduled}|{lot.reason}"


def errors(rows: Iterable[tuple[str, int, str, str, float]]) -> list[Named]:
    """One error a charged lot, from raw's label charges [(table, chargeback id, shipment, size, dollars)]: its cost is what its lines were charged."""
    by_lot = defaultdict(list)
    for table, i, shipment, sku, amount in rows:
        if lot := _CHARGED.get((shipment, sku)):
            by_lot[lot].append(Consequence(table, {"chargeback_id": i}, float(amount)))
    if sum(map(len, by_lot.values())) != len(_CHARGED):
        raise RuntimeError("the label charges in raw are not the ones the misprinted lots drew")
    return [Named(Error(stream=STREAM, occurred=lot.completed, actor="supplier", actor_detail=supplier(lot.sku), error_type=STREAM, entity_type="lot",
                        entity_id=entity(lot), cost=sum(cents(c.amount) for c in mine) / CENTS, deduction_type=CHARGE_TYPE, lag="asn_label",
                        cost_borne_by="cinderhaven", control="none"), tuple(mine)) for lot, mine in sorted(by_lot.items())]


def named(conn) -> list[Named]:
    """This stream's errors for the last ledger step; none while the switch is off."""
    if not active():
        return []
    _settled()
    rows = []
    with conn.cursor() as cur:
        for channel in ("retailer", "distributor"):
            table = f"raw.{channel}_chargebacks"
            cur.execute(f"SELECT chargeback_id, shipment_id, sku, amount FROM {table} WHERE reason = 'label_fine' ORDER BY 1")
            rows += [(table, *r) for r in cur.fetchall()]
    return errors(rows)


def record(conn, ids: Sequence[tuple[Named, int]]) -> None:
    if ids:
        link_truth(conn, "lot_errors", ("sku", "scheduled_date", "run_reason"), "injection_id",
                   [(sku, date.fromisoformat(day), why, i) for n, i in ids for sku, day, why in [n.error.entity_id.split("|")]])


def main():
    """truth.lot_errors: every misprinted lot, charged or not."""
    if not active():
        return
    _settled()
    conn = psycopg2.connect(DATABASE_URL)
    with conn:
        populate_truth(conn, "lot_errors", COLUMNS, [(x.sku, x.scheduled, x.reason, x.completed, supplier(x.sku), STREAM) for x in _WRONG])
    conn.close()
    print("Lot errors recorded.")         # never how many: an aggregate of truth is truth (DECISIONS 2026-11-09)


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
