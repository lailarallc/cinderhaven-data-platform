"""Which payment nets a deduction or a chargeback (owner queue 20261225-2345, ruled by the reviewer, for owner review; the day, owner, 2026-12-25).

A payment nets its trade, A11.29's rate on its own gross, always; its residual, as it is given; and its deductions and chargebacks, oldest first,
each one that leaves the net at or above zero. One dated after the payment arrived was not known when it was paid: like one that does not fit, it is
taken whole on the account's next payment, by the same rule. So a post-audit claim comes off a later payment, never an earlier one. With no next
payment and a successor, it is taken on the successor's next: DPI's go to KeHE, where seed_config.DOOR_DISTRIBUTOR sends its doors (A5.38). With
neither, it stays open. No draw is made and no dollar changes. Which payment took an item is the answer key's to say: raw carries no marker.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import NamedTuple

from psycopg2.extras import execute_values

from seed_config import DOOR_DISTRIBUTOR, PRICE_ACCOUNT
from seed_ladder import CENTS
from truth_writer import populate_truth

TABLE, COLUMNS = "payment_carries", ("kind", "item", "amount", "raised_against", "taken_by")


class Item(NamedTuple):
    """One deduction or chargeback. It sorts by age, then by its row's own cells, so the order is fixed."""
    day: str
    cells: tuple[str, ...]
    cents: int
    kind: str           # deduction or chargeback
    row: tuple          # the seeder's own


class Payment(NamedTuple):
    received: str
    rem_id: str
    account: str
    room: int           # cents: its gross less its trade and its residual


class Carry(NamedTuple):
    item: Item
    raised: str         # the payment it was raised against
    taken: str | None   # the payment that took it; None: still open


def successor(account: str) -> str | None:
    after = DOOR_DISTRIBUTOR.get(PRICE_ACCOUNT[account])
    return after if after != account else None


def carries(payments: list[Payment], raised: dict[str, list[Item]], after=successor) -> list[Carry]:
    """The items taken on another payment than the one they were raised against, or on none. `raised`: payment -> its items."""
    line = sorted(payments)
    waiting = defaultdict(list, {p.rem_id: [(x, p.rem_id) for x in raised.get(p.rem_id, ())] for p in line})
    out = []
    for n, p in enumerate(line):
        if p.room < 0:
            raise RuntimeError(f"{p.rem_id}: its trade and its residual alone pass what it pays")
        room = p.room
        next_ = next((q.rem_id for who in (p.account, after(p.account)) if who for q in line[n + 1:] if q.account == who), None)
        for x, first in sorted(waiting[p.rem_id], key=lambda w: (w[0][:4], w[1])):
            if x.day <= p.received and x.cents <= room:
                room -= x.cents
                if first != p.rem_id:
                    out.append(Carry(x, first, p.rem_id))
            elif next_:
                waiting[next_].append((x, first))
            else:
                out.append(Carry(x, first, None))
    return out


def moved(found: list[Carry], kind: str) -> dict[str, float]:
    """{payment: the dollars of `kind` it nets beyond those raised against it}."""
    out = defaultdict(int)
    for c in found:
        if c.item.kind == kind:
            out[c.raised] -= c.item.cents
            if c.taken:
                out[c.taken] += c.item.cents
    return {k: v / CENTS for k, v in out.items()}


def numbered(found: list[Carry], number: dict[int, str]) -> list[Carry]:
    """`found` with each deduction's id on its row. `number`: {id(the seeder's row): its id}, given once every source is in."""
    return [c._replace(item=c.item._replace(row=(number[id(c.item.row)], *c.item.row[1:]))) if c.item.kind == "deduction" else c for c in found]


def where_taken(deductions: list[tuple], found: list[Carry]) -> list[tuple]:
    """The numbered rows, each on the payment that took it (its fourth cell, in both channels): None while it is open."""
    to = {c.item.row[0]: c.taken for c in found if c.item.kind == "deduction"}
    return [(*d[:3], to[d[0]], *d[4:]) if d[0] in to else d for d in deductions]


def fines(chargebacks: list[tuple], found: list[Carry], rem_meta: dict) -> list[tuple]:
    """[(account, month, reason, $)]: each chargeback under the account and month of the payment that nets it. One still open is on none."""
    to = {id(c.item.row): c.taken for c in found if c.item.kind == "chargeback"}
    out = []
    for c in chargebacks:
        account, month = c[1], c[0]
        if id(c) in to:
            if not to[id(c)]:
                continue
            account, *first = rem_meta[to[id(c)]]
            month = str(date(*first, 1))
        out.append((account, month, c[2], c[4]))
    return out


def record(conn, cur, channel: str, found: list[Carry]) -> None:
    """A carried deduction's raw row names the payment that took it, and truth says which it was raised against. A deduction's row starts with its
    id. A chargeback has none, so its month, account, reason and size stand for it. How many there are is not printed."""
    if not found:
        return
    execute_values(cur, f"UPDATE raw.{channel}_deductions d SET remittance_id = v.taken::text FROM (VALUES %s) v (id, taken) WHERE d.deduction_id = v.id",
                   [(c.item.row[0], c.taken) for c in found if c.item.kind == "deduction"])
    populate_truth(conn, TABLE, COLUMNS, [
        (c.item.kind, c.item.row[0] if c.item.kind == "deduction" else "|".join(str(v) for v in c.item.row[:4]), c.item.cents / CENTS, c.raised, c.taken)
        for c in found])
