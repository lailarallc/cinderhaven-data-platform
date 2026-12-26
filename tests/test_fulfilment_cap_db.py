"""The gather's fulfilment keys count no unit shipped over (A5.11; ruling 20261225-0900): on the built world, rolled back."""
from __future__ import annotations

import pytest

import gather_reads

pytestmark = pytest.mark.db
CAPS = {"SUM(least(units_shipped, units_ordered)) us": "SUM(units_shipped) us", "SUM(least(units_received, units_ordered)) ur": "SUM(units_received) ur"}
#: At Walmart: a line short with another line beside it that is whole, sent and received over by what the first is short
OVER = """WITH short AS (SELECT DISTINCT ON (shipment_id) shipment_id, sku, units_ordered - units_shipped AS n FROM public_marts.fct_retailer_shipment_lines
        WHERE retailer_id = 'RET-WALMART' AND units_shipped < units_ordered AND units_shipped > 0 ORDER BY shipment_id, sku),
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


def test_the_cap_moves_no_key_while_nothing_ships_over(db):
    with db.cursor() as cur:
        assert fulfilment(cur) == fulfilment(cur, capped=False), "a key moved: a line ships or is received over its order"


def test_units_over_on_one_line_hide_no_short_on_another(db):
    try:
        with db.cursor() as cur:
            before = fulfilment(cur)
            for table, column in (("fct_retailer_receipt_lines", "units_received"), ("fct_retailer_shipment_lines", "units_shipped")):       # the shorts are read off
                cur.execute(OVER.format(table=table, column=column))                                                                          # the second, so it goes last
                assert cur.rowcount, "no Walmart load has a short line beside a whole one"
            assert fulfilment(cur) == before, "units over moved a key"
            assert fulfilment(cur, capped=False)["fulfillment.fill_rate_internal_pct.full_corpus"] != before["fulfillment.fill_rate_internal_pct.full_corpus"]
    finally:
        db.rollback()
