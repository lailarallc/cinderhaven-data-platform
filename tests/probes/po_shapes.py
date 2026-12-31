"""The built purchase orders beside A5.01, A5.02, A5.07 and A5.37 (U10, row 10b of what is left): by account and year, the POs, the share changed at
least once, the lines and the cases a line carries, and the lines and orders cancelled. Raw and staging only. Nothing is judged."""
from collections import defaultdict

LINES = """
    SELECT o.retailer_id AS account, extract(year FROM o.po_date)::int AS y, o.order_id, l.sku, l.units_originally_requested AS units
        FROM raw.retailer_orders o JOIN raw.retailer_order_lines l USING (order_id) UNION ALL
    SELECT o.distributor_id, extract(year FROM o.po_date)::int, o.order_id, l.sku, l.units_originally_requested
        FROM raw.distributor_orders o JOIN raw.distributor_order_lines l USING (order_id) UNION ALL
    SELECT 'small accounts', extract(year FROM po_date)::int, order_id, sku, units_originally_requested FROM public_staging.stg_small_account_orders"""
REASONS = """SELECT extract(year FROM revision_date)::int, initiated_by, reason_code, count(*) FROM public_staging.stg_po_revisions
    WHERE revision_type = 'cancel_line' GROUP BY 1, 2, 3"""
REVISED = "SELECT order_id, sku, initiated_by, revision_type FROM public_staging.stg_po_revisions"


def shapes(lines: list, revisions: list, pack: dict) -> dict:
    """{reading: value}. `lines` [(account, year, order, size, units first asked)]; `revisions` [(order, size or None, who, kind)]."""
    whose, n = {}, defaultdict(float)
    for account, y, order, sku, units in lines:
        k = f"{account} {y}"
        n[k, "POs"] += order not in whose
        whose[order] = k
        n[k, "lines"] += 1
        n[k, "cases"] += float(units) / pack[sku]
    for order in {r[0] for r in revisions if r[0] in whose}:
        n[whose[order], "changed"] += 1
    for order, _sku, who, kind in revisions:
        if order in whose and kind in ("cancel_line", "cancel_order"):
            n[whose[order], f"{kind} {who}"] += 1
    out = {}
    for k in sorted(set(whose.values())):
        pos, count = n[k, "POs"], n[k, "lines"]
        out |= {f"{k}: POs": pos, f"{k}: % of POs changed": 100 * n[k, "changed"] / pos, f"{k}: lines a PO": count / pos,
                f"{k}: cases a line": n[k, "cases"] / count}
        for who in ("retailer", "cinderhaven"):
            out[f"{k}: % of POs cancelled, {who}"] = 100 * n[k, f"cancel_order {who}"] / pos
            out[f"{k}: % of lines cancelled, {who}"] = 100 * n[k, f"cancel_line {who}"] / count
    return {k: round(float(v), 3) for k, v in out.items()}


def measure(cur) -> dict:
    from seed_config import ALL_PRODUCTS
    cur.execute(LINES)
    lines = cur.fetchall()
    cur.execute(REVISED)
    out = shapes(lines, cur.fetchall(), {p["sku"]: p["case_pack_qty"] for p in ALL_PRODUCTS})
    cur.execute(REASONS)
    return out | {f"line cancels {y}, {who}, {why}": float(n) for y, who, why, n in cur.fetchall()}
