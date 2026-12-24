"""tests/copack_terms.py's gates: A5.22's co-packed share across seeds. The ledger's share passes, a share off it fails."""
from __future__ import annotations

import pytest

import copack_terms as ct
import realism_bundle
import seed_runs

CENTRES = ct.centres(realism_bundle.load())
SPREAD = (-6.0, 6.0, -3.0, 3.0, -1.5, 1.5)  # contract: not a registry value -- made-up seeds about their mean


def verdict(gate: str, at: float) -> dict:
    g = seed_runs.Gate(gate, "mean", lambda s: seed_runs.Outcome(True, at + SPREAD[s]), centre=CENTRES[gate], family=ct.FAMILY)
    return seed_runs.run(list(range(len(SPREAD))), lambda s: None, [g]).verdicts[gate]


def test_the_centres_are_a522s_shares_by_year():
    assert [round(c, 1) for c in CENTRES.values()] == [24.4, 26.5, 28.4]


@pytest.mark.parametrize("gate", list(CENTRES))
def test_a_run_at_the_ledgers_share_passes_and_one_off_it_fails(gate):
    assert verdict(gate, CENTRES[gate])["passed"]
    for off in (-10.0, 10.0):  # contract: not a registry value -- a planted miss
        assert not verdict(gate, CENTRES[gate] + off)["passed"]


def test_the_gates_are_a_family_of_their_own_and_no_existing_familys_size_moves():
    gates = seed_runs._platform_gates()
    mine = [g for g in gates if g.family == ct.FAMILY]
    assert {g.name: g.centre for g in mine} == CENTRES and {g.kind for g in mine} == {"mean"}
    rest = [g for g in gates if g.family != ct.FAMILY]
    assert all(seed_runs.family_size(gates, g) == seed_runs.family_size(rest, g) for g in rest if g.centre is not None)
    assert seed_runs.family_size(gates, mine[0]) == 3


class _Empty:
    def execute(self, sql):
        pass

    def fetchall(self):
        return [(1, 24.0)]


def test_a_world_missing_a_year_is_an_error():
    with pytest.raises(RuntimeError, match="every window year"):
        ct.measure(_Empty())
