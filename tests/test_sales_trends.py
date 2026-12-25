"""The peaks-and-valleys check on made-up scans: right ones pass, each planted fault is named. No database."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]

import realism_bundle  # noqa: E402
import sales_trends as t  # noqa: E402
import seed_config as c  # noqa: E402
import seed_scan_data as scan  # noqa: E402

RATES = {"slow": 0.20, "fast": 0.35}
STORIES = {("R", "risky")}


def _kept(growth=1.4, **pace):
    """{size: what it keeps a year} on a chain that grows by `growth` whatever the size."""
    sizes = {"flat1": 1.0, "flat2": 0.98, "flat3": 1.02, "slow": 0.80, "fast": 0.65, "risky": 0.75, **pace}
    rows = [("R", s, y, None, 5.0 * (growth * k) ** i * 100, 100) for s, k in sizes.items() for i, y in enumerate(t.YEARS)]
    return t.yearly(rows, lambda chain, s: s.startswith("flat"), {})


def test_decliners_at_their_rates_pass_whatever_the_chain_grows_by():
    for growth in (0.9, 1.0, 1.6):
        assert t.trend_problems(_kept(growth), RATES, STORIES) == []


@pytest.mark.parametrize("pace,named", [({"slow": 1.0}, "slow"), ({"fast": 0.80}, "fast"), ({"slow": 0.65}, "slow"),
                                        ({"risky": 1.01}, "R risky")])
def test_a_size_that_does_not_fall_or_falls_at_the_other_rate_is_named(pace, named):
    bad = t.trend_problems(_kept(**pace), RATES, STORIES)
    assert bad and all(x.startswith(named) for x in bad), bad


def test_a_decliner_no_door_carries_all_window_is_named():
    kept = {k: v for k, v in _kept().items() if k[1] != "fast"}
    assert t.trend_problems(kept, RATES, STORIES) == ["fast: on no shelf all the time it is sold"]


def test_a_size_that_leaves_is_read_over_the_full_years_it_was_sold():
    gone = {"slow": date(2025, 1, 1), "fast": date(2024, 1, 1)}
    rows = [("R", s, y, None, 500.0, 100) for s in ("flat1", "flat2") for y in t.YEARS]
    rows += [("R", "slow", y, date(2025, 1, 1), 500.0 * 0.8 ** i, 100) for i, y in enumerate(t.YEARS[:2])]
    rows += [("R", "slow", 2024, date(2024, 6, 1), 9000.0, 100)]                 # a door that dropped it early is not read
    rows += [("R", "fast", 2023, date(2024, 1, 1), 500.0, 100)]
    kept = t.yearly(rows, lambda chain, s: s.startswith("flat"), gone)
    assert kept["R", "slow"] == pytest.approx([0.8]) and ("R", "fast") not in kept
    assert t.full_years(gone["fast"]) == (2023,)


def test_the_catalogue_holds_a209s_counts_and_a_lost_archetype_or_list_is_named():
    want = {"star": 6, "fading": 3}
    have = {f"s{i}": "star" for i in range(6)} | {f"f{i}": "fading" for i in range(3)}
    lists = {"R": ["a", "b", "c"]}, {"R": ["d"]}
    assert t.count_problems(have, want, *lists) == []
    assert t.count_problems({k: "star" for k in have}, want, *lists) == ["star: 9 sizes, A2.09 gives 6", "fading: 0 sizes, A2.09 gives 3"]
    assert t.count_problems(have, want, {"R": ["a"]}, lists[1]) == ["R: 1 delist-risk sizes, A2.09 gives 3 to 4"]


def test_every_decliner_loses_a209s_share_a_year_and_no_other_archetype_moves():
    rates = realism_bundle.load().constant("group11_compliance", "DECLINE")
    for sku, kind in c.SKU_ARCHETYPES.items():
        assert scan.story_trend(sku, None, 0.0) == 1.0
        assert scan.story_trend(sku, None, 2 / 3) == pytest.approx((1 - rates.get(kind, 0.0)) ** 2), sku
