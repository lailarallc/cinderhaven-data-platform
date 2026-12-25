"""Finished goods and what sells, month by month, by plant: $ on the shelf at the lots' cost, and $ sold that month (U10 slice 4:
why the Q4 build reads under A9.12). Nothing is written, nothing is judged."""
from seed_config import ALL_PRODUCTS

MADE = "with mode as (select unnest(%s::text[]) as sku, unnest(%s::text[]) as made) "
HELD = MADE + """select to_char(d, 'YYYY-MM'), made, avg(v)::float from (
    select s.snapshot_date as d, m.made, sum(s.value_at_actual) as v from costing.fct_inventory_snapshot s join mode m using (sku)
    where s.snapshot_date < '2026-01-01' group by 1, 2) w group by 1, 2"""
SOLD = MADE + """select to_char(l.sold_on, 'YYYY-MM'), m.made, sum(l.units * r.lot_cost / r.units_produced)::float
    from costing.fct_lot_shipments l join costing.dim_inventory_lots i using (lot_code) join costing.fct_production_runs r using (run_id)
    join mode m on m.sku = i.sku where l.sold_on < '2026-01-01' group by 1, 2"""


def measure(cur) -> dict:
    args = [p["sku"] for p in ALL_PRODUCTS], [p["mode"] for p in ALL_PRODUCTS]
    out = {}
    for what, sql in (("held", HELD), ("sold", SOLD)):
        cur.execute(sql, args)
        out |= {f"{month} {made} {what} $": round(v, 0) for month, made, v in cur.fetchall()}
    return out
