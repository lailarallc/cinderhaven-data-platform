"""What each account was charged, deducted and paid back, by year, on any world: read on two branches, it says whose draws a change moves
(rule 11). Raw only, nothing is judged. Not for a commit that carries U11's disasters."""
from __future__ import annotations

SQL = """
SELECT retailer_id, extract(year FROM deduction_date)::int, CASE WHEN deduction_type = 'promo_billback' THEN 'billbacks' ELSE 'deductions' END,
  sum(amount) FROM raw.retailer_deductions GROUP BY 1, 2, 3
UNION ALL SELECT distributor_id, extract(year FROM deduction_date)::int, 'deductions', sum(amount) FROM raw.distributor_deductions GROUP BY 1, 2
UNION ALL SELECT retailer_id, extract(year FROM month)::int, 'chargebacks', sum(amount) FROM raw.retailer_chargebacks GROUP BY 1, 2
UNION ALL SELECT distributor_id, extract(year FROM month)::int, 'chargebacks', sum(amount) FROM raw.distributor_chargebacks GROUP BY 1, 2
UNION ALL SELECT d.retailer_id, extract(year FROM d.deduction_date)::int, 'recovered', coalesce(sum(p.recovered_amount), 0)
  FROM raw.retailer_disputes p JOIN raw.retailer_deductions d USING (deduction_id) GROUP BY 1, 2
UNION ALL SELECT d.distributor_id, extract(year FROM d.deduction_date)::int, 'recovered', coalesce(sum(p.recovered_amount), 0)
  FROM raw.distributor_disputes p JOIN raw.distributor_deductions d USING (deduction_id) GROUP BY 1, 2
UNION ALL SELECT retailer_id, extract(year FROM received_date)::int, 'residual', sum(timing_residual) FROM raw.retailer_remittances GROUP BY 1, 2
UNION ALL SELECT distributor_id, extract(year FROM received_date)::int, 'residual', sum(timing_residual) FROM raw.distributor_remittances GROUP BY 1, 2"""


def measure(cur) -> dict:
    cur.execute(SQL)
    return {f"{account} {year} {what}": round(float(value), 2) for account, year, what, value in cur.fetchall()}
