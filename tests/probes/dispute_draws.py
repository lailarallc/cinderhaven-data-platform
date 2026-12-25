"""What the one record of the dispute draws may move, and what it may not (ruling 20261225-0030; owner, 2026-12-24; DECISIONS holds the list).
`ci_seeds.py compare` alone runs it, on both sides. It sends no figure: what moved and should not have is named, and that is all.

- Every table of raw, costing, copack and voidfinder off MAY_MOVE is the same, row for row.
- Of a table on it, what is not drawn again is the same: PARTS, and each type and year's dollars and rows (probes/deduction_totals.py).
- Every first-order figure a world shows is the same at the precision its row prints. A4.02's buckets are the answer key's: tests/draw_checks.py."""
from __future__ import annotations

import hashlib

MAY_MOVE = frozenset({
    "raw.retailer_deductions", "raw.distributor_deductions", "raw.retailer_disputes", "raw.distributor_disputes", "raw.retailer_dispute_evidence",
    "raw.deduction_type_changes", "raw.retailer_post_audit_claims", "raw.retailer_remittances", "raw.distributor_remittances", "raw.placement_costs",
    "raw.error_events", "raw.retailer_pack_records"})
#: what stands still inside a table that may move, or in a mart that reads one
PARTS = {
    "the retailers' payments but for what their deductions take":
        "SELECT remittance_id, retailer_id, received_date, format, gross_amount, trade_allowance, chargebacks_applied, clarity FROM raw.retailer_remittances",
    "the distributors' payments but for what their deductions take":
        "SELECT remittance_id, distributor_id, received_date, gross_amount, trade_allowance, chargebacks_applied FROM raw.distributor_remittances",
    "the placements but for the deduction's id":
        "SELECT placement_id, sku, account_id, listed_date, settled_as, places, amount, deduction_id IS NULL FROM raw.placement_costs",
    "the pack records' orders, loads, days and units picked":
        "SELECT order_id, shipment_id, pack_date, units_picked FROM raw.retailer_pack_records",
    "fct_retailer_shipments but for the units packed and the labels":
        "SELECT to_jsonb(t) - 'total_units_packed' - 'all_labels_scannable' FROM public_marts.fct_retailer_shipments t",
}
#: {a first-order figure: the decimals its row prints}
HEADLINES = {"A4.01, %": 2, "A1.01, $M": 1, "A1.02, %": 1, "A8.01, %": 1, "A5.38, %": 1, "A4.14, %": 2, "A5.11, %": 4}


def number(what) -> int:
    """What was read, as a whole number a JSON file holds exactly."""
    return int(hashlib.sha256(str(what).encode()).hexdigest()[:12], 16)


def headlines(cur) -> dict:
    import invoiced_terms
    import plant_terms
    import rate_queries as rq
    import realism_bundle
    import trade_terms
    from company_character import CONSUMER_CHANNEL, read_channel
    types = realism_bundle.load().constant("group10_floors", "A405_SHARE")
    rows, gross = rq.read_by_year(cur.connection)
    consumer = [read_channel(cur.connection, c) for c in CONSUMER_CHANNEL]
    out = {}
    for y, total in sorted(gross.items()):
        out[f"A4.01, % {y}"] = 100 * rq.deduction_rate(rows[y], total, types)
        out[f"A1.01, $M {y}"] = total / 1e6
        out[f"A8.01, % {y}"] = 100 * sum(c[y] for c in consumer) / total
        if y - 1 in gross:
            out[f"A1.02, % {y}"] = 100 * (total / gross[y - 1] - 1)
    cur.execute(invoiced_terms.accounts_sql())
    dollars = {(a, y): float(v) for a, y, v in cur.fetchall()}
    for (account, y), v in sorted(dollars.items()):
        out[f"A5.38, % {account} {y}"] = 100 * v / sum(w for (_, year), w in dollars.items() if year == y)
    out["A4.14, % window"] = 100 * trade_terms.measure(cur)[trade_terms.GATE]
    return out | {f"A5.11, % {k}": v for k, v in plant_terms.measure(cur).items() if k.startswith("a511_")}


def measure(cur) -> dict:
    import seed_runs
    from probes import deduction_totals
    found = {f"table {t}": number(sorted(x.items())) for t, x in seed_runs._hash_world().items()}
    found |= {f"deductions {k}": v for k, v in deduction_totals.measure(cur).items()}
    for what, sql in PARTS.items():
        cur.execute(sql)
        rows = sorted(map(str, cur.fetchall()))
        if not rows:
            raise RuntimeError("a part was read empty")
        found[f"part {what}"] = number(rows)
    return found | {f"headline {k}": v for k, v in headlines(cur).items()}


def _decimals(key: str) -> int:
    return next(d for what, d in HEADLINES.items() if key.startswith(f"headline {what}"))


def moves(before: dict, after: dict) -> tuple[dict, list[str]]:
    """({}: no figure is sent, [what moved and may not])."""
    may = {f"table {t}" for t in MAY_MOVE}
    if set(before) != set(after) or not may <= set(before) or not any(k.startswith("headline ") for k in before):
        return {}, ["the two sides do not hold the same things, or one was not read"]
    if all(before[k] == after[k] for k in may):
        return {}, ["nothing on the may-move list moved: the two sides are one world"]
    bad = []
    for k in sorted(set(before) - may):
        if k.startswith("headline "):
            if round(before[k], _decimals(k)) != round(after[k], _decimals(k)):
                bad.append(f"MOVED, TO THE OWNER: {k}")
        elif before[k] != after[k]:
            bad.append(f"MOVED: {k}")
    return {}, bad
