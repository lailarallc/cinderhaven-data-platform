"""tests/public_failures.py: a failed public test's message is kept, and one that can reach truth is not."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

import public_failures
import seed_runs
from public_failures import TRUTH_READING, is_public

ROOT = seed_runs.ROOT
SUITES = "tests/acceptance/"
CANARY = "8675309"

HELPER = "def dark(cur):\n    cur.execute('select 1 from truth.outage_episodes')\ndef plain(): return 1\n"
VIA = "import reads_it\ndef again(): return reads_it.dark\n"
SUITE = f'''"""This docstring says truth, which is no read."""
import pytest
class Told(AssertionError): pass
def helper():
    import reads_it
    return reads_it.plain()
CONST = "truth.defect_ledger"
@pytest.fixture
def ledger(): return CONST
@pytest.fixture
def broken(): assert "{CANARY}" == "setup"
def test_public(): assert ["WF 2023: 1.01"] == [], "off the ladder:\\n  WF 2023: 1.01 {CANARY}"
def test_public_red(): assert "{CANARY}x" == "listed"
def test_passes(): pass
def test_names_truth(): assert "truth.x" == "{CANARY}"
def test_by_helper(): assert helper() == "{CANARY}"
def test_by_fixture(ledger): assert "{CANARY}" == "a"
def test_by_two_imports():
    import via
    assert via == "{CANARY}"
def test_by_a_module_named_in_a_string():
    import importlib
    assert importlib.import_module("reads_it") == "{CANARY}"
def test_says_truth(): assert False, "tr" + "uth {CANARY}"
def test_a_driver_error(): raise ValueError("{CANARY}")
def test_a_subclass(): raise Told("{CANARY}")
def test_setup(broken): pass
'''
WHOLE = f'import reads_it\ndef test_top(): assert "{CANARY}" == "a"\n'
OUTSIDE = f'def test_outside(): assert "{CANARY}" == "a"\n'


@pytest.fixture
def tree(tmp_path):
    suites = tmp_path / "tests" / "acceptance"
    suites.mkdir(parents=True)
    for path, text in {suites.parent / "reads_it.py": HELPER, suites.parent / "via.py": VIA,
                       suites.parent / "test_outside.py": OUTSIDE, suites / "test_s.py": SUITE,
                       suites / "test_whole.py": WHOLE, suites / "test_r7_ledger.py": OUTSIDE,
                       tmp_path / "pytest.ini": "[pytest]\npythonpath = tests\n"}.items():
        path.write_text(text, encoding="utf-8")
    return tmp_path


def _run(tree, **env):
    out, said = tree / "o.json", tree / "f.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "acceptance_outcomes", "tests"], cwd=tree,
                   env={**os.environ, "CINDERHAVEN_OUTCOMES": str(out), "PYTHONPATH": str(ROOT / "tests"), **env},
                   capture_output=True, timeout=120)
    return json.loads(out.read_text(encoding="utf-8")), said


def test_only_a_public_tests_assertion_message_is_written(tree):
    outcomes, said = _run(tree, CINDERHAVEN_FAILURES=str(tree / "f.json"))
    kept = json.loads(said.read_text(encoding="utf-8"))
    assert set(kept) == {SUITES + "test_s.py::test_public", SUITES + "test_s.py::test_public_red"}
    assert kept[SUITES + "test_s.py::test_public"].startswith("AssertionError: off the ladder: WF 2023: 1.01")
    assert [t for t, o in outcomes.items() if o != "failed"] == [SUITES + "test_s.py::test_passes"]
    assert CANARY not in json.dumps(outcomes)


def test_nothing_is_written_unless_asked_for(tree):
    _, said = _run(tree, CINDERHAVEN_FAILURES="")
    assert not said.exists()


def test_a_fixture_every_test_uses_unasked_keeps_the_whole_file_back(tree):
    p = tree / "tests" / "acceptance" / "test_auto.py"
    p.write_text("import pytest\n@pytest.fixture(autouse=True)\ndef _f():\n    import reads_it\ndef test_a(): assert 0\n")
    assert not is_public(SUITES + "test_auto.py::test_a", tree)


def test_the_repos_truth_readers_are_kept_back_and_the_list_price_check_is_not():
    for name in ("test_r7_ledger.py", "test_survivability.py", "test_carry_forward_parity.py", "test_structural_deductions.py"):
        assert not is_public(f"{SUITES}{name}::test_any", ROOT), name
    assert {n for n in TRUTH_READING if n.startswith("test_")} == {"test_r7_ledger.py", "test_survivability.py"}
    assert not is_public("tests/test_truth_gate.py::test_any", ROOT) and not is_public(SUITES + "gone.py::test_a", ROOT)
    parity = SUITES + "test_generator_parity.py::"
    assert is_public(parity + "test_wholesale_list_prices_by_sku_and_year_are_a3_04s", ROOT)
    assert not is_public(parity + "test_wholesale_gross_by_account_equals_the_ladder", ROOT)      # U11: it reads the wrong price tiers
    assert not is_public(parity + "test_the_scan_draw_estimators_recover_the_sigmas_a_world_was_drawn_at", ROOT)


def test_a_long_message_is_cut_to_one_line():
    s = public_failures.short("a\n b" + "x" * 5000)
    assert len(s) == public_failures.LONGEST and s.startswith("a bx") and public_failures.short(s) == s


def test_the_message_reaches_the_record_the_seed_0_report_and_the_printed_verdict(tmp_path, monkeypatch, capsys):
    said = seed_runs.Outcomes({"a": "failed", "b": "failed"})
    said.failures = {"a": "AssertionError: WF 2023"}
    gates = [seed_runs.Gate("g", "hard", lambda s: seed_runs.Outcome(True))]
    rec = seed_runs.run([5], lambda s: None, gates, accept=lambda s: said)
    assert rec.failures == {5: {"a": "AssertionError: WF 2023"}}
    rec.verdicts["acceptance"] = seed_runs.acceptance_verdict(rec)
    monkeypatch.setattr(seed_runs, "write_record", lambda r, write=seed_runs.write_record: write(r, tmp_path))
    seed_runs._report(rec)
    assert "seed 5: AssertionError: WF 2023" in capsys.readouterr().out
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["failures"] == {"5": {"a": "AssertionError: WF 2023"}}
    entry = seed_runs.seed_entry(0, lambda s: None, gates, lambda s: {}, accept=lambda s: said)
    assert [p for p in seed_runs.seed0_problems(entry, gates) if p.startswith("a")] == ["a: failed: AssertionError: WF 2023"]


@pytest.mark.parametrize("plugin, asked", [("acceptance_outcomes", "CINDERHAVEN_FAILURES"), ("where_only", "CINDERHAVEN_WHERE")])
@pytest.mark.parametrize("on", [False, True])
def test_no_message_leaves_by_either_plugin_with_a_planted_switch_on(tree, plugin, asked, on):
    """The seed runs' files take acceptance_outcomes, the by-hand jobs' log where_only. The switch is read as a commit holds it."""
    (tree / "generation").mkdir()
    for module, flags in public_failures.PLANTS.items():
        (tree / "generation" / f"{module}.py").write_text("".join(f"{f} = {on and f == 'CASE_PACK_ON'}\n" for f in flags), encoding="utf-8")
    out = tree / "said.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", plugin, "tests"], cwd=tree, capture_output=True, timeout=120,
                   env={**os.environ, "CINDERHAVEN_OUTCOMES": str(tree / "o.json"), "PYTHONPATH": str(ROOT / "tests"), asked: str(out)})
    text = out.read_text(encoding="utf-8")
    assert ("off the ladder" in text) is not on
    assert not on or CANARY not in text
