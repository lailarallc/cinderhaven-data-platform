"""The pre-registered gates suite (plan U7): `tests/pre_registered_gates.py`'s wrapper. PYTEST_DONT_REWRITE

The planted cases run in the fast tier on synthetic inputs. The world run is red by design until U9 and U10 land what
OWED names. The price-point-architecture commit is `PPA_COMMIT` in the module.
"""
from __future__ import annotations

from datetime import date

import pytest

import external_ref
import pre_registered_gates as g


@pytest.fixture(scope="module")
def bundle():
    import realism_bundle
    return realism_bundle.load()


# ---------------------------------------------------------------- thresholds are read, and a moved row fails
def test_every_threshold_reads_from_the_bundle(bundle):
    assert g.launch_floor() > 0
    assert g.spread_gate() > 1
    assert 0 < g.quartile_target() < 1
    assert g.exit_floor(bundle) > 0


def test_a_row_that_stops_naming_its_gate_fails():
    with pytest.raises(ValueError, match="no longer says"):
        g.floor_in("A2.10", r"Gate at >=(\d+)y")


# ---------------------------------------------------------------- planted
def test_launches_count_only_the_window():
    seen = {"old": date(2022, 6, 1), "first": date(2023, 1, 1), "last": date(2025, 12, 31), "late": date(2026, 1, 1)}
    assert g.launches(seen) == ["first", "last"]


def test_an_exit_needs_every_authorization_closed_in_the_window():
    assert g.exits({"open": None, "gone": date(2024, 5, 1), "before": date(2022, 5, 1)}) == ["gone"]


def test_a_window_start_sku_with_no_earlier_scan_fails_the_history_clause():
    assert g.no_history(["a", "b", "c"], {"a": date(2022, 11, 5), "b": date(2023, 1, 7)}) == ["b", "c"]


def test_the_spread_is_top_over_bottom_and_a_dead_sku_is_an_error():
    assert g.spread({"a": 9.0, "b": 3.0}) == 3.0
    with pytest.raises(ValueError):
        g.spread({"a": 9.0, "b": 0.0})


def test_the_bottom_quartile_is_by_velocity_not_by_revenue():
    vel = {"a": 1.0, "b": 2.0, "c": 3.0, "d": 4.0}
    assert g.bottom_quartile_share(vel, {"a": 50.0, "b": 10.0, "c": 20.0, "d": 20.0}) == 50.0 / 100.0


MIX = {"visa": 0.5, "mastercard": 0.3}
RULES = dict(mix=MIX, vdmp={"ratio": 0.009, "count": 100}, vdmp_last="2025-05-31", ecm={"ratio": 0.015, "count": 100},
             vamp_count=1500)


def test_a_ratio_over_the_line_with_the_count_under_its_floor_does_not_fire():
    assert g.networks({(2024, 1): 1000, (2023, 12): 1000}, {(2024, 1): 100}, **RULES) == []


def test_a_month_over_both_fires():
    assert g.networks({(2024, 1): 10000}, {(2024, 1): 300}, **RULES) == [("VDMP", (2024, 1))]


def test_a_blended_count_over_the_floor_does_not_fire():
    """150 disputes clear a floor of 100 blended, and neither network's own share does."""
    assert g.networks({(2024, 1): 1000, (2023, 12): 1000}, {(2024, 1): 150}, **RULES) == []


def test_vamp_is_never_tested_on_a_ratio():
    assert g.networks({(2025, 6): 1000}, {(2025, 6): 500}, **RULES) == []
    assert g.networks({(2025, 6): 1000}, {(2025, 6): 3200}, **RULES) == [("VAMP", (2025, 6))]


def test_ecm_divides_by_the_prior_months_orders():
    d = {(2024, 2): 400}
    assert ("ECM", (2024, 2)) in g.networks({(2024, 1): 10000, (2024, 2): 10 ** 9}, d, **RULES)
    assert g.networks({(2024, 1): 10 ** 9, (2024, 2): 10 ** 9}, d, **RULES) == []


@pytest.mark.parametrize("out,want", [("[PASS] Test A (x) -- y", True), ("[FAIL] Test A (x) -- y", False)])
def test_the_readiness_gates_verdict_is_read(out, want):
    assert g.verdict("PPA\n\n" + out + "\n") is want


@pytest.mark.parametrize("out", ["", "[NOT RUN] Test A (x)", "[PASS] Test B (x)"])
def test_no_verdict_is_an_error_not_a_fail(out):
    with pytest.raises(ValueError):
        g.verdict(out)


def test_a_moved_checkout_fails_the_pin(tmp_path):
    """03:168: the gate runs unchanged. An absent checkout or another commit fails loudly, never skips."""
    ref = external_ref.ExternalRef(tmp_path, g.PPA_COMMIT, "analysis/readiness_gate.py", g.PPA_SHA256)
    with pytest.raises(external_ref.ExternalRefError):
        g.run_test_a({"HARNESS_PG_HOST": "127.0.0.1"}, ref)


# ---------------------------------------------------------------- the world
@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_test_a_passes_on_the_replayed_trial(db):
    import harness
    passed, out = g.run_test_a(harness.harness_values())
    assert passed, "Test A, judged by the pinned gate:\n" + out


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_launches_meet_the_registered_floor(db):
    got = g.launches(g.read_first_authorized(db))
    assert len(got) >= g.launch_floor(), f"launches: {got}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_exits_meet_r4s_pass_mark(db, bundle):
    got = g.exits(g.read_last_open(db))
    assert len(got) >= g.exit_floor(bundle), f"exits: {got}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_y1_sku_has_pre_window_history(db):
    first = g.read_first_authorized(db)
    bad = g.no_history([s for s, d in first.items() if d < g.WINDOW[0]], g.read_first_scan(db))
    assert bad == [], f"no scan before the window: {bad}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_velocity_spread_meets_its_gate(db):
    got = g.spread(g.read_velocity(db))
    assert got >= g.spread_gate(), f"top over bottom: {got:.2f}x"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_bottom_quartile_sits_under_its_target(db):
    got = g.bottom_quartile_share(g.read_velocity(db), g.read_revenue(db))
    assert got < g.quartile_target(), f"bottom quartile's share: {got:.1%}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_no_card_network_program_identifies_the_brand(db, bundle):
    c = lambda n: bundle.constant("group8_dtc", n)  # noqa: E731
    orders = g.read_months(db, "raw.shopify_orders", "created_at")
    disputes = g.read_months(db, "raw.shopify_chargebacks", "chargeback_date")
    assert orders and disputes, "no own-site orders or no disputes: the check would pass on nothing"
    fired = g.networks(orders, disputes, c("MIX"), c("VDMP"), c("VDMP_LAST"), c("ECM"), c("VAMP_COUNT"))
    assert fired == [], f"fired: {fired}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_what_the_gates_read_is_named_until_it_lands(db):
    """Red by design (platform DECISIONS 2026-12-01): each entry is an input U9 or U10 lands."""
    assert g.OWED == (), "awaiting: " + "; ".join(g.OWED)
