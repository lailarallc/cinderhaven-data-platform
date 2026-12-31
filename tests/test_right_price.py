"""Gross at the right price, without a database: what the four ladder checks add for a wrong price tier, and what must still fail them
(tests/right_price.py; owner queue 20261223-1930). No message holds a dollar of a built world."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import po_world
import right_price as rp
import seed_assessment as sa
import seed_config as c
import seed_error_injection as inj
import seed_retailer

YEARS = (2023, 2024, 2025)


@pytest.fixture(scope="module")
def world():
    with pytest.MonkeyPatch.context() as mp:
        return po_world.build(mp)


def raw(world, channel="retailer") -> tuple[list, list]:
    return ([(o["order_id"], o[f"{channel}_id"], o["po_date"], float(o["total_value"])) for o in world[f"raw.{channel}_orders"]],
            [(r["order_id"], r["sku"], int(r["units_ordered"]), float(r["unit_price"]), float(r["line_total"])) for r in world[f"raw.{channel}_order_lines"]])


def moved(orders, lines, pick, price) -> tuple[list, list]:
    """The rows with one line at another price, its order's total with it: raw stays consistent with itself."""
    i, (o, sku, units, was, dollars) = next((i, r) for i, r in enumerate(lines) if r[2] and pick(r))
    now = round(units * price(r=lines[i]), 2)
    return ([(*x[:3], round(x[3] + now - dollars, 2)) if x[0] == o else x for x in orders],
            [*lines[:i], (o, sku, units, price(r=lines[i]), now), *lines[i + 1:]])


def gross_problems(orders, slips, sent) -> set:
    """The four checks' reading: each account-year at the right price, to the cent, against what the ladder sent (`sent`)."""
    got: dict = {}
    for _, a, day, v in orders:
        got[a, int(day[:4])] = got.get((a, int(day[:4])), 0) + rp.cents(v)
    return {k for k in got.keys() | sent.keys() if rp.cents(rp.at_the_right_price(got.get(k, 0) / rp.CENTS, slips, *k)) != sent.get(k, 0)}


@pytest.fixture(scope="module")
def ladder(world):
    """{(account, year): cents} as the plan ordered them, from the seeder's own steps before any slip: no raw row is read."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sa, "wrong_tiers", lambda *_: {})
        clean = po_world.build(mp)
    out: dict = {}
    for ch in rp.CHANNELS:
        for _, a, day, v in raw(clean, ch)[0]:
            out[a, int(day[:4])] = out.get((a, int(day[:4])), 0) + rp.cents(v)
    return out


def of(channel, ladder):
    return {k: v for k, v in ladder.items() if k[0].startswith("RET" if channel == "retailer" else "DIST")}


def test_gross_invoiced_is_the_ladders_plus_the_wrong_tiers_and_no_other_line_differs(world, ladder):
    for ch in rp.CHANNELS:
        orders, lines = raw(world, ch)
        slips = rp.read(ch, orders, lines)
        assert slips.off == set() and gross_problems(orders, slips, of(ch, ladder)) == set(), ch
        assert bool(gross_problems(orders, rp.Slips(set(), {}, {}), of(ch, ladder))) == (ch == "retailer")        # the slip is there to be named
        assert all(v > 0 for v in slips.cents.values() if v)                                                     # overbills alone, the switch off


def named(orders, lines) -> dict:
    """The wrong tiers in these rows, as the module finds them."""
    seen = {}
    with pytest.MonkeyPatch.context() as mp:
        was = sa.wrong_tiers
        mp.setattr(sa, "wrong_tiers", lambda *a: seen.update(was(*a)) or was(*a))
        rp.read("retailer", orders, lines)
    return seen


def test_what_is_not_a_named_slip_fails(world, ladder):
    """An overbill nobody names, a wrong-tier line a cent off and another account's line changed: each fails the lines and the gross."""
    orders, lines = raw(world)
    wrong, account = named(orders, lines), {o: a for o, a, *_ in orders}
    hit = next(iter(wrong))
    other = next(a for a in account.values() if a != account[hit[0]])
    clean = lambda r: (r[0], r[1]) not in wrong  # noqa: E731
    for pick, price in ((clean, lambda r: r[3] + 1.0), (lambda r: r[:2] == hit, lambda r: r[3] + 0.01),
                        (lambda r: clean(r) and account[r[0]] == other, lambda r: r[3] - 0.5)):
        rows = moved(orders, lines, pick, price)
        slips = rp.read("retailer", *rows)
        assert len(slips.off) == 1 and gross_problems(rows[0], slips, of("retailer", ladder)) == slips.off
    short = [(*x[:3], x[3] - 1.0) if x[0] == orders[0][0] else x for x in orders]                        # an order that is not its lines
    assert rp.read("retailer", short, lines).off == {(orders[0][1], int(orders[0][2][:4]))}


def test_a_line_on_cinderhavens_own_old_file_is_inside_the_ladder(world):
    orders, lines = raw(world)
    po = {o: (a, date.fromisoformat(d)) for o, a, d, _ in orders}
    cells = seed_retailer.stale_cells()
    stale = lambda r: (r[1], po[r[0]][1].year, (po[r[0]][1].month + 2) // 3) in cells and r[3] < c.wholesale_price(po[r[0]][0], r[1], po[r[0]][1])  # noqa: E731
    assert any(r[2] and stale(r) for r in lines) and rp.read("retailer", orders, lines).off == set()
    rows = moved(orders, lines, stale, lambda r: c.wholesale_price(po[r[0]][0], r[1], po[r[0]][1]))       # billed at list after all
    assert len(rp.read("retailer", *rows).off) == 1


def test_an_underbill_is_the_same_identity_with_the_other_sign(monkeypatch):
    """Made-up POs, so both halves are there. With the switch on the underbills are named and take from gross; with it off they are a fault."""
    account, day, skus = "RET-SPROUTS", date(2024, 5, 6), [p["sku"] for p in c.ALL_SKUS if p["pack_format"] != "club"][:8]
    orders = [(f"O{i:05d}", account, f"P{i}", str(day + timedelta(days=i % 90)), str(day), 80, 0.0) for i in range(3000)]
    lines = [(o[0], s, 10, p := c.wholesale_price(account, s, date.fromisoformat(o[3])), round(10 * p, 2)) for o in orders for s in skus]
    lines = seed_retailer.stale_price_own_file(orders, lines)[1]
    total = {o[0]: 0 for o in orders}
    for o, *_, v in lines:
        total[o] += rp.cents(v)
    orders = [(*o[:6], total[o[0]] / rp.CENTS) for o in orders]
    ladder = {(account, 2024): sum(total.values())}
    monkeypatch.setattr(sa, "UNDERBILL_ON", True)
    wrong = sa.wrong_tiers(orders, lines)
    down = {k: v for k, v in wrong.items() if v[1] < v[0]}
    assert down and len(down) < len(wrong)
    for some in (wrong, down):
        got, keyed = sa.at_keyed_price(orders, lines, some)
        rows = [(o[0], o[1], o[3], o[6]) for o in got], keyed
        slips = rp.read("retailer", *rows)
        assert (slips.off == set()) == (some is wrong) == (gross_problems(rows[0], slips, ladder) == set())          # `down`: the overbills named and not there
    monkeypatch.setattr(sa, "UNDERBILL_ON", False)
    slips = rp.read("retailer", *rows)
    assert slips.off == {(account, 2024)} == gross_problems(rows[0], slips, ladder)
    monkeypatch.setattr(sa, "UNDERBILL_ON", True)
    monkeypatch.setattr(sa, "wrong_tiers", lambda *_: down)
    slips = rp.read("retailer", *rows)
    assert slips.off == set() == gross_problems(rows[0], slips, ladder) and slips.cents[account, 2024] < 0


def test_the_slip_list_is_empty_in_the_world_with_no_errors(world, monkeypatch):
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert rp.read("retailer", *raw(world)).off                 # that world's list is empty, so this world's overbills are a fault there
