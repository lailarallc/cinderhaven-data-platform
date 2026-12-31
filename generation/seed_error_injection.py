"""The injection frame (plan U11, R7a): the one way an injected error reaches the world.

A stream (short ships, chargebacks, pricing, a disaster) decides which errors happen and writes their consequences in its
own tables. This module decides what becomes of each one, and writes the record. Only seed_error_ledger.py, the last ledger step,
calls it, once, for every stream together: A6.07 is a share of the whole ledger. It stays off until U11's last stream is in (LEDGER_ON).

    fates = draw(errors)                     # what became of each error; nothing is written
    ... each stream whose fate decides what raw holds writes its rows ...
    ids = write(conn, planted)               # [(error, fate, [Consequence, ...]), ...]; the caller commits

`write` adds the truth.injection_ledger row, the raw.error_events row of an error somebody found, and one
truth.injection_consequences row for each raw row the error caused.

What a fate may be:
- never found (A6.07): `undetected`, full cost, no raw.error_events row.
- found and corrected before it cost anything (A6.09): it costs A6.12's share, the labor of catching it, and that is the
  amount on its raw.error_events row. Its other consequences are all $0. expected_cost is then the caught cost already:
  Phase 4's mart must not multiply it by cost_if_caught again.
- found after it cost something: full cost. While some of it falls after the window (`not_in_raw`) the company does not know it, so its
  raw.error_events row is still open: no resolution, and the dollars raw already holds, or none at all rather than 0.00.
  A stream may replace the resolution with a dispute's or a write-off.
- not found yet when the window ends: no date, no resolution, `never_detected` false. A6.07 counts it nowhere.

Rates are the registry's rows, typed in seed_config or read from the vendored bundle. Each error draws on its own stream,
keyed by the stream's name and its own identity, so a new stream moves no other's draws.

STREAMS names the item-setup errors (slice 6a), U9's stale price-file entries, which seed_retailer writes itself, the lines
that shipped over (slice 5, none while its own switch is off), and what partners charged for in seed_assessment (slice 6a). An error nobody can catch before it costs something is never
`corrected`: an item-setup error, whose first sign is its first charge; goods already shipped over; and a partner's own error,
whose first sign is the deduction.
"""
from __future__ import annotations

import os
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache
from math import exp, log, sumprod
from statistics import NormalDist

from psycopg2 import sql
from psycopg2.extras import execute_values

import realism_bundle
import shelf_plan
from seed_config import (
    A214_MIX, A601_LAUNCH_DEFECTS, A601_PERSISTENCE, A607_NEVER_DETECTED, A609_RESOLUTION, A610_LAG_DAYS, A612_CAUGHT,
    A617_RECURS_WITHIN_DAYS, A619_FACTOR, A619_KEYED_PRICE, A619_KEYED_QUANTITY, A630_DETECTED_BY, DEFECT_RECURRENCE_RATE,
    A616_CARRY, INJECTION_SEED, ITEM_SETUP_SEED, WINDOW_END, WINDOW_START, keyed_rng, worst_kept,
)
from seed_ladder import CENTS, PERCENT, SHARE_ACCOUNT, cents
from truth_writer import populate_truth

#: The streams that plant errors, by name. A later slice adds its stream's name here in the commit that plants it.
STREAMS: tuple[str, ...] = ("item_setup", "stale_price_own_file", "over_ship", "late_load", "ship_notice", "partner_deduction", "wrong_tier",
                            "stale_price_retailer_file", "card_dispute", "price_inversion", "case_pack_keystroke", "label_misprint")
#: The one stream whose errors may date from before the window: a setup made in 2022 can still be wrong inside it.
PRE_WINDOW_STREAM = "item_setup"
#: Streams whose every error has already cost what raw shows: a wrong setup is first seen by its charge, and A5.13 counts lines that
#: shipped over (slice 5's stream, kept cases and returned loads alike). seed_assessment names a late load, a ship notice and a wrong tier
#: only where the partner already charged for it; one caught in time has no charge, and those are owed as `corrected` rows. Disaster 2 is found when
#: the shop calls, after its order, and disaster 1 when its four days are over. A misprinted lot is named only where a partner charged for it
COSTS_FIRST = (PRE_WINDOW_STREAM, "over_ship", "late_load", "ship_notice", "wrong_tier", "price_inversion", "case_pack_keystroke",
               "label_misprint")
#: The last ledger step. On since 2026-12-31: every U11 stream names its errors, and A6.07 is solved over the whole ledger or not at all (DECISIONS 2026-12-23)
LEDGER_ON = True

#: seed_all.py names the world it builds in this variable: a generator in a process of its own reads it too.
WORLD_VAR = "CINDERHAVEN_WORLD"

#: 2025-12-31, the one end every stream reads (owner queue 20261223-1530). No injected error has a later error day and no charge is written
#: for an event after it (`check_charge_days`); what is not found by it is not found yet. The window's two January days carry orders,
#: shipments and receipts, and no injected error
LEDGER_END = date(WINDOW_END.year, 1, 1) - timedelta(days=1)
#: Every error draws all of these, in this order, whatever its fate: add a draw at the end.
DRAWS = ("hidden", "corrected", "lag", "control", "finder", "recurs", "recurs_day")
SEARCH_STEPS = 40                        # halvings: the shares hold to 1 in 10^12
HALF = 0.5
STEEPEST = 8                             # past this, no curve makes two such shares

ACTORS = ("cinderhaven_staff", "retailer", "distributor", "carrier", "dtc_customer", "system", "supplier")
#: A4.02's buckets: the partner's own mistakes, which only checking the deduction can catch, and what sits outside them.
PARTNER_ERRORS = ("retailer", "distributor")
OUTSIDE_BUCKETS = ("dtc_customer",)
NOT_CORRECTED = ("corrected_after_consequence", "disputed_won", "disputed_partial", "disputed_lost", "written_off", None)

#: A6.12's ratio for each control and the errors it catches. `none` catches nothing, so it saves nothing.
CAUGHT_BY = {
    "price_book_governance": "pricing_at_order",
    "three_way_match": "pricing_at_invoice",
    "edi_reconciliation": "asn_pre_ship",
    "item_setup_preflight": "item_setup_pre_launch",
    "deduction_validation": "duplicate_deduction",
}
#: catching these costs a dispute's labor and nothing else (owner queue 20261223-0130). Goods damaged or spoiled are lost either way
LABOR_ONLY = (("overage", "po_acknowledgment"), ("overage", "receiving_audit"), ("late_otif", "po_acknowledgment"),
              ("receiving_miscount", "receiving_audit"))
NOTHING_SAVED = 1.0
TOO_MANY_FOUND = ("A6.07 cannot hold on this batch: the errors always found carry too much of it for the rest to hide the row's "
                  "share. Bring it to the owner queue; never move A6.07, a cost or the batch.")
TOO_MUCH_HIDDEN = ("A6.07 cannot hold on this batch: the errors always hidden pass the row's share on their own, by count or by dollars. "
                   "Bring it to the owner queue; never move A6.07, a cost or the batch.")


@dataclass(frozen=True)
class Error:
    stream: str
    occurred: date
    actor: str
    error_type: str
    entity_type: str
    entity_id: str
    cost: float                          # dollars, if nobody catches it: what its consequences in raw add up to
    deduction_type: str                  # its row in A6.26's map: which control could have stopped it
    lag: str                             # its row in A6.10: how long it takes to be found
    cost_borne_by: str                   # cinderhaven or partner: whom it costs (A6.08)
    actor_detail: str | None = None
    magnitude: float | None = None
    control: str | None = None           # when the event itself names its control; drawn otherwise
    always_found: date | None = None     # the day it is found, when that is no draw: it is never hidden
    always_hidden: bool = False          # nobody ever finds it, and that is no draw
    recurrence_of: int | None = None     # the ledger id of the defect this one repeats (A6.17)
    announced: bool = False              # it could not go unfound: a notice arrives. In the ledger, outside A6.07's shares (owner, 2026-12-24)
    drawn_on: str | None = None          # what the entity is, where its id is only its place among the others: the draws are keyed on this


@dataclass(frozen=True)
class Fate:
    never_detected: bool
    detected: date | None
    detected_by: str | None
    resolution: str | None
    preventable_by: str
    cost_if_caught: float
    benchmark_detection_rate: float
    recurs_on: date | None               # A6.17: the day the same defect strikes again, for the stream to plant


@dataclass(frozen=True)
class Consequence:
    """One raw row an error caused or changed: the table, the key that finds the row, and the dollars it carries."""
    table: str
    key: dict = field(hash=False)
    amount: float = 0.0
    prior_value: str | None = None       # N26: what the row said before it was restated, and when
    restated_date: date | None = None
    not_in_raw: str | None = None        # why no raw row holds the dollars yet: they fall after the window. The key still finds a row


@dataclass(frozen=True)
class Named:
    """An error a stream has named, before anyone knows its fate, and the rows it has already caused in raw."""
    error: Error
    consequences: tuple[Consequence, ...] = ()


def injecting() -> bool:
    """False in the pre-injection world, where no stream plants anything."""
    return os.environ.get(WORLD_VAR, "final") != "pre_injection"


@cache
def floors(name: str):
    """A constant of the vendored floor generator, read once."""
    return realism_bundle.load().constant("group10_floors", name)


def dispute_labor(deduction_type: str) -> float:
    """The labor of one dispute over the type's mean deduction: A4.12's hours at A9.05's loaded rate, over A10.17's mean. A
    READING of A6.12 (owner queue 20261223-0130, for owner review): catching the error takes the time disputing it does.
    Only for a type whose catch costs labor and nothing else. Computed, never typed, and held to A6.12's own floor and to 1."""
    b = realism_bundle.load()
    ratio = (b.constant("group9_ledger", "DISPUTE_HOURS") * b.constant("group11_compliance", "LOADED_HOURLY")
             / floors("A1017_MEAN")[deduction_type])
    if not min(A612_CAUGHT.values()) <= ratio <= NOTHING_SAVED:
        raise ValueError(f"the labor of one dispute is no cost_if_caught for a {deduction_type} error: it is outside A6.12's floor and 1")
    return ratio


def caught_ratio(control: str, deduction_type: str, lag: str) -> float:
    """A6.12's cost when caught over cost when not, or a refusal where no row registers one."""
    if control == "none":
        return NOTHING_SAVED
    if control in CAUGHT_BY:
        return A612_CAUGHT[CAUGHT_BY[control]]
    if control == "po_acknowledgment" and lag == "uom_keying":
        return A612_CAUGHT["uom_at_acknowledgment"]
    if control == "po_acknowledgment" and deduction_type == "short_ship":
        return A612_CAUGHT["short_ship_at_allocation"]
    if (deduction_type, control) in LABOR_ONLY:
        return dispute_labor(deduction_type)
    raise ValueError(f"A6.12 registers no cost_if_caught for {control} on a {deduction_type} error")


def can_be_caught_first(error: Error) -> bool:
    """A6.09's `corrected` needs an error found before it costs anything. A partner's own error, an item setup and goods that
    shipped over cannot be (ruled 2026-12-23)."""
    return error.actor not in PARTNER_ERRORS and error.stream not in COSTS_FIRST and not error.announced


def benchmark(control: str) -> float:
    """A6.13: how often a well-run company's control catches it."""
    return floors("F_ACHIEVABLE") if control == "deduction_validation" else floors("A613_RATE")[control]


def controls(error: Error) -> dict[str, float]:
    """The controls that could have stopped this error, weighted: the event's own, or A4.02's bucket and A6.26's map."""
    if error.control:
        return {error.control: 1}
    if error.actor in OUTSIDE_BUCKETS:
        return {"none": 1}
    if error.actor in PARTNER_ERRORS:
        return {"deduction_validation": 1}
    return floors("A626_MAP")[error.deduction_type]


def pick(weights: dict, u: float):
    """The key `u` (0 to 1) lands on, each as wide as its weight."""
    left = u * sum(weights.values())
    for key, weight in weights.items():
        left -= weight
        if left < 0:
            return key
    return key


def lag_spread() -> float:
    """The log-normal spread of a detection lag. A6.10 registers medians and no spread; this is the one A6.01 implies,
    the only registered spread of how long an error lasts."""
    median, beyond_a_year = A601_PERSISTENCE
    year = (WINDOW_START.replace(year=WINDOW_START.year + 1) - WINDOW_START).days
    return log(year / median) / NormalDist().inv_cdf(1 - beyond_a_year / PERCENT)


def lag_days(kind: str, u: float) -> int:
    return round(A610_LAG_DAYS[kind] * exp(lag_spread() * NormalDist().inv_cdf(u or sys.float_info.epsilon)))


def found_by_the_end(error: Error) -> float:
    """The chance that an error somebody will find is found inside the window."""
    if error.always_found:
        return float(error.always_found <= LEDGER_END)
    left = (LEDGER_END - error.occurred).days + HALF     # a lag is rounded to the day
    return NormalDist().cdf(log(left / A610_LAG_DAYS[error.lag]) / lag_spread())


def hidden_chances(errors: Sequence[Error]) -> list[float]:
    """Each error's chance of never being found: min(1, a x cost^-b), the small ones likelier.

    A6.07 fixes two shares of the errors it counts, 30% of them and 20% of their dollars, and a and b are the one pair
    that expects both. An error not found yet at the window's end is in neither share, so it is left out at its own
    chance of that. Two kinds take no chance from the solve, and count in both shares: an error always hidden (`always_hidden`)
    at one, an error always found on its day (`always_found`) at zero. a and b are solved on the rest, which make room for them.
    A batch whose costs are too alike cannot expect both, and is refused: draw it with others.

    An announced error is in neither share and is never hidden: a lost card dispute arrives as the bank's notice, so it could not
    go unfound (owner, 2026-12-24). The solve is the same with it or without it."""
    if any(e.announced for e in errors):
        could = iter(hidden_chances([e for e in errors if not e.announced]))
        return [0.0 if e.announced else next(could) for e in errors]
    if not errors:
        return []
    count_share, dollar_share = (s / PERCENT for s in A607_NEVER_DETECTED)
    corrected, after = A609_RESOLUTION["corrected"], A609_RESOLUTION["corrected_after_consequence"]
    order = sorted(range(len(errors)), key=lambda i: errors[i].cost)
    costs = [errors[i].cost for i in order]
    found = [found_by_the_end(errors[i]) for i in order]
    known = []                           # the dollars each carries if it is found: less when corrected in time
    for i, seen in zip(order, found):
        e, weights = errors[i], controls(errors[i])
        caught = sum(w * caught_ratio(c, e.deduction_type, e.lag) for c, w in weights.items()) / sum(weights.values())
        known.append(e.cost * seen * ((corrected * caught + after) / (corrected + after) if can_be_caught_first(e) else 1))
    # lost = share x (lost + known), with p each error's chance, is a straight line in the chances: sum(p x weight) = goal
    weight = [1 - count_share + count_share * f for f in found]
    goal = count_share * sum(found)
    dollar_weight = [(1 - dollar_share) * c + dollar_share * k for c, k in zip(costs, known)]
    dollar_goal = dollar_share * sum(known)
    # both goals are over every error; the chances are the rest's
    fixed = {i: float(e.always_hidden) for i, e in enumerate(errors) if e.always_hidden or e.always_found}
    some_found = any(e.always_found for e in errors)
    if fixed:
        hidden = [k for k, i in enumerate(order) if fixed.get(i)]
        goal -= sum(weight[k] for k in hidden)
        dollar_goal -= sum(dollar_weight[k] for k in hidden)
        if hidden and (goal <= 0 or dollar_goal <= 0):
            raise ValueError(TOO_MUCH_HIDDEN)
        free = [k for k, i in enumerate(order) if i not in fixed]
        order, costs, weight, dollar_weight = ([v[k] for k in free] for v in (order, costs, weight, dollar_weight))
        if not goal:
            return [0.0] * len(errors)
        if goal >= sum(weight):
            raise ValueError(TOO_MANY_FOUND)

    def at(b):
        """The chances for one b, with a set so that the count share holds. The cheapest `certain` errors are at 1."""
        shape = [(c / costs[0]) ** -b for c in costs]
        certain = 0
        while True:
            a = (goal - sum(weight[:certain])) / sumprod(weight[certain:], shape[certain:])
            if a * shape[certain] <= 1:
                return [1.0] * certain + [a * s for s in shape[certain:]]
            certain += sum(a * s > 1 for s in shape[certain:])

    def too_dear(b):
        return sumprod(at(b), dollar_weight) > dollar_goal

    low, high = 0.0, 1.0
    while too_dear(high) or not too_dear(low):
        if some_found and not too_dear(low):
            raise ValueError(TOO_MANY_FOUND)
        if high > STEEPEST or not too_dear(low):
            raise ValueError(f"A6.07 cannot hold on these {len(errors)} errors: their costs are too alike for the hidden "
                             "ones to carry so few of the dollars. Draw them in one batch with other errors.")
        low, high = high, high + high
    for _ in range(SEARCH_STEPS):
        b = (low + high) * HALF
        low, high = (b, high) if too_dear(b) else (low, b)
    chances = dict(zip(order, at(high)))
    return [fixed[i] if i in fixed else chances[i] for i in range(len(errors))]


def undetected(errors: Sequence[Error], fates: Sequence[Fate]) -> tuple[float, float]:
    """(the share never found of the errors that could go unfound, which is A6.07's; the same count over the whole ledger). A print of
    one shows the other (owner, 2026-12-24)."""
    hidden = sum(f.never_detected for f in fates)
    return hidden / sum(not e.announced for e in errors), hidden / len(errors)


def draw(errors: Sequence[Error]) -> list[Fate]:
    """What becomes of each error, in order. Writes nothing. An error keeps its own draws whatever else is in the batch;
    only its chance of staying hidden depends on the others (hidden_chances). A partner's own error is drawn on what its deduction is
    (seed_deductions.deduction_keys): on its id, one more deduction would redraw what becomes of every later one."""
    for e in errors:
        check_error(e)
    keys = [(e.stream, e.error_type, e.entity_type, e.drawn_on or e.entity_id, e.occurred) for e in errors]
    if len(set(keys)) < len(keys):
        raise ValueError("two errors of one stream share a type, an entity and a day: they would draw the same fate")
    return [fate(e, chance, keyed_rng(INJECTION_SEED, *key)) for e, chance, key in zip(errors, hidden_chances(errors), keys)]


def check_charge_days(stream: str, event_days: Iterable[date]) -> None:
    """The window's rule for a charge: refuse one written for an event after LEDGER_END. Every stream that writes a charge in raw calls it
    with each charge's event day, the day its error carries, never the day the charge is posted. It names no day and no count."""
    if any(day > LEDGER_END for day in event_days):
        raise ValueError(f"{stream}: a charge is written for an event after the ledger's last day")


def check_error(e: Error) -> None:
    if e.stream not in STREAMS:
        raise ValueError(f"{e.stream} is not in STREAMS: name the stream there first")
    if e.actor not in ACTORS or e.cost_borne_by not in ("cinderhaven", "partner") or e.lag not in A610_LAG_DAYS:
        raise ValueError(f"{e.stream}: unknown actor, cost bearer or lag ({e.actor}, {e.cost_borne_by}, {e.lag})")
    if not (WINDOW_START <= e.occurred or e.stream == PRE_WINDOW_STREAM) or e.occurred > LEDGER_END:
        raise ValueError(f"{e.stream}: an error on {e.occurred} is outside the window")
    if e.always_found and e.always_found < e.occurred:
        raise ValueError(f"{e.stream}: an error on {e.occurred} cannot be found on {e.always_found}")
    if e.always_found and e.always_hidden:
        raise ValueError(f"{e.stream}: an error cannot be always found and always hidden")
    if e.announced and not e.always_found:
        raise ValueError(f"{e.stream}: an announced error is found on the day of its notice")
    if e.entity_type == "deduction" and not e.drawn_on:
        raise ValueError(f"{e.stream}: an error on a deduction is drawn on its key, never on its id")
    if cents(e.cost) <= 0:
        raise ValueError(f"{e.stream}: an error that costs nothing has no consequence to record")


def fate(e: Error, hidden_chance: float, rng) -> Fate:
    u = {name: rng.random() for name in DRAWS}
    control = pick(controls(e), u["control"])
    fixed = dict(preventable_by=control, cost_if_caught=caught_ratio(control, e.deduction_type, e.lag),
                 benchmark_detection_rate=benchmark(control))
    if u["hidden"] < hidden_chance:
        return Fate(True, None, None, "undetected", recurs_on=None, **fixed)
    day = e.always_found or e.occurred + timedelta(days=lag_days(e.lag, u["lag"]))
    if day > LEDGER_END:
        return Fate(False, None, None, None, recurs_on=None, **fixed)
    resolution = pick({r: A609_RESOLUTION[r] for r in ("corrected", "corrected_after_consequence")}, u["corrected"])
    if not can_be_caught_first(e):
        resolution = "corrected_after_consequence"
    again = None
    if resolution != "corrected" and u["recurs"] < DEFECT_RECURRENCE_RATE:
        again = day + timedelta(days=1 + int(u["recurs_day"] * A617_RECURS_WITHIN_DAYS))
    return Fate(False, day, pick(A630_DETECTED_BY, u["finder"]), resolution,
                recurs_on=again if again and again <= LEDGER_END else None, **fixed)


# ---------------------------------------------------------------- A6.19's magnitudes
def keyed_quantity(quantity: int, rng) -> int:
    """A quantity somebody mistyped. The row does not say which way an adjacent key goes, so it is an even chance."""
    slip = pick(A619_KEYED_QUANTITY, rng.random())
    up = rng.choice((1, -1))
    return quantity + up if slip == "adjacent" else quantity * A619_FACTOR[slip]


def cases_as_eaches(quantity: int, case_pack: int) -> int:
    """Units confused: off by the SKU's own case pack, from product_master, never a fixed one."""
    return quantity * case_pack


def keyed_price(price: float, other_tier: float, rng) -> tuple[str, float]:
    """(what happened, the price keyed). The row does not say which way a decimal shifts, so it is an even chance. Only a
    tier confusion may become a pricing_error deduction (A6.19, owner 2026-10-19)."""
    slip = pick(A619_KEYED_PRICE, rng.random())
    up = rng.choice((True, False))
    if slip == "tier_confusion":
        return slip, other_tier
    return slip, cents(price * A619_FACTOR["digit"] if up else price / A619_FACTOR["digit"]) / CENTS


# ---------------------------------------------------------------- the record
LEDGER_COLUMNS = ("injection_id", "row_class", "occurred_date", "actor", "actor_detail", "error_type", "entity_type",
                  "entity_id", "magnitude", "expected_cost", "detected_date", "resolution", "error_event_id",
                  "preventable_by", "cost_if_caught", "benchmark_detection_rate", "never_detected", "cost_borne_by",
                  "recurrence_of")
EVENT_COLUMNS = ("error_id", "occurred_date", "actor", "actor_detail", "error_type", "entity_type", "entity_id",
                 "detected_date", "detected_by", "resolution", "financial_impact")
CONSEQUENCE_COLUMNS = ("injection_id", "target_table", "key_columns", "row_key", "amount", "prior_value",
                       "restated_date", "not_in_raw")


def expected_cost(e: Error, f: Fate) -> float:
    """What the error cost in the end, to the cent."""
    return cents(e.cost * (f.cost_if_caught if f.resolution == "corrected" else 1)) / CENTS


def check_planted(e: Error, f: Fate, consequences: Sequence[Consequence]) -> None:
    """A fate a stream changed must still be one of the four, and its consequences must add up to its cost."""
    check_error(e)
    if None in (f.preventable_by, f.cost_if_caught, f.benchmark_detection_rate):
        raise ValueError(f"{e.stream}: an injected error carries all three counterfactual columns")
    if f.detected is None:
        good = f.resolution == ("undetected" if f.never_detected else None) and f.detected_by is None
    else:
        earliest = e.occurred if e.stream == PRE_WINDOW_STREAM else max(e.occurred, WINDOW_START)      # found in 2022: its true day
        good = (not f.never_detected and earliest <= f.detected <= LEDGER_END and f.detected_by in A630_DETECTED_BY
                and f.resolution in ("corrected",) + NOT_CORRECTED)
    if not good:
        raise ValueError(f"{e.stream}: detected, never_detected, detected_by and resolution do not agree")
    if f.resolution == "corrected" and not can_be_caught_first(e):
        raise ValueError(f"{e.stream}: this error cannot be caught before it costs something")
    if not consequences and f.resolution != "corrected":
        raise ValueError(f"{e.stream}: an error with no consequence in raw is an orphan")
    owed = 0 if f.resolution == "corrected" else expected_cost(e, f)
    if any(c.not_in_raw is not None and not (c.not_in_raw and cents(c.amount)) for c in consequences):
        raise ValueError(f"{e.stream}: a consequence marked not in raw gives its reason and its dollars")
    if sum(cents(c.amount) for c in consequences) != cents(owed):
        raise ValueError(f"{e.stream}: its consequences do not add up to its cost")


def next_ids(cur, table: str, column: str, count: int) -> list[int]:
    cur.execute("SELECT nextval(pg_get_serial_sequence(%s, %s)) FROM generate_series(1, %s)", (table, column, count))
    return [i for (i,) in cur.fetchall()]


def missing_rows(cur, consequences: Sequence[Consequence]) -> list[str]:
    """The tables where a consequence names a row that is not there. Never the row: this message reaches a log."""
    groups: dict = {}
    for c in consequences:
        schema, _, table = c.table.partition(".")
        if schema != "raw" or not table or not c.key:
            raise ValueError(f"a consequence names a raw table and a key, not {c.table}")
        groups.setdefault((table, tuple(c.key)), set()).add(tuple(str(v) for v in c.key.values()))
    bad = []
    for (table, columns), keys in groups.items():
        names = [sql.Identifier(c) for c in columns]
        query = sql.SQL("SELECT 1 FROM (VALUES %s) k ({}) WHERE NOT EXISTS (SELECT 1 FROM raw.{} r WHERE {}) LIMIT 1").format(
            sql.SQL(", ").join(names), sql.Identifier(table),
            sql.SQL(" AND ").join(sql.SQL("r.{0}::text = k.{0}").format(n) for n in names))
        if execute_values(cur, query, sorted(keys), page_size=len(keys), fetch=True):
            bad.append(f"raw.{table}")
    return sorted(set(bad))


def write(conn, planted: Sequence[tuple[Error, Fate, Sequence[Consequence]]]) -> list[int]:
    """Write the record of errors whose consequences are already in raw, in the caller's transaction. Returns their
    ledger ids, in order. Never commits."""
    if not injecting():
        raise RuntimeError("the pre-injection world plants no error: ask injecting() before planting")
    for e, f, consequences in planted:
        check_planted(e, f, consequences)
    if not planted:
        return []
    found = [f.detected is not None for _, f, _ in planted]
    with conn.cursor() as cur:
        absent = missing_rows(cur, [c for _, _, consequences in planted for c in consequences])
        if absent:
            raise ValueError(f"a consequence names a row that is not there: {', '.join(absent)}")
        ids = next_ids(cur, "truth.injection_ledger", "injection_id", len(planted))
        event_ids = iter(next_ids(cur, "raw.error_events", "error_id", sum(found)))
        ledger, events, caused = [], [], []
        for injection_id, was_found, (e, f, consequences) in zip(ids, found, planted):
            event, cost = next(event_ids) if was_found else None, expected_cost(e, f)
            who = (e.actor, e.actor_detail, e.error_type, e.entity_type, e.entity_id)
            ledger.append((injection_id, "injected_error", e.occurred, *who, e.magnitude, cost, f.detected, f.resolution,
                           event, f.preventable_by, f.cost_if_caught, f.benchmark_detection_rate, f.never_detected,
                           e.cost_borne_by, e.recurrence_of))
            if was_found:
                # truth may know a dollar still to come; raw may not, so its row stays open (rulings 20261223-1700 and -1530)
                to_come = sum(cents(c.amount) for c in consequences if c.not_in_raw)
                known = (cents(cost) - to_come) / CENTS
                events.append((event, e.occurred, *who, f.detected, f.detected_by, *((None, known or None) if to_come else (f.resolution, known))))
            if f.resolution == "corrected":
                consequences = [*consequences, Consequence("raw.error_events", {"error_id": event}, cost)]
            caused += [(injection_id, c.table, list(c.key), [str(v) for v in c.key.values()], c.amount, c.prior_value,
                        c.restated_date, c.not_in_raw) for c in consequences]
        if events:
            execute_values(cur, f"INSERT INTO raw.error_events ({', '.join(EVENT_COLUMNS)}) VALUES %s", events)
    populate_truth(conn, "injection_ledger", LEDGER_COLUMNS, ledger)
    populate_truth(conn, "injection_consequences", CONSEQUENCE_COLUMNS, caused)
    return ids


# Item-setup errors (slice 3; A6.01, A6.04, A2.14): which new SKU x partner setups go live wrong, in what, and until when.
# A6.01 sets how many. A6.04's 3% is the same error counted by attribute: 25% at nine or ten attributes. A2.14 sets which
# attributes, and they overlap. A6.16 and the owner (2026-12-23) set where: the sizes worst kept in Cinderhaven's own file carry
# 60%. seed_po_revisions reads them to tell which rows have a cause, seed_item_setup writes their charges and their record.
#
# Two clocks (ruled): `corrected` is the day the partner's file is right (A6.01), a Fate's `detected` the day Cinderhaven connects
# the loss to the error (A6.10). Either may come first. An error triggers until it is corrected, found or not. `corrected` is
# truth's: no raw row may carry it.

@dataclass(frozen=True)
class SetupError:
    account: str
    sku: str
    live: date                           # the setup's first day, when the error happens
    attributes: tuple[str, ...]          # A2.14's classes, at least one
    corrected: date                      # A6.01: the first day the partner's file is right; may be past the window

    def uncorrected(self, day: date) -> bool:
        return self.live <= day < self.corrected


def setups(first: dict[str, dict[str, date]]) -> list[tuple[str, str, date]]:
    """[(account, size, day)] of the setups with a registered day, from {account: {size: its first day there}}: those made
    inside the window, up to the frame's LEDGER_END, while the account orders at all (DPI's end with 2023); and 2022's
    launches at their launch accounts, on their true day. Any other size there on day one has no day, so it is left out."""
    cohort, orders = shelf_plan.cohort_setups(), floors("POS")
    out = []
    for a, sizes in first.items():
        for sku, day in sizes.items():
            if day <= WINDOW_START:
                day = cohort.get((SHARE_ACCOUNT[a], sku))
                if day:
                    out.append((a, sku, day))
            elif day <= LEDGER_END and orders[SHARE_ACCOUNT[a]][day.year - WINDOW_START.year]:
                out.append((a, sku, day))
    return sorted(out)


def still_wrong(days: int) -> float:
    """A6.01: the share of setup errors not corrected `days` after go-live."""
    if days <= 0:
        return 1.0
    return 1 - NormalDist().cdf(log(days / A601_PERSISTENCE[0]) / lag_spread())


def launch_rates() -> tuple[float, float]:
    """(a setup's chance of going live wrong on a worst-kept size, on any other). A6.16's 60% of the errors on 20% of the sizes,
    around A6.01's 25%: the sizes are picked without a look at the setups, so a share of sizes is that share of setups."""
    sizes, carry = (x / PERCENT for x in A616_CARRY)
    overall = A601_LAUNCH_DEFECTS / PERCENT
    return carry * overall / sizes, (1 - carry) * overall / (1 - sizes)


def setup_errors(made: list[tuple[str, str, date]]) -> list[SetupError]:
    """The setups that go live wrong; none in the pre-injection world. Each draws on its own stream, so one more setup moves no
    other's, and the size's own file moves only the rate the draw is held to."""
    if not injecting():
        return []
    out, worst, (often, seldom) = [], worst_kept(), launch_rates()
    for account, sku, day in made:
        rng = keyed_rng(ITEM_SETUP_SEED, account, sku, day)
        if rng.random() >= (often if sku in worst else seldom):
            continue
        lasts = max(1, round(A601_PERSISTENCE[0] * exp(rng.gauss(0, lag_spread()))))
        wrong: tuple = ()
        while not wrong:                 # an error has at least one class
            wrong = tuple(k for k, share in A214_MIX.items() if rng.random() < share / PERCENT)
        out.append(SetupError(account, sku, day, wrong, day + timedelta(days=lasts)))
    return out
