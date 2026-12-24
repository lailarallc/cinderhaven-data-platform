"""Scan revenue's count and prices on the built world, and the planted faults that must fail (tests/scan_revenue.py).
The total against A1.04's identity is judged across seeds (tests/seed_runs.py, a104_scan_revenue). PYTEST_DONT_REWRITE"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import scan_revenue as sr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "generation"))
import realism_bundle  # noqa: E402
import seed_config  # noqa: E402


@pytest.fixture(scope="module")
def ident():
    return sr.identity(realism_bundle.load())


SAUCE_12 = seed_config.ALL_SKUS[0]["sku"]   # A3.30's first size, the 12 oz sauce A7.03 counts in
SIZE = next(p["sku"] for p in seed_config.ALL_SKUS if (p["sku"], "Kroger", 0) in seed_config.SHELF_BY_YEAR)


def _sold(ident, price=lambda b, t: None):
    """The identity's own units, sold at the banner's average shelf unless `price` gives another."""
    return [("X", b, t, u * 1e6 / (0.6 if b == "independents" else 1), u * 1e6 / (0.6 if b == "independents" else 1)
             * (price(b, t) or ident[t]["shelf"][b])) for t in sr.YEARS for b, u in ident[t]["units"].items()]


def _report():
    return realism_bundle.load().constant("group10_floors", "A728_DISTRIBUTOR_REPORTING")


def test_the_identitys_banners_add_up_to_its_retail_dollars(ident):
    for t in sr.YEARS:
        assert sum(ident[t]["units"][b] * ident[t]["shelf"][b] for b in ident[t]["units"]) == pytest.approx(ident[t]["retail"])


def test_the_identitys_own_units_at_its_own_shelf_have_no_gap_in_any_term(ident):
    assert _report() == pytest.approx(0.6)   # contract: not a registry value -- _sold's weight, held to the bundle's
    for got in sr.terms(_sold(ident), ident, _report(), {"X": 1.0}):
        assert [got[k] for k in ("units", "banner_mix", "size_mix", "total")] == pytest.approx([1] * 4)


def test_one_banners_shelf_a_dollar_up_moves_the_size_term_only_and_the_terms_multiply_to_the_total(ident):
    sold = _sold(ident, lambda b, t: ident[t]["shelf"][b] + 1 if b == "Kroger" else None)
    for got in sr.terms(sold, ident, _report(), {"X": 1.0}):
        assert (got["units"], got["banner_mix"]) == pytest.approx((1, 1)) and got["size_mix"] > 1.001
        assert got["units"] * got["banner_mix"] * got["size_mix"] == pytest.approx(got["total"])


def test_a_banner_selling_double_moves_units_and_banner_mix_and_not_size(ident):
    sold = [(k, b, t, u * (2 if b == "Walmart" else 1), d * (2 if b == "Walmart" else 1)) for k, b, t, u, d in _sold(ident)]
    for got in sr.terms(sold, ident, _report(), {"X": 1.0}):
        assert got["units"] > 1 > got["banner_mix"] and got["size_mix"] == pytest.approx(1)
        assert 1 + sum(got["by_banner"].values()) == pytest.approx(got["banner_mix"])


def test_a_size_sold_at_its_own_rate_is_the_same_sauce_units_and_at_the_12_oz_rate_is_not(ident):
    """The fault of U9's seeder: a size that sells two for one sauce unit, sold one for one, halves its units."""
    half = [("X", b, t, u * 2, d) for _k, b, t, u, d in _sold(ident)]
    for got in sr.terms(half, ident, _report(), {"X": 2.0}):
        assert (got["units"], got["total"]) == pytest.approx((1, 1))
    for got in sr.terms(_sold(ident), ident, _report(), {"X": 2.0}):
        assert got["units"] == pytest.approx(0.5) and got["total"] == pytest.approx(1)


def test_each_chains_pace_gives_back_the_identitys_units_and_a703s_blend(ident):
    b = realism_bundle.load()
    grid, pace = b.constant("group10_floors", "live_door_sku_weeks"), b.constant("group10_floors", "banner_velocity")()
    for t in sr.YEARS:
        got = {k: pace[t].get(k, 0.0) * grid(k, t) * (_report() if k == "independents" else 1) / 1e6 for k in ident[t]["units"]}
        assert got == pytest.approx(ident[t]["units"])
        assert sum(got.values()) * 1e6 / ident[t]["weeks"] == pytest.approx(b.constant("group10_floors", "scan_identity")()[t]["upw"])


LAST, DARK = 9, (2, 4)
HONEST = {("a", "s1"): (0, 10, 0, 9), ("a", "s2"): (3, 7, 3, 9), ("a", "dark"): (0, 8, 0, 7), ("a", "void"): (0, 0, None, None)}


def test_an_honest_count_closes_by_class():
    void = {("a", "void")}
    assert sr.count_problems(HONEST, void, LAST, DARK) == []
    got = sr.week_classes(HONEST, void, {"s1": 1, "s2": 1, "dark": 1, "void": 1}, [0] * 10)[0]
    assert got == {"authorized": 37, "scanned": 25, "never_stocked": 10, "went_dark": 2}


@pytest.mark.parametrize("planted", [{("a", "void"): (0, 10, 0, 9)}, {("a", "s1"): (0, 0, None, None)},
                                     {("a", "s1"): (0, 9, 0, 9)}, {("a", "s2"): (3, 6, 4, 9)}, {("a", "dark"): (0, 9, 0, 8)}],
                         ids=["a void counted as scanned", "unscanned and not a void", "a missing week", "a late start",
                              "dark for less than a cutoff allows"])
def test_a_planted_miscount_fails(planted):
    assert sr.count_problems({**HONEST, **planted}, {("a", "void")}, LAST, DARK) != []


def test_a_closed_shelf_ends_its_weeks_and_a_scan_after_it_fails():
    """A size its store took off after week 4: its weeks end there, whole; a row past it, or short of it, fails."""
    gone, off = ("a", "gone"), {("a", "gone"): 4}
    honest = {**HONEST, gone: (0, 5, 0, 4)}
    assert sr.count_problems(honest, {("a", "void")}, LAST, DARK, off) == []
    assert sr.count_problems(honest, {("a", "void")}, LAST, DARK) != []
    assert sr.count_problems({**HONEST, gone: (0, 6, 0, 5)}, {("a", "void")}, LAST, DARK, off) != []
    assert sr.count_problems({**HONEST, gone: (0, 4, 0, 3)}, {("a", "void")}, LAST, DARK, off) != []
    weight = {"s1": 1, "s2": 1, "dark": 1, "void": 1, "gone": 1}
    assert sr.week_classes(honest, {("a", "void")}, weight, [0] * 10, off)[0] == {
        "authorized": 42, "scanned": 30, "never_stocked": 10, "went_dark": 2}


def test_a_shelf_a_step_off_or_a_size_priced_as_the_12_oz_fails_the_price_check(ident):
    shelf = seed_config.shelf_price
    right = shelf("Kroger", SIZE, 0)
    assert sr.price_problems([(SIZE, "Kroger", 0, None, 700, 700 * right)], shelf) == []
    assert sr.price_problems([(SIZE, "Kroger", 0, None, 700, 700 * (right - 0.50))], shelf) != []
    other = next(k for k, b, t in seed_config.SHELF_BY_YEAR if (b, t) == ("Kroger", 0)
                 and shelf(b, k, t) != shelf(b, SAUCE_12, t))
    assert sr.price_problems([(other, "Kroger", 0, None, 700, 700 * shelf("Kroger", SAUCE_12, 0))], shelf) != []


DEAL = date(2023, 3, 4)
CUT = {(SIZE, "Kroger", DEAL): 3.21}       # contract: not a registry value -- a made-up promoted price


def _week(units, price, week=DEAL):
    return SIZE, "Kroger", 0, week, units, units * price


def test_a_promoted_price_passes_on_its_events_week_and_nowhere_else():
    shelf = seed_config.shelf_price
    everyday = shelf("Kroger", SIZE, 0)
    sold = [_week(700, everyday), _week(300, 3.21), _week(500, everyday, DEAL + timedelta(7))]
    assert sr.price_problems(sold, shelf, CUT) == [] and sr.bridge_problems(sold, shelf, CUT) == []
    assert sr.price_problems([_week(300, 3.21, DEAL + timedelta(7))], shelf, CUT) != []
    assert sr.price_problems([_week(300, 3.20)], shelf, CUT) != [] and sr.price_problems(sold, shelf) != []


def test_the_bridge_misses_a_dollar_no_price_cut_explains():
    shelf = seed_config.shelf_price
    assert sr.bridge_problems([_week(300, 3.21), _week(300, 3.20)], shelf, CUT) != []
    assert sr.bridge_problems([_week(300, 3.21, DEAL + timedelta(7))], shelf, CUT) != []


def test_an_event_sells_at_the_shelf_less_its_depth_and_never_under_wholesale():
    weeks, prices = [DEAL, DEAL + timedelta(7)], (lambda b, sku, t: 10.0, lambda a, sku, w: 7.0)
    event = lambda depth: [(SIZE, "RET-KROGER", DEAL - timedelta(6), DEAL, depth)]  # noqa: E731
    at = lambda depth: sr.promoted_prices(event(depth), *prices, weeks, seed_config.RETAILER_BANNER, [0, 0])  # noqa: E731
    assert at(0.2) == {(SIZE, "Kroger", DEAL): 8.0} and at(0.4) == {(SIZE, "Kroger", DEAL): 7.0}


def _a716():
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    return next(r["value"] for r in rows if r["anchor_id"] == "A7.16")


def test_a7_16s_check_passes_its_own_shares_and_fails_none_on_promotion_or_a_few_points_more():
    at = [int(sr.a716_printed(_a716()).get(t, 30)) / 100 for t in sr.YEARS]  # contract: not a registry value -- y2, which is not judged
    assert sr.share_problems(at, _a716()) == []
    for moved in ([0.0] * 3, [v + 0.04 for v in at], [at[0], at[1], at[2] + 0.01]):
        assert sr.share_problems(moved, _a716()) != []


def test_a_unit_under_the_everyday_shelf_counts_as_promoted_with_the_independents_at_their_reporting():
    price = lambda b, sku, t: 10.0  # noqa: E731
    rows = [("a", b, t, None, u, d) for t in sr.YEARS
            for b, u, d in (("Kroger", 30, 240.0), ("Kroger", 40, 400.0), ("independents", 50, 500.0), ("Costco", 99, 1.0))]
    assert sr.on_promotion(rows, price, 0.6) == pytest.approx([0.3] * 3)   # contract: not a registry value -- a made-up reporting share


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_authorized_week_is_scanned_never_stocked_or_dark_and_every_dollar_is_a_unit_at_its_sizes_shelf(db):
    with db.cursor() as cur:
        bad = sr.world_problems(sr.read(cur, realism_bundle.load()))
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_share_of_measured_units_sold_on_promotion_is_a7_16s(db):
    with db.cursor() as cur:
        w = sr.read(cur, realism_bundle.load())
    bad = sr.share_problems(sr.on_promotion(w["sold"], w["shelf"], w["report"]), _a716())
    assert bad == [], "A7.16's share on promotion, owed by U11: " + "; ".join(bad)
