"""The deductions dated 2025 whose payment arrived in 2023, by type and order, in dollars (ruling 20261226-0930, condition 1): what a change to 2025's
pool can move on a 2023 payment. Raw only, nothing is judged. Not for a commit that carries U11's disasters."""
from __future__ import annotations

SQL = """SELECT d.deduction_type, d.order_id, sum(d.amount) FROM raw.retailer_deductions d JOIN raw.retailer_remittances r USING (remittance_id)
    WHERE d.deduction_date >= DATE '2025-01-01' AND r.received_date < DATE '2024-01-01' GROUP BY 1, 2"""


def measure(cur) -> dict:
    cur.execute(SQL)
    return {f"{kind} {order}": round(float(amount), 2) for kind, order, amount in cur.fetchall()}
