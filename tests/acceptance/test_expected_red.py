"""The expected-red list (owner, 2026-12-02): `tests/expected_red.py`'s rules, each proven on a planted run.

The list only shrinks: a test joins it only by the owner's word, and leaves in the change that turns it green.
"""
from __future__ import annotations

import importlib
import json
import re
import subprocess
import sys

import pytest

import expected_red as er

LISTED = json.loads(er.LIST.read_text(encoding="utf-8"))
UNITS = json.loads(er.STATUS.read_text(encoding="utf-8"))
PLANTED = '''
import pytest
def test_red():
    assert False, "owed by U98"
def test_green():
    assert True
@pytest.fixture
def broken():
    raise RuntimeError("owed by U98")
def test_setup(broken):
    pass
def test_skips():
    pytest.skip("owed by U98")
'''


def run(tmp_path, test, listed, done=False):
    (tmp_path / "test_p.py").write_text(PLANTED)
    (tmp_path / "list.json").write_text(json.dumps(listed))
    (tmp_path / "units.json").write_text(json.dumps({"U98": {"done": done}}))
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-c", str(er.ROOT / "pytest.ini"), "--rootdir",
                        str(tmp_path), "--confcutdir", str(tmp_path), "--expected-red", str(tmp_path / "list.json"),
                        "--unit-status", str(tmp_path / "units.json"), f"test_p.py::{test}"],
                       capture_output=True, text=True, cwd=tmp_path, timeout=120)
    return r.returncode, r.stdout


def entry(test, shows="owed by U98"):
    return {f"test_p.py::{test}": {"unit": "U98", "shows": shows}}


def test_a_listed_red_before_its_unit_is_done_passes_the_run(tmp_path):
    code, out = run(tmp_path, "test_red", entry("test_red"))
    assert code == 0 and "1 xfailed" in out, out


def test_a_red_test_that_is_not_listed_fails_the_run(tmp_path):
    assert run(tmp_path, "test_red", {})[0] == 1


def test_a_listed_red_after_its_unit_is_done_fails_the_run(tmp_path):
    code, out = run(tmp_path, "test_red", entry("test_red"), done=True)
    assert code == 1 and "U98 is DONE" in out, out


@pytest.mark.parametrize("test,listed,says", [
    ("test_red", entry("test_red", "some other reason"), "fails another way"),
    ("test_green", entry("test_green"), "take it off the list"),
    ("test_setup", entry("test_setup"), "RuntimeError"),
    ("test_skips", entry("test_skips"), "skipped"),
])
def test_a_listed_test_that_does_anything_else_fails_the_run(tmp_path, test, listed, says):
    code, out = run(tmp_path, test, listed)
    assert code == 1 and says in out, out


def test_a_listed_name_no_test_has_fails_a_run_over_all_the_tests(tmp_path):
    (tmp_path / "list.json").write_text(json.dumps(entry("test_gone")))
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "--expected-red",
                        str(tmp_path / "list.json"), "tests"], capture_output=True, text=True, cwd=er.ROOT, timeout=300)
    assert r.returncode == 4 and "test_gone" in r.stdout + r.stderr


# ---------------------------------------------------------------- the list itself
#: The list as first pinned (owner, 2026-12-02). Only ever remove a line.
#: One unit moved by the owner's word since: the bottom quartile, U9 to U10 (2026-12-05).
#: Two tests added by the owner's word since: wholesale gross by account, U13, and the co-pack invoices against
#: the co-packed lots' cost, U13 (both 2026-12-10). One more by the owner's word: A11.32's mart-vs-P&L gap, U13,
#: which writes the Amazon rows (2026-12-15).
CEILING = {
    "tests/acceptance/test_canonical_provenance.py::test_every_canonical_figure_has_provenance_in_the_vendored_registry_and_a_citability_state": "U12",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Canonical lock and drift gate]": "U12",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Causal fulfillment]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Evidence-tiered disputes]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[New products]": "U10",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Operational chargebacks]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Out of stocks -- manufacturer]": "U10",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Out of stocks -- shelf / voids]": "U9",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Peaks and valleys]": "U10",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Product-data defects]": "U9",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Promo response]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Remittance residual]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Returns -- DTC]": "U10",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Seasonality]": "U10",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Trade promotions]": "U11",
    "tests/acceptance/test_company_character.py::test_the_channel_grows_on_the_ladder_in_every_window_year[amazon]": "U13",
    "tests/acceptance/test_company_character.py::test_the_channel_grows_on_the_ladder_in_every_window_year[distributor]": "U13",
    "tests/acceptance/test_company_character.py::test_the_channel_grows_on_the_ladder_in_every_window_year[own_site]": "U10",
    "tests/acceptance/test_company_character.py::test_the_channel_grows_on_the_ladder_in_every_window_year[retailer]": "U13",
    "tests/acceptance/test_company_character.py::test_the_channel_grows_on_the_ladder_in_every_window_year[small_account]": "U13",
    "tests/acceptance/test_company_character.py::test_what_the_character_suite_reads_is_named_until_it_lands": "U11",
    "tests/acceptance/test_costing_reconciliation.py::test_goods_made_equal_goods_sold_plus_the_change_in_stock": "U9",
    "tests/acceptance/test_generator_parity.py::test_amazons_advertising_rows_equal_the_acos_point": "U13",
    "tests/acceptance/test_generator_parity.py::test_amazons_fee_a_jar_is_its_share_of_the_price": "U13",
    "tests/acceptance/test_generator_parity.py::test_amazons_fee_rows_equal_group_9s_components": "U13",
    "tests/acceptance/test_generator_parity.py::test_amazons_fulfilment_a_jar_equals_the_fee_a_jar": "U13",
    "tests/acceptance/test_generator_parity.py::test_amazons_fulfilment_less_the_peak_equals_the_non_peak_line": "U13",
    "tests/acceptance/test_generator_parity.py::test_amazons_referral_rows_equal_a11_22": "U13",
    "tests/acceptance/test_generator_parity.py::test_co_pack_invoices_equal_the_co_packed_lots_cost": "U13",
    "tests/acceptance/test_generator_parity.py::test_each_amazon_pack_is_charged_its_card_fee": "U13",
    "tests/acceptance/test_generator_parity.py::test_own_site_one_time_orders_cost_the_3pl_a8_13_prints": "U10",
    "tests/acceptance/test_generator_parity.py::test_own_site_orders_by_type_equal_group_8s_counts": "U10",
    "tests/acceptance/test_generator_parity.py::test_small_account_gross_equals_the_ladder": "U13",
    "tests/acceptance/test_generator_parity.py::test_trade_is_a4_14s_share_of_all_gross_on_the_built_world": "U10",  # owner, 2026-12-17
    "tests/acceptance/test_generator_parity.py::test_wholesale_gross_by_account_equals_the_ladder": "U13",
    "tests/acceptance/test_name_scan.py::test_every_person_shaped_value_is_generator_made[raw.shopify_subscriptions.email]": "U10",
    "tests/acceptance/test_name_scan.py::test_what_the_name_scan_reads_is_named_until_it_lands": "U12",
    "tests/acceptance/test_pre_registered_gates.py::test_exits_meet_r4s_pass_mark": "U10",
    "tests/acceptance/test_generator_parity.py::test_a11_32s_gap_is_landed_less_the_marts_standard_on_amazons_units": "U13",  # owner, 2026-12-15
    "tests/acceptance/test_pre_registered_gates.py::test_test_a_passes_on_the_replayed_trial": "U9",
    "tests/acceptance/test_pre_registered_gates.py::test_the_bottom_quartile_sits_under_its_target": "U10",  # owner, 2026-12-05: the plan closes it in U10
    "tests/acceptance/test_pre_registered_gates.py::test_what_the_gates_read_is_named_until_it_lands": "U10",
    "tests/acceptance/test_price_invariants.py::test_invariants_8_and_10_hold_or_are_ledgered": "U11",
    "tests/acceptance/test_price_invariants.py::test_what_the_other_invariants_read_is_named_until_it_lands": "U11",
    "tests/acceptance/test_r6_reconciliation.py::test_every_line_of_every_channel_reconciles": "U10",
    "tests/acceptance/test_r7_ledger.py::test_the_ledger_has_injected_rows_and_every_one_carries_r10s_columns": "U11",
    "tests/acceptance/test_r7_ledger.py::test_what_one_world_cannot_answer_yet_is_named": "U11",
    "tests/acceptance/test_survivability.py::test_the_pre_corruption_world_survives": "U11",
    "tests/acceptance/test_truth_leak.py::test_no_public_seed_run_file_carries_a_truth_side_value": "U11",
}


def test_the_list_never_gains_a_test_or_changes_a_unit():
    now = {t: e["unit"] for t, e in LISTED.items()}
    assert {t: u for t, u in now.items() if CEILING.get(t) != u} == {}


def test_every_entry_names_a_unit_of_the_plan_what_it_shows_and_why():
    assert [t for t, e in LISTED.items() if set(e) != {"unit", "shows", "why"} or not all(e.values())] == []
    assert sorted({e["unit"] for e in LISTED.values()} - set(UNITS)) == []


#: Each suite's list of what later units still owe it; every line opens with the unit, or the whole list is one unit's.
OWED = (("company_character", "OWED", None), ("name_scan", "OWED", None), ("pre_registered_gates", "OWED", None),
        ("price_invariants", "OWED", None), ("r6_reconciliation", "OWED_BY_U10", "U10"),
        ("r7_ledger_check", "OWED_BY_U11", "U11"))


def owed_by_done(lines, units, owner=None) -> list[str]:
    """The lines a DONE unit still owes."""
    return [ln for ln in lines if any(units[u]["done"] for u in ([owner] if owner else re.findall(r"U\d+", ln.split(":")[0])))]


@pytest.mark.parametrize("module,name,owner", OWED)
def test_no_done_unit_still_owes_a_suite_anything(module, name, owner):
    lines = getattr(importlib.import_module(module), name)
    assert owner or [ln for ln in lines if not re.match(r"U\d+", ln)] == []
    assert owed_by_done(lines, UNITS, owner) == []


def test_a_line_owed_by_a_done_unit_is_found():
    units = {"U98": {"done": True}, "U99": {"done": False}}
    assert owed_by_done(["U98: a", "U99: b", "U99/U98: c"], units) == ["U98: a", "U99/U98: c"]
    assert owed_by_done(["a"], units, "U98") == ["a"] and owed_by_done(["a"], units, "U99") == []


def test_every_entry_is_an_acceptance_test():
    assert [t for t in LISTED if not t.startswith("tests/acceptance/")] == []
