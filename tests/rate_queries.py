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


def read_rows(conn) -> list:
    """Every deduction of the window, retailers and distributors, as (type, dollars)."""
    with conn.cursor() as cur:
        cur.execute("SELECT deduction_type, amount FROM raw.retailer_deductions WHERE deduction_date BETWEEN %s AND %s "
                    "UNION ALL SELECT deduction_type, amount FROM raw.distributor_deductions "
                    "WHERE deduction_date BETWEEN %s AND %s ORDER BY 1, 2", WINDOW * 2)
        return cur.fetchall()


def read_gross(conn) -> float:
    """Gross invoiced over the window, retailers and distributors: what shipped, at its line's price (A1.01 is shipped
    and invoiced gross, owner 2026-12-21; A4.01's denominator is gross invoiced)."""
    import company_character as cc
    with conn.cursor() as cur:
        cur.execute(f"SELECT (SELECT sum(invoiced) FROM {cc.shipped('retailer')} WHERE po_date BETWEEN %s AND %s) + "
                    f"(SELECT sum(invoiced) FROM {cc.shipped('distributor')} WHERE po_date BETWEEN %s AND %s)", WINDOW * 2)
        return float(cur.fetchone()[0])


# ---------------------------------------------------------------- A4.01's level, year by year (owner, 2026-12-21)
#: THE TOLERANCE RULE, set before any world was read with it: half of A4.01's own printed step. The row prints quarter
#: points (5.25%), so a year passes within an eighth of a point of it. One world, read on its own: A4.01 is first-order.
ROOM = 0.00125  # contract: not a registry value -- half of A4.01's printed quarter point


def read_by_year(conn) -> tuple[dict, dict]:
    """({year: [(type, dollars)]}, {year: gross}): deductions by the year they were taken, gross by the year of the PO,
    retailers and distributors, the window's years only."""
    with conn.cursor() as cur:
        cur.execute("SELECT extract(year FROM deduction_date)::int, deduction_type, amount FROM raw.retailer_deductions "
                    "WHERE deduction_date BETWEEN %s AND %s UNION ALL SELECT extract(year FROM deduction_date)::int, "
                    "deduction_type, amount FROM raw.distributor_deductions WHERE deduction_date BETWEEN %s AND %s", WINDOW * 2)
        rows = {}
        for y, t, v in cur.fetchall():
            rows.setdefault(y, []).append((t, v))
        cur.execute("SELECT y, sum(v) FROM (SELECT extract(year FROM po_date)::int y, total_value v FROM raw.retailer_orders "
                    "WHERE po_date BETWEEN %s AND %s UNION ALL SELECT extract(year FROM po_date)::int, total_value "
                    "FROM raw.distributor_orders WHERE po_date BETWEEN %s AND %s) o GROUP BY 1", WINDOW * 2)
        return rows, {y: float(g) for y, g in cur.fetchall()}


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
            out.append(f"y{t + 1}: {100 * got:.2f}% against {100 * want:.2f}%")
    return out
