"""The R6 reconciliation check (spec:05 §Acceptance tests; 03:171, 05:157; plan U7). PYTEST_DONT_REWRITE

On every order line, retailer, distributor and N37's small-account channel, exactly, with no residual:

    originally_requested - shipped = retailer_reduction + cinderhaven_reduction + fill_failure
                                     - over_ship - retailer_increase,        each term >= 0

- `shipped` is summed across every shipment of the line (A5.13's split shipments). A cancelled line ships
  nothing and enters with shipped = 0.
- `units_current` is `units_originally_requested` plus the signed sum of the line's own revisions and the fan-out
  of every whole-order row (sku NULL) to the lines still open on its revision_date. A line is open on a date when
  its units_current is above 0 and what it has shipped by then is below units_current. A whole-order
  `cancel_order` (every `late_cancel` among them) takes each open line to 0, and a whole-order `date_change`
  contributes 0.
- `fill_failure = max(0, current - shipped)` and `over_ship = max(0, shipped - current)`: clipped parts of one
  signed quantity, so at most one is non-zero and both are >= 0 by construction.
- A Cinderhaven-initiated quantity revision is a reduction only (A5.10 registers no Cinderhaven increase code).

**Open (owner, A5.08; 05:153, ruled at U10's start):** a whole-order cut or increase has no per-line rule. Until
it is ruled the per-line sum is undefined for those rows, and the line fails as undefined rather than
reconciling by accident.

This module is pure: it takes lines, revisions and shipments as arguments. The world wiring reads
`raw.retailer_order_lines`, `raw.po_revisions` and `raw.retailer_shipment_lines` (and N37's order tables) once
U10 writes them. A5.12's endpoints are the check the terms land inside, never a target here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

#: whole-order revision types whose fan-out the spec defines (05:152); any other whole-order type is undefined
WHOLE_ORDER_DEFINED = ("cancel_order", "date_change")


@dataclass(frozen=True)
class Revision:
    revision_date: date
    sku: str | None              # None: a whole-order row
    initiated_by: str            # retailer or cinderhaven
    revision_type: str
    units_before: int | None = None
    units_after: int | None = None


@dataclass
class Line:
    po: str
    sku: str
    units_originally_requested: int
    units_current: int                                    # as the warehouse stores it
    shipments: list = field(default_factory=list)         # (ship date, units)


@dataclass
class Terms:
    retailer_reduction: int = 0
    cinderhaven_reduction: int = 0
    retailer_increase: int = 0
    fill_failure: int = 0
    over_ship: int = 0
    current: int = 0
    shipped: int = 0
    problems: list = field(default_factory=list)


def _shipped_by(line: Line, on: date) -> int:
    return sum(u for d, u in line.shipments if d <= on)


def _book(t: Terms, who: str, delta: int, where: str):
    if delta < 0 and who == "retailer":
        t.retailer_reduction -= delta
    elif delta < 0:
        t.cinderhaven_reduction -= delta
    elif delta > 0 and who == "retailer":
        t.retailer_increase += delta
    elif delta > 0:
        t.problems.append(f"{where}: a Cinderhaven-initiated increase of {delta} (A5.10 registers none)")


def terms(line: Line, revisions: list[Revision]) -> Terms:
    """The five terms for one line, from its own revisions and its PO's whole-order rows, in date order."""
    t = Terms(current=line.units_originally_requested)
    where = f"{line.po}/{line.sku}"
    mine = [r for r in revisions if r.sku in (None, line.sku)]
    for r in sorted(mine, key=lambda r: (r.revision_date, r.sku is None)):
        if r.sku is not None:
            if r.units_before != t.current:
                t.problems.append(f"{where}: revision on {r.revision_date} starts at {r.units_before}, "
                                  f"the line stands at {t.current}")
            delta = r.units_after - r.units_before
        else:
            is_open = t.current > 0 and _shipped_by(line, r.revision_date) < t.current
            if not is_open:
                continue
            if r.revision_type == "date_change":
                continue
            if r.revision_type != "cancel_order":
                t.problems.append(f"{where}: whole-order {r.revision_type} on {r.revision_date} has no per-line "
                                  f"rule -- undefined until A5.08's whole-order split is ruled (05:153)")
                continue
            delta = -t.current
        _book(t, r.initiated_by, delta, where)
        t.current += delta
    t.shipped = sum(u for _, u in line.shipments)
    t.fill_failure = max(0, t.current - t.shipped)
    t.over_ship = max(0, t.shipped - t.current)
    return t


FIVE = ("retailer_reduction", "cinderhaven_reduction", "fill_failure", "over_ship", "retailer_increase")


def problems(line: Line, revisions: list[Revision], stored: dict) -> list[str]:
    """Every way one line fails R6.

    `stored` is the warehouse's decomposition of the line, its five terms by name (U10's attribution). It must
    satisfy the identity exactly with every term >= 0, and equal the terms the line's revisions and shipments
    rebuild; the stored units_current must equal the rebuilt one; a line cancelled to 0 ships nothing."""
    where = f"{line.po}/{line.sku}"
    t = terms(line, revisions)
    bad = list(t.problems)
    if line.units_originally_requested < 1:
        bad.append(f"{where}: units_originally_requested {line.units_originally_requested} < 1")
    if line.units_current != t.current:
        bad.append(f"{where}: units_current {line.units_current}, the revisions rebuild {t.current}")
    if t.current == 0 and t.shipped:
        bad.append(f"{where}: cancelled to 0 and shipped {t.shipped}")
    missing = [k for k in FIVE if k not in stored]
    if missing:
        return bad + [f"{where}: the stored decomposition has no {', '.join(missing)}"]
    bad += [f"{where}: {k} = {stored[k]} < 0" for k in FIVE if stored[k] < 0]
    lhs = line.units_originally_requested - t.shipped
    rhs = (stored["retailer_reduction"] + stored["cinderhaven_reduction"] + stored["fill_failure"]
           - stored["over_ship"] - stored["retailer_increase"])
    if lhs != rhs:
        bad.append(f"{where}: originally_requested - shipped = {lhs}, the stored terms sum to {rhs}")
    bad += [f"{where}: stored {k} {stored[k]}, the revisions rebuild {getattr(t, k)}"
            for k in FIVE if stored[k] != getattr(t, k)]
    return bad


def immutable(before: dict, after: dict) -> list[str]:
    """units_originally_requested never changes across a regen: `before` and `after` map (po, sku) to it."""
    return [f"{po}/{sku}: units_originally_requested {before[(po, sku)]} -> {after[(po, sku)]}"
            for po, sku in sorted(before.keys() & after.keys()) if before[(po, sku)] != after[(po, sku)]]


def late_cancel_problems(rev: Revision, shipped: int, fined: bool) -> list[str]:
    """A late_cancel is retailer-initiated, a whole-order cancel_order, ships nothing and earns no fine."""
    bad = []
    if (rev.initiated_by, rev.revision_type) != ("retailer", "cancel_order"):
        bad.append(f"late_cancel on {rev.revision_date}: {rev.initiated_by} {rev.revision_type}, "
                   f"not retailer cancel_order")
    if shipped:
        bad.append(f"late_cancel on {rev.revision_date}: shipped {shipped}")
    if fined:
        bad.append(f"late_cancel on {rev.revision_date}: fined")
    return bad
