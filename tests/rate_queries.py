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
    """Gross invoiced over the window, retailers and distributors."""
    with conn.cursor() as cur:
        cur.execute("SELECT (SELECT sum(total_value) FROM raw.retailer_orders WHERE po_date BETWEEN %s AND %s) + "
                    "(SELECT sum(total_value) FROM raw.distributor_orders WHERE po_date BETWEEN %s AND %s)", WINDOW * 2)
        return float(cur.fetchone()[0])
