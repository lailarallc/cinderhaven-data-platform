"""tests/freight_line.py: A9.01's freight line reads the hauls back, and nothing moves while nothing ships over."""
from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import freight_line as f  # noqa: E402
import realism_bundle  # noqa: E402
import seed_over_ship  # noqa: E402

PRINTED = ("group9_ledger", "A9.01", "A9.01 outbound freight")


class Raw:
    """raw.wholesale_returns' rows in hand, made up: (day received, freight)."""

    def __init__(self, *rows):
        self.rows, self.asked = rows, []

    def execute(self, sql):
        self.asked.append(sql)

    def fetchall(self):
        return list(self.rows)


def problems(line, bundle, rows) -> list[int]:
    """The years `line` misses the registry's freight and the made-up hauls of `rows` by a cent or more."""
    want = f.outbound(bundle)
    for day, freight in rows:
        if day.year in f.YEARS:
            want[f.YEARS.index(day.year)] += float(freight)
    return [y for y, a, w in zip(f.YEARS, line(bundle, Raw(*rows)), want, strict=True) if abs(a - w) > 0.005]


def test_with_the_switch_off_the_line_is_the_registrys_to_the_last_digit():
    b = realism_bundle.load()
    assert seed_over_ship.ON is False
    assert f.freight_line(b, Raw()) == f.outbound(b) == [x * f.MILLION for x in b.printed(*PRINTED)]


HAULS = ((date(2023, 5, 2), Decimal("31.31")), (date(2025, 1, 3), Decimal("10.10")), (date(2025, 12, 31), Decimal("0.05")), (date(2026, 1, 2), Decimal("99.00")))


def test_a_haul_back_is_in_the_year_the_goods_came_and_2026s_in_none():
    assert f.hauled_back(Raw(*HAULS)) == [31.31, 0.0, 10.15]
    assert problems(f.freight_line, realism_bundle.load(), HAULS) == []


def test_a_line_that_does_not_read_the_table_is_found():
    assert problems(lambda b, _cur: f.outbound(b), realism_bundle.load(), HAULS) == [2023, 2025]


@pytest.mark.db
def test_the_built_worlds_line_is_the_registrys_while_nothing_ships_over(db):
    b = realism_bundle.load()
    with db.cursor() as cur:
        same = f.freight_line(b, cur) == f.outbound(b)
    assert same or seed_over_ship.ON, "freight moved with the over-ship switch off"
