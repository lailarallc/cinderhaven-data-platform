"""docs/sizing/lot_errors_hold.py: what it feeds the ledger. The ledger itself runs on a runner. No seed, no database."""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "generation")]
import lot_errors_hold as h  # noqa: E402
import realism_bundle  # noqa: E402

B = realism_bundle.load()
PARTS = h.expected(B)
DISASTERS = {date(2024, 9, 10): 1000.0}      # made up


def a_year(part, year):
    return sum(v for d, v in part.items() if d.year == year)


def test_the_two_shares_are_the_rows():
    row = next(" ".join(r["value"].split()) for r in yaml.safe_load((ROOT / "vendor" / "realism" / "anchors.yml").read_text(encoding="utf-8"))
               if r["anchor_id"] == "A5.23")
    held, = re.findall(r"([\d.]+)% of lots placed on hold", row)
    gone, = re.findall(r"([\d.]+)% destroyed", row)
    assert (h.ON_HOLD * 100, h.DESTROYED * 100) == (pytest.approx(float(held)), pytest.approx(float(gone)))


def test_the_cost_is_half_a_percent_of_each_days_co_packer_purchases():
    for d in B.copack_purchases()["days"]:
        assert PARTS["cost"][d["day"]] == pytest.approx((d["larger"] + d["smaller"]) * 1e6 * 0.005)
    for year in (2023, 2024, 2025):
        share = a_year(PARTS["cost"], year) / a_year(PARTS["every lot"], year)
        assert 0.2 < share < 0.35, "the co-packers' part of all purchases is far from A5.22's"


def test_each_deciding_run_has_the_same_costs_without_it_beside_it():
    rows = h.jobs(PARTS, DISASTERS)
    assert [len(earlier) for _, earlier, _ in rows] == [0, 6, 6, 6, 6, 0, 6]
    assert rows[1][2] == {} and rows[3][2] == DISASTERS
    extra = {d: v - DISASTERS.get(d, 0.0) for d, v in rows[4][2].items()}
    assert extra == pytest.approx(PARTS["cost"]) and [n.endswith("DECIDES") for n, *_ in rows] == [True, False, True, False, True, False, False]


@pytest.mark.parametrize("holds,said", [("SSAABB", "does not move in any run"), ("SXAABB", "moves alone:"), ("SSAXBB", "moves after section 1a's costs:"),
                                        ("SSAABX", "moves after the disasters:"), ("SXAXBX", "alone and after section 1a's costs and after the disasters")])
def test_a_hold_that_moves_in_any_deciding_run_is_the_owners(holds, said):
    assert said in h.verdict([("", day, "", "") for day in holds])


def test_nothing_runs_on_another_commits_ledger(tmp_path):
    (tmp_path / "group9_ledger.py").write_text("GROSS = 0\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="nothing is run"):
        h.keystroke_hold.basis(str(tmp_path))
