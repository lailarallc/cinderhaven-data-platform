"""A9.01's freight line on a built world: the registry's outbound freight, and what raw.wholesale_returns says the hauls back cost (ruling
20261223-1345, point 7). The platform has no P&L of its own, and raw no outbound freight: that part is the vendored ledger's.

A haul back falls in the year the goods were received. One still to come has no row and is in no year here (ruling 20261223-1700); one received on
the window's days of January 2026 is 2026's bill, which A9.01 does not print."""
from __future__ import annotations

from collections import Counter

YEARS = (2023, 2024, 2025)
MILLION = 1_000_000
RETURNS_SQL = "SELECT received_date, return_freight FROM raw.wholesale_returns"


def outbound(bundle) -> list[float]:
    """The line as A9.01 prints it, $ by year."""
    return [x * MILLION for x in dict(bundle.constant("group9_ledger", "opex")()["lines"])["freight"]]


def hauled_back(cur) -> list[float]:
    """What the hauls back cost, $ by year received."""
    cur.execute(RETURNS_SQL)
    cents: Counter = Counter()
    for day, freight in cur.fetchall():
        cents[day.year] += round(freight * 100)
    return [float(cents[y]) / 100 for y in YEARS]


def freight_line(bundle, cur) -> list[float]:
    return [out + back for out, back in zip(outbound(bundle), hauled_back(cur), strict=True)]
