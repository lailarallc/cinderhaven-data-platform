"""generation/seed_payment_carry.py on made-up payments (owner queue 20261225-2345), and both seeders' payments through it."""
from __future__ import annotations

import random
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import seed_distributor  # noqa: E402
import seed_payment_carry as pc  # noqa: E402
import seed_remittance_residual  # noqa: E402
import seed_retailer  # noqa: E402
from seed_config import PRICE_ACCOUNT  # noqa: E402

DPI, KEHE, UNFI = "DIST-DPI", "DIST-KEHE", "DIST-UNFI"


def item(name, day, cents, kind="chargeback"):
    return pc.Item(day, (name,), cents, kind, (name,))


def pay(rem, received, room, account=UNFI):
    return pc.Payment(received, rem, account, room)


def said(found):
    return [(c.item.row[0], c.raised, c.taken) for c in found]


def test_what_fits_is_not_carried():
    assert pc.carries([pay("P1", "2024-01-31", 100)], {"P1": [item("a", "2024-01-01", 60), item("b", "2024-01-02", 40)]}) == []


def test_the_oldest_stay_and_what_does_not_fit_goes_whole_to_the_next():
    pays = [pay("P2", "2024-02-29", 100), pay("P1", "2024-01-31", 100), pay("K1", "2024-02-01", 999, KEHE)]
    raised = {"P1": [item("new", "2024-01-20", 50), item("old", "2024-01-02", 60), item("small", "2024-01-25", 40)], "P2": [item("own", "2024-02-02", 50)]}
    assert said(pc.carries(pays, raised)) == [("new", "P1", "P2")]


def test_an_item_is_carried_twice_when_the_next_payment_cannot_hold_it_either():
    pays = [pay(f"P{n}", f"2024-0{n}-28", room) for n, room in ((1, 10), (2, 50), (3, 80))]
    found = pc.carries(pays, {"P1": [item("big", "2024-01-01", 70)], "P2": [item("own", "2024-02-01", 45)]})
    assert said(found) == [("big", "P1", "P3")]
    assert pc.moved(found, "chargeback") == {"P1": -0.7, "P3": 0.7} and pc.moved(found, "deduction") == {}


def test_a_carried_item_is_the_older_and_puts_a_newer_one_off_in_turn():
    pays = [pay(f"P{n}", f"2024-0{n}-28", 50) for n in (1, 2, 3)]
    found = pc.carries(pays, {"P1": [item("a", "2024-01-01", 30), item("b", "2024-01-02", 30)], "P2": [item("c", "2024-02-01", 30)]})
    assert said(found) == [("b", "P1", "P2"), ("c", "P2", "P3")]


def test_the_last_payments_go_to_the_successor_and_with_none_stay_open():
    raised = {"D": [item("a", "2023-12-01", 60)], "U": [item("u", "2023-12-01", 60)]}
    pays = [pay("K0", "2023-12-31", 500, KEHE), pay("D", "2024-01-15", 10, DPI), pay("U", "2024-01-15", 10, UNFI), pay("K1", "2024-01-31", 500, KEHE)]
    assert sorted(said(pc.carries(pays, raised))) == [("a", "D", "K1"), ("u", "U", None)]
    assert said(pc.carries(pays[:3], raised)) == [("a", "D", None), ("u", "U", None)]


def test_a_claim_dated_after_a_payment_waits_for_the_first_that_arrives_on_or_after_its_day():
    pays = [pay(f"P{n}", f"2024-0{n}-28", 100) for n in (1, 2, 3)]
    raised = {"P1": [item("on time", "2024-01-28", 10), item("the day it lands", "2024-02-28", 20), item("a day later", "2024-02-29", 30), item("too late", "2024-05-01", 5)]}
    assert sorted(said(pc.carries(pays, raised))) == [("a day later", "P1", "P3"), ("the day it lands", "P1", "P2"), ("too late", "P1", None)]


def test_a_late_claim_takes_no_room_on_a_payment_it_missed_and_waits_for_the_successor_too():
    late = [pay("D", "2024-01-15", 50, DPI), pay("K1", "2024-01-31", 500, KEHE), pay("K2", "2024-02-28", 500, KEHE)]
    assert said(pc.carries(late, {"D": [item("late", "2024-02-10", 40), item("own", "2024-01-10", 50)]})) == [("late", "D", "K2")]


def test_the_successor_is_the_stores_own_tag_and_only_dpi_has_one():
    assert {a: pc.successor(a) for a in PRICE_ACCOUNT if pc.successor(a)} == {DPI: KEHE}


def test_the_order_the_rows_come_in_changes_nothing_and_no_cent_is_lost():
    rng = random.Random(7)
    pays = [pay(f"P{n:02d}", f"2024-{n:02d}-28", rng.randint(50, 400), rng.choice((DPI, KEHE, UNFI))) for n in range(1, 13)]
    raised = {p.rem_id: [item(f"{p.rem_id}{i}", f"2024-01-{rng.randint(1, 3):02d}", rng.randint(1, 200)) for i in range(5)] for p in pays}
    found = pc.carries(pays, raised)
    again = pc.carries(rng.sample(pays, len(pays)), {k: rng.sample(v, len(v)) for k, v in raised.items()})
    assert found and sorted(said(found), key=str) == sorted(said(again), key=str)
    took = {p.rem_id: sum(x.cents for x in raised[p.rem_id]) + round(100 * pc.moved(found, "chargeback").get(p.rem_id, 0)) for p in pays}
    assert all(0 <= took[p.rem_id] <= p.room for p in pays)
    assert sum(took.values()) + sum(c.item.cents for c in found if c.taken is None) == sum(x.cents for v in raised.values() for x in v)


def test_a_payment_that_cannot_hold_its_own_trade_stops_the_build():
    with pytest.raises(RuntimeError, match="P1: its trade and its residual alone"):
        pc.carries([pay("P1", "2024-01-31", -1)], {})


# ---------------------------------------------------------------- both seeders
CHANNELS = {
    "retailer": (seed_retailer, "RET-WALMART", lambda i, rem, amount, day: (f"D{i}", "RET-WALMART", f"O{i}", rem, "short_ship", None, amount, day, None, False),
                 lambda rem, day, gross: (rem, "RET-WALMART", day, "CSV", gross, 0.0, 0.0, "clear"), {"gross": 4, "net": 5, "total": 6, "trade": 8, "cb": 9, "residual": 10}),
    "distributor": (seed_distributor, UNFI, lambda i, rem, amount, day: (f"D{i}", UNFI, f"O{i}", rem, "short_ship", amount, day),
                    lambda rem, day, gross: (rem, UNFI, day, gross, 0.0, 0.0), {"gross": 3, "net": 4, "total": 5, "trade": 6, "cb": 7, "residual": 8})}


@pytest.fixture(autouse=True)
def residual_on_top(monkeypatch):
    """The residual as an amount beside the lines, so a payment holds one here; once A4.19's is on it is a part of them and finalize gives none."""
    monkeypatch.setattr(seed_remittance_residual, "RESIDUAL_ON", False)
    for module, *_ in CHANNELS.values():
        monkeypatch.setattr(module, "keyed_rng", lambda *_: SimpleNamespace(gauss=lambda *_: 0.02))


def run(channel, second_gross=5000.0, fine=0.0):
    module, account, ded, rem, at = CHANNELS[channel]
    rows = [rem("X-0001", "2024-02-10", 1000.0), rem("X-0002", "2024-03-10", second_gross)]
    meta = {"X-0001": (account, 2024, 1), "X-0002": (account, 2024, 2)}
    got = module.finalize_remittances(rows, meta, [ded(1, "X-0001", 100.0, "2024-01-05"), ded(2, "X-0001", 50.25, "2024-01-06")],
                                      [("2024-01-01", account, "late_delivery", "S", fine)])
    return [{k: row[i] for k, i in at.items()} for row in got[0]], got[3], account, module


@pytest.mark.parametrize("channel", CHANNELS)
def test_a_payment_keeps_its_trade_and_passes_on_what_does_not_fit(channel):
    (first, second), carried, account, module = run(channel, fine=950.0)
    assert [(c.item.kind, c.raised, c.taken) for c in carried] == [("chargeback", "X-0001", "X-0002")]
    key = (module.RETAILER_KEY if channel == "retailer" else module.DISTRIBUTOR_KEY)[account]
    for p in (first, second):
        assert p["trade"] == round(module.trade_rate(key, 1) * p["gross"], 2) and p["net"] >= 0
        assert p["net"] == round(p["gross"] - p["total"], 2)
    assert (first["cb"], second["cb"]) == (0.0, 950.0)
    assert first["total"] == round(150.25 + first["trade"] + first["residual"], 2)      # the residual is as it was given: on what was raised


@pytest.mark.parametrize("channel", CHANNELS)
def test_a_payment_with_room_is_what_it_was(channel):
    (first, second), carried, *_ = run(channel, fine=10.0)
    assert carried == [] and (first["cb"], second["cb"], second["residual"] > 0) == (10.0, 0.0, True)
    known = 150.25 + first["trade"] + 10.0
    assert first["residual"] == round(known * 0.02 / 0.98, 2) and first["total"] == round(known + first["residual"], 2)


def test_the_rows_name_the_payment_that_took_them_and_a_fine_goes_with_its_payment():
    rows = [(None, UNFI, "O1", "P1", "shortage", 5.0, "2024-01-05"), (None, UNFI, "O2", "P1", "shortage", 6.0, "2024-01-06"),
            (None, UNFI, "O3", "P1", "shortage", 7.0, "2024-01-07")]
    twin = [("2024-01-01", UNFI, "late_delivery", "S", 9.0) for _ in range(3)]
    twin = [tuple(list(c)) for c in twin]
    carry = lambda row, kind, taken: pc.Carry(pc.Item("2024-01-05", ("x",), 500, kind, row), "P1", taken)  # noqa: E731
    found = pc.numbered([carry(rows[1], "deduction", "P2"), carry(rows[2], "deduction", None), carry(twin[1], "chargeback", "P2"),
                         carry(twin[2], "chargeback", None)], {id(r): f"D{n}" for n, r in enumerate(rows)})
    after = pc.where_taken([(f"D{n}", *r[1:]) for n, r in enumerate(rows)], found)
    assert [(d[0], d[3]) for d in after] == [("D0", "P1"), ("D1", "P2"), ("D2", None)]
    assert [(d[:3], d[4:]) for d in after] == [((f"D{n}", *r[1:3]), r[4:]) for n, r in enumerate(rows)]
    assert pc.fines(twin, found, {"P1": (UNFI, 2024, 1), "P2": ("NEXT", 2024, 2)}) == [(UNFI, "2024-01-01", "late_delivery", 9.0),
                                                                                    ("NEXT", "2024-02-01", "late_delivery", 9.0)]
    assert pc.fines(twin, [], {}) == [(UNFI, "2024-01-01", "late_delivery", 9.0)] * 3
