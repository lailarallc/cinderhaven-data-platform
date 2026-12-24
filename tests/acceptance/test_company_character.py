"""The company-character suite (plan U7; R9, which has no row in spec:03). PYTEST_DONT_REWRITE

`tests/company_character.py`'s wrapper. The planted cases run on in-memory series in the fast tier; their dollars
are synthetic and prove the check's logic. The world run reads the ladder from the vendored bundle.
"""
from __future__ import annotations

from collections import Counter

import pytest

import company_character as cc


@pytest.fixture(scope="module")
def bundle():
    import realism_bundle
    return realism_bundle.load()


def _grown(rates, start=100.0):
    """A synthetic channel that grows exactly on `rates` from its first window year."""
    out, v = {}, start
    for y, r in zip(cc.WINDOW, [0.0] + list(rates[1:])):
        v *= 1 + r
        out[y] = v
    return out


# ---------------------------------------------------------------- the ladder, read from the bundle
def test_the_rates_are_read_off_group_9s_ladder(bundle):
    rates = cc.ladder_rates(bundle)
    gross = bundle.constant("group9_ledger", "GROSS")
    assert [round(r, 9) for r in rates] == [round(g / p - 1, 9) for g, p in
                                            zip(gross, [bundle.constant("group9_ledger", "GROSS_PRE")] + gross[:-1])]
    assert all(r > 0 for r in rates), "A1.02's curve grows in every window year"


# ---------------------------------------------------------------- the error path: a flat window fails loudly
def test_a_channel_on_the_ladder_passes(bundle):
    assert cc.flat_years("retailer", _grown(cc.ladder_rates(bundle)), cc.ladder_rates(bundle)) == []


def test_a_flat_channel_fails_in_every_year_after_the_first(bundle):
    rates = cc.ladder_rates(bundle)
    bad = cc.flat_years("retailer", {y: 100.0 for y in cc.WINDOW}, rates)
    assert [b.split(":")[0] for b in bad] == ["retailer", "retailer"]
    assert all("closer to flat" in b for b in bad)


def test_a_near_flat_year_fails_and_a_year_nearer_the_ladder_passes(bundle):
    rates = cc.ladder_rates(bundle)
    near_flat = _grown([0.0, rates[1] * 0.4, rates[2]])
    nearer = _grown([0.0, rates[1] * 0.6, rates[2]])
    assert [b.split(" ")[1] for b in cc.flat_years("distributor", near_flat, rates)] == [str(cc.WINDOW[1])]
    assert cc.flat_years("distributor", nearer, rates) == []


def test_a_shrinking_channel_fails(bundle):
    rates = cc.ladder_rates(bundle)
    assert cc.flat_years("own_site", _grown([0.0, -0.05, -0.05]), rates) != []


def test_an_empty_channel_fails_in_every_window_year_and_is_never_skipped(bundle):
    bad = cc.flat_years("amazon", {}, cc.ladder_rates(bundle))
    assert bad == [f"amazon: no revenue in {y}" for y in cc.WINDOW]


# ---------------------------------------------------------------- each channel against its own registered growth
def _registered(bundle, channel):
    return dict(zip(cc.WINDOW, cc.channel_dollars(bundle, channel)))


def test_the_five_channels_registered_dollars_sum_to_the_ladder(bundle):
    by_year = zip(*(cc.channel_dollars(bundle, c) for c in cc.CHANNELS))
    assert [round(sum(y), 2) for y in by_year] == [round(g * 1e6, 2) for g in bundle.constant("group9_ledger", "GROSS")]


@pytest.mark.parametrize("channel", sorted(cc.CHANNELS))
def test_a_channel_on_its_own_registered_dollars_passes_and_a_flat_one_fails_every_year(bundle, channel):
    rates, own = cc.channel_rates(bundle, channel), _registered(bundle, channel)
    assert cc.flat_years(channel, own, rates) == []
    flat = cc.flat_years(channel, {y: own[cc.WINDOW[0]] for y in cc.WINDOW}, rates)
    assert [y for y in cc.WINDOW if any(str(y) in f for f in flat)] == list(cc.WINDOW[1:])


@pytest.mark.parametrize("growth", [0.0, -0.03, 0.25])
def test_small_accounts_flat_barely_shrinking_or_growing_in_the_year_they_shrink_fail(bundle, growth):
    own = _registered(bundle, "small_account")
    moved = {**own, cc.WINDOW[1]: own[cc.WINDOW[0]] * (1 + growth)}
    bad = cc.flat_years("small_account", moved, cc.channel_rates(bundle, "small_account"))
    assert any(str(cc.WINDOW[1]) in b for b in bad)


def test_own_site_flat_in_its_slow_year_fails(bundle):
    own = _registered(bundle, "own_site")
    bad = cc.flat_years("own_site", {**own, cc.WINDOW[2]: own[cc.WINDOW[1]]}, cc.channel_rates(bundle, "own_site"))
    assert [str(cc.WINDOW[2]) in b for b in bad] == [True]


def test_a_registered_rate_of_zero_fails():
    assert cc.flat_years("retailer", {y: 100.0 for y in cc.WINDOW}, [0.3, 0.0, 0.0]) != []


# ---------------------------------------------------------------- the counterfactual: the first year's rate held
def test_the_counterfactual_matches_in_the_first_year_then_diverges_to_a1_01s_band_top(bundle):
    actual, held = cc.counterfactual_paths(bundle)
    assert held[0] == actual[0] and all(h > a for h, a in zip(held[1:], actual[1:]))
    top = bundle.printed("group10_floors", "A1.01", "A1.01 the second endpoint's band top, sustained y1 growth, $M")
    assert held[-1] == pytest.approx(top[0], abs=1e-9)


def test_the_counterfactuals_deltas_are_the_two_paths_gaps(bundle):
    actual, held = cc.counterfactual_paths(bundle)
    d = cc.counterfactual_deltas(bundle)
    assert d["window_end"] == pytest.approx(held[-1] - actual[-1], abs=1e-9)
    assert d["cumulative"] == pytest.approx(sum(held) - sum(actual), abs=1e-9) and d["cumulative"] > d["window_end"] > 0


# ---------------------------------------------------------------- the character block holds no output as a constant
def test_a_forbidden_figure_assigned_as_a_constant_is_found():
    src = "ANNUAL_GROWTH_RATE = (1, 2, 3)\nDISPUTE_FILING_RATE = 0.1\nWRITE_OFF_SHARE_OF_GROSS: float = 0.2\n"
    assert cc.forbidden_constants(src) == ["DISPUTE_FILING_RATE", "WRITE_OFF_SHARE_OF_GROSS"]


def test_a_forbidden_name_in_a_comment_or_a_string_is_not_a_constant():
    assert cc.forbidden_constants("# NEW_SKUS_PER_YEAR retired\nNOTE = 'NEW_SKUS_PER_YEAR'\n") == []


def test_the_character_block_holds_none_of_the_derived_figures():
    assert cc.forbidden_constants(cc.SEED_CONFIG.read_text(encoding="utf-8")) == []


# ---------------------------------------------------------------- the world (U11's pre-injection split)
@pytest.mark.db
@pytest.mark.world("pre_injection")
@pytest.mark.parametrize("channel", sorted(cc.CHANNELS))
def test_the_channel_grows_on_the_ladder_in_every_window_year(db, bundle, channel):
    """The regression test for the condition the regen exists to fix: red on today's flat world."""
    bad = cc.flat_years(channel, cc.read_channel(db, channel), cc.channel_rates(bundle, channel))
    assert bad == [], "; ".join(bad)


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_no_month_files_more_disputes_than_one_clerk_can_and_every_late_one_is_lost(db, bundle):
    import seed_disputes
    with db.cursor() as cur:
        cur.execute("select extract(year from filed_date)::int, extract(month from filed_date)::int, filed_late, outcome,"
                    " recovered_amount from (select filed_date, filed_late, outcome, recovered_amount from "
                    "raw.retailer_disputes union all select filed_date, filed_late, outcome, recovered_amount from "
                    "raw.distributor_disputes) d")
        rows = cur.fetchall()
    filed = Counter((y, m) for y, m, *_ in rows)
    cap = seed_disputes.month_capacity(bundle)
    assert {k: n for k, n in filed.items() if n > cap.get(k, 0)} == {}
    late = [(o, float(r or 0)) for _, _, is_late, o, r in rows if is_late]
    assert late and set(late) == {("lost", 0.0)}


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_what_the_character_suite_reads_is_named_until_it_lands(db):
    """Red by design (platform DECISIONS 2026-12-01): each entry is an input U10 or U11 lands."""
    assert cc.OWED == (), "awaiting: " + "; ".join(cc.OWED)


# ---------------------------------------------------------------- what A1.01 is read on
@pytest.mark.parametrize("channel", ["retailer", "distributor", "small_account"])
def test_a_wholesale_channel_is_read_on_what_shipped_and_was_invoiced(channel):
    """Owner, 2026-12-21: A1.01 is shipped and invoiced gross, so a wholesale channel's dollars are its shipment lines at
    their order lines' prices, never the orders' total_value."""
    table, day, dollars = cc.CHANNELS[channel]
    assert f"raw.{channel}_shipment_lines" in table and "least(l.units_shipped, ol.units_current) * ol.unit_price" in table
    assert "total_value" not in table and (day, dollars) == ("po_date", "invoiced")
