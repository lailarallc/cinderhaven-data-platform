"""The company's people, drawn once (plan U13): who held each job, from when to when.

Heads by role and year are A9.04's (group 9's ROSTER, with the production and QA heads beside it); turnover and the
tenure at window start are A9.07's. R7a's new-hire multiplier (A6.18, U11) and N23's later population read this draw,
so there is one, never two that must agree. It writes no table yet: plan(bundle) returns the rows.

A seat is never empty: a leaver's replacement starts the next day. A seat a year adds starts on that year's first day.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from seed_config import WINDOW_END, WINDOW_START, init_rng

ROSTER_SEED = 950
PRODUCTION_HEADS = (16, 17, 19)                                   # A9.04: production and QA, inside COGS
TURNOVER = {"floor": 0.35, "office": 0.20, "leadership": 0.0}      # A9.07, a year
LEADERSHIP_TENURE, CLERK_TENURE = 6.0, 1.5                         # A9.07: years at window start
SALES_TENURE, PRODUCTION_TENURE = 3.0, 2.0                         # A9.07: the medians of a drawn tenure
FLOOR, LEADERSHIP, SALES = ("production", "warehouse"), ("ceo", "coo"), ("sales_mgr", "acct_mgr")
YEAR_DAYS = 365.25
LN2 = math.log(2)          # an exponential's median is its mean times this


def group_of(role: str) -> str:
    return "floor" if role in FLOOR else "leadership" if role in LEADERSHIP else "office"


def heads(bundle) -> list[dict]:
    """Each window year's heads by role."""
    roster = bundle.constant("group9_ledger", "ROSTER")
    return [{"production": n, **dict(roster[k])} for n, k in zip(PRODUCTION_HEADS, ("y12", "y12", "y3"), strict=True)]


def opening_tenure(role: str, rng) -> float:
    """Years served at window start. A role A9.07 gives no tenure takes the one its own turnover implies."""
    if role in LEADERSHIP:
        return LEADERSHIP_TENURE
    if role == "clerk":
        return CLERK_TENURE
    median = PRODUCTION_TENURE if role in FLOOR else SALES_TENURE if role in SALES else (
        LN2 / TURNOVER[group_of(role)])
    return rng.expovariate(LN2 / median)


def plan(bundle) -> list[dict]:
    """One row a person: seat, role, hire date, and the separation date, None while still employed at window end."""
    rng = init_rng(ROSTER_SEED)
    rows, seats = [], {}
    for t, by_role in enumerate(heads(bundle)):
        opens = date(WINDOW_START.year + t, 1, 1)
        for role, n in by_role.items():
            for k in range(seats.get(role, 0), n):
                tenure = opening_tenure(role, rng) if t == 0 else 0.0
                hired, start = opens - timedelta(days=round(tenure * YEAR_DAYS)), opens
                rate = TURNOVER[group_of(role)]
                while True:
                    stay = YEAR_DAYS * rng.expovariate(rate) if rate else math.inf
                    left = start + timedelta(days=int(stay)) if stay < (WINDOW_END - start).days else None
                    rows.append({"seat": f"{role}-{k + 1}", "role": role, "hire_date": hired, "separation_date": left})
                    if left is None:
                        break
                    hired = start = left + timedelta(days=1)
            seats[role] = n
    return rows
