"""A4.01's deduction rate and A4.14's trade rate, as the suites measure them (plan U7). PYTEST_DONT_REWRITE

Slotting sits outside both (U18 Q5): its share of deductions is A4.29's, and A4.14's value excludes it. Each rate counts
only the types its row names, so a slotting row cannot enter either. Rows are (type, dollars).
"""
from __future__ import annotations

#: The deduction a promotion settles through; scan-back and MCB settlements take A4.14's other rows when U11 writes them.
TRADE_TYPES = frozenset({"promo_billback"})


def deduction_rate(rows, gross: float, types) -> float:
    """`types`: A4.05's ten, read from the bundle."""
    return sum(float(v) for t, v in rows if t in types) / gross


def trade_rate(rows, gross: float, types=TRADE_TYPES) -> float:
    return sum(float(v) for t, v in rows if t in types) / gross


def slotting_counted(rate, rows, gross: float, types) -> bool:
    """Whether adding a slotting row moves the rate."""
    return rate([*rows, ("slotting", gross)], gross, types) != rate(rows, gross, types)


# ---------------------------------------------------------------- the world
WINDOW = ("2023-01-01", "2025-12-31")


#: every table a retailer's or a distributor's deduction or fine sits in: (table, its type column, its day)
TABLES = (("raw.retailer_deductions", "deduction_type", "deduction_date"),
          ("raw.distributor_deductions", "deduction_type", "deduction_date"),
          ("raw.retailer_chargebacks", "reason", "month"), ("raw.distributor_chargebacks", "reason", "month"))
#: a chargeback's reason as one of A4.05's ten types (ruling 20261223-0015): every reason the seeders can write, and no other
CHARGEBACK_TYPE = {"late_delivery": "late_otif", "late_fee": "late_otif", "short_case_fine": "late_otif",
                   "label_fine": "label_pallet_asn", "asn_fine": "label_pallet_asn"}


class UnmappedReason(LookupError):
    """A chargeback whose reason names none of A4.05's types: dropping it would under-read A4.01 without a word."""


def typed(table: str, kind: str) -> str:
    """The row's deduction type: a deduction's own, a chargeback's through CHARGEBACK_TYPE."""
    if not table.endswith("_chargebacks"):
        return kind
    if kind not in CHARGEBACK_TYPE:
        raise UnmappedReason(f"{table}: no A4.05 type for the reason {kind!r}")
    return CHARGEBACK_TYPE[kind]


def read_by_year(conn) -> tuple[dict, dict]:
    """({year: [(type, dollars)]}, {year: gross}), the window's years only: deductions by the day they were taken and
    chargebacks by their month, retailers and distributors, against gross invoiced on every channel (A1.03), each read as
    company_character.CHANNELS reads it for A1.01 and A8.01."""
    import company_character as cc
    rows, gross = {}, {}
    with conn.cursor() as cur:
        cur.execute(" UNION ALL ".join(f"SELECT '{t}', extract(year FROM {day})::int, {kind}, amount FROM {t} WHERE {day} BETWEEN %s AND %s"
                                       for t, kind, day in TABLES) + " ORDER BY 1, 2, 3, 4", WINDOW * len(TABLES))
        for table, y, kind, v in cur.fetchall():
            rows.setdefault(y, []).append((typed(table, kind), v))
    for channel in cc.CHANNELS:
        got = cc.read_channel(conn, channel)
        if missing := [y for y in cc.WINDOW if not got.get(y)]:
            raise RuntimeError(f"no {channel} dollars in {missing}: A1.03's gross is every channel's")
        for y, v in got.items():
            gross[y] = gross.get(y, 0.0) + v
    return rows, gross


def read_rows(conn) -> list:
    """Every deduction and chargeback of the window, as (type, dollars)."""
    return [r for _, year in sorted(read_by_year(conn)[0].items()) for r in year]


def read_gross(conn) -> float:
    """Gross invoiced over the window, every channel (A1.03): A4.01's denominator, and A4.14's."""
    return sum(read_by_year(conn)[1].values())


# ---------------------------------------------------------------- A4.01's level, on the average of the datasets (owner, 2026-12-30)
#: THE TOLERANCE RULE, half of A4.01's first printed step and never moved since: an eighth of a point. Until 2026-12-30 it was put to each dataset alone. The
#: signed row says the check is on the average of the datasets, so seed_runs.py's three gates judge that average, a year each, and one dataset is read.
ROOM = 0.00125  # contract: not a registry value -- half of A4.01's printed quarter point
PCT = 100.0  # contract: not a registry value -- a share as a percent


def a401_name(t: int) -> str:
    return f"a401_deduction_rate[y{t + 1}]"


def a401_bands(row) -> dict[str, tuple[float, float]]:
    """{gate: (low, high)}, % of gross: A4.01's `row` (shares of gross), ROOM either side."""
    return {a401_name(t): (PCT * (want - ROOM), PCT * (want + ROOM)) for t, want in enumerate(row)}


def a401_rates(rows: dict, gross: dict, types, first: int, years: int) -> dict[str, float]:
    """{gate: the dataset's operational deduction rate, % of gross}. A year with no gross, or none of the row's deductions, is an error and never a reading."""
    out = {}
    for t in range(years):
        y = first + t
        if not gross.get(y):
            raise RuntimeError(f"A4.01, y{t + 1}: no gross")
        rate = deduction_rate(rows.get(y, []), gross[y], types)
        if not rate > 0:
            raise RuntimeError(f"A4.01, y{t + 1}: no deduction of its types")
        out[a401_name(t)] = PCT * rate
    return out


def a401_measure(conn) -> dict[str, float]:
    """a401_rates() of the dataset `conn` reads."""
    import realism_bundle
    import seed_config
    ledger = realism_bundle.load()
    return a401_rates(*read_by_year(conn), frozenset(ledger.constant("group10_floors", "A405_SHARE")), seed_config.WINDOW_START.year,
                      len(ledger.constant("group10_floors", "OPDED")))


def a401_line(seed: int, rates: dict[str, float]) -> str:
    """One dataset's rate, for the runner's own log and never a public one: less the structural part, it is the drawn errors' own."""
    return (f"A4.01 READ, NOT JUDGED, dataset {seed}{' (the published one)' if not seed else ''}, % of gross: "
            + ", ".join(f"{k[k.index('[') + 1:-1]} {v:.3f}" for k, v in rates.items()))
