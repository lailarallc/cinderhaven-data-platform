"""generation/seed_club_stock.py on made-up clubs (owner, 2026-12-26: a Costco club that runs out stops selling until stock arrives)."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_club_stock as cs  # noqa: E402

W1, W2, W3 = date(2025, 5, 3), date(2025, 5, 10), date(2025, 5, 17)


def rows(*weeks):
    return [("A", w, club, n) for w, clubs in weeks for club, n in clubs.items()]


def test_nothing_moves_while_stock_lasts():
    assert cs.sold(rows((W1, {"x": 6, "y": 4}), (W2, {"x": 5, "y": 5})), [("A", W1, 20)]) == {}


def test_a_club_that_runs_out_sells_nothing_until_stock_arrives_and_never_makes_it_up():
    wanted = rows((W1, {"x": 6, "y": 4}), (W2, {"x": 5, "y": 5}), (W3, {"x": 5, "y": 5}))
    got = cs.sold(wanted, [("A", W1, 10), ("A", W3, 50)])
    assert got == {("A", W2, "x"): 0, ("A", W2, "y"): 0}          # week 3 sells its own 10 and no more, with 50 on hand


def test_stock_that_lands_inside_a_week_sells_in_it_and_a_later_one_does_not():
    wanted = rows((W1, {"x": 4}))
    assert cs.sold(wanted, [("A", W1, 4)]) == {}
    assert cs.sold(wanted, [("A", W2, 4)]) == {("A", W1, "x"): 0}


def test_a_short_week_is_shared_in_proportion_and_sells_every_pack_there_is():
    got = cs.shared({"x": 6, "y": 3, "z": 3}, 5)
    assert sum(got.values()) == 5 and got == {"x": 3, "y": 1, "z": 1}
    for units in range(12):
        got = cs.shared({"x": 6, "y": 3, "z": 3}, units)
        assert sum(got.values()) == units and all(got[k] <= n for k, n in {"x": 6, "y": 3, "z": 3}.items())


def test_one_size_running_out_leaves_the_other_alone():
    wanted = rows((W1, {"x": 6})) + [("B", W1, "x", 6)]
    assert cs.sold(wanted, [("A", W1, 2), ("B", W1, 6)]) == {("A", W1, "x"): 2}
