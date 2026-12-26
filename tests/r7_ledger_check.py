"""The R7 ledger check (spec:06 §Acceptance tests; 03:172; plan U7). PYTEST_DONT_REWRITE

Scores truth.injection_ledger's injected errors. Its rows with row_class 'price_integrity' (U9's clamp rows,
07's MAP violations: spec DECISIONS#u7-start item 16) leave every share, ratio and spread by rule.
One error can hold many rows: a stale price-file entry has one for each line it underbilled (owner, 2026-12-02). Every count here is
of distinct errors, and `scored` is the one place that says so (owner queue 20261223-1730). Checks on a row read `injected`.
truth.corruption_ledger is scored separately, never pooled with it (06:185).

- Every injection maps to a queryable consequence in `raw`: no orphan.
- A6.07's undetected share, by count and by dollars separately. Late-y3 rows censored at window end leave both
  the numerator and the denominator (u7-start 15(c)).
- A6.16's spread floor on each of its dimensions, as the highest cell error rate over the lowest, so a near-uniform
  spread fails.
- A6.08's ratio of retailer-favoring to vendor-favoring errors, by dollars and by count.
- A6.09's mix and A6.17's repeats, both by count.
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
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction

SCORED = "injected_error"
#: Errors that arrive with a notice and could not go unfound: in the ledger, outside A6.07 and what A6.09 divides (owner, 2026-12-24)
ANNOUNCED = ("card_dispute",)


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
    resolution: str | None = None       # A6.09's, None while unresolved
    recurrence_of: str | None = None    # the ledger id of the defect this one repeats (A6.17)
    error_key: str | None = None        # shared by the rows of one error; None where a row is its own error
    error_type: str | None = None       # truth.injection_ledger's own: what a repeat can be of


def injected(rows):
    """The injected rows, one a consequence: for a check on each row, never for a count of errors."""
    return [r for r in rows if r.row_class == SCORED]


def scored(rows):
    """The injected errors, one record each: rows that share an error key are one, dated by the first, their dollars summed."""
    errors: dict = {}
    for r in injected(rows):
        errors.setdefault(r.error_key or (r.ledger_id,), []).append(r)
    out = []
    for lines in errors.values():
        first = min(lines, key=lambda r: r.injected_date)
        if any(replace(r, ledger_id=first.ledger_id, injected_date=first.injected_date, financial_impact=first.financial_impact) != first
               for r in lines):
            raise ValueError(f"{first.ledger_id}: the rows of one error disagree on more than their day and dollars")
        out.append(replace(first, financial_impact=sum(r.financial_impact for r in lines)))
    return out


@dataclass(frozen=True)
class Judged:
    """What a tool's findings are worth. `share` is of the ledger's errors, (by count, by dollars); the other two hold findings."""
    share: tuple[float, float]
    no_cost: frozenset
    false: frozenset


def judged(findings, rows, places, uncharged) -> Judged:
    """A finding is (error type, raw table, *key): one shipment can be late and badly announced, and be charged for one of them. `places` maps
    the finding each ledger row answers to, to its ledger id; `uncharged` is read_uncharged's. A finding on a listed event is true with no
    cost: never false, and in neither side of the ledger's share (owner queue 20261223-1900)."""
    findings, uncharged = frozenset(findings), frozenset(uncharged)
    if uncharged & places.keys():
        raise ValueError("an event is both in the ledger and listed as drawing no charge")
    key = lambda r: r.error_key or (r.ledger_id,)  # noqa: E731
    ids = {places[f] for f in findings & places.keys()}
    hit = {key(r) for r in injected(rows) if r.ledger_id in ids}
    whole, found = scored(rows), scored([r for r in rows if key(r) in hit])
    dollars = lambda errors: sum(r.financial_impact for r in errors)  # noqa: E731
    return Judged((len(found) / len(whole), dollars(found) / dollars(whole)), findings & uncharged, findings - uncharged - places.keys())


def orphans(rows, consequence_ids) -> list[str]:
    """Each injection whose consequence the world run did not find in `raw`."""
    return [f"{r.ledger_id}: no queryable consequence" for r in injected(rows) if r.ledger_id not in consequence_ids]


def r10_columns(rows) -> list[str]:
    return [f"{r.ledger_id}: no {c}" for r in injected(rows)
            for c in ("preventable_by", "cost_if_caught", "benchmark_detection_rate") if getattr(r, c) is None]


def undetected_share(rows, censored, whole=False) -> tuple[float, float]:
    """(by count, by dollars), of the errors that could go unfound: A6.07's 30% and 20%. `whole`: over every error, the announced ones too. Whatever
    prints one prints the other beside it (owner, 2026-12-24). `censored(row)` is 15(c)'s rule: such a row leaves both sides."""
    kept = [r for r in scored(rows) if not censored(r) and (whole or r.error_type not in ANNOUNCED)]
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


def resolution_mix(rows) -> dict[str, float]:
    """A6.09: each resolution's share of the errors that have one, the announced ones aside. An error unresolved at window end is in neither side."""
    got = Counter(r.resolution for r in scored(rows) if r.resolution is not None and r.error_type not in ANNOUNCED)
    return {k: n / got.total() for k, n in got.items()}


#: A6.17's kinds, by error type (owner queue 20261224-0150, for owner review). Planted: a record of Cinderhaven's own is behind each. A setup error is
#: read (charged_again). Out: ship notices (no record finer than the partner), late loads, the partners' and carriers' own errors
REPEATS_PLANTED = ("over_ship", "price_tier")


def repeat_share(rows, days: int) -> float:
    """A6.17 on the kinds that are planted: of the errors found and not corrected at source, the share that struck again within `days` of
    being found. tests/fixtures/repeat_expectation.json has what a right world reads: far under 45%, because a small
    shop seldom takes the size again in time."""
    rows = [r for r in rows if r.error_type in REPEATS_PLANTED]
    errors = scored(rows)
    found = {r.ledger_id: r.detected_date for r in injected(rows) if r.detected_date and r.resolution != "corrected"}
    again = {r.recurrence_of for r in errors if r.recurrence_of in found and 0 <= (r.injected_date - found[r.recurrence_of]).days <= days}
    base = [r for r in errors if r.detected_date and r.resolution != "corrected"]
    if not base:
        raise ValueError("no error found and left uncorrected: the share is undefined")
    return len(again) / len(base)


def charged_again(errors, days: int) -> float:
    """A6.17 read on setup errors, which stand until the partner's file is right (A6.01) and are never planted twice. `errors`: [(the day it was found
    or None, the first day the file is right, [the ship day of each load charged for it])]. The share of those found that a later load is charged
    for within `days`. A charge on a file already right is no repeat and is refused."""
    found = [(seen, right, loads) for seen, right, loads in errors if seen]
    if not found:
        raise ValueError("no setup error found: the share is undefined")
    if any(d >= right for _, right, loads in found for d in loads):
        raise ValueError("a load is charged for a setup error after the file was put right")
    return sum(any(0 < (d - seen).days <= days for d in loads) for seen, _, loads in found) / len(found)


def budget(rows, gross_by_year) -> dict[int, float]:
    """A6.11: the injected rows' financial impact by injection year over that year's gross (A1.03)."""
    spent: dict = {}
    for r in scored(rows):
        spent[r.injected_date.year] = spent.get(r.injected_date.year, 0.0) + r.financial_impact
    return {y: spent.get(y, 0.0) / g for y, g in gross_by_year.items()}


def unreconciled(rows, raw_amounts, to_come=None) -> list[str]:
    """06:162: each row's financial impact equals, to the cent, what its consequence type writes in `raw`.
    `raw_amounts` maps a ledger id to that amount; a row the world run found nothing for fails. `to_come` maps one to the dollars truth marks
    `not_in_raw`: an empty amount in raw is then a cost to come and no mismatch, and any dollars raw does hold are the rest."""
    bad = []
    for r in injected(rows):
        got, later = raw_amounts.get(r.ledger_id), (to_come or {}).get(r.ledger_id, 0)
        if later:
            got = (got or 0) + later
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
              "cost_if_caught, benchmark_detection_rate, resolution, recurrence_of, error_key, error_type from truth.injection_ledger order by injection_id")

#: What one world cannot answer until U11 designs it. Each is a named failure in the world run, never a skip:
#: A6.08 needs whom each error costs, which no ledger column carries; orphans and 06:162's reconciliation need the
#: error_type -> consequence table map for the deduction, chargeback and dispute rows; A6.16 needs the exposure per
#: cell for manual vs EDI, partner type and SKU newness.
OWED_BY_U11 = ("A6.08: whom each error costs (no ledger column carries it)",
               "orphans and 06:162: the error_type -> consequence table map",
               "A6.16: exposure per cell for manual vs EDI, partner type and SKU newness",
               # ruling 20261223-0040, part 1: provisional to U11's close. A partner's own error and an item-setup error are never
               # caught before they cost something, so the row's 25% cannot hold on the whole ledger
               "A6.09: the whole ledger's `corrected` share is 20 to 22.5% at most, under the row's 25%; it passes only if every "
               "hand-keyed slip (445) is corrected first",
               "A6.07 and A6.09 count errors that cost something or were caught. Events that went wrong and drew no charge are listed in "
               "truth.uncharged_events beside them, and the owner's close table says so (owner queue 20261223-1900). An event caught in time leaves "
               "no failure in raw and no row registers how many, so none is named",
               "A6.12 has no caught cost for goods spoiled on the road, so a carrier's damage is in truth.deduction_errors and not in the ledger, "
               "and one nobody charged for is not listed",
               "A6.04's lost proof of delivery: nothing is planted. raw.retailer_dispute_evidence shows it on a retailer's dispute (a POD "
               "row not submitted, on a load that was delivered), but no row gives it a cost, a caught cost (A6.12), a control or a day it "
               "is found (A6.10), and the dollars belong to what is behind the deduction, so it is not a stream of the last ledger step yet",
               "A4.02: the partner's own share of the bucket pool is 19.1 / 18.4 / 17.5% at the registry's rates against the row's 20%, no tolerance "
               "registered. tests/a402_split.py reads it on this PC's seed 0; a GitHub run cannot give the 30 seeds' figure without publishing truth",
               "the cross-seed gate dispute_recovery_blended fails until A4.07 is restated and signed: its centre is the row's 32.8%, and a "
               "dispute's outcome now depends on whether the deduction was valid (owner, 2026-12-20). Its red-list entry needs 30 seeds",
               "A6.17: repeat_share reads 0 against 45%: the world plants no repeat; errors strike independently (owner queues 20261223-2358, "
               "20261224-0150). Over-shipped lines and wrong tiers are planted after LEDGER_ON has passed once; setup errors are read (charged_again)",
               "the eight bucket3_alone_spike gates wait for their centres (tests/spike_expectation.py, seeds 1870 to 1933): drawn once, after U10 closes, "
               "on the code the 30-seed run will use, before that run is read",
               "A2.14's wrong case pack (5%) and wrong net content (4%) are not planted: no row gives the size of the error, and the "
               "readers of `case_pack_qty` are not all sized",
               "A8.04's $15 fee on a lost card dispute is in no raw row (raw.shopify_chargebacks has no fee column), about $26,680 over the window at the "
               "registry's rates; A9.01 prints it. For U10 or Phase 4 to place",
               "the last ledger step is off (seed_error_injection.LEDGER_ON): no setup error, over-shipped line, late load, ship "
               "notice, lost card dispute, partner's deduction, wrong price tier or retailer's stale price file has a ledger row, and "
               "raw.error_events is empty, until A6.07 is solved over the whole ledger with U11's last stream in")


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
                None if cic is None else float(cic), None if bdr is None else float(bdr),
                how, None if again is None else f"L{again}", key, kind)
            for i, cls, occ, det, cost, actor, prev, cic, bdr, how, again, key, kind in got]


def read_uncharged(conn) -> set[tuple]:
    """truth.uncharged_events as `judged` reads findings. As read_ledger, no driver message leaves here."""
    try:
        with conn.cursor() as cur:
            cur.execute("select event_type, target_table, row_key from truth.uncharged_events")
            return {(kind, table, *key) for kind, table, key in cur.fetchall()}
    except Exception as e:
        raise RuntimeError(f"truth.uncharged_events read failed ({type(e).__name__})") from None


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
CLUB_ARRIVALS_SQL = """SELECT l.sku, s.ship_date, s.delivery_date, l.units_shipped, l.units_shipped - ol.units_current,
                              (SELECT coalesce(sum(r.units_returned), 0) FROM raw.wholesale_returns r WHERE r.retailer_shipment_id = l.shipment_id AND r.sku = l.sku)
                       FROM raw.retailer_shipment_lines l
                       JOIN raw.retailer_shipments s USING (shipment_id) JOIN raw.retailer_orders o USING (order_id)
                       JOIN raw.retailer_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku
                       WHERE o.retailer_id = 'RET-COSTCO' AND s.delivery_date IS NOT NULL"""
SALES_LOST_SQL = "SELECT sku, week_ending, store_id, units_wanted, units_sold FROM truth.sales_lost"


def club_arrivals(rows, due, small_goes_back: bool = False) -> list[tuple]:
    """CLUB_ARRIVALS_SQL's (size, day it left, day it landed, units shipped, units over the PO, units back) as [(size, day it landed, units a club could sell)].
    Goods over that go back are never sold. A load of more than a case always goes back (A5.13's own-pack slip), so one with no return yet is on its way, past
    the window's end. An own-pack load the shelf cut to a case or less looks like a case kept until it is back: raw cannot tell the two apart where `due`,
    (day it left, day it landed) -> the day a load is back, is past the window. `small_goes_back` reads those as going back."""
    from seed_config import ALL_PRODUCTS, WINDOW_END
    pack = {p["sku"]: p["case_pack_qty"] for p in ALL_PRODUCTS}

    def gone(sku, left, day, over, back):
        still_out = over > pack[sku] or small_goes_back and over > 0 and due(left, day) > WINDOW_END
        return int(back or (over if still_out else 0))
    return [(sku, day, n - gone(sku, left, day, over, back)) for sku, left, day, n, over, back in rows]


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
