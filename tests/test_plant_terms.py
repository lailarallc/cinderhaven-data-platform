"""tests/plant_terms.py's gates: each leg can pass, each can fail, and they widen no other gate."""
from __future__ import annotations

import pytest

import plant_terms as pl
import realism_bundle
import seed_runs

CENTRES = pl.centres(realism_bundle.load())
SEEDS = range(6)
SPREAD = (-0.04, 0.04, -0.02, 0.02, -0.01, 0.01)  # contract: not a registry value -- made-up seeds about their mean


def _verdicts(shift: float, only=None) -> dict:
    """Six made-up seeds `shift` points off the row on `only`, or every leg, and at the row on the rest."""
    gates = [seed_runs.Gate(k, "mean", lambda s, k=k, c=c: seed_runs.Outcome(
        True, c + (shift if only in (None, k) else 0) + SPREAD[s]), centre=c, family=pl.FAMILY) for k, c in CENTRES.items()]
    return seed_runs.run(list(SEEDS), lambda s: None, gates).verdicts


def test_a_world_on_the_rows_passes_every_leg():
    assert all(v["passed"] and v["family_k"] == len(CENTRES) for v in _verdicts(0.0).values())


@pytest.mark.parametrize("leg", CENTRES)
@pytest.mark.parametrize("shift", (-0.5, 0.5))  # contract: not a registry value -- half a point, A5.21's own step
def test_each_leg_fails_alone_when_it_alone_is_half_a_point_off(leg, shift):
    assert [k for k, v in _verdicts(shift, leg).items() if not v["passed"]] == [leg]


def test_the_centres_are_the_rows():
    b = realism_bundle.load()
    g = lambda k: b.constant("group10_floors", k)  # noqa: E731
    assert [CENTRES[pl.name("a521_stockout", y)] for y in pl.YEARS] == pytest.approx([100 * x for x in g("STOCKOUT")])
    assert [CENTRES[pl.name("a511_internal_fill", y)] for y in pl.YEARS] == list(g("A511_INTERNAL"))
    ff = [CENTRES[pl.name("a512_fill_failure", y)] for y in pl.YEARS]
    assert ff == [float(g("A512_Y1")["ff"]), pytest.approx((g("A512_Y1")["ff"] + g("A512_Y3")["ff"]) / 2),
                  float(g("A512_Y3")["ff"])]


def test_the_run_judges_them_as_a_family_of_their_own():
    gates = seed_runs._platform_gates()
    mine = {g.name: g for g in gates if g.family == pl.FAMILY}
    assert {k: g.centre for k, g in mine.items()} == CENTRES
    rest = [g for g in gates if g.family != pl.FAMILY]
    assert all(seed_runs.family_size(gates, g) == seed_runs.family_size(rest, g) for g in rest if g.centre is not None)
    assert {seed_runs.family_size(gates, g) for g in mine.values()} == {len(CENTRES)}


class _Cursor:
    def __init__(self, *answers):
        self.answers, self.rows = list(answers), []

    def execute(self, sql, args=None):
        self.rows = self.answers.pop(0)

    def fetchall(self):
        return self.rows


def test_a_year_with_no_reading_is_an_error():
    with pytest.raises(RuntimeError, match="every term and year"):
        pl.measure(_Cursor([(1, 4.0), (2, 5.0), (3, 6.0)], [(1, 3.5, 96.0), (2, 4.5, 95.0)]))
    got = pl.measure(_Cursor([(y, 4.0) for y in (1, 2, 3, 4)], [(y, 3.5, 96.0) for y in (1, 2, 3)]))
    assert got[pl.name("a511_internal_fill", 3)] == 96.0 and len(got) == 9


def test_a_size_is_counted_only_while_the_catalogue_holds_it():
    """A gone size's sold-out shelf is no stockout: the measure is passed every discontinued size and its first day."""
    from seed_config import DISCONTINUED
    seen = []

    class Seen(_Cursor):
        def execute(self, sql, args=None):
            seen.append((sql, args))
            super().execute(sql)
    pl.measure(Seen([(y, 4.0) for y in (1, 2, 3)], [(y, 3.5, 96.0) for y in (1, 2, 3)]))
    sql, args = seen[0]
    assert "snapshot_date < g.gone" in sql and dict(zip(*args)) == DISCONTINUED and DISCONTINUED
