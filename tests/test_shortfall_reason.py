"""The shortfall reason draw at any run seed's defect profile: one fill_rng draw, never a failed draw.

Fast tier: seed_retailer._shortfall_reason with a stub defect profile, no database. Run seed 20's profile leaves
17.95% of SKUs below the strong data-quality score, under Whole Foods' 25% data weight (the 30-seed run, 2026-12-10).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))

import seed_config  # noqa: E402
from seed_retailer import _shortfall_reason  # noqa: E402

MIX = seed_config.SHORTFALL_REASON_MIX["whole_foods"]
WEAK, STRONG = seed_config.EVIDENCE_DQ_STRONG_MIN - 1, seed_config.EVIDENCE_DQ_STRONG_MIN
DEFECT = {"weak": {"quality_score": WEAK}, "strong": {"quality_score": STRONG}}


def _draws(sku, share, n=2000):
    rng = random.Random(7)
    out = [_shortfall_reason(rng, MIX, sku, "UPS Freight", DEFECT, share) for _ in range(n)]
    return out, rng.random()


def test_an_eligible_sku_under_a_share_below_the_data_weight_draws_a_data_defect():
    for share in (MIX["data_defect"] - 0.07, MIX["data_defect"]):
        out, _ = _draws("weak", share)
        assert set(out) == {"data_defect"}


def test_a_clean_sku_never_draws_a_data_defect_at_any_share():
    for share in (0.18, 0.25, 0.28):
        out, _ = _draws("strong", share)
        assert "data_defect" not in out and len(set(out)) == 3


def test_the_draw_takes_one_fill_rng_draw_at_every_share():
    """The fill stream holds: the same next draw after n reasons, whatever the share."""
    nxt = {_draws(sku, share)[1] for sku in DEFECT for share in (0.18, 0.25, 0.28, 0.44)}
    assert len(nxt) == 1


def test_above_the_data_weight_the_rescale_is_unchanged():
    w_d, e = MIX["data_defect"], 0.28
    out, _ = _draws("weak", e, n=20000)
    scaled = w_d * (1 - w_d) / (e - w_d)
    share = scaled / (scaled + 1 - w_d)
    assert abs(out.count("data_defect") / len(out) - share) < 0.01
