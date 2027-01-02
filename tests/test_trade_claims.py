"""What a promotion costs, every claim on one, and which are wrong (generation/seed_trade_claims.py), on made-up events. Rates are read off their
rows' own text. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import re
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import realism_bundle
import seed_assessment
import seed_config
import seed_disputes
import seed_distributor
import seed_promo_calendar as cal
import seed_retailer
import seed_trade_claims as tc

B = realism_bundle.load()
FIRST, LAST = date(2024, 3, 3), date(2024, 3, 30)


def text(anchor: str) -> str:
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    return " ".join(next(x["value"] for x in rows if x["anchor_id"] == anchor).split())


def event(i=0, funding=tc.BILLBACK, value=1000.0, account="RET-KROGER", rate=None):
    return tc.Event(f"E{i}", account, f"S{i}", FIRST, LAST, funding, value, rate)


def mcb(i=0, value=1000.0, rate=0.11):
    return event(i, tc.MCB, value, "DIST-KEHE", rate)


def test_the_claims_are_off_and_refuse_to_run_without_the_response(monkeypatch):
    assert tc.CLAIMS_ON is False
    with pytest.raises(RuntimeError, match="response or the marks are off"):
        tc.plan(None, "retailer", {}, B)


def test_an_event_costs_a4_13s_middle_rates_and_an_mcb_window_its_own():
    mid = lambda name: sum(map(int, re.search(name + r" (\d+)-(\d+)%", text("A4.13")).groups())) / 200  # noqa: E731
    billback, off, scan = mid("billback"), mid("off-invoice promo"), mid("scan-down")
    assert tc.event_cost(event(), B) == pytest.approx({tc.BILLBACK: 1000 * billback, tc.SCAN_DOWN: 1000 * scan})
    assert tc.event_cost(event(funding=tc.OFF_INVOICE), B) == pytest.approx({tc.OFF_INVOICE: 1000 * off, tc.SCAN_DOWN: 1000 * scan})
    assert tc.event_cost(mcb(), B) == pytest.approx({tc.MCB: 110.0})
    assert tc.promo_costs([event(1), mcb(2)], B) == pytest.approx({"E1": 1000 * (billback + scan)})


def test_the_lag_is_a4_30s():
    assert tc.A430_LAG_DAYS == tuple(map(int, re.search(r"(\d+)-(\d+) day lag", text("A4.30")).groups()))
    days = {c.day - LAST for c in tc.claims([mcb(i) for i in range(400)], {f"E{i}": cal.PHANTOM for i in range(400)}, B)}
    assert min(days) == timedelta(tc.A430_LAG_DAYS[0]) and max(days) == timedelta(tc.A430_LAG_DAYS[1])


@pytest.fixture()
def right_rates(monkeypatch):
    """No claim at the wrong rate."""
    monkeypatch.setattr(tc, "WRONG_RATE_SEED", None)
    real = tc.keyed_rng
    monkeypatch.setattr(tc, "keyed_rng", lambda seed, *key: SimpleNamespace(random=lambda: 1.0) if seed is None else real(seed, *key))


def test_every_event_is_a_claim_a_second_bill_is_a_second_and_an_off_invoice_one_is_none(right_rates):
    marks = {"E0": cal.PHANTOM, "E1": cal.DOUBLE_FUNDED, "E2": cal.PHANTOM}
    got = tc.claims([event(0), mcb(1), event(2, tc.OFF_INVOICE), event(3), event(4, value=0.0)], marks, B)
    assert [(c.event_id, c.reasons) for c in got] == [("E0", (tc.PHANTOM,)), ("E1", ()), ("E1", (tc.DOUBLE,)), ("E3", ())]
    billback = tc.event_cost(event(0), B)[tc.BILLBACK]
    assert [c.amount for c in got] == pytest.approx([billback, 110.0, 110.0, billback])


def test_wrong_rates_come_at_a4_33s_share_and_over_by_its_spread():
    share, spread = re.search(r"= (\d+)% of claims|(\d+)% of billback and MCB claims", text("A4.33")).group(2), re.search(r"points, (\d+)% of the auth", text("A4.33")).group(1)
    n = 20_000
    found = tc.claims([mcb(i) for i in range(n)], {}, B)
    got, p = [c for c in found if c.reasons], int(share) / 100
    assert len(found) == n and {c.reasons for c in got} == {(tc.WRONG,)} and abs(len(got) / n - p) < 5 * (p * (1 - p) / n) ** 0.5
    assert [c.amount for c in got] == pytest.approx([110.0 * (1 + int(spread) / 100)] * len(got)), "one row, at the wrong rate"
    assert all(tc.parts(c.amount, c.reasons, tc.overbilled(B))[tc.WRONG] == pytest.approx(110.0 * int(spread) / 100) for c in got)


def test_a_claim_can_hold_two_errors_and_they_add_up_to_its_row():
    over = tc.overbilled(B)
    both = next(c for c in tc.claims([mcb(i) for i in range(400)], {f"E{i}": cal.PHANTOM for i in range(400)}, B) if len(c.reasons) == 2)
    got = tc.parts(both.amount, both.reasons, over)
    assert got == pytest.approx({tc.PHANTOM: 110.0, tc.WRONG: 110.0 * over}) and round(sum(got.values()), 2) == both.amount
    assert tc.parts(80.0, (), over) == {} and tc.parts(80.0, [tc.DOUBLE], over) == {tc.DOUBLE: 80.0}


def test_only_the_wrong_part_of_a_claim_is_argued_and_a_right_one_never():
    over = tc.overbilled(B)
    row = lambda i, errors, kind=tc.KIND, amount=110.0 * (1 + over): dict(id=i, type=kind, amount=round(amount, 2), errors=errors)  # noqa: E731
    got = tc.argued([row("right", None), row("rate", [tc.WRONG]), row("both", [tc.WRONG, tc.PHANTOM]), row("other", None, "short_ship"),
                     row("twice", [tc.DOUBLE], amount=9.0)], B)
    assert {d["id"]: d["amount"] for d in got} == pytest.approx({"rate": 110.0 * over, "both": 110.0 * (1 + over), "other": 110.0 * (1 + over), "twice": 9.0}, abs=0.006)


def test_the_disputes_are_the_same_whether_or_not_the_right_claims_are_in_raw():
    """What raw's disputes would give away if a right claim took the clerk's hours or moved a wrong one's draws."""
    day, sku = date(2024, 5, 1), seed_config.ALL_SKUS[0]["sku"]
    ded = lambda i, errors, kind, amount: dict(id=f"DD-{i:06d}", key=f"K{i}", account="DIST-UNFI", type=kind, amount=amount, day=day, delivered=True,  # noqa: E731
                                               load=f"S{i}", carrier="UPS", sku=sku, invalid=errors is not None, errors=errors)
    wrong = [ded(i, [tc.WRONG], tc.KIND, 200.0 + i) for i in range(40)] + [ded(i, None, "short_ship", 90.0) for i in range(40, 80)]
    right = [ded(i, None, tc.KIND, 5000.0) for i in range(100, 180)]
    one, other = (seed_disputes.plan([], tc.argued(rows, B), B) for rows in (wrong, sorted(wrong + right, key=lambda d: d["amount"])))
    rows = lambda out: sorted((r[1:] for r in out["raw.distributor_disputes"]), key=lambda r: r[0])  # noqa: E731
    assert rows(one) == rows(other) != []
    by_id = {d["id"]: d for d in tc.argued(wrong, B)}
    at = seed_disputes.COLUMNS["raw.distributor_disputes"].index("disputed_amount")
    assert all(r[at] == by_id[r[1]]["amount"] and (r[5] or 0) <= r[at] for r in one["raw.distributor_disputes"])


def test_the_claims_come_to_a4_31s_share_of_the_flow():
    want = float(re.search(r"= ([\d.]+)% of billback\+MCB dollars", text("A4.31")).group(1)) / 100
    n, over = 40_000, tc.overbilled(B)
    events = [mcb(i) for i in range(n)]
    marks = {e.event_id: m for e in events if (m := cal.mark(e.sku, e.account, e.first, B))}
    got = sum(sum(tc.parts(c.amount, c.reasons, over).values()) for c in tc.claims(events, marks, B)) / sum(tc.event_cost(e, B)[tc.MCB] for e in events)
    assert got == pytest.approx(want, abs=5 * (want / n) ** 0.5)


ORDERS = {"R1": [(date(2024, 3, 1), "O1", {"S0"}), (date(2024, 3, 9), "O2", {"S9"})], "R2": [(date(2024, 4, 2), "O3", {"S9"}), (date(2024, 4, 9), "O4", {"S9"})]}
ROOM = {"R1": 100.0, "R2": 100.0, "R3": 100.0}
PAID = [("R1", "RET-KROGER", date(2024, 4, 20)), ("R2", "RET-KROGER", date(2024, 5, 20)), ("R3", "RET-KROGER", date(2024, 4, 1))]


@pytest.mark.parametrize("day,lands", [(date(2024, 3, 30), ("O1", "R1", date(2024, 4, 20))), (date(2024, 4, 20), ("O1", "R1", date(2024, 4, 20))),
                                       (date(2024, 4, 21), ("O4", "R2", date(2024, 5, 20))), (date(2024, 5, 21), None)])
def test_a_claim_is_taken_from_the_first_payment_from_its_day_on(day, lands):
    """R3 pays no shipped order, so nothing is taken from it; no payment after the last one."""
    c = tc.Claim("E0", "RET-KROGER", "S0", day, 5.0)
    assert [x[1:] for x in tc.placed([c], PAID, ORDERS, ROOM)] == ([lands] if lands else [])
    assert tc.placed([c], [(r, "RET-WALMART", d) for r, _a, d in PAID], ORDERS, ROOM) == []


def test_a_claim_with_no_room_waits_for_the_next_payment_whoever_is_wrong():
    """In the order of their days, the earlier claim first; what fits still goes on a payment a bigger one passed over. Which claims are
    wrong moves nothing."""
    def landed(reasons):
        found = [tc.Claim(f"E{i}", "RET-KROGER", "S0", FIRST + timedelta(i), v, r) for i, (v, r) in enumerate(zip((70.0, 60.0, 30.0, 50.0), reasons))]
        got = tc.placed(reversed(found), PAID, ORDERS, ROOM)
        tc.check_the_card([(rem, c.amount) for c, _o, rem, _d in got], ROOM)
        return [(c.event_id, order, rem, day) for c, order, rem, day in got]
    right, wrong = (), (tc.PHANTOM,)
    want = [("E0", "R1"), ("E1", "R2"), ("E2", "R1")]           # the last finds no payment with room before the account's end
    assert [(e, rem) for e, _o, rem, _d in landed([right] * 4)] == want
    assert all(landed(r) == landed([right] * 4) for r in ([wrong] * 4, [right, wrong] * 2, [wrong, right] * 2, [(tc.WRONG,), right, right, wrong]))


def test_no_claim_is_taken_after_the_ledgers_last_day():
    c = tc.Claim("E0", "RET-KROGER", "S0", FIRST, 5.0)
    assert tc.placed([c], [("R1", "RET-KROGER", tc.LEDGER_END + timedelta(1))], ORDERS, ROOM) == []


def test_claims_over_their_payments_allowance_stop_the_run():
    tc.check_the_card([("R1", 60.0), ("R1", 40.0)], {"R1": 100.0})
    with pytest.raises(RuntimeError, match="R1"):
        tc.check_the_card([("R1", 60.0), ("R1", 40.01), ("R2", 1.0)], {"R1": 100.0, "R2": 1.0})


@pytest.mark.parametrize("module,rem,ded", [
    (seed_retailer, [("R-1", "RET-KROGER", "2024-04-20", "PDF", 1000.0, 0, 0, "clear")], lambda v, i: (i, "RET-KROGER", "O1", "R-1", "x", None, v, "", "", False)),
    (seed_distributor, [("R-1", "DIST-KEHE", "2024-04-20", 1000.0, 0, 0)], lambda v, i: (i, "DIST-KEHE", "O1", "R-1", "x", v, ""))])
def test_a_payment_is_the_same_to_the_cent_with_and_without_the_claims_inside_it(module, rem, ded, monkeypatch):
    """As the seeders call it: the claims are left out of what the payment takes. Counted again, they move the net."""
    monkeypatch.setattr(module, "keyed_rng", lambda *_: SimpleNamespace(gauss=lambda *_: 0.02))
    run = lambda rows: module.finalize_remittances(rem, {"R-1": (rem[0][1], 2024, 3)}, rows, [])[0]  # noqa: E731
    other, claim = ded(30.0, "D1"), ded(12.34, "D2")
    assert run([d for d in (other, claim) if d[0] != "D2"]) == run([other]) != run([other, claim])


@pytest.mark.parametrize("module,channel,account,remittance,meta", [
    (seed_retailer, "retailer", "RET-KROGER", lambda r, d: (r, "RET-KROGER", d, "PDF", 1000.0, 0, 0, "clear"), 8),
    (seed_distributor, "distributor", "DIST-KEHE", lambda r, d: (r, "DIST-KEHE", d, 1000.0, 0, 0), 6)], ids=["retailer", "distributor"])
def test_on_both_carriers_claims_that_do_not_fit_one_payment_go_on_the_next(module, channel, account, remittance, meta, monkeypatch):
    """As the seeder calls it: the room is the allowance the payment itself will carry, and the check that stops the run passes."""
    rows = [remittance("R-1", "2024-04-20"), remittance("R-2", "2024-05-20")]
    monkeypatch.setattr(module, "keyed_rng", lambda *_: SimpleNamespace(gauss=lambda *_: 0.02))
    settled = module.finalize_remittances(rows, {"R-1": (account, 2024, 3), "R-2": (account, 2024, 4)}, [], [])[0]
    room = {r[0]: r[meta] for r in settled}
    assert room["R-1"] > 0 == round(room["R-1"] - room["R-2"], 2)
    big = round(room["R-1"] * 0.7, 2)
    monkeypatch.setattr(tc, "plan", lambda *_: [tc.Claim(f"E{i}", account, "S", FIRST, big, r) for i, r in enumerate([(), (tc.PHANTOM,)])])
    orders = [("O1", account, "PO1", "2024-03-01", None), ("O2", account, "PO2", "2024-04-01", None)]
    got = tc.taken(None, channel, orders, {"O1": 1000.0, "O2": 1000.0}, {"O1": "R-1", "O2": "R-2"}, {"O1": {"S"}, "O2": {"S"}}, rows, room, B)
    assert [(c.event_id, order, rem) for c, order, rem, _d in got] == [("E0", "O1", "R-1"), ("E1", "O2", "R-2")]
    tc.check_the_card([(rem, c.amount) for c, _o, rem, _d in got], room)
    with pytest.raises(RuntimeError):
        tc.check_the_card([("R-1", c.amount) for c, *_ in got], room)


def test_the_ledger_costs_each_error_on_a_claim_at_its_own_part():
    over = tc.overbilled(B)
    row = lambda i, reason, amount: (i, "retailer", "retailer", reason, LAST, None, None, "O1", amount)  # noqa: E731
    whole = round(100 * (1 + over), 2)
    rows = [row("D1", tc.PHANTOM, whole), row("D1", tc.WRONG, whole), row("D2", tc.WRONG, whole), row("D3", "short_ship", 40.0)]
    costs = [r[-1] for r in seed_assessment.by_error(rows, B)]
    assert costs == pytest.approx([100.0, whole - 100, whole - 100, 40.0])
    named = [seed_assessment.deduction_error(*r, key=r[0]) for r in seed_assessment.by_error(rows, B)]
    seed_assessment.injection.draw([n.error for n in named])           # two errors on one deduction draw two fates
    assert all(sum(c.amount for c in n.consequences) == pytest.approx(n.error.cost) for n in named)


def test_the_ledger_names_a_trade_claim_by_what_went_wrong_and_types_it_as_trade():
    for reason in tc.REASONS:
        e = seed_assessment.deduction_error("DD-1", "distributor", "distributor", reason, LAST, None, None, "O1", 5.0, key="DD-1").error
        assert (e.error_type, e.deduction_type, e.cost) == (reason, tc.KIND, 5.0) and tc.KIND in seed_config.DEDUCTION_TYPES
    assert seed_assessment.deduction_error("DD-1", "distributor", "distributor", "overage", LAST, None, None, "O1", 5.0, key="DD-1").error.deduction_type == "overage"


def test_what_an_account_paid_for_its_sales_is_its_invoices_over_its_sales_at_wholesale():
    sales = {"A": SimpleNamespace(units={"S": {date(2024, 1, 6): 10.0, date(2025, 1, 4): 5.0}})}
    assert tc.bought(sales, {("A", 2024): 40.0}, lambda *_: 2.0) == {("A", 2024): 2.0, ("A", 2025): 0.0}


def test_one_events_draws_turn_on_nothing_but_itself():
    alone, among = tc.claims([mcb(7)], {"E7": cal.PHANTOM}, B), tc.claims([mcb(i) for i in range(20)], {"E7": cal.PHANTOM}, B)
    assert [c for c in among if c.event_id == "E7"] == alone and Counter(c.event_id for c in alone)["E7"] >= 1


def test_the_bridge_names_every_line_and_shows_what_is_left_at_full_size():
    spent, card = {tc.BILLBACK: 50.0, tc.OFF_INVOICE: 10.0, tc.SCAN_DOWN: 8.0}, 150.0
    got = tc.bridge("RET-WALMART", 1000.0, spent, card)
    assert got["everyday allowance (A4.13)"] == 30 and got["ad, display and other coop (A4.13)"] == 15 and got["swell in lieu of returns (A4.30, A11.13)"] == 0
    assert list(got)[-1] == "shortfall" and got["shortfall"] == pytest.approx(150 - 50 - 10 - 8 - 30 - 15) and sum(got.values()) == pytest.approx(card)
    assert tc.bridge("DIST-UNFI", 1000.0, {tc.MCB: 60.0}, card)["swell in lieu of returns (A4.30, A11.13)"] == pytest.approx(17.5)
    assert tc.bridge("RET-KROGER", 1000.0, {tc.BILLBACK: 200.0}, card)["shortfall"] < 0          # too much trade shows too


def test_the_bridges_rates_are_the_rows_own():
    band = lambda pattern, row: tuple(float(x) for x in re.search(pattern, text(row)).groups())  # noqa: E731
    assert tuple(tc.A413_EVERYDAY.values()) == band(r"EDLP allowance \(Walmart\) (\d+)% of gross", "A4.13")
    assert tc.A413_COOP == band(r"coop/MDF (\d+)-(\d+)% of gross", "A4.13")
    assert tc.A430_SWELL == band(r"swell allowance ([\d.]+)-([\d.]+)% of purchases", "A4.30")


class World:
    """A cursor over one event and one window, answering by what each query reads."""
    def __init__(self):
        self.costs, self.rows = [], []

    def execute(self, sql, *_):
        ev = ("P1", "RET-KROGER", "S", date(2024, 3, 3), date(2024, 3, 9))
        win = ("M1", "DIST-KEHE", "S", date(2024, 3, 1), date(2024, 3, 31))
        self.rows = ([("P1", date(2024, 3, 9), 100)] if "on_deal" in sql else
                     [(*ev, tc.BILLBACK)] if "funding_mechanism" in sql and "promo_id, retailer_id" in sql else
                     [(win[0], win[1], *win[2:], 0.11)] if "mcb_id, distributor_id" in sql else [])

    def fetchall(self):
        return self.rows

    def executemany(self, sql, rows):
        assert "promo_cost" in sql
        self.costs += rows


def test_a_whole_plan_prices_each_event_on_what_the_account_paid(monkeypatch, right_rates):
    """100 units on deal at $2 wholesale, bought at half the dollars the sales come to; the window sells 40 a week."""
    week = {"S": {date(2024, 3, 9): 40.0, date(2024, 4, 6): 60.0}}
    monkeypatch.setattr(tc.response, "RESPONSE_ON", True)
    monkeypatch.setattr(cal, "MARKS_ON", True)
    monkeypatch.setattr(tc, "wholesale_price", lambda *_: 2.0)
    monkeypatch.setattr(tc.bought, "__defaults__", (lambda *_: 2.0,))
    monkeypatch.setattr(tc.seed_orders, "load_sales", lambda cur: {a: SimpleNamespace(units=week) for a in ("RET-KROGER", "DIST-KEHE")})
    monkeypatch.setattr(tc, "drawn_marks", lambda cur, b: {"P1": cal.PHANTOM, "M1": cal.DOUBLE_FUNDED})
    cur, invoiced = World(), {("RET-KROGER", 2024): 100.0, ("DIST-KEHE", 2024): 100.0}
    retail, dist = (tc.plan(cur, ch, invoiced, B) for ch in ("retailer", "distributor"))
    billback, scan = tc.event_cost(event(value=100.0), B).values()
    assert cur.costs == [(pytest.approx(billback + scan), "P1")]
    assert [(c.amount, c.reasons) for c in retail] == [(pytest.approx(billback), (tc.PHANTOM,))]
    assert [(c.amount, c.reasons) for c in dist] == [(pytest.approx(40 * 2 * 0.5 * 0.11), r) for r in ((), (tc.DOUBLE,))]


def test_a_seeders_rows_place_each_claim_on_a_shipped_order_and_a_payment(monkeypatch):
    """O2 never shipped: it is invoiced nothing, and no claim comes off it."""
    seen = {}
    monkeypatch.setattr(tc, "plan", lambda cur, ch, invoiced, b: seen.update(invoiced) or [tc.Claim("E", "RET-KROGER", "S", date(2024, 3, 9), 7.0)])
    orders = [("O1", "RET-KROGER", "PO1", "2024-03-01", None), ("O2", "RET-KROGER", "PO2", "2024-03-20", None), ("O3", "RET-KROGER", "PO3", "2023-12-30", None)]
    got = tc.taken(None, "retailer", orders, {"O1": 50.0, "O3": 9.0}, {"O1": "R1", "O3": "R0"}, {"O1": {"S"}, "O3": {"S"}},
                   [("R0", "RET-KROGER", "2024-01-30", "PDF"), ("R1", "RET-KROGER", "2024-04-10", "PDF")], {"R0": 9.0, "R1": 9.0}, B)
    assert [x[1:] for x in got] == [("O1", "R1", date(2024, 4, 10))] and seen == {("RET-KROGER", 2024): 50.0, ("RET-KROGER", 2023): 9.0}


MARTS = Path(__file__).resolve().parents[1] / "cinderhaven" / "models" / "marts"
SWITCH = re.compile(r"\{% if var\('trade_claims_on'\) %\}(.*?)(?:\{% else %\}(.*?))?\{% endif %\}", re.S)


def compiled(name: str, on: bool) -> str:
    return SWITCH.sub(lambda m: m[1] if on else m[2] or "", next(MARTS.parent.rglob(f"{name}.sql")).read_text(encoding="utf-8"))


def test_the_marts_switch_is_the_seeders():
    project = yaml.safe_load((MARTS.parents[1] / "dbt_project.yml").read_text(encoding="utf-8"))
    assert project["vars"]["trade_claims_on"] is tc.CLAIMS_ON


@pytest.mark.parametrize("name,claims_left_out", [("mart_channel_contribution", 2), ("mart_retailer_reconciliation", 1), ("mart_distributor_reconciliation", 1),
                                                  ("fct_retailer_payments", 1), ("fct_distributor_payments", 1), ("int_loaded_contribution_by_sku", 1)])
def test_a_mart_takes_trade_from_the_card_and_a_claim_only_inside_it(name, claims_left_out):
    on, off = compiled(name, True), compiled(name, False)
    assert "{%" not in on + off and "promo_billback" not in off and on.count("deduction_type <> 'promo_billback'") == claims_left_out
    if name == "mart_channel_contribution":
        for text in (on, off):      # one basis, the orders' accrual, whatever the switch says (owner, 2027-01-01)
            assert "promo_cost" not in text and [f"(select sum(trade_allowance) from {{{{ ref('stg_{c}_orders') }}}})" in text for c in ("retailer", "distributor")] == [True, True]
        assert on.count("sum(trade_allowance - order_trade_allowance)") == 1 == off.count("sum(trade_allowance - order_trade_allowance)")   # A4.15's, small accounts


@pytest.mark.parametrize("retailer_trade,taken_off,found", [(10, 10, []), (0, 0, ["Retailer"]), (None, 0, ["Retailer"]), (10, 0, ["Retailer"])])
def test_the_trade_check_finds_a_margin_that_stopped_counting_the_allowance(retailer_trade, taken_off, found):
    """assert_wholesale_trade_is_counted.sql on a planted table: trade as 0, trade blank, and trade shown but left out of the margin."""
    sql = re.sub(r"\{\{ ref\('(\w+)'\) \}\}", r"\1", (MARTS.parents[1] / "tests" / "assert_wholesale_trade_is_counted.sql").read_text(encoding="utf-8"))
    with sqlite3.connect(":memory:") as con:
        con.executescript("""create table stg_retailer_orders (trade_allowance); insert into stg_retailer_orders values (4), (6);
            create table stg_distributor_orders (trade_allowance); insert into stg_distributor_orders values (5);
            create table mart_channel_contribution (channel, total_trade_spend, contribution_margin, contribution_before_allowance);
            insert into mart_channel_contribution values ('Distributor', 5, 20, 25), ('DTC', 0, 7, 7);""")
        con.execute("insert into mart_channel_contribution values ('Retailer', ?, 30, ?)", (retailer_trade, 30 + taken_off))
        assert [r[0] for r in con.execute(sql)] == found


def test_a_promotion_cost_that_is_missing_is_never_printed_as_0():
    gather = (MARTS.parents[2] / "sql" / "canonical_gather.sql").read_text(encoding="utf-8")
    line = next(p for p in gather.split("UNION ALL") if "'trade.promotional_spend.'" in p)
    assert "WHERE EXISTS (SELECT 1 FROM raw.promotions WHERE promo_cost IS NOT NULL)" in line
    for name, column in (("int_loaded_contribution_by_sku", "trade_spend"), ("int_shelf_space_cost_by_sku", "annual_promo_cost")):
        assert re.search(rf"case when \(select count\(promo_cost\)[^\n]* then coalesce\(\w+\.total_promo_cost, 0\) end as {column},", compiled(name, False))


def test_every_canon_deduction_figure_leaves_trade_claims_out():
    """Each line that prints one, by the dbt column that marks a claim. Three keys keep their meaning: two leave billbacks out by type, one is retired."""
    gather = re.sub(r"--[^\n]*", "", (MARTS.parents[2] / "sql" / "canonical_gather.sql").read_text(encoding="utf-8"))
    batch = next(s for s in gather.split(";") if "deductions.cross_channel_uncontested_total" in s)
    assert batch.count("NOT inside_trade_allowance") == 1 and batch.count("NOT d.inside_trade_allowance") == 3 and "SUM(disp.disputed_amount)" in batch
    printed = [p for p in gather.replace(batch, "").split("UNION ALL") if re.search(r"'deductions(_recovery)?\.", p)]
    left_in = [p for p in printed if not re.search(r"NOT (\w\.)?inside_trade_allowance", p)]
    assert len(printed) >= 9 and [re.search(r"'(deductions[.\w]+)\.'", p)[1] for p in left_in] == ["deductions.promo_billback", "deductions.operational_waste_ex_billback"]
    assert "WHERE NOT EXISTS" in left_in[0] and "trade.claims_inside_allowance_" in gather


def test_a_claim_is_marked_inside_the_allowance_only_once_the_claims_are_on():
    on, off = compiled("int_all_deductions", True), compiled("int_all_deductions", False)
    assert on.count("deduction_type = 'promo_billback' as inside_trade_allowance") == 2 == off.count("false as inside_trade_allowance")
