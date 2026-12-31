"""tests/channel_inversion.py on made-up rows: the script's own rows pass, and each rule finds its planted fault. No database."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import channel_inversion as ci  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402
import seed_small_accounts as small  # noqa: E402

SIZES = ("A", "B", "C")
TIER_3 = dict.fromkeys(SIZES, round(100 * small.TIERS[0][1]))
CASE = dict.fromkeys(SIZES, 12)  # contract: A2.07's case, on made-up sizes
HANDLING, PARCEL = round(100 * small.HANDLING), 2200  # contract: A3.26's middle parcel a case, in cents
CAUGHT = c.A612_CAUGHT["pricing_at_order"]
BENCHMARK = realism_bundle.load().constant("group10_floors", "A613_RATE")[ci.CONTROL]


def wholesale(who, day):
    return {"small_account_id": who, "po_date": day, "freight": PARCEL * len(SIZES), "handling": HANDLING, "lines": [(s, CASE[s], TIER_3[s]) for s in SIZES]}


def account(who, origin, first, last, customer=None, rep=None):
    return {"small_account_id": who, "origin": origin, "dtc_customer_id": customer, "rep": rep, "first_order_date": first, "last_order_date": last}


def world() -> ci.World:
    days = (ci.MOVED, date(2025, 5, 5), date(2025, 6, 9))  # contract: made-up days for the two that follow
    early, late = date(2025, 2, 3), date(2025, 9, 1)  # contract: made-up, either side of the complaint
    w = ci.World()
    for i, d in enumerate(days):
        w.accounts.append(account(f"SA-9{i}", "converted_from_dtc", d, d, f"CUST-{i}", "a rep"))
        w.orders.append(wholesale(f"SA-9{i}", d))
    w.accounts += [account("SA-01", "faire", late, late), account("SA-02", "faire", early, early), account("SA-03", "faire", early, late),
                   account("SA-04", "inbound", early, early)]
    w.orders += [wholesale("SA-01", late), wholesale("SA-02", early), wholesale("SA-03", early), wholesale("SA-03", late), wholesale("SA-04", early)]
    w.events.append({"event_type": "channel_conflict_complaint", "event_date": ci.COMPLAINT, "small_account_id": "SA-02", "resolution": "declined"})
    w.entries.append({"row_class": "injected_error", "actor": "cinderhaven_staff", "error_type": ci.KIND, "cost_borne_by": "cinderhaven",
                      "preventable_by": ci.CONTROL, "cost_if_caught": CAUGHT, "benchmark_detection_rate": BENCHMARK, "occurred_date": ci.MOVED,
                      "detected_date": ci.CALLED, "never_detected": False, "detected_by": "consumer", "expected_cost": 1.0})
    return w


def read(w):
    return ci.problems(w, TIER_3, CASE, CAUGHT, BENCHMARK, c.A630_DETECTED_BY)


def one_more_shop(w):
    day = ci.CALLED + timedelta(days=1)
    w.accounts.append(account("SA-99", "converted_from_dtc", day, day, "CUST-9", "a rep"))
    w.orders.append(wholesale("SA-99", day))


def moves_on(w, i, day):
    w.accounts[i] |= {"first_order_date": day, "last_order_date": day}
    w.orders[i]["po_date"] = day


def moves_back(w):
    w.orders[4]["po_date"] = date(2024, 9, 2)  # contract: made-up, the year before


def line(w, n, value):
    first = list(w.orders[0]["lines"][0])
    first[n] = value
    w.orders[0]["lines"][0] = tuple(first)


DAY = timedelta(days=1)
FAULTS = {
    "a fourth shop": (one_more_shop, "number of converted"),
    "two shops, one customer": (lambda w: w.accounts[1].update(dtc_customer_id="CUST-0"), "site customer of its own"),
    "no rep": (lambda w: w.accounts[0].update(rep=None), "without a rep"),
    "the first a day late": (lambda w: moves_on(w, 0, ci.MOVED + DAY), "does not move on its day"),
    "another before the call": (lambda w: moves_on(w, 1, ci.CALLED), "others not after it called"),
    "another after the last week": (lambda w: moves_on(w, 2, ci.LAST_MOVED + DAY), "others not after it called"),
    "a second wholesale order": (lambda w: w.orders.append(wholesale("SA-90", ci.LAST_MOVED)), "and stop"),
    "a last order that is not there": (lambda w: w.accounts[0].update(last_order_date=ci.LAST_MOVED), "order dates"),
    "two cases of a size": (lambda w: line(w, 1, 2 * CASE["A"]), "one case a size"),
    "the ten-case price": (lambda w: line(w, 2, round(100 * small.TIERS[1][1])), "one-case tier"),
    "freight left out": (lambda w: w.orders[0].update(freight=0), "band"),
    "no complaint": (lambda w: w.events.clear(), "not one complaint"),
    "a complaint a day off": (lambda w: w.events[0].update(event_date=ci.COMPLAINT + DAY), "not one complaint"),
    "an inbound shop complains": (lambda w: w.events[0].update(small_account_id="SA-04"), "not a Faire"),
    "no answer": (lambda w: w.events[0].update(resolution=None), "no answer"),
    "it orders again": (lambda w: w.orders.append(wholesale("SA-02", ci.COMPLAINT)), "orders again"),
    "a shop with no order yet": (lambda w: w.events[0].update(small_account_id="SA-01"), "first by id"),
    "a shop that only ordered the year before": (lambda w: moves_back(w), "first by id"),
    "no entry": (lambda w: w.entries.clear(), "not one ledger entry"),
    "two entries": (lambda w: w.entries.append(dict(w.entries[0])), "not one ledger entry"),
    "the partner's error": (lambda w: w.entries[0].update(actor="retailer"), "whose error"),
    "no control": (lambda w: w.entries[0].update(preventable_by="none"), "control, caught cost"),
    "another caught cost": (lambda w: w.entries[0].update(cost_if_caught=c.A612_CAUGHT["pricing_at_invoice"]), "control, caught cost"),
    "another benchmark": (lambda w: w.entries[0].update(benchmark_detection_rate=BENCHMARK / 2), "control, caught cost"),
    "found a day late": (lambda w: w.entries[0].update(detected_date=ci.CALLED + DAY), "found when it calls"),
    "never found": (lambda w: w.entries[0].update(detected_date=None, never_detected=True), "found when it calls"),
    "a finder the ledger refuses": (lambda w: w.entries[0].update(detected_by="customer"), "A6.30"),
    "a free error": (lambda w: w.entries[0].update(expected_cost=0.0), "costs nothing"),
}


def faulty(name):
    w = world()
    FAULTS[name][0](w)
    return read(w)


def test_the_scripts_own_rows_pass():
    assert read(world()) == []


@pytest.mark.parametrize("name", FAULTS)
def test_each_rule_finds_its_fault(name):
    assert any(FAULTS[name][1] in p for p in faulty(name))


def test_every_rule_has_a_planted_fault_and_says_no_figure():
    text = (ROOT / "tests" / "channel_inversion.py").read_text(encoding="utf-8")
    rules = {ln.split('out.append("')[1].split('")')[0] for ln in text.split("def site_problems")[0].splitlines() if 'out.append("' in ln}
    assert rules == {p for name in FAULTS for p in faulty(name)}               # so every message is a fixed sentence, never one with a figure in it


def test_an_order_that_borrows_the_code_is_found():
    day = lambda i: ci.WINDOWS[i][0]  # noqa: E731
    ours = [dict(email=f"shop{s}", day=day(i)) for s, some in enumerate(((0, 0, 1, 2), (2, 3), (2, 3))) for i in some]
    assert ci.code_problems(ours, True) == [] == ci.code_problems([], False)
    assert ci.code_problems(ours, False) and ci.code_problems([], True) and ci.code_problems(ours[1:], True)
    assert ci.code_problems([*ours, dict(email="a shopper", day=day(0))], True) and ci.code_problems([dict(email="a shopper", day=day(0))], False)
    assert ci.code_problems([*ours[:-1], dict(email="shop2", day=date(2025, 8, 1))], True) == ["the code is used on a day it does not work"]
