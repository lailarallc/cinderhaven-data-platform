"""The plant's finished goods and Q4 build beside the cash ledger's, across seeds (owner, 2026-12-24). PYTEST_DONT_REWRITE

LIKE FOR LIKE: A9.12 prints finished goods as the level the ledger reaches at each year's end, before the build, so an average is
never set beside it. Both sides are read the same way: the year's average of the shelf, and October's average less July's. The
ledger's are its own daily finished goods on A9.12's days (group 9); the world's are costing's weekly shelf at what its lots cost.
October less July was chosen after the figures were seen (DECISIONS, 2026-12-24); the ledger, on plan, gives it the same reading.

THE TOLERANCE RULE is 17(a)'s, as po_terms: one seed's reading is recorded and never failed, and the mean over a run's seeds sits
within z sd / sqrt(n) of the ledger's, the six legs a family of their own.

The gates that miss are on the red list under U10 until the close, where the ledger's method and A9.12 are restated once.
"""
from __future__ import annotations

import sys

YEARS = (2023, 2024, 2025)  # contract: not a registry value -- the window's years
FAMILY = "stock"
MILLION = 1e6  # contract: not a registry value -- the row prints $M

SQL = ("select snapshot_date, sum(value_at_actual)::float from costing.fct_inventory_snapshot "
       "where snapshot_date < '2026-01-01' group by 1")


def name(kind: str, year: int) -> str:
    return f"a912_{kind}[y{YEARS.index(year) + 1}]"


def readings(shelf: dict) -> dict[str, float]:
    """{gate: $M} from {day: $M on the shelf}. A year or a month with no reading is an error, never a pass."""
    out = {}
    for y in YEARS:
        days = [(d, v) for d, v in shelf.items() if d.year == y]
        month = {m: [v for d, v in days if d.month == m] for m in (7, 10)}
        if not (month[7] and month[10]):
            raise RuntimeError(f"the shelf has no reading in July or October {y}")
        out[name("finished_goods", y)] = sum(v for _, v in days) / len(days)
        out[name("q4_build", y)] = sum(month[10]) / len(month[10]) - sum(month[7]) / len(month[7])
    return out


def centres(bundle) -> dict[str, float]:
    """{gate: the ledger's own, $M}, on the line's own cash; the owners' note moves no stock."""
    assert bundle is not None            # loading the bundle is what verifies and imports the ledger
    return readings(sys.modules["group10_floors"]._daily()["fg"])


def measure(cur) -> dict[str, float]:
    cur.execute(SQL)
    return readings({d: v / MILLION for d, v in cur.fetchall()})
