"""The own site's checks on a planted world (tests/own_site.py): an honest one passes, and each fault fails its own arm."""
from __future__ import annotations

import random
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import own_site as site  # noqa: E402
import trial_lists  # noqa: E402
import realism_bundle  # noqa: E402
import seed_own_site as own  # noqa: E402
from channel_mix import days_on_sale  # noqa: E402
from seed_config import ALL_SKUS, LAUNCH_SKUS  # noqa: E402

EACH = 800      # sauce jars a year, split between the two orders, so whole units can sit on the shares


@pytest.fixture(scope="module")
def honest():
    """Two orders a year, one of each type, holding the whole catalogue; the targets are read off the world itself, so the
    plants below are the only faults. The registry's own targets are judged on the built world."""
    reg = site.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS)
    orders, lines = {}, []
    for y in site.YEARS:
        for k in site.KINDS:
            i, listed = f"{y}-{k}", 0
            for s, share in sorted(reg["shares"][y].items()):
                year = round(share * EACH * 100 * reg["sauce"] / reg["msrp"][s])
                q = year // 2 if k == "subscription" else year - year // 2
                lines.append((i, s, q, reg["msrp"][s], q * reg["msrp"][s]))
                listed += q * reg["msrp"][s]
            off = listed * 15 // 100 if k == "subscription" else 0
            orders[i] = (y, k, listed - off, 795, 100, listed - off + 895, off)
    w = {"orders": orders, "lines": lines}
    reg = {**reg, "dollars": {o[:2]: Fraction(o[2]) for o in orders.values()}}
    rows = site._rows(w, lambda o: o[:2])
    return w, {**reg, "jars": {(y, k): site.sauce_units(reg, rows[2024, k].items()) for y in site.YEARS for k in site.KINDS}}


def arms(w, reg, y=2024) -> set[str]:
    """The arms a fault trips. Jars are judged on one year: the planted world's other years hold another mix."""
    return {n for n, bad in (("dollars", site.dollar_problems(w, reg)), ("identity", site.identity_problems(w)),
                             ("price", site.price_problems(w, reg)), ("units", site.unit_problems(w, reg)),
                             ("jars", [b for b in site.jar_problems(w, reg) if b.startswith(str(y))])) if bad}


def swap(w, n, line):
    return {**w, "lines": [*w["lines"][:n], line, *w["lines"][n + 1:]]}


def first(w, sku=None):
    return next((n, r) for n, r in enumerate(w["lines"]) if r[0] == "2024-one_time" and sku in (None, r[1]))


def test_an_honest_world_passes_every_arm(honest):
    assert arms(*honest) == set()


def test_the_registrys_targets_are_a8_01s_dollars_and_every_size_is_in_the_shares():
    reg = site.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS)
    g9 = lambda n: realism_bundle.load().constant("group9_ledger", n)  # noqa: E731
    for t, y in enumerate(site.YEARS):
        assert sum(reg["dollars"][y, k] for k in site.KINDS) == Fraction(str(g9("own_site_dollars")(t))) * 100
        assert set(reg["shares"][y]) == set(days_on_sale(t)) and abs(sum(reg["shares"][y].values()) - 1) < 1e-9


def test_the_trials_sizes_and_days_read_twice_agree_and_the_mix_holds_the_average_price():
    b, products = realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS
    ours = trial_lists.days_on_sale(b, products)
    assert ours == [days_on_sale(t) for t in range(len(site.YEARS))]
    assert len(ours[0]) > len(trial_lists.window_start(b, products))     # 2023 sells the 39 and its launches
    price = {p["sku"]: site.whole(p["msrp"]) for p in products}
    for days in ours:
        for average in (1150.0, 1300.0):
            got = trial_lists.dollar_shares(days, price, average)
            assert sum(got.values()) == pytest.approx(1) and 1 / sum(v / price[s] for s, v in got.items()) == pytest.approx(average)
    with pytest.raises(ValueError):
        trial_lists.dollar_shares(ours[0], price, max(price.values()) + 1)
    with pytest.raises(ValueError):
        trial_lists.window_start(b, ALL_SKUS)


@pytest.mark.parametrize("cents", [1, -1])
def test_a_cent_moved_in_a_years_dollars_fails(honest, cents):
    w, reg = honest
    y, k, subtotal, ship, tax, total, off = w["orders"]["2024-one_time"]
    moved = {**w, "orders": {**w["orders"], "2024-one_time": (y, k, subtotal + cents, ship, tax, total + cents, off - cents)}}
    assert "dollars" in arms(moved, reg)


def test_dollars_read_with_shipping_and_tax_in_or_before_the_code_fail(honest):
    w, reg = honest
    gross = {i: (*o[:2], o[5], *o[3:]) for i, o in w["orders"].items()}
    before = {i: (*o[:2], o[2] + o[6], *o[3:]) for i, o in w["orders"].items()}
    assert site.dollar_problems({**w, "orders": gross}, reg) and site.dollar_problems({**w, "orders": before}, reg)


def test_an_order_outside_the_window_fails(honest):
    w, reg = honest
    late = {"orders": {**w["orders"], "late": (2026, "one_time", 899, 0, 0, 899, 0)}, "lines": w["lines"]}
    assert site.dollar_problems(late, reg)


def test_a_discount_hidden_in_the_price_fails_the_price_arm(honest):
    w, reg = honest
    n, (i, s, q, p, _v) = first(w)
    y, k, subtotal, ship, tax, total, off = w["orders"][i]
    hidden = swap({**w, "orders": {**w["orders"], i: (y, k, subtotal - q * 10, ship, tax, total - q * 10, off)}},
                  n, (i, s, q, p - 10, q * (p - 10)))
    assert "price" in arms(hidden, reg) and "identity" not in arms(hidden, reg)


@pytest.mark.parametrize("field", [2, 3, 4, 5, 6])
def test_a_cent_off_in_any_money_column_fails_the_identity(honest, field):
    w, _ = honest
    o = list(w["orders"]["2023-subscription"])
    o[field] += 1
    assert site.identity_problems({**w, "orders": {**w["orders"], "2023-subscription": tuple(o)}})


def test_an_order_with_no_line_and_a_line_off_its_price_fail(honest):
    w, _ = honest
    n, (i, s, q, p, v) = first(w)
    assert site.identity_problems(swap(w, n, (i, s, q, p, v + 1)))
    assert site.identity_problems({**w, "lines": [r for r in w["lines"] if r[0] != i]})


def test_one_jar_too_many_in_a_year_fails_the_jars_arm(honest):
    w, reg = honest
    n, (i, s, q, p, _v) = first(w, "CHP-AS-001-S")
    assert "jars" in arms(swap(w, n, (i, s, q + 1, p, (q + 1) * p)), reg)


def test_raw_units_read_as_jars_fail(honest):
    w, reg = honest
    raw = {**reg, "msrp": {s: reg["sauce"] for s in reg["msrp"]}}
    assert [b for b in site.jar_problems(w, raw) if b.startswith("2024")]


def test_only_twelve_ounce_sauces_sold_passes_the_jars_and_fails_the_units(honest):
    w, reg = honest
    jars = {k: round(v) for k, v in reg["jars"].items()}
    lines = [(i, "CHP-AS-001-S", jars[o[:2]], reg["sauce"], jars[o[:2]] * reg["sauce"]) for i, o in w["orders"].items()]
    got = {**w, "lines": lines}
    assert [b for b in site.jar_problems(got, reg) if b.startswith("2024")] == [] and site.unit_problems(got, reg)


def test_a_size_missing_or_one_size_heavy_fails_the_units(honest):
    w, reg = honest
    n, (i, s, q, p, _v) = first(w)
    assert "units" in arms({**w, "lines": [r for r in w["lines"] if r[1] != s]}, reg)
    assert "units" in arms(swap(w, n, (i, s, q + 5, p, (q + 5) * p)), reg)


def test_an_empty_world_fails():
    reg = site.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS)
    w = {"orders": {}, "lines": []}
    assert site.dollar_problems(w, reg) and site.identity_problems(w) and site.jar_problems(w, reg) and site.unit_problems(w, reg)


# ---------------------------------------------------------------- the codes (ruling 20261219-2330)
def coded_world(reg, use=None, small=False):
    """4,000 one-time orders a year of one to nine 12 oz sauces, coded as A8.16 and A8.02 leave it, and one subscription."""
    rng, n, orders, lines, marks = random.Random(7), 4000, {}, [], []
    for y in site.YEARS:
        first = round(reg["first"][y] * n)
        jars = [rng.randint(1, 9) for _ in range(n)]
        line = sorted(range(first), key=lambda i: jars[i]) if small else list(range(first))
        welcome = set(line[:round(first * (use or site.welcome_room(reg, y)))])
        back = set(range(first, first + round(reg["terms"]["repeat_use"] * (n - first))))
        for i, q in enumerate(jars):
            k = "welcome" if i in welcome else "win_back" if i in back else None
            listed = q * reg["sauce"]
            off = round(listed * reg["terms"][k]) if k else 0
            oid = f"{y}-{i}"
            orders[oid] = (y, "one_time", listed - off, 0, 0, listed - off, off)
            lines.append((oid, "CHP-AS-001-S", q, reg["sauce"], listed))
            marks.append((oid, site.CODE_NAMES.get(k), f"c{y}-{i}" if i < first else f"c{y}-{(i - first) % first}"))
    net = 2697 * 85 // 100
    orders["box"] = (2024, "subscription", net, 0, 0, net, 2697 - net)
    lines.append(("box", "CHP-AS-001-S", 3, reg["sauce"], 2697))
    return {"orders": orders, "lines": lines, "codes": [*marks, ("box", None, "c2024-1")]}


@pytest.fixture(scope="module")
def codes_reg():
    return site.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS)


def recode(w, oid, code):
    return {**w, "codes": [(i, code if i == oid else c, e) for i, c, e in w["codes"]]}


def test_honest_codes_and_boxes_pass(codes_reg):
    w = coded_world(codes_reg)
    assert site.code_problems(w, codes_reg) == [] and site.box_problems(w, codes_reg) == []


def test_the_jars_price_leaves_the_welcome_code_a8_16s_own_use(codes_reg):
    """A8.02's jar follows A8.16's codes (owner, 2026-12-22), so the two rows ask for one use, to the jar's print in cents."""
    cent = Fraction(1, codes_reg["sauce"]) / codes_reg["terms"]["welcome"] / min(codes_reg["first"].values())
    for y in site.YEARS:
        assert abs(site.welcome_room(codes_reg, y) - codes_reg["terms"]["first_use"]) <= cent / 2


@pytest.mark.parametrize("off", [Fraction(-1, 10), Fraction(1, 10)])
def test_the_welcome_code_ten_points_off_its_use_fails(codes_reg, off):
    bad = site.code_problems(coded_world(codes_reg, use=codes_reg["terms"]["first_use"] + off), codes_reg)
    assert all(any(str(y) in b and "welcome codes against" in b for b in bad) for y in site.YEARS)


def test_codes_given_to_small_baskets_fail(codes_reg):
    assert any("standard errors" in b for b in site.code_problems(coded_world(codes_reg, small=True), codes_reg))


def test_a_code_on_a_subscription_order_fails(codes_reg):
    w = recode(coded_world(codes_reg), "box", site.CODE_NAMES["welcome"])
    assert any("on a subscription order" in b for b in site.code_problems(w, codes_reg))


def test_the_welcome_code_on_a_repeat_order_fails(codes_reg):
    w = recode(coded_world(codes_reg), "2024-3999", site.CODE_NAMES["welcome"])
    assert any("not the customer's first" in b for b in site.code_problems(w, codes_reg))


@pytest.mark.parametrize("oid,cents", [("2024-0", 600), ("2024-3999", 1)])
def test_one_order_carrying_the_leftover_fails(codes_reg, oid, cents):
    w = coded_world(codes_reg)
    o = list(w["orders"][oid])
    o[6] += cents
    assert any(b.startswith(oid) for b in site.code_problems({**w, "orders": {**w["orders"], oid: tuple(o)}}, codes_reg))


def test_an_unregistered_code_and_a_win_back_short_by_one_fail(codes_reg):
    w = coded_world(codes_reg)
    assert any("HOLIDAY15" in b for b in site.code_problems(recode(w, "2024-0", "HOLIDAY15"), codes_reg))
    back = next(i for i, c, _ in w["codes"] if c == site.CODE_NAMES["win_back"])
    assert any("win-back codes against" in b for b in site.code_problems(recode(w, back, None), codes_reg))


def test_a_box_a_cent_off_its_discount_fails(codes_reg):
    w = coded_world(codes_reg)
    o = list(w["orders"]["box"])
    o[6] += 1
    assert site.box_problems({**w, "orders": {**w["orders"], "box": tuple(o)}}, codes_reg)


# ---------------------------------------------------------------- a size its subscribers' boxes ask too much of (seed 3177; owner, 2026-12-24)
SHORT, TWIN = "CHP-PS-004-L", "CHP-PS-002-L"
DOORS = [(None, "KY", own.WINDOW_START)]


def boxes_of(monkeypatch, plant=False):
    """({year: {sku: its subscriptions' boxes}} before make_room and after it, the plan). `plant` first moves 2023's sales of
    SHORT onto TWIN until SHORT's boxes hold HELD too many: seed 3177's fault. The two cost the same, so the year's dollars stand."""
    make_room, was, now = own.make_room, {}, {}

    def spy(rng, sells, ships, earlier, weights, year):
        was[year] = Counter(s["sku"] for s in ships)
        if plant and year == 2023:
            less = sells[SHORT] - own.HELD * (was[year][SHORT] - 1)
            sells[SHORT], sells[TWIN] = sells[SHORT] - less, sells[TWIN] + less
        make_room(rng, sells, ships, earlier, weights, year)
        now[year] = Counter(s["sku"] for s in ships)
    monkeypatch.setattr(own, "make_room", spy)
    out = own.plan(realism_bundle.load(), DOORS)
    monkeypatch.undo()
    return was, now, out


def test_a_year_that_sells_too_little_of_a_size_moves_a_subscription_and_still_closes(monkeypatch):
    assert own.PRODUCT[SHORT]["msrp"] == own.PRODUCT[TWIN]["msrp"]
    was, now, plain = boxes_of(monkeypatch)
    assert was == now                                                       # a world that fits is left alone
    before, after, out = boxes_of(monkeypatch, plant=True)
    assert before[2023] == was[2023] and after[2023][SHORT] < before[2023][SHORT]
    assert sum(after[2023].values()) == sum(before[2023].values())
    dollars = lambda p, k: {y: sum(o["subtotal"] for o in p["orders"] if o["at"].year == y and bool(o["subscription"]) == k)  # noqa: E731
                            for y in site.YEARS}
    assert dollars(out, True) == dollars(plain, True) and dollars(out, False) == dollars(plain, False)
    size = {r[0]: r[2] for r in out["subscriptions"]}
    assert all(size[o["subscription"]] in {x for x, _q, _p in o["lines"]} for o in out["orders"] if o["subscription"])


def test_only_a_subscription_new_that_year_moves_and_only_to_a_size_with_room():
    old, new = (dict(sku=SHORT, first=f, end=None) for f in (0, 12))
    ships, weights = [old] * 3 + [new] * 2, {SHORT: 1.0, TWIN: 1.0, "CHP-AS-001-S": 1.0}
    sells = {SHORT: 9, TWIN: 3, "CHP-AS-001-S": 4}
    own.make_room(random.Random(1), sells, ships, {id(old)}, weights, 2024)
    assert (old["sku"], new["sku"]) == (SHORT, "CHP-AS-001-S")              # TWIN has room for one box, not two
    new["sku"] = SHORT
    with pytest.raises(ValueError, match="none can move"):
        own.make_room(random.Random(1), {**sells, "CHP-AS-001-S": 3}, ships, {id(old)}, weights, 2024)


def test_a_year_that_fits_draws_nothing():
    rng, s = random.Random(1), dict(sku=SHORT, first=0, end=None)
    state = rng.getstate()
    own.make_room(rng, {SHORT: 4}, [s] * 2, set(), {SHORT: 1.0, TWIN: 1.0}, 2023)
    assert rng.getstate() == state and s["sku"] == SHORT
