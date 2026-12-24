"""What a promotion does to store sales (plan U11 slice 9, origin-R8; owner queue 20261223-2023, ruled by the reviewer, for owner review).

seed_scan_data reads it. For each raw.promotions event and store:

- whether the store runs it: one rate an event, even over A4.18's band, then one draw a store. A store that does not run it sells at the
  everyday price with no lift;
- how it is shown, a type a store-week (A7.16's incidence);
- the promoted price: the everyday shelf less the event's depth, to the cent, never under the account's wholesale price. An event stopped
  there is a price_integrity row in the ledger (A3.11). No loss leader is drawn: the row gives a ceiling for them and no rate;
- the lift, A7.17's elasticity on the price paid, times the multiplier of how it is shown;
- the dip, 15% of the lift of the store's last promoted week, over the next two weeks. The smallest reading of "the promotion-week lift";
- what the size takes from its own sisters, 20% of the lift, off the chain's other sizes in that store by what each sells.

A phantom event (seed_promo_calendar.marks) never ran: no promoted price, no lift, no dip at any store. What it would have sold is worked out
on the same draws and kept in truth, because its claim is what it would have cost.

A chain-year's units do not move: A7.03's level is solved on the sales with the response in them. No draw is added to the scan seeder's stream.

SWITCHED OFF (RESPONSE_ON). Off, the scan seeder reads none of this.
"""
from __future__ import annotations

from array import array
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

import seed_promo_calendar as calendar
import truth_writer
from seed_config import RETAILER_BANNER, keyed_rng, shelf_price, wholesale_price
from seed_ladder import CENTS, PERCENT, cents

RESPONSE_ON = False                                      # on only after the hold table at the close, every cost in order (owner, 2026-12-24)
EXECUTION_SEED, MERCHANDISING_SEED = 1201, 1202          # each event's own stream: a draw a store, and a draw a store-week, in store order
A418_EXECUTION = (60, 95)                                # A4.18: % of a chain's stores that run an event
#: A7.16: % of promoted store-weeks shown each way
A716_SHOWN = {"tpr_only": 60, "feature": 15, "display": 10, "feature_and_display": 5, "price_only_unadvertised": 10}
A717_ELASTICITY = -2.62                                  # A7.17
A717_TIMES = {"feature": 1.5, "display": 1.8, "feature_and_display": 2.5}      # A7.17: on the price lift; shown any other way, once
A717_DIP, A717_DIP_WEEKS = 15, 2                         # A7.17: % of the promotion-week lift, over the weeks that follow
A717_OWN = 20                                            # A7.17: % of the lift that comes off its own other sizes
NOT_RUN = 0                                              # a store-week's code: 0, or 1 and up into SHOWN
SHOWN = tuple(A716_SHOWN)
TIMES = (0.0, *(A717_TIMES.get(k, 1.0) for k in SHOWN))
COLUMNS = ("promo_id", "sku", "retailer_id", "week_ending", "merchandising", "component", "units", "dollars")
EVENTS_SQL = f"SELECT {', '.join(calendar.EVENT_COLUMNS)} FROM raw.promotions ORDER BY 1"


def promoted_price(everyday: float, depth: float, wholesale: float) -> float:
    """The shelf less the cut, to the cent, never under what the store paid."""
    return max(cents(everyday * (1 - depth)), cents(wholesale)) / CENTS


def price_lift(everyday: float, paid: float) -> float:
    """What the price alone adds to a week's sales, as a share of them."""
    return (paid / everyday) ** A717_ELASTICITY - 1


@dataclass
class Event:
    promo_id: str
    sku: str
    account: str
    chain: str
    first: date
    depth: float
    weeks: range                      # its indices into the scan weeks
    everyday: list[float]             # by week
    paid: list[float]
    phantom: bool
    gains: list[float] = field(default_factory=list)           # by week, what its price alone adds
    rate: float = 0.0
    shown: dict[str, bytes] = field(default_factory=dict)      # {store: its code each week}; a store that does not run it is not here

    @property
    def clamped(self) -> bool:
        return any(cents(p) > cents(e * (1 - self.depth)) for p, e in zip(self.paid, self.everyday))

    def draw(self, stores: list[str]) -> None:
        """Every store of the chain draws, whether or not it lists the size, so a shelf list moves no other store's draw."""
        run = keyed_rng(EXECUTION_SEED, self.account, self.sku, self.first)
        show = keyed_rng(MERCHANDISING_SEED, self.account, self.sku, self.first)
        low, high = A418_EXECUTION
        self.rate = run.uniform(low, high) / PERCENT
        codes = range(1, len(SHOWN) + 1)
        for store in stores:
            how = bytes(show.choices(codes, weights=A716_SHOWN.values(), k=len(self.weeks)))
            if run.random() < self.rate:
                self.shown[store] = how

    def code(self, store: str, i: int) -> int:
        how = self.shown.get(store)
        return how[i - self.weeks.start] if how else NOT_RUN

    def gain(self, i: int, code: int) -> float:
        return self.gains[i - self.weeks.start] * TIMES[code]


class Response:
    """The calendar's effect on one world's store sales: `settle` once a store, before the level is solved; `price` and `sold` once a row
    on an event's week, as it is written; `rows` at the end."""

    def __init__(self, events: list[tuple], marks: dict[str, str], stores: dict[str, str], weeks: list[date], year_of: list[int]):
        """`events`: raw.promotions' rows. `stores`: {store: its account}, the accounts' own doors."""
        doors = defaultdict(list)
        for store in sorted(stores):
            doors[stores[store]].append(store)
        self.weeks, self.year_of = weeks, year_of
        self.events: list[Event] = []
        self.at: dict[tuple[str, str], dict[int, Event]] = defaultdict(dict)       # {(account, size): {week index: its event}}
        self.by_account: dict[str, list[Event]] = defaultdict(list)
        for row in events:
            r = dict(zip(calendar.EVENT_COLUMNS, row))
            account, sku = r["retailer_id"], r["sku"]
            chain, depth = RETAILER_BANNER[account], float(r["discount_depth_pct"])
            span = range(bisect_left(weeks, r["start_week"]), bisect_left(weeks, r["end_week"]) + 1)
            span = range(span.start, min(span.stop, len(weeks)))
            everyday = [shelf_price(chain, sku, year_of[i]) for i in span]
            paid = [promoted_price(p, depth, wholesale_price(account, sku, weeks[i])) for i, p in zip(span, everyday)]
            e = Event(r["promo_id"], sku, account, chain, r["start_week"], depth, span, everyday, paid, marks.get(r["promo_id"]) == calendar.PHANTOM,
                      [price_lift(p, q) for p, q in zip(everyday, paid)])
            e.draw(doors[account])
            self.events.append(e)
            self.by_account[account].append(e)
            self.at[account, sku].update(dict.fromkeys(span, e))
        self.expected = defaultdict(float)       # {(event, size, week index, code or None, component): real units at level one}
        self.actual = defaultdict(int)           # {(event, week index): units its size sold at the chain}
        self.on_deal = defaultdict(lambda: [0.0, 0.0])                             # {(event, week index, code): [units, cents]}

    def settle(self, store: str, account: str, shelf: dict[str, tuple[int, array]]) -> dict[str, array]:
        """{size: by week, its sales with the calendar over its sales without}. `shelf`: {size: (first week index, real units a week with no
        promotion)}, everything the store sells."""
        move = {s: array("d", [0.0]) * len(sales) for s, (_first, sales) in shelf.items()}
        whole = defaultdict(float)
        for first, sales in shelf.values():
            for i, v in enumerate(sales, first):
                whole[i] += v
        note = self.expected
        for e in self.by_account[account]:
            if e.phantom or e.sku not in shelf:
                continue
            first, sales = shelf[e.sku]
            stop, last = first + len(sales), 0.0
            for i in e.weeks:
                if not first <= i < stop:
                    continue
                here, code = sales[i - first], e.code(store, i)
                note[e.promo_id, e.sku, i, code or None, "baseline"] += here
                last = more = here * e.gain(i, code)
                if not more:
                    continue
                note[e.promo_id, e.sku, i, code, "lift"] += more
                move[e.sku][i - first] += more
                others = whole[i] - here
                if others <= 0:
                    continue
                for s, (since, sold) in shelf.items():
                    if s != e.sku and since <= i < since + len(sold):
                        less = more * A717_OWN / PERCENT * sold[i - since] / others
                        move[s][i - since] -= less
                        note[e.promo_id, s, i, None, "transfer"] -= less
            for i in range(e.weeks.stop, min(e.weeks.stop + A717_DIP_WEEKS, stop)):
                if last and i >= first and sales[i - first]:
                    less = last * A717_DIP / PERCENT / A717_DIP_WEEKS
                    move[e.sku][i - first] -= less
                    note[e.promo_id, e.sku, i, None, "dip"] -= less
        return {s: array("d", (max(0.0, 1 + m / v) if v else 1.0 for m, v in zip(move[s], sales))) for s, (_first, sales) in shelf.items()}

    @staticmethod
    def price(e: Event | None, store: str, i: int, everyday: float) -> float:
        """What a unit sells for: `e` is the size's event at the chain that week, if it has one."""
        return e.paid[i - e.weeks.start] if e and not e.phantom and e.code(store, i) else everyday

    def sold(self, e: Event, store: str, i: int, units: int) -> None:
        """A row as written, on an event's week. A phantom's row sold with no event: what it would have sold is that and the lift."""
        code = e.code(store, i)
        if not e.phantom:
            self.actual[e.promo_id, i] += units
        if code:
            deal, moved = self.on_deal[e.promo_id, i, code], units * (1 + e.gain(i, code)) if e.phantom else units
            deal[0] += moved
            deal[1] += moved * cents(e.paid[i - e.weeks.start])

    def rows(self, level: list[dict[str, float]]) -> list[tuple]:
        """truth.promo_events' rows. `level`: seed_scan_data's solved levels, [{chain: level}] by window year. What the chain sold less every
        expected effect on that size and week, this event's and the others', is the noise, the shelves A7.15 took dark in it."""
        account, out = {e.promo_id: e.account for e in self.events}, []
        size = {e.promo_id: e.sku for e in self.events}
        effects = defaultdict(float)

        def row(promo_id, sku, i, code, component, units, dollars=None):
            out.append((promo_id, sku, account[promo_id], self.weeks[i], SHOWN[code - 1] if code else None, component, units, dollars))
        for (promo_id, sku, i, code, component), rate in self.expected.items():
            units = rate * level[self.year_of[i]][RETAILER_BANNER[account[promo_id]]]
            effects[account[promo_id], sku, i] += units
            row(promo_id, sku, i, code, component, units)
        for (promo_id, i), units in self.actual.items():
            row(promo_id, size[promo_id], i, None, "noise", units - effects[account[promo_id], size[promo_id], i])
        for (promo_id, i, code), (units, paid) in self.on_deal.items():
            row(promo_id, size[promo_id], i, code, "on_deal", units, paid / CENTS)
        return sorted(out, key=lambda r: (r[0], r[3], r[5], r[1], r[4] or ""))

    def clamps(self) -> list[tuple]:
        """The ledger's row for each event whose cut was stopped at wholesale (A3.11), LEDGER_COLUMNS' values. A phantom's price was never shown."""
        return [("price_integrity", str(e.first), "retailer", "promo_clamp", "promotion", e.promo_id, e.depth)
                for e in self.events if e.clamped and not e.phantom]

    def write(self, conn, level: list[dict[str, float]]) -> None:
        truth_writer.populate_truth(conn, "promo_events", COLUMNS, self.rows(level))
        if clamped := self.clamps():
            truth_writer.populate_truth(conn, "injection_ledger", LEDGER_COLUMNS, clamped)


LEDGER_COLUMNS = ("row_class", "occurred_date", "actor", "error_type", "entity_type", "entity_id", "magnitude")


def read(cur, stores: dict[str, str | None], weeks: list[date], year_of: list[int], b) -> Response | None:
    """None while the switch is off. The marks are drawn again and not read back: a seeder has no need to read truth."""
    if not RESPONSE_ON:
        return None
    if not calendar.MARKS_ON:
        raise RuntimeError("the response is on and the marks are off: a promotion that never ran would lift sales")
    cur.execute(EVENTS_SQL)
    events = cur.fetchall()
    return Response(events, calendar.marks(events, [], b), {s: a for s, a in stores.items() if a}, weeks, year_of)
