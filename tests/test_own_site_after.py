"""tests/own_site_after.py can fail: one clean planted world, then one thing wrong at a time. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import copy
import random
from datetime import date, timedelta
from fractions import Fraction

import pytest

import own_site_after as after
import realism_bundle
from seed_config import ALL_SKUS, LAUNCH_SKUS, SKU_PACKAGING, WINDOW_END

LAST = date(2023, 12, 31)
N = 24_000


@pytest.fixture(scope="module")
def reg():
    return after.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS, SKU_PACKAGING)


def _split(rng, items, shares):
    """Deal `items` at random into len(shares) hands at exactly those shares, the last hand taking the rounding."""
    items, out = rng.sample(items, len(items)), []
    cuts = [round(len(items) * float(sum(shares[:k]))) for k in range(len(shares))] + [len(items)]
    for a, b in zip(cuts, cuts[1:]):
        out.append(items[a:b])
    return out


@pytest.fixture(scope="module")
def clean(reg):
    """One year of orders, 2,000 a month, at the registry's shares; disputes at a tenth of group 8's count."""
    rng = random.Random(5)
    doors = [("RET-OLD", s, date(2023, 1, 2)) for s in list(reg["population"])[:41]]
    share = after.shares(reg, doors)
    glass, dry = sorted(reg["glass_skus"])[0], sorted(set(reg["jar"]) - reg["glass_skus"])[0]
    names = [f"ORD-{n}" for n in range(N)]
    orders = {}
    states = rng.choices(list(share), list(share.values()), k=N)
    for n, i in enumerate(names):
        orders[i] = dict(day=date(2023, n % 12 + 1, n % 28 + 1), email=f"{n}@mail.example", state=states[n], subscription=n % 2 == 0,
                         subtotal=3000, tax=0, sent="fulfilled", total=3500, status="paid", charged=3500, fee=90, platform=0, kept=3410,
                         gateway="shopify_payments", lines=[(glass if n % 25 < 14 else dry, 3, 3000)])
    for card, ids in zip(("visa", "mastercard", "amex"), _split(rng, names, list(reg["mix"].values()))):
        for i in ids:
            orders[i]["card"] = card
    for extra, ids in zip((reg["surcharge"][1], 0), _split(rng, names, [reg["surcharge"][0], 1 - reg["surcharge"][0]])):  # one year
        for i in ids:
            moved = sum(q * reg["per_unit"][s] for s, q, _v in orders[i]["lines"])
            orders[i]["shipped"] = round(100 * (reg["parcel"] + moved + extra))
    w = {"orders": orders, "refunds": [], "chargebacks": [], "doors": doors}
    reg["disputes_by_month"] = {net: {f"2023-{m:02d}": 30 * p for m in range(1, 13)} for net, p in reg["mix"].items()}
    due = [i for net, p in reg["mix"].items() for m in range(1, 12)
           for i in rng.sample([i for i in names if after.network(orders[i]["card"]) == net and orders[i]["day"].month == m], round(30 * p))]
    due.sort(key=lambda i: not orders[i]["subscription"])
    cancel = round(len(due) * reg["disputes"][3])
    why = ["subscription_canceled"] * cancel
    for reason, p in zip(after.CHARGEBACK_REASONS[:3], reg["disputes"]):
        why += [reason] * round(len(due) * p)
    why += ["fraudulent"] * (len(due) - len(why))
    for n, (i, reason) in enumerate(zip(due, why)):
        d = orders[i]["day"]
        w["chargebacks"].append((i, date(2023, d.month + 1, d.day), 3500, reason, "won" if n % 25 < 3 else "lost"))
    free = sorted(set(names) - set(due))
    for is_glass, rate in zip((True, False), reg["glass"]):
        mine = [i for i in names if after.mostly_glass(orders[i], reg) == is_glass]
        for i in rng.sample(sorted(set(mine) & set(free)), round(len(mine) * rate)):
            w["refunds"].append((i, orders[i]["day"] + timedelta(days=5), 3500, "breakage_in_transit"))
    free = sorted(set(free) - {r[0] for r in w["refunds"]})
    others = rng.sample(free, round(N * reg["refunded"]) - len(w["refunds"]))
    left = sum(reg["other_reasons"])
    for reason, ids in zip(after.REFUND_REASONS[1:], _split(rng, others, [p / left for p in reg["other_reasons"]])):
        w["refunds"] += [(i, orders[i]["day"] + timedelta(days=9), 1200, reason) for i in ids]
    for i, _d, v, _r in w["refunds"]:
        orders[i]["status"] = "refunded" if v == 3500 else "partially_refunded"
    return w


CHECKS = {"states": after.state_problems, "cards": after.card_problems, "disputes": after.chargeback_problems,
          "refunds": lambda w, r: after.refund_problems(w, r, LAST), "costs": after.cost_problems, "fees": after.fee_problems,
          "tax": lambda w, r: after.tax_problems(w), "sent": lambda w, r: after.sent_problems(w), "register": after.register_row}


def test_the_clean_world_passes_every_check(clean, reg):
    assert {k: f(clean, reg)[:3] for k, f in CHECKS.items()} == dict.fromkeys(CHECKS, [])


def _edit(k, **to):
    def f(w, _reg):
        for i in list(w["orders"])[:k]:
            w["orders"][i].update(to)
    return f


def _flat_states(w, reg):
    rng = random.Random(1)
    for o in w["orders"].values():
        o["state"], = rng.choices(list(reg["population"]), list(reg["population"].values()))


def _move(w, _reg):
    a, b = list(w["orders"].values())[:2]
    b["email"], a["state"], b["state"] = a["email"], "CA", "TX"


def _cb(**to):
    at = dict(day=1, amount=2, reason=3, outcome=4)

    def f(w, _reg):
        row = list(w["chargebacks"][-1])
        for k, v in to.items():
            row[at[k]] = v(row[at[k]]) if callable(v) else v
        w["chargebacks"][-1] = tuple(row)
    return f


def _all(which, at, v):
    def f(w, _reg):
        w[which] = [tuple(v if n == at else x for n, x in enumerate(r)) for r in w[which]]
    return f


def _drop(which, k):
    def f(w, _reg):
        del w[which][:k]
    return f


def _refund_a_disputed_order(w, _reg):
    w["refunds"].append((w["chargebacks"][0][0], date(2023, 12, 30), 3500, "wrong_item"))


def _breakage_on_the_dry(w, reg):
    """Breakage moved off glass orders and onto the others, its total unchanged."""
    dry = [i for i, o in w["orders"].items() if not after.mostly_glass(o, reg) and o["status"] == "paid"]
    for n, r in enumerate(w["refunds"]):
        if r[3] == "breakage_in_transit" and after.mostly_glass(w["orders"][r[0]], reg) and n % 2:
            w["orders"][r[0]]["status"], i = "paid", dry.pop()
            w["orders"][i]["status"] = "refunded"
            w["refunds"][n] = (i, date(2023, 12, 30), *r[2:])


PLANTED = {
    "no halo": ("states", _flat_states, "of 24,000 is"), "two homes": ("states", _move, "a customer ships to ['CA', 'TX']"),
    "a place that is no state": ("states", _edit(1, state="PR"), "PR is not a state"),
    "cards off the mix": ("cards", _edit(3000, card="visa"), "visa orders"),
    "a dispute short": ("disputes", _drop("chargebacks", 2), "disputes, want"),
    "a dispute in its own month": ("disputes", _cb(day=lambda d: date(2023, d.month - 1, d.day)), "disputed 0 months after"),
    "part of an order disputed": ("disputes", _cb(amount=100), "more or less than it paid"),
    "a pending dispute": ("disputes", _cb(outcome="pending"), "outcome pending"),
    "every dispute lost": ("disputes", _all("chargebacks", 4, "lost"), "disputes won"),
    "every dispute fraud": ("disputes", _all("chargebacks", 3, "fraudulent"), "product_not_received"),
    "a cancelled box nobody had": ("disputes", lambda w, r: w["orders"][w["chargebacks"][0][0]].update(subscription=False),
                                   "a cancelled subscription on a one-time order"),
    "disputed twice": ("disputes", lambda w, r: w["chargebacks"].append(w["chargebacks"][0]), "disputed twice"),
    "refunds a third short": ("refunds", _drop("refunds", 360), "orders refunded"),
    "breakage off the glass": ("refunds", _breakage_on_the_dry, "breakage refunds on non-glass orders"),
    "the glass and dry rates swapped": ("refunds", lambda w, r: r.update(glass=r["glass"][::-1]), "breakage refunds on glass orders"),
    "one reason only": ("refunds", _all("refunds", 3, "wrong_item"), "late_or_never_arrived"),
    "refunded and disputed": ("refunds", _refund_a_disputed_order, "refunded and disputed"),
    "more back than was paid": ("refunds", _all("refunds", 2, 3501), "refunded 3501 of 3500 cents"),
    "a status with no refund": ("refunds", lambda w, r: w["refunds"].pop(), "its refunds say paid"),
    "a refund before its order": ("refunds", _all("refunds", 1, date(2022, 12, 31)), "before it was placed"),
    "shipping cost by price": ("costs", _edit(5, shipped=700), "shipping it cost 700 cents"),
    "no surcharges": ("costs", lambda w, r: [o.update(shipped=o["shipped"] - 450) for o in w["orders"].values()
                                             if o["shipped"] - 100 * (r["parcel"] + 3 * r["per_unit"][o["lines"][0][0]]) > 1],
                      "drew the surcharge, want"),
    "a fee on the total": ("fees", _edit(1, fee=105, kept=3395), "fee 105 on 3000"),
    "a platform fee": ("fees", _edit(1, platform=70, kept=3340), "platform fee 70"),
    "another gateway": ("fees", _edit(1, gateway="paypal"), "paid through paypal"),
    "one order taxed": ("tax", _edit(1, tax=210), "210 cents of sales tax"),
    "one order never shipped": ("sent", _edit(1, sent="unfulfilled"), "unfulfilled"),
    "a reason nobody gives": ("register", lambda w, r: w.update(refunds=[x for x in w["refunds"] if x[3] != "wrong_item"]), "no refund for wrong_item"),
    "glass refunded no more": ("register", lambda w, r: w.update(refunds=[x for x in w["refunds"] if x[3] != "breakage_in_transit"
                                                                        or not after.mostly_glass(w["orders"][x[0]], r)]), "no more than the rest"),
    "a payout that does not add up": ("fees", _edit(1, kept=3400), "charge less fees"),
}


@pytest.mark.parametrize("name", PLANTED)
def test_a_planted_fault_fails_naming_it(clean, reg, name):
    check, plant, says = PLANTED[name]
    w, reg = copy.deepcopy(clean), dict(reg)
    plant(w, reg)
    bad = CHECKS[check](w, reg)
    assert any(says in b for b in bad), bad[:5]


def test_the_census_table_is_the_vintage_the_row_names(reg):
    """A8.20 prints the ten largest shares, to a tenth, of 340,110,988 people."""
    total = sum(reg["population"].values())
    assert (len(reg["population"]), total) == (51, 340_110_988)  # contract: not a registry value -- 50 states and DC; the row's total
    top = {s: 100 * n / total for s, n in sorted(reg["population"].items(), key=lambda x: -x[1])[:len(reg["top"])]}
    assert set(top) == set(reg["top"]) and all(abs(top[s] - v) < 0.06 for s, v in reg["top"].items()), top


def test_a_new_retailer_is_one_whose_first_doors_open_inside_the_window():
    start, week = date(2023, 1, 1), timedelta(weeks=1)
    doors = [("OLD", "OH", start), ("OLD", "NY", start + 60 * week), ("NEW", "TX", start + 52 * week), ("NEW", "FL", start + 59 * week),
             ("NEW", "GA", start + 61 * week), (None, "CA", start + 52 * week)]
    assert after.new_retailers(doors, start, 8) == [("NEW", start + 52 * week, {"TX", "FL"})]


def test_the_rows_own_47_6_holds_where_61_percent_of_orders_are_glass(reg):
    """Where A8.14's printed 47.6 holds, from the row alone. It is no evidence for the reading of "glass order"."""
    g, dry = reg["glass"]
    need = (reg["breakage"] * reg["refunded"] - dry) / (g - dry)
    assert Fraction(60, 100) < need < Fraction(62, 100)
    assert [round(100 * p, 1) for p in after.reason_mix(reg, 610, 390)] == [47.6, 23.8, 14.3, 14.3]


GLASS_NOW = 0.63   # contract: not a registry value -- about the share of glass orders once the launches sell
MANY = 200_000     # contract: not a registry value -- enough refunds to tell 45 from 48; 24,000 orders are not


def refunded_world(reg, mix=None, rates=None, n=MANY, glass=GLASS_NOW):
    """`n` orders, that share of them glass, 4.5% refunded: breakage at `rates` (the row's), or at mix[0] of refunds with the
    two rates scaled alike; the others at mix[1:]."""
    jar, dry = sorted(reg["glass_skus"])[0], sorted(set(reg["jar"]) - reg["glass_skus"])[0]
    counts = {True: round(n * glass)}
    counts[False] = n - counts[True]
    total = round(n * reg["refunded"])
    rates = [float(r) for r in rates or reg["glass"]]
    broke = {g: r * counts[g] for g, r in zip((True, False), rates)}
    if mix:
        broke = {g: v * mix[0] * total / sum(broke.values()) for g, v in broke.items()}
    others = mix[1:] if mix else [float(p) for p in reg["other_reasons"]]
    left = total - sum(map(round, broke.values()))
    why = [r for r, p in zip(after.REFUND_REASONS[1:], others) for _ in range(round(left * p / sum(others)))]
    why += [after.REFUND_REASONS[1]] * (left - len(why))
    day, orders, refunds = date(2023, 6, 1), {}, []
    for g in (True, False):
        for k in range(counts[g]):
            i = f"{g}-{k}"
            reason = after.REFUND_REASONS[0] if k < round(broke[g]) else why.pop() if why and k % 3 == 0 else None
            orders[i] = dict(day=day, total=3500, status="refunded" if reason else "paid", lines=[(jar if g else dry, 3, 3000)])
            if reason:
                refunds.append((i, day, 3500, reason))
    assert not why
    return {"orders": orders, "refunds": refunds, "chargebacks": []}


@pytest.mark.parametrize("glass", [0.56, GLASS_NOW])
def test_refunds_at_the_rows_rates_pass_at_either_share_of_glass(reg, glass):
    w = refunded_world(reg, glass=glass)
    assert after.refund_problems(w, reg, LAST) == []
    assert after.glass_by_year(w, reg)[2023][1] == pytest.approx(0.45 if glass < 0.6 else 0.486, abs=0.003)


def test_breakage_held_at_45_percent_fails_on_the_reason_when_more_glass_sells(reg):
    bad = after.refund_problems(refunded_world(reg, mix=[0.45, 0.25, 0.15, 0.15]), reg, LAST)
    assert any(b.startswith("breakage_in_transit: ") for b in bad) and not any(b.startswith("orders refunded") for b in bad)


def test_the_two_rates_swapped_fail_at_todays_glass(reg):
    bad = after.refund_problems(refunded_world(reg, rates=reg["glass"][::-1]), reg, LAST)
    assert any("breakage refunds on glass orders" in b for b in bad)


def test_the_other_three_reasons_off_their_split_fail_with_breakage_right(reg):
    broke = after.reason_mix(reg, round(100 * GLASS_NOW), 100 - round(100 * GLASS_NOW))[0]
    bad = after.refund_problems(refunded_world(reg, mix=[broke, 0.20, 0.20, 0.15]), reg, LAST)
    assert bad and not any("breakage" in b for b in bad)


def test_any_glass_at_all_would_fail_the_refund_check(clean, reg, monkeypatch):
    """A basket with one glass jar is not a glass order: read that way, the clean world's rates no longer fit."""
    w = copy.deepcopy(clean)
    dry = [o for o in w["orders"].values() if not after.mostly_glass(o, reg)]
    for o in dry[::2]:
        o["lines"] = [(o["lines"][0][0], 3, 2000), (sorted(reg["glass_skus"])[0], 1, 1000)]
    assert after.refund_problems(w, reg, LAST) == []
    monkeypatch.setattr(after, "mostly_glass", lambda o, r: any(s in r["glass_skus"] for s, _q, _v in o["lines"]))
    assert any("breakage refunds on glass orders" in b for b in after.refund_problems(w, reg, LAST))


# ---------------------------------------------------------------- the halo, on what the plan allocates
DAY, WEEK = timedelta(days=1), timedelta(weeks=1)
START = date(2023, 1, 1)


def _halo_world(reg, lift=1.12, states=("TX", "FL", "GA"), short=0):
    doors = [("OLD", s, START) for s in ("OH", "NY", "CA", "TX", "FL", "GA")] + [("OLD", "OH", START + 100 * DAY)]
    doors += [("NEW", s, START + 400 * DAY) for s in ("TX", "FL", "GA")] + [("NEW", "CA", START + 470 * DAY)]
    share, one_time, new = after.shares(reg, doors), [], []
    for t, y in enumerate(reg["years"]):
        days = [date(y, 1, 1) + n % 365 * DAY for n in range(3 * reg["new"][t])]
        one_time += days
        first = START + 400 * DAY
        inside = [d for d in days if first <= d < first + 8 * WEEK]
        part = sum(share[s] for s in states)
        rate = reg["new"][t] / (len(days) - len(inside) + len(inside) * (1 - part + part * lift))
        a, b = round(rate * len(inside) * part * lift), round(rate * len(inside) * (1 - part))
        new += [(first, states[0])] * a + [(first, "OH")] * b + [(date(y, 12, 1), "NY")] * (reg["new"][t] - a - b - short)
    return new, one_time, doors


@pytest.mark.parametrize("plant, says", [({}, None), ({"lift": 1.0}, "in its states"), ({"states": ("OH", "NY")}, "in its states"),
                                         ({"short": 1}, "new customers, want")],
                         ids=["clean", "no lift", "the wrong states", "a customer short"])
def test_the_halo_is_checked_to_a_whole_customer(reg, plant, says):
    bad = after.halo_problems(*_halo_world(reg, **plant), reg, START)
    assert bad == [] if says is None else any(says in b for b in bad), bad


def test_a_states_due_share_carries_the_lift(reg):
    """The due shares count the lift the plan allocates, and nothing else. One world's lift is under one standard error, so the
    world with no lift is judged on 400 worlds' customers, at the same width (Georgia, the smallest, needs 337); the plain shares
    used to pass it."""
    new, one_time, doors = _halo_world(reg)
    share, n = after.shares(reg, doors), len(new)
    due = after.homes(one_time, doors, reg, n)
    near, far = (sum(d == START + 400 * DAY and (s == "OH") == other for d, s in new) for other in (False, True))
    part = sum(share[s] for s in ("TX", "FL", "GA"))
    for s, p in share.items():
        inside = near * p / part if s in ("TX", "FL", "GA") else far * p / (1 - part)
        assert abs(n * due[s] - (n - near - far) * p - inside) < 1, s
    assert abs(sum(due.values()) - 1) < 1e-9 and due["TX"] > share["TX"] and due["KY"] < share["KY"]
    many = 400 * n
    built, flat = ({s: round(many * p) for s, p in x.items()} for x in (due, share))
    assert after.home_problems(built, many, due) == [] and after.home_problems(flat, many, share) == []
    assert {b[:2] for b in after.home_problems(flat, many, due)} >= {"TX", "FL", "GA"}
    twin = doors + [("NEW TOO", s, d) for r, s, d in doors if r == "NEW"]                 # the same weeks and states: one lift, not two
    assert after.homes(one_time, twin, reg, n) == pytest.approx(due)
    assert after.homes(one_time, [d for d in doors if d[0] == "OLD"], reg, n) == pytest.approx(
        after.shares(reg, [d for d in doors if d[0] == "OLD"]))


def test_a_lift_on_a_wave_of_old_retailers_doors_fails(reg):
    """Every state lifted for two months of a year with no new retailer: the year's count still holds, the months do not."""
    _new, one_time, doors = _halo_world(reg)
    by_month = {(y, m): [d for d in one_time if (d.year, d.month) == (y, m)] for y in reg["years"] for m in range(1, 13)}
    flat = [(d, "OH") for days in by_month.values() for d in days[::3]]
    wave = flat + [(d, "OH") for m in (2, 3) for d in by_month[2023, m][1::24]]
    assert after.wave_problems(flat, one_time, doors, reg, START) == []
    assert any("2023-02" in b or "2023-03" in b for b in after.wave_problems(wave, one_time, doors, reg, START))


def test_the_bills_fail_on_the_wrong_jars(reg):
    """Orders at the ledger's own counts and jars pass; a tenth more jars an order does not."""
    g8 = realism_bundle.load().constant("group8_dtc", "orders")
    sku = next(s for s, j in reg["jar"].items() if j == 1)

    def world(scale):
        out = {}
        for t, y in enumerate(reg["years"]):
            for k, n in g8(t).items():
                n, jars = round(n), round(float(reg["jars"][k][t]) * g8(t)[k] * scale)
                for i in range(n):
                    out[y, k, i] = {"day": date(y, 6, 1), "lines": [(sku, jars // n + (i < jars % n), 0)]}
        return {"orders": out}
    assert after.bill_problems(world(1), reg) == []
    assert len(after.bill_problems(world(1.1), reg)) == 6


def test_the_disputes_no_order_can_hold_are_counted(reg):
    """January 2023's come from orders before the window; December 2025's orders are disputed after it."""
    assert [round(x) for x in reg["unseen"]] == [114, 162]


# ---------------------------------------------------------------- the seeder's own plan
@pytest.fixture(scope="module")
def planned(reg):
    import seed_own_site
    import seed_own_site_after
    doors = [("OLD", s, START) for s in sorted(reg["population"])[:41]] + [("NEW", s, date(2024, 1, 8)) for s in ("AZ", "FL", "GA")]
    doors += [("LATER", s, date(2025, 2, 3)) for s in ("CA", "IL")] + [("LATER", "NY", date(2025, 6, 2))]
    b = realism_bundle.load()
    orders = seed_own_site.plan(b, doors)["orders"]
    return orders, doors, seed_own_site_after.plan(b, orders)


def test_the_seeders_plan_gives_the_halo_to_a_whole_customer(planned, reg):
    orders, doors, _after = planned
    new = [(o["at"].date(), o["state"]) for o in orders if o["first"]]
    one_time = [o["at"].date() for o in orders if not o["subscription"]]
    assert after.halo_problems(new, one_time, doors, reg, START) == []
    assert after.wave_problems(new, one_time, doors, reg, START) == []


def test_the_seeder_writes_no_refund_after_the_window(planned):
    orders, _doors, got = planned
    assert got["refunds"] and max(r["at"].date() for r in got["refunds"]) <= WINDOW_END
    due = len(orders) * 0.045 - len(got["refunds"])
    assert 200 < due < 500, due   # about half of the last month's, which are not squeezed in


def test_only_the_disasters_code_is_left_out():
    """Three orders alike: one with no code, one with a shopper's code, one with disaster 2's. The first two are read, whole."""
    row = (date(2025, 3, 20), "a@mail.example", "VT", False, "30.00", "0", "35.00", "paid", "fulfilled", "9.00", "35.00", "0.90", "0", "34.10", "shopify_payments", "visa")
    said = {after.ORDERS_SQL: [("A", None, *row), ("B", "WELCOME10", *row), ("C", after.CODE, *row)], after.LINES_SQL: [(i, "S", 3, "30.00") for i in "ABC"],
            after.REFUNDS_SQL: [(i, row[0], "5.00", "wrong_item") for i in "BC"], after.CHARGEBACKS_SQL: [(i, row[0], "5.00", "fraudulent", "lost") for i in "AC"], after.DOORS_SQL: []}
    got = after.read(said.__getitem__)
    assert set(got["orders"]) == {"A", "B"} and all(o["lines"] == [("S", 3, 3000)] and o["day"] == row[0] for o in got["orders"].values())
    assert [r[0] for r in got["refunds"]] == ["B"] and [r[0] for r in got["chargebacks"]] == ["A"]


def test_the_code_is_the_disasters_and_every_reader_says_the_same():
    import own_site
    import seed_price_inversion
    assert after.CODE == seed_price_inversion.CODE
    parity = (after.ROOT / "tests" / "acceptance" / "test_generator_parity.py").read_text(encoding="utf-8")
    assert parity.count(f"discount_code IS DISTINCT FROM '{after.CODE}'") == 3 and all(after.CODE in s for s in (own_site.ORDERS_SQL, own_site.CODES_SQL, own_site.LINES_SQL))
