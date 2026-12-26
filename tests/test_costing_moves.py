"""tests/probes/costing_moves.py: ruling 20261225-0330's four checks on two small worlds made here, each on a planted break. No database, no build."""
from __future__ import annotations

import inspect
import re
from datetime import date
from types import SimpleNamespace

import pytest
import yaml

import ci_seeds
import seed_runs
from probes import costing_moves as m

JAN, D1, D2 = date(2024, 1, 1), date(2024, 1, 6), date(2024, 1, 9)
WAS = {
    "basis": [("A", JAN, 100), ("B", JAN, 50)],
    "runs": [("RUN-1", "A", "S1", D1, D2, 900, 10, "reorder_point"), ("RUN-2", "B", "S1", D1, D2, 700, 9, "reorder_point")],
    "lots": [("LOT-1", "A", "RUN-1"), ("LOT-2", "B", "RUN-2")],
    "invoices": [("SINV-1", "S1", "copack", D1, D2, D2, 500, 0, "RUN-1", 5, 2), ("SINV-2", "S2", "materials", D1, D2, D2, 40, 0, "RUN-2", 0, 0)],
    "orders": [("A", D1, 1, 2), ("B", D1, 1, 1)],
}
#: As the ruling expects it: size A's order moves a day, its run is resized, and that run's invoice takes another run, surcharge and credit.
NOW = {**WAS, "orders": [("A", D1, 1, 1), ("A", D2, 1, 1), ("B", D1, 1, 1)], "runs": [(*WAS["runs"][0][:5], 903, *WAS["runs"][0][6:]), WAS["runs"][1]],
       "invoices": [(*WAS["invoices"][0][:8], "RUN-2", 6, 1), WAS["invoices"][1]]}


def _with(table: str, at: int, column: int, value) -> dict:
    rows = [list(r) for r in NOW[table]]
    rows[at][column] = value
    return {**NOW, table: [tuple(r) for r in rows]}


def _failed(now: dict) -> set[str]:
    return {name for name, ok in m.checks(WAS, now).items() if not ok}


def test_what_the_ruling_expects_passes_all_four():
    assert tuple(m.checks(WAS, NOW)) == m.CHECKS and _failed(NOW) == set()
    assert list(m.figures(WAS, NOW).values()) == [1, 1, 1, 1, 1, 1, 1, 0]


@pytest.mark.parametrize("broken, check", [
    (_with("basis", 1, 2, 51), m.BASIS),
    ({**NOW, "basis": NOW["basis"][:1]}, m.BASIS),
    (_with("runs", 1, 5, 701), m.SIZES),                                   # size B has no moved order
    (_with("runs", 1, 3, D2), m.SIZES),
    *[(_with("invoices", 0, column, value), m.INVOICES) for column, value in ((3, JAN), (4, D1), (5, D1), (6, 501), (7, 1))],
    ({**NOW, "runs": [*NOW["runs"], ("RUN-3", "A", "S1", D2, D2, 1, 1, "reorder_point")]}, m.COUNTS),
    ({**NOW, "lots": NOW["lots"][:1]}, m.COUNTS),
    (_with("lots", 0, 2, "RUN-9"), m.COUNTS),                               # one lot gone and another in its place
])
def test_each_break_fails_its_own_check_and_no_other(broken, check):
    assert _failed(broken) == {check}


@pytest.mark.parametrize("rows", [NOW["invoices"][:1], [*NOW["invoices"], ("SINV-3", "S1", "copack", D2, D2, D2, 1, 0, "RUN-1", 0, 0)]])
def test_an_invoice_added_or_dropped_fails_the_count_too(rows):
    assert _failed({**NOW, "invoices": rows}) == {m.INVOICES, m.COUNTS}


def test_a_run_made_in_another_week_is_the_same_run_and_is_counted_apart():
    now = _with("runs", 0, 3, D2)
    assert _failed(now) == set() and m.figures(WAS, now)["of them, ordered on another day"] == 1


@pytest.mark.parametrize("now, said", [({**NOW, "lots": []}, "empty"), (WAS, "not the two worlds")])
def test_worlds_that_show_nothing_stop_it(now, said):
    with pytest.raises(ValueError, match=said):
        m.checks(WAS, now)


def test_it_reads_the_two_ruled_commits_no_truth_and_every_invoice_column_but_two():
    assert m.BEFORE.startswith("283f97a") and m.AFTER.startswith("2d2529f")       # contract: ruling 20261225-0330, condition 1
    assert "truth" not in "".join(m.READS.values())
    ddl = (ci_seeds.ROOT / "sql" / "costing_schema.sql").read_text(encoding="utf-8").split("CREATE TABLE costing.fct_supplier_invoices (")[1].split(");")[0]
    columns = set(re.findall(r"^    (\w+)\s+(?:text|date|numeric|int)\b", ddl, re.M))
    read = [c.strip() for c in m.READS["invoices"].split("FROM")[0].replace("SELECT", "").split(",")]
    assert columns - set(read) == {"invoice_amount", "days_vs_terms"} and set(read[-m.MAY_DIFFER:]) == {"run_id", "freight_surcharge", "short_ship_credit"}


@pytest.mark.parametrize("now, code, verdict", [(NOW, 0, "PASS"), (_with("basis", 1, 2, 51), 1, "FAIL")])
def test_the_job_prints_the_checks_and_is_red_on_a_failure(monkeypatch, capsys, tmp_path, now, code, verdict):
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(ci_seeds, "planted_on", list)
    monkeypatch.setattr(ci_seeds, "_built_at", lambda commit, vals, reads, on="": {m.BEFORE: WAS, m.AFTER: now}[commit])
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [(SimpleNamespace(name="g", pooled=False), [0.987654321])])
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    assert ci_seeds.main(["costing"]) == code
    said = capsys.readouterr().out
    assert f"VERDICT: {verdict}" in said and said.count("  FAIL: ") == code and said.count("  pass: ") == 4 - code


def test_a_build_reads_as_the_reader_and_its_failure_says_where_and_no_message(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(ci_seeds, "planted_on", list)
    monkeypatch.setattr(seed_runs, "_git", lambda *a, **k: "")
    monkeypatch.setattr(seed_runs, "_reader_conn", lambda: pytest.fail("a failed build was read"))
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr("harness.child_env", lambda vals, seed: {})

    def run(cmd, cwd, stdout, **_):
        stdout.write('Traceback (most recent call last):\n  File "x/seed_all.py", line 7, in main\nValueError: a row nobody may see\n')
        stdout.flush()
        return type("R", (), {"returncode": 1})
    monkeypatch.setattr(ci_seeds.subprocess, "run", run)
    assert ci_seeds.main(["costing"]) == 1
    said = capsys.readouterr().out
    assert "283f97a failed: seed_all.py:7 > ValueError" in said and "nobody" not in said
    assert "_reader_conn()" in inspect.getsource(ci_seeds._built_at) and "_validator" not in inspect.getsource(ci_seeds._built_at)


def test_the_workflow_starts_it_by_hand_with_every_commit_there():
    flow = yaml.safe_load(ci_seeds.ROOT.joinpath(".github", "workflows", "seed-runs.yml").read_text(encoding="utf-8"))
    job = flow["jobs"]["costing"]
    assert "costing" in flow[True]["workflow_dispatch"]["inputs"]["tier"]["options"] and job["if"] == "inputs.tier == 'costing'"
    assert job["steps"][0]["with"] == {"fetch-depth": 0} and job["steps"][-1]["run"] == 'python tests/ci_seeds.py costing --switch "$SWITCH"'
