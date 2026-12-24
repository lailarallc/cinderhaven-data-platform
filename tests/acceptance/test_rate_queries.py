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


# ---------------------------------------------------------------- A4.01's level on the built world (owner, 2026-12-21)
@pytest.mark.db
@pytest.mark.world("final")
def test_the_operational_deduction_rate_is_a4_01s_in_every_window_year(db, a405):
    """A4.01 is first-order: each window year's deductions and chargebacks over every channel's gross invoiced, within
    rate_queries.ROOM (ruling 20261223-0015)."""
    import realism_bundle
    import seed_config
    rows, gross = rq.read_by_year(db)
    row = realism_bundle.load().constant("group10_floors", "OPDED")
    gaps = rq.a401_gaps(rows, gross, row, a405, seed_config.WINDOW_START.year)
    assert not gaps, "A4.01's operational deduction rate, owed by U11: " + "; ".join(gaps)
