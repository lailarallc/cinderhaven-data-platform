"""The deductions' dollars, to the cent, and counts by channel, type and year: what a change of where they fall may not move (ruling
20261224-1830, section 5). `ci_seeds.py compare` alone runs it. It sends no figure: a line that moved is named, and that is all."""
from __future__ import annotations

import hashlib

TOTALS_SQL = " UNION ALL ".join(f"""SELECT '{c}', deduction_type, extract(year FROM deduction_date)::int, count(*), sum(amount)
    FROM raw.{c}_deductions GROUP BY 2, 3""" for c in ("retailer", "distributor"))


def measure(cur) -> dict:
    """{channel, type and year: a fingerprint of its count and dollars}, whole numbers a JSON file holds exactly."""
    cur.execute(TOTALS_SQL)
    return {f"{channel} {kind} {year}": int(hashlib.sha256(f"{n}|{dollars}".encode()).hexdigest()[:12], 16)
            for channel, kind, year, n, dollars in cur.fetchall()}


def moves(before: dict, after: dict) -> tuple[dict, list[str]]:
    """({}: nothing may move, [what did])."""
    if not before or not after:
        return {}, ["no deduction was read"]
    return {}, [f"MOVED: {k}" for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]
