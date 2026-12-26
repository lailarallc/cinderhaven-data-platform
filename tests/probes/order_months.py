"""How many account-months hold a purchase order, by channel and account (ruling 20261226-0500): before the streams were keyed, each took four draws off
the stream the rest of the channel's paperwork came from. Raw only. Nothing is judged."""

MONTHS = """SELECT retailer_id, count(DISTINCT date_trunc('month', po_date::date)) FROM raw.retailer_orders GROUP BY 1
    UNION ALL SELECT distributor_id, count(DISTINCT date_trunc('month', po_date::date)) FROM raw.distributor_orders GROUP BY 1"""


def measure(cur) -> dict:
    cur.execute(MONTHS)
    return {f"{account} months with an order": float(n) for account, n in sorted(cur.fetchall())}
