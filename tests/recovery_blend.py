"""A4.07's blended figure on the built world: recovered dollars over disputed dollars, every dispute counted, late ones
too (owner, 2026-12-18). The per-tier gates leave late filings out and cannot see the evidence mix, so a world could
pass all three and still miss the blend: U13's did, at 30.8% against 34%.

`seed_runs.py` judges the cross-seed mean against the figure the vendored row prints, never one a run measured.
"""
from __future__ import annotations

import re
from pathlib import Path

ANCHORS = Path(__file__).resolve().parent.parent / "vendor" / "realism" / "anchors.yml"
GATE = "dispute_recovery_blended"

SQL = """
    select sum(coalesce(p.recovered_amount, 0)), sum(d.amount)
    from (select deduction_id, recovered_amount from raw.retailer_disputes
          union all select deduction_id, recovered_amount from raw.distributor_disputes) p
    left join (select deduction_id, amount from raw.retailer_deductions
               union all select deduction_id, amount from raw.distributor_deductions) d using (deduction_id)
    having count(*) = count(d.amount)"""


def centre(value: str) -> float:
    """The blend A4.07 prints. Exactly one, or an error: a reworded row must not pass unread."""
    found = re.findall(r"~(\d+(?:\.\d+)?)% DOLLAR recovery on disputed \$, BLENDED ACROSS BUCKETS", " ".join(value.split()))
    if len(found) != 1:
        raise ValueError(f"A4.07 prints {len(found)} blended recovery figures; expected one")
    return float(found[0]) / 100


def registered() -> float:
    import yaml
    rows = yaml.safe_load(ANCHORS.read_text(encoding="utf-8"))
    return centre(next(r["value"] for r in rows if r["anchor_id"] == "A4.07"))


def measure(cur) -> float:
    cur.execute(SQL)
    row = cur.fetchone()
    if row is None or not row[1]:
        raise RuntimeError("no disputed dollars, or a dispute whose deduction is missing")
    return float(row[0]) / float(row[1])
