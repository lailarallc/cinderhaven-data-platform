"""A5.07's cancellations against the built world, across seeds (plan U10, for owner review). PYTEST_DONT_REWRITE

Two readings, each a count at one seed:
- the retailer-cancel floors a seed misses. A5.07 floors a kind of cancel at one a year where it expects three there, and at one
  over the window elsewhere (group10_floors.cancel_floor, which also gives the odds a correct world misses each);
- the POs the retailer cancelled for lateness (reason late_cancel), over the window (group10_floors.late_cancels).

THE TOLERANCE RULE, set before any world was read with it (2026-12-24). One seed's count is recorded and never failed: the row says
a miss is a draw, not a defect. The mean over a run's seeds sits within 1.96 standard errors of what the registry's own odds give,
two-sided. For the floors the variance is the odds' own, each floor an independent draw; for late cancels it is seed_runs'
poisson_band, as U18 ruled.

Cinderhaven's cancels are not read: they run light until U11 writes A5.10's data_defect rows (pre_registered_gates.OWED).
"""
from __future__ import annotations

import math

YEARS = (1, 2, 3)  # contract: not a registry value -- the window's years
KINDS = {"order_retailer": "cancel_order", "line_retailer": "cancel_line"}
FLOORS, LATE = "a507_retailer_floors_missed", "a507_late_cancels"

SQL = """
    select o.account, r.revision_type, r.reason_code,
           extract(year from o.po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders) + 1, count(*)
    from raw.po_revisions r
    join (select order_id, retailer_id as account, po_date from raw.retailer_orders
          union all select order_id, distributor_id, po_date from raw.distributor_orders
          union all select order_id, 'small', po_date from raw.small_account_orders) o
      on o.order_id = coalesce(r.order_id, r.distributor_order_id, r.n37_order_id)
    where r.initiated_by = 'retailer' and r.revision_type in ('cancel_order', 'cancel_line')
    group by 1, 2, 3, 4"""


def floors(bundle) -> dict[tuple, float]:
    """{(account, kind, year; None for the whole window): the odds a correct world shows none}, retailers' kinds only."""
    out = {}
    for (account, kind), v in bundle.constant("group10_floors", "cancel_floor")().items():
        if kind not in KINDS:
            continue
        by_year = {y: v["miss"][y - 1] for y in YEARS if v["per_year"][y - 1]}
        out.update({(account, kind, y): p for y, p in (by_year or {None: v["window_miss"]}).items()})
    return out


def missed(bundle, got: dict) -> list[tuple]:
    """The floors with no cancel. `got`: {(account, kind, year): cancels}."""
    seen = lambda a, k, y: sum(got.get((a, k, t), 0) for t in (YEARS if y is None else (y,)))  # noqa: E731
    return [f for f in floors(bundle) if not seen(*f)]


def floor_band(bundle, n: int) -> tuple[float, float]:
    odds = floors(bundle).values()
    half = 1.96 * math.sqrt(sum(p * (1 - p) for p in odds) / n)
    return sum(odds) - half, sum(odds) + half


def late_mean(bundle) -> float:
    late = bundle.constant("group10_floors", "late_cancels")
    return sum(late(y - 1)["total"] for y in YEARS)


def measure(cur, bundle, names: dict) -> dict[str, float]:
    """`names`: {account id: group 10's name}. No cancels at all is an error, never a count."""
    cur.execute(SQL)
    rows = cur.fetchall()
    if not rows:
        raise RuntimeError("no retailer cancels in raw.po_revisions: nothing to read A5.07 on")
    kind_of = {v: k for k, v in KINDS.items()}
    got = {}
    for account, kind, _why, year, n in rows:
        key = (names.get(account, account), kind_of[kind], year)
        got[key] = got.get(key, 0) + n
    strange = {a for a, _k, _y in got} - {a for a, _k, _y in floors(bundle)}
    if strange:
        raise RuntimeError(f"accounts A5.07 does not name: {sorted(strange)}")
    return {FLOORS: float(len(missed(bundle, got))), LATE: float(sum(n for *_x, why, _y, n in rows if why == "late_cancel"))}
