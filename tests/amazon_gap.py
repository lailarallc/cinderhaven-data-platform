"""A11.32's Amazon gap in two halves (ruled by the reviewer, 2026-12-17, for owner review). PYTEST_DONT_REWRITE

A11.32 is A3.01's landed cost at the year's index and tariff, less A3.29's standard, on Amazon's units. The costing
layer holds another quantity: the cost of the lots the units left, with freight-in and overhead spread over SKUs.

- The exact half: the world's Amazon units, mix and standards at the registry's layers equal the row, to the $K.
- The bridge half: the costing layer's gap is the exact half plus four named terms, each computed from its own source
  and never as the remainder -- lot lag, scale effect, freight-in allocation, overhead allocation. They close to the
  storage rounding; there is no other allowance and no fifth term.
"""
from __future__ import annotations

from collections import defaultdict

import seed_costing

TERMS = ("lot lag", "scale effect", "freight-in allocation", "overhead allocation")
STORED = 0.0001          # the costing tables keep a cost to the fourth decimal: one unit's rounding, per stored figure
SCALE_LIMIT = 0.03       # contract: not a registry value -- seed_costing.bill_prices' own clamp

AMAZON_SQL = """SELECT l.sku, date_trunc('month', o.order_date)::date, sum(l.quantity)::int
    FROM raw.amazon_order_lines l JOIN raw.amazon_orders o USING (order_id) GROUP BY 1, 2"""
STANDARD_SQL = "SELECT sku, cogs_per_unit FROM public_marts.dim_products"
COSTED_SQL = """SELECT sku, cost_period, ingredient_cost_per_unit + packaging_cost_per_unit + conversion_cost_per_unit,
    freight_in_cost_per_unit, overhead_per_unit, units_basis FROM costing.fct_product_costs"""
LOTS_SQL = """SELECT s.sku, date_trunc('month', s.sold_on)::date, sum(s.units * r.lot_cost / r.units_produced),
    sum(s.units)::int FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots USING (lot_code)
    JOIN costing.fct_production_runs r USING (run_id) GROUP BY 1, 2"""


def registry(bundle) -> dict:
    """A3.01's layers as shares of manufactured cost, and the year's cost path on 2023's standard."""
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    level = bundle.printed("group10_floors", "A3.01", "A9.16 cost level relative to 2025, as A3.01 prints it")
    made = g9("COST_MANUFACTURED")
    return {"landed": g9("COST_12") / made, "freight": seed_costing.FREIGHT_IN_A_JAR / made,
            "overhead": seed_costing.OVERHEAD_A_JAR / made,
            "path": [v / level[0] * (1 + t) for v, t in zip(level, g9("TARIFF"), strict=True)]}


def read(query) -> dict:
    """The world's side. `query` runs one SELECT and returns its rows."""
    return {"amazon": {(s, m): q for s, m, q in query(AMAZON_SQL)},
            "standard": {s: float(c) for s, c in query(STANDARD_SQL)},
            "costed": {(s, m): tuple(map(float, r)) for s, m, *r in query(COSTED_SQL)},
            "lots": {(s, m): (float(d), n) for s, m, d, n in query(LOTS_SQL)}}


def year_of(month) -> int:
    return min(max(month.year - seed_costing.WINDOW_START.year, 0), 2)


def exact(w: dict, reg: dict) -> list[float]:
    """Dollars by year: Amazon's units x standard x (landed over manufactured x the year's path - 1)."""
    out = [0.0] * len(reg["path"])
    for (sku, mo), q in w["amazon"].items():
        out[year_of(mo)] += q * w["standard"][sku] * (reg["landed"] * reg["path"][year_of(mo)] - 1)
    return out


def costing_gap(w: dict) -> list[float]:
    """Dollars by year: what the costing layer charges Amazon's units over the mart's standard."""
    out = [0.0] * 3
    for (sku, mo), q in w["amazon"].items():
        out[year_of(mo)] += q * (sum(w["costed"][sku, mo][:3]) - w["standard"][sku])
    return out


def bills(w: dict, reg: dict) -> dict:
    sold = defaultdict(int)
    for (sku, _), (_, n) in w["lots"].items():
        sold[sku] += n
    products = {s: {"cogs_per_unit": c} for s, c in w["standard"].items() if s in sold}
    return seed_costing.bill_prices(products, sold, reg["path"])


def terms(w: dict, reg: dict) -> dict:
    """{term: dollars by year}. The lag reads the lots and their bills, the scale the bill rule, the two allocations
    the stored pools against A3.01's shares."""
    bill, out = bills(w, reg), {t: [0.0] * 3 for t in TERMS}
    for (sku, mo), q in w["amazon"].items():
        t, s = year_of(mo), w["standard"][sku] * reg["path"][year_of(mo)]
        dollars, units = w["lots"][sku, mo]
        out["lot lag"][t] += q * (dollars / units - bill[sku, mo])
        out["scale effect"][t] += q * (bill[sku, mo] - s)
        out["freight-in allocation"][t] += q * (w["costed"][sku, mo][1] - s * reg["freight"])
        out["overhead allocation"][t] += q * (w["costed"][sku, mo][2] - s * reg["overhead"])
    return out


def exact_problems(w: dict, reg: dict, row: list[float]) -> list[str]:
    """`row`: A11.32's printed gap, $K."""
    got = [round(v / 1000) for v in exact(w, reg)]
    want = [round(v) for v in row]
    return [] if got == want else [f"A11.32's gap on the world's Amazon units is {got} $K against {want}"]


def bridge_problems(w: dict, reg: dict) -> list[str]:
    bad, units = [], [0] * 3
    for (_, mo), q in w["amazon"].items():
        units[year_of(mo)] += q
    by_term = terms(w, reg)
    for t, (whole, gap) in enumerate(zip(costing_gap(w), exact(w, reg), strict=True)):
        left = whole - gap - sum(v[t] for v in by_term.values())
        if abs(left) > len(TERMS) * STORED * units[t]:
            bad.append(f"y{t + 1}: ${left:,.2f} of the costing layer's gap is in no named term")
    bill, lag23 = bills(w, reg), defaultdict(float)
    for (sku, mo), (dollars, n) in w["lots"].items():
        if year_of(mo) == 0:
            lag23[sku] += dollars - n * bill[sku, mo]
    sold23 = defaultdict(int)
    for (sku, mo), (_, n) in w["lots"].items():
        sold23[sku] += n * (year_of(mo) == 0)
    bad += [f"{s}: 2023's lots are ${v:,.2f} off 2023's bill" for s, v in sorted(lag23.items())
            if abs(v) > STORED * sold23[s]]
    bad += [f"y{t + 1}: older lots cost more than the year's bill, ${by_term['lot lag'][t]:,.2f}" for t in (1, 2)
            if by_term["lot lag"][t] > STORED * units[t]]
    bad += [f"{s} {mo}: billed {b} outside the scale effect's limit" for (s, mo), b in sorted(bill.items())
            if abs(b / (w["standard"][s] * reg["path"][year_of(mo)]) - 1) > SCALE_LIMIT + STORED]
    base = sum(r[3] * w["standard"][s] for (s, _), r in w["costed"].items())
    n = sum(r[3] for r in w["costed"].values())
    for name, col in (("freight", 1), ("overhead", 2)):
        pool = sum(r[3] * r[col] / reg["path"][year_of(mo)] for (_, mo), r in w["costed"].items())
        if abs(pool - base * reg[name]) > STORED * n:
            bad.append(f"the {name} pool is {pool / base:.4f} of standard cost against A3.01's {reg[name]:.4f}")
    return bad


def report(w: dict, reg: dict) -> str:
    rows = [("A11.32 on the world's units", exact(w, reg)), *terms(w, reg).items(), ("the costing layer's gap", costing_gap(w))]
    return "\n".join(f"{name:30s}" + "".join(f"{v / 1000:10.2f}" for v in vs) for name, vs in rows)
