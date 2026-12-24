"""What a payment's advice gave no reason for (plan U11 slice 10; A4.19). Owner queue 20261224-1230, ruled by the reviewer, for owner review.

A4.19: 2% of remittance gross, within half a point. The owner put it inside A4.01's pool (spec DECISIONS, 2026-11-30): it is a part of the
payment's deduction lines and fines, never an amount beside them. So with RESIDUAL_ON a payment loses its lines, its fines and its trade and
nothing else, and `timing_residual` says how much of the lines and fines came with no reason on the day.

**The lump** is the payment's own draw on its gross, and
- no less than its lines raw shows arriving with no type (A4.21) and its `other` (A4.05), so the three stages nest: an advice cannot have explained
  a line raw shows arriving with no type, or one never classified. The rest of the lump is lines whose reason came apart from the advice;
- no more than its lines and fines. Where they are too few to reach the draw the payment keeps what it has, and no other makes it up.

raw flags no line: a line's type is as of latest, and the lump is as of the advice, so the two do not contradict each other.
**Truth** (truth.remittance_residual) splits the lump by type: the untyped lines' dollars first, under the type each turned out to have, then the
rest pro rata by type over the payment's other lines and fines.

It costs nothing: A4.01's pool already holds every dollar of it. SWITCHED OFF.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date

import seed_assessment
import seed_item_setup
from seed_config import REMITTANCE_RESIDUAL_TARGET, keyed_rng
from seed_deduction_types import NEVER_NAMED, chances, change_day
from seed_ladder import CENTS, PERCENT, cents

RESIDUAL_ON = False
RESIDUAL_SEED = 1110                    # each payment's own stream: this seed and its id
A419_ROOM = -0.5                        # A4.19: points of gross, the lowest move, and as far up: the row prints "+/-0.5", read by the gate as signed
ROOM = -A419_ROOM / PERCENT             # the draw's spread, and where it stops
#: a fine's reason, as A4.05's type. A receipt refused on quality is the one no row registers (owner queue 20261224-1235)
FINE_TYPE = seed_assessment.TYPE | {seed_item_setup.REASON: "label_pallet_asn", "receiving_discrepancy": "damaged_unsaleables"}
TRUTH_TABLE, TRUTH_COLUMNS = "remittance_residual", ["remittance_id", "deduction_type", "amount"]


def drawn(remittance_id: str, gross: float) -> int:
    """The payment's draw, in cents, before its own lines bound it."""
    share = keyed_rng(RESIDUAL_SEED, remittance_id).gauss(REMITTANCE_RESIDUAL_TARGET, ROOM)
    return cents(gross * min(REMITTANCE_RESIDUAL_TARGET + ROOM, max(REMITTANCE_RESIDUAL_TARGET - ROOM, share)))


def pro_rata(total: int, over: dict[str, int]) -> dict[str, int]:
    """`total` cents over the types' dollars, to the cent: the cents left by rounding down go to the largest remainders."""
    base = sum(over.values())
    if not total:
        return {}
    out = {k: total * v // base for k, v in over.items()}
    for k in sorted(over, key=lambda k: (-(total * over[k] % base), k))[:total - sum(out.values())]:
        out[k] += 1
    return out


def by_type(lump: int, lines: dict[str, int], untyped: dict[str, int]) -> dict[str, int]:
    """The lump's cents by true type. `lines`: all the payment's lines and fines by type, `untyped` the part of them that arrived with none."""
    rest = pro_rata(lump - sum(untyped.values()), {k: v - untyped.get(k, 0) for k, v in lines.items()})
    return {k: untyped.get(k, 0) + rest.get(k, 0) for k in lines}


def lumps(payments: Iterable[tuple], deductions: Iterable[tuple], fines: Iterable[tuple], b) -> tuple[dict[str, float], list[tuple]]:
    """({payment: its lump, $}, truth's rows). `payments`: (id, account, its orders' month, gross); `deductions`: (its seed_deductions.deduction_key, account, payment, type, $, day);
    `fines`: (account, month, reason, $), each on the payment of its account and month."""
    chance, pool = chances(b), b.constant("group10_floors", "A405_SHARE")
    lines, untyped = defaultdict(lambda: defaultdict(int)), defaultdict(lambda: defaultdict(int))
    for key, account, payment, kind, amount, day in deductions:
        if payment and kind in pool:
            lines[payment][kind] += cents(float(amount))
            if kind == NEVER_NAMED or change_day(key, kind, float(amount), date.fromisoformat(day), chance[account], pool):      # what raw shows, no more
                untyped[payment][kind] += cents(float(amount))
    fined = defaultdict(list)
    for account, month, reason, amount in fines:
        fined[account, month].append((FINE_TYPE[reason], cents(float(amount))))
    out, truth = {}, []
    for i, account, month, gross in payments:
        for kind, amount in fined[account, month]:
            lines[i][kind] += amount
        lump = min(max(drawn(i, gross), sum(untyped[i].values())), sum(lines[i].values()))
        out[i] = lump / CENTS
        truth += [(i, kind, v / CENTS) for kind, v in sorted(by_type(lump, lines[i], untyped[i]).items()) if v]
    return out, truth
