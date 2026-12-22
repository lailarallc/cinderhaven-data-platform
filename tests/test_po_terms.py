"""tests/po_terms.py's A5.12 level gates: each leg can pass, each can fail, and they widen no other gate."""
from __future__ import annotations

import pytest

import po_terms as pt
import realism_bundle
import seed_runs

CENTRES = pt.centres(realism_bundle.load())
SEEDS = range(6)
SPREAD = (-0.10, 0.10, -0.05, 0.05, -0.02, 0.02)  # contract: not a registry value -- made-up seeds about their mean


def _verdicts(share: float, only=None) -> dict:
    """Six made-up seeds at `share` of A5.12 on `only`, or every leg, and at A5.12 on the rest."""
    gates = [seed_runs.Gate(k, "mean", lambda s, k=k, c=c: seed_runs.Outcome(
        True, c * (share if only in (None, k) else 1) * (1 + SPREAD[s])), centre=c, family=pt.FAMILY) for k, c in CENTRES.items()]
    return seed_runs.run(list(SEEDS), lambda s: None, gates).verdicts


def test_a_world_at_a512_passes_every_leg():
    assert all(v["passed"] and v["family_k"] == len(CENTRES) for v in _verdicts(1.0).values())


@pytest.mark.parametrize("leg", CENTRES)
@pytest.mark.parametrize("share", (0.5, 1.5))  # contract: not a registry value -- half of A5.12, and half as much again
def test_each_leg_fails_alone_when_it_alone_is_off(leg, share):
    assert [k for k, v in _verdicts(share, leg).items() if not v["passed"]] == [leg]


def test_the_centres_are_a512s_endpoints_and_their_midpoint_but_for_the_retailers_y2():
    first, last, stated = (realism_bundle.load().constant("group10_floors", k) for k in ("A512_Y1", "A512_Y3", "A512_Y2_RR"))
    for term, k in pt.TERMS.items():
        middle = stated if term == "retailer_reduction" else float(first[k] + last[k]) / 2
        assert [CENTRES[pt.name(term, y)] for y in pt.YEARS] == [
            float(first[k]), pytest.approx(float(middle)), float(last[k])]


def test_the_run_judges_them_as_a_family_of_their_own():
    gates = seed_runs._platform_gates()
    mine = {g.name: g for g in gates if g.family == pt.FAMILY}
    assert {k: g.centre for k, g in mine.items()} == CENTRES
    rest = [g for g in gates if not g.family]
    assert all(seed_runs.family_size(gates, g) == seed_runs.family_size(rest, g) for g in rest if g.centre is not None)
    assert {seed_runs.family_size(gates, g) for g in mine.values()} == {len(CENTRES)}


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql):
        pass

    def fetchall(self):
        return self.rows


def test_a_year_with_no_orders_is_an_error():
    with pytest.raises(RuntimeError, match="every term and year"):
        pt.measure(_Cursor([(1, 3, 2, 1), (2, 3, 2, 1)]))
    assert pt.measure(_Cursor([(y, 3, 2, 1) for y in (1, 2, 3, 4)]))[pt.name("retailer_increase", 3)] == 1.0
