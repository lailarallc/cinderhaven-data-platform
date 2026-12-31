"""The setup errors' cross-seed bar, on errors drawn by the generator's own code at run seeds no world uses. No figure is printed."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import ci_seeds  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_runs  # noqa: E402
import setup_error_share as s  # noqa: E402

RUNS = range(10**6, 10**6 + 30)
MADE = [(f"ACCOUNT-{a}", p["sku"], date(2024, 1, 1)) for a in range(2) for p in c.ALL_PRODUCTS]      # made up: every size new at two accounts


class _Store:
    def __init__(self, stats):
        self.stats = stats

    def read(self, _gate):
        return self.stats


def gate():
    return next(g for g in seed_runs._platform_gates() if g.name == s.GATE)


def verdict(stats: dict) -> dict:
    return seed_runs.judge(gate(), [{"seed": k} for k in stats], _Store(stats))


def worlds(monkeypatch) -> dict:
    out = {}
    for run in RUNS:
        monkeypatch.setattr(c, "RUN_SEED", run)
        out[run] = s.share([e.sku for e in inj.setup_errors(MADE)])
    return out


def passed(stats) -> bool:
    return verdict(stats)["passed"]


def test_thirty_worlds_of_the_generators_errors_pass(monkeypatch):
    assert passed(worlds(monkeypatch)), "the generator's own errors are outside the bar"


def test_errors_placed_without_a_look_at_the_file_fail(monkeypatch):
    monkeypatch.setattr(inj, "launch_rates", lambda: (0.25, 0.25))
    assert not passed(worlds(monkeypatch)), "a flat rate passes the bar"


def test_errors_all_on_the_worst_kept_sizes_fail(monkeypatch):
    monkeypatch.setattr(inj, "launch_rates", lambda: (1.0, 0.0))
    assert not passed(worlds(monkeypatch)), "the ranking alone passes the bar"


def test_the_errors_are_pooled_and_a_world_of_few_weighs_little():
    """Nine worlds of one error on another size beside one of ninety at 65%: 58% of the errors, 6% as a mean of the worlds' shares."""
    assert passed({0: [58, 90], **{k: [0, 1] for k in range(1, 10)}})
    assert not passed({0: [18, 90], **{k: [1, 1] for k in range(1, 10)}})        # 27% of the errors, 92% as a mean of shares


def test_no_errors_or_a_seed_not_read_fails():
    assert not passed({0: [0, 0], 1: [0, 0]})
    assert not seed_runs.judge(gate(), [{"seed": 0}, {"seed": 1}], _Store({0: [6, 10]}))["passed"]


def test_only_pass_or_fail_leaves_and_the_leak_search_knows_both_shares():
    stats = {0: [7, 11], 1: [6, 10]}
    assert verdict(stats) == {"kind": "mean", "truth_side": True, "passed": True}
    across, one_seeds = ci_seeds.searched(gate(), list(stats.values()))
    assert across == pytest.approx([13 / 21]) and one_seeds == pytest.approx([7 / 11, 6 / 10])
    assert ci_seeds.leaked(f"x {13 / 21}", across) == 1
    assert ci_seeds.searched(gate(), [[7, 11]]) == ([], [7 / 11])          # seed 0's own run: one world, so its share is one seed's


def test_a_pooled_gate_is_truth_side_with_a_fixed_bar():
    with pytest.raises(ValueError, match="pooled"):
        seed_runs.Gate("g", "mean", lambda _s: None, band=lambda n: (0, 1), pooled=True)
    with pytest.raises(ValueError, match="pooled"):
        seed_runs.Gate("g", "mean", lambda _s: None, centre=0.6, reads_truth=True, pooled=True)
