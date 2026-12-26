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
#: Two more by the owner's word: trade on small accounts and as a share of all gross, U10 (2026-12-18).
#: One more by the owner's word: A5.21's plant stockout share, U10, until the manufacturer's outages (2026-12-21). They are
#: built, and the test is retired for the cross-seed a521_stockout gates, which are red (2026-12-22, for owner review).
#: One more by the owner's word: A4.01's operational deduction rate by window year, U11 (2026-12-21).
#: One more by the owner's word: the over-shipped lines' ledger rows, until the last ledger step (2026-12-26; ruling 20261226-2340).
CEILING = {
    "tests/acceptance/test_trade_claims_in_the_world.py::test_the_wrong_trade_claims_come_to_a4_31s_dollars": "U11",
    "tests/acceptance/test_canonical_provenance.py::test_every_canonical_figure_has_provenance_in_the_vendored_registry_and_a_citability_state": "U12",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Canonical lock and drift gate]": "U12",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Causal fulfillment]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Evidence-tiered disputes]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Operational chargebacks]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Promo response]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Remittance residual]": "U11",
    "tests/acceptance/test_carry_forward_parity.py::test_the_register_row_keeps_parity[Trade promotions]": "U11",
    "tests/acceptance/test_company_character.py::test_what_the_character_suite_reads_is_named_until_it_lands": "U11",
    "tests/acceptance/test_name_scan.py::test_what_the_name_scan_reads_is_named_until_it_lands": "U12",
    "tests/acceptance/test_pre_registered_gates.py::test_what_the_gates_read_is_named_until_it_lands": "U11",
    "tests/acceptance/test_price_invariants.py::test_invariants_8_and_10_hold_or_are_ledgered": "U11",
    "tests/acceptance/test_price_invariants.py::test_what_the_other_invariants_read_is_named_until_it_lands": "U11",
    "tests/acceptance/test_rate_queries.py::test_the_operational_deduction_rate_is_a4_01s_in_every_window_year": "U11",  # owner, 2026-12-21
    "tests/acceptance/test_r7_ledger.py::test_every_line_shipped_over_is_a_row_in_the_ledger": "U11",
    "tests/acceptance/test_r7_ledger.py::test_what_one_world_cannot_answer_yet_is_named": "U11",
    "tests/acceptance/test_scan_revenue.py::test_the_share_of_measured_units_sold_on_promotion_is_a7_16s": "U11",
    "tests/acceptance/test_survivability.py::test_the_pre_corruption_world_survives": "U11",
    "tests/acceptance/test_truth_leak.py::test_no_public_seed_run_file_carries_a_truth_side_value": "U11",
}


def test_the_list_never_gains_a_test_or_changes_a_unit():
    now = {t: e["unit"] for t, e in LISTED.items()}
    assert {t: u for t, u in now.items() if CEILING.get(t) != u} == {}


def test_every_entry_names_a_unit_of_the_plan_what_it_shows_and_why():
    need, step = {"unit", "shows", "why"}, {"step", "switch"}      # an entry that ends when its step's switch goes on names both
    assert [t for t, e in LISTED.items() if set(e) not in (need, need | step) or not all(e.values())] == []
    assert sorted({e["unit"] for e in LISTED.values()} - set(UNITS)) == []


def test_a_switch_that_names_no_switch_stops_the_run_and_is_never_read_as_off():
    listed = {"unit": "U11", "shows": "red", "why": "planted", "step": "a step"}
    for name, stops in (("seed_error_injection.LEDGER_ONN", RuntimeError), ("seed_no_such_module.LEDGER_ON", FileNotFoundError)):
        with pytest.raises(stops):
            er.verdict({**listed, "switch": name}, False, True, "red")
    for e in LISTED.values():
        assert "switch" not in e or er.is_on(e["switch"]) is False, "the step is built: its entry comes off the list"


#: Each suite's list of what later units still owe it; every line opens with the unit, or the whole list is one unit's.
OWED = (("company_character", "OWED", None), ("name_scan", "OWED", None), ("pre_registered_gates", "OWED", None),
        ("late_fines", "OWED", None), ("po_terms", "OWED", None), ("price_invariants", "OWED", None), ("r6_reconciliation", "OWED_BY_U10", "U10"),
        ("r7_ledger_check", "OWED_BY_U11", "U11"), ("shelf_expectation", "OWED", "U10"))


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
