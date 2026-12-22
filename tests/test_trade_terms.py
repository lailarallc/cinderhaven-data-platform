"""tests/trade_terms.py's gate: A4.14's share across seeds. The registered rate passes, a planted 14.1% fails."""
from __future__ import annotations

import pytest

import realism_bundle
import seed_runs
import trade_terms as tt

B = realism_bundle.load()
CENTRE, = tt.centres(B).values()
PLANTED = 0.141  # contract: not a registry value -- the owner's planted share, 2026-12-21
SPREAD = (-0.0002, 0.0002, -0.0001, 0.0001, -0.00005, 0.00005)  # contract: not a registry value -- made-up seeds about their mean


def verdict(at: float, spread=SPREAD) -> dict:
    """The run's own verdict on made-up seeds about `at`."""
    gate = seed_runs.Gate(tt.GATE, "mean", lambda s: seed_runs.Outcome(True, at + spread[s]), centre=CENTRE, family=tt.FAMILY)
    return seed_runs.run(list(range(len(spread))), lambda s: None, [gate]).verdicts[tt.GATE]


def test_a_run_at_the_registered_rate_passes():
    assert verdict(CENTRE)["passed"] and verdict(CENTRE)["family_k"] == 1


@pytest.mark.parametrize("at", (PLANTED, 2 * CENTRE - PLANTED))
def test_a_planted_14_1_percent_fails_and_so_does_its_mirror(at):
    assert not verdict(at)["passed"]


def test_every_seed_is_recorded_and_none_is_failed_alone():
    far = tuple(100 * s for s in SPREAD)
    assert verdict(CENTRE, far)["passed"]


def test_the_run_judges_it_as_a_family_of_its_own_and_no_existing_familys_size_moves():
    gates = seed_runs._platform_gates()
    mine = [g for g in gates if g.family == tt.FAMILY]
    assert [(g.name, g.kind, g.centre) for g in mine] == [(tt.GATE, "mean", CENTRE)]
    rest = [g for g in gates if g.family != tt.FAMILY]
    assert all(seed_runs.family_size(gates, g) == seed_runs.family_size(rest, g) for g in rest if g.centre is not None)
    assert seed_runs.family_size(gates, mine[0]) == 1


class _Empty:
    def execute(self, sql, args=None):
        self.sql = sql

    def fetchall(self):
        import trade_share
        return [(0,)] if self.sql == trade_share.SMALL_COLUMN_SQL else []


def test_a_world_with_nothing_to_read_is_an_error():
    with pytest.raises(RuntimeError, match="remittances"):
        tt.measure(_Empty())
