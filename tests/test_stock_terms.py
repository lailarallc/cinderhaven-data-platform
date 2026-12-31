"""tests/stock_terms.py: the ledger's own stock reads as itself, and a shelf off it is read off it."""
from __future__ import annotations

import sys

import pytest

import realism_bundle
import stock_terms as st

BUNDLE = realism_bundle.load()
CENTRES = st.centres(BUNDLE)
LEDGER = sys.modules["group10_floors"]._daily()["fg"]


def test_the_ledger_read_a_week_at_a_time_is_the_ledger():
    weekly = {d: v for i, (d, v) in enumerate(sorted(LEDGER.items())) if i % 7 == 6}
    assert st.readings(weekly) == pytest.approx(CENTRES, abs=0.02)


def test_the_rows_level_is_the_ledgers_average():
    """A9.12 is the stock held, so its row is a year's mean, as the ledger's average is: a month's days at mid-month and straight
    lines between leave them a little apart. The 0.02 is the test above's, taken after the gaps were seen (0.001, 0.005 and 0.007) and
    accepted by the owner, 2026-12-29: never widened without the owner's line. The planted break is the same row on A9.21's planned days, off in every year."""
    g9 = lambda n: BUNDLE.constant("group9_ledger", n)  # noqa: E731
    row = BUNDLE.printed("group9_ledger", "A9.12", "A9.12's finished goods, the row")
    average = [CENTRES[st.name("finished_goods", y)] for y in st.YEARS]
    assert row == pytest.approx(average, abs=0.02)
    planned = [x * plan / (held - g9("DAYS_RAW_PACK")) for x, plan, held in zip(row, g9("PLAN_GOODS_DAYS"), g9("DIO"), strict=True)]
    assert all(abs(p - a) > 0.02 for p, a in zip(planned, average, strict=True))


def test_a_tenth_less_stock_is_a_tenth_less_on_every_gate():
    assert st.readings({d: 0.9 * v for d, v in LEDGER.items()}) == pytest.approx({k: 0.9 * v for k, v in CENTRES.items()})


def test_a_flat_shelf_builds_nothing():
    flat = st.readings(dict.fromkeys(LEDGER, 2.0))
    assert [flat[st.name("q4_build", y)] for y in st.YEARS] == [0, 0, 0]


def test_a_year_with_no_july_is_an_error():
    with pytest.raises(RuntimeError, match="2024"):
        st.readings({d: v for d, v in LEDGER.items() if (d.year, d.month) != (2024, 7)})
