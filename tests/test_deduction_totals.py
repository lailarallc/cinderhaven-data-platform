"""The probe that holds deduction dollars and counts still (tests/probes/deduction_totals.py) and how `compare` lends it to a commit that has
none. Fast tier: no database, no world."""
from __future__ import annotations

from decimal import Decimal

import ci_seeds
import pytest
from probes import deduction_totals as dt

ROWS = [("retailer", "short_ship", 2023, 12, Decimal("1234.56")), ("distributor", "other", 2025, 3, Decimal("10.00"))]


def _read(rows) -> dict:
    class Cur:
        def execute(self, sql): assert sql == dt.TOTALS_SQL
        def fetchall(self): return rows
    return dt.measure(Cur())


def test_the_same_deductions_on_other_orders_stand_still():
    assert dt.moves(_read(ROWS), _read(ROWS[::-1])) == ({}, [])


@pytest.mark.parametrize("cell, now", [(1, "overage"), (2, 2024), (3, 13), (4, Decimal("1234.57"))])
def test_a_type_a_year_a_row_or_a_cent_is_seen_and_no_figure_is_said(cell, now):
    other = list(ROWS[0])
    other[cell] = now
    found, bad = dt.moves(_read(ROWS), _read([tuple(other), ROWS[1]]))
    assert found == {} and bad and all("12" not in b.replace("2023", "") and "1234" not in b for b in bad)


def test_two_empty_sides_are_no_pass():
    assert dt.moves({}, {})[1]


def test_the_probe_names_no_truth_and_its_figures_may_be_kept():
    assert "truth" not in dt.TOTALS_SQL
    assert ci_seeds.public_figures(_read(ROWS), "p") == _read(ROWS)


def test_a_commit_without_the_probe_is_lent_this_ones(monkeypatch, tmp_path, capsys):
    folder = tmp_path / "before" / "tests" / "probes"
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(ci_seeds, "planted_on", list)
    monkeypatch.setattr(ci_seeds.subprocess, "run", lambda *a, **k: folder.mkdir(parents=True))
    monkeypatch.setattr(ci_seeds, "_each_world", lambda seeds, *a, **k: {s: {"deduction_totals": _read(ROWS)} for s in seeds})
    assert ci_seeds.compare("a" * 40, [0], "deduction_totals") == 0
    assert (folder / "deduction_totals.py").read_bytes() == (ci_seeds.ROOT / "tests" / "probes" / "deduction_totals.py").read_bytes()
    assert "COMPARE 0 {} the rest stood still" in capsys.readouterr().out
