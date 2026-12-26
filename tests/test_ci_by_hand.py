"""The hand-started jobs let no drawn value out: a value is planted in a script's output, its error, a file it writes, a child
process, a failing test's message, parameter and output, and looked for in all that is sent (owner, 2026-12-24)."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

import answer_key
import ci_by_hand
import public_failures

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "by-hand.yml"
CANARY = "0.7361924508"

CONFIG = f'''import os
RUN_SEED = int(os.environ.get("CINDERHAVEN_RUN_SEED", "0"))
def compute_defect_profile():
    return {{"planted": {CANARY}}}
def spend():
    return compute_defect_profile()["planted"]
'''
RETAILER = f'''def stale_cells():
    return {{{CANARY}}}
def order():
    return len(stale_cells())
'''


@pytest.fixture
def runner(tmp_path, monkeypatch):
    """A made-up checkout: a generator that draws CANARY, and ci_by_hand's folders in it."""
    (tmp_path / "generation").mkdir()
    (tmp_path / "generation" / "seed_config.py").write_text(CONFIG)
    (tmp_path / "generation" / "seed_retailer.py").write_text(RETAILER)
    (tmp_path / "tests" / "fixtures").mkdir(parents=True)
    (tmp_path / "docs" / "sizing").mkdir(parents=True)
    for name in ("answer_key.py", "at_start/sitecustomize.py"):
        path = tmp_path / "tests" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text((ROOT / "tests" / name).read_text(encoding="utf-8"), encoding="utf-8")
    key = tmp_path / "tests" / "answer_key.py"                       # the made-up generator has these two draws alone
    key.write_text(key.read_text(encoding="utf-8").replace("MAY_READ = {", 'DRAWS = {"seed_config": ("compute_defect_profile",), '
                                                          '"seed_retailer": ("stale_cells",)}\nMAY_READ = {'), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    monkeypatch.setattr(ci_by_hand, "ROOT", tmp_path)
    monkeypatch.setattr(ci_by_hand, "PUBLIC", tmp_path / "output" / "public" / "by_hand")
    monkeypatch.setattr(ci_by_hand, "PRIVATE", tmp_path / "output" / "runner_only")
    return tmp_path


HEAD = '''import os, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))
import seed_config as c
'''


def sent(root: Path, body: str, capfd) -> tuple[int, str]:
    """A planted sizing script's exit code, and all that left: the log and every uploaded file."""
    (root / "docs" / "sizing" / "planted.py").write_text(HEAD + body)
    code = ci_by_hand.script("docs/sizing/planted.py")
    files = [p.read_text(encoding="utf-8") for p in (root / "output" / "public").rglob("*") if p.is_file()]
    assert CANARY in body or CANARY in (root / "output" / "runner_only" / "script.log").read_text(encoding="utf-8") or "quiet" in body
    said = capfd.readouterr()
    return code, said.out + said.err + "".join(files)


@pytest.mark.parametrize("body", [
    "print(c.compute_defect_profile())",
    "print(sum(c.compute_defect_profile().values()))",                                   # an aggregate of truth is truth
    "raise ValueError(c.compute_defect_profile())",
    "print(c.spend())",                                                                  # through the generator's own code
    "from seed_config import compute_defect_profile as f\nprint(f())",
    "print(subprocess.run([sys.executable, '-c', 'import seed_config as c; print(c.spend())'], capture_output=True, text=True,"
    " env=os.environ | {'PYTHONPATH': os.environ['PYTHONPATH'] + os.pathsep + str(ROOT / 'generation')}).stdout)",
    "print('quiet'); (ROOT / 'tests/fixtures/x.json').write_text(str(c.spend()))",
    "import seed_retailer\nprint(seed_retailer.stale_cells())",
])
def test_no_drawn_value_leaves_a_script(runner, capfd, body):
    code, said = sent(runner, body, capfd)
    assert code == 1 and "nothing it printed or wrote is sent" in said and CANARY not in said
    assert not (runner / "output" / "public").exists()


@pytest.mark.parametrize("name, code", [("keystroke_hold", 0), ("planted", 1)])
def test_only_the_hold_sizing_may_read_the_disasters_size(runner, capfd, name, code):
    """Its rounded total is an allowed aggregate. Any other script that asks for the size sends nothing."""
    (runner / "generation" / "seed_case_pack.py").write_text(f"def item():\n    return {CANARY}\n")
    key = runner / "tests" / "answer_key.py"
    key.write_text(key.read_text(encoding="utf-8").replace('"seed_retailer": ("stale_cells",)}', '"seed_retailer": ("stale_cells",), "seed_case_pack": ("item",)}'), encoding="utf-8")
    (runner / "docs" / "sizing" / f"{name}.py").write_text(HEAD + "import seed_case_pack\nseed_case_pack.item()\nprint('a total')\n")
    assert ci_by_hand.script(f"docs/sizing/{name}.py") == code
    assert ("a total" in "".join(capfd.readouterr())) is (code == 0)


def test_a_script_that_drew_nothing_hidden_is_sent_with_its_fixture(runner, capfd):
    """Also one that priced an order, and one on a made-up world's run seed."""
    body = ("import seed_retailer\nc.RUN_SEED = 5000\nprint('a sizing', seed_retailer.order(), 'quiet', len(c.compute_defect_profile()))\n"
            "(ROOT / 'tests/fixtures/x.json').write_text('a fixture')")
    code, said = sent(runner, body, capfd)
    assert code == 0 and "a sizing 1" in said and "a fixture" in said


def test_a_script_told_to_run_on_a_made_up_seed_does(runner, capfd):
    (runner / "docs" / "sizing" / "planted.py").write_text(HEAD + "print('on', c.RUN_SEED, len(c.compute_defect_profile()))")
    assert ci_by_hand.script("seed=2750 docs/sizing/planted.py") == 0 and "on 2750 1" in capfd.readouterr().out
    assert ci_by_hand.script("seed=7 docs/sizing/planted.py") == 1 and "on 7" not in capfd.readouterr().out


def test_a_script_whose_watch_did_not_start_sends_nothing(runner, capfd):
    (runner / "tests" / "at_start" / "sitecustomize.py").write_text("")
    code, said = sent(runner, f"print({CANARY})", capfd)
    assert code == 1 and CANARY not in said and "never started" in said


def test_no_value_leaves_a_failing_test(tmp_path, monkeypatch, capfd):
    """In its message, its error, its parameter, its output, a fixture, a warning, or the file's own import."""
    bad = {"test_a.py": f'''import pytest, warnings
def test_message(): print({CANARY}); warnings.warn("{CANARY}"); assert {CANARY} == 1
def test_error(): raise ValueError("{CANARY}")
@pytest.mark.parametrize("x", ["{CANARY}"])
def test_parameter(x): assert x == "1"
@pytest.fixture
def f(): raise KeyError("{CANARY}")
def test_fixture(f): pass
def test_skip(): pytest.skip("{CANARY}")
def test_fine(): pass
''', "test_b.py": f'raise RuntimeError("{CANARY}")'}
    for name, text in bad.items():
        (tmp_path / name).write_text(text)
    (tmp_path / "pytest.ini").write_text(f"[pytest]\npythonpath = {(ROOT / 'tests').as_posix()}\n")
    monkeypatch.setenv("PYTHONPATH", str(ROOT / "tests"))
    monkeypatch.setattr(ci_by_hand, "ROOT", tmp_path)
    monkeypatch.setattr(ci_by_hand, "PRIVATE", tmp_path / "runner_only")
    assert ci_by_hand.tests("not db", ["test_a.py"]) == 1
    assert ci_by_hand.tests("not db", ["test_b.py"]) == 1
    out = "".join(capfd.readouterr())
    assert CANARY in (tmp_path / "runner_only" / "pytest.log").read_text(encoding="utf-8")
    assert CANARY not in out
    for said in ("test_a.py::test_message (call): test_a.py:2 > AssertionError", "test_a.py:3 > ValueError", "test_a.py::test_parameter (call)",
                 "test_a.py::test_fixture (setup)", "test_a.py::test_skip", "test_b.py (collect)", "4 failed", "1 passed"):
        assert said in out, said


def test_every_generator_module_that_names_truth_is_on_a_list():
    """A new one is either watched or has a reason, so the watch cannot fall behind the generator."""
    named = set()
    for p in (ROOT / "generation").glob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        words = public_failures._words(tree, public_failures._docstrings(tree))
        if any(re.search(r"\btruth\.\w|^truth(_writer)?$|defect_profile", w) for w in words):
            named.add(p.stem)
    assert named <= set(answer_key.DRAWS) | set(answer_key.REVIEWED), named - set(answer_key.DRAWS) - set(answer_key.REVIEWED)
    for module, functions in [*answer_key.DRAWS.items(), *answer_key.HANDS_ON.items()]:
        tree = ast.parse((ROOT / "generation" / f"{module}.py").read_text(encoding="utf-8"))
        assert set(functions) <= {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}, module


def test_a_public_test_that_names_a_draw_has_no_message(tmp_path):
    suite = tmp_path / "tests" / "acceptance"
    suite.mkdir(parents=True)
    (suite / "test_x.py").write_text("import seed_retailer as r\ndef test_a(): assert not r.stale_cells()\ndef test_b(): assert 0\n")
    assert not public_failures.is_public("tests/acceptance/test_x.py::test_a", tmp_path)
    assert public_failures.is_public("tests/acceptance/test_x.py::test_b", tmp_path)


def test_the_plan_takes_the_named_jobs_and_no_shell():
    got = ci_by_hand.plan("fast; database; tests/season_expectation.py --seeds 1-3")["include"]
    assert [j["job"] for j in got] == ["fast 1", "fast 2", "fast 3", "fast 4", "database", "tests/season_expectation.py --seeds 1-3"]
    assert [j["job"] for j in got if j["database"] == "true"] == ["database"]
    for bad in ("", "rm -rf x", "tests/../x.py", "tests/season_expectation.py $(id)", "tests/no_such_file.py", "fast; x"):
        with pytest.raises(SystemExit):
            ci_by_hand.plan(bad)


def test_the_list_of_tests_that_read_no_world_is_made_again_on_a_built_seed_0_and_sent_alone(tmp_path, monkeypatch, capfd):
    assert ci_by_hand.plan("classify")["include"] == [{"job": "classify", "database": "true", "number": 1}]
    monkeypatch.setattr(ci_by_hand, "ROOT", tmp_path)
    monkeypatch.setattr(ci_by_hand, "PRIVATE", tmp_path / "runner_only")
    monkeypatch.setattr(ci_by_hand, "PUBLIC", tmp_path / "public")
    (tmp_path / "tests" / "acceptance").mkdir(parents=True)
    (tmp_path / "tests" / "acceptance" / "seed_independent.json").write_text("the old list")
    (tmp_path / "tests" / "harness.py").write_text("")
    script = tmp_path / "tests" / "classify_seed_dependence.py"
    script.write_text(f"print({CANARY}); raise SystemExit(1)")
    assert ci_by_hand.main(["run", "--job", "classify"]) == 1 and not (tmp_path / "public").exists()      # a run that failed sends no old list
    script.write_text(f"print({CANARY}); open('tests/acceptance/seed_independent.json', 'w').write('the new list')")
    assert ci_by_hand.main(["run", "--job", "classify"]) == 0
    assert [p.read_text() for p in (tmp_path / "public").iterdir()] == ["the new list"]
    assert CANARY not in capfd.readouterr().out


def test_the_check_first_rehearsal_says_pass_or_where_it_failed_and_nothing_it_read(tmp_path, monkeypatch, capfd):
    assert ci_by_hand.plan("rehearse")["include"] == [{"job": "rehearse", "database": "true", "number": 1}]
    monkeypatch.setattr(ci_by_hand, "ROOT", tmp_path)
    monkeypatch.setattr(ci_by_hand, "PRIVATE", tmp_path / "runner_only")
    monkeypatch.setattr(ci_by_hand, "PUBLIC", tmp_path / "public")
    (tmp_path / "docs" / "sizing").mkdir(parents=True)
    script = tmp_path / "docs" / "sizing" / "check_first.py"
    for body, code, said in ((f"print({CANARY})", 0, "rehearse: pass"),
                             (f"print('seed 3090 failed: check_first.py:9 > KeyError (messages stay on the runner)', {CANARY}); raise SystemExit(1)", 1,
                              "rehearse: fail: seed 3090 failed: check_first.py:9 > KeyError"),
                             (f"raise ValueError({CANARY})", 1, "rehearse: fail: check_first.py:1 > ValueError")):
        script.write_text(body)
        assert ci_by_hand.main(["run", "--job", "rehearse"]) == code
        assert capfd.readouterr().out.strip() == said and not (tmp_path / "public").exists()


def test_errors_on_service_sends_its_words_and_nothing_else_it_printed(tmp_path, monkeypatch, capfd):
    import errors_on_service as service
    assert ci_by_hand.plan("errors-on-service")["include"] == [{"job": "errors-on-service", "database": "true", "number": 1}]
    good = [f"{kind}: " + ("same" + service.BY_CONSTRUCTION if kind == service.SUPPLIERS else "not the same") for kind in service.KINDS]
    monkeypatch.setattr(ci_by_hand, "ROOT", tmp_path)
    monkeypatch.setattr(ci_by_hand, "PRIVATE", tmp_path / "runner_only")
    (tmp_path / "tests").mkdir()
    script = tmp_path / "tests" / "errors_on_service.py"
    script.write_text(f"print({CANARY})\nprint({chr(10).join(good)!r})")
    assert ci_by_hand.main(["run", "--job", "errors-on-service"]) == 0
    assert capfd.readouterr().out.splitlines() == ["world 0 only, both disasters off, the hold in both, every row left on its own line:", good[0]]
    for body in (f"print({chr(10).join(good[1:])!r})", f"print({chr(10).join(good)!r}); raise ValueError({CANARY})"):       # a word missing, or a stop after them
        script.write_text(body)
        assert ci_by_hand.main(["run", "--job", "errors-on-service"]) == 1
        [said] = capfd.readouterr().out.splitlines()
        assert said.startswith("errors-on-service: did not finish: ") and said.endswith("(messages stay on the runner)")


def test_the_workflow_is_started_by_hand_and_sends_only_the_checked_folder():
    flow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert list(flow[True]) == ["workflow_dispatch"] and flow["permissions"] == {"contents": "read"}
    steps = [s for j in flow["jobs"].values() for s in j["steps"]]
    assert all("services" not in j and j["runs-on"] == "ubuntu-24.04" for j in flow["jobs"].values())
    assert [s["with"]["path"] for s in steps if "upload-artifact" in s.get("uses", "")] == ["output/public/by_hand"]
    assert "secrets." not in WORKFLOW.read_text(encoding="utf-8")
    said = "\n".join(s.get("run", "") for s in steps)
    assert not re.search(r"\b(cat|tail|psql|pg_dump|pytest)\b|\$\{\{", said)       # an input reaches a step as its environment only


def test_ci_sends_no_message_of_the_fast_tier():
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    ran = [s.get("run", "") for s in flow["jobs"]["python-check"]["steps"]]
    assert 'python tests/ci_by_hand.py run --job "fast"' in ran and not any("pytest" in r for r in ran)
