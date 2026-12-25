"""tests/scored_terms.py: the row's own components give the row's score, and a miss moves it."""
from __future__ import annotations

import pytest

import realism_bundle
import scored_terms as st

BUNDLE = realism_bundle.load()
ROW = st.centres(BUNDLE)
RULES = {a: (theirs, ours) for a, theirs, ours in st.rules(BUNDLE)}


def _rows(**one):
    """One account a year: 1,000 units asked, 20 cut, 30 failed, nothing reset; `one` changes the first year."""
    base = dict(asked=1000, cuts=20, ff=30, reset=0, up=0, beyond=0)
    return [(y, "a", *({**base, **one} if y == 1 else base).values()) for y in st.YEARS]


def test_a_miss_is_every_cut_not_reset_and_every_failure():
    got = st.scores(_rows())
    assert got[st.name("a518_scored_in_full", 1)] == pytest.approx(95.0)
    assert got[st.name("a512_short_ship", 1)] == pytest.approx(5.0)


def test_a_reset_cut_leaves_both_the_miss_and_the_order():
    assert st.scores(_rows(reset=20))[st.name("a518_scored_in_full", 1)] == pytest.approx(100 * (1 - 30 / 980))


def test_units_added_or_over_shipped_come_off_the_short_ship_only():
    got = st.scores(_rows(beyond=4))
    assert got[st.name("a512_short_ship", 1)] == pytest.approx(4.6)
    assert got[st.name("a518_scored_in_full", 1)] == pytest.approx(95.0)


def test_each_account_weighs_the_units_it_asked_for():
    rows = _rows() + [(1, "b", 3000, 0, 0, 0, 0, 0)]
    assert st.scores(rows)[st.name("a518_scored_in_full", 1)] == pytest.approx((1000 * 95 + 3000 * 100) / 4000)


def test_a_year_with_no_order_is_an_error():
    with pytest.raises(RuntimeError, match="year 3"):
        st.scores(_rows()[:2])


def test_the_rules_are_a5_18s_by_account():
    assert RULES["RET-WALMART"][0] == 0.5 and RULES["RET-KROGER"][0] == 2.5      # 3 and 5 days before arrival, 2.5 in transit
    assert min(RULES["RET-COSTCO"]) > 1000                                       # nothing resets a Costco order
    assert RULES["DIST-UNFI"] == (-10**6, 3) and RULES["small"] == (-10**6, 10**6)


def test_the_rows_are_a5_11s_and_a5_12s():
    assert [round(ROW[st.name("a518_scored_in_full", y)], 1) for y in st.YEARS] == [94.6, 93.0, 91.4]
    assert [round(ROW[st.name("a512_short_ship", y)], 2) for y in (1, 3)] == [6.96, 10.15]
