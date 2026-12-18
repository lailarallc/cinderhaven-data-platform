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
    orders, rems, small = {}, [], {}
    for t, y in enumerate(ts.YEARS):
        for k, v in share.items():
            part = Fraction(str(v[t])) / 100 * WHOLESALE[y]
            if k == "small":
                small[y] = part
            elif part:
                for mo in range(1, 13):
                    m = date(y, mo, 1)
                    orders[IDS[k], m] = g = cents(part / 12 + mo)
                    trade = cents(ts.rate(reg, k, y) * g)
                    rems.append((f"R{len(rems)}", IDS[k], m + timedelta(days=40), g, trade, g - trade, Fraction(0), Fraction(0)))
    w = {"orders": orders, "small": small, "direct": {}, "chargebacks": {}, "remittances": rems}
    w["small_trade"] = cents(ts.small_due(w, reg))
    return on_the_mix(w, reg)


def on_the_mix(w, reg, share=None):
    """Direct sales at `share` of all gross. With none given, the amount that puts the recorded trade on A4.14."""
    wholesale = sum(w["orders"].values()) + sum(w["small"].values())
    total = ts.recorded(w) / reg["trade"] if share is None else wholesale / (1 - Fraction(str(share)))
    return {**w, "direct": {2024: total - wholesale}}


def arms(w, reg) -> set[str]:
    return {n for n, bad in (("remittance", ts.remittance_problems(w, reg)[0]), ("small", ts.small_problem(w, reg)),
                             ("share", ts.share_problem(w, reg))) if bad}


def retrade(w, pick, new):
    out = copy.copy(w)
    out["remittances"] = [(*r[:4], new(r), r[3] - new(r), *r[6:]) if pick(r) else r for r in w["remittances"]]
    return out


def test_an_honest_world_passes_every_arm_and_its_direct_share_is_a8_01s(honest, reg):
    assert arms(honest, reg) == set() and ts.remittance_problems(honest, reg)[1] == []
    assert sum(honest["direct"].values()) / ts.gross(honest) == pytest.approx(float(reg["direct"]), abs=1e-4)
    t = ts.terms(honest, reg)
    assert t["card on all wholesale"] + t["less small accounts"] + t["less floored rows"] == pytest.approx(t["recorded trade"], abs=1e-8)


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
    assert arms(w, reg) == {"share"} and "of all gross against A4.14's" in ts.share_problem(w, reg)


def test_small_accounts_at_zero_fail_their_own_arm(honest, reg):
    w = {**honest, "small_trade": Fraction(0)}
    assert arms(w, reg) == {"small", "share"} and "trade is $0.00 against" in ts.small_problem(w, reg)


def test_a_world_with_no_trade_column_reads_as_zero():
    asked = []
    def query(sql):
        asked.append(sql)
        return [(0,)] if sql == ts.SMALL_COLUMN_SQL else []
    assert ts.read(query)["small_trade"] == 0 and ts.SMALL_TRADE_SQL not in asked
