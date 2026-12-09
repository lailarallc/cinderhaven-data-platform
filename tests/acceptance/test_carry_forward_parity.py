"""Carry-forward parity (plan U7; spec:03 §Carry-forward register). PYTEST_DONT_REWRITE

One test per row of 03's register, each asserting the row's parity column. The register is the plan's table of
rows and the unit that generates or carries each; it is read here as a list of rows, never a count.

A row whose parity check today's tables can answer runs its check. Every other row fails, naming its writer unit and
the parity it asserts: the writer turns it green by landing the output and the check in one commit (plan U7: "each
generating unit lists this file on its Test line"). U12 confirms the whole file green.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def costing_layer(conn) -> list[str]:
    """Structural parity: every table sql/costing_schema.sql creates is populated, and every catalogue SKU is costed.
    No value hash: the regen changes the catalogue (A2.01) and the volume (A1.02)."""
    ddl = (ROOT / "sql" / "costing_schema.sql").read_text(encoding="utf-8")
    tables = re.findall(r"CREATE TABLE (costing\.[a-z_]+)", ddl)
    bad = []
    with conn.cursor() as cur:
        for t in tables:
            cur.execute(f"select exists (select 1 from {t})")
            if not cur.fetchone()[0]:
                bad.append(f"{t} is empty")
        # A2.01's SKUs, as the register row says: the sellable sizes. A2.04's club packs enter product_master from
        # Q2 y3 (U9 R1 step 3b) and are costed once they sell (U10).
        cur.execute("select sku from raw.product_master where pack_format = 'each' "
                    "except select sku from costing.fct_product_costs")
        bad += [f"{s}: in the catalogue, never costed" for (s,) in cur.fetchall()]
    return bad


#: (register row, writer unit(s), the row's parity assertion, its check or None while its writer owes it)
REGISTER = [
    ("Trade promotions", "U11", "every promo type A7.18 registers for each account, at that account; count per "
     "retailer-year in A7.18's band", None),
    ("Promo response", "U11", "the overlay's calendar, response, price movement and assortment churn present in the "
     "seeders; share of measured units on promotion at A7.16", None),
    ("Seasonality", "U10", "monthly index per category in A7.19's band; Q4/Q1 per A7.19; the Q4 fill dip on A5.11's "
     "internal fill", None),
    ("Peaks and valleys", "U9, U10", "every A2.09 archetype at its share; at-risk and fading decline; delist-risk "
     "and borderline at A2.09's per-retailer counts", None),
    ("New products", "U10", "launches at or above A1.10's floor; catalogue exits at or above A11.21's 10th "
     "percentile; each with a run and a submission", None),
    ("Out of stocks -- manufacturer", "U9, U10", "stockout weeks reconcile to production timing", None),
    ("Out of stocks -- shelf / voids", "U9", "all three void patterns present; cluster dominant", None),
    ("Returns -- DTC", "U10", "glass returns above non-glass; every refund reason present", None),
    ("Causal fulfillment", "U10, U11", "fill and OTIF in band; R6's five-term decomposition sums exactly", None),
    ("Evidence-tiered disputes", "U11", "outcome distribution by evidence tier in band (A6.20)", None),
    ("Operational chargebacks", "U11", "chargeback dollars reconcile to their triggering events", None),
    ("Remittance residual", "U11", "the residual inside A4.01's pool at A4.19's base, carved pro rata by type",
     None),
    ("Product-data defects", "U9", "defect share at A11.16's target; every defect in the defect ledger", None),
    ("Costing layer", "U9", "every costing table populated; every A2.01 SKU costed; PPV and lots present",
     costing_layer),
    ("Canonical lock and drift gate", "U12", "every class A and B consumer repo's refresh green", None),
]


@pytest.mark.db
@pytest.mark.world("final")
@pytest.mark.parametrize("row,writer,parity,check", REGISTER, ids=[r[0] for r in REGISTER])
def test_the_register_row_keeps_parity(db, row, writer, parity, check):
    assert check is not None, f"{row}: owed by {writer} -- {parity}"
    assert check(db) == []
