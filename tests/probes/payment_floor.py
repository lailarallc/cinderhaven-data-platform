"""Payments whose deductions pass their gross (ruling 20261225-2300, question 3): finalize_remittances takes the trade line down to zero and no
further, so the net stops at zero or falls below it. Raw only. Nothing is judged."""
PAID = """SELECT remittance_id, {who}, received_date, gross_amount, net_amount, trade_allowance, chargebacks_applied, timing_residual, total_deductions,
    count(*) OVER (PARTITION BY {who} ORDER BY received_date, remittance_id ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING)
    FROM raw.{channel}_remittances ORDER BY remittance_id"""


def read(rows) -> dict:
    """`rows` as PAID gives them, one channel's: the payments at zero and below it, each one's account, month, dollars and how many follow."""
    out = {"payments": len(rows), "at zero": sum(r[4] == 0 for r in rows), "below zero": sum(r[4] < 0 for r in rows),
           "below zero, $": -sum(r[4] for r in rows if r[4] < 0)}
    for _id, who, day, gross, net, trade, charged, residual, _all, later in rows:
        if net <= 0:
            at = f"{who} received {day:%Y-%m}"
            out |= {f"{at}, gross": gross, f"{at}, net": net, f"{at}, trade": trade, f"{at}, chargebacks": charged, f"{at}, residual": residual,
                    f"{at}, payments after it": later}
    return out


def measure(cur) -> dict:
    out = {}
    for channel in ("retailer", "distributor"):
        cur.execute(PAID.format(who=f"{channel}_id", channel=channel))
        rows = cur.fetchall()
        out |= {f"{channel}: {k}": v for k, v in read(rows).items()}
        for r in rows:
            if r[0] == "DREM-0012":     # the payment the hold's run finds below zero at seed 18, in both arms
                out |= {f"DREM-0012, {k}": v for k, v in zip(("gross", "net", "trade", "chargebacks", "residual", "deductions"), r[3:9])}
    return {k: round(float(v), 2) for k, v in out.items()}
