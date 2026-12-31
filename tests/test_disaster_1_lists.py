"""What an acceptance test may do in a world with disaster 1 (tests/expected_red.py; ruling 20261225-1230, section 2 and condition 4), each rule on a planted run.
No database."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

import ci_seeds
import expected_red as er
import harness
import public_failures
import seed_runs

RED, LINKED, LISTED = (json.loads(p.read_text(encoding="utf-8")) for p in (er.WITH_DISASTER_1, er.LINKED, er.LIST))
ON, LEDGER = "seed_case_pack.CASE_PACK_ON", "seed_error_injection.LEDGER_ON"
PLANTED = '''
import pytest
def test_red():
    assert False, "8675309"
def test_green():
    pass
def test_breaks():
    raise RuntimeError("8675309")
@pytest.fixture
def broken():
    assert False
def test_setup(broken):
    pass
def test_link():
    pass
def test_link_red():
    assert False
'''
SWITCHES = '''
import os
import expected_red
expected_red.is_on = lambda name, root=None: name in os.environ["PLANTED_ON"].split()
'''


def run(tmp_path, tests, on=(ON,), red=None, linked=None, **env):
    """(pytest's exit code, {test: outcome}, what it printed) of the planted tests with these switches on."""
    out = tmp_path / "o.json"
    for name, text in (("test_p.py", PLANTED), ("planted_switches.py", SWITCHES), ("list.json", "{}"), ("units.json", '{"U98": {"done": false}}'),
                       ("red.json", json.dumps(red or {})), ("linked.json", json.dumps(linked or {}))):
        (tmp_path / name).write_text(text, encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rxX", "-p", "planted_switches", "-p", "acceptance_outcomes", "-c", str(er.ROOT / "pytest.ini"),
                        "--rootdir", str(tmp_path), "--confcutdir", str(tmp_path), "--expected-red", str(tmp_path / "list.json"), "--unit-status",
                        str(tmp_path / "units.json"), "--with-disaster-1", str(tmp_path / "red.json"), "--judged-without-disaster-1",
                        str(tmp_path / "linked.json"), *(f"test_p.py::{t}" for t in tests)], capture_output=True, text=True, cwd=tmp_path, timeout=120,
                       env={**os.environ, "PLANTED_ON": " ".join(on), "CINDERHAVEN_OUTCOMES": str(out),
                            "PYTHONPATH": os.pathsep.join((str(tmp_path), str(er.ROOT / "tests"))), **env})
    return r.returncode, {t.split("::")[1]: o for t, o in json.loads(out.read_text()).items()}, r.stdout


def at(*tests):
    return {f"test_p.py::{t}": "test_p.py::test_link" for t in tests}


def listed(test, shows="8675309"):
    return {f"test_p.py::{test}": {"unit": "U98", "shows": shows, "why": "w", "step": "the last ledger step", "switch": LEDGER}}


# ---------------------------------------------------------------- a test that a linked check stands in for
def test_with_the_switch_on_it_is_neither_a_pass_nor_a_skip_red_or_green(tmp_path):
    code, got, said = run(tmp_path, ["test_red", "test_green", "test_link"], linked=at("test_red", "test_green"))
    assert code == 0 and got == {"test_red": er.WITHOUT, "test_green": er.WITHOUT, "test_link": "passed"}
    assert "here read by test_p.py::test_link" in said


@pytest.mark.parametrize("test", ["test_breaks", "test_setup"])
def test_one_that_breaks_another_way_still_fails(tmp_path, test):
    code, got, _ = run(tmp_path, [test], linked=at(test))
    assert code == 1 and got == {test: "failed"}


def test_a_red_linked_check_fails_the_run(tmp_path):
    code, got, _ = run(tmp_path, ["test_red", "test_link_red"], linked={"test_p.py::test_red": "test_p.py::test_link_red"})
    assert code == 1 and got == {"test_red": er.WITHOUT, "test_link_red": "failed"}


@pytest.mark.parametrize("on, env", [((), {}), ((ON,), {er.NOT_HERE: "1"})], ids=["the switch off", "a world the disaster came back from"])
def test_in_a_world_without_the_disaster_it_is_judged_like_any_other(tmp_path, on, env):
    code, got, _ = run(tmp_path, ["test_red", "test_green"], on=on, linked=at("test_red", "test_green"), red=listed("test_link"), **env)
    assert code == 1 and got == {"test_red": "failed", "test_green": "passed"}


# ---------------------------------------------------------------- the two tests red until a step
@pytest.mark.parametrize("test, shows, on, code, outcome, says", [
    ("test_red", "8675309", (ON,), 0, "xfailed", "red until the last ledger step"),
    ("test_red", "8675309", (), 1, "failed", "8675309"),
    ("test_red", "8675309", (ON, LEDGER), 1, "failed", "the last ledger step is on: it must pass now"),
    ("test_red", "another reason", (ON,), 1, "failed", "fails another way"),
    ("test_green", "8675309", (ON,), 1, "failed", "take it off the list")])
def test_a_red_test_is_excused_until_its_step_and_no_longer(tmp_path, test, shows, on, code, outcome, says):
    got = run(tmp_path, [test], on=on, red=listed(test, shows))
    assert got[:2] == (code, {test: outcome}) and says in got[2]


def test_a_test_on_two_lists_stops_the_run(tmp_path):
    (tmp_path / "o.json").write_text("{}")
    code, _, _ = run(tmp_path, ["test_red"], red=listed("test_red"), linked=at("test_red"))
    assert code not in (0, 1)


# ---------------------------------------------------------------- the lists themselves
def test_the_red_list_names_its_one_test_and_nothing_else():
    """Only ever remove a line: it is gone at U11's close."""
    r7 = "tests/acceptance/test_r7_ledger.py::"
    assert {t: (e["step"], e["switch"]) for t, e in RED.items()} == {
        r7 + "test_subscription_orders_and_dollars_are_a8_02s_once_the_boxes_disaster_1_stopped_are_put_back": ("the last ledger step", LEDGER)}
    assert all(set(e) == {"unit", "shows", "why", "step", "switch"} and e["unit"] == "U11" and e["why"] for e in RED.values())
    assert not er.is_on(LEDGER)


def test_every_test_judged_without_the_disaster_has_a_linked_check_of_its_own():
    import disaster_1_linked as linked
    own, cal = ("test_the_own_site_as_it_was_planned_keeps_its_rows", linked.SITE), ("test_the_calendar_less_the_disasters_event_keeps_its_rows", linked.CALENDAR)
    whole = ("test_wholesale_keeps_its_rows_with_the_cuts_units_put_back", linked.WHOLESALE)
    season = ("test_the_season_keeps_its_rows_with_the_surge_at_the_shelf", linked.SEASON)
    names = [f"{t}[{c}]" for t, checks in (own, cal, whole, season) for c in checks]
    names += ["test_scan_revenue_keeps_its_checks_with_the_surges_units_at_the_scripts_price", "test_the_retailers_mix_keeps_its_dollars_with_the_rows_taken_put_back",
              "test_the_promotions_reader_finds_no_price_cut_with_the_surge_at_the_shelf"]
    assert sorted(LINKED.values()) == sorted(f"tests/acceptance/test_disaster_1_linked.py::{n}" for n in names)
    assert not LINKED.keys() & (LISTED.keys() | RED.keys())


def test_no_linked_checks_message_is_public():
    assert not [t for t in LINKED.values() if public_failures.is_public(t, er.ROOT)]


@pytest.mark.parametrize("where", ["red.json", "linked.json"])
def test_a_listed_name_no_test_has_stops_a_whole_run(tmp_path, where):
    (tmp_path / "planted_switches.py").write_text(SWITCHES)
    (tmp_path / "red.json").write_text(json.dumps(listed("test_gone") if where == "red.json" else {}))
    (tmp_path / "linked.json").write_text(json.dumps(at("test_gone") if where == "linked.json" else {}))
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "-p", "planted_switches", "--with-disaster-1", str(tmp_path / "red.json"),
                        "--judged-without-disaster-1", str(tmp_path / "linked.json"), "tests"], capture_output=True, text=True, cwd=er.ROOT, timeout=300,
                       env={**os.environ, "PLANTED_ON": ON, "PYTHONPATH": str(tmp_path)})
    assert r.returncode == 4 and "test_gone" in r.stdout + r.stderr


def test_the_lists_as_they_stand_name_tests_there_are(tmp_path):
    (tmp_path / "planted_switches.py").write_text(SWITCHES)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "-p", "planted_switches", "tests"], capture_output=True, text=True,
                       cwd=er.ROOT, timeout=300, env={**os.environ, "PLANTED_ON": ON, "PYTHONPATH": str(tmp_path)})
    assert r.returncode == 0, r.stdout[-600:]


# ---------------------------------------------------------------- the seed runs
def test_the_word_is_one_the_seed_runs_and_their_public_file_know():
    assert seed_runs.JUDGED_WITHOUT == er.WITHOUT and er.WITHOUT in seed_runs.EXPECTED and er.WITHOUT in ci_seeds.WORDS
    rec = seed_runs.RunRecord(commit="c", seeds=[0], acceptance={0: {"a": er.WITHOUT, "b": "passed"}})
    v = seed_runs.acceptance_verdict(rec)
    assert v["passed"] and v["judged_without_disaster_1"] == ["a"] and v["expected_red"] == []


@pytest.mark.parametrize("legs, told", [
    (None, {}), ({"why": None, "disaster 1": True}, {}), ({"why": None, "disaster 1": False}, {er.NOT_HERE: "1"}),
    ({"why": "jars", "disaster 1": False}, {er.NOT_HERE: "1", harness.DISASTER_1_OFF: "jars"})])
def test_a_seeds_run_is_told_when_its_world_has_no_disaster(monkeypatch, legs, told):
    monkeypatch.setattr(harness, "LEGS", {7: {"legs": legs}} if legs else {})
    assert seed_runs._no_disaster_1(7) == told


def test_the_switch_is_read_off_the_code(tmp_path):
    (tmp_path / "generation").mkdir()
    f = tmp_path / "generation" / "seed_x.py"
    for text, want in (("A_ON = False\n", False), ("A_ON = True      # a note\n", True)):
        f.write_text(text)
        assert er.is_on("seed_x.A_ON", tmp_path) is want
    f.write_text("B_ON = True\n")
    with pytest.raises(RuntimeError, match="not one plain"):
        er.is_on("seed_x.A_ON", tmp_path)
