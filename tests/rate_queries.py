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
