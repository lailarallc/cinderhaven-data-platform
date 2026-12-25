"""What dates out unsold at the plant, by year, beside A5.21's inventory write-off (not its stockout share), a share of average stock: in all, and from sizes that had already left the
catalogue (U10, lot expiry). Nothing is written, nothing is judged."""

SQL = """
    WITH held AS (SELECT extract(year FROM snapshot_date)::int AS y, avg(v) AS stock FROM
                  (SELECT snapshot_date, sum(value_at_standard) AS v FROM costing.fct_inventory_snapshot GROUP BY 1) d GROUP BY 1),
    off AS (SELECT l.sku, l.expiry_date, (l.units_produced - coalesce(s.sold, 0)) AS units,
                   (SELECT c.standard_cost_per_unit FROM costing.fct_product_costs c WHERE c.sku = l.sku
                    ORDER BY c.cost_period DESC LIMIT 1) AS cost
            FROM costing.dim_inventory_lots l
            LEFT JOIN (SELECT lot_code, sum(units) AS sold FROM costing.fct_lot_shipments GROUP BY 1) s USING (lot_code)
            WHERE l.expiry_date < (SELECT max(snapshot_date) + 7 FROM costing.fct_inventory_snapshot))
    SELECT h.y, h.stock, coalesce(sum(o.units * o.cost), 0), coalesce(sum(o.units * o.cost) FILTER (WHERE o.sku = ANY(%s)
           AND o.expiry_date >= (SELECT g.gone FROM unnest(%s::text[], %s::date[]) g(sku, gone) WHERE g.sku = o.sku)), 0)
    FROM held h LEFT JOIN off o ON extract(year FROM o.expiry_date) = h.y WHERE h.y <= 2025 GROUP BY 1, 2 ORDER BY 1"""


def measure(cur) -> dict:
    import seed_config as c
    gone = list(c.DISCONTINUED)
    cur.execute(SQL, (gone, gone, [c.DISCONTINUED[s] for s in gone]))
    out = {}
    for y, stock, off, left in cur.fetchall():
        out |= {f"{y} average stock $K": stock / 1000, f"{y} dated out $K": off / 1000,
                f"{y} of it, sizes already dropped $K": left / 1000, f"{y} dated out % of average stock": 100 * off / stock}
    return {k: round(float(v), 2) for k, v in out.items()}
