"""What in the deduction tables nobody has explained, for A10.13's first tolerance, and what the two reconciliation marts make of a payment (plan U11
slice 10; owner queue 20261224-1230). PYTEST_DONT_REWRITE

A10.13: deduction dollars are explained "to within 12.29% OF POOL DOLLARS": A4.05's permanent `other`, and what arrived with no type and still has
none. Both are facts of a line, so both are read off the lines. A payment's lump (A4.19, `timing_residual`) says what its advice left out on its day.
Most of it has a type by now, so a reader that takes the lump for "unexplained" counts explained dollars.

The check of the built world is the survivability suite's and is still owed (parity_routes.json, "A10.13's tolerances"). It reads `unexplained`.
"""
from __future__ import annotations

import re
from pathlib import Path


MARTS = Path(__file__).resolve().parents[1] / "cinderhaven/models/marts"
#: every deduction inside A4.01's pool: its type, dollars, and the day its type was named where it arrived with none
LINES_SQL = " UNION ALL ".join(f"""SELECT d.deduction_type, d.amount, d.deduction_date, c.changed_on
    FROM raw.{ch}_deductions d LEFT JOIN raw.deduction_type_changes c USING (deduction_id)""" for ch in ("retailer", "distributor"))


def tolerance(b) -> float:
    return b.constant("group10_floors", "coherence_tolerances")()["tie_out"]


def unexplained(lines, as_of, pool) -> float:
    """The share of the pool's dollars with no explanation on the day: `other`, and the lines whose type is named only after it."""
    mine = [(kind, float(amount), named) for kind, amount, day, named in lines if kind in pool and day <= as_of]
    return sum(v for kind, v, named in mine if kind == "other" or (named and named > as_of)) / sum(v for _, v, _ in mine)


def ties_out(lines, as_of, b) -> bool:
    return unexplained(lines, as_of, b.constant("group10_floors", "A405_SHARE")) <= tolerance(b)


def formula(mart: str, column: str) -> str:
    """A column's own arithmetic, as the mart has it."""
    sql = re.sub(r"--[^\n]*", "", mart)
    body = sql[:re.search(rf"\bas {column}\b", sql).start()]
    depth, at = 0, len(body)
    while at and not (depth == 0 and body[at - 1] == ","):      # back to the comma that ends the column before it
        at -= 1
        depth += {")": 1, "(": -1}.get(body[at], 0)
    return " ".join(body[at:].split())


def worked(expression: str, values: dict[str, float]) -> float:
    """The arithmetic on made-up totals: only sums and differences of coalesce(a.b, 0)."""
    terms = re.findall(r"([+-]?)\s*coalesce\(\w+\.(\w+), 0\)", expression)
    assert re.sub(r"[+-]?\s*coalesce\(\w+\.\w+, 0\)", "", expression).strip() == "", f"more than sums and differences: {expression}"
    return sum((-1 if sign == "-" else 1) * values[name] for sign, name in terms)
