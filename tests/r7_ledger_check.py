"""The R7 ledger check (spec:06 §Acceptance tests; 03:172; plan U7). PYTEST_DONT_REWRITE

Scores truth.injection_ledger's injected errors. Its rows with row_class 'price_integrity' (U9's clamp rows,
07's MAP violations: spec DECISIONS#u7-start item 16) leave every share, ratio and spread by rule.
truth.corruption_ledger is scored separately, never pooled with it (06:185).

- Every injection maps to a queryable consequence in `raw`: no orphan.
- A6.07's undetected share, by count and by dollars separately. Late-y3 rows censored at window end leave both
  the numerator and the denominator (u7-start 15(c)).
- A6.16's spread floor on each of its dimensions, as the highest cell error rate over the lowest, so a near-uniform
  spread fails.
- A6.08's ratio of retailer-favoring to vendor-favoring errors, by dollars and by count.
- A6.11's error budget, the ledger's financial impact over A1.03's gross, by year.
- Each row's financial impact reconciles, to the cent, to what its consequence type writes in `raw` (06:162).
- R10's columns: every injected_error row carries `cost_if_caught`, `benchmark_detection_rate` and
  `preventable_by` (u7-start 16(a): the CHECK is preventable_by NOT NULL where row_class = 'injected_error').

A seed-0-tuned share is tested on its cross-seed mean (u7-start 17(a)): centre from the registry, width
1.96 sd / sqrt(n) with sd measured across the seeds. A single seed's miss is recorded, never failed.

This module is pure: rows and measures are arguments, and every centre and floor comes from the vendored bundle
in the world run. Its messages name ledger ids, never a row's content.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

SCORED = "injected_error"


@dataclass(frozen=True)
class Row:
    ledger_id: str
    row_class: str
    injected_date: date
    detected_date: date | None
    financial_impact: float
    favors: str                         # whom the error costs: "cinderhaven" (retailer-favoring) or "partner"
    cells: tuple = ()                   # ((dimension, cell), ...) for A6.16's spread
    preventable_by: str | None = None
    cost_if_caught: float | None = None
    benchmark_detection_rate: float | None = None


def scored(rows):
    return [r for r in rows if r.row_class == SCORED]


def orphans(rows, consequence_ids) -> list[str]:
    """Each injection whose consequence the world run did not find in `raw`."""
    return [f"{r.ledger_id}: no queryable consequence" for r in scored(rows) if r.ledger_id not in consequence_ids]


def r10_columns(rows) -> list[str]:
    return [f"{r.ledger_id}: no {c}" for r in scored(rows)
            for c in ("preventable_by", "cost_if_caught", "benchmark_detection_rate") if getattr(r, c) is None]


def undetected_share(rows, censored) -> tuple[float, float]:
    """(by count, by dollars). `censored(row)` is 15(c)'s rule: such a row leaves both sides."""
    kept = [r for r in scored(rows) if not censored(r)]
    if not kept:
        raise ValueError("no uncensored injected rows: the share is undefined")
    hid = [r for r in kept if r.detected_date is None]
    dollars = sum(r.financial_impact for r in kept)
    return len(hid) / len(kept), sum(r.financial_impact for r in hid) / dollars


def spreads(rows, exposure) -> dict[str, float]:
    """A6.16: per dimension, the highest cell error rate over the lowest. `exposure` maps (dimension, cell) to the
    opportunities in that cell (lines, documents, SKU-weeks), so a rate is errors / exposure. A cell with exposure
    and no error has rate 0 and makes the spread infinite; a dimension with one cell has no spread (1.0)."""
    errors: dict = {}
    for r in scored(rows):
        for cell in r.cells:
            errors[cell] = errors.get(cell, 0) + 1
    out: dict = {}
    for (dim, cell), n in exposure.items():
        if n <= 0:
            raise ValueError(f"{dim}/{cell}: exposure {n}")
        out.setdefault(dim, []).append(errors.get((dim, cell), 0) / n)
    return {dim: (math.inf if min(v) == 0 and max(v) > 0 else (max(v) / min(v) if min(v) else 1.0))
            for dim, v in out.items()}


def spread_problems(rows, exposure, floors) -> list[str]:
    """`floors` maps each of A6.16's dimensions to its floor; a dimension the world did not measure fails."""
    got = spreads(rows, exposure)
    bad = [f"{dim}: not measured" for dim in sorted(floors) if dim not in got]
    return bad + [f"{dim}: spread {got[dim]:.3g}x under A6.16's floor" for dim in sorted(floors)
                  if dim in got and got[dim] < floors[dim]]


def favor_ratio(rows) -> tuple[float, float]:
    """A6.08: retailer-favoring over vendor-favoring, (by dollars, by count)."""
    mine = [r for r in scored(rows) if r.favors == "cinderhaven"]
    theirs = [r for r in scored(rows) if r.favors == "partner"]
    if not theirs:
        raise ValueError("no vendor-favoring error: the ratio is undefined")
    return (sum(r.financial_impact for r in mine) / sum(r.financial_impact for r in theirs),
            len(mine) / len(theirs))


def budget(rows, gross_by_year) -> dict[int, float]:
    """A6.11: the injected rows' financial impact by injection year over that year's gross (A1.03)."""
    spent: dict = {}
    for r in scored(rows):
        spent[r.injected_date.year] = spent.get(r.injected_date.year, 0.0) + r.financial_impact
    return {y: spent.get(y, 0.0) / g for y, g in gross_by_year.items()}


def unreconciled(rows, raw_amounts) -> list[str]:
    """06:162: each row's financial impact equals, to the cent, what its consequence type writes in `raw`.
    `raw_amounts` maps a ledger id to that amount; a row the world run found nothing for fails."""
    bad = []
    for r in scored(rows):
        got = raw_amounts.get(r.ledger_id)
        if got is None or round(got, 2) != round(r.financial_impact, 2):
            bad.append(f"{r.ledger_id}: financial_impact does not reconcile to raw ({'none found' if got is None else 'differs'})")
    return bad


def seed_band(centre: float, per_seed: list[float], z: float = 1.96) -> tuple[bool, float, float, float]:
    """17(a): (passed, cross-seed mean, lo, hi), the band centred on the registry's value with width
    z sd / sqrt(n), sd measured across the seeds."""
    n = len(per_seed)
    if n < 2:
        raise ValueError("a cross-seed band needs at least two seeds")
    mean = sum(per_seed) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in per_seed) / (n - 1))
    half = z * sd / math.sqrt(n)
    return centre - half <= mean <= centre + half, mean, centre - half, centre + half
