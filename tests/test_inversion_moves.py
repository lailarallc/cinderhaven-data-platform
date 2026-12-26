"""tests/probes/inversion_moves.py: ruling 20261225-1200's three rules on two small worlds made here, each on a planted break. No database, no build."""
from __future__ import annotations

from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

import ci_seeds
from probes import inversion_moves as m

DEC, JAN = date(2024, 12, 1), date(2025, 1, 1)
D1, D2, PAY = date(2024, 11, 4), date(2024, 11, 20), date(2024, 12, 9)
WAS = {
    "costs": [("A", DEC, 100, D("2.0000"), D("0.1000"), D("1.9000"), D("0.2000")), ("A", JAN, 100, D("2.0000"), D("0.1000"), D("1.9000"), D("0.2000"))],
    "runs": [("RUN-1", "A", D1, D2, 1000, "reorder_point", D("1900.00")), ("RUN-2", "A", JAN, date(2025, 1, 20), 1000, "reorder_point", D("1900.00"))],
    "sold": [("A", DEC, "LOT-1", "retailer", "RO-1", 100)],
    "payments": [("RM-1", PAY, D("500.00"), D("470.00"), D("10.00"), D("5.00")), ("RM-2", JAN, D("90.00"), D("90.00"), D("0"), D("0"))],
    "deductions": [("RM-1", "shortage", D2, D("15.00"))],
}


def _with(world: dict, table: str, at: int, column: int, value) -> dict:
    rows = [list(r) for r in world[table]]
    rows[at][column] = value
    return {**world, table: [tuple(r) for r in rows]}


#: As the ruling reads it: more jars in 2025, a step on December's unit cost and freight, and one row of RM-1's a cent larger.
NOW = _with(WAS, "costs", 1, 2, 130)
NOW = _with(_with(NOW, "costs", 0, 5, D("1.8999")), "costs", 0, 6, D("0.2001"))
NOW = _with(_with(NOW, "deductions", 0, 3, D("15.01")), "payments", 0, 3, D("469.99"))


def _failed(now: dict) -> set[str]:
    return {name for name, ok in m.checks(WAS, now).items() if not ok}


def test_what_the_ruling_reads_passes_and_is_counted():
    assert _failed(NOW) == set()
    found = m.figures(WAS, NOW)
    assert [found[c] for c in m.CHECKS] == [1, 1, 1] and found["payments of 2024 that moved"] == 1 and found["payments of 2023 that moved"] == 0
    assert found["deduction rows that differ on them: shortage, dated 2024"] == 2


@pytest.mark.parametrize("table, at, column, value, check", [
    ("costs", 0, 2, 101, m.UNITS), ("costs", 0, 3, D("2.0001"), m.PRICES), ("costs", 0, 4, D("0.1001"), m.PRICES),
    ("costs", 0, 5, D("1.8998"), m.PRICES), ("costs", 0, 6, D("0.2002"), m.PRICES),
    ("payments", 0, 3, D("469.98"), m.PAID), ("payments", 0, 4, D("10.01"), m.PAID), ("deductions", 0, 3, D("15.02"), m.PAID)])
def test_each_break_fails_its_own_rule_and_no_other(table, at, column, value, check):
    assert _failed(_with(NOW, table, at, column, value)) == {check}


def test_a_month_that_is_gone_fails_both_cost_rules():
    assert _failed({**NOW, "costs": NOW["costs"][1:]}) == {m.UNITS, m.PRICES}


def test_a_resized_run_and_a_sale_off_another_lot_are_counted_not_judged():
    now = _with(_with(NOW, "runs", 0, 4, 1010), "sold", 0, 2, "LOT-2")
    found = m.figures(WAS, now)
    assert _failed(now) == set() and found["of them, of another size or day"] == 1
    assert found["sales of 2023 and 2024 off another lot, the own site's apart"] == 1


@pytest.mark.parametrize("now, said", [({**NOW, "sold": []}, "empty"), (WAS, "not the two worlds"),
                                       (_with(NOW, "payments", 0, 2, D("501.00")), "another payment")])
def test_worlds_that_cannot_be_judged_stop_it(now, said):
    with pytest.raises(ValueError, match=said):
        m.checks(WAS, now)


def test_it_reads_no_truth():
    assert "truth" not in "".join(m.READS.values())


@pytest.mark.parametrize("now, code", [(NOW, 0), (_with(NOW, "costs", 0, 2, 101), 1)])
def test_the_job_builds_this_commit_off_then_on(monkeypatch, capsys, tmp_path, now, code):
    built = []

    def world(commit, vals, reads, on=""):
        built.append((commit, reads, on))
        return now if on else WAS
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(ci_seeds, "_built_at", world)
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [(SimpleNamespace(name="g", pooled=False), [0.987654321])])
    monkeypatch.setattr("seed_runs._git", lambda *a, **k: "c" * 40)
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    switch = "seed_price_inversion.INVERSION_ON"
    assert ci_seeds.main(["costing", "--switch", switch]) == code
    assert built == [("c" * 40, m, ""), ("c" * 40, m, switch)]
    assert f"VERDICT: {'FAIL' if code else 'PASS'}" in capsys.readouterr().out


def test_no_other_switch_is_judged_by_these_rules(capsys):
    assert ci_seeds.main(["costing", "--switch", "seed_lot_errors.LOT_ERRORS_ON"]) == 1
    assert "VERDICT: PASS" not in capsys.readouterr().out
