"""How much of its shelf life a jar has left when a retailer or a distributor receives it, against the share A2.12 lets each refuse below (U11, slice 6b's
sizing). Nothing is written, nothing is judged. A receipt with no delivery date is read on its ship date."""

SQL = """
    WITH came AS (SELECT shipment_id, order_id, coalesce(delivery_date, ship_date) AS day FROM raw.retailer_shipments
                  UNION ALL SELECT shipment_id, order_id, coalesce(delivery_date, ship_date) FROM raw.distributor_shipments),
    got AS (SELECT s.channel, s.order_id, s.units,
                   (l.expiry_date - coalesce(c.day, s.ship_date, s.sold_on))::float8 / (l.expiry_date - l.produced_date) AS remaining,
                   extract(year FROM s.sold_on)::int AS y
            FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code)
            LEFT JOIN (SELECT order_id, max(day) AS day FROM came GROUP BY 1) c ON c.order_id = s.order_id
            WHERE s.channel IN ('retailer', 'distributor') AND s.sold_on BETWEEN '2023-01-01' AND '2025-12-31')
    SELECT channel, y, 100 * min(remaining), 100 * percentile_cont(0.01) WITHIN GROUP (ORDER BY remaining),
           100 * percentile_cont(0.5) WITHIN GROUP (ORDER BY remaining),
           sum(units) FILTER (WHERE remaining < 0.75), count(DISTINCT order_id) FILTER (WHERE remaining < 0.75),
           sum(units) FILTER (WHERE remaining < 0.66), count(DISTINCT order_id) FILTER (WHERE remaining < 0.66),
           100.0 * coalesce(sum(units) FILTER (WHERE remaining < 0.75), 0) / sum(units)
    FROM got GROUP BY 1, 2 ORDER BY 1, 2"""
LABELS = ("least left %", "1st percentile left %", "median left %", "units under 75%", "orders under 75%", "units under 66%", "orders under 66%",
          "units under 75%, % of units")


def measure(cur) -> dict:
    cur.execute(SQL)
    return {f"{channel} {y} {k}": round(float(v or 0), 2) for channel, y, *row in cur.fetchall() for k, v in zip(LABELS, row, strict=True)}
