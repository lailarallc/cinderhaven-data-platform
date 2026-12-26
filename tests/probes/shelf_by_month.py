"""Finished goods and what sells, month by month, by plant: $ on the shelf at the lots' cost, and $ sold that month (U10 slice 4:
why the Q4 build reads under A9.12). The shelf is at loaded cost, the lots' and its month's freight and overhead (seed_costing); `sold` is at the
lots' alone, and `sold loaded` is on the shelf's basis, each sale at its own month's freight and overhead. Nothing is written, nothing is judged."""
from seed_config import ALL_PRODUCTS

MADE = "with mode as (select unnest(%s::text[]) as sku, unnest(%s::text[]) as made) "
HELD = MADE + """select to_char(d, 'YYYY-MM'), made, avg(v)::float from (
    select s.snapshot_date as d, m.made, sum(s.value_at_actual) as v from costing.fct_inventory_snapshot s join mode m using (sku)
    where s.snapshot_date < '2026-01-01' group by 1, 2) w group by 1, 2"""
SOLD = MADE + """select to_char(l.sold_on, 'YYYY-MM'), m.made, sum(l.units * r.lot_cost / r.units_produced)::float
    from costing.fct_lot_shipments l join costing.dim_inventory_lots i using (lot_code) join costing.fct_production_runs r using (run_id)
    join mode m on m.sku = i.sku where l.sold_on < '2026-01-01' group by 1, 2"""
LOADED = MADE + """select to_char(l.sold_on, 'YYYY-MM'), m.made,
           sum(l.units * (r.lot_cost / r.units_produced + c.freight_in_cost_per_unit + c.overhead_per_unit))::float, count(*) - count(c.sku)
    from costing.fct_lot_shipments l join costing.dim_inventory_lots i using (lot_code) join costing.fct_production_runs r using (run_id)
    join mode m on m.sku = i.sku left join costing.fct_product_costs c on c.sku = i.sku and c.cost_period = date_trunc('month', l.sold_on)::date
    where l.sold_on < '2026-01-01' group by 1, 2"""


def measure(cur) -> dict:
    args = [p["sku"] for p in ALL_PRODUCTS], [p["mode"] for p in ALL_PRODUCTS]
    out = {}
    for what, sql in (("held", HELD), ("sold", SOLD)):
        cur.execute(sql, args)
        out |= {f"{month} {made} {what} $": round(v, 0) for month, made, v in cur.fetchall()}
    cur.execute(LOADED, args)
    for month, made, v, bare in cur.fetchall():
        if bare:
            raise RuntimeError(f"{bare} sales in {month} have no cost row")
        out[f"{month} {made} sold loaded $"] = round(v, 0)
    return out
