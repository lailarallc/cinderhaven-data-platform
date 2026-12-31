"""scripts/query_canonical.py's two fill rates: units shipped over fill no other line's short (U11). No database: its own SQL, on sqlite."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parents[1] / "scripts" / "query_canonical.py").read_text(encoding="utf-8")
CHANNELS = ("retailer", "distributor")


def fill(script: str, channel: str, lines) -> float:
    """What `script`'s fill query answers for a channel on `lines`, (ordered, shipped)."""
    [sql] = [q for q in ("".join(re.findall(r'"([^"]*)"', call)) for call in re.findall(r"cur\.execute\(((?:\s*\"[^\"]*\")+)\)", script))
             if "/ SUM(units_ordered)" in q and f"raw.{channel}_shipment_lines" in q]
    db = sqlite3.connect(":memory:")
    db.create_function("least", 2, min)
    db.execute("ATTACH ':memory:' AS raw")
    db.execute(f"CREATE TABLE raw.{channel}_shipment_lines (units_ordered, units_shipped)")
    db.executemany(f"INSERT INTO raw.{channel}_shipment_lines VALUES (?, ?)", lines)
    return db.execute(sql.replace("::float", " * 1.0")).fetchone()[0]


@pytest.mark.parametrize("channel", CHANNELS)
def test_a_line_shipped_over_hides_no_other_lines_short(channel):
    assert fill(SCRIPT, channel, [(100, 80), (100, 220)]) == 0.9


@pytest.mark.parametrize("channel", CHANNELS)
def test_nothing_moves_while_no_line_ships_over(channel):
    old, lines = SCRIPT.replace("least(units_shipped, units_ordered)", "units_shipped"), [(100, 80), (100, 100), (60, 0)]
    assert old != SCRIPT and fill(SCRIPT, channel, lines) == fill(old, channel, lines)


@pytest.mark.parametrize("channel", CHANNELS)
def test_a_fill_that_counts_every_unit_shipped_is_found(channel):
    old = SCRIPT.replace("least(units_shipped, units_ordered)", "units_shipped")
    assert fill(old, channel, [(100, 80), (100, 220)]) == 1.5


def cross_priced(script: str) -> bool:
    """Whether `script` prices a shipment's units at an order's lines, which counts them once for every size on the order."""
    return re.search(r"units_shipped\s*\*\s*\w+\.unit_price", script) is not None


def test_shipped_dollars_are_the_invoiced_lines():
    """Two sizes on one order, 10 at $2 and 30 at $5: $170 shipped. The old query gave the shipment's 40 units each price, $280."""
    assert not cross_priced(SCRIPT) and "SUM(invoiced_value) FROM public_intermediate.int_invoiced_lines" in SCRIPT
    old = "SELECT SUM(s.units_shipped * ol.unit_price) FROM raw.retailer_shipments s JOIN raw.retailer_order_lines ol ON s.order_id = ol.order_id"
    assert cross_priced(SCRIPT + old)
    db = sqlite3.connect(":memory:")
    db.execute("ATTACH ':memory:' AS raw")
    db.executescript("""CREATE TABLE raw.retailer_shipments (order_id, units_shipped); CREATE TABLE raw.retailer_order_lines (order_id, unit_price);
        INSERT INTO raw.retailer_shipments VALUES (1, 40); INSERT INTO raw.retailer_order_lines VALUES (1, 2), (1, 5);""")
    assert db.execute(old).fetchone()[0] == 280
