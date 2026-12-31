"""A4.02's three buckets on a built world, by year: a reading, with no pass mark (owner queue 20261223-2245, point 2). PYTEST_DONT_REWRITE

The bucket pool is A4.01's, retailers' and distributors' deductions and fines, plus the trade claims that should not have been made (A4.31).
Whose error is behind a deduction is truth's, so each share is a truth-derived figure. record() writes them to the truth-side store, under
output/ on this PC (gitignored), and nowhere else: nothing here prints, returns to a gate or reaches the run's record, and a GitHub lane does
not record them at all. The row prints no tolerance, so nothing is judged. Planted worlds: tests/test_a402_split.py.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import rate_queries as rq  # noqa: E402
import seed_trade_claims  # noqa: E402
from seed_error_injection import PARTNER_ERRORS  # noqa: E402

BUCKETS = ("partner", "cinderhaven", "structural")
#: A deduction's actor in truth, and whether its order really shipped short: the plant's short-pays have no error behind them, and bucket 3's
#: own short-ship rows keep off such orders (seed_assessment.happened)
SQL = """
    select '{c}', extract(year from d.deduction_date)::int, d.deduction_type, d.amount::float, e.actor, e.errors,
           exists (select 1 from raw.{c}_shipments s join raw.{c}_shipment_lines l using (shipment_id)
                   where s.order_id = d.order_id and l.units_shipped < l.units_ordered)
    from raw.{c}_deductions d left join (
        select deduction_id, max(actor) as actor, array_agg(error_type) as errors from truth.deduction_errors group by 1) e using (deduction_id)
    where d.deduction_date between %s and %s"""
FINES = "select extract(year from month)::int, sum(amount)::float from raw.{c}_chargebacks where month between %s and %s group by 1"
CARRIERS = ("retailer", "distributor")


def bucket(kind: str, actor: str | None, short: bool, types) -> str | None:
    """A4.02's map of actors to buckets. None: outside the pool, as slotting is, and a trade claim nobody got wrong."""
    if kind not in types and not (kind in rq.TRADE_TYPES and actor):
        return None
    if actor in PARTNER_ERRORS:
        return "partner"
    return "cinderhaven" if actor or (kind == "short_ship" and short) else "structural"


def split(rows, fines, types) -> dict[int, dict[str, float]]:
    """{year: {bucket: share of the pool's dollars}}. `rows` [(year, type, dollars, actor or None, its order shipped short)]; `fines`
    [(year, dollars)], every one an event of Cinderhaven's or its carrier's."""
    got = defaultdict(lambda: dict.fromkeys(BUCKETS, 0.0))
    for year, kind, amount, actor, short in rows:
        if b := bucket(kind, actor, short, types):
            got[year][b] += amount
    for year, amount in fines:
        got[year]["cinderhaven"] += amount
    return {y: {b: v / sum(by.values()) for b, v in by.items()} for y, by in sorted(got.items()) if sum(by.values())}


def wrong_part(row, over: float) -> tuple:
    """A row of SQL as split() takes it: a trade claim at the dollars its errors are worth, never its right part."""
    _carrier, year, kind, amount, actor, errors, short = row
    if kind in rq.TRADE_TYPES and errors:
        amount = sum(seed_trade_claims.parts(amount, errors, over).values())
    return year, kind, amount, actor, short


def read(cur, types, over: float) -> dict[int, dict[str, float]]:
    rows, fines = [], []
    for c in CARRIERS:
        cur.execute(SQL.format(c=c), rq.WINDOW)
        rows += [wrong_part(r, over) for r in cur.fetchall()]
        cur.execute(FINES.format(c=c), rq.WINDOW)
        fines += cur.fetchall()
    return split(rows, fines, types)


def record(seed: int, connect, store) -> None:
    """One world's split into the truth-side store. `connect`: a connection as the validator role. A failure is named, never quoted."""
    import realism_bundle
    try:
        with connect() as conn, conn.cursor() as cur:
            b = realism_bundle.load()
            got = read(cur, frozenset(b.constant("group10_floors", "A1017_MEAN")), seed_trade_claims.overbilled(b))
    except Exception as e:
        raise RuntimeError(f"A4.02's split was not read ({type(e).__name__})") from None
    for year, by in got.items():
        for b, share in by.items():
            store.write(f"a402_split[{year} {b}]", seed, share)
