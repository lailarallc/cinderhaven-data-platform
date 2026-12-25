"""U10: nine sizes sell at the pinned trial's pace and A10.16's spread is the whole catalogue's (reviewer's ruling
20261220-1045). Config-level, no database: the solve, the draw, the labels and the path over time."""
from __future__ import annotations

import math
import random
import statistics
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))

import catalogue_pace  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402
import seed_scan_data as s  # noqa: E402
import shelf_plan  # noqa: E402

SIGMA = realism_bundle.load().constant("group10_floors", "SIGMA_VELOCITY")
SIZES = [p["sku"] for p in c.ALL_SKUS]


def _draw(seed):
    m = s.catalogue_multiplier(random.Random(seed), SIGMA)
    return {k: m[k] for k in SIZES}


def _spread(draw, seeds=4000) -> float:
    """The root of the mean sample variance of the log multipliers over many catalogues."""
    return math.sqrt(statistics.fmean(statistics.variance([math.log(v) for v in draw(i).values()]) for i in range(seeds)))


def test_the_nine_sell_at_the_trials_ratio_to_the_whole_catalogues_median_in_every_draw():
    assert set(c.TRIAL_PACE) == c.PRUNED_SIZES | set(c.LAUNCHED_2022) and len(c.TRIAL_PACE) == 9
    for seed in range(200):
        m = _draw(seed)
        middle = statistics.median(m.values())
        for sku, ratio in c.TRIAL_PACE.items():
            assert m[sku] == pytest.approx(ratio * middle), sku


def test_the_whole_catalogue_spreads_a1016s_sigma():
    """Standard error over 4,000 catalogues is about 0.0015."""
    assert _spread(_draw) == pytest.approx(SIGMA, abs=0.006)


@pytest.mark.parametrize("others", [SIGMA, 0.60])
def test_the_spread_check_fails_when_the_rest_are_drawn_at_another_sigma(monkeypatch, others):
    monkeypatch.setattr(s, "solve_others", lambda *_a: others)
    assert abs(_spread(_draw) - SIGMA) > 0.05


def test_the_solve_never_returns_a_sigma_the_fixed_sizes_leave_no_room_for():
    with pytest.raises(ValueError):
        catalogue_pace.solve_others(0.5, tuple(c.TRIAL_PACE.values()), len(SIZES))


def test_the_size_draw_leaves_the_stream_where_39_log_normal_draws_did():
    a, b = random.Random(7), random.Random(7)
    s.catalogue_multiplier(a, SIGMA)
    for _ in SIZES:
        b.lognormvariate(0, 1)
    assert a.random() == b.random()


def test_a_2022_launch_above_the_median_is_a_star_and_one_below_it_moderate():
    for sku in c.LAUNCHED_2022:
        assert c.SKU_ARCHETYPES[sku] == ("star" if c.TRIAL_PACE[sku] > 1 else "moderate"), sku


def test_the_nine_follow_the_trials_path_and_sit_on_no_risk_list():
    rates = realism_bundle.load().constant("group11_compliance", "DECLINE")
    for r in c.DELIST_RISK_SKUS:
        assert not set(c.TRIAL_PACE) & (set(c.DELIST_RISK_SKUS[r]) | set(c.BORDERLINE_SKUS[r])), r
    for sku in c.TRIAL_PACE:
        kept = 1 - rates.get(c.SKU_ARCHETYPES[sku], 0.0)
        assert s.story_trend(sku, "RET-KROGER", 0.0) == 1.0
        assert s.story_trend(sku, "RET-KROGER", 1 / 3) == pytest.approx(kept), sku


def _pruned_readings(monkeypatch, launches: bool) -> dict:
    """{(size, quarter): its multiplier over the live median, a draw at a time} in its last two quarters."""
    b = realism_bundle.load()
    trial = b.trial()
    name = {i: c.ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    leaves = {name[x["id"]]: x["quarter"] for x in trial["exits"] if x["id"] in name}
    since = {shelf_plan.LAUNCH_CODE[x["id"]]: x["quarter"] for x in trial["launches"]}
    out: dict = {}
    for seed in range(300):
        m = _draw(seed)
        monkeypatch.setattr(s, "catalogue_multiplier", lambda _rng, _sigma, m=m: dict(m))
        sold = shelf_plan.velocity.__wrapped__()[0] if launches else {}     # the platform's own launch pace, this draw's
        for sku in c.PRUNED_SIZES:
            for t in (leaves[sku] - 2, leaves[sku] - 1):
                pace = {k: v * s.story_trend(k, None, (t + 1) / 12) for k, v in m.items() if leaves.get(k, 99) >= t}
                pace |= {k: sold[k] for k, q in since.items() if k in sold and q < t
                         and shelf_plan.quarter_start(t) < c.DISCONTINUED.get(k, date.max)}
                out.setdefault((sku, t), []).append(pace[sku] / statistics.median(pace.values()))
        monkeypatch.undo()
    return out


def test_every_pruned_size_is_under_a1126s_bar_in_both_quarters_before_it_leaves(monkeypatch):
    """A11.26: under 25% of the live median for two quarters. Read as the trial reads it: the catalogue multiplier with
    its decline at the quarter's end, over the median of every live non-club size, the window's earlier launches with them
    (group11_compliance's loop takes it before the quarter's own launch; ruling 20261224-2245)."""
    share = realism_bundle.load().constant("group11_compliance", "PRUNE_SHARE")
    read = _pruned_readings(monkeypatch, launches=True)
    print(f"the fastest pruned size in its last two quarters: {max(map(max, read.values())):.4f} of the live median, bar {share}")
    assert {k: sum(x >= share for x in v) for k, v in read.items() if max(v) >= share} == {}


def test_a_median_without_the_windows_launches_puts_a_pruned_size_over_the_bar(monkeypatch):
    share = realism_bundle.load().constant("group11_compliance", "PRUNE_SHARE")
    assert any(max(v) >= share for v in _pruned_readings(monkeypatch, launches=False).values())
