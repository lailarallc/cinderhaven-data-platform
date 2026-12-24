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
CHARGEBACK_TYPE = {"late_delivery": "late_otif", "late_fee": "late_otif", "short_case_fine": "late_otif", "receiving_discrepancy": "damaged_unsaleables",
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


# ---------------------------------------------------------------- A4.01's level, year by year (owner, 2026-12-21)
#: THE TOLERANCE RULE, set before any world was read with it: half of A4.01's own printed step. The row prints quarter
#: points (5.25%), so a year passes within an eighth of a point of it. One world, read on its own: A4.01 is first-order.
ROOM = 0.00125  # contract: not a registry value -- half of A4.01's printed quarter point


def a401_gaps(rows: dict, gross: dict, row: list, types, first: int) -> list[str]:
    """Each window year whose operational deduction rate sits more than ROOM from A4.01's `row` (shares of gross). A year
    with no gross is a gap, never a pass."""
    out = []
    for t, want in enumerate(row):
        y = first + t
        if not gross.get(y):
            out.append(f"y{t + 1}: no gross")
            continue
        got = deduction_rate(rows.get(y, []), gross[y], types)
        if abs(got - want) > ROOM:
            out.append(f"y{t + 1}: off {100 * want:.2f}%")      # never the drawn rate: less the structural part, it is the errors' own
    return out
