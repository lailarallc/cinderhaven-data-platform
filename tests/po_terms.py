"""A5.12's levels against the built world (ruling 20261221-1500, condition 5, for owner review). PYTEST_DONT_REWRITE

R6's own suite holds the identity on every line and says nothing about size. This reads three of its terms by window year, as
% of the units originally requested on every wholesale and small-account line, and judges them against A5.12: the retailer's
reductions, Cinderhaven's reductions, the retailer's increases. y1 and y3 are the row's endpoints, y2 their midpoint, except the
retailer's reductions, whose y2 the row states (owner, 2026-12-22). All from the vendored bundle.

THE TOLERANCE RULE, set before any result was computed with it: 17(a)'s, as every other registry centre. One seed's reading is
recorded and never failed. The mean over a run's seeds sits within z sd / sqrt(n) of the row, sd across those seeds, two-sided
at 0.05 / 9 because the nine legs are one family of their own, so they widen no gate that was registered before them. There is
no allowance for any shortfall.

Cinderhaven's three legs run light. A5.10's data_defect rows with no cause are written under another reason; those with one wait
for U11's slice 6a. They go on the red list (expected_red_gates.json) until U11, with the figures a 30-seed run shows (owner, 2026-12-22). U11's close lands them on the row with no tuning, or brings
the owner a restatement.

Restated 2026-12-21, signed 2026-12-22 (owner): A5.12's retailer terms are what the mechanism draws, and A5.18's scored in-full moves with them
(docs/sizing/a512_restated.py).
"""
from __future__ import annotations

TERMS = {"retailer_reduction": "rr", "cinderhaven_reduction": "cr", "retailer_increase": "ri"}
YEARS = (1, 2, 3)  # contract: not a registry value -- the window's years
FAMILY = "a512"
OWED = ("U11: A5.12's Cinderhaven reductions, short of the row; slice 6a plants the data_defect revisions that have a cause, and U11's close restates",)

SQL = """
    select extract(year from o.po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders) + 1 as y,
           {terms}
    from public_marts.fct_po_line_reconciliation r
    join (select 'retailer' as channel, order_id, po_date from raw.retailer_orders
          union all select 'distributor', order_id, po_date from raw.distributor_orders
          union all select 'small_account', order_id, po_date from raw.small_account_orders) o using (channel, order_id)
    group by 1""".format(terms=", ".join(f"100.0 * sum({t}) / sum(units_originally_requested) as {t}" for t in TERMS))


def name(term: str, year: int) -> str:
    return f"a512_{term}{'_owed_u11' if term == 'cinderhaven_reduction' else ''}[y{year}]"


def centres(bundle) -> dict[str, float]:
    """{gate: A5.12's % of original units}."""
    first, last = (bundle.constant("group10_floors", k) for k in ("A512_Y1", "A512_Y3"))
    out = {name(t, y): float(a + (b - a) * (y - 1) / (len(YEARS) - 1))
           for t, k in TERMS.items() for a, b in [(first[k], last[k])] for y in YEARS}
    return {**out, name("retailer_reduction", 2): float(bundle.constant("group10_floors", "A512_Y2_RR"))}


def measure(cur) -> dict[str, float]:
    """{gate: the built world's %}. A year with no orders is an error, never a pass."""
    cur.execute(SQL)
    got = {name(t, y): float(v) for y, *values in cur.fetchall() for t, v in zip(TERMS, values) if y in YEARS}
    if len(got) != len(TERMS) * len(YEARS):
        raise RuntimeError(f"A5.12 is read for every term and year; this world gives {sorted(got)}")
    return got
