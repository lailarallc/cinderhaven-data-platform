"""The co-packers' hold (A10.07; rulings 20261225-0130 and 20261225-0530): what a held size can't ship is cut, online first served,
largest account next, ordered again later, and no unit is shorted twice. Pure functions, then the whole step on tests/po_world.py's
made-up sales."""
from __future__ import annotations

import copy
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import po_world  # noqa: E402
import seed_costing as sc  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
import seed_plant_hold as ph  # noqa: E402
import seed_over_ship as so  # noqa: E402
import seed_plant_stockouts as plant  # noqa: E402
import seed_po_revisions as po  # noqa: E402
from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS  # noqa: E402

DAY = date(2024, 12, 10)
A, B, C = sorted(p["sku"] for p in ALL_PRODUCTS)[:3]
SLIP = {A: (date(2024, 11, 28), date(2025, 1, 26)), B: (date(2024, 11, 28), date(2025, 1, 26))}


def hold() -> ph.Hold:
    return ph.window(SLIP)


def order(day, *lines, ship_to=0) -> po.Order:
    o = po.Order(day, ship_to, [po.Line(s, n, 500, current=n, original=n, acknowledged=n) for s, n in lines], day + timedelta(days=7), 3)
    o.requested, o.ship, o.due, o.arrives = o.asked, o.asked, o.asked, o.asked + timedelta(days=3)
    return o


def test_an_online_line_with_no_stock_takes_another_flavour_not_in_its_order():
    lines = [(DAY, "dtc", "O2", A, 2), (DAY, "dtc", "O1", A, 2), (DAY, "dtc", "O2", B, 1)]
    sent, swaps, bare = ph.swap(lines, {A: 2, B: 9, C: 9}, {A: [B, C]})
    assert sent == {A: 2, B: 1, C: 2} and swaps == [("dtc", "O2", A, C, 2)] and not bare


def test_an_order_with_no_flavour_in_stock_is_handed_back_whole_and_takes_nothing():
    lines = [(DAY, "dtc", "O1", A, 1), (DAY, "dtc", "O1", B, 2), (DAY, "dtc", "O1", "not held", 5), (DAY, "dtc", "O2", A, 1)]
    sent, swaps, unplaced = ph.swap(lines, {A: 1, B: 1}, {A: [], B: []})
    assert (sent, swaps) == ({A: 1}, []) and sorted(unplaced) == sorted(lines[:3])


def test_the_largest_account_is_served_first_and_only_whole_cases_are_cut():
    case = po.PACK[A]
    orders = {"retailer": [("small one", order(DAY, (A, 5 * case))), ("large one", order(DAY, (A, 5 * case)))]}
    cuts = ph.allocate(orders, {A: 7 * case + 1}, hold(), {("large one", 1): 0, ("small one", 1): 1})
    assert cuts == {("retailer", 0, A): 3 * case}


def test_a_cut_is_ordered_again_on_the_accounts_next_po_after_the_window():
    first, inside, later = order(DAY, (A, 60)), order(DAY + timedelta(7), (A, 60)), order(date(2025, 2, 12), (A, 60))
    orders = {"retailer": [("x", first), ("x", inside), ("y", order(date(2025, 2, 3), (A, 60))), ("x", later)]}
    assert ph.order_again(orders, {("retailer", 0, A): 12, ("retailer", 1, A): 24}, hold()) == [
        ("retailer", 0, A, 12, 3), ("retailer", 1, A, 24, 3)]
    assert ph.order_again({"retailer": orders["retailer"][:2]}, {("retailer", 0, A): 12}, hold()) == [("retailer", 0, A, 12, None)]
    case = po.PACK[A]
    assert ph.order_again(orders, {("retailer", 0, A): case + 1}, hold()) == [
        ("retailer", 0, A, case, 3), ("retailer", 0, A, 1, None)]
    assert ph.order_again(orders, {("retailer", 0, A): 1}, hold()) == [("retailer", 0, A, 1, None)]


def test_a_cut_is_cinderhavens_own_revision_and_a_po_cut_to_nothing_is_cancelled_by_one_row():
    h = hold()
    h.cuts, h.again = {("retailer", 0, A): 12, ("retailer", 1, A): 60}, {("retailer", 2, A): 72}
    some, none, later = ph.apply("retailer", [order(DAY, (A, 60), (B, 24)), order(DAY, (A, 60)), order(date(2025, 2, 12), (A, 60))], h)
    row, = some.rows
    assert (row.who, row.kind, row.reason, row.before, row.after) == (po.CINDERHAVEN, "cut", ph.REASON, 60, 48)
    assert some.lines[0].columns == (60, 48, 48, 1, False) and some.lines[1].columns == (24, 24, 24, 0, False)
    assert [(r.kind, r.line) for r in none.rows] == [("cancel_order", None)] and none.lines[0].cancelled and none.cancel is none.rows[0]
    assert later.lines[0].columns == (132, 132, 132, 0, False) and not later.rows


# ---------------------------------------------------------------- a launch the hold makes late waits for its opening PO (ruling 20261225-1700)
#: The hold as it was signed until 2026-12-29, SLIP's days: a launch falls inside it, so there is one to wait. None falls inside the signed one.
SIGNED = cal.realism_bundle.load()
BUNDLE = SIGNED.patched(("printed", *cal.realism_bundle.COPACK_PURCHASES),
                        {**SIGNED.copack_purchases(), "hold": dict.fromkeys(("larger", "smaller"), [date(2024, 11, 28), date(2024, 12, 1)])})
PRODUCTS = {p["sku"]: p for p in ALL_PRODUCTS}
HELD = sc.slip_windows(BUNDLE, PRODUCTS)
LATE = sorted(ph.late_launches(HELD))
LISTED = {(a, s): PRODUCTS[s]["available_from"] for a in ph.SHARE_ACCOUNT for s in PRODUCTS}


def test_only_a_launch_inside_its_own_co_packers_hold_waits():
    assert LATE and all(HELD[s][0] <= PRODUCTS[s]["available_from"] < HELD[s][1] for s in LATE)
    assert {s for _a, s in ph.shelf_waits(LISTED, BUNDLE)} == set(LATE)


def test_on_the_signed_hold_no_launch_waits():
    assert not ph.late_launches(sc.slip_windows(SIGNED, PRODUCTS)) and ph.shelf_waits(LISTED, SIGNED) == {}


def test_a_late_launch_waits_for_the_accounts_first_po_after_the_hold():
    last = ph.window(HELD).last
    for (account, sku), day in ph.shelf_waits(LISTED, BUNDLE).items():
        name = ph.SHARE_ACCOUNT[account]
        dates = sorted(p.day for v in po_world.seed_orders.schedule(None, name, BUNDLE).values() for p in v)
        after = [d for d in dates if d > last]
        assert day == (after[0] + timedelta(days=po_world.seed_orders._arrival_days(name)) if after else None), (account, sku)


def test_no_size_waits_when_no_run_is_held(monkeypatch):
    monkeypatch.setattr(sc, "SLIP_HELD_RUNS", False)
    assert ph.shelf_waits(LISTED, BUNDLE) == {}


def test_the_build_stops_when_the_scans_and_costing_disagree_on_what_is_late(monkeypatch):
    lead = timedelta(weeks=sc.lead_weeks_of(LATE[0]))
    build = lambda sku, done: ("RUN-1", sku, None, DAY, done, 5000, "launch_build")  # noqa: E731
    runs = [build(LATE[0], DAY + lead + timedelta(days=25)), build("on time", DAY + timedelta(weeks=sc.lead_weeks_of("on time")))]
    monkeypatch.setattr(ph, "_WAITED", frozenset(LATE[:1]))
    ph.check_waited(runs, sc.lead_weeks_of)
    for waited in (frozenset(), frozenset({LATE[0], "another"}), None):
        monkeypatch.setattr(ph, "_WAITED", waited)
        with pytest.raises(RuntimeError):
            ph.check_waited(runs, sc.lead_weeks_of)


def test_a_cancel_never_takes_the_line_the_shelves_wait_on():
    """The same cancel, line and whole order, with a later PO to take it over: kept when nothing waits, not kept when the shelves do."""
    for kind in ("cancel_line", "cancel_order"):
        for opens in (False, True):
            first, later = order(DAY, (A, 60), (B, 24)), order(DAY + timedelta(days=7), (A, 60), (B, 24))
            first.lines[0].opens = opens
            first.rows = [po.Row(DAY, po.RETAILER, kind, "forecast_change", first.lines[0] if kind == "cancel_line" else None)]
            po._settle_cancels([first, later], None, 10)
            assert (first.lines[0].cancelled or first.cancel is not None) == (not opens), (kind, opens)
            assert later.lines[0].planned == (60 if opens else 120)


# ---------------------------------------------------------------- the walk: a run ordered before the hold is as it was

WEEKS = [date(2024, 1, 6) + timedelta(weeks=k) for k in range(104)]
HELD_CO = date(2024, 11, 28), date(2025, 1, 26)


def walk(sku, sales, dark=(), hold=None):
    """costing's runs of `sku` on {day: units}; `hold`: replayed()'s tuple, and then its co-packer holds."""
    line = next(p["product_line"] for p in ALL_PRODUCTS if p["sku"] == sku)
    sold = [dict(sold_on=d, channel="", order_id="", units=n) for d, n in sorted(sales.items()) if n]
    return sc.simulate({sku: {"product_line": line}}, {}, {sku: sold}, {sku: set(dark)}, set(), {sku: 1},
                       {sku: HELD_CO} if hold else None, WEEKS, {sku: hold} if hold else None)[0]


def test_a_size_whose_first_orders_are_cut_still_opens_on_the_day_they_were_placed():
    """A chain orders ahead of the catalogue date; the hold cuts it, and all of it comes back on one later PO."""
    sku = next(p["sku"] for p in ALL_PRODUCTS if p["mode"] == "co" and p["available_from"] == date(2025, 1, 1))
    big = date(2025, 2, 22)                                        # the first week a run ordered on 21 December serves
    before = {w: 50_000 if w == big else 1000 for w in WEEKS if date(2024, 12, 21) <= w < sc.DISCONTINUED.get(sku, date.max)}
    cut = [w for w in before if w <= date(2025, 2, 1)]
    after = {**before, **dict.fromkeys(cut, 0), big: before[big] + 1000 * len(cut)}
    was = walk(sku, before)
    kept = ph.replayed(was, sku, HELD_CO[0])
    assert kept[1] == date(2024, 12, 21) < date(2025, 1, 1)
    now = walk(sku, after, hold=kept)
    early = lambda runs: [(r[3], r[5]) for r in runs if r[3] < HELD_CO[0]]  # noqa: E731
    assert early(now) == early(was) != []
    late = walk(sku, after, hold=(kept[0], date(2025, 1, 1), *kept[2:]))       # opened at the first order left, as it was built
    assert early(late) != early(was)


def test_a_launch_build_cut_short_by_a_stockout_week_the_hold_refuses_is_made_up_as_the_hold_begins():
    """The build ran to a stockout week, 25 January, and the run after it was to be ordered on 30 November, inside the hold and before the
    size opened. The hold refuses the week, so nothing would be ordered until the size opens, for 15 February."""
    sku = next(p["sku"] for p in ALL_PRODUCTS if p["mode"] == "co" and p["available_from"] == date(2025, 1, 1))
    before = {w: 6000 for w in WEEKS if date(2024, 12, 21) <= w < sc.DISCONTINUED.get(sku, date.max)}
    cut = [w for w in before if w <= date(2025, 2, 1)]
    after = {**before, **dict.fromkeys(cut, 0), date(2025, 2, 8): 6000 * (len(cut) + 1)}
    was = walk(sku, before, {date(2025, 1, 25)})
    kept = ph.replayed(was, sku, HELD_CO[0])
    assert kept[2] == 6000 * 6, "the build ran to the stockout week"
    now = walk(sku, after, hold=kept)
    rest = [r for r in now if HELD_CO[0] <= r[3] < date(2024, 12, 21)]
    assert [r[3] for r in rest] == [date(2024, 11, 30)] and kept[2] + rest[0][5] >= after[date(2025, 2, 8)] + 6000
    whole = (*kept[:2], 10 ** 6, {})                                         # with the build whole, nothing is owed
    assert not [r for r in walk(sku, after, hold=whole) if HELD_CO[0] <= r[3] < date(2024, 12, 21)]


def test_a_restocking_run_ordered_before_the_size_opened_is_kept_when_a_later_stockout_week_is_refused():
    sku = next(p["sku"] for p in ALL_PRODUCTS if p["mode"] == "co" and p["available_from"] <= date(2024, 1, 1) and p["sku"] not in sc.DISCONTINUED)
    sales = {w: 1000 for w in WEEKS[20:]}
    first, inside = WEEKS[22], date(2024, 12, 14)
    opens = {sku: WEEKS[20]}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sc, "FROM", {**sc.FROM, **opens})
        was = walk(sku, sales, {first, inside})
        now = walk(sku, sales | {w: 0 for w in WEEKS if inside < w <= date(2025, 2, 1)}, {first}, ph.replayed(was, sku, HELD_CO[0]))
    early = lambda runs: [(r[3], r[5]) for r in runs if r[3] < HELD_CO[0]]  # noqa: E731
    assert min(d for d, _ in early(was)) < opens[sku] and early(now) == early(was) != []


# ---------------------------------------------------------------- the step on made-up orders

def _pick(lines: list) -> None:
    """Made-up chances, so that nothing here says anything of a built world: a tenth of the lines ship over, one way or the other. A size that leaves the
    catalogue ships none over: an online order its load left short could find no later stock, and the build stops there."""
    for i, x in enumerate(lines):
        stays = x.sku not in sc.DISCONTINUED
        x.chance.update({so.ONE_CASE: float(stays and i % 20 == 0), so.OWN_PACK: float(stays and i % 20 == 10)})


@pytest.fixture(scope="module", params=[False, True], ids=["no loads", "loads ship over"])
def step(request):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(so, "ON", request.param)
        mp.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
        mp.setattr(so, "_SETTLED", None)
        for module in (po_world.seed_retailer, po_world.seed_distributor):
            mp.setattr(module, "wholesale_orders", lambda _cur, accounts, price: po_world.plans(accounts, price))
        mp.setattr(ph, "_HOLD", None)
        mp.setattr(cal.seed_price_inversion, "INVERSION_ON", False)     # no own site here, so no shop of disaster 2's
        mp.setattr(cal.seed_case_pack, "CASE_PACK_ON", False)           # settled on the stores' scans, and there are none here
        bundle, products = cal.realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
        orders = cal.accounts_of(type("Conn", (), {"cursor": lambda self: None})())
        # a shopper's basket holds one size: enough for the units, and no size meets another
        online = po_world.online_sales()
        plain = lambda: tuple([o for _, o in orders[c]] for c in plant.WHOLESALE)  # noqa: E731
        sales = cal.standing(*plain(), online)
        weeks = sc.week_ends(set(po_world.seed_orders.week_ends()), max(x["sold_on"] for v in sales.values() for x in v))
        h = ph.window(sc.slip_windows(bundle, products))
        web = [(x["sold_on"], "dtc", f"O-{i}-{n}", x["sku"], 1) for i, x in enumerate(online) if h.first - timedelta(6) <= x["sold_on"] <= h.last
               for n in range(x["units"])]
        line, least = {s: p["product_line"] for s, p in products.items()}, {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
        asked, loads = copy.deepcopy(orders), []
        if request.param:
            lines = cal.over_shipped(cal.named(orders))
            _pick(lines)
            loads = so.draw(lines, bundle)
        before, bare = cal.settle_hold(orders, web, sales, weeks, [], line, least, h, ph.ranks(bundle), po_world.seed_retailer.seed_small_accounts._fits,
                                       loads)
        for channel in plant.WHOLESALE:
            ph.apply(channel, [o for _, o in orders[channel]], h)
        moved = defaultdict(int)
        for _ch, name, was, now, units in h.swaps:
            day = next(x[0] for x in web if x[2] == name)
            moved[was, day] -= units
            moved[now, day] += units
        after = {}
        for s, rows in cal.standing(*plain(), online + [dict(sold_on=d, sku=s, channel="dtc", units=n) for (s, d), n in moved.items()]).items():
            web_days = defaultdict(int)            # a swap is a row taken off its size here; the build writes it on the order
            for x in rows:
                if x["channel"] not in plant.WHOLESALE:
                    web_days[x["sold_on"], x["channel"]] += x["units"]
            assert min(web_days.values(), default=0) >= 0
            after[s] = [x for x in rows if x["channel"] in plant.WHOLESALE] + [
                dict(sold_on=day, channel=channel, units=n, order_id="") for (day, channel), n in sorted(web_days.items()) if n]
        held = {s: after[s] for s in h.slip if s in after}
        drawn, loads = loads, so.after_the_hold(loads, cal.over_shipped(cal.named(orders))) if loads else []
        verdicts = cal.resolve(held, weeks, [], line, least, loads=loads, hold=h, settled=before)
        yield dict(drawn=drawn, loads=loads, hold=h, asked=asked, orders=orders, sales=sales, after=after, weeks=weeks, line=line, least=least, before=before,
                   verdicts=verdicts, bare=bare, web=web)


def test_the_hold_cuts_and_every_cut_unit_is_ordered_again_or_counted_lost(step):
    h = step["hold"]
    assert h.cuts, "the made-up sales are not cut: the tests below prove nothing"
    assert sum(h.cuts.values()) == sum(h.again.values()) + sum(x[3] for x in h.lost)
    moved = defaultdict(int)
    for channel, place, sku, units, _at in h.moves:
        moved[channel, place, sku] += units
    assert moved == h.cuts and len({(*x[:3], x[4]) for x in h.moves}) == len(h.moves)


def test_the_moves_are_written_by_order_number_with_the_price_the_cut_line_was_invoiced_at(monkeypatch):
    wrote = []
    monkeypatch.setattr(cal.truth_writer, "populate_truth", lambda _conn, table, cols, rows: wrote.append((table, cols, rows)))
    orders = {c: [("x", order(DAY, (A, 60))), ("x", order(date(2025, 2, 12), (A, 60)))] for c in plant.WHOLESALE}
    cal.write_moves(None, [(c, 0, A, 12, at) for c in plant.WHOLESALE for at in (1, None)], orders)
    (table, cols, rows), = wrote
    assert table == "hold_moves" and cols == ("channel", "order_id", "sku", "units", "again_order_id", "price_cents")
    assert {r[1:] for r in rows} == {(f"{x}-000001", A, 12, again, 500) for x in ("RO", "DO", "SAO") for again in (f"{x}-000002", None)}


def test_the_lots_a_short_date_is_read_off_are_the_ones_costing_makes_with_the_hold_in(step, monkeypatch):
    h, lots = step["hold"], cal.seed_lot_errors
    scans = set(po_world.seed_orders.week_ends())
    held = {s: step["after"][s] for s in sorted(set(h.slip) & set(step["after"]))}
    monkeypatch.setattr(plant, "_CALENDAR", cal.honoured(step["verdicts"]))
    monkeypatch.setattr(plant, "_SERVED", frozenset())
    monkeypatch.setattr(so, "_SETTLED", (step["loads"], None))
    kept = {s: [x for x in v if not (x["channel"] in plant.WHOLESALE and plant.out(s, x["sold_on"], x["order_id"]))] for s, v in held.items()}
    weeks = sc.week_ends(scans, max(x["sold_on"] for v in kept.values() for x in v))
    dark = {s: {w for w in weeks if plant.out(s, w)} for s in held}
    runs, made, _b, _s, issues = sc.simulate({s: {"product_line": step["line"][s]} for s in held}, {}, kept, dark, [], step["least"], h.slip, weeks,
                                             replay=h.replay, over=so.walk())           # as seed_costing.main walks them
    costings = lots.of(runs, made, issues)
    assert costings.lines and lots.walk(held, scans, [], h) == costings
    assert lots.walk(held, scans, []) != costings, "the hold makes no lot late here: the line above proves nothing"


def gone(loads, sku):
    mine = [x for x in loads if x.sku == sku]
    return so.Walk(mine) if mine else None


def test_a_slip_is_drawn_once_and_the_hold_only_takes_it_away_or_sizes_it(step):
    if not so.ON:
        assert not step["loads"] and not step["drawn"], "a load with the switch off"
        return
    assert step["loads"], "nothing ships over in this world: the lines below prove nothing"
    key, h = lambda x: (x.order, x.sku), step["hold"]  # noqa: E731
    was, now = {key(x): x for x in step["drawn"]}, {key(x): x for x in step["loads"]}
    line = lambda k: next((ln.current, o.cancel) for ch, prefix in so.ORDER_PREFIX.items() if k[0].startswith(f"{prefix}-")  # noqa: E731
                          for o in [step["orders"][ch][int(k[0].split("-")[1]) - 1][1]] for ln in o.lines if ln.sku == k[1])
    assert set(now) <= set(was) and was.keys() - now.keys() == {k for k in was if line(k)[1] or not line(k)[0]}
    assert was.keys() - now.keys(), "the hold cut no loaded line to nothing: the line above proves half"
    for k, x in now.items():
        pack = so.PRODUCT[k[1]]["case_pack_qty"]
        assert x.wanted == (pack if x.kind == so.ONE_CASE else so.seed_error_injection.cases_as_eaches(line(k)[0], pack) - line(k)[0])
        assert (x.kind, x.sold_on, x.left, x.back, x.found) == (was[k].kind, was[k].sold_on, was[k].left, was[k].back, was[k].found)
    assert any(now[k].wanted != was[k].wanted for k in now), "no slip changed size with its line"
    assert any(h.first <= plant.week_ending(x.left) <= h.last for x in now.values() if x.sku in h.slip), "no load leaves inside the hold"


def test_the_hold_shares_out_the_shelf_the_loads_left(step):
    """Up to the window's first day the plant with the hold is the plant without it, loads and all, so what was shared out is what is there."""
    h, first = step["hold"], step["hold"].first - timedelta(days=plant.WEEK_DAYS)
    for sku in sorted(set(h.slip) & set(step["after"])):
        args = sku, step["line"][sku]
        dark = lambda v: cal.honoured(v).get(sku, set())  # noqa: E731
        _r, was = cal.shelf(*args, cal.weekly(step["sales"][sku]), dark(step["before"]), step["weeks"], [], step["least"][sku],
                            over=gone(step["drawn"], sku), orders=step["sales"][sku])
        _r, now = cal.shelf(*args, cal.weekly(step["after"][sku]), dark(step["verdicts"]), step["weeks"], [], step["least"][sku], h.slip, h.replay,
                            over=gone(step["loads"], sku), orders=step["after"][sku])
        assert {w: n for w, n in was.items() if w <= first} == {w: n for w, n in now.items() if w <= first}, sku


def test_what_a_load_leaves_short_inside_the_hold_is_a_fill_failure_and_no_revision(step):
    """Ruling 20261227-0500, condition 4: a slip is found at the dock. The only allocation rows are the hold's own cuts."""
    if not so.ON:
        assert not step["loads"] and not step["drawn"], "a load with the switch off"
        return
    assert step["loads"], "nothing ships over in this world: the lines below prove nothing"
    h, number, short = step["hold"], {f"{so.ORDER_PREFIX[ch]}-": ch for ch in so.ORDER_PREFIX}, set()
    for sku in sorted(set(h.slip) & set(step["after"])):
        if over := gone(step["loads"], sku):
            cal.shelf(sku, step["line"][sku], {}, cal.honoured(step["verdicts"]).get(sku, set()), step["weeks"], [], step["least"][sku], h.slip, h.replay,
                      over=over, orders=step["after"][sku])
            short |= set(over.short)
    inside = 0
    for order, sku in short:
        prefix, n = order.split("-")
        channel, place = number[f"{prefix}-"], int(n) - 1
        o, was = step["orders"][channel][place][1], step["asked"][channel][place][1]
        rows = lambda po_: sum(r.reason == ph.REASON and r.line is not None and r.line.sku == sku for r in po_.rows)  # noqa: E731
        assert rows(o) - rows(was) == ((channel, place, sku) in h.cuts), (order, sku)
        inside += h.first <= plant.week_ending(o.day) <= h.last
    assert inside, "no load leaves a line short inside the hold: the line above proves nothing"


def test_units_online_orders_wait_for_as_the_hold_opens_are_not_shared_out(monkeypatch):
    """Ruling 20261227-0500, condition 1. A load left online orders short the week before; a run lands that week end."""
    h, opens, case = hold(), hold().first - timedelta(days=plant.WEEK_DAYS), po.PACK[A]
    stock, waits, asked = 40 * case, 7 * case, 100 * case
    load = so.Load("RO-000001", A, so.OWN_PACK, opens, opens, date(2025, 6, 1), 1, opens)
    big = order(h.first - timedelta(days=2), (A, asked))
    launch = ("RUN-1", A, None, date(2023, 1, 1), date(2023, 2, 1), 1, "launch_build")

    def shelf(*_a, over=None, orders=(), **_k):
        over.owing[A, opens] = waits
        return [launch, ("RUN-2", A, None, date(2024, 10, 1), opens, stock, "reorder_point")], {opens: 0}
    monkeypatch.setattr(cal, "shelf", shelf)
    monkeypatch.setattr(cal, "resolve", lambda *_a, **_k: {})
    cal.settle_hold({"retailer": [("x", big)], "distributor": [], "small_account": []}, [],
                    {A: [dict(sold_on=big.day, channel="retailer", units=asked, order_id="RO-000001")]}, [], [], {A: ""}, {A: 1}, h, {}, None, [load])
    assert asked - h.cuts["retailer", 0, A] == stock - waits


def test_a_run_ordered_before_the_hold_is_the_no_hold_plants_own(step):
    h, seen = step["hold"], 0
    for sku in sorted(set(h.slip) & set(step["after"])):
        on = h.slip[sku][0]
        args = step["line"][sku], step["weeks"], [], step["least"][sku]
        dark = lambda v: cal.honoured(v).get(sku, set())  # noqa: E731
        was, _ = cal.shelf(sku, args[0], cal.weekly(step["sales"][sku]), dark(step["before"]), *args[1:],
                           over=gone(step["drawn"], sku), orders=step["sales"][sku])
        now, _ = cal.shelf(sku, args[0], cal.weekly(step["after"][sku]), dark(step["verdicts"]), *args[1:], h.slip, h.replay,
                           over=gone(step["loads"], sku), orders=step["after"][sku])
        early = lambda runs: [(r[3], r[5], None if on <= r[4] < h.slip[sku][1] else r[4]) for r in runs if r[3] < on]  # noqa: E731
        due = lambda runs: [(a, b, None if c is None or c >= on else c) for a, b, c in early(runs)]  # noqa: E731
        assert due(was) == due(now), sku
        assert not any(on <= r[4] < h.slip[sku][1] for r in now), f"{sku}: a run completes at a held co-packer"
        seen += len(early(was))
    assert seen


def test_no_unit_is_shorted_twice(step):
    """Hold cut with a stockout's fill failure, with a drawn Cinderhaven cut on the same line, and with a cancel."""
    h = step["hold"]
    for (channel, place, sku), units in h.cuts.items():
        (_a, was), (_b, now) = step["asked"][channel][place], step["orders"][channel][place]
        a, b = (next(x for x in o.lines if x.sku == sku) for o in (was, now))
        assert plant.week_ending(now.day) not in cal.honoured(step["verdicts"]).get(sku, set())
        assert not was.cancel and not a.cancelled and a.current - b.current == units
        row = [r for r in now.rows if r.line is b and r.reason == ph.REASON or r is now.cancel][-1]
        assert row.line is None or (row.before, row.after) == (a.current, a.current - units)


def test_a_pos_rows_stay_in_order_after_a_cut(step):
    for channel, place, _sku in step["hold"].cuts:
        o = step["orders"][channel][place][1]
        assert [r.number for r in o.rows] == list(range(1, len(o.rows) + 1)) and o.rows == sorted(o.rows, key=lambda r: r.day)
        assert all(x.current == x.planned or x.cancelled for x in o.lines)


# ---------------------------------------------------------------- an order left out, on the built world

ORDER_TABLES = ("shopify_orders", "shopify_order_lines", "shopify_transactions", "shopify_refunds", "shopify_chargebacks",
                "map_violations", "amazon_orders", "amazon_order_lines", "amazon_fees")


@pytest.mark.db
def test_an_order_left_out_leaves_no_row_behind_and_the_payouts_still_add_up(db):
    def ask(q, *a):
        cur.execute(q, a)
        return cur.fetchall()
    cur = db.cursor()
    try:
        (refunded,), = ask("SELECT min(order_id) FROM raw.shopify_refunds")
        (box, sub, after), = ask("""SELECT o.order_id, s.subscription_id, (SELECT min(x.created_at)::date FROM raw.shopify_orders x
            WHERE x.subscription_id = s.subscription_id AND x.order_id <> o.order_id) FROM raw.shopify_subscriptions s
            JOIN raw.shopify_orders o ON o.subscription_id = s.subscription_id AND o.created_at::date = s.started_date
            WHERE (SELECT count(*) FROM raw.shopify_orders x WHERE x.subscription_id = s.subscription_id) > 1 ORDER BY 1 LIMIT 1""")
        (single, lone), = ask("""SELECT min(o.order_id), s.subscription_id FROM raw.shopify_subscriptions s JOIN raw.shopify_orders o
            ON o.subscription_id = s.subscription_id WHERE s.started_date = o.created_at::date AND (SELECT count(*) FROM raw.shopify_orders x
            WHERE x.subscription_id = s.subscription_id) = 1 GROUP BY 2 ORDER BY 1 LIMIT 1""")
        (amazon,), = ask("SELECT min(order_id) FROM raw.amazon_fees")
        (flagged,), = ask("SELECT min(order_id) FROM raw.map_violations")
        # planted, and rolled back below: the subscription that goes had ended
        cur.execute("DELETE FROM raw.shopify_subscription_cancellations WHERE subscription_id = %s", (lone,))
        cur.execute("INSERT INTO raw.shopify_subscription_cancellations VALUES ('SCN-planted', %s, '2025-12-01', 'planted')", (lone,))
        before = {t: ask(f"SELECT count(*) FROM raw.{t}")[0][0] for t in ORDER_TABLES}
        gone = [x for x in (refunded, box, single, amazon, flagged) if x]      # no flag in a world without disaster 2
        theirs = {t: ask(f"SELECT count(*) FROM raw.{t} WHERE order_id = ANY(%s)", gone)[0][0] for t in ORDER_TABLES}
        cal.leave_out(db, [(DAY, "amazon" if i == amazon else "dtc", i, A, 1) for i in gone])
        for t in ORDER_TABLES:
            assert ask(f"SELECT count(*), count(*) FILTER (WHERE order_id = ANY(%s)) FROM raw.{t}", gone) == [(before[t] - theirs[t], 0)], t
        assert ask("SELECT started_date FROM raw.shopify_subscriptions WHERE subscription_id = %s", sub) == [(after,)]
        assert ask("SELECT 1 FROM raw.shopify_subscriptions WHERE subscription_id = %s", lone) == []
        assert ask("SELECT 1 FROM raw.shopify_subscription_cancellations WHERE subscription_id = %s", lone) == []
        assert ask("""SELECT (SELECT sum(order_amount) FROM raw.shopify_transactions) = (SELECT sum(gross_amount) FROM raw.shopify_payouts),
            (SELECT sum(processing_fee) FROM raw.shopify_transactions) = (SELECT sum(fees_amount) FROM raw.shopify_payouts)""") == [(True, True)]
    finally:
        db.rollback()
        cur.close()
