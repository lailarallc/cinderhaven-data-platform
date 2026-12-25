"""A4.15's over-settlement (generation/seed_over_settlement.py) on made-up months, and on both seeders run whole with the switch on; the checks on it
(tests/trade_share.py), each with a planted fault. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import re
from datetime import date, timedelta
from fractions import Fraction

import pytest

import payment_days
import po_world
import realism_bundle
import seed_error_injection
import seed_over_settlement as so
import seed_small_accounts
import seed_trade_claims
import trade_share as ts
from seed_config import WINDOW_END
from test_trade_claims import MARTS, text

REG = ts.registry(realism_bundle.load())
DUE = 1_000_000          # contract: not a registry value -- cents a made-up month accrues


def month(m, paid, account="RET-KROGER", due=DUE, year=2024):
    return so.Month(account, year, m, due, paid)


def pay(i, day, net=10 * DUE, account="RET-KROGER"):
    return so.Payment(f"R{i}", account, day, net)


def test_it_is_off_and_its_band_and_lag_are_the_rows():
    assert so.OVERSETTLE_ON is False
    assert so.A415_EXCESS == tuple(map(int, re.search(r"(\d+)-(\d+)% above rate-card accrual", text("A4.15")).groups()))
    assert so.A430_LAG_DAYS is seed_trade_claims.A430_LAG_DAYS and REG["over mean"] == Fraction(sum(so.A415_EXCESS), 200)


def test_a_month_is_taken_once_whole_on_the_first_payment_thirty_days_after_its_own():
    own = date(2024, 2, 10)
    got, left = so.taken([month(1, own)], [pay(1, own), pay(2, own + timedelta(29)), pay(3, own + timedelta(30)), pay(4, own + timedelta(60))])
    assert list(got) == ["R3"] and left == [] and 80_000 <= got["R3"] <= 150_000


def test_the_draw_is_even_across_the_band_and_hangs_on_the_account_and_month_alone():
    drawn = [so.share(month(m, None, a, year=y)) for a in ts.ACCOUNTS for y in ts.YEARS for m in range(1, 13)]
    low, high = so.A415_EXCESS
    assert low <= min(drawn) < low + 1 and high - 1 < max(drawn) <= high
    assert abs(sum(drawn) / len(drawn) - (low + high) / 2) < 4 * (high - low) / 12 ** .5 / len(drawn) ** .5
    assert so.share(month(1, None)) == so.share(month(1, date(2024, 3, 1), due=5)) != so.share(month(2, None))


def test_two_months_can_share_a_payment_and_one_with_no_room_is_passed_over():
    own = date(2024, 2, 10)
    after = own + timedelta(40)
    both, _ = so.taken([month(1, own), month(2, own + timedelta(5))], [pay(1, after)])
    assert 160_000 <= both["R1"] <= 300_000
    got, _ = so.taken([month(1, own)], [pay(1, after, net=149_999), pay(2, after + timedelta(9), net=150_000)])
    assert list(got) == ["R2"]


def test_a_payment_dated_the_windows_last_day_is_a_payment_like_any_other():
    """No payment is moved back to that day any more (owner queue 20261224-0545), so one dated there takes the excess whose turn it is."""
    own = WINDOW_END - timedelta(40)
    got, left = so.taken([month(11, own, year=2025)], [pay(1, own), pay(2, WINDOW_END)])
    assert list(got) == ["R2"] and left == []


def test_order_by_order_the_excess_is_taken_inside_the_lag_or_never():
    own, (first, last) = date(2024, 2, 10), so.A430_LAG_DAYS
    on = lambda n: so.taken([month(1, own)], [pay(1, own), pay(2, own + timedelta(n))], last)  # noqa: E731
    assert [bool(on(n)[0]) for n in (first - 1, first, last, last + 1)] == [False, True, True, False]
    assert [len(on(n)[1]) for n in (first - 1, first, last, last + 1)] == [1, 0, 0, 1]


def test_a_month_past_the_last_payment_or_never_paid_is_left_and_never_written():
    own = date(2025, 12, 20)
    got, left = so.taken([month(11, own, year=2025), month(12, None, year=2025), month(10, own, due=0, year=2025)], [pay(1, own)])
    assert got == {} and [m.month for m in left] == [11, 12]


def test_an_orders_accrual_adds_up_to_its_months_card_and_none_is_a_cent_off():
    orders = [(f"O{i}", "A", None, f"2024-0{1 + i % 2}-10") for i in range(400)]
    billed = {f"O{i}": 0.03 + i * 1.37 for i in range(0, 400, 3)}
    got = so.accrued(orders, billed, lambda a, y: 0.1735)
    for m in (0, 1):
        mine = [f"O{i}" for i in range(400) if i % 2 == m]
        assert sum(got[o] for o in mine) == pytest.approx(round(0.1735 * round(sum(billed.get(o, 0) for o in mine), 2), 2))
        assert all(abs(got[o] - 0.1735 * billed.get(o, 0)) <= .01 and (got[o] == 0) == (o not in billed) for o in mine if billed.get(o, 1) > .1)


# ── both seeders and the small accounts, run whole with the switch on ──

def number(x) -> Fraction:
    return Fraction(str(x))


def as_read(world: dict, updates: list) -> dict:
    """What trade_share.read would bring back from the rows the seeders wrote."""
    w = {"orders": {}, "small": {}, "direct": {}, "chargebacks": {}, "applied": {}, "remittances": [], "order_trade": [], "small_orders": [], "small_payments": []}
    invoices = {}                     # {(account, month): [(ship day, $)]}
    first = lambda d: date.fromisoformat(d).replace(day=1)  # noqa: E731

    def invoiced(ch):
        asked = {(x["order_id"], x["sku"]): (int(x["units_current"]), number(x["unit_price"])) for x in world[f"raw.{ch}_order_lines"]}
        order, got = {s["shipment_id"]: s["order_id"] for s in world[f"raw.{ch}_shipments"]}, {}
        for x in world[f"raw.{ch}_shipment_lines"]:
            o = order[x["shipment_id"]]
            units, price = asked[o, x["sku"]]
            got[o] = got.get(o, Fraction(0)) + min(int(x["units_shipped"]), units) * price
        return got

    def update(table):
        rows, = [rows for sql, rows in updates if f"UPDATE raw.{table} " in sql]
        return {r[-1]: r[:-1] for r in rows}
    for ch in ("retailer", "distributor"):
        value, trade = invoiced(ch), update(f"{ch}_orders")
        shipped = {s["order_id"]: date.fromisoformat(s["ship_date"]) for s in world[f"raw.{ch}_shipments"]}
        for o in world[f"raw.{ch}_orders"]:
            a, m, v = o[f"{ch}_id"], first(o["po_date"]), value.get(o["order_id"], Fraction(0))
            w["orders"][a, m] = w["orders"].get((a, m), 0) + v
            if v:
                invoices.setdefault((a, m), []).append((shipped[o["order_id"]], v))
            w["order_trade"].append((o["order_id"], a, m, v, number(trade[o["order_id"]][0])))
        taken, kept = {}, [x for x in world[f"raw.{ch}_deductions"]]
        for x in kept:
            taken[x["remittance_id"]] = taken.get(x["remittance_id"], Fraction(0)) + number(x["amount"])
        for c in world[f"raw.{ch}_chargebacks"]:
            key = c[f"{ch}_id"], first(c["month"])
            w["chargebacks"][key] = w["chargebacks"].get(key, 0) + number(c["amount"])
        done = update(f"{ch}_remittances")
        for r in world[f"raw.{ch}_remittances"]:
            net, total, card, cb, residual = map(number, done[r["remittance_id"]])
            assert net + total == number(r["gross_amount"])
            w["applied"][r["remittance_id"]] = cb
            residual *= ts.ON_TOP != "0"          # A4.19's is a part of the lines, so trade_share.read counts none beside them
            w["remittances"].append((r["remittance_id"], r[f"{ch}_id"], date.fromisoformat(r["received_date"]), number(r["gross_amount"]), card, net,
                                     residual, taken.get(r["remittance_id"], Fraction(0))))
    w["open"] = payment_days.unpaid({"months": invoices}, payment_days.terms(realism_bundle.load()))
    value = invoiced("small_account")
    for o in world["raw.small_account_orders"]:
        w["small_orders"].append((o["order_id"], o["small_account_id"], int(o["po_date"][:4]), value.get(o["order_id"], Fraction(0)),
                                  number(o["trade_allowance"]), first(o["po_date"])))
    w["small_payments"] = [(r["remittance_id"], r["small_account_id"], number(r["trade_allowance"]), date.fromisoformat(r["received_date"]),
                            number(r["net_amount"])) for r in world["raw.small_account_remittances"]]
    return w


@pytest.fixture(scope="module")
def built():
    """{switch: what a reader of the world finds}, the seeders run twice."""
    out = {}
    with pytest.MonkeyPatch.context() as mp:
        for on in (False, True):
            updates = []
            mp.setattr(so, "OVERSETTLE_ON", on)
            out[on] = as_read(po_world.build(mp, updates), updates)
    return out


def problems(w, on):
    return ts.order_problems(w, REG) + ts.remittance_problems(w, REG, on) + ts.small_payment_problems(w, REG, on)


@pytest.mark.parametrize("on", [False, True])
def test_the_seeders_rows_pass_every_check_and_only_under_their_own_switch(built, on):
    assert problems(built[on], on) == [] and ts.small_problem(built[on], REG) is None
    assert problems(built[on], not on)


def test_the_switch_moves_the_payments_trade_and_net_and_nothing_an_order_accrued(built):
    off, on = built[False], built[True]
    assert off["order_trade"] == on["order_trade"] and off["small_orders"] == on["small_orders"] and ts.recorded(off) == ts.recorded(on)
    same = lambda w: [(*r[:4], r[4] + r[5], *r[6:]) for r in w["remittances"]]  # noqa: E731
    assert same(off) == same(on) and off["chargebacks"] == on["chargebacks"]
    x = ts.excess(on, REG)
    more = sum(b[4] - a[4] for a, b in zip(off["remittances"], on["remittances"])) + sum(b[2] - a[2] for a, b in zip(off["small_payments"], on["small_payments"]))
    assert more == x["taken"] > 0 and x["never"] > 0 and ts.excess(off, REG)["taken"] == 0
    assert all(r[5] >= 0 for r in on["remittances"]) and all(p[4] >= 0 for p in on["small_payments"])
    low, high = REG["over"]
    assert low < x["taken"] / x["on"] < high


def swap(w, new: dict):
    """`new`: {remittance: cents more in trade, out of its net}."""
    return {**w, "remittances": [(*r[:4], r[4] + new.get(r[0], 0), r[5] - new.get(r[0], 0), *r[6:]) for r in w["remittances"]]}


def test_an_excess_out_of_its_band_taken_twice_late_or_not_at_all_fails(built):
    w, off = built[True], built[False]
    extra = {b[0]: b[4] - a[4] for a, b in zip(off["remittances"], w["remittances"]) if b[4] != a[4]}
    took = ts.wholesale_takes(w, REG)[0]
    of = {a: [r[0] for r in sorted(w["remittances"], key=lambda r: (r[2], r[0])) if r[1] == a] for a in ts.ACCOUNTS}
    # one month's excess on it and on the next: two months' band is wide enough to hold a third month's by chance
    one, after = next((r, n) for a in ts.ACCOUNTS for r, n in zip(of[a], of[a][1:]) if len(took.get(r, ())) == len(took.get(n, ())) == 1)
    accrued = took[one][0][2]
    for to in (Fraction(7, 100), Fraction(16, 100)):      # contract: not a registry value -- a point outside A4.15's band, each side
        assert ts.remittance_problems(swap(w, {one: to * accrued - extra[one]}), REG, True)
    assert ts.remittance_problems(swap(w, {after: extra[one]}), REG, True), "taken twice"
    assert ts.remittance_problems(swap(w, {one: -extra[one], after: extra[one]}), REG, True), "a payment late"
    before = next(of[a][of[a].index(one) - 1] for a in of if one in of[a])
    assert ts.remittance_problems(swap(w, {one: -extra[one], before: extra[one]}), REG, True), "a payment early"
    assert ts.remittance_problems(swap(w, {one: -extra[one]}), REG, True), "not taken"
    kept_net = {**w, "remittances": [(*r[:5], r[5] + extra[one], *r[6:]) if r[0] == one else r for r in w["remittances"]]}
    assert any("net does not carry" in b for b in ts.remittance_problems(kept_net, REG, True))


def test_a_last_day_payment_that_takes_no_excess_fails(built):
    """The rule slice 9 had until U10's payment days, planted: an account's last payment lands on the window's last day, and is passed over."""
    w, off, planted = built[True], {r[0]: r for r in built[False]["remittances"]}, 0
    took = ts.wholesale_takes(w, REG)[0]
    for a in ts.ACCOUNTS:
        rid = max((r[2], r[0]) for r in w["remittances"] if r[1] == a)[1]
        on_the_day = {**w, "remittances": [(*r[:2], WINDOW_END, *r[3:]) if r[0] == rid else r for r in w["remittances"]]}
        if rid not in took or [x[:3] for x in ts.wholesale_takes(on_the_day, REG)[0][rid]] != [x[:3] for x in took[rid]]:
            continue                     # it carries nothing, or the later day would bring it another month's as well
        planted += 1
        assert ts.remittance_problems(on_the_day, REG, True) == []
        passed_over = {**on_the_day, "remittances": [(*r[:4], *off[rid][4:]) if r[0] == rid else r for r in on_the_day["remittances"]]}
        assert any(b.startswith(rid) for b in ts.remittance_problems(passed_over, REG, True))
    assert planted


def test_a_month_not_paid_inside_the_window_is_counted_as_never_taken(built):
    w = built[True]
    left = {(a, m): due for a, m, due in ts.wholesale_takes(w, REG)[1]}
    assert w["open"] and w["open"] <= set(left)
    paid = {**w, "open": set(), "order_trade": [o for o in w["order_trade"] if (o[1], o[2]) not in w["open"]],
            "orders": {k: v for k, v in w["orders"].items() if k not in w["open"]}}
    more, less = ts.excess(w, REG), ts.excess(paid, REG)
    assert more["never"] - less["never"] == len(w["open"]) and more["never $"] - less["never $"] == sum(left[k] for k in w["open"]) > 0


def test_the_seeder_hands_every_month_to_the_rule_paid_or_not(monkeypatch):
    seen = []
    monkeypatch.setattr(so, "taken", lambda months, payments: (seen.extend(months), ({}, []))[1])
    so.on_payments([("R1", "A", "2025-11-20", 90.0, 10.0, 10.0)], {"R1": ("A", 2025, 10)}, {("A", 2025, 10): 1000, ("A", 2025, 12): 2000},
                   ("remittance", "account", "day", "net", "deductions", "trade"))
    assert [(m.month, m.accrued, m.paid) for m in seen] == [(10, 1000, date(2025, 11, 20)), (12, 2000, None)]


def test_a_small_payment_out_of_its_band_fails(built):
    w = built[True]
    rid = next(r for r, xs in sorted(ts.small_takes(w, REG)[0].items()) if len(xs) == 1)
    wrong = [(i, a, t * 2, d, n - t) if i == rid else (i, a, t, d, n) for i, a, t, d, n in w["small_payments"]]
    assert ts.small_payment_problems({**w, "small_payments": wrong}, REG, True)


def test_a_small_payment_early_or_late_takes_nothing(built):
    """Planted: a tenth of a month's trade on the shop's payment before the 30th day, then on one after the 60th. The late one is what the
    rule for monthly payers would do."""
    w, (first, last) = built[True], REG["lag"]
    took, left = ts.small_takes(w, REG)
    assert left and all(first <= x[3] <= last for xs in took.values() for x in xs)
    num = {i: (a, m) for i, a, _, _, _, m in w["small_orders"]}
    own, shops = {}, {}
    for i, a, _, d, n in w["small_payments"]:
        k = num[i.replace("SAR", "SAO")]
        own[k] = max(own.get(k, d), d)
        shops.setdefault(a, []).append((d, i, n))
    for low, high in ((1, first - 1), (last + 1, 10_000)):
        on, due = next((i, due) for a, m, due in left if (a, m) in own for d, i, n in sorted(shops[a])
                       if low <= (d - own[a, m]).days <= high and i not in took and n > due)
        extra = Fraction(round(due * 10), 100)
        wrong = [(i, a, t + extra, d, n - extra) if i == on else (i, a, t, d, n) for i, a, t, d, n in w["small_payments"]]
        assert any(b.startswith(on) for b in ts.small_payment_problems({**w, "small_payments": wrong}, REG, True))


def test_small_shops_months_never_taken_are_counted_with_their_dollars(built):
    x, left = ts.excess(built[True], REG), ts.small_takes(built[True], REG)[1]
    assert x["never, small"] == len(left) > 0 and x["never $, small"] == sum(due for *_, due in left)


def test_a_months_last_unpaid_order_leaves_the_month_untaken():
    order = lambda n, day: (f"SAO-{n}", "SA1", "direct", day, *[None] * 8, 100.0)  # noqa: E731
    paid = lambda n, day: (f"SAR-{n}", "SA1", "direct", day, 900.0, 0.0, 100.0, 800.0)  # noqa: E731
    rows = [paid(1, "2024-02-10"), paid(3, "2024-04-10")]
    seed_small_accounts._over_settle([order(1, "2024-01-05"), order(2, "2024-01-20"), order(3, "2024-03-05")], rows)
    assert [r[6] for r in rows] == [100.0, 100.0]
    late = [paid(1, "2024-02-10"), paid(3, "2024-04-11")]      # day 61
    seed_small_accounts._over_settle([order(1, "2024-01-05"), order(3, "2024-03-05")], late)
    assert [r[6] for r in late] == [100.0, 100.0]
    seed_small_accounts._over_settle([order(1, "2024-01-05"), order(3, "2024-03-05")], rows)
    assert rows[0][6] == 100.0 and 108 <= rows[1][6] <= 115 and rows[1][6] + rows[1][7] == 900


def test_the_excess_is_in_no_truth_table_and_no_sum_of_financial_impact():
    source = (MARTS.parents[2] / "generation" / "seed_over_settlement.py").read_text(encoding="utf-8").split('"""', 2)[2]
    assert "truth" not in source and "financial_impact" not in source
    names = " ".join(map(str, vars(seed_error_injection).values()))
    assert "over_settle" not in names and "overage_taken" not in names


def test_the_canon_and_the_marts_keep_the_cards_name_for_the_accrual_and_cash_on_what_was_taken():
    gather = (MARTS.parents[2] / "sql" / "canonical_gather.sql").read_text(encoding="utf-8")
    line = lambda key: gather.split(f"'{key}.'")[1].split("UNION ALL")[0]  # noqa: E731
    assert "raw.retailer_orders" in line("trade.structural_allowance") and "raw.retailer_remittances" in line("trade.allowance_taken_retailer")
    for ch in ("retailer", "distributor"):
        sql = (MARTS / f"mart_{ch}_reconciliation.sql").read_text(encoding="utf-8")
        assert sql.count("total_trade_taken, 0) as net_reconciliation_gap") == 1 and "coalesce(ot.total_trade_allowance, 0) as total_trade_allowance" in sql
        schema = (MARTS.parents[2] / "sql" / "raw_schema.sql").read_text(encoding="utf-8").split(f"CREATE TABLE raw.{ch}_orders (")[1].split(");")[0]
        assert "accrued, not taken" in schema and schema.rstrip().splitlines()[-1].split()[0] == "trade_allowance"
