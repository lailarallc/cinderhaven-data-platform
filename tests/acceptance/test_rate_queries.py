"""Slotting stays out of A4.01's and A4.14's rates (plan U7, U18 Q5). PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import rate_queries as rq

ROWS = [("short_ship", 30.0), ("promo_billback", 14.0)]


@pytest.fixture(scope="module")
def a405():
    import realism_bundle
    return frozenset(realism_bundle.load().constant("group10_floors", "A405_SHARE"))


def test_neither_rate_counts_slotting(a405):
    assert not rq.slotting_counted(rq.deduction_rate, ROWS, 100.0, a405)
    assert not rq.slotting_counted(rq.trade_rate, ROWS, 100.0, rq.TRADE_TYPES)


def test_a_query_that_counts_slotting_is_caught(a405):
    assert rq.slotting_counted(rq.deduction_rate, ROWS, 100.0, a405 | {"slotting"})
    assert rq.slotting_counted(rq.trade_rate, ROWS, 100.0, rq.TRADE_TYPES | {"slotting"})


def test_the_rates_never_share_a_type(a405):
    assert not a405 & rq.TRADE_TYPES


# ---------------------------------------------------------------- the harness's own rows
def _rates(db, a405):
    rows, gross = rq.read_rows(db), rq.read_gross(db)
    return rq.deduction_rate(rows, gross, a405), rq.trade_rate(rows, gross)


def _plant_slotting(db, table):
    """A copy of one real deduction, retyped as slotting, at $1M. The test's transaction is rolled back after it."""
    with db.cursor() as cur:
        cur.execute(f"CREATE TEMP TABLE planted ON COMMIT DROP AS SELECT * FROM raw.{table} "
                    "WHERE deduction_date BETWEEN %s AND %s ORDER BY deduction_id LIMIT 1", rq.WINDOW)
        cur.execute("UPDATE planted SET deduction_id = 'PLANTED', deduction_type = 'slotting', amount = 1000000")
        cur.execute(f"INSERT INTO raw.{table} SELECT * FROM planted")
        assert cur.rowcount > 0


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_real_rows_hold_slotting_and_neither_rate_counts_it(db, a405):
    rows, gross = rq.read_rows(db), rq.read_gross(db)
    without = [(t, v) for t, v in rows if t != "slotting"]
    assert len(without) < len(rows), "no slotting row: the check would pass on nothing"
    for rate, types in ((rq.deduction_rate, a405), (rq.trade_rate, rq.TRADE_TYPES)):
        assert rate(rows, gross, types) > 0, "the rate counts no row of this world"
        assert rate(rows, gross, types) == rate(without, gross, types)
        # the same real rows through a query that counts slotting: the line above catches it
        assert rate(rows, gross, types | {"slotting"}) != rate(without, gross, types)


@pytest.mark.db
@pytest.mark.world("pre_injection")
@pytest.mark.parametrize("table", ["retailer_deductions", "distributor_deductions"])
def test_a_slotting_row_planted_in_the_table_moves_neither_rate(db, a405, table):
    before, n = _rates(db, a405), len(rq.read_rows(db))
    _plant_slotting(db, table)
    rows, gross = rq.read_rows(db), rq.read_gross(db)
    assert len(rows) > n, "the planted row was not read"
    assert _rates(db, a405) == before
    # and through a query that counts slotting the rate does move
    assert rq.deduction_rate(rows, gross, a405 | {"slotting"}) > before[0]
    assert rq.trade_rate(rows, gross, rq.TRADE_TYPES | {"slotting"}) > before[1]


# ---------------------------------------------------------------- A4.01 on the built world: read here, judged on the average of the datasets
# (owner, 2026-12-30: the row says so; seed_runs.py's a401_deduction_rate gates, held by tests/test_a401_level.py)
@pytest.mark.db
@pytest.mark.world("final")
def test_the_operational_deduction_rate_is_read_in_every_window_year(db):
    """A year with no gross, no deduction of the row's types, or a reason nobody mapped is an error here, in each dataset. The level is not this test's."""
    assert len(rq.a401_measure(db)) == len(rq.a401_bands(_opded())), "a window year of A4.01 was not read"


@pytest.mark.db
@pytest.mark.world("final")
def test_deductions_written_twice_move_every_years_rate_by_more_than_the_room(db):
    """The planted error, on this dataset's own rows: every retailer deduction at twice its dollars. Rolled back after the test."""
    before = rq.a401_measure(db)
    with db.cursor() as cur:
        cur.execute("UPDATE raw.retailer_deductions SET amount = 2 * amount")
    after = rq.a401_measure(db)
    small = [k for k in before if not after[k] - before[k] > rq.PCT * rq.ROOM]
    assert not small, f"the planted error moves these by no more than the room: {small}"


def _opded():
    import realism_bundle
    return realism_bundle.load().constant("group10_floors", "OPDED")
