"""What the receiving change moves (A6.21; owner queue 20261224-1235, section 3, and 20261224-1730, condition 2): A4.01's rate,
`damaged_unsaleables`' share of A4.05's pool and received-complete move a little; fill, gross and every post-audit claim but for its
deduction_id stand still. Every figure is raw's or a mart's.

`ci_seeds.py compare` alone runs it, and sends `moves`, never a level: A4.01's rate less its structural part is the injected errors' own.
The moves are rounded so that no single deduction can be read off one: a thousandth of a point is some hundreds of dollars."""
from __future__ import annotations

import hashlib

RATE, SHARE, COMPLETE, GROSS, UNITS, CLAIMS = "A4.01's rate", "damaged_unsaleables' share", "received complete", "gross", "units", "claims"
#: {what moves: its decimals, in points}
MOVES = {RATE: 3, SHARE: 2, COMPLETE: 2}
CHANNELS = ("retailer", "distributor", "small_account")
UNITS_SQL = " UNION ALL ".join(f"SELECT '{c}', sum(units_originally_requested), sum(units_shipped), count(*) FROM raw.{c}_shipment_lines" for c in CHANNELS)
#: sql/canonical_gather.sql's in_full, over the whole window: the retailers' shipments received for all they ordered
COMPLETE_SQL = """SELECT avg((r.units >= s.units)::int)::float8
    FROM (SELECT shipment_id, sum(units_ordered) AS units FROM public_marts.fct_retailer_shipment_lines GROUP BY 1) s
    JOIN (SELECT shipment_id, sum(units_received) AS units FROM public_marts.fct_retailer_receipt_lines GROUP BY 1) r USING (shipment_id)"""
#: a claim, with the deduction it points at named by what it is and not by its id
CLAIMS_SQL = """SELECT c.claim_id, c.auditor_name, c.audit_period_start, c.audit_period_end, c.claim_type, c.lookback_months,
    d.order_id, d.deduction_type, d.deduction_date, d.amount
    FROM raw.retailer_post_audit_claims c JOIN raw.retailer_deductions d USING (deduction_id) ORDER BY c.claim_id"""


def fingerprint(rows) -> int:
    """The rows as one whole number a JSON file holds exactly."""
    return int(hashlib.sha256("\n".join(map(repr, rows)).encode()).hexdigest()[:12], 16)


def measure(cur) -> dict:
    import rate_queries as rq
    import realism_bundle
    types = realism_bundle.load().constant("group10_floors", "A405_SHARE")
    rows, gross = rq.read_by_year(cur.connection)
    pool = [(t, float(v)) for y in rows.values() for t, v in y if t in types]
    found = {f"{RATE} {y}": rq.deduction_rate(rows[y], gross[y], types) for y in sorted(gross)}
    found |= {f"{GROSS} {y}": gross[y] for y in sorted(gross)}
    found[SHARE] = sum(v for t, v in pool if t == "damaged_unsaleables") / sum(v for _, v in pool)
    cur.execute(COMPLETE_SQL)
    found[COMPLETE] = cur.fetchone()[0]
    cur.execute(UNITS_SQL)
    for channel, *units in cur.fetchall():
        found |= {f"{UNITS} {channel} {what}": int(n) for what, n in zip(("ordered", "shipped", "lines"), units)}
    cur.execute(CLAIMS_SQL)
    claims = cur.fetchall()
    return found | {f"{CLAIMS}, how many": len(claims), f"{CLAIMS} less deduction_id": fingerprint(claims)}


def moves(before: dict, after: dict) -> tuple[dict, list[str]]:
    """({what may move: by how many points}, [what must not have moved and did]). No level is in either."""
    if set(before) != set(after) or not before.get(f"{CLAIMS}, how many"):
        return {}, ["the two sides do not hold the same figures, or no claim was read"]
    may = {k: d for k in before for what, d in MOVES.items() if k.startswith(what)}
    return ({k: round(100 * (after[k] - before[k]), d) for k, d in may.items()},
            [f"MOVED: {k}" for k in sorted(set(before) - set(may)) if before[k] != after[k]])
