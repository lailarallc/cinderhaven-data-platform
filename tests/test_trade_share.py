"""The trade arms on planted worlds (tests/trade_share.py): an honest one passes, and each planted fault fails its own arm."""
from __future__ import annotations

import copy
import sys
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import realism_bundle  # noqa: E402
import trade_share as ts  # noqa: E402
import trade_terms  # noqa: E402
from test_trade_terms import verdict  # noqa: E402  -- made-up seeds about a planted world's share

IDS = {v: k for k, v in ts.ACCOUNTS.items()}
WHOLESALE = {2023: 29_000_000, 2024: 36_000_000, 2025: 42_000_000}


def cents(x) -> Fraction:
    return Fraction(round(x * 100), 100)


@pytest.fixture(scope="module")
def reg():
    return ts.registry(realism_bundle.load())


@pytest.fixture(scope="module")
def honest(reg):
    """A5.38's mix, the card on every row, small accounts' trade written and direct-to-consumer at A8.01's share."""
    share = realism_bundle.load().constant("group9_ledger", "SHARE")
    orders, rems, small, shops, accrued = {}, [], {}, [], []
    for t, y in enumerate(ts.YEARS):
        for k, v in share.items():
            part = Fraction(str(v[t])) / 100 * WHOLESALE[y]
            if k == "small":
                small[y] = cents(part / 100) * 100
                shops += [(f"SAO-{len(shops) + i:06d}", f"SHOP{i % 7}", y, small[y] / 100,
                           cents(ts.rate(reg, "small", y) * small[y] / 100), date(y, 1 + i % 12, 1)) for i in range(100)]
            elif part:
                for mo in range(1, 13):
                    m = date(y, mo, 1)
                    orders[IDS[k], m] = g = cents(part / 12 + mo)
                    trade = cents(ts.rate(reg, k, y) * g)
                    part_trade = cents(ts.rate(reg, k, y) * 5000)
                    accrued += [(f"O{len(accrued)}", IDS[k], m, g - 5000, trade - part_trade),
                                (f"O{len(accrued) + 1}", IDS[k], m, Fraction(5000), part_trade)]
                    rems.append((f"R{len(rems)}", IDS[k], m + timedelta(days=40), g, trade, g - trade, Fraction(0), Fraction(0)))
    w = {"orders": orders, "small": small, "direct": {}, "chargebacks": {}, "remittances": rems, "order_trade": accrued, "open": set()}
    w["small_orders"] = shops        # the last ten are unpaid at the window's end
    w["small_payments"] = [(i.replace("SAO", "SAR"), a, t, m + timedelta(days=33), v - t) for i, a, _y, v, t, m in shops[:-10]]
    return on_the_mix(w, reg)


def on_the_mix(w, reg, share=None):
    """Direct sales at `share` of all gross. With none given, the amount that puts the recorded trade on A4.14."""
    wholesale = sum(w["orders"].values()) + sum(w["small"].values())
    total = ts.recorded(w) / reg["trade"] if share is None else wholesale / (1 - Fraction(str(share)))
    return {**w, "direct": {2024: total - wholesale}}


def arms(w, reg) -> set[str]:
    return {n for n, bad in (("order", ts.order_problems(w, reg)), ("remittance", ts.remittance_problems(w, reg)[0]), ("small", ts.small_problem(w, reg)), ("payment", ts.small_payment_problems(w, reg)),
                             ("share", not verdict(trade_terms.share(w))["passed"])) if bad}


def retrade(w, pick, new):
    out = copy.copy(w)
    out["remittances"] = [(*r[:4], new(r), r[3] - new(r), *r[6:]) if pick(r) else r for r in w["remittances"]]
    return out


def test_an_honest_world_passes_every_arm_and_its_direct_share_is_a8_01s(honest, reg):
    assert arms(honest, reg) == set() and ts.remittance_problems(honest, reg)[1] == []
    assert sum(honest["direct"].values()) / ts.gross(honest) == pytest.approx(float(reg["direct"]), abs=1e-4)
    t = ts.terms(honest, reg)
    assert t["card on all wholesale"] + t["less small accounts"] == pytest.approx(t["recorded trade"], abs=1e-8)


def test_one_account_a_tenth_of_a_point_off_its_card_fails(honest, reg):
    w = retrade(honest, lambda r: r[1] == IDS["KeHE"], lambda r: cents(r[4] + r[3] / 1000))
    assert "remittance" in arms(w, reg)


def test_two_accounts_off_by_equal_and_opposite_dollars_fail_though_the_total_holds(honest, reg):
    first = {a: next(r[0] for r in honest["remittances"] if r[1] == IDS[a]) for a in ("Walmart", "UNFI")}
    w = retrade(honest, lambda r: r[0] == first["Walmart"], lambda r: r[4] + 500)
    w = retrade(w, lambda r: r[0] == first["UNFI"], lambda r: r[4] - 500)
    assert arms(w, reg) == {"remittance"}


def test_kroger_on_the_residual_rate_fails(honest, reg):
    w = retrade(honest, lambda r: r[1] == IDS["Kroger"], lambda r: cents(ts.rate(reg, "Walmart", 2023) * r[3]))
    assert "remittance" in arms(w, reg)


def test_a_rate_from_the_received_year_fails(honest, reg):
    crosses = lambda r: r[2].month == 1 and r[2].year == 2024 and r[1] == IDS["Walmart"]  # noqa: E731
    assert sum(map(crosses, honest["remittances"])) == 1
    w = retrade(honest, crosses, lambda r: cents(ts.rate(reg, "Walmart", 2024) * r[3]))
    assert "remittance" in arms(w, reg)


def test_a_missing_and_a_left_over_remittance_fail(honest, reg):
    rems = honest["remittances"]
    bad = ts.remittance_problems({**honest, "remittances": rems[1:]}, reg)[0]
    assert len(bad) == 1 and "no remittance" in bad[0]
    bad = ts.remittance_problems({**honest, "remittances": rems + [("X", *rems[0][1:])]}, reg)[0]
    assert len(bad) == 1 and "pays no month" in bad[0]


def test_an_unpaid_month_passes_only_when_its_payment_is_due_after_the_window(honest, reg):
    rid, a, _d, g, *_ = honest["remittances"][5]
    month = next(m for (b, m), v in honest["orders"].items() if b == a and v == g)
    w = {**honest, "remittances": [r for r in honest["remittances"] if r[0] != rid]}
    assert arms(w, reg) == {"remittance"} and arms({**w, "open": {(a, month)}}, reg) == set()
    assert arms({**honest, "open": {(a, month)}}, reg) == {"remittance"}


def accrue(w, new: dict):
    """`new`: {position: trade} on the retailers' and distributors' orders."""
    return {**w, "order_trade": [(*o[:4], new.get(i, o[4])) for i, o in enumerate(w["order_trade"])]}


def test_a_wholesale_order_off_its_card_fails_its_own_arm(honest, reg):
    rows = honest["order_trade"]
    assert arms(accrue(honest, {1: Fraction(0)}), reg) == {"order"}
    assert arms(accrue(honest, {0: rows[0][4] + 50, 1: rows[1][4] - 50}), reg) == {"order"}        # the month still adds up
    assert arms(accrue(honest, {0: rows[0][4] + ts.CENT}), reg) == {"order"}                       # a cent on an order is a cent on its month
    assert "order" in arms({**honest, "order_trade": rows[1:]}, reg)


def test_an_unpaid_order_with_no_accrued_trade_fails(honest, reg):
    rid, a, _d, g, *_ = honest["remittances"][5]
    month = next(m for (b, m), v in honest["orders"].items() if b == a and v == g)
    w = {**honest, "remittances": [r for r in honest["remittances"] if r[0] != rid], "open": {(a, month)}}
    small = next(i for i, o in enumerate(w["order_trade"]) if o[1:4] == (a, month, 5000))
    assert arms(accrue(w, {small: Fraction(0)}), reg) == {"order"}


def test_a4_14_reads_what_the_orders_accrued_and_not_what_the_payments_took(honest, reg):
    more = retrade(honest, lambda r: True, lambda r: r[4] * Fraction(1115, 1000))
    assert ts.recorded(more) == ts.recorded(honest) and arms(more, reg) == {"remittance"}


def test_trade_zeroed_on_a_row_with_positive_net_fails(honest, reg):
    w = retrade(honest, lambda r: r[0] == "R5", lambda r: Fraction(0))
    assert "remittance" in arms(w, reg) and ts.remittance_problems(w, reg)[1] == []


@pytest.mark.parametrize("off,proven", [(0, True), (1, False)])
def test_a_floored_row_passes_only_when_the_rest_of_the_row_leaves_that_much(honest, reg, off, proven):
    rid, a, d, g, trade, *_ = honest["remittances"][5]
    month = next(m for (b, m), v in honest["orders"].items() if b == a and v == g)
    row = (rid, a, d, g, Fraction(100), Fraction(0), Fraction(20), g - 170 - off)
    w = {**honest, "remittances": [row if r[0] == rid else r for r in honest["remittances"]], "chargebacks": {(a, month): Fraction(50)}}
    bad, floored = ts.remittance_problems(w, reg)
    assert (bad == [] and floored == [(a, month, ts.rate(reg, ts.ACCOUNTS[a], month.year) * g - 100)]) is proven
    assert bool(bad) is not proven


@pytest.mark.parametrize("direct", [0.007, 0.044])  # contract: not a registry value -- U9's and U13's built shares
def test_too_little_direct_to_consumer_fails_a4_14s_arm_alone(honest, reg, direct):
    w = on_the_mix(honest, reg, direct)
    assert arms(w, reg) == {"share"}


def reorder(w, new: dict, paid: bool = True):
    """`new`: {position: trade}. A payment follows its order's trade unless `paid` is False."""
    rows = [(*o[:4], new.get(i, o[4]), o[5]) for i, o in enumerate(w["small_orders"])]
    pays = [(p[0], p[1], rows[i][4], *p[3:]) for i, p in enumerate(w["small_payments"])] if paid else w["small_payments"]
    return {**w, "small_orders": rows, "small_payments": pays}


def test_small_accounts_at_zero_fail_their_own_arm(honest, reg):
    w = reorder(honest, dict.fromkeys(range(300), Fraction(0)))
    assert arms(w, reg) == {"small", "share"} and "trade is $0.00 against" in ts.small_problem(w, reg)


def test_one_small_order_at_zero_fails(honest, reg):
    assert "small" in arms(reorder(honest, {3: Fraction(0)}), reg)


def test_two_small_orders_off_by_equal_and_opposite_dollars_fail_though_the_total_holds(honest, reg):
    rows = honest["small_orders"]
    assert arms(reorder(honest, {1: rows[1][4] + 50, 2: rows[2][4] - 50}), reg) == {"small"}


def test_a_small_order_on_another_years_rate_fails(honest, reg):
    y1 = honest["small_orders"][0]
    assert "small" in arms(reorder(honest, {0: cents(ts.rate(reg, "small", 2025) * y1[3])}), reg)


def test_an_unpaid_small_order_with_no_trade_fails(honest, reg):
    assert honest["small_orders"][-1][0].replace("SAO", "SAR") not in {p[0] for p in honest["small_payments"]}
    assert "small" in arms(reorder(honest, {299: Fraction(0)}), reg)


def test_a_small_payment_off_its_order_by_a_cent_or_anothers_or_none_fails(honest, reg):
    pays = honest["small_payments"]
    for wrong in ([(*pays[0][:2], pays[0][2] + ts.CENT, *pays[0][3:])], [(pays[0][0], "SHOP9", *pays[0][2:])], [("SAR-999999", *pays[0][1:])],
                  [pays[0], pays[0]]):
        assert arms({**honest, "small_payments": wrong + pays[1:]}, reg) == {"payment"}
    assert ts.small_payment_problems({**honest, "small_payments": []}, reg)


def test_a_world_with_no_trade_column_reads_as_zero():
    asked = []
    def query(sql):
        asked.append(sql)
        return [(0,)] if sql == ts.SMALL_COLUMN_SQL else []
    assert ts.small_trade(ts.read(query)) == 0 and ts.SMALL_ORDERS_SQL % "0" in asked
    assert "'small_account_orders'" in ts.SMALL_COLUMN_SQL


#: What reading the wrong column adds to the own site's part of direct sales, about 0.7 of it: tax and shipping, then the codes.
@pytest.mark.parametrize("over", [Fraction(16, 100), Fraction(35, 1000)])  # contract: not a registry value -- planted sizes
def test_direct_sales_read_with_tax_and_shipping_in_or_before_the_code_fail_a4_14s_arm(honest, reg, over):
    w = {**honest, "direct": {y: v * (1 + over * Fraction(7, 10)) for y, v in honest["direct"].items()}}
    assert arms(w, reg) == {"share"}


def test_the_own_sites_dollars_are_read_from_subtotal():
    own = ts.DIRECT_SQL.split("UNION ALL")[0]
    assert "subtotal v FROM raw.shopify_orders" in own and "total_value" not in own


def test_gross_is_what_shipped_and_was_invoiced():
    """A1.01 is shipped and invoiced gross (owner, 2026-12-21): every wholesale reading here prices shipped units at their
    order line, and none reads an order's total_value."""
    for sql in (ts.ORDERS_SQL, ts.SMALL_SQL, ts.SMALL_ORDERS_SQL):
        assert "total_value" not in sql and "least(l.units_shipped, ol.units_current) * ol.unit_price" in sql
    assert all(f"raw.{ch}_shipment_lines" in ts.ORDERS_SQL for ch in ("retailer", "distributor"))
    assert "LEFT JOIN raw.retailer_shipments" in ts.ORDERS_SQL   # an order that shipped nothing keeps its month, at $0
