"""A data-defect chargeback falls on a product each time it ships, not on the worst record whatever it sells
(DECISIONS 2026-12-20)."""
from __future__ import annotations

import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))

import seed_retailer as sr  # noqa: E402
from seed_config import ALL_SKUS, RETAILERS, compute_defect_profile  # noqa: E402


def _drawn(lines):
    rows = sr.generate_chargebacks(random.Random(3), {r["retailer_id"]: dict(lines) for r in RETAILERS})
    return Counter(r[3] for r in rows)


def test_two_products_with_one_score_are_charged_in_proportion_to_their_order_lines():
    by_score = {}
    for p in ALL_SKUS:
        by_score.setdefault(compute_defect_profile()[p["sku"]]["quality_score"], []).append(p["sku"])
    often, seldom = max(by_score.values(), key=len)[:2]
    got = _drawn({often: 900, seldom: 100})
    share = got[seldom] / sum(got.values())
    assert sum(got.values()) > 300 and abs(share - 0.10) < 0.05, f"{share:.2f} of the charges on a tenth of the lines"


def test_a_worse_record_is_still_charged_more_a_line():
    defect = compute_defect_profile()
    worst, best = (f(ALL_SKUS, key=lambda p: defect[p["sku"]]["quality_score"])["sku"] for f in (min, max))
    got = _drawn({best: 500, worst: 500})
    assert got[worst] > got[best]
