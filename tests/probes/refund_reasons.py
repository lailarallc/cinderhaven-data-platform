"""A8.14's breakage share: what its two glass rates and each year's glass orders give, and what the written refunds show."""
from collections import defaultdict

ORDERS = """SELECT o.order_id, extract(year FROM o.created_at)::int, array_agg(l.sku || '|' || l.quantity || '|' || l.unit_price)
            FROM raw.shopify_orders o JOIN raw.shopify_order_lines l USING (order_id) GROUP BY 1, 2"""


def measure(cur) -> dict:
    import seed_own_site_after as after
    cur.execute(ORDERS)
    year, glass = {}, {}
    for oid, y, lines in cur.fetchall():
        split = [x.split("|") for x in lines]
        year[oid], glass[oid] = y, after.mostly_glass({"lines": [(s, int(q), float(p)) for s, q, p in split]})
    cur.execute("SELECT order_id, reason FROM raw.shopify_refunds")
    refunds = cur.fetchall()
    groups = defaultdict(set)
    for oid, y in year.items():
        groups[str(y)].add(oid)
        groups["window"].add(oid)
    found = {}
    for g, ids in sorted(groups.items()):
        share = sum(glass[i] for i in ids) / len(ids)
        implied = share * after.BREAKAGE[True] + (1 - share) * after.BREAKAGE[False]
        back = [r for i, r in refunds if i in ids]
        found |= {f"{g} orders": len(ids), f"{g} glass share": share, f"{g} breakage share implied": implied / after.REFUNDED,
                  f"{g} refunds": len(back), f"{g} breakage share written": back.count(after.BREAKAGE_REASON) / len(back)}
    return found
