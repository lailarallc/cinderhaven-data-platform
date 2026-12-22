"""The plant's stockouts and the fill they cause, against the built world across seeds (plan U10, for owner review).
PYTEST_DONT_REWRITE

Three readings by window year, each beside its row in the vendored bundle:
- A5.21's plant stockout share: every size-week the shelf ends empty, over every size-week costing snapshots (the input
  `generation/seed_plant_stockouts.py` draws at; its gap is the drawn weeks `seed_plant_calendar` refuses, because the shelf
  cannot end them empty at A5.29's minimum run with every online sale made, less the empty weeks an outage starts in,
  which nobody drew and which count: the row is every size-week the shelf ends empty);
- A5.12's fill_failure, % of the units originally requested on every wholesale and small-account line;
- A5.11's internal fill, shipped over units_current per line, capped at the line (first-order).
The last two are consequences of the first, never drawn.

THE TOLERANCE RULE, set before any result was computed with it: 17(a)'s, as po_terms. One seed's reading is recorded and
never failed. The mean over a run's seeds sits within z sd / sqrt(n) of the row, two-sided at 0.05 / 9: the nine legs are a
family of their own, so they widen no gate registered before them. A5.21's share per seed scatters by about half a point
(a Bernoulli draw over about 2,000 size-weeks a year), which is why it is judged here and not at one seed.

A line counts toward fill when its order asked to ship inside the window; one that cannot have shipped by the window's
end is not a failure.
"""
from __future__ import annotations

import sys
from pathlib import Path

_GEN = str(Path(__file__).resolve().parents[1] / "generation")
if _GEN not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
    sys.path.append(_GEN)

YEARS = (1, 2, 3)  # contract: not a registry value -- the window's years
FAMILY = "plant"

#: a size from the week it leaves the catalogue (seed_config.DISCONTINUED) is not made, so it is no size-week of the
#: plant's: its shelf, sold out, is not a stockout (generation/seed_plant_stockouts.drawn draws none there either)
SQL_STOCKOUT = """
    select extract(year from snapshot_date)::int - (select min(extract(year from snapshot_date))::int
                                                    from costing.fct_inventory_snapshot) + 1,
           100.0 * avg((units_on_hand = 0)::int)
    from costing.fct_inventory_snapshot left join (select unnest(%s::text[]) as sku, unnest(%s::date[]) as gone) g using (sku)
    where snapshot_date < '2026-01-01' and (g.gone is null or snapshot_date < g.gone) group by 1"""

SQL_FILL = """
    select extract(year from o.po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders) + 1,
           100.0 * sum(r.fill_failure) / sum(r.units_originally_requested),
           100.0 * (1 - sum(r.fill_failure)::numeric / nullif(sum(r.units_rebuilt), 0))
    from public_marts.fct_po_line_reconciliation r
    join (select 'retailer' as channel, order_id, po_date, requested_ship_date from raw.retailer_orders
          union all select 'distributor', order_id, po_date, requested_ship_date from raw.distributor_orders
          union all select 'small_account', order_id, po_date, requested_ship_date from raw.small_account_orders) o
      using (channel, order_id)
    where o.requested_ship_date <= '2025-12-31'
    group by 1"""


def name(kind: str, year: int) -> str:
    return f"{kind}[y{year}]"


def centres(bundle) -> dict[str, float]:
    """{gate: the row's figure, in %}: A5.21's share, A5.12's fill_failure (y2 the endpoints' midpoint), A5.11's fill."""
    g = lambda k: bundle.constant("group10_floors", k)  # noqa: E731
    first, last = g("A512_Y1"), g("A512_Y3")
    out = {}
    for y in YEARS:
        out[name("a521_stockout", y)] = 100.0 * g("STOCKOUT")[y - 1]
        out[name("a512_fill_failure", y)] = float(first["ff"] + (last["ff"] - first["ff"]) * (y - 1) / (len(YEARS) - 1))
        out[name("a511_internal_fill", y)] = float(g("A511_INTERNAL")[y - 1])
    return out


def measure(cur) -> dict[str, float]:
    """{gate: the built world's %}. A year with no reading is an error, never a pass."""
    from seed_config import DISCONTINUED
    cur.execute(SQL_STOCKOUT, (list(DISCONTINUED), list(DISCONTINUED.values())))
    got = {name("a521_stockout", y): float(v) for y, v in cur.fetchall() if y in YEARS}
    cur.execute(SQL_FILL)
    for y, ff, fill in cur.fetchall():
        if y in YEARS:
            got[name("a512_fill_failure", y)], got[name("a511_internal_fill", y)] = float(ff), float(fill)
    if len(got) != 3 * len(YEARS):
        raise RuntimeError(f"the plant's terms are read for every term and year; this world gives {sorted(got)}")
    return got
