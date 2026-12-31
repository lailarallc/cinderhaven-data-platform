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


def test_a_load_that_goes_back_is_never_sold_and_a_kept_case_is():
    """10 ordered. With 6 more that go back the clubs run out at 10; with 6 more that they keep they do not. The check on raw agrees with the step."""
    import r7_ledger_check as r7
    wanted = rows((W1, {"x": 6}), (W2, {"x": 8}))
    line = [("A", W1, "O", 16)]
    assert cs.landed(line, lambda order, sku: {("O", "A"): 6}[order, sku]) == [("A", W1, 10)]
    assert cs.sold(wanted, cs.landed(line, lambda *_: 6)) == {("A", W2, "x"): 4}
    assert cs.sold(wanted, cs.landed(line, lambda *_: 0)) == {}
    sales, lost = {("A", W1, "x"): 6, ("A", W2, "x"): 4}, [("A", W2, "x", 8, 4)]
    assert r7.club_problems(sales, [("A", W1, 10)], lost) == []
    assert r7.club_problems(sales, [("A", W1, 16)], lost), "goods that went back counted as stock"


def test_the_check_takes_off_what_came_back_and_a_load_still_on_its_way():
    import r7_ledger_check as r7
    from seed_config import ALL_PRODUCTS
    sku, pack = ALL_PRODUCTS[0]["sku"], ALL_PRODUCTS[0]["case_pack_qty"]
    line = lambda over, back, back_on=W2, small=False: r7.club_arrivals([(sku, W1, W1, 100 + over, over, back)], lambda *_: back_on, small)[0][2]  # noqa: E731
    assert line(0, 0) == line(5 * pack, 5 * pack) == line(5 * pack, 0) == line(pack, pack) == 100
    assert line(pack, 0) == line(pack, 0, small=True) == 100 + pack, "one case over with nothing back, and its day past, is kept"


def test_a_load_cut_to_a_case_and_still_out_at_the_windows_end_may_be_read_either_way():
    """U10, 2026-12-26. Raw cannot tell it from a case kept. Before its day it can: a load that was due and is not back was kept."""
    from datetime import timedelta

    import r7_ledger_check as r7
    from seed_config import ALL_PRODUCTS, WINDOW_END
    sku, pack = ALL_PRODUCTS[0]["sku"], ALL_PRODUCTS[0]["case_pack_qty"]
    line = lambda over, due, small: r7.club_arrivals([(sku, W1, W1, 100 + over, over, 0)], lambda *_: due, small)[0][2]  # noqa: E731
    after = WINDOW_END + timedelta(days=1)
    assert (line(pack, after, False), line(pack, after, True)) == (100 + pack, 100)
    assert line(pack, WINDOW_END, True) == 100 + pack, "due inside the window and not back"
    assert line(0, after, True) == line(3 * pack, after, False) == 100


def test_what_is_refused_is_what_was_sent_and_not_kept(monkeypatch):
    from types import SimpleNamespace

    import seed_over_ship as so
    monkeypatch.setattr(so, "active", lambda: True)
    monkeypatch.setattr(so, "_SETTLED", ([], SimpleNamespace(sent={("O", "A"): 60, ("K", "A"): 12}, kept={("K", "A"): 12})))
    assert (so.refused("O", "A"), so.refused("K", "A"), so.refused("N", "A")) == (60, 0, 0)
    monkeypatch.setattr(so, "active", lambda: False)
    assert so.refused("O", "A") == 0
