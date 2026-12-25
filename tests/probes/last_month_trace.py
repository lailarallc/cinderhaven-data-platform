"""What DPI's last month holds (ruling 20261225-2300, condition 6): its December 2023 orders, planned, asked, shipped and invoiced, the sizes the plant
was out of, and its chargebacks by reason. Raw only. Nothing is judged."""
ORDERS = """SELECT count(DISTINCT o.order_id), sum(l.units_ordered), sum(l.units_originally_requested), sum(l.units_ordered * l.unit_price),
    sum(l.units_current), count(*) FILTER (WHERE l.is_cancelled), count(DISTINCT l.sku)
    FROM raw.distributor_orders o JOIN raw.distributor_order_lines l USING (order_id)
    WHERE o.distributor_id = 'DIST-DPI' AND {when}"""
SHIPPED = """SELECT sum(s.units_shipped), sum(s.units_shipped * l.unit_price) FROM raw.distributor_shipment_lines s
    JOIN raw.distributor_shipments h USING (shipment_id) JOIN raw.distributor_orders o USING (order_id)
    JOIN raw.distributor_order_lines l ON l.order_id = o.order_id AND l.sku = s.sku WHERE o.distributor_id = 'DIST-DPI' AND {when}"""
CHARGES = """SELECT reason, sum(amount) FROM raw.distributor_chargebacks WHERE distributor_id = 'DIST-DPI' AND month::date = '2023-12-01' GROUP BY 1"""
WHEN = {"December 2023": "o.po_date >= '2023-12-01' AND o.po_date < '2024-01-01'", "2023": "extract(year FROM o.po_date) = 2023"}


def measure(cur) -> dict:
    out = {}
    for what, when in WHEN.items():
        cur.execute(ORDERS.format(when=when))
        out |= {f"DPI {what}, {k}": v for k, v in zip(("orders", "units ordered", "units first asked", "$ ordered", "units in force", "lines cancelled",
                                                      "sizes"), cur.fetchone())}
        cur.execute(SHIPPED.format(when=when))
        out |= {f"DPI {what}, {k}": v for k, v in zip(("units shipped", "$ shipped"), cur.fetchone())}
    cur.execute(CHARGES)
    out |= {f"DPI December 2023, chargebacks, {reason}": v for reason, v in cur.fetchall()}
    return {k: round(float(v or 0), 2) for k, v in out.items()}
