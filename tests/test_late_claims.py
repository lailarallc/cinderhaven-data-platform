"""tests/probes/late_claims.py and draw_checks' `late` on made-up readings: what goes out, and each rule broken once."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

import draw_checks as dc
from probes import late_claims as lc

ROOT = Path(__file__).resolve().parents[1]
BEFORE = {lc.LONGEST: 511, lc.BELOW: 0, lc.OPEN: 10_000.0, lc.RESIDUAL: 0.0211, "2024 taken before their day": 123, "2024 taken before their day $": 45_600.0,
          "2024 net": 9_000_000.0, "2025 taken before their day": 7, "2025 taken before their day $": 1_400.0, "2025 net": 8_000_000.0, **dict.fromkeys(lc.STILL, "same")}
AFTER = BEFORE | {lc.LONGEST: 0, lc.OPEN: 12_000.0, "2024 taken before their day": 0, "2024 taken before their day $": 0.0, "2024 net": 9_045_600.0,
                  "2025 taken before their day": 0, "2025 taken before their day $": 0.0, "2025 net": 7_956_400.0}


def thirty(world: dict, **odd) -> dict[int, dict]:
    """Thirty worlds alike, but for world 4's `odd`."""
    return {s: world | (odd if s == 4 else {}) for s in range(30)}


def test_the_averages_go_out_and_no_worlds_own_figure_does():
    """World 4's are its own and far from the others': none is in what is printed, and its line is the same as every other's."""
    odd = {"2024 taken before their day": 4_323, "2024 taken before their day $": 777_600.0, "2024 net": 5_555_000.0}
    lines, fine = dc.late(thirty(BEFORE, **odd), thirty(AFTER))
    assert fine and lines[:30] == [f"world {s}: the rest stood still" for s in range(30)]
    assert lines[30:] == [
        "average of 30 worlds. longest wait, days, of all of them: before 511, after 0",
        "2024, deductions taken before their day: before 260 worth $70K, after 0 worth $0K; paid that year, after less before: $160K",
        "2025, deductions taken before their day: before 10 worth $1K, after 0 worth $0K; paid that year, after less before: $-44K",
        "on no payment, after less before: $2K", "A4.19, at a tenth of a point: stood still"]
    assert not any(own in line for line in lines for own in ("4323", "4,323", "4320", "4,320", "777", "778", "5555", "5,555"))
    assert lc.moves(BEFORE, AFTER) == ({}, [])          # compare prints a world at a time, so it gets no figure


def test_a_year_only_some_worlds_were_paid_in_is_named_and_none_of_its_figures_go_out():
    """Run 51901681219 stopped here: the first world had a year another did not. Both ways round, and on one side alone."""
    edge = {"2026 taken before their day": 88, "2026 taken before their day $": 66_000.0, "2026 net": 77_000.0}
    plain, _ = dc.late(thirty(BEFORE), thirty(AFTER))
    first = lambda world: {s: world | (edge if s == 0 else {}) for s in range(30)}  # noqa: E731
    for before, after in ((thirty(BEFORE, **edge), thirty(AFTER, **edge)), (first(BEFORE), first(AFTER)), (first(BEFORE), thirty(AFTER)), (thirty(BEFORE), first(AFTER))):
        lines = lc.average(before, after)
        assert "2026: not every world has a payment that year, so it is left out" in lines
        assert [x for x in lines if not x.startswith("2026")] == plain[30:]


def test_each_rule_broken_once_in_one_world_is_red():
    late = "2025 taken before their day"
    said = {**{name: f"MOVED: {name}" for name in lc.STILL}, late: "MOVED: a payment still takes a deduction before its day",
            lc.BELOW: "MOVED: a payment pays less than nothing"}
    for name, words in said.items():
        lines, fine = dc.late(thirty(BEFORE), thirty(AFTER, **{name: 1}))
        assert not fine and lines[4] == f"world 4: {words}" and sum("MOVED" in x for x in lines) == 1
    assert lc.problems(AFTER, AFTER) == ["MOVED: nothing was late before, so nothing is shown"]


def test_a_residual_that_moves_at_the_printed_digit_is_said_and_not_its_size():
    assert lc.average(thirty(BEFORE), thirty(AFTER | {lc.RESIDUAL: 0.0216}))[-1] == "A4.19, at a tenth of a point: MOVED, TO THE OWNER"


def test_a_build_with_disaster_1_off_is_refused_on_either_side(monkeypatch, tmp_path):
    lc.refuse_off([lc.DISASTER_1])
    with pytest.raises(ValueError, match="disaster 1 off"):
        lc.refuse_off(["seed_price_inversion.INVERSION_ON"])
    monkeypatch.setattr(dc.ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(dc.subprocess, "run", lambda *_a, **_k: None)
    monkeypatch.setattr(dc.shutil, "copy", lambda *_a: None)
    monkeypatch.setattr(dc, "_worlds", lambda *_a, **_k: pytest.fail("a world was built"))
    for off in (tmp_path / "before", dc.ROOT):
        monkeypatch.setattr(dc.ci_seeds, "planted_on", lambda root=dc.ROOT, off=off: [] if root == off else [lc.DISASTER_1])
        with pytest.raises(dc.ci_seeds.NotPublic, match="disaster 1 off"):
            dc.run("late", "origin/u11-keyed-names")


def test_the_workflow_uploads_nothing_and_runs_the_check_once():
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / "seed-runs.yml").read_text(encoding="utf-8"))
    job = flow["jobs"]["late"]
    assert "late" in flow[True]["workflow_dispatch"]["inputs"]["tier"]["options"] and '"late"' in flow["concurrency"]["group"]
    assert job["steps"][-1]["run"] == 'python tests/draw_checks.py late --before "$BEFORE"'
    assert "strategy" not in job and not any("upload" in s.get("uses", "") for s in job["steps"])
