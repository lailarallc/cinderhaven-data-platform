"""Late filings, worked out from dates (ruled by the reviewer, 2026-12-17, for owner review). PYTEST_DONT_REWRITE

The recovery gate reads disputes filed in time. This is the check that stops a bad dispute leaving that gate by being
flagged late: lateness is recomputed from the filing date, the deduction date and A4.10's windows and must equal the
flag on every row, and every late filing is lost, recovers nothing and still took the clerk's time.
"""
from __future__ import annotations

import re
from collections import Counter

#: A4.10's account names, as its row writes them, and the platform's ids
ACCOUNTS = {"Kroger": "RET-KROGER", "KeHE": "DIST-KEHE", "Walmart": "RET-WALMART", "Whole Foods": "RET-WHOLEFOODS",
            "Sprouts": "RET-SPROUTS", "Regional": "RET-REGIONAL"}

SQL = """SELECT d.dispute_id, x.retailer_id, d.filed_date, x.deduction_date, d.filed_late, d.outcome,
       coalesce(d.recovered_amount, 0), d.labor_hours, d.disputed_amount, d.evidence_quality
FROM raw.retailer_disputes d JOIN raw.retailer_deductions x USING (deduction_id)
UNION ALL SELECT d.dispute_id, x.distributor_id, d.filed_date, x.deduction_date, d.filed_late, d.outcome,
       coalesce(d.recovered_amount, 0), d.labor_hours, d.disputed_amount, d.evidence_quality
FROM raw.distributor_disputes d JOIN raw.distributor_deductions x USING (deduction_id)"""


def windows(value: str) -> dict:
    """{account id: days} read off A4.10's own words; UNFI's are written as 12 months."""
    out = {aid: int(re.search(rf"{name}\D{{0,40}}?(\d+)(?: days)?", value).group(1)) for name, aid in ACCOUNTS.items()}
    months = int(re.search(r"UNFI\D{0,40}?(\d+) months", value).group(1))
    return {**out, "DIST-UNFI": round(months * 365 / 12)}   # contract: not a registry value -- days in a year


def problems(rows, window: dict) -> list[str]:
    bad, late = [], 0
    for did, acct, filed, deducted, flag, outcome, recovered, hours, *_ in rows:
        is_late = acct in window and (filed - deducted).days > window[acct]
        late += is_late
        if is_late != flag:
            bad.append(f"{did}: {(filed - deducted).days} days at {acct}, flagged {'late' if flag else 'in time'}")
        if is_late and (outcome != "lost" or float(recovered) != 0 or not float(hours or 0) > 0):
            bad.append(f"{did}: late, yet {outcome}, ${float(recovered):,.2f} recovered, {hours} hours")
    return bad or ([] if late else ["no filing ran late in this world"])


def summary(rows) -> dict:
    """What the in-time gate leaves out, for the close report: each tier with the late filings in, the late count and
    dollars by account, and recovery on every filed dollar."""
    tier, got, late = Counter(), Counter(), {}
    for _, acct, _, _, flag, _, recovered, _, amount, quality in rows:
        for k in (quality, "all"):
            tier[k] += float(amount)
            got[k] += float(recovered)
        if flag:
            n, d = late.get(acct, (0, 0.0))
            late[acct] = (n + 1, d + float(amount))
    return {"recovery, late in": {k: got[k] / tier[k] for k in sorted(tier)}, "late by account": dict(sorted(late.items())),
            "mix": {k: n / len(rows) for k, n in sorted(Counter(r[9] for r in rows).items())}}
