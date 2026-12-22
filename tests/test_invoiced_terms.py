"""tests/invoiced_terms.py's gates: A1.01's wholesale level by year, each leg can pass and fail, and no other gate widens."""
from __future__ import annotations

import pytest

import invoiced_terms as it
import realism_bundle
import seed_runs

B = realism_bundle.load()
CENTRES = it.centres(B)
SEEDS = range(6)
SPREAD = (-0.04, 0.04, -0.02, 0.02, -0.01, 0.01)  # contract: not a registry value -- made-up seeds about their mean, $M


def _verdicts(shift: float, only=None) -> dict:
    """Six made-up seeds `shift` $M off the centre on `only`, or every leg, and at the centre on the rest."""
    gates = [seed_runs.Gate(k, "mean", lambda s, k=k, c=c: seed_runs.Outcome(
        True, c + (shift if only in (None, k) else 0) + SPREAD[s]), centre=c, family=it.FAMILY) for k, c in CENTRES.items()]
    return seed_runs.run(list(SEEDS), lambda s: None, gates).verdicts


def test_a_world_on_the_ladder_passes_every_year():
    assert all(v["passed"] and v["family_k"] == len(CENTRES) for v in _verdicts(0.0).values())


@pytest.mark.parametrize("leg", CENTRES)
@pytest.mark.parametrize("shift", (-0.25, 0.25))  # contract: not a registry value -- a quarter of a $M
def test_each_year_fails_alone_when_it_alone_is_off_the_ladder(leg, shift):
    assert [k for k, v in _verdicts(shift, leg).items() if not v["passed"]] == [leg]


def test_the_centre_is_a1_01s_ladder_less_direct_to_consumer():
    g9 = lambda n: B.constant("group9_ledger", n)  # noqa: E731
    want = [g9("GROSS")[t] * (1 - g9("S_DTC")) for t in range(3)]   # A5.38's shares sum to the whole of wholesale
    assert [CENTRES[it.name(y)] for y in it.YEARS] == pytest.approx(want)


def test_the_run_judges_them_as_a_family_of_their_own_and_no_existing_familys_size_moves():
    gates = seed_runs._platform_gates()
    mine = {g.name: g for g in gates if g.family == it.FAMILY}
    assert {k: g.centre for k, g in mine.items()} == CENTRES
    rest = [g for g in gates if g.family != it.FAMILY]
    assert all(seed_runs.family_size(gates, g) == seed_runs.family_size(rest, g) for g in rest if g.centre is not None)
    assert {seed_runs.family_size(gates, g) for g in mine.values()} == {len(CENTRES)}


def test_it_reads_shipped_lines_on_every_wholesale_channel_and_never_an_orders_total():
    assert "total_value" not in it.SQL
    assert all(f"raw.{ch}_shipment_lines" in it.SQL for ch in it.WHOLESALE)


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql, args=None):
        pass

    def fetchall(self):
        return self.rows


def test_a_year_with_no_reading_is_an_error():
    with pytest.raises(RuntimeError, match="every year"):
        it.measure(_Cursor([(1, 20.0), (2, 30.0)]))
    got = it.measure(_Cursor([(y, 10.0 * y) for y in (1, 2, 3, 4)]))
    assert got == {it.name(y): 10.0 * y for y in it.YEARS}
