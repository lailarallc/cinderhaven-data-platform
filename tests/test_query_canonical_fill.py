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
