"""The co-packed share of what production costs, against A5.22 across seeds (plan U10; owner, 2026-12-24: "The 30-world mean
of the share is judged against A5.22 as a cross-seed gate").
PYTEST_DONT_REWRITE

One reading by window year: the co-packed lots' cost over all lots' cost, of the runs completed that year. The centre is the
noted daily ledger's own co-pack share of its supplier purchases that year, which A5.22 sets.

THE TOLERANCE RULE: 17(a)'s, as trade_terms, unchanged. These worlds' means had already been read when it was written
(25 / 26 / 28%, the stock policy's sizing, 2026-12-24); the rule and the centre are the registry's. One seed's reading is recorded and
never failed. The mean over a run's seeds sits within z sd / sqrt(n) of the centre, two-sided at 0.05 / 3: the three legs are
a family of their own, so they widen no gate registered before them. One world's share runs from 18% to 41%.
"""
from __future__ import annotations

YEARS = (1, 2, 3)  # contract: not a registry value -- the window's years
FAMILY = "copack"

SQL_SHARE = """
    select extract(year from r.completed_date)::int - 2022,
           100.0 * sum(r.lot_cost) filter (where s.supplier_type = 'copacker') / sum(r.lot_cost)
    from costing.fct_production_runs r join costing.dim_suppliers s using (supplier_id)
    where r.completed_date between '2023-01-01' and '2025-12-31' group by 1"""


def name(year: int) -> str:
    return f"a522_copacked_share[y{year}]"


def centres(bundle) -> dict[str, float]:
    """{gate: the ledger's co-pack purchases over all its supplier purchases, in %}."""
    co, every = dict.fromkeys(YEARS, 0.0), dict.fromkeys(YEARS, 0.0)
    for d in bundle.copack_purchases()["days"]:
        co[d["day"].year - 2022] += d["larger"] + d["smaller"]
    for d in bundle.materials_purchases()["days"]:
        every[d["day"].year - 2022] += d["materials"]
    return {name(y): 100.0 * co[y] / (co[y] + every[y]) for y in YEARS}


def measure(cur) -> dict[str, float]:
    cur.execute(SQL_SHARE)
    got = {name(y): float(v) for y, v in cur.fetchall()}
    if set(got) != {name(y) for y in YEARS}:
        raise RuntimeError(f"no co-packed share for every window year: {sorted(got)}")
    return got
