"""The gather's fulfilment keys count no unit shipped over (A5.11; ruling 20261225-0900): on the built world, rolled back."""
from __future__ import annotations

import pytest

import gather_reads

pytestmark = pytest.mark.db
CAPS = {"SUM(least(units_shipped, units_ordered)) us": "SUM(units_shipped) us", "SUM(least(units_received, units_ordered)) ur": "SUM(units_received) ur"}
#: At any retailer: a line short with another line beside it that is whole, sent and received over by what the first is short
OVER = """WITH short AS (SELECT DISTINCT ON (shipment_id) shipment_id, sku, units_ordered - units_shipped AS n FROM public_marts.fct_retailer_shipment_lines
        WHERE units_shipped < units_ordered ORDER BY shipment_id, sku),
    beside AS (SELECT DISTINCT ON (l.shipment_id) l.shipment_id, l.sku, s.n FROM public_marts.fct_retailer_shipment_lines l JOIN short s USING (shipment_id)
        WHERE l.units_shipped = l.units_ordered AND l.units_ordered > 0 ORDER BY l.shipment_id, l.sku)
    UPDATE public_marts.{table} t SET {column} = {column} + beside.n FROM beside WHERE t.shipment_id = beside.shipment_id AND t.sku = beside.sku"""


def fulfilment(cur, capped: bool = True) -> dict:
    [sql] = [s for s in gather_reads.statements() if "fulfillment.fill_rate_internal_pct" in s]
    for cap, sums in CAPS.items():
        assert sql.count(cap) == 1
        sql = sql if capped else sql.replace(cap, sums)
    cur.execute(sql)
    return dict(r[0].split("|") for r in cur.fetchall() if r[0].startswith("fulfillment."))


OVER_TAKEN_OFF = ("UPDATE public_marts.fct_retailer_receipt_lines SET units_received = units_ordered WHERE units_received > units_ordered",
                  "UPDATE public_marts.fct_retailer_shipment_lines SET units_shipped = units_ordered WHERE units_shipped > units_ordered")


def moved_by_units_over(cur, capped: bool = True) -> bool:
    """Whether the gather's keys on the world in hand are not the ones it has once every unit over is taken off its line and none is capped. It takes them off."""
    as_built = fulfilment(cur, capped)
    for sql in OVER_TAKEN_OFF:
        cur.execute(sql)
    return as_built != fulfilment(cur, capped=False)


def test_the_units_over_in_the_built_world_move_no_fulfilment_key(db):
    """Until 2026-12-26 this was test_the_cap_moves_no_key_while_nothing_ships_over; loads ship over now (ruling 20261227-0100). Rolled back."""
    try:
        with db.cursor() as cur:
            assert not moved_by_units_over(cur), "a key moved: units over are counted somewhere"
    finally:
        db.rollback()


def test_a_gather_without_the_cap_is_found_on_a_world_with_a_load(db):
    try:
        with db.cursor() as cur:
            for table, column in (("fct_retailer_receipt_lines", "units_received"), ("fct_retailer_shipment_lines", "units_shipped")):
                cur.execute(OVER.format(table=table, column=column))
            assert moved_by_units_over(cur, capped=False), "the cap can be taken out and nothing says so"
    finally:
        db.rollback()


def test_units_over_on_one_line_hide_no_short_on_another(db):
    try:
        with db.cursor() as cur:
            before = fulfilment(cur)
            for table, column in (("fct_retailer_receipt_lines", "units_received"), ("fct_retailer_shipment_lines", "units_shipped")):       # the shorts are read off
                cur.execute(OVER.format(table=table, column=column))                                                                          # the second, so it goes last
                assert cur.rowcount, "no load has a short line beside a whole one"
            assert fulfilment(cur) == before, "units over moved a key"
            assert fulfilment(cur, capped=False)["fulfillment.fill_rate_internal_pct.full_corpus"] != before["fulfillment.fill_rate_internal_pct.full_corpus"]
    finally:
        db.rollback()
