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

This module is pure but for `defect_ledger`, the one read of truth.defect_ledger, which the carry-forward
register's product-data row compares with what product_master shows (plan U9's close-out): rows and measures are arguments, and every centre and floor comes from the vendored bundle
in the world run. Its messages name ledger ids, never a row's content.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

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


# ---------------------------------------------------------------- the world
#: The ledger as the check reads it. A row's financial impact is `expected_cost`, its cost when not caught (spec:06's
#: financial_impact; R10 derives the caught cost at read). A6.16's actor and quarter cells come from the row itself.
LEDGER_SQL = ("select injection_id, row_class, occurred_date, detected_date, expected_cost, actor, preventable_by, "
              "cost_if_caught, benchmark_detection_rate from truth.injection_ledger order by injection_id")

#: What one world cannot answer until U11 designs it. Each is a named failure in the world run, never a skip:
#: A6.08 needs whom each error costs, which no ledger column carries; orphans and 06:162's reconciliation need the
#: error_type -> consequence table map for the deduction, chargeback and dispute rows; A6.16 needs the exposure per
#: cell for manual vs EDI, partner type and SKU newness.
OWED_BY_U11 = ("A6.08: whom each error costs (no ledger column carries it)",
               "orphans and 06:162: the error_type -> consequence table map",
               "A6.16: exposure per cell for manual vs EDI, partner type and SKU newness")


def quarter(d: date) -> str:
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def read_ledger(conn) -> list[Row]:
    """The ledger's rows. A failed read re-raises by name, `from None`, so no driver message carries a row into red
    output (tests/acceptance/test_truth_leak.py proves the pattern)."""
    try:
        with conn.cursor() as cur:
            cur.execute(LEDGER_SQL)
            got = cur.fetchall()
    except Exception as e:
        raise RuntimeError(f"truth.injection_ledger read failed ({type(e).__name__})") from None
    return [Row(f"L{i}", cls, occ, det, float(cost) if cost is not None else 0.0, "",
                (("actor", actor), ("quarter", quarter(occ))), prev,
                None if cic is None else float(cic), None if bdr is None else float(bdr))
            for i, cls, occ, det, cost, actor, prev, cic, bdr in got]


CARRIES_SQL = "SELECT kind, item, amount, raised_against, taken_by FROM truth.payment_carries"
TAKEN_SQL = " UNION ALL ".join(f"SELECT deduction_id, remittance_id FROM raw.{c}_deductions" for c in ("retailer", "distributor"))

#: [(deduction, its day, its payment's day)] of the deductions a payment took before their day: none may (owner, 2026-12-25)
EARLY_SQL = " UNION ALL ".join(f"""SELECT d.deduction_id, d.deduction_date, r.received_date FROM raw.{c}_deductions d
    JOIN raw.{c}_remittances r USING (remittance_id) WHERE d.deduction_date > r.received_date""" for c in ("retailer", "distributor"))


def carry_problems(paired: dict, chargebacks: dict, carries: list[tuple], taken: dict) -> list[str]:
    """Payments whose net is not what raw and the carries make together, and carried deductions raw puts on another payment. `paired`:
    trade_share.pair()'s. A chargeback names no payment in raw, so without its carry its month's payment does not add up."""
    moved = defaultdict(Fraction)
    for kind, _item, amount, raised, by in carries:
        if kind == "chargeback":
            moved[raised] -= Fraction(amount)
            moved[by] += Fraction(amount)
    bad = [f"{rid}: its net is not its gross less what it took" for (a, m), (rid, _, _, gross, trade, net, residual, deducted) in sorted(paired.items())
           if gross - trade - residual - deducted - chargebacks.get((a, m), 0) - moved[rid] != net]
    return bad + [f"{item}: raw names another payment than the one that took it" for kind, item, _, _, by in carries
                  if kind == "deduction" and taken.get(item, "no such row") != by]


CLUB_SALES_SQL = """SELECT d.sku, d.week_ending, d.store_id, d.units_sold FROM raw.scan_data d JOIN raw.stores s USING (store_id)
                    WHERE s.retailer_id = 'RET-COSTCO'"""
CLUB_ARRIVALS_SQL = """SELECT l.sku, s.delivery_date, l.units_shipped FROM raw.retailer_shipment_lines l
                       JOIN raw.retailer_shipments s USING (shipment_id) JOIN raw.retailer_orders o USING (order_id)
                       WHERE o.retailer_id = 'RET-COSTCO' AND s.delivery_date IS NOT NULL"""
SALES_LOST_SQL = "SELECT sku, week_ending, store_id, units_wanted, units_sold FROM truth.sales_lost"


def club_problems(sales: dict, arrivals: list, lost: list) -> list[str]:
    """`sales` {(size, week, club): units} as raw has them, `arrivals` [(size, day, units)], `lost` [(size, week, club, wanted, sold)] as truth
    has them. No size sells more than has come. A shortened row is in raw at what truth says it sold, a week that has one has sold the last pack
    there was, and its clubs share what there was in proportion to what they wanted, to a pack."""
    came, weeks, short, bad = defaultdict(list), defaultdict(lambda: defaultdict(dict)), defaultdict(dict), []
    for sku, day, n in arrivals:
        came[sku].append((day, n))
    for (sku, week, club), n in sales.items():
        weeks[sku][week][club] = n
    for sku, week, club, wanted, sold in lost:
        short[sku, week][club] = wanted
        if sales.get((sku, week, club)) != sold:
            bad.append(f"{sku} {week}: raw does not sell what truth says it sold")
    for sku in sorted(weeks):
        gone = 0
        for week, clubs in sorted(weeks[sku].items()):
            before, gone = gone, gone + sum(clubs.values())
            have = sum(n for day, n in came[sku] if day <= week)
            if gone > have:
                bad.append(f"{sku} {week}: sold more than has arrived")
            if (sku, week) in short:
                if gone != have:
                    bad.append(f"{sku} {week}: sales were cut with stock left")
                asked = {c: short[sku, week].get(c, n) for c, n in clubs.items()}
                part = (have - before) / sum(asked.values())
                if any(abs(n - asked[c] * part) >= 1 for c, n in clubs.items()):
                    bad.append(f"{sku} {week}: a club's part is not its share of what there was")
    return bad


def defect_ledger(conn) -> set[tuple[str, str, str]]:
    """truth.defect_ledger as (sku, defect_type, field_name): every defect product_master was planted with."""
    with conn.cursor() as cur:
        cur.execute("SELECT sku, defect_type, field_name FROM truth.defect_ledger")
        return set(cur.fetchall())
