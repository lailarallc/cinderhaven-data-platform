"""A5.45 and A2.24 are estimates with no source (owner, 2026-12-24): the generator reads the signed words, and nothing else."""
import re
from pathlib import Path

import pytest
import yaml

import seed_config
import seed_scan_data as scan

ROWS = {r["anchor_id"]: r["value"] for r in yaml.safe_load(
    (Path(__file__).resolve().parents[1] / "vendor" / "realism" / "anchors.yml").read_text(encoding="utf-8"))}


def test_the_four_late_windows_are_the_signed_rows():
    said = re.search(r"Whole Foods (\d+), Sprouts (\d+), Costco (\d+), Regional (\d+)", ROWS["A5.45"]).groups()
    got = seed_config.RETAILER_OTIF_WINDOW_DAYS
    assert [got[k] for k in ("whole_foods", "sprouts", "costco", "regional")] == [int(d) for d in said]
    assert (got["walmart"], got["kroger"], len(got)) == (0, 2, 6)          # A5.15's own two


@pytest.mark.parametrize("group, sizes", [("delist-risk", seed_config.DELIST_RISK_SKUS), ("borderline", seed_config.BORDERLINE_SKUS)])
def test_a_pairs_pace_is_the_signed_straight_line(group, sizes):
    start, end = (int(v) / 100 for v in re.search(group + r"(?: falls in a straight line)? from (\d+)% to (\d+)%", ROWS["A2.24"]).groups())
    pairs = [(sku, chain) for chain, skus in sizes.items() for sku in skus]
    assert re.search(r"19 and 11 pairs", ROWS["A2.24"]) and len(pairs) == {"delist-risk": 19, "borderline": 11}[group]
    outside_the_trial = [p for p in pairs if p[0] not in scan.TRIAL_PACE]
    assert outside_the_trial
    for sku, chain in outside_the_trial:
        assert [scan.story_trend(sku, chain, p) for p in (0.0, 0.5, 1.0)] == pytest.approx([start, (start + end) / 2, end])
