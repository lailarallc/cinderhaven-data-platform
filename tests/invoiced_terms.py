"""A1.01's level on wholesale: shipped and invoiced dollars by window year, across seeds (owner, 2026-12-21, for review).
PYTEST_DONT_REWRITE

A1.01 is shipped and invoiced gross, so its wholesale part is read as each shipped unit at its order line's price, dated
by its PO, over retailers, distributors and small accounts (tests/company_character.py's `shipped`). Its centre is A1.01's
ladder less direct-to-consumer, the sum of A5.38's shares (generation/seed_ladder.account_dollars), in $M. Orders are
derived from it over A5.11's fill (seed_ladder.order_dollars), so what ships stands on the ladder only on average: one
seed's realised fill scatters about A5.11's, and the dollars with it. No seed can be held to the cent, which is why the
level is judged here and the order-side parity arms hold the derivation exactly.

THE TOLERANCE RULE, written before any world was read with it: 17(a)'s, as plant_terms and po_terms. One seed's reading
is recorded and never failed. The mean over a run's seeds sits within z sd / sqrt(n) of the centre, two-sided at
0.05 / 3: the three years are a family of their own, so they widen no gate registered before them, and no gate's width
moves with them. No band is typed and no factor is fitted: the width is the seeds' own spread. A year that misses is a
finding, sized, never a reason to move the centre.

`accounts` reads the same dollars account by account beside A5.38's shares. It is a report: no pass mark and no width. The
parity arms hold each account's ORDERS to its share, so an account whose sizes run out more or less than the average is
seen only here.

A PO placed in the window's last days that ships after it has no shipment line, so it carries no dollars here, as in
A1.01's own reading.
"""
from __future__ import annotations

import sys
from pathlib import Path

_GEN = str(Path(__file__).resolve().parents[1] / "generation")
if _GEN not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
    sys.path.append(_GEN)

import company_character as cc  # noqa: E402

YEARS = (1, 2, 3)  # contract: not a registry value -- the window's years
FAMILY = "invoiced"
WHOLESALE = ("retailer", "distributor", "small_account")
MILLION = 1e6  # contract: not a registry value -- dollars to $M

SQL = ("select extract(year from po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders)"
       " + 1, sum(invoiced) / %s from (" + " union all ".join(f"select po_date, invoiced from {cc.shipped(ch)}"
                                                             for ch in WHOLESALE) + ") w group by 1")


def name(year: int) -> str:
    return f"a101_wholesale_invoiced[y{year}]"


def centres(bundle) -> dict[str, float]:
    """{gate: A1.01's ladder less direct-to-consumer, $M}: every A5.38 account's dollars, summed (seed_ladder)."""
    from seed_ladder import MILLION as M, account_dollars
    shares = bundle.constant("group9_ledger", "SHARE")
    return {name(y): sum(account_dollars(a, y - 1, bundle) for a in shares) / M for y in YEARS}


def measure(cur) -> dict[str, float]:
    """{gate: the built world's wholesale invoiced $M}. A year with no reading is an error, never a pass."""
    cur.execute(SQL, (MILLION,))
    got = {name(y): float(v) for y, v in cur.fetchall() if y in YEARS}
    if len(got) != len(YEARS):
        raise RuntimeError(f"A1.01's wholesale dollars are read for every year; this world gives {sorted(got)}")
    return got


def accounts_sql() -> str:
    """(account, calendar year, invoiced $): each order's invoiced dollars as tests/trade_share.py reads them."""
    import trade_share as ts
    return (f"select acct, extract(year from po_date)::int, sum(v) from (select acct, po_date, v from {ts.RETAILER} r"
            f" union all select acct, po_date, v from {ts.DISTRIBUTOR} d"
            f" union all select 'small', po_date, v from {ts.SMALL} s) o group by 1, 2")


def account_shares(rows, bundle) -> dict[str, float]:
    """{"account year, reading": value} from accounts_sql()'s rows: every A5.38 account in every window year, its share of
    wholesale invoiced built and registered, %, and its dollars less A1.01's ladder through that share."""
    from seed_config import WINDOW_START
    from seed_ladder import SHARE_ACCOUNT, account_dollars
    shares = bundle.constant("group9_ledger", "SHARE")
    got: dict = {}
    for acct, year, dollars in rows:
        k = SHARE_ACCOUNT.get(acct, acct), year - WINDOW_START.year
        if k[1] in range(len(YEARS)):
            got[k] = got.get(k, 0.0) + float(dollars)
    if {a for a, _ in got} - set(shares):
        raise RuntimeError(f"accounts A5.38 does not name: {sorted({a for a, _ in got} - set(shares))}")
    out = {}
    for t in range(len(YEARS)):
        total = sum(v for (_, at), v in got.items() if at == t)
        if not total:
            raise RuntimeError(f"no wholesale dollars in window year {t + 1}")
        for a in shares:
            at = f"{a} {WINDOW_START.year + t}, "
            out[at + "built share, %"] = 100.0 * got.get((a, t), 0.0) / total
            out[at + "registered share, %"] = float(shares[a][t])
            out[at + "gap, $"] = got.get((a, t), 0.0) - account_dollars(a, t, bundle)
    return out


def accounts(cur, bundle) -> dict[str, float]:
    cur.execute(accounts_sql())
    return account_shares(cur.fetchall(), bundle)
