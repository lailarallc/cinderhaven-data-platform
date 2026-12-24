"""A6.22's solve: the share of trigger events that must become a deduction for buckets 1 and 2 to carry their dollars.

Pure: no database, no draw, called by no seeder yet (plan U11, slice 1). The dollars come first. A year's pool is A4.01's
rate on gross invoiced of every channel (A1.03); buckets 1 and 2 take A4.32's shares of each of A4.05's ten types, to the cent (bucket 3 is
seed_deductions'). A part's dollars over A10.17's mean are the deductions it needs. The probability is what joins those to
the events the caller counted.

The buckets are solved apart, by who made the mistake (A4.02: a retailer's or a distributor's error is bucket 1; staff's, a
supplier's or a carrier's is bucket 2). So a retailer's miscount carries bucket 1's miscounts and nothing else, and no
Cinderhaven event carries a retailer's error.

A part with two triggers has one pool and two unknowns. Both move from their starting values by the same amount, which lands
inside the bound whenever any pair of probabilities does. A solved value outside A6.22's bound, or that is no probability,
stops the run: OutsideBound names every type and year. Do not widen the bound, move an event rate or drop a type to pass it
(spec DECISIONS#A6.22).

Two kinds of part come back with their dollars and no probability:
- HELD: Cinderhaven's short-ships. seed_deductions.in_pool already puts the plant's at exactly this part of the pool, so
  solving for them would carry them twice.
- no trigger: every part A6.22 names no event for. Something else must write it, or the pool falls short by that much.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from seed_config import A622_BOUND, A622_START, WINDOW_START
from seed_ladder import CENTS, PERCENT, cents

RETAILER_ERROR, CINDERHAVEN_CAUSED = 1, 2    # A4.02's buckets
#: A6.22's triggers by the (A4.05 type, bucket) each one is deducted as
TRIGGERS = {("late_otif", CINDERHAVEN_CAUSED): ("late_shipment",),
            ("damaged_unsaleables", CINDERHAVEN_CAUSED): ("unsaleable_at_receipt",),
            ("receiving_miscount", RETAILER_ERROR): ("miscount",),
            ("label_pallet_asn", CINDERHAVEN_CAUSED): ("asn_error", "label_fault"),
            ("pricing_error", CINDERHAVEN_CAUSED): ("price_mismatch",)}
HELD = {("short_ship", CINDERHAVEN_CAUSED): "short_line"}      # its trigger, once the solve replaces in_pool
BOUND = abs(A622_BOUND)
ROUNDING = 1e-9                          # a solved value on the bound's edge is inside it


@dataclass(frozen=True)
class Solved:
    """One type's part in one bucket and year. `probability` {trigger: P}, empty when the part is held, has no trigger or
    has no event."""
    kind: str
    bucket: int
    year: int
    dollars: float
    deductions: float                    # dollars over A10.17's mean, not rounded: P x events x mean is the dollars
    events: dict = field(default_factory=dict)
    probability: dict = field(default_factory=dict)

    @property
    def triggered(self) -> bool:
        return (self.kind, self.bucket) in TRIGGERS

    @property
    def problem(self) -> str | None:
        """Why this part stops the run, or None."""
        name = f"{self.kind} (bucket {self.bucket}) {self.year}"
        if not self.triggered or not self.dollars:
            return None
        if not self.probability:
            return f"{name}: ${self.dollars:,.2f} to carry and no trigger event"
        bad = [f"{t} solves to {p:.3f}, allowed {low(t):.2f} to {high(t):.2f}" for t, p in self.probability.items()
               if not low(t) - ROUNDING <= p <= high(t) + ROUNDING]
        return f"{name}: " + "; ".join(bad) if bad else None


class OutsideBound(RuntimeError):
    """A6.22's stop. `rows` holds every part solved, `problems` the ones outside the bound."""

    def __init__(self, rows: list[Solved]):
        self.rows, self.problems = rows, [r.problem for r in rows if r.problem]
        super().__init__(f"A6.22: {len(self.problems)} outside +/-{BOUND} of the starting value: " + " | ".join(self.problems))


def low(trigger: str) -> float:
    return max(0.0, A622_START[trigger] - BOUND)


def high(trigger: str) -> float:
    return min(1.0, A622_START[trigger] + BOUND)


def needed(invoiced: list[float], b) -> list[dict[tuple[str, int], int]]:
    """[{(type, bucket): cents}] by window year: what buckets 1 and 2 carry on that year's gross invoiced dollars, every channel's. The parts
    sum to the two buckets' share of A4.01's pool to the cent, by largest remainder."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    points, weights = int(PERCENT), g10("A432_WEIGHTS")
    part = {(k, bucket): Fraction(share * weights[k][bucket - 1], points) for k, share in g10("A405_SHARE").items()
            for bucket in (RETAILER_ERROR, CINDERHAVEN_CAUSED)}
    ours = sum(part.values())                        # % of the pool
    return [b.largest_remainder({k: v * points / ours for k, v in part.items()}, cents(dollars * rate * float(ours) / PERCENT))
            for dollars, rate in zip(invoiced, g10("OPDED"), strict=True)]


def solved(events: dict[str, list[float]], invoiced: list[float], b) -> list[Solved]:
    """Every part and window year, whatever it solves to. `events` {A6.22 trigger: count by window year}, from any source:
    the registry's rates or a built world's rows. `invoiced` gross invoiced dollars by window year, every channel's."""
    if unknown := set(events) - {t for ts in TRIGGERS.values() for t in ts}:
        raise KeyError(f"not a trigger this solves for: {sorted(unknown)} (held already: {sorted(HELD.values())})")
    mean, out = b.constant("group10_floors", "A1017_MEAN"), []
    for t, parts in enumerate(needed(invoiced, b)):
        for (kind, bucket), amount in parts.items():
            deductions = amount / CENTS / mean[kind]
            count = {k: events[k][t] for k in TRIGGERS.get((kind, bucket), ()) if k in events and events[k][t]}
            move = ((deductions - sum(n * A622_START[k] for k, n in count.items())) / sum(count.values())) if count else 0.0
            out.append(Solved(kind, bucket, WINDOW_START.year + t, amount / CENTS, deductions, count,
                              {k: A622_START[k] + move for k in count}))
    return out


def solve(events: dict[str, list[float]], invoiced: list[float], b) -> list[Solved]:
    """solved(), or OutsideBound when any part in any year needs a probability A6.22 does not allow."""
    rows = solved(events, invoiced, b)
    if any(r.problem for r in rows):
        raise OutsideBound(rows)
    return rows
