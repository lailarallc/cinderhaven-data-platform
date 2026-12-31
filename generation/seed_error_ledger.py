"""The last ledger step (plan U11; owner queue 20261223-1700): what became of every injected error, solved once and written once.

A6.07 hides 30% of the ledger's errors and 20% of its dollars, so no error's fate can be drawn before every stream has named
its errors and what each would cost. In one transaction:

1. each stream names its errors (`Stream.named`);
2. one solve draws every fate;
3. each stream settles (`Stream.settle`): it hands over the raw rows it already wrote, or, where the fate decides what raw
   holds, it writes them now;
4. one write of truth.injection_ledger, truth.injection_consequences and raw.error_events;
5. each stream records its ledger ids where it keeps them (`Stream.record`).

U9's stale price-file entries are in the ledger already, a row for each line (owner, 2026-12-02). They take part in the solve, one
error an entry and always hidden, and nothing is written for them (`Stream.in_ledger`; owner queue 20261223-1730).

The own site's lost card disputes are in the ledger and outside A6.07's shares: the bank sends a notice, so none could go unfound (owner,
2026-12-24; Error.announced). Any print of the share never found shows both: over the errors that could go unfound, and over the whole ledger.

SWITCHED OFF (seed_error_injection.LEDGER_ON) until U11's last stream is here. It prints no count: an aggregate of truth is truth.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import psycopg2

import seed_assessment
import seed_case_pack
import seed_dtc
import seed_error_injection as injection
import seed_item_setup
import seed_lot_errors
import seed_over_ship
import seed_price_inversion
import seed_retailer
from seed_config import DATABASE_URL
from seed_error_injection import Consequence, Fate, Named

Settled = tuple[Fate, Sequence[Consequence]]


def as_written(_conn, drawn: Sequence[tuple[Named, Fate]]) -> list[Settled]:
    """For a stream whose raw rows are the same whatever becomes of the error."""
    return [(fate, named.consequences) for named, fate in drawn]


def nowhere(_conn, _ids: Sequence[tuple[Named, int]]) -> None:
    """For a stream that keeps no ledger id of its own."""


@dataclass(frozen=True)
class Stream:
    name: str
    named: Callable[..., Sequence[Named]]                 # (conn): its errors, in a fixed order
    settle: Callable[..., Sequence[Settled]] = as_written # (conn, [(named, fate)]): each one's final fate and its rows in raw
    record: Callable[..., None] = nowhere                 # (conn, [(named, ledger id)])
    in_ledger: bool = False                               # its rows are written already, always hidden: it only counts in the solve


STREAMS = (Stream("item_setup", seed_item_setup.named, record=seed_item_setup.record),
           Stream(seed_retailer.OWN_FILE, seed_retailer.named_stale, in_ledger=True),
           Stream(seed_over_ship.STREAM, seed_over_ship.named),
           *(Stream(name, seed_assessment.named(name)) for name in seed_assessment.STREAMS),
           Stream(seed_dtc.DISPUTE_STREAM, seed_dtc.named_disputes, settle=seed_dtc.settle_disputes),
           Stream(seed_price_inversion.STREAM, seed_price_inversion.named, settle=seed_price_inversion.settle),
           Stream(seed_case_pack.STREAM, seed_case_pack.named, settle=seed_case_pack.settle),
           Stream(seed_lot_errors.STREAM, seed_lot_errors.named, record=seed_lot_errors.record))


def run(conn, streams: Sequence[Stream] = STREAMS) -> None:
    """The five steps, in the caller's transaction. Never commits."""
    if sorted(s.name for s in streams) != sorted(injection.STREAMS):
        raise RuntimeError("the ledger is solved over every stream or not at all: these are not seed_error_injection.STREAMS")
    named = [(s, list(s.named(conn))) for s in streams]
    if any(n.error.stream != s.name for s, errors in named for n in errors):
        raise RuntimeError("a stream named an error under another stream's name")
    if any(s.in_ledger and not n.error.always_hidden for s, errors in named for n in errors):
        raise RuntimeError("a stream whose rows are already in the ledger named an error whose fate is still to be drawn")
    fates = iter(injection.draw([n.error for _, errors in named for n in errors]))
    planted = []
    for s, errors in named:
        drawn = [(n, next(fates)) for n in errors]
        if s.in_ledger:
            continue
        settled = s.settle(conn, drawn)
        planted += [(n.error, fate, rows) for n, (fate, rows) in zip(errors, settled, strict=True)]
    ids = iter(injection.write(conn, planted))
    for s, errors in named:
        if s.in_ledger:
            continue
        s.record(conn, [(n, next(ids)) for n in errors])


def main():
    if not (injection.LEDGER_ON and injection.injecting()):
        print("The injection ledger's last step is off, or this world has no errors: nothing written.")
        return
    conn = psycopg2.connect(DATABASE_URL)
    with conn:
        run(conn)
    conn.close()
    print("The injection ledger is written.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
