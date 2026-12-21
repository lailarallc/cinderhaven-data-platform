"""A7.19's checks, each proven able to fail, and the generator's own shape against the row (tests/season.py)."""
from __future__ import annotations

import random
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import season as s  # noqa: E402
import season_expectation  # noqa: E402
import seed_ladder as lv  # noqa: E402
import seed_season as gen  # noqa: E402
from seed_config import ALL_SKUS, CLUB_SKUS  # noqa: E402

REG = s.registry()
WEEKS = [date(2023, 1, 7) + timedelta(weeks=i) for i in range(156)]


def _units():
    return {c: {w: 1000 * (1 + w.year - 2023) * s.week_rate(REG, c, w) for w in WEEKS} for c in REG["lift"]}


def _lines():
    base = {"sauces": 12, "condiments": 8, "gifting": 6, "flat": 13}
    return {(c, m): round(400 * n * (REG["lift"][c][1] if m in REG["lift"][c][0] else 1)) for c, n in base.items() for m in s.MONTHS}


def _orders():
    return {(y, m): 1e4 * REG["index"][m] * s.mean_lift(REG, ALL_SKUS, m) for y in (2023, 2024, 2025) for m in s.MONTHS}


def test_the_row_reads_as_it_prints():
    assert REG["index"][2] == 0.917 and REG["index"][12] == 1.06
    assert REG["lift"]["sauces"] == (frozenset({5, 6, 7, 8}), 1.2)
    assert REG["lift"]["gifting"] == (frozenset({11, 12}), 1.25)
    assert REG["lift"]["condiments"] == (frozenset({5, 6, 7}), 1.1)


def test_a_world_on_the_row_passes():
    assert s.scan_problems(REG, _units()) == []
    assert s.line_mix_problems(REG, _lines()) == []
    assert s.order_month_problems(REG, ALL_SKUS, _orders()) == []


def test_the_retired_december_fails():
    units = _units()
    units["flat"] = {w: u * (1.45 if w.month == 12 else 1) for w, u in units["flat"].items()}
    for centre in (None, season_expectation.tilt()):
        got = s.scan_problems(REG, units, centre=centre)
        assert any(x.startswith("flat Dec") and "outside" in x for x in got)
        assert any(x.startswith("flat Dec") and "A7.19 gives" in x for x in got)


def _scaled(by):
    """The row's world, each category-month times by(category, month abbreviation)."""
    return {c: {w: u * by(c, f"{w:%b}") for w, u in v.items()} for c, v in _units().items()}


def test_a_world_on_the_row_with_the_outage_tilt_passes_the_centred_check():
    tilt = season_expectation.tilt()
    assert s.scan_problems(REG, _scaled(lambda c, m: tilt[f"{c} {m}"]), centre=tilt) == []


def test_a_january_under_the_row_fails_the_centred_check_alone():
    """A wide category's January halfway between the two bands' lower edges: inside the one on A7.19, outside the one
    around the tilt every world shares. The edges are read from the fixture, so a redrawn tilt moves the plant with it."""
    tilt = season_expectation.tilt()
    low = (1 - s.SCAN_TOLERANCE) * (1 + tilt["flat Jan"]) / 2
    drop = 11 * low / (12 - low)      # the index is over the year's mean, which the month pulls down with it
    units = _scaled(lambda c, m: drop if (c, m) == ("flat", "Jan") else 1.0)
    assert s.scan_problems(REG, units) == []
    assert [x[:8] for x in s.scan_problems(REG, units, centre=tilt)] == ["flat Jan"]


def test_a_category_without_its_lift_fails():
    units = dict(_units(), gifting=_units()["flat"])
    for centre in (None, season_expectation.tilt()):
        got = s.scan_problems(REG, units, centre=centre)
        assert any(x.startswith("gifting Q4/Q1") for x in got) and any(x.startswith("gifting Dec") for x in got)
    lines = {k: (2400 if k[0] == "gifting" else n) for k, n in _lines().items()}
    assert [x.split(":")[0] for x in s.line_mix_problems(REG, lines)] == ["gifting"]


def test_orders_on_the_retired_constants_fail():
    old = {1: 0.75, 2: 0.80, 11: 1.35, 12: 1.45}
    orders = {(y, m): 110 * old.get(m, 1.0) for y, m in _orders()}      # about the small shops' 1,300 a year
    assert {x[:3] for x in s.order_month_problems(REG, ALL_SKUS, orders)} >= {"Jan", "Nov", "Dec"}


# ---------------------------------------------------------------- the generator's shape is the row's
def test_every_product_carries_the_rows_shape_every_day():
    for p in ALL_SKUS + CLUB_SKUS:
        cat, year = s.category(p), [date(2024, 1, 1) + timedelta(days=i) for i in range(366)]
        got, want = [gen.day_index(p["sku"], d) for d in year], [s.day_rate(REG, cat, d) for d in year]
        scale = sum(got) / sum(want)
        assert max(abs(g / w / scale - 1) for g, w in zip(got, want)) < 1e-9, p["sku"]


def test_a_week_is_the_mean_of_its_days():
    sku, end = ALL_SKUS[0]["sku"], date(2023, 5, 6)            # it runs from April 30 into May
    assert gen.week_index(sku, end) == pytest.approx(
        sum(gen.day_index(sku, end - timedelta(days=i)) for i in range(7)) / 7)


def test_order_days_follow_the_rows_months():
    for y, (days, cum) in lv.order_days(lambda: 1.0).items():
        if y > 2025:
            continue
        level = [b - a for a, b in zip([0.0] + cum, cum)]
        got = Counter()
        for d, w in zip(days, level):
            got[d.month] += w
        assert s.order_month_problems(REG, ALL_SKUS, {(y, m): 1e6 * got[m] / cum[-1] for m in s.MONTHS}) == []
        assert got[12] / got[2] == pytest.approx(
            REG["index"][12] * s.mean_lift(REG, ALL_SKUS, 12) / REG["index"][2], rel=1e-9)


def test_an_orders_products_follow_their_lifts():
    rng, cat, n = random.Random(1), {p["sku"]: s.category(p) for p in s.kept(ALL_SKUS)}, Counter()
    for m in s.MONTHS:
        for _ in range(4000):
            got = gen.pick(rng, 4, date(2024, m, 15))
            assert len({p["sku"] for p in got}) == 4
            n.update((cat[p["sku"]], m) for p in got if p["sku"] in cat)
    assert s.line_mix_problems(REG, n) == []
