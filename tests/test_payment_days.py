"""tests/payment_days.py on planted payments, and the seeders' own day against it."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import payment_days as pd  # noqa: E402
import realism_bundle  # noqa: E402
from seed_config import WINDOW_END  # noqa: E402

DAYS = pd.terms(realism_bundle.load())
IDS = {v: k for k, v in pd.ACCOUNTS.items()}
DAY = timedelta(days=1)


def world():
    """Three accounts, each month's two shipments of unequal dollars; the last months are due past the window."""
    months = {}
    for i, name in enumerate(("Walmart", "UNFI", "Kroger")):
        for mo in range(1, 13):
            first = date(2025, mo, 1)
            months[IDS[name], first] = [(first + 6 * DAY, Fraction(1000 + 100 * i + mo)), (first + 20 * DAY, Fraction(3000))]
    paid = [(a, pd.due(rows, DAYS[pd.ACCOUNTS[a]])[0], sum(v for _, v in rows)) for (a, _m), rows in months.items()]
    return {"months": months, "payments": [p for p in paid if p[1] <= WINDOW_END]}


def test_an_honest_world_passes_with_some_months_unpaid():
    w = world()
    assert pd.problems(w, DAYS) == []
    assert {(IDS["Walmart"], date(2025, 12, 1)), (IDS["Kroger"], date(2025, 12, 1))} <= pd.unpaid(w, DAYS)
    for a, (got, held) in pd.built(w, DAYS).items():
        assert abs(got - DAYS[pd.ACCOUNTS[a]]) <= 0.5 and not held


def swap(w, new, i=0):
    return {**w, "payments": [new if n == i else p for n, p in enumerate(w["payments"])]}


def test_each_planted_fault_is_caught():
    w = world()
    (a, d, v), rest = w["payments"][0], w["payments"][1:]
    rows = next(r for (b, _), r in w["months"].items() if b == a)
    other = pd.due(rows, DAYS["UNFI"])[0]
    late = next(((b, m), r) for (b, m), r in w["months"].items() if (b, m) in pd.unpaid(w, DAYS))
    after = (late[0][0], pd.due(late[1], DAYS[pd.ACCOUNTS[late[0][0]]])[0], sum(x for _, x in late[1]))
    faults = {"a day late": swap(w, (a, d + DAY, v)), "a day early": swap(w, (a, d - DAY, v)),
              "before its last shipment": swap(w, (a, rows[-1][0] - DAY, v)), "on another account's days": swap(w, (a, other, v)),
              "a due month with no payment": {**w, "payments": rest},
              "written past the window": {**w, "payments": [*w["payments"], after]},
              "an unpaid month moved back to the window's end": {**w, "payments": [*w["payments"], (after[0], WINDOW_END, after[2])]},
              "paid twice": {**w, "payments": [*w["payments"], w["payments"][0]]}, "a cent short": swap(w, (a, d, v - Fraction(1, 100)))}
    assert [name for name, x in faults.items() if not pd.problems(x, DAYS)] == []
    assert pd.problems({"months": {}, "payments": []}, DAYS)


def test_a_payment_waits_for_its_months_last_shipment():
    first = date(2025, 3, 1)
    rows = [(first, Fraction(10_000)), (first + 60 * DAY, Fraction(1))]
    assert pd.due(rows, DAYS["UNFI"]) == (first + 60 * DAY, True)


def test_the_seeders_day_is_this_one():
    import seed_payment_days
    for (a, _m), rows in world()["months"].items():
        cents = [(d, int(v * 100)) for d, v in rows]
        assert seed_payment_days.pay_day(cents, DAYS[pd.ACCOUNTS[a]]) == pd.due(rows, DAYS[pd.ACCOUNTS[a]])
    half = [(date(2025, 3, 1), 1), (date(2025, 3, 2), 1)]
    assert seed_payment_days.pay_day(half, 30)[0] == date(2025, 4, 1) == pd.due([(d, Fraction(v)) for d, v in half], 30)[0]


def test_an_account_month_that_shipped_nothing_or_is_due_late_writes_no_payment():
    """generate_remittances, both channels: ids keep their place, so a payment left out renames no other."""
    import seed_distributor
    import seed_retailer
    for module, account in ((seed_retailer, "RET-WALMART"), (seed_distributor, "DIST-UNFI")):
        orders = [(f"O{mo}", account, f"PO{mo}", f"2025-{mo:02d}-03") for mo in range(1, 13)]
        shipped = {f"O{mo}": f"2025-{mo:02d}-10" for mo in range(1, 13) if mo != 2}
        billed = {o: 1000.0 for o in shipped}
        rows, order_map, meta = module.generate_remittances(orders, billed, shipped)
        days = DAYS[pd.ACCOUNTS[account]]
        want = [mo for mo in range(1, 13) if mo != 2 and date(2025, mo, 10) + days * DAY <= WINDOW_END]
        assert [int(r[0].split("-")[1]) for r in rows] == want and set(order_map) == {f"O{mo}" for mo in want}
        assert [r[2] for r in rows] == [str(date(2025, mo, 10) + days * DAY) for mo in want] and set(meta) == {r[0] for r in rows}


def test_a_charge_on_an_order_not_paid_yet_names_no_payment_and_stops_nothing(monkeypatch):
    """Both seeders run whole, with the trade claims and the over-settlement on. Planted: a claim due after every payment, and a slotting
    deduction off an unpaid order. An unpaid order's deduction names no payment, its claim and its slotting are not written."""
    import po_world
    import seed_over_settlement
    import seed_submissions
    import seed_trade_claims as tc
    accounts = {"retailer": ("RET-WALMART", "RET-KROGER"), "distributor": ("DIST-UNFI", "DIST-KEHE")}
    plan = lambda _cur, ch, *_: [tc.Claim(f"{when}-{a}", a, "S", day, amount) for a in accounts[ch]  # noqa: E731
                                 for when, day, amount in (("early", date(2024, 6, 3), 11.11), ("late", WINDOW_END + DAY, 22.22))]
    real, moved = seed_submissions.deductions, {}

    def slotting(rows, orders, taken):
        out = real(rows, orders, taken)
        last = max(o for o in orders if o[2] == rows[out[0][4]][1])[1]
        moved.update(order=last, row=out[0][4], of=len(out))
        return [(last, *out[0][1:]), *out[1:]]
    monkeypatch.setattr(tc, "CLAIMS_ON", True)
    monkeypatch.setattr(seed_over_settlement, "OVERSETTLE_ON", True)
    monkeypatch.setattr(tc, "plan", plan)
    monkeypatch.setattr(seed_submissions, "deductions", slotting)
    world = po_world.build(monkeypatch)
    for ch in ("retailer", "distributor"):
        paid = {r["remittance_id"]: r for r in world[f"raw.{ch}_remittances"]}
        rows = world[f"raw.{ch}_deductions"]
        late = {c["item"] for c in world["truth.payment_carries"] if c["kind"] == "deduction"}       # raised against a payment, so its order is paid
        assert all(d["deduction_date"] <= paid[d["remittance_id"]]["received_date"] for d in rows if d["remittance_id"]), "no payment nets what came after it"
        open_ = {d["order_id"] for d in rows if d["remittance_id"] is None and d["deduction_id"] not in late}
        days = {o["order_id"]: o["po_date"] for o in world[f"raw.{ch}_orders"]}
        assert open_ and min(days[o] for o in open_) >= "2025-09-01", "an unpaid order carries a deduction, and it is a late one"
        assert open_ & {c["order_id"] for c in world[f"raw.{ch}_chargebacks"]}, "and one of them a fine"
        assert not open_ & {d["order_id"] for d in rows if d["remittance_id"] or d["deduction_id"] in late}, "an order is paid or it is not"
        assert {d["remittance_id"] for d in rows} - {None} <= set(paid)
        claims = [d for d in rows if d["deduction_type"] == tc.KIND]
        assert sorted(float(d["amount"]) for d in claims) == [11.11, 11.11]
        assert all(paid[d["remittance_id"]]["received_date"] == d["deduction_date"] for d in claims)
    slots = [d for d in world["raw.retailer_deductions"] if d["deduction_type"] == "slotting"]
    assert len(slots) == moved["of"] - 1 and moved["order"] not in {d["order_id"] for d in slots}
    cost = world["raw.placement_costs"][moved["row"]]
    assert cost["deduction_id"] is None
