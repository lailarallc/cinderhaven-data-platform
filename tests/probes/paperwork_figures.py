"""The figures the wholesale paperwork carries, on any world: the published ones by year (sql/canonical_gather.sql's own statements), and the deduction
rows' own measures (A4.05's mix, A4.06's filing rate, A4.09's unrecovered dollars, A4.19's residual, A10.17's mean). Raw and the marts only. Nothing
is judged. Not for a commit that carries U11's disasters: the mix by type is not read there (ruling 20261226-0100)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLISHED = ("chargebacks.retailer_amount.cy", "deductions.retailer_total.cy", "deductions.distributor_total.cy", "deductions.promo_billback.cy",
             "deductions.operational_waste_ex_billback.cy", "recoveries.retailer_amount.cy", "revenue.net_collected_retailer.cy",
             "revenue.b2b_invoiced.cy", "revenue.combined_invoiced.cy", "fulfillment.otif_walmart_pct.cy", "fulfillment.in_full_walmart_pct.cy",
             "fulfillment.otif_portfolio_pct.cy", "fulfillment.fill_rate_internal_pct.cy", "cogs.loaded_actual.cy", "workingcapital.dso_days.cy",
             "chargebacks.distributor_count.all_time", "deductions_recovery.", "disputes.cross_channel_recovered.all_time", "shipments.asn_late_rate.")
DEDUCTIONS = """WITH d AS (SELECT deduction_id, deduction_type, amount FROM raw.retailer_deductions UNION ALL
    SELECT deduction_id, deduction_type, amount FROM raw.distributor_deductions),
  f AS (SELECT deduction_id, recovered_amount FROM raw.retailer_disputes UNION ALL SELECT deduction_id, recovered_amount FROM raw.distributor_disputes)
SELECT d.deduction_type, count(*), sum(d.amount), count(f.deduction_id), coalesce(sum(d.amount) FILTER (WHERE f.deduction_id IS NOT NULL), 0),
  coalesce(sum(f.recovered_amount), 0) FROM d LEFT JOIN f USING (deduction_id) WHERE d.deduction_type <> 'promo_billback' GROUP BY 1"""
RESIDUAL = """SELECT sum(timing_residual), sum(gross_amount) FROM (SELECT timing_residual, gross_amount FROM raw.retailer_remittances
    UNION ALL SELECT timing_residual, gross_amount FROM raw.distributor_remittances) r"""


def measure(cur) -> dict:
    sys.path.insert(0, str(ROOT / "scripts"))
    import verify_canonical
    out = {}
    cur.execute(DEDUCTIONS)
    rows = [(kind, *map(float, rest)) for kind, *rest in cur.fetchall()]
    rows_n, dollars, filed_n, filed, back = (sum(r[i] for r in rows) for i in range(1, 6))
    for kind, n, amount, *_ in rows:
        out[f"{kind}, share of deducted dollars, %"] = 100 * amount / dollars
        out[f"{kind}, mean, $"] = amount / n
    out |= {"filed, % of deductions": 100 * filed_n / rows_n, "filed, % of deducted dollars": 100 * filed / dollars,
            "recovered, % of disputed dollars": 100 * back / filed, "recovered, % of deducted dollars": 100 * back / dollars}
    cur.execute(RESIDUAL)
    [(residual, gross)] = cur.fetchall()
    out["residual, % of payments' gross"] = 100 * float(residual) / float(gross)
    for sql in verify_canonical.gather_statements((ROOT / "sql" / "canonical_gather.sql").read_text(encoding="utf-8")):
        cur.execute(sql)
        for (line,) in cur.fetchall():
            key, _, value = line.partition("|")
            if key.startswith(PUBLISHED) and "trailing" not in key:
                out[key] = float(value)
    return {k: round(v, 4) for k, v in out.items()}
