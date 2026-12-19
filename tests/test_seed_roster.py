"""The roster draw (plan U13): A9.04's heads, A9.07's turnover and tenure, on a stream of its own."""
from __future__ import annotations

import random
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import median

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import realism_bundle  # noqa: E402
import seed_roster as sr  # noqa: E402

YEARS = (2023, 2024, 2025)   # the window's years; generation runs two days into 2026


@pytest.fixture(scope="module")
def bundle():
    return realism_bundle.load()


@pytest.fixture(scope="module")
def rows(bundle):
    return sr.plan(bundle)


@pytest.fixture(scope="module")
def many(bundle):
    """The draw over many streams: one roster is too small to test a rate on."""
    real = sr.init_rng
    try:
        out = []
        for s in range(300):
            sr.init_rng = lambda seed, s=s: random.Random(seed * 1000 + s)
            out.append(sr.plan(bundle))
        return out
    finally:
        sr.init_rng = real


def _employed(rows, day):
    return [r for r in rows if r["hire_date"] <= day and (r["separation_date"] is None or r["separation_date"] >= day)]


def test_heads_by_role_hold_the_registered_roster_on_every_day_of_each_year(bundle, rows):
    for y, want in zip(YEARS, sr.heads(bundle), strict=True):
        for k in range((date(y, 12, 31) - date(y, 1, 1)).days + 1):
            assert Counter(r["role"] for r in _employed(rows, date(y, 1, 1) + timedelta(days=k))) == want


def test_the_company_totals_are_a9_04s(bundle):
    rows = yaml.safe_load((bundle.vendor / "anchors.yml").read_text(encoding="utf-8"))
    text = next(r["value"] for r in rows if r["anchor_id"] == "A9.04")
    totals = [sum(h.values()) for h in sr.heads(bundle)]
    assert text.startswith("Headcount " + " / ".join(str(n) for n in totals))


def test_leadership_never_leaves_and_the_opening_clerk_has_the_registered_tenure(rows):
    assert all(r["separation_date"] is None for r in rows if r["role"] in sr.LEADERSHIP)
    clerk = next(r for r in rows if r["seat"] == "clerk-1")
    assert (sr.WINDOW_START - clerk["hire_date"]).days == round(sr.CLERK_TENURE * sr.YEAR_DAYS)


def test_turnover_by_group_is_the_registered_rate(bundle, many):
    for group, rate in sr.TURNOVER.items():
        left = sum(r["separation_date"] is not None and r["separation_date"].year in YEARS for rs in many for r in rs if sr.group_of(r["role"]) == group)
        seat_years = len(many) * sum(n for h in sr.heads(bundle) for role, n in h.items() if sr.group_of(role) == group)
        want = rate * seat_years
        assert abs(left - want) <= 4 * want ** 0.5, f"{group}: {left} leavers, {want:.0f} expected"   # a count's noise


def test_opening_tenure_medians_are_the_registered_ones(many):
    def at(roles):
        return median((sr.WINDOW_START - r["hire_date"]).days / sr.YEAR_DAYS
                      for rs in many for r in _employed(rs, sr.WINDOW_START) if r["role"] in roles)
    assert at(("production",)) == pytest.approx(sr.PRODUCTION_TENURE, rel=0.05)
    assert at(sr.SALES) == pytest.approx(sr.SALES_TENURE, rel=0.08)


def test_the_draw_repeats(bundle, rows):
    assert sr.plan(bundle) == rows
