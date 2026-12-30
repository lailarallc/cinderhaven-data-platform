"""The assessment, without a database (plan U11 slice 6a): which events a partner charges for, at what price, and what is recorded.

Every rule is a function that lists what is wrong, run on the module's own output and then on a planted break it must catch. The loads
are invented for the test or are po_world's made-up sales. No message holds a count or a value of an injected error."""
from __future__ import annotations

import math
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import po_world  # noqa: E402
import realism_bundle  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_config as c  # noqa: E402
import seed_deductions as sd  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import price_invariants as pi  # noqa: E402
import r7_ledger_check as r7  # noqa: E402
import seed_retailer  # noqa: E402
import bucket3 as b3  # noqa: E402
from bucket3 import value_problems  # noqa: E402

B = realism_bundle.load()
G10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
Z = 5  # contract: not a registry value -- a right world strays this far under once in a million readings
WALMART, KROGER, COSTCO, REGIONAL = "RET-WALMART", "RET-KROGER", "RET-COSTCO", "RET-REGIONAL"
SPROUTS, UNFI, KEHE = "RET-SPROUTS", "DIST-UNFI", "DIST-KEHE"
DAY, LAST = timedelta(days=1), inj.LEDGER_END


def made(account: str, n: int, late: int = 0, **other) -> list[sa.Load]:
    day = date(2024, 3, 1)
    return [sa.Load(**{**dict(account=account, order_id=f"O-{account}-{i}", shipment_id=f"S-{account}-{i}", shipped=day,
                              arrived=day + timedelta(days=3), late=late, lines=(("A", 100, 100), ("B", 40, 40), ("C", 50, 0)),
                              price={"A": 4.0, "B": 30.0, "C": 9.0}), **other}) for i in range(n)]


def on_the_edge(account: str, late: int = 2, n: int = 3000) -> list[sa.Load]:
    """The same loads arriving on the last day anything is charged, then the day after it."""
    return [x for d in (0, 1) for x in made(account, n, late=late, arrived=LAST + d * DAY, shipped=LAST - 9 * DAY)]


def stale_on_the_edge() -> list:
    """Shipped long enough before that a deduction can still fall inside the window."""
    a, b = (priced_loads(400, day=LAST - 70 * DAY, arrived=LAST + d * DAY, order_id=None) for d in (0, 1))
    pos = [replace(x, order_id=f"{d}{i}") for d, (got, _) in enumerate((a, b)) for i, x in enumerate(got)]
    return sa.stale_files(pos, {x.order_id: LAST - 70 * DAY for x in pos}, B)


def off_rate(hits: int, n: int, p: float) -> bool:
    return abs(hits - n * p) > Z * math.sqrt(n * p * (1 - p)) + 1e-9


# ---------------------------------------------------------------- A6.22's chance
def test_the_chance_is_a6_22s_start_and_the_late_one_is_not_lifted_twice():
    assert [sa.chance("asn_error", a) for a in (WALMART, KROGER, COSTCO)] == pytest.approx([0.70, 0.70, 0.50])
    assert [sa.chance("miscount", a) for a in (WALMART, COSTCO, UNFI)] == pytest.approx([0.98, 0.70, 0.70])
    assert [sa.chance("late_shipment", a) for a in (WALMART, KROGER)] == [0.95, 0.95]


# ---------------------------------------------------------------- late loads
LATE = made(WALMART, 4000, late=2) + made(KROGER, 4000, late=3)
NEVER = (made(COSTCO, 300, late=2) + made(UNFI, 300, late=2) + made(WALMART, 300, late=0, shipment_id="on time")
         + made(KROGER, 300, late=2, shipment_id="not here", arrived=None)
         + made(WALMART, 300, late=2, shipment_id="empty", lines=(("A", 100, 0),)))


def late_problems(fines) -> set[str]:
    bad, seen = set(), Counter(f.load.shipment_id for f in fines)
    if any(n > 1 for n in seen.values()):
        bad.add("a load is fined twice")
    if any(not f.load.arrived or f.load.late <= 0 or not f.load.sent() or f.load.account not in (WALMART, KROGER) for f in fines):
        bad.add("a fine with nothing late behind it, or no schedule")
    for account, want in ((WALMART, 0.03 * (100 * 4.0 + 40 * 30.0)), (KROGER, 500.0 * 3)):
        mine = [f for f in fines if f.load.account == account]
        if off_rate(len(mine), 4000, 0.95):
            bad.add("not charged at 0.95")
        if any(f.amount != pytest.approx(want) for f in mine):
            bad.add("not the schedule's dollars")
    return bad


def test_a_late_load_is_fined_once_on_its_retailers_schedule():
    fines = sa.late_fines(LATE + NEVER, B)
    assert late_problems(fines) == set()
    assert fines[0].row == ("2024-03-01", WALMART, "late_delivery", "B", 48.0, fines[0].load.order_id, fines[0].load.shipment_id)


def test_a_wrong_chance_price_or_event_is_caught(monkeypatch):
    fines = sa.late_fines(LATE, B)
    assert late_problems(fines + fines[:1]) == {"a load is fined twice"}
    assert late_problems([replace(f, amount=1291.24) for f in fines]) == {"not the schedule's dollars"}
    assert late_problems(fines + [sa.Fine(NEVER[0], sa.LATE, 1.0)]) == {"a fine with nothing late behind it, or no schedule"}
    with monkeypatch.context() as mp:
        mp.setattr(sa, "chance", lambda *_: 0.80)               # the bound's edge
        assert late_problems(sa.late_fines(LATE, B)) == {"not charged at 0.95"}


def test_a_line_over_is_not_in_the_value_a_late_load_is_fined_on():
    over = made(WALMART, 1, late=1, lines=(("A", 100, 150),))[0]
    assert sa.schedule(over, B) == pytest.approx(0.03 * 100 * 4.0)


def fee_problems(fines, loads) -> set[str]:
    low, high = 100, 250                                          # A5.15
    bad = set() if len(fines) == sum(x.late > 0 for x in loads) and {f.reason for f in fines} == {"late_fee"} else {"not one a late load"}
    if any(not low <= f.amount <= high for f in fines) or abs(
            sum(f.amount for f in fines) / len(fines) - (low + high) / 2) > Z * (high - low) / math.sqrt(12 * len(fines)):
        bad.add("not A5.15's fee")
    return bad


def test_regional_charges_its_flat_fee_on_every_late_load():
    loads = made(REGIONAL, 2000, late=1) + made(REGIONAL, 500, shipment_id="on time")
    fines = sa.late_fines(loads, B)
    assert fee_problems(fines, loads) == set()
    assert fee_problems(fines[1:], loads) == {"not one a late load"}
    assert fee_problems([replace(f, amount=f.amount * 0.8) for f in fines], loads) == {"not A5.15's fee"}


# ---------------------------------------------------------------- what a load left out
def short_problems(fines, loads) -> set[str]:
    rate = {WALMART: 0.03, COSTCO: 0.03, KEHE: 0.03, UNFI: 0.02}   # A5.15, A5.16
    want = {x.shipment_id: rate[x.account] * 50 * 9.0 for x in loads if x.account in rate and x.arrived}
    bad = set() if sorted(f.load.shipment_id for f in fines) == sorted(want) else {"not one a short load at an account that fines them"}
    if any(f.amount != pytest.approx(want.get(f.load.shipment_id, f.amount), abs=0.0051) for f in fines):
        bad.add("not the rate on what did not ship")
    if any(f.row[2:4] != ("short_case_fine", "C") for f in fines):
        bad.add("not filed under the size that was short, by its own name")
    return bad


def test_a_short_load_is_fined_on_what_did_not_ship():
    loads = [x for a in (WALMART, COSTCO, KEHE, UNFI, KROGER, REGIONAL) for x in made(a, 50)] + made(COSTCO, 5, shipment_id="road", arrived=None)
    fines = sa.short_fines(loads, B)
    assert short_problems(fines, loads) == set()
    assert short_problems([replace(f, amount=f.amount * 3) for f in fines], loads) == {"not the rate on what did not ship"}
    assert short_problems(fines[1:], loads) == {"not one a short load at an account that fines them"}
    assert short_problems([replace(f, reason=sa.LATE) for f in fines], loads) == {"not filed under the size that was short, by its own name"}
    assert sa.short_fines(made(WALMART, 5, lines=(("A", 100, 100),)), B) == []


def test_a_walmart_load_late_and_short_is_fined_on_two_bases_that_share_no_case():
    """Ruling 20261223-1456, point 1: the late part on the cases that shipped, the short part on those that did not. Pricing one size at
    nothing takes it out of a fine, so a size that moved both fines would be charged twice."""
    load = made(WALMART, 1, late=2, lines=(("A", 100, 100), ("B", 40, 25), ("C", 50, 0)))[0]
    late, short = sa.schedule(load, B), sum(f.amount for f in sa.short_fines([load], B))
    assert (late, short) == (pytest.approx(0.03 * (100 * 4 + 25 * 30)), pytest.approx(0.03 * (15 * 30 + 50 * 9)))
    ordered = sum(o * load.price[s] for s, o, _ in load.lines)
    assert late + short == pytest.approx(0.03 * ordered)          # every case ordered once, and none twice
    assert {sa.TYPE[r] for r in (sa.LATE, sa.SHORT_FINE, sa.LATE_FEE)} == {"late_otif"} and len({sa.LATE, sa.SHORT_FINE, sa.LATE_FEE}) == 3


def short_pay_problems(got, loads, p) -> set[str]:
    bad = {"two rows for one line"} if len({(x.load.shipment_id, x.sku) for x in got}) < len(got) else set()
    if off_rate(len(got), len(loads), p):
        bad.add("not A6.22's chance")
    if any(x.sku != "C" or x.amount != pytest.approx(450.0) for x in got):
        bad.add("not what was missing")
    return bad


@pytest.mark.parametrize("account, p", ((WALMART, 0.91), (KROGER, 0.91), (COSTCO, 0.65), (UNFI, 0.65)))
def test_a_short_line_is_short_paid_once_at_its_chance(account, p, monkeypatch):
    loads = made(account, 4000)
    got = sa.short_pays(loads)
    assert short_pay_problems(got, loads, p) == set()
    assert "two rows for one line" in short_pay_problems(got + got[:1], loads, p)
    assert short_pay_problems([replace(x, amount=1.0) for x in got], loads, p) == {"not what was missing"}
    monkeypatch.setattr(sa, "chance", lambda *_: 1.0)             # and a load mostly short is never short-paid past its invoice
    assert sum(x.amount for x in sa.short_pays(made(account, 1, lines=(("A", 10, 10), ("B", 40, 0), ("C", 50, 0))))) == 40.0
    monkeypatch.setattr(sa, "chance", lambda *_: 0.80)
    assert "not A6.22's chance" in short_pay_problems(sa.short_pays(loads), loads, p)


# ---------------------------------------------------------------- ship notices
def notice_problems(fines, loads, failed) -> set[str]:
    bad = set()
    if any(f.load.shipment_id not in failed for f in fines) or len({f.load.shipment_id for f in fines}) < len(fines):
        bad.add("a fine with a good notice behind it, or two for one")
    if off_rate(len(fines), sum(x.shipment_id in failed for x in loads), 0.70 if loads[0].account == WALMART else 0.50):
        bad.add("not A6.22's chance")
    low, high = G10("A1017_BAND")["label_pallet_asn"]
    sigma = math.log(high / low) / G10("P10_P90_Z")
    mean = G10("A1017_MEAN")["label_pallet_asn"]
    if abs(sum(f.amount for f in fines) / len(fines) - mean) > Z * mean * math.sqrt((math.exp(sigma ** 2) - 1) / len(fines)):
        bad.add("not A10.17's mean")
    return bad


@pytest.mark.parametrize("account", (WALMART, COSTCO))
def test_a_failed_ship_notice_is_fined_at_its_chance_and_price(account, monkeypatch):
    loads = made(account, 6000)
    failed = {x.shipment_id for x in loads[::2]}
    fines = sa.notice_fines(loads, failed, B)
    assert notice_problems(fines, loads, failed) == set()
    assert notice_problems(sa.notice_fines(loads, {x.shipment_id for x in loads}, B), loads, failed) >= {
        "a fine with a good notice behind it, or two for one"}
    assert "not A10.17's mean" in notice_problems([replace(f, amount=f.amount * 1.5) for f in fines], loads, failed)
    monkeypatch.setattr(sa, "chance", lambda *_: 0.60)
    assert "not A6.22's chance" in notice_problems(sa.notice_fines(loads, failed, B), loads, failed)


# ---------------------------------------------------------------- miscounts
def miscount_problems(got, loads, channel) -> set[str]:
    bad = set()
    lines = sum(1 for x in loads if x.arrived for _s, ordered, units in x.lines if units and units <= ordered)
    if off_rate(len(got), lines, {"retailer": 0.010, "distributor": 0.015}[channel]):
        bad.add("not A6.04's rate")
    if off_rate(sum(m.amount is not None for m in got), len(got), sa.chance("miscount", loads[0].account)):
        bad.add("not A6.22's chance")
    for m in got:
        ordered, came = next((o, u) for s, o, u in m.load.lines if s == m.sku)
        if not 1 <= m.units <= came or came > ordered:
            bad.add("a count of units that never came, or of units over")
        if m.amount is not None and m.amount != pytest.approx(m.units * m.load.price[m.sku]):
            bad.add("the money and the receipt disagree")
        if not 20 <= (m.day - m.load.shipped).days <= 45:
            bad.add("not A4.24's days")
    return bad


@pytest.mark.parametrize("channel, account", (("retailer", COSTCO), ("distributor", UNFI)))
def test_a_line_is_miscounted_at_its_partners_rate_and_paid_short_by_what_is_missing(channel, account, monkeypatch):
    loads = made(account, 30_000)
    got = sa.miscounts(loads, channel, B)
    assert miscount_problems(got, loads, channel) == set()
    charged = next(m for m in got if m.amount)
    assert miscount_problems([*got, replace(charged, amount=charged.amount + 1)], loads, channel) == {"the money and the receipt disagree"}
    assert "a count of units that never came, or of units over" in miscount_problems([*got, replace(charged, units=10**6)], loads, channel)
    other = {"retailer": "distributor", "distributor": "retailer"}[channel]
    assert "not A6.04's rate" in miscount_problems(sa.miscounts(loads, other, B), loads, channel)
    monkeypatch.setattr(sa, "chance", lambda *_: 0.9)
    odd = sa.miscounts(loads, channel, B)
    monkeypatch.undo()
    assert "not A6.22's chance" in miscount_problems(odd, loads, channel)


def test_nobody_miscounts_a_load_on_the_road_a_line_over_or_one_already_explained():
    assert sa.miscounts(made(COSTCO, 3000, arrived=None), "retailer", B) == []
    assert sa.miscounts(made(COSTCO, 3000, lines=(("A", 100, 112),)), "retailer", B) == []
    loads = made(COSTCO, 3000)
    assert sa.miscounts(loads, "retailer", B)
    assert sa.miscounts(loads, "retailer", B, {(x.shipment_id, s) for x in loads for s in "AB"}) == []


def test_a_receipt_shows_the_miscount_and_nothing_else_moves():
    load = made(COSTCO, 1)[0]
    rows = [(load.shipment_id, "A", 100, None), (load.shipment_id, "B", 36, "carrier_damage"), ("other", "A", 112, None)]
    assert sa.receipts(rows, [sa.Claim(load, "A", sa.MISCOUNT, 7, None, load.shipped, load.shipped)]) == [
        (load.shipment_id, "A", 93, "receiving_miscount"), *rows[1:]]


# ---------------------------------------------------------------- what the carrier spoiled
def damage_problems(got, loads) -> set[str]:
    bad = {"a load spoiled twice"} if len({x.load.shipment_id for x in got}) < len(got) else set()
    if off_rate(len(got), len(loads), 0.008):
        bad.add("not A6.04's rate")
    if off_rate(sum(x.sku == "A" for x in got), len(got), 100 / 140):
        bad.add("not picked by its share of the units")
    if off_rate(sum(x.amount is not None for x in got), len(got), sa.chance("unsaleable_at_receipt", loads[0].account)):
        bad.add("not A6.22's chance")
    came = {"A": 100, "B": 40}
    if any(not 1 <= x.units <= came.get(x.sku, 0) or x.amount and x.amount != pytest.approx(x.units * x.load.price[x.sku]) for x in got):
        bad.add("the money and the receipt disagree")
    return bad


def test_one_load_in_125_is_spoiled_on_one_line_and_deducted_at_its_chance(monkeypatch):
    loads = made(COSTCO, 60_000)
    got = sa.damages(loads, B)
    assert damage_problems(got, loads) == set()
    assert "a load spoiled twice" in damage_problems(got + got[:1], loads)
    assert "not picked by its share of the units" in damage_problems([replace(x, sku="A") for x in got], loads)
    assert "the money and the receipt disagree" in damage_problems([replace(x, units=101) for x in got], loads)
    assert sa.damages(made(COSTCO, 3000, lines=(("A", 100, 112),)), B) == [] == sa.damages(made(COSTCO, 3000, arrived=None), B)
    with monkeypatch.context() as mp:
        mp.setattr(sa, "A604_DAMAGE", 0.012)
        assert "not A6.04's rate" in damage_problems(sa.damages(loads, B), loads)
    monkeypatch.setattr(sa, "chance", lambda *_: 0.5)
    odd = sa.damages(loads, B)
    monkeypatch.undo()
    assert "not A6.22's chance" in damage_problems(odd, loads)


# ---------------------------------------------------------------- the overage fee
OVER = (("A", 100, 112), ("B", 40, 40), ("C", 50, 600))


def fee_on(mp) -> None:
    mp.setattr(sa, "OVERAGE_FEE_ON", True)
    mp.setattr(sa.seed_over_ship, "ON", True)


def overage_problems(got, loads) -> set[str]:
    want = Counter((x.shipment_id, s) for x in loads for s, ordered, units in x.lines if units > ordered)
    bad = set() if Counter((x.load.shipment_id, x.sku) for x in got) == want else {"not one fee a line over"}
    low, high = G10("A1017_BAND")["overage"]
    sigma, paid = math.log(high / low) / G10("P10_P90_Z"), [x.amount for x in got if x.amount]
    if abs(sum(paid) / len(paid) - 156.37) > Z * 156.37 * math.sqrt((math.exp(sigma ** 2) - 1) / len(paid)):
        bad.add("not A10.17's fee")
    return bad


def test_every_line_that_ships_over_draws_one_fee_whatever_its_units(monkeypatch):
    fee_on(monkeypatch)
    loads = made(COSTCO, 3000, lines=OVER) + made(UNFI, 3000, lines=OVER)
    got = sa.overage_fees(loads, B)
    assert overage_problems(got, loads) == set()
    assert overage_problems(got[1:], loads) == {"not one fee a line over"} == overage_problems(got + got[:1], loads)
    assert overage_problems([replace(x, amount=x.units * x.load.price[x.sku]) for x in got], loads) == {"not A10.17's fee"}   # the goods, too
    assert {x.sku for x in got} == {"A", "C"} and sa.DEDUCTED_AS[got[0].reason] == "overage"


def test_the_fee_needs_its_own_switch_and_the_over_shipped_loads_one(monkeypatch):
    loads = made(COSTCO, 50, lines=OVER)
    for fee, slips in ((False, False), (True, False), (False, True)):
        with monkeypatch.context() as mp:
            mp.setattr(sa, "OVERAGE_FEE_ON", fee)
            mp.setattr(sa.seed_over_ship, "ON", slips)
            assert sa.overage_fees(loads, B) == []
    fee_on(monkeypatch)
    assert sa.overage_fees(loads, B)
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert sa.overage_fees(loads, B) == []


def test_no_fee_for_a_load_after_the_ledgers_last_day(monkeypatch):
    fee_on(monkeypatch)
    early = dict(lines=OVER, shipped=LAST - 60 * DAY)
    assert {x.load.arrived for x in sa.overage_fees([x for d in (0, 1) for x in made(COSTCO, 50, arrived=LAST + d * DAY, **early)], B)} == {LAST}
    late = sa.overage_fees(made(COSTCO, 500, lines=OVER, shipped=LAST - 30 * DAY, arrived=LAST - 27 * DAY), B)
    assert any(x.amount for x in late) and all(x.day <= LAST for x in late if x.amount) and any(x.amount is None for x in late)


# ---------------------------------------------------------------- the last day
@pytest.mark.parametrize("stream, draw", (
    ("late fine", lambda: sa.late_fines(on_the_edge(WALMART), B)),
    ("late fee", lambda: sa.late_fines(on_the_edge(REGIONAL), B)),
    ("short-case fine", lambda: sa.short_fines(on_the_edge(COSTCO), B)),
    ("ship notice", lambda: sa.notice_fines(on_the_edge(WALMART), {x.shipment_id for x in on_the_edge(WALMART)}, B)),
    ("damage", lambda: sa.damages(on_the_edge(COSTCO), B)),
    ("miscount", lambda: sa.miscounts(on_the_edge(COSTCO), "retailer", B)),
    ("stale file", lambda: stale_on_the_edge())))
def test_nothing_after_the_ledgers_last_day_is_an_error_or_draws_a_charge(stream, draw, monkeypatch):
    """Ruling 20261223-1530: a load that arrives in January 2026 stays late, and unspoiled, uncounted and unfined."""
    days = {x.load.arrived for x in draw()}
    assert days == {LAST}, stream
    monkeypatch.setattr(inj, "LEDGER_END", c.WINDOW_END)          # with the rule gone, January's loads are charged
    assert {x.load.arrived for x in draw()} == {LAST, LAST + DAY}, stream


def test_no_deduction_is_written_after_the_ledgers_last_day():
    stale = sa.stale_files(*priced_loads(400, day=LAST - 60 * DAY), B)           # half of these would be deducted in January: none is stale
    assert stale and all(x.day <= LAST for x in stale)
    late = [replace(x, shipped=inj.LEDGER_END - 25 * DAY, arrived=inj.LEDGER_END - 22 * DAY) for x in made(COSTCO, 30_000)]
    for got in (sa.short_pays(late), sa.miscounts(late, "retailer", B), sa.damages(late, B)):
        charged = [x for x in got if x.amount]
        assert charged and all(x.day <= inj.LEDGER_END for x in charged)
    assert any(x.day > inj.LEDGER_END and x.amount is None for x in sa.miscounts(late, "retailer", B))
    assert max(day for *_, day in sa.own_errors(c.init_rng(9), ORDERS, TAKEN, {}, BASE, B)) <= inj.LEDGER_END


# ---------------------------------------------------------------- the wrong price tier
SKUS = [s for s, a, y in c.WHOLESALE_BY_YEAR if a == c.PRICE_ACCOUNT[SPROUTS] and y == 1]


def pos(n: int, account=SPROUTS, day=date(2024, 5, 6)) -> tuple[list, list]:
    orders, lines = [], []
    for i in range(n):
        mine = [(f"P{account}{i}", s, 10, c.wholesale_price(account, s, day)) for s in SKUS]
        lines += [(*x, round(x[2] * x[3], 2)) for x in mine]
        orders.append((mine[0][0], account, None, str(day), str(day), 10 * len(mine), round(sum(x[2] * x[3] for x in mine), 2)))
    return orders, lines


def tier_problems(wrong, lines) -> set[str]:
    bad = {"not 0.28% of hand-keyed lines"} if off_rate(len(wrong), len(lines), 0.0028) else set()
    for (_, sku), (right, keyed) in wrong.items():
        prices = sorted({c.wholesale_price(a, sku, date(2024, 5, 6)) for a in c.PRICE_ACCOUNT if a != COSTCO})
        if abs(prices.index(keyed) - prices.index(right)) != 1:
            bad.add("not the tier next door")
    both = [(k, *sa.next_tiers(SPROUTS, k[1], date(2024, 5, 6))) for k in wrong]
    ups = [wrong[k][1] == over for k, under, over in both if under and over]
    if off_rate(sum(ups), len(ups), 0.5):
        bad.add("not even")
    return bad


def test_a_hand_keyed_price_is_the_next_tiers_in_28_lines_of_10000(monkeypatch):
    orders, lines = pos(5000)
    monkeypatch.setattr(sa, "UNDERBILL_ON", True)
    wrong = sa.wrong_tiers(orders, lines)
    assert tier_problems(wrong, lines) == set()
    assert "not the tier next door" in tier_problems({k: (r, r) for k, (r, _) in wrong.items()}, lines)
    assert "not even" in tier_problems({k: v for k, v in wrong.items() if v[1] > v[0]}, lines)
    assert sa.wrong_tiers(*pos(2000, account=KROGER)) == {}                        # EDI: nobody keys it
    assert sa.wrong_tiers(*pos(2000, day=inj.LEDGER_END)) and sa.wrong_tiers(*pos(2000, day=inj.LEDGER_END + DAY)) == {}
    stale = [(o, s, u, p - 0.01, t) for o, s, u, p, t in lines]                    # another error already set this price
    assert sa.wrong_tiers(orders, stale) == {}
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert sa.wrong_tiers(orders, lines) == {}


def test_an_underbill_waits_for_its_switch(monkeypatch):
    orders, lines = pos(3000)
    assert sa.UNDERBILL_ON is False
    off = sa.wrong_tiers(orders, lines)
    assert off and all(keyed > right for right, keyed in off.values())
    monkeypatch.setattr(sa, "UNDERBILL_ON", True)
    on = sa.wrong_tiers(orders, lines)
    assert {k: v for k, v in on.items() if v[1] > v[0]} == off and len(on) > len(off)      # the switch moves no overbill


def test_the_po_is_invoiced_at_the_price_keyed_and_the_overbill_is_deducted_at_the_difference():
    orders, lines = pos(3)
    (o, sku, units, right, _), other = lines[0], lines[1]
    wrong = {(o, sku): (right, right + 1.0)}
    got_orders, got = sa.at_keyed_price(orders, lines, wrong)
    assert got[0] == (o, sku, units, right + 1.0, pytest.approx(units * (right + 1))) and got[1:] == lines[1:]
    assert got_orders[0][6] == pytest.approx(orders[0][6] + units) and got_orders[1:] == orders[1:]
    load = lambda i, **k: made(SPROUTS, 1, order_id=o, shipment_id=f"S{i}", lines=((sku, 10, k.get("sent", 8)), (other[1], 10, 10)),  # noqa: E731
                               price={sku: right + 1.0, other[1]: 1.0}, arrived=k.get("arrived", date(2024, 5, 9)))[0]
    claims = sa.overbills([load(i) for i in range(2000)], wrong, {o: date(2024, 5, 6)})
    assert len(claims) == 2000 and {(x.sku, x.units, x.occurred) for x in claims} == {(sku, 8, date(2024, 5, 6))}
    charged = [x for x in claims if x.amount]
    assert not off_rate(len(charged), 2000, 0.90) and {x.amount for x in charged} == {8.0}
    assert {x.units for x in sa.overbills([load(1, sent=12)], wrong, {o: date(2024, 5, 6)})} == {10}         # a unit over is not invoiced
    assert sa.overbills([load(1, sent=0), load(2, arrived=inj.LEDGER_END + DAY)], wrong, {o: date(2024, 5, 6)}) == []
    assert sa.overbills([load(1)], {(o, sku): (right, right - 1.0)}, {o: date(2024, 5, 6)}) == []              # an underbill draws none


# ---------------------------------------------------------------- the retailer's stale price file
def priced_loads(n: int, day=date(2024, 5, 6), account=SPROUTS, units=lambda i: 40, **other) -> tuple[list, dict]:
    """POs of eight sizes at the list in effect, each shipped whole, and each PO's day."""
    price = {s: c.wholesale_price(account, s, day) for s in SKUS[:8]}
    got = [x for i in range(n) for x in made(account, 1, **{**dict(order_id=f"P{day}{i}", shipment_id=f"S{day}{i}", shipped=day + DAY, price=price,
           arrived=day + 3 * DAY, lines=tuple((s, units(i), units(i)) for s in price)), **other})]
    return got, {x.order_id: day for x in got}


def stale_problems(got, placed, due, goal=None) -> set[str]:
    bad = {"not A3.21's count"} if abs(len(got) - due) > Z * math.sqrt(due) else set()
    if len({x.load.order_id for x in got}) < len(got):
        bad.add("one PO is two errors")
    for x in got:
        ordered = {s: min(o, u) for s, o, u in x.load.lines}
        gaps = [round((x.load.price[s] - old) * ordered[s], 2) for s, old in x.old]
        if any(old != sa.WHOLESALE_BY_YEAR[s, c.PRICE_ACCOUNT[x.load.account], placed[x.load.order_id].year - 2024] for s, old in x.old):
            bad.add("not last year's list")
        if not gaps or min(gaps) <= 0 or x.amount != pytest.approx(sum(gaps)):
            bad.add("not the real difference on its own lines")
        widest = max((x.load.price[s] - sa.last_years_price(x.load.account, s, placed[x.load.order_id])) * n for s, n in ordered.items())
        if goal and (len(gaps) > 1 and abs(sum(gaps[:-1]) - goal) < abs(sum(gaps) - goal) - 0.005
                     or len(gaps) < len(ordered) and sum(gaps) < goal - widest / 2 - 0.005):
            bad.add("not the lines nearest the draw")
        if x.occurred != placed[x.load.order_id] or not 30 <= (x.day - x.load.shipped).days <= 90 or x.day > LAST:
            bad.add("not A4.24's days, or after the ledger's last")
    return bad


def test_a_stale_file_covers_whole_lines_and_deducts_their_real_difference(monkeypatch):
    loads, placed = priced_loads(4000, units=lambda i: 400)
    due = sa.stale_deductions(B)
    assert due[0] == 0 and [round(x) for x in due] == [0, 141, 184]              # the middle of 2 to 4%, on the owner's own count
    got = sa.stale_files(loads, placed, B)
    assert stale_problems(got, placed, due[1]) == set()
    assert stale_problems(got + got[:1], placed, due[1]) == {"one PO is two errors"}
    assert stale_problems([replace(x, amount=x.amount + 1) for x in got], placed, due[1]) == {"not the real difference on its own lines"}
    assert "not last year's list" in stale_problems([replace(x, old=tuple((s, p - 0.01) for s, p in x.old)) for x in got], placed, due[1])
    assert len({len(x.old) for x in got}) > 1 and len({x.old[0][0] for x in got}) == 8      # how many lines is a result, and which is drawn
    with monkeypatch.context() as mp:
        mp.setattr(sa, "A321_STALE_FILE", (4, 8))
        assert "not A3.21's count" in stale_problems(sa.stale_files(loads, placed, B), placed, due[1])
    monkeypatch.setattr(sa, "size", lambda *_: 120.0)
    assert stale_problems(sa.stale_files(loads, placed, B), placed, due[1], goal=120.0) == set()
    for wrong in (lambda steps, _goal: len(steps), lambda *_: 1):                # the whole PO, or one line, whatever was drawn
        monkeypatch.setattr(sa, "nearest", wrong)
        assert stale_problems(sa.stale_files(loads, placed, B), placed, due[1], goal=120.0) == {"not the lines nearest the draw"}


def test_the_lines_taken_come_nearest_the_draw_and_stop_at_the_whole_po():
    assert [sa.nearest([10, 10, 10], g) for g in (1, 14, 16, 25, 26, 999)] == [1, 1, 2, 2, 3, 3]


def test_a_large_po_is_no_likelier_to_be_stale():
    loads, placed = priced_loads(6000, units=lambda i: 1000 if i % 2 else 10)
    got = sa.stale_files(loads, placed, B)
    assert not off_rate(sum(x.load.lines[0][1] == 1000 for x in got), len(got), 0.5)


def test_no_stale_file_without_an_increase_or_where_another_error_set_the_price(monkeypatch):
    loads, placed = priced_loads(500)
    assert sa.stale_files(loads, placed, B)
    assert sa.stale_files(*priced_loads(500, day=date(2023, 5, 6)), B) == []
    for moved in (0.5, -0.05):                                                   # a wrong tier; the brand's own stale file
        off = [replace(x, price={s: p + moved * (s == SKUS[0]) for s, p in x.price.items()}) for x in loads]
        got = sa.stale_files(off, placed, B)
        assert got and SKUS[0] not in {s for x in got for s, _ in x.old}
    assert sa.stale_files(*priced_loads(500, lines=((SKUS[0], 40, 0),)), B) == []           # nothing was invoiced
    over = sa.stale_files(*priced_loads(500, lines=((SKUS[0], 40, 52),)), B)
    gap = c.wholesale_price(SPROUTS, SKUS[0], date(2024, 5, 6)) - sa.last_years_price(SPROUTS, SKUS[0], date(2024, 5, 6))
    assert {(x.units, x.amount) for x in over} == {(40, round(40 * gap, 2))}                                       # a unit over is not invoiced
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert sa.stale_files(loads, placed, B) == []


def test_a_size_with_no_list_last_year_is_never_stale():
    launch = next(p for p in c.LAUNCH_SKUS if p["available_from"].year == 2024 and p["sku"] not in c.DISCONTINUED)
    assert sa.last_years_price(SPROUTS, launch["sku"], date(2024, 12, 1)) is None
    assert sa.last_years_price(SPROUTS, launch["sku"], date(2025, 2, 1))
    assert sa.last_years_price(SPROUTS, SKUS[0], date(2023, 6, 1)) is None


# ---------------------------------------------------------------- the partners' own errors
ORDERS = [(f"O{i:05d}", date(2023, 1, 2) + timedelta(days=i * 1090 // 3000), date(2023, 1, 5) + timedelta(days=i * 1090 // 3000), 60_000.0, f"N{i:05d}")
          for i in range(3000)]                             # a post-audit claim is the size of a small PO
BASE = {2023: 20_000_000.0, 2024: 24_000_000.0, 2025: 28_000_000.0}
TAKEN = {(o[0], k) for o in ORDERS[::4] for k in ("short_ship", "late_otif", "label_pallet_asn")}


def own_problems(rows) -> set[str]:
    bad = {"an error where the thing really happened"} if {r[:2] for r in rows} & TAKEN else set()
    got = defaultdict(float)
    for _, kind, amount, day in rows:
        got[day.year, kind] += amount
    want = {(y, k): BASE[y] * rate * share / 100 * G10("A432_WEIGHTS")[k][0] / 100 for y, rate in zip(BASE, G10("OPDED"))
            for k, share in G10("A405_SHARE").items() if k not in ("receiving_miscount", "pricing_error", "late_otif")}     # late: real loads carry all of it
    if set(got) != set(want) or any(abs(got[k] - v) > 0.02 for k, v in want.items()):
        bad.add("not A4.32's bucket-1 dollars")
    return bad


def test_a_partners_own_errors_carry_bucket_1s_dollars_on_orders_with_nothing_wrong():
    draw = lambda **k: sa.own_errors(c.init_rng(9), ORDERS, k.get("taken", TAKEN), {}, BASE, B)  # noqa: E731
    rows = draw()
    assert own_problems(rows) == set()
    assert own_problems(draw(taken=set())) == {"an error where the thing really happened"}
    assert own_problems(rows[1:]) == {"not A4.32's bucket-1 dollars"}
    assert own_problems([*rows, (ORDERS[1][0], "late_otif", 0.05, date(2024, 5, 1))]) == {"not A4.32's bucket-1 dollars"}       # a fine for a load on time
    assert own_problems(sd.bucket_rows(c.init_rng(9), ORDERS, TAKEN, {}, BASE, B, "b1")) == {"not A4.32's bucket-1 dollars"}   # pricing too


def test_what_really_happened_is_read_off_the_load():
    load = made(COSTCO, 1, late=1)[0]
    spoiled = [sa.Claim(load, "A", sa.DAMAGE, 1, None, load.shipped, load.arrived)]
    assert sa.happened([load], spoiled, {load.shipment_id}) == {
        (load.order_id, k) for k in ("short_ship", "late_otif", "damaged_unsaleables", "label_pallet_asn")}
    assert sa.happened(made(COSTCO, 1, lines=(("A", 100, 112),))) == {("O-RET-COSTCO-0", "overage")}
    on_time = made(COSTCO, 1)
    assert sa.happened(on_time) == {("O-RET-COSTCO-0", "short_ship")}
    assert ("O-RET-COSTCO-0", "late_otif") in sa.happened(on_time, fines=sa.short_fines(on_time, B))      # a real OTIF fine is no error


def beside_problems(real, others=()) -> set[str]:
    """Types with a structural row, or a partner's own error, on a PO where that type really happened. `real` is what the two draws are told."""
    want = planted()[1]
    rows = sd.structural(c.init_rng(9), ORDERS, others, real, BASE, B) + sa.own_errors(c.init_rng(10), ORDERS, real, {}, BASE, B)
    return {k for o, k, *_ in rows if (o, k) in want}


def planted(charged_only=False) -> tuple[set, set]:
    """(what happened() names, {(order, type)} planted): half of every ten POs carry one event each, by turns charged and not."""
    loads = [made(COSTCO, 1, order_id=o[0], shipment_id=o[0], late=i % 10 == 0, lines=(("A", 100, 0 if i % 10 == 1 else 100), ("B", 40, 40)))[0]
             for i, o in enumerate(ORDERS)]
    keep = lambda i: not charged_only or i // 10 % 2 == 0  # noqa: E731
    pick = lambda n: [x for i, x in enumerate(loads) if i % 10 == n and keep(i)]  # noqa: E731
    claims = [sa.Claim(x, None if why == sa.STALE_FILE else "A", why, 1, 5.0 if i % 2 else None, x.shipped, x.shipped)
              for n, why in ((2, sa.DAMAGE), (3, sa.MISCOUNT), (4, sa.STALE_FILE)) for i, x in enumerate(pick(n))]
    want = {(x.order_id, k) for n, k in enumerate(("late_otif", "short_ship", "damaged_unsaleables", "receiving_miscount", "pricing_error", "pricing_error",
                                                   "label_pallet_asn")) for i, x in enumerate(loads) if i % 10 == n}
    real = sa.happened([x for i, x in enumerate(loads) if keep(i)], claims, failed={x.shipment_id for x in pick(6)}, wrong={(x.order_id, "A"): (4.0, 5.0) for x in pick(5)})
    return real, want


def test_no_structural_row_and_no_error_of_a_partners_stands_beside_a_real_event_charged_or_not():
    """Owner queue 20261223-2015. Told of the charged events alone, as bucket 3 was before, or not of the damage, the draws land on them."""
    real, want = planted()
    assert real == want and beside_problems(real) == set()
    drawn = {k for _, k in want} - set(sd.EVENTS_ONLY)
    assert "late_otif" in {k for _, k in want} - drawn
    assert beside_problems(planted(charged_only=True)[0]) == drawn
    for kind in drawn:
        assert beside_problems({x for x in real if x[1] != kind}) == {kind}


def test_a_charge_of_a_type_the_list_does_not_name_stops_the_seeder(monkeypatch):
    """A new event writer that happened() was not told of. Agreed charges have no event and pass."""
    real, _ = planted()
    late = next(x for x in sorted(real) if x[1] == "late_otif")
    assert beside_problems(real, [(*late, 5.0), (ORDERS[7][0], "slotting", 5.0), (ORDERS[7][0], "promo_billback", 5.0)]) == set()
    with pytest.raises(RuntimeError, match=r"^\['spoilage_shortdated'\]: charged for an event"):
        beside_problems(real, [(ORDERS[7][0], "spoilage_shortdated", 5.0)])
    monkeypatch.setitem(sa.DEDUCTED_AS, "spoiled in store", "spoilage_shortdated")       # told through the writers' own map, both sets follow
    claim = sa.Claim(made(COSTCO, 1)[0], "A", "spoiled in store", 1, 5.0, DAY + date(2024, 3, 1), date(2024, 3, 1))
    assert (claim.load.order_id, "spoilage_shortdated") in sa.happened([], [claim]) and "spoilage_shortdated" in sa.event_types()


def test_the_spike_gate_leaves_out_each_type_an_event_is_charged_as(monkeypatch):
    rows = [(k, 5.0, date(2024, 1, 1)) for k in G10("A1017_MEAN")]
    left = lambda: {k for k, *_ in b3.calendar_rows(B, rows)}  # noqa: E731
    monkeypatch.setattr(sa, "OVERAGE_FEE_ON", False)
    assert left() == {"other", "post_audit", "overage"}
    fee_on(monkeypatch)
    assert left() == {"other", "post_audit"}                                         # by rule, with no edit
    monkeypatch.setattr(sa, "SHORT_DATED_ON", False)
    assert left() == {"spoilage_shortdated", "other", "post_audit"}


def test_the_world_with_no_errors_has_no_miscount_no_damage_and_no_error_of_a_partners(monkeypatch):
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert sa.miscounts(made(COSTCO, 3000), "retailer", B) == [] == sa.own_errors(c.init_rng(9), ORDERS, set(), {}, BASE, B)
    assert sa.errors(None) == [] == sa.damages(made(COSTCO, 3000), B)
    assert sa.late_fines(LATE, B) and sa.short_pays(LATE) and sa.short_fines(LATE, B)       # late and short in that world too


# ---------------------------------------------------------------- the two seeders, end to end
@pytest.fixture(scope="module")
def built():
    import contextlib
    import io
    said, draw = io.StringIO(), sd.structural

    def kept(*args):
        STRUCTURAL.append(draw(*args))
        return STRUCTURAL[-1]
    STRUCTURAL.clear()
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(said):
        mp.setattr(sd, "structural", kept)
        world = po_world.build(mp)
    return world, said.getvalue()


STRUCTURAL: list = []           # bucket 3's rows as each seeder drew them in `built`, the retailers' first: raw does not say which rows they are


def split_problems(world) -> set[str]:
    """Channels where bucket3.structural_rows, on the tables as written, is not bucket 3's own rows."""
    tables = {t: world[t] for t in ("truth.deduction_errors", *(f"raw.{c}_{x}" for c in b3.CARRIERS for x in ("deductions", "shipments", "shipment_lines")))}
    cur, agreed = po_world.Sql(tables), set(sd.TERMS)
    return {ch for ch, drawn in zip(b3.CARRIERS, STRUCTURAL, strict=True)
            if sorted(r for r in b3.structural_rows(cur, ch) if r[0] not in agreed) != sorted((k, float(v), d) for _, k, v, d in drawn)}


def test_bucket_3_puts_no_short_ship_on_an_order_with_a_short_line_so_the_order_tells_its_rows_from_the_plants(built):
    """Owner queue 20261223-2358, point 7. Every row, not a share: the split gives back exactly what bucket 3 drew, in both channels."""
    world = built[0]
    for ch, drawn in zip(b3.CARRIERS, STRUCTURAL, strict=True):
        order = {s["shipment_id"]: s["order_id"] for s in world[f"raw.{ch}_shipments"]}
        short = {order[r["shipment_id"]] for r in world[f"raw.{ch}_shipment_lines"] if int(r["units_shipped"]) < int(r["units_ordered"])}
        mine = {o for o, k, *_ in drawn if k == sa.SHORT}
        assert mine and short and not mine & short, ch
        assert {r["order_id"] for r in world[f"raw.{ch}_deductions"] if r["deduction_type"] == sa.SHORT} & short, f"{ch}: no short-pay to tell apart"
    assert split_problems(world) == set()


def test_one_short_ship_of_bucket_3s_on_a_short_order_or_one_short_pay_off_it_breaks_the_split(built):
    world = built[0]
    order = {s["shipment_id"]: s["order_id"] for s in world["raw.retailer_shipments"]}
    short = {order[r["shipment_id"]] for r in world["raw.retailer_shipment_lines"] if int(r["units_shipped"]) < int(r["units_ordered"])}
    named, whole = {e["deduction_id"] for e in world["truth.deduction_errors"]}, next(o for o in order.values() if o not in short)
    for on_short, goes_to in ((False, min(short)), (True, whole)):
        moved = broken(world, "raw.retailer_deductions", lambda r: r["deduction_type"] == sa.SHORT and r["deduction_id"] not in named
                       and (r["order_id"] in short) == on_short, order_id=goes_to)
        assert split_problems(moved) == {"retailer"}


def beside_real_events(world, ch: str) -> set[str]:
    """Types whose row stands, with no event of its own, on an order where raw or truth shows that type happened. Not the plant's shorts: raw
    does not say which short-pay is whose (the planted test above does)."""
    ships = {s["shipment_id"]: s for s in world[f"raw.{ch}_shipments"]}
    real = {(f["order_id"], "late_otif") for f in world[f"raw.{ch}_chargebacks"] if f["reason"] in (sa.LATE, sa.LATE_FEE)}
    kinds = {"late_shipment": "late_otif", sa.MISCOUNT: sa.MISCOUNT}
    real |= {(ships[e["row_key"][0]]["order_id"], kinds[e["event_type"]]) for e in world["truth.uncharged_events"]
             if e["event_type"] in kinds and e["row_key"][0] in ships}
    if ch == "retailer":
        real |= {(s["order_id"], "label_pallet_asn") for s in ships.values() if not (s["asn_sent"] == "True" and s["asn_sent_late"] == "False")}
        real |= {(ships[r["shipment_id"]]["order_id"], "receiving_miscount" if r["discrepancy_reason"] == sa.MISCOUNT else "damaged_unsaleables")
                 for r in world["raw.retailer_receipt_lines"] if r["discrepancy_reason"]}
        real |= {(r["order_id"], "pricing_error") for r in world["raw.retailer_order_lines"] if float(r["unit_price"]) > float(r["po_unit_price"])}
    events = {e["deduction_id"] for e in world["truth.deduction_errors"] if e["shipment_id"] or e["error_type"] == sa.STALE_FILE}
    real |= {(d["order_id"], d["deduction_type"]) for d in world[f"raw.{ch}_deductions"] if d["deduction_id"] in events}
    return {d["deduction_type"] for d in world[f"raw.{ch}_deductions"] if d["deduction_id"] not in events and (d["order_id"], d["deduction_type"]) in real}


def world_problems(world) -> set[str]:
    bad = set()
    for ch in ("retailer", "distributor"):
        ships = {s["shipment_id"]: s for s in world[f"raw.{ch}_shipments"]}
        out = {(r["shipment_id"], r["sku"]) for r in world[f"raw.{ch}_shipment_lines"] if r["shortfall_reason"]}
        for r in world[f"raw.{ch}_chargebacks"]:
            if r["reason"] not in sa.TYPE:
                continue
            s = ships.get(r["shipment_id"])
            if ch == "distributor" and r["reason"] != "short_case_fine" or not s or s["order_id"] != r["order_id"] or not s["delivery_date"] or r["month"][:7] != s["delivery_date"][:7]:
                bad.add("a fine that names no load, or another month")
            elif r["reason"] == "asn_fine" and s["asn_sent"] == "True" and s["asn_sent_late"] == "False":
                bad.add("a notice fine on a load whose notice was good")
            elif r["reason"] == "short_case_fine" and (r["shipment_id"], r["sku"]) not in out:
                bad.add("a short-case fine on a size that was not short")
            elif s["delivery_date"] > str(inj.LEDGER_END):
                bad.add("a fine for something after the ledger's last day")
        value = defaultdict(float)
        price = {(r["order_id"], r["sku"]): float(r["unit_price"]) for r in world[f"raw.{ch}_order_lines"]}
        asked, keyed = ({(r["order_id"], r["sku"]): f(r) for r in world[f"raw.{ch}_order_lines"]} for f in (
            lambda r: float(r.get("po_unit_price", 0)), lambda r: int(r["units_ordered"])))
        for r in world[f"raw.{ch}_shipment_lines"]:
            o = ships[r["shipment_id"]]["order_id"]
            value[o] += int(r["units_shipped"]) * price[o, r["sku"]]
        spent = defaultdict(float)
        for r in world[f"raw.{ch}_deductions"]:
            spent[r["order_id"]] += float(r["amount"])
        if value_problems([(o, value[o], v) for o, v in spent.items()]):
            bad.add("an order deducted past its value")
        if beside_real_events(world, ch):
            bad.add("a structural row or a partner's own error beside a real event of its type")
        # truth's list and raw: each named deduction is there once, of the type named, and a wrong receipt agrees with its dollars
        ded = {r["deduction_id"]: r for r in world[f"raw.{ch}_deductions"]}
        short = {ships[r["shipment_id"]]["order_id"] for r in world[f"raw.{ch}_shipment_lines"] if r["shortfall_reason"]}
        mine = [r for r in world["truth.deduction_errors"] if r["deduction_id"] in ded or r["actor"] == ch]
        if len({r["deduction_id"] for r in mine}) < len(mine) or not mine:
            bad.add("a deduction is named twice, or none is")
        got = {(r["shipment_id"], r["sku"]): r for r in world.get(f"raw.{ch}_receipt_lines", ())}
        sent = {(r["shipment_id"], r["sku"]): int(r["units_shipped"]) for r in world[f"raw.{ch}_shipment_lines"]}
        for e in mine:
            d = ded.get(e["deduction_id"])
            if not d or d["deduction_type"] != sa.DEDUCTED_AS.get(e["error_type"], e["error_type"]):
                bad.add("an error names no deduction of its type")
            elif e["error_type"] == "short_ship" and d["order_id"] in short:
                bad.add("a short claimed in error on an order that was short")
            elif e["error_type"] == sa.STALE_FILE and (e["shipment_id"] or e["sku"] or e["actor"] != "retailer"):
                bad.add("a stale file is not the retailer's, or names one line")
            elif e["error_type"] == sa.WRONG_TIER:
                k = d["order_id"], e["sku"]
                if abs((price[k] - asked[k]) * min(sent[e["shipment_id"], e["sku"]], keyed[k]) - float(d["amount"])) > 0.01:
                    bad.add("an overbill's deduction is not the difference")
            elif e["error_type"] == sa.SHORT_DATED:                     # nothing is refused, so its receipt shows nothing wrong
                if float(d["amount"]) > sent[e["shipment_id"], e["sku"]] * price[d["order_id"], e["sku"]] + 0.01:
                    bad.add("a short-dated deduction over what its line was invoiced")
            elif e["shipment_id"] and got:
                line = got[e["shipment_id"], e["sku"]]
                gone = sent[e["shipment_id"], e["sku"]] - int(line["units_received"])
                if line["discrepancy_reason"] != e["error_type"] or abs(gone * price[d["order_id"], e["sku"]] - float(d["amount"])) > 0.01:
                    bad.add("a receipt and its deduction disagree")
    if pi.stale_price_problems(priced_lines(world), HISTORY):
        bad.add("a PO's prices and its pricing deduction disagree")
    return bad


HISTORY = [(s, a, date(2023 + y, 1, 1), p) for (s, name, y), p in c.WHOLESALE_BY_YEAR.items() for a, n in c.PRICE_ACCOUNT.items()
           if n == name and date(2023 + y, 1, 1) < c.DISCONTINUED.get(s, date.max)]          # raw.price_history lists a size while it is sold


def priced_lines(world) -> list:
    """Every retailer line as price_invariants reads one, but a line the brand's own file or a wrong tier priced. A PO's one deduction is
    shared over its stale lines by what each was short, so a wrong total shows on every one of them."""
    ship = {s["shipment_id"]: s["order_id"] for s in world["raw.retailer_shipments"]}
    units = {(ship[r["shipment_id"]], r["sku"]): min(int(r["units_ordered"]), int(r["units_shipped"])) for r in world["raw.retailer_shipment_lines"]}
    po = {o["order_id"]: (o["retailer_id"], date.fromisoformat(o["po_date"])) for o in world["raw.retailer_orders"]}
    ded = {r["deduction_id"]: r for r in world["raw.retailer_deductions"]}
    took = {ded[e["deduction_id"]]["order_id"]: float(ded[e["deduction_id"]]["amount"]) for e in world["truth.deduction_errors"]
            if e["error_type"] == sa.STALE_FILE and e["deduction_id"] in ded}
    rows = defaultdict(list)
    for r in world["raw.retailer_order_lines"]:
        account, day = po[r["order_id"]]
        asked, billed, now = float(r["po_unit_price"]), float(r["unit_price"]), c.wholesale_price(account, r["sku"], day)
        if billed == now:
            rows[r["order_id"]].append((r["sku"], account, day, asked, billed, units.get((r["order_id"], r["sku"]), 0)))
    out = []
    for o, mine in rows.items():
        gaps = {s: round((billed - asked) * n, 2) for s, _, _, asked, billed, n in mine}
        whole = o not in took or abs(sum(gaps.values()) - took[o]) < 0.01
        for sku, account, day, asked, billed, n in mine:
            stale = asked < billed
            out.append(pi.PricedLine(o, sku, account, day, asked, billed, n, deducted=gaps[sku] if o in took and whole else 0.0,
                                     cause=pi.RETAILER_FILE if o in took and (stale or not any(gaps.values())) else None))
    return out


def broken(world, table, pick, **change):
    rows = [dict(r) for r in world[table]]
    next(r for r in rows if pick(r)).update(change)
    return {**world, table: rows}


def test_the_built_rows_agree_with_each_other(built):
    world, _ = built
    assert world_problems(world) == set()
    assert {r["reason"] for r in world["raw.retailer_chargebacks"]} == {"late_delivery", "late_fee", "short_case_fine", "asn_fine",
                                                                          "label_fine"}
    assert {r["discrepancy_reason"] for ch in ("retailer", "small_account") for r in world[f"raw.{ch}_receipt_lines"]} == {None, sa.MISCOUNT, sa.DAMAGE}


@pytest.mark.parametrize("table, pick, change, want", (
    ("raw.retailer_chargebacks", lambda r: r["reason"] == "late_delivery", {"shipment_id": None}, "a fine that names no load, or another month"),
    ("raw.retailer_deductions", lambda r: True, {"amount": "9999999"}, "an order deducted past its value"),
    ("raw.retailer_receipt_lines", lambda r: r["discrepancy_reason"] == "receiving_miscount", {"units_received": "0"},
     "a receipt and its deduction disagree"),
    ("raw.distributor_chargebacks", lambda r: r["reason"] == "short_case_fine", {"sku": "none"}, "a short-case fine on a size that was not short"),
    ("raw.retailer_chargebacks", lambda r: r["reason"] == "late_fee", {"order_id": "none"}, "a fine that names no load, or another month"),
    ("truth.deduction_errors", lambda r: r["actor"] == "distributor", {"deduction_id": "DD-none"}, "an error names no deduction of its type")))
def test_a_broken_world_is_caught(built, table, pick, change, want):
    world = built[0]
    if table.endswith("receipt_lines"):                          # one of the lines somebody deducted for
        named = {(r["shipment_id"], r["sku"]) for r in world["truth.deduction_errors"] if r["error_type"] == sa.MISCOUNT}
        rows = [r for r in world[table] if (r["shipment_id"], r["sku"]) in named]
        pick = lambda r, k=(rows[0]["shipment_id"], rows[0]["sku"]): (r["shipment_id"], r["sku"]) == k  # noqa: E731
    assert want in world_problems(broken(world, table, pick, **change))


def test_a_short_dated_deduction_over_its_line_is_caught(built):
    world = built[0]
    sent = {(r["shipment_id"], r["sku"]): int(r["units_shipped"]) for ch in ("retailer", "distributor") for r in world[f"raw.{ch}_shipment_lines"]}
    price = {(r["order_id"], r["sku"]): float(r["unit_price"]) for r in world["raw.retailer_order_lines"]}
    ded = {r["deduction_id"]: r for r in world["raw.retailer_deductions"]}
    hit, over = next((d, sent[e["shipment_id"], e["sku"]] * price[ded[d]["order_id"], e["sku"]] + 1) for e in world["truth.deduction_errors"]
                     if e["error_type"] == sa.SHORT_DATED and (d := e["deduction_id"]) in ded)
    assert "a short-dated deduction over what its line was invoiced" in world_problems(
        broken(world, "raw.retailer_deductions", lambda r: r["deduction_id"] == hit, amount=str(over)))


def test_a_stale_files_deduction_moved_by_a_dollar_is_caught(built):
    world = built[0]
    hit = next(e["deduction_id"] for e in world["truth.deduction_errors"] if e["error_type"] == sa.STALE_FILE)
    amount = next(float(r["amount"]) for r in world["raw.retailer_deductions"] if r["deduction_id"] == hit)
    assert world_problems(broken(world, "raw.retailer_deductions", lambda r: r["deduction_id"] == hit, amount=str(amount + 1))) == {
        "a PO's prices and its pricing deduction disagree"}
    po = {o["order_id"]: (o["retailer_id"], date.fromisoformat(o["po_date"])) for o in world["raw.retailer_orders"]}
    line, old = next((r, x) for r in reversed(world["raw.retailer_order_lines"]) if int(r["units_ordered"]) and r["po_unit_price"] == r["unit_price"]
                     and (x := sa.last_years_price(po[r["order_id"]][0], r["sku"], po[r["order_id"]][1])))
    for change in ({"po_unit_price": str(old)}, {"po_unit_price": str(old), "unit_price": str(old)}):      # a stale line nobody deducted for
        spoiled = broken(world, "raw.retailer_order_lines", lambda r: r is not line and (r["order_id"], r["sku"]) == (line["order_id"], line["sku"]), **change)
        assert ("a PO's prices and its pricing deduction disagree" in world_problems(spoiled)) == ("unit_price" not in change)


def test_a_stale_file_moves_no_invoiced_dollar_and_no_fine(built):
    """Ruling 20261223-1700, condition 1: beside the same world with no stale file, only the PO's own price and what is deducted differ."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sa, "stale_files", lambda *_: [])
        clean = po_world.build(mp)
    world, less = built[0], lambda rows: [{k: v for k, v in r.items() if k != "po_unit_price"} for r in rows]
    for table in ("raw.retailer_orders", "raw.retailer_shipments", "raw.retailer_shipment_lines", "raw.retailer_receipt_lines",
                  "raw.retailer_chargebacks", "raw.distributor_order_lines", "raw.distributor_deductions", "raw.po_revisions"):
        assert world[table] == clean[table], table
    lines = "raw.retailer_order_lines"
    assert less(world[lines]) == less(clean[lines]) and world[lines] != clean[lines]
    gross = lambda w: [r["gross_amount"] for r in w["raw.retailer_remittances"]]  # noqa: E731
    assert gross(world) == gross(clean)
    assert any(float(r["po_unit_price"]) < float(r["unit_price"]) for r in world[lines])


def test_an_overbills_deduction_moved_by_a_dollar_is_caught(built):
    world = built[0]
    hit = next(e["deduction_id"] for e in world["truth.deduction_errors"] if e["error_type"] == sa.WRONG_TIER)
    amount = next(float(r["amount"]) for r in world["raw.retailer_deductions"] if r["deduction_id"] == hit)
    assert "an overbill's deduction is not the difference" in world_problems(
        broken(world, "raw.retailer_deductions", lambda r: r["deduction_id"] == hit, amount=str(amount + 1)))


def test_a_structural_row_moved_beside_a_real_event_is_caught(built):
    """Onto an uncharged event's order, and onto a charged damage's: the two bucket 3 could land on before."""
    world = built[0]
    events = {e["deduction_id"] for e in world["truth.deduction_errors"]}
    ships = {s["shipment_id"]: s["order_id"] for s in world["raw.retailer_shipments"]}
    listed = lambda kind: next(e["row_key"][0] for e in world["truth.uncharged_events"] if e["event_type"] == kind and e["target_table"].startswith("raw.retailer"))  # noqa: E731
    hurt = next(e["shipment_id"] for e in world["truth.deduction_errors"] if e["error_type"] == sa.DAMAGE and e["shipment_id"] in ships)
    late = broken(world, "raw.retailer_deductions", lambda r: r["deduction_type"] == "other" and r["deduction_id"] not in events,
                  order_id=ships[listed("late_shipment")], deduction_type="late_otif")                # none is drawn, so one is made of another
    assert beside_real_events(late, "retailer") == {"late_otif"}
    for order, kind in ((ships[listed("asn_error")], "label_pallet_asn"),
                        (listed("price_tier"), "pricing_error"), (ships[hurt], "damaged_unsaleables")):
        moved = broken(world, "raw.retailer_deductions", lambda r: r["deduction_type"] == kind and r["deduction_id"] not in events, order_id=order)
        assert beside_real_events(world, "retailer") == set() and beside_real_events(moved, "retailer") == {kind}


def test_a_good_notice_fined_is_caught(built):
    world = built[0]
    hit = next(r["shipment_id"] for r in world["raw.retailer_chargebacks"] if r["reason"] == "asn_fine")
    assert "a notice fine on a load whose notice was good" in world_problems(
        broken(world, "raw.retailer_shipments", lambda r: r["shipment_id"] == hit, asn_sent="True", asn_sent_late="False"))


def test_a_late_load_draws_no_deduction_and_no_distributor_is_paid_for_one(built):
    """One event, one row, one table: a late or short load is fined, and nothing else is ever late_otif (ruling 20261227-2200)."""
    world = built[0]
    for ch in ("retailer", "distributor"):
        fined = {r["order_id"] for r in world[f"raw.{ch}_chargebacks"] if r["reason"] in ("late_delivery", "late_fee")}
        assert not [r for r in world[f"raw.{ch}_deductions"] if r["deduction_type"] == "late_otif"]
        assert ch == "retailer" or not fined
    assert [n for n in vars(c) if n.startswith(("LATE_CB", "LATE_DED", "DIST_LATE", "SHORT_SHIP_", "DIST_SHORT_SHIP_"))] == []


def test_the_short_pays_fill_their_share_of_the_pool_and_no_fine_is_rescaled(built, monkeypatch):
    """Ruling 20261223-1456, point 1: the budget rescales the short-pays only. Twice the budget, and not one chargeback moves."""
    with pytest.MonkeyPatch.context() as mp:
        was = sd.plant_short_share
        mp.setattr(sd, "plant_short_share", lambda b: [x / 2 for x in was(b)])
        half = po_world.build(mp)
    short = lambda w: sum(float(r["amount"]) for ch in ("retailer", "distributor") for r in w[f"raw.{ch}_deductions"]  # noqa: E731
                          if r["deduction_type"] == "short_ship")
    assert short(half) < short(built[0])
    for ch in ("retailer", "distributor"):
        assert half[f"raw.{ch}_chargebacks"] == built[0][f"raw.{ch}_chargebacks"]
        assert "short_ship" not in {r["reason"] for r in built[0][f"raw.{ch}_chargebacks"]}


def test_both_seeders_deduct_the_fee_once_its_switches_are_on(built):
    """Every tenth order's lines leave a unit over. The fee is the one new kind of row, and no invoice moves."""
    over = lambda order, sku, units: units + (int(order[-1]) == 0)  # noqa: E731
    settle = po_world.settle
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(po_world, "settle", lambda m: (settle(m), fee_on(mp)))      # this calendar knows no load: they start after it is fixed
        mp.setattr(sa.seed_over_ship, "shipped", over)
        world = po_world.build(mp)
    fees = [r for r in world["truth.deduction_errors"] if r["error_type"] == sa.SLIP]
    ded = {r["deduction_id"]: r for ch in ("retailer", "distributor") for r in world[f"raw.{ch}_deductions"]}
    assert {ded[r["deduction_id"]]["order_id"][:2] for r in fees} == {"RO", "DO"}
    assert all(ded[r["deduction_id"]]["deduction_type"] == "overage" and ded[r["deduction_id"]]["order_id"][-1] == "0" for r in fees)
    assert {r["actor"] for r in fees} == {"cinderhaven_staff"} and len({(r["shipment_id"], r["sku"]) for r in fees}) == len(fees)
    assert not [r for r in built[0]["truth.deduction_errors"] if r["error_type"] == sa.SLIP]
    named = {n.consequences[0].key.get("deduction_id") for n in sa.errors(Rows(world))}
    assert not named & {r["deduction_id"] for r in fees}                         # slice 5 names the load, and the fee with it


def test_the_seeders_print_no_split_that_counts_the_errors(built):
    """A deduction total beside its trade, event and structural parts would leave the partners' own errors as the difference."""
    lines = [x for x in built[1].splitlines() if "_deductions:" in x or "miscount" in x or "own error" in x or "tier" in x or "damage" in x]
    assert len(lines) == 2 and all(x.strip().endswith("rows") and "(" not in x for x in lines)


# ---------------------------------------------------------------- what went wrong and drew no charge (owner queue 20261223-1900)
def listed(rows) -> list[tuple]:
    return [(kind, table, *key) for kind, _, _, table, _, key, _ in rows]


def test_every_event_is_either_charged_or_listed_and_never_both(monkeypatch):
    loads = made(WALMART, 2000, late=2) + made(COSTCO, 200, late=2)              # Costco has no schedule: none of its late loads is charged
    failed = {x.shipment_id for x in loads[::2]}
    fines, claims = sa.late_fines(loads, B) + sa.short_fines(loads, B) + sa.notice_fines(loads, failed, B), sa.miscounts(loads, "retailer", B)
    wrong = {(x.order_id, "A"): (3.0, 4.0) for x in loads}
    day = {x.order_id: x.shipped - DAY for x in loads}
    claims += sa.overbills(loads, wrong, day)
    claims.append(sa.Claim(loads[0], "B", sa.DAMAGE, 1, None, loads[0].arrived, loads[0].arrived))      # nobody charged for it: owed, not listed
    rows = sa.uncharged("retailer", loads, fines, claims, failed, wrong, day)
    got = listed(rows)
    assert len(set(got)) == len(got) and {r[-1] for r in rows} == {0}
    paid = ({({sa.LATE: "late_shipment", sa.NOTICE: "asn_error"}[f.reason], "raw.retailer_shipments", f.load.shipment_id) for f in fines if f.reason != sa.SHORT_FINE}
            | {(sa.MISCOUNT, "raw.retailer_receipt_lines", x.load.shipment_id, x.sku) for x in claims if x.reason == sa.MISCOUNT and x.amount}
            | {("price_tier", "raw.retailer_order_lines", x.load.order_id, x.sku) for x in claims if x.reason == sa.WRONG_TIER and x.amount})
    every = ({("late_shipment", "raw.retailer_shipments", x.shipment_id) for x in loads} | {("asn_error", "raw.retailer_shipments", s) for s in failed}
             | {(sa.MISCOUNT, "raw.retailer_receipt_lines", x.load.shipment_id, x.sku) for x in claims if x.reason == sa.MISCOUNT}
             | {("price_tier", "raw.retailer_order_lines", *k) for k in wrong})
    assert not paid & set(got) and paid | set(got) == every
    assert {k[0] for k in got} == {k[0] for k in paid}                            # each kind goes both ways here
    assert {r[1] for r in rows if r[0] == "late_shipment"} == {"carrier", "cinderhaven_staff"}
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert sa.uncharged("retailer", loads, fines, claims, failed, wrong, day) == []


def test_nothing_after_the_last_day_is_listed():
    ok, late, gone = (made(COSTCO, 1, late=2, shipped=s, arrived=a, shipment_id=i)[0] for i, s, a in (
        ("ok", LAST - DAY, LAST), ("late", LAST, LAST + DAY), ("gone", LAST + DAY, None)))
    rows = sa.uncharged("retailer", [ok, late, gone], [], [], {"ok", "late", "gone"})
    assert [(r[0], r[2], r[5]) for r in rows] == [("late_shipment", str(LAST), ["ok"]), ("asn_error", str(LAST - DAY), ["ok"]),
                                                  ("asn_error", str(LAST), ["late"])]       # its notice failed on the last day; it came late after it


def uncharged_problems(world) -> set[str]:
    """The list against raw, both ways, and against what was charged."""
    bad, seen = set(), listed([tuple(r[x] for x in sa.UNCHARGED_COLUMNS) for r in world["truth.uncharged_events"]])
    if len(set(seen)) < len(seen):
        bad.add("an event is listed twice")
    named = {(n.error.error_type, k) for n in sa.errors(Rows(world)) for k in (n.error.entity_id, *("|".join(x.key.values()) for x in n.consequences if "sku" in x.key))}
    if any((kind, "|".join(key)) in named for kind, _, *key in seen):
        bad.add("a charged event is listed")
    have = {(t, *(r[x] for x in keys)) for t in {k[1] for k in seen} for keys in ({"shipments": ["shipment_id"], "order_lines": ["order_id", "sku"]}.get(
        t.split("_", 1)[1], ["shipment_id", "sku"]),) for r in world.get(t, ())}
    if any(k[1:] not in have for k in seen):
        bad.add("an event names no raw row")
    if any(str(r["occurred_date"]) > str(LAST) or r["event_type"] == sa.DAMAGE for r in world["truth.uncharged_events"]):
        bad.add("an event after the last day, or damage")
    charged = {(e["error_type"], e["shipment_id"], e["sku"]) for e in world["truth.deduction_errors"]}
    fined = {r["shipment_id"] for r in world["raw.retailer_chargebacks"] if r["reason"] == "asn_fine"}
    want = ({(sa.MISCOUNT, "raw.retailer_receipt_lines", r["shipment_id"], r["sku"]) for r in world["raw.retailer_receipt_lines"]
             if r["discrepancy_reason"] == sa.MISCOUNT and (sa.MISCOUNT, r["shipment_id"], r["sku"]) not in charged}
            | {("asn_error", "raw.retailer_shipments", s["shipment_id"]) for s in world["raw.retailer_shipments"]
               if (s["asn_sent"], s["asn_sent_late"]) != ("True", "False") and s["ship_date"] <= str(LAST) and s["shipment_id"] not in fined})
    if want != {k for k in seen if k[0] == "asn_error" or k[1] == "raw.retailer_receipt_lines"}:
        bad.add("raw shows a miscount or a failed notice that is neither charged nor listed")
    due = {o["order_id"]: o["requested_ship_date"] for o in world["raw.retailer_orders"]}
    ship = {s["shipment_id"]: s for s in world["raw.retailer_shipments"]}
    if any(k[0] == "late_shipment" and k[1] == "raw.retailer_shipments" and k[2] in ship and not (
            ship[k[2]]["delivery_date"] and ship[k[2]]["delivery_date"] > due[ship[k[2]]["order_id"]]) for k in seen):
        bad.add("a load listed late that was not")
    return bad


def test_the_built_list_is_what_raw_shows_and_nobody_charged(built):
    world = built[0]
    assert uncharged_problems(world) == set()
    table, rows = "truth.uncharged_events", world["truth.uncharged_events"]
    of = lambda kind: next(r for r in rows if r["event_type"] == kind and r["target_table"].startswith("raw.retailer"))  # noqa: E731
    less = lambda kind: {**world, table: [r for r in rows if r is not of(kind)]}  # noqa: E731
    assert (uncharged_problems(less("asn_error")) == uncharged_problems(less(sa.MISCOUNT))
            == {"raw shows a miscount or a failed notice that is neither charged nor listed"})
    assert uncharged_problems({**world, table: [*rows, rows[0]]}) == {"an event is listed twice"}
    late = of("late_shipment")
    fined = next(r["shipment_id"] for r in world["raw.retailer_chargebacks"] if r["reason"] == "late_delivery")
    good = next(s["shipment_id"] for s in world["raw.retailer_shipments"] if s["delivery_date"] == next(
        o["requested_ship_date"] for o in world["raw.retailer_orders"] if o["order_id"] == s["order_id"]) or s["delivery_date"] is None)
    for change, want in (({"row_key": [fined]}, "a charged event is listed"), ({"row_key": ["none"]}, "an event names no raw row"),
                         ({"row_key": [good]}, "a load listed late that was not"),
                         ({"occurred_date": "2026-01-01"}, "an event after the last day, or damage")):
        assert uncharged_problems({**world, table: [{**r, **change} if r is late else r for r in rows]}) == {want}


def judge_problems(judge) -> set[str]:
    """A tool finds one charged late load, the uncharged bad notice on that same load, an uncharged late load, and one thing that never happened."""
    row = lambda i, cost: r7.Row(i, r7.SCORED, date(2024, 5, 6), None, cost, "")  # noqa: E731
    ship = "raw.retailer_shipments"
    rows, places = [row("L1", 30.0), row("L2", 70.0)], {("late_shipment", ship, "S1"): "L1", ("late_shipment", ship, "S2"): "L2"}
    free = {("asn_error", ship, "S1"), ("late_shipment", ship, "S3"), ("late_shipment", ship, "S4")}
    never = ("late_shipment", ship, "S9")
    got = judge([("late_shipment", ship, "S1"), ("asn_error", ship, "S1"), ("late_shipment", ship, "S3"), never], rows, places, free)
    bad = set() if got.no_cost == {("asn_error", ship, "S1"), ("late_shipment", ship, "S3")} else {"a finding on a listed event is not true with no cost"}
    if got.false != {never}:
        bad.add("a true finding is called false, or a false one true")
    if got.share != pytest.approx((0.5, 0.3)):
        bad.add("a listed event is in the ledger's found share")
    return bad


def test_a_finding_on_a_listed_event_is_true_costs_nothing_and_is_in_no_share():
    assert judge_problems(r7.judged) == set()
    ignored = lambda f, rows, places, _free: r7.judged(f, rows, places, ())  # noqa: E731
    assert judge_problems(ignored) == {"a finding on a listed event is not true with no cost", "a true finding is called false, or a false one true"}

    def counted(f, rows, places, free):                          # each listed event taken for a ledger error of $0
        extra = {k: "N" + "|".join(k) for k in free}
        got = r7.judged(f, rows + [r7.Row(i, r7.SCORED, date(2024, 5, 6), None, 0.0, "") for i in extra.values()], {**places, **extra}, ())
        return replace(got, no_cost=frozenset(f) & frozenset(free))
    assert judge_problems(counted) == {"a listed event is in the ledger's found share"}
    with pytest.raises(ValueError, match="both in the ledger and listed"):
        r7.judged([], [], {("a", "b", "c"): "L1"}, {("a", "b", "c")})


def test_the_rows_of_one_error_are_found_once_and_whole():
    a, b = (r7.Row(i, r7.SCORED, date(2024, 5, 6), None, 10.0, "", error_key="e") for i in ("L1", "L2"))
    got = r7.judged([("x", "t", "1")], [a, b, replace(a, ledger_id="L3", error_key=None, financial_impact=80.0)], {("x", "t", "1"): "L1", ("x", "t", "2"): "L2"}, ())
    assert got.share == pytest.approx((0.5, 0.2))


def test_a_failed_read_of_the_list_shows_no_row():
    class Refuses:
        def cursor(self):
            raise ValueError("SECRET")
    with pytest.raises(RuntimeError) as e:
        r7.read_uncharged(Refuses())
    assert "SECRET" not in str(e.value) and e.value.__suppress_context__


# ---------------------------------------------------------------- the two prices of a line, and the two stale files
def test_on_a_line_cinderhavens_own_old_file_priced_the_po_holds_the_list_in_effect(built):
    """The two stale files are opposite ways round: the brand's own invoices below the PO, the retailer's asks below the invoice."""
    world, cells = built[0], seed_retailer.stale_cells()
    po = {o["order_id"]: (o["retailer_id"], date.fromisoformat(o["po_date"])) for o in world["raw.retailer_orders"]}
    took = {d["order_id"] for e in world["truth.deduction_errors"] if e["error_type"] == sa.STALE_FILE for d in world["raw.retailer_deductions"]
            if d["deduction_id"] == e["deduction_id"]}
    own = theirs = 0
    for r in world["raw.retailer_order_lines"]:
        account, day = po[r["order_id"]]
        asked, billed, now, old = float(r["po_unit_price"]), float(r["unit_price"]), c.wholesale_price(account, r["sku"], day), sa.last_years_price(account, r["sku"], day)
        if billed == old and (r["sku"], day.year, (day.month + 2) // 3) in cells:
            own += 1
            assert asked == now > billed
        elif asked != now:
            theirs += 1
            assert asked == old < billed == now and r["order_id"] in took
    assert own and theirs


# ---------------------------------------------------------------- what the last ledger step is handed
class Rows:
    """A cursor that answers `errors`' reads from the built rows, chargebacks numbered as COPY would."""

    def __init__(self, world):
        self.world, self.got = world, []

    def execute(self, query, _args=()):
        w, day = self.world, date.fromisoformat
        if query == sa.STALE_LINES_SQL:
            po = {o["order_id"]: (o["retailer_id"], day(o["po_date"])) for o in w["raw.retailer_orders"]}
            ded = {r["deduction_id"]: r["order_id"] for r in w["raw.retailer_deductions"]}
            stale = {ded[e["deduction_id"]]: e["deduction_id"] for e in w["truth.deduction_errors"] if e["error_type"] == sa.STALE_FILE}
            self.got = [(stale[r["order_id"]], r["sku"], *po[r["order_id"]], r["po_unit_price"]) for r in w["raw.retailer_order_lines"]
                        if r["order_id"] in stale]
            return
        if query.endswith(("_orders ORDER BY order_id", "_deductions ORDER BY deduction_id")):         # seed_deductions.read_keys' two
            ch, rows = query.split("raw.")[1].split()[0].split("_")
            named = {"orders": ("order_id", f"{ch}_id", "po_date"), "deductions": ("deduction_id", "order_id", "deduction_type", "deduction_date", "amount")}[rows]
            self.got = [tuple(r[c] for c in named) for r in sorted(w[f"raw.{ch}_{rows}"], key=lambda r: r[named[0]])]
            return
        if "truth.deduction_errors" in query:
            ded = {r["deduction_id"]: (ch, r) for ch in ("retailer", "distributor") for r in w[f"raw.{ch}_deductions"]}
            self.got = [(r["deduction_id"], ded[r["deduction_id"]][0], r["actor"], r["error_type"], day(str(r["occurred_date"])), r["shipment_id"],
                         r["sku"], ded[r["deduction_id"]][1]["order_id"], ded[r["deduction_id"]][1]["amount"])
                        for r in sorted(w["truth.deduction_errors"], key=lambda r: r["deduction_id"])]
            return
        ch = "retailer" if "raw.retailer" in query else "distributor"
        ship = {s["shipment_id"]: s for s in w[f"raw.{ch}_shipments"]}
        self.got = [(f"raw.{ch}_chargebacks", i, r["reason"], r["shipment_id"], r["amount"], day(ship[r["shipment_id"]]["ship_date"]),
                     day(ship[r["shipment_id"]]["delivery_date"]), ship[r["shipment_id"]]["order_id"]) for i, r in enumerate(w[f"raw.{ch}_chargebacks"], 1)
                    if r["reason"] in ("late_delivery", "late_fee", "asn_fine")]

    def fetchall(self):
        return self.got


def ledger_problems(pairs) -> set[str]:
    bad = set()
    for e, rows in pairs:
        try:
            inj.check_error(e)
        except ValueError:
            bad.add("the frame refuses an error")
        if abs(e.cost - sum(x.amount or 0 for x in rows)) > 0.005:
            bad.add("a cost is not what its rows add up to")
    keys = [(e.stream, e.error_type, e.entity_type, e.entity_id, e.occurred) for e, _ in pairs]
    if len(set(keys)) < len(keys):
        bad.add("two errors share a key")
    return bad


def test_every_error_is_handed_over_in_the_frames_form(built):
    pairs = [(n.error, n.consequences) for n in sa.errors(Rows(built[0]))]
    assert {e.stream for e, _ in pairs} == set(sa.STREAMS)
    assert ledger_problems(pairs) == set()
    for e, _ in pairs:
        for control in inj.controls(e):
            assert 0 < inj.caught_ratio(control, e.deduction_type, e.lag) <= 1
        assert not inj.can_be_caught_first(e)                    # the partner has charged for it already
    first = pairs[0]
    assert ledger_problems([*pairs, first]) == {"two errors share a key"}
    assert ledger_problems([(replace(first[0], cost=first[0].cost + 1), first[1])]) == {"a cost is not what its rows add up to"}


def test_a_stale_po_is_one_error_that_names_its_deduction_and_each_old_line(built):
    named = [n for n in sa.errors(Rows(built[0])) if n.error.stream == sa.STALE_FILE]
    old = {(r["order_id"], r["sku"]) for r in built[0]["raw.retailer_order_lines"] if float(r["po_unit_price"]) < float(r["unit_price"])}
    assert named and len({n.error.entity_id for n in named}) == len(named)
    for n in named:
        (deduction, *lines), po = n.consequences, n.error.entity_id
        assert deduction.table == "raw.retailer_deductions" and deduction.amount == n.error.cost and n.error.actor == "retailer"
        assert lines and all(x.table == "raw.retailer_order_lines" and x.key["order_id"] == po and tuple(x.key.values()) in old for x in lines)


def test_the_last_step_reads_each_stream_once(built):
    class Conn(Rows):
        cursor = lambda self: self  # noqa: E731
        __enter__ = lambda self: self  # noqa: E731
        __exit__ = lambda self, *_a: None  # noqa: E731
    apart = [n for s in sa.STREAMS for n in sa.named(s)(Conn(built[0]))]
    whole = sa.errors(Rows(built[0]))
    assert sorted(apart, key=repr) == sorted(whole, key=repr)


def _one_more(world: dict) -> dict:
    """The world with one more deduction and one more partner's error at the head of each channel's list, so every later deduction's id moves."""
    out, moved = dict(world), {}
    for ch in ("retailer", "distributor"):
        rows = sorted(world[f"raw.{ch}_deductions"], key=lambda r: r["deduction_id"])
        ids = [r["deduction_id"] for r in rows]
        last = f"{ids[-1][:-6]}{int(ids[-1][-6:]) + 1:06d}"
        own = next(e["deduction_id"] for e in world["truth.deduction_errors"] if e["deduction_id"] in ids and e["error_type"] == sa.MISCOUNT)
        extra = {**next(r for r in rows if r["deduction_id"] == own), "amount": "1.23"}
        moved.update(zip(ids, [*ids[1:], last], strict=True))
        out[f"raw.{ch}_deductions"] = [{**extra, "deduction_id": ids[0]}] + [{**r, "deduction_id": moved[r["deduction_id"]]} for r in rows]
        moved[ch] = {**next(e for e in world["truth.deduction_errors"] if e["deduction_id"] == own), "deduction_id": ids[0]}
    out["truth.deduction_errors"] = [moved[ch] for ch in ("retailer", "distributor")] + [
        {**e, "deduction_id": moved[e["deduction_id"]]} for e in world["truth.deduction_errors"]]
    return out


def _redrawn(world: dict, keyed=lambda e: e) -> set[str]:
    """The kinds of error whose fate moves when a deduction is added. The chance of hiding is held: A6.07's solve is over the whole ledger, so
    one error more moves every chance a little, and that is the row's and no redraw. It names a kind and prints no figure."""
    was, now = ([replace(n.error) for n in sa.errors(Rows(w))] for w in (world, _one_more(world)))
    drew = lambda errors: Counter((e.stream, e.actor, e.error_type, e.occurred, e.cost, f) for e, f in zip(errors, inj.draw([keyed(e) for e in errors]), strict=True))  # noqa: E731
    before, after = drew(was), drew(now)
    assert len(now) == len(was) + 2
    return {f"{what[0]} {what[2]}" for what in before - after}


def test_a_deduction_added_redraws_what_becomes_of_no_other_error(built, monkeypatch):
    monkeypatch.setattr(inj, "hidden_chances", lambda errors: [inj.HALF] * len(errors))
    assert _redrawn(built[0]) == set()
    on_the_id = _redrawn(built[0], lambda e: replace(e, drawn_on=e.entity_id))
    assert on_the_id and all(kind.startswith(sa.PARTNER) for kind in on_the_id)                  # and the plant touches no other stream


def test_a_partners_own_error_carries_its_deductions_key_and_its_id(built):
    keys, own = po_world.keys(built[0]), [n for n in sa.errors(Rows(built[0])) if n.error.stream == sa.PARTNER]
    wrong = lambda named: sum((n.error.entity_id, n.error.drawn_on) != (i := n.consequences[0].key["deduction_id"], keys[i]) for n in named)  # noqa: E731
    assert own and not wrong(own)
    assert wrong([inj.Named(replace(n.error, drawn_on=n.error.entity_id), n.consequences) for n in own])


def test_a_charge_for_a_january_event_stops_the_run():
    (ok, late), kinds = [made(WALMART, 1, late=2, shipped=LAST - 2 * DAY, arrived=LAST + d * DAY)[0] for d in (0, 1)], (sa.LATE, sa.SHORT_FINE)
    good = lambda load, **k: sa.Claim(load, "A", sa.MISCOUNT, 1, 4.0, LAST, k.get("on", load.arrived))  # noqa: E731
    sa.check_days([sa.Fine(ok, k, 1.0) for k in kinds] + [sa.Fine(late, sa.NOTICE, 1.0)], [good(ok), replace(good(late), amount=None)])
    for fines, claims in (([sa.Fine(late, sa.LATE, 1.0)], []), ([], [good(late)])):
        with pytest.raises(ValueError, match="after the ledger's last day"):
            sa.check_days(fines, claims)


def test_a_carrier_is_behind_three_late_loads_in_ten():
    day = date(2024, 5, 1)
    who = Counter(sa.fine_error(sa.LATE, f"S{i}", 1.0, day, day, name=f"S{i}").actor for i in range(6000))
    assert set(who) == {"carrier", "cinderhaven_staff"} and not off_rate(who["carrier"], 6000, 0.30)
    assert off_rate(who["carrier"], 6000, 0.04)
