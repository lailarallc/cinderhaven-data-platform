"""docs/sizing/own_site_slice12.py: the arithmetic slice 12's questions rest on. No seed, no database."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "generation"), str(ROOT / "vendor" / "realism")]
import group9_ledger as G  # noqa: E402
import own_site_slice12 as s  # noqa: E402

CENT = 0.005  # contract: not a registry value -- half a cent, a price's rounding


def test_the_shops_first_order_lands_on_the_rows_band():
    band = [(s.SHOP_CASES * (s.CASE * s.TIER_3 + p) + s.HANDLING) / (s.SHOP_CASES * s.CASE) for p in s.PARCEL]
    assert [round(x, 2) for x in band] == [6.83, 7.00, 7.17]           # contract: A3.17's printed band
    assert s.FLOOR == pytest.approx(max(band), abs=CENT) and s.PROMO < min(band)
    assert s.PROMO == pytest.approx(G.DTC_PRICE * (1 - s.DEPTH), abs=CENT)


def test_a_promo_jar_leaves_about_what_a_wholesale_jar_leaves_and_the_sign_crosses_in_the_parcel_band():
    """No text may say it earns less, or more (ruling 20261224-1930)."""
    more = [x["on the promo"] - x["at tier 3"] for x in (s.per_jar(G, p) for p in s.PARCEL)]
    assert [round(100 * m) for m in more] == [9, -8, -25]              # contract: the sentence's cents, at A3.26's parcel band
    assert all(s.per_jar(G, p)["on the promo"] > 0 for p in s.PARCEL)


def test_the_floor_never_binds_under_the_advertised_minimum():
    assert s.PROMO < s.FLOOR < s.MAP < G.DTC_PRICE


@pytest.mark.parametrize("t", range(3))
def test_one_site_wide_week_moves_the_printed_jar(t):
    assert round(s.site_wide(G, t, 1)["jar"], 2) != round(G.JAR_ONE_TIME[t], 2)
    assert s.site_wide(G, t, 0)["jar"] == pytest.approx(G.JAR_ONE_TIME[t])


def test_the_disputes_are_the_ledgers_own():
    for t, (lost, won, dollars) in enumerate(s.disputes(G)):
        r = G.own_site_returns(t)
        assert lost * dollars == pytest.approx(1e6 * (r["disputes"] + r["fees"]))
        assert won / (won + lost) == pytest.approx(G.CB_WIN)


def test_every_scripted_day_is_after_the_first_hold():
    assert s.CALLED > s.SIGNED
