"""Disaster 1's Amazon leg (plan U11, slice 11): its two listings, the lost Buy Box, the orders that land later, the jars it shares with the own site and
its lines in the ledger's entry. Each rule is read off the rows as written, and off planted faults. No world is built and no database read."""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import seed_case_pack as k  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_listings as s  # noqa: E402
import seed_marketplace as sm  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
from test_listings import B, BOX, EVENTS, LISTINGS, SIZES, problems  # noqa: E402

SEED, SKU, OTHER = 2600, "CHP-AS-002-S", "CHP-AS-003-S"          # a run seed already used up: no world is behind it
FIRST, LAST, GONE = date(2024, 8, 12), date(2024, 9, 1), date(2024, 9, 2)
YEAR_END, PEAK = date(2024, 12, 31), date(2024, 10, 15)
DAY = timedelta(days=1)
ORDERS, LINES, FEES = "raw.amazon_orders", "raw.amazon_order_lines", "raw.amazon_fees"
TWO = "two under the brand's price at once"                       # the script's one difference from the ordinary rule: two resellers, side by side


@pytest.fixture(scope="module")
def worlds():
    """((the window, its rows) with the disaster off, the same with it on)."""
    with pytest.MonkeyPatch.context() as m:
        m.delenv(inj.WORLD_VAR, raising=False)
        m.delenv(k.OFF, raising=False)
        m.setattr(c, "RUN_SEED", SEED)
        m.setattr(k, "item", lambda: (1, SKU))
        drawn = sm.orders_drawn(B, sm.pack_types(B))              # the slow part, and the same in both
        m.setattr(sm, "orders_drawn", lambda *_a: list(drawn))
        out = []
        for on in (False, True):
            m.setattr(k, "CASE_PACK_ON", on)
            out.append((sm.window(B, k.on_amazon()), sm.plan(B)))
        yield out


def cents(x) -> int:
    return round(100 * float(x))


def faults(off: dict, on: dict) -> set[str]:
    """What is wrong with the rows `on`, beside the same world's `off`."""
    out = set()
    under = lambda rows: [r for r in rows[LISTINGS] if r[1] == SKU and cents(r[5]) < SIZES[SKU].amazon]  # noqa: E731
    script = [r for r in under(on) if cents(r[5]) == 549]
    if [(r[3], r[4]) for r in script] != [(str(FIRST), str(GONE))] * 2:
        out.add("not two listings at $5.49 over the three weeks")
    clash = lambda r: r[3] <= str(LAST) and (r[4] is None or r[4] > str(FIRST))  # noqa: E731
    if sorted(r[3:6] for r in under(on) if r not in script) != sorted(r[3:6] for r in under(off) if not clash(r)):
        out.add("an ordinary listing beside them, or one gone that never met them")
    box = {(r[0], r[1]): r[2] for r in on[BOX]}
    if [box[SKU, str(w)] for w in (date(2024, 8, 17), date(2024, 8, 24), date(2024, 8, 31))] != [round(1 / 7, 4), 0, 0]:
        out.add("the Buy Box is not lost on the script's days")

    size = {line[0]: (line[1], line[2]) for line in on[LINES]}
    if any(size[o[0]][0] == SKU and str(FIRST) <= o[2] <= str(LAST) for o in on[ORDERS]):
        out.add("an order while the box is lost")
    placed = lambda rows: Counter((o[2], line[1], line[2]) for o, line in zip(rows[ORDERS], rows[LINES]))  # noqa: E731
    more = placed(on) - placed(off)
    if any(sku == SKU and not str(LAST) < day < str(PEAK) and day > str(LAST) for day, sku, _ in more):
        out.add("landed past the year's end, or on Amazon's peak dates")
    if any(sku != SKU for _, sku, _ in more):
        out.add("another size's order moved")
    year = lambda rows: Counter((o[2][:4], line[1], line[2]) for o, line in zip(rows[ORDERS], rows[LINES]))  # noqa: E731
    if year(on) != year(off):
        out.add("an order added or lost")
    spent = lambda rows: {key: sum(cents(f[5]) for f in rows[FEES] if (f[3], f[4][:4]) == key) for key in {(f[3], f[4][:4]) for f in rows[FEES]}}  # noqa: E731
    if spent(on) != spent(off):
        out.add("a year's fee moved")
    if any(e[3] == "buy_box_loss" and e[7] and e[2] < "2025" for e in on[EVENTS]):
        out.add("a notice before there is a policy")
    return out


def test_with_the_switch_off_nothing_of_it_is_there(worlds, monkeypatch):
    (w, rows), _ = worlds
    assert problems(rows) == set() and w.days is w.ordinary and not [r for r in rows[LISTINGS] if cents(r[5]) == 549]
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    monkeypatch.setattr(k, "item", lambda: pytest.fail("the item is read with the switch off"))
    monkeypatch.setattr(k, "stream", lambda *_a: pytest.fail("a stream is drawn from with the switch off"))
    found = s.draw(SIZES, sm.span).listings
    assert k.on_amazon() is None and k.resellers(found, None, SIZES) == (found, [])


def test_the_leg_passes_every_rule(worlds):
    (_, off), (_, on) = worlds
    assert faults(off, on) == set()


def test_its_rows_keep_every_ordinary_rule_but_the_one_the_script_breaks(worlds):
    """The ids, the names, the empty counts, the readings, the shares and the events: nothing but what the script does tells them apart."""
    assert problems(worlds[1][1]) == {TWO}


def change(rows, table, want, **new):
    columns = sm.COLUMNS[table]
    at = next(i for i, r in enumerate(rows[table]) if want(dict(zip(columns, r))))
    row = tuple((dict(zip(columns, rows[table][at])) | new).values())
    return {**rows, table: [*rows[table][:at], row, *rows[table][at + 1:]]}


def ours(r) -> bool:
    return cents(r["listed_price"]) == 549


def an_order(rows, sku, month):
    ids = {line[0] for line in rows[LINES] if line[1] == sku}
    return lambda r: r["order_id"] in ids and r["order_date"][:7] == month


@pytest.mark.parametrize("said, harm", [
    ("not two listings", lambda r: {**r, LISTINGS: [x for x in r[LISTINGS] if cents(x[5]) != 549]}),
    ("not two listings", lambda r: change(r, LISTINGS, ours, delisted_date="2024-09-03")),
    ("not two listings", lambda r: change(r, LISTINGS, ours, listed_price=5.48)),
    ("an ordinary listing beside them", lambda r: {**r, LISTINGS: [*r[LISTINGS], ("LST-9999", SKU, "Reseller 9999", "2024-08-20", "2024-09-05", 7.5, None)]}),
    ("the Buy Box is not lost", lambda r: change(r, BOX, lambda x: (x["sku"], x["week_ending"]) == (SKU, "2024-08-24"), buy_box_share=1.0)),
    ("an order while the box is lost", lambda r: change(r, ORDERS, an_order(r, SKU, "2024-09"), order_date="2024-08-12")),
    ("landed past the year's end", lambda r: change(r, ORDERS, an_order(r, SKU, "2024-09"), order_date="2025-01-20")),
    ("Amazon's peak dates", lambda r: change(r, ORDERS, an_order(r, SKU, "2024-09"), order_date="2024-10-15")),
    ("another size's order moved", lambda r: change(r, ORDERS, an_order(r, OTHER, "2024-08"), order_date="2024-09-30")),
    ("an order added or lost", lambda r: {**r, ORDERS: r[ORDERS][1:], LINES: r[LINES][1:]}),
    ("a year's fee moved", lambda r: change(r, FEES, lambda x: x["fee_type"] == "storage", amount=0.0)),
    ("a notice before there is a policy", lambda r: change(r, EVENTS, lambda x: x["event_type"] == "buy_box_loss" and x["event_date"] == "2024-08-12",
                                                          resolution="notice sent 2024-08-17"))])
def test_each_rule_finds_its_fault(worlds, said, harm):
    (_, off), (_, on) = worlds
    assert any(said in x for x in faults(off, harm(on)))


@pytest.mark.parametrize("new", [dict(listing_id="LST-D1"), dict(seller_name="Flipper"), dict(units_listed=1000)])
def test_a_mark_of_their_own_is_found(worlds, new):
    """A count on these two alone would mark them: no ordinary listing gives one."""
    assert problems(change(worlds[1][1], LISTINGS, ours, **new)) - {TWO}


# ---------------------------------------------------------------- the listings that give way
def test_an_ordinary_listing_that_meets_them_gives_way_whole_and_no_other_does():
    under = SIZES[SKU].amazon - 100
    x = lambda first, gone, price=under, sku=SKU: s.Listing(first, sku, price, gone)  # noqa: E731
    stays = [x(FIRST - 9 * DAY, FIRST), x(GONE, GONE + 9 * DAY), x(FIRST, GONE, SIZES[SKU].amazon), x(FIRST, GONE, SIZES[OTHER].amazon - 100, OTHER)]
    goes = [x(FIRST - 9 * DAY, FIRST + DAY), x(LAST, GONE + 9 * DAY), x(FIRST + DAY, FIRST + 8 * DAY), x(FIRST - DAY, None)]
    kept, two = k.resellers([*stays, *goes], SKU, SIZES)
    assert kept == stays and two == [s.Listing(FIRST, SKU, 549, GONE)] * 2
    lost = s.lost_days([*kept, *two], SIZES)[SKU]
    assert {FIRST + i * DAY for i in range(21)} <= lost and FIRST - DAY in lost and GONE in lost


def test_a_size_the_brand_does_not_sell_there_has_no_leg_and_a_price_not_under_its_comes_back():
    found = s.draw(SIZES, sm.span).listings
    assert k.resellers(found, "not sold there", SIZES) == (found, []) and k.sold_on_amazon(SKU) and not k.sold_on_amazon("not sold there")
    with pytest.raises(k.ComesBack, match="not under every shelf"):
        k.resellers(found, SKU, {**SIZES, SKU: SIZES[SKU]._replace(amazon=549)})


# ---------------------------------------------------------------- where the orders land
def made_up(days):
    return [(None, (OTHER, 1), False)] * len(days), list(days)


def test_they_land_in_proportion_to_each_days_own_orders():
    a, b, none = date(2024, 9, 10), date(2024, 9, 20), date(2024, 9, 15)
    drawn, days = made_up([a] * 30 + [b] * 10 + [LAST] * 5 + [PEAK] * 50 + [date(2025, 2, 1)] * 50)
    n = 4000
    got = k.land_later([*drawn, *[(None, (SKU, 1), False)] * n], [*days, *[FIRST] * n], SKU, SIZES[SKU].days, sm.in_peak)
    assert got[:len(days)] == days                                        # no other size's order moves
    at = Counter(got[len(days):])
    assert set(at) == {a, b} and none not in at and abs(at[a] / n - .75) < 4 * (.75 * .25 / n) ** .5


def test_every_day_of_the_window_moves_and_none_beside_it():
    drawn, days = made_up([date(2024, 9, 10)])
    edge = [FIRST - DAY, FIRST, LAST, GONE]
    got = k.land_later([*drawn, *[(None, (SKU, 1), False)] * 4], [*days, *edge], SKU, SIZES[SKU].days, sm.in_peak)
    assert got[1:] == [edge[0], date(2024, 9, 10), date(2024, 9, 10), edge[3]]


def test_with_nowhere_to_land_it_comes_back():
    one = [(None, (SKU, 1), False)]
    with pytest.raises(k.ComesBack, match="on every later day"):
        k.land_later(one, [FIRST], SKU, SIZES[SKU].days, sm.in_peak)       # no day after it has an order of its own
    drawn, days = made_up([date(2024, 9, 10)])
    with pytest.raises(k.ComesBack, match="on every later day"):
        k.land_later([*drawn, *one], [*days, FIRST], SKU, [], sm.in_peak)  # every later week is lost whole


def test_a_period_the_canon_prints_is_never_crossed(monkeypatch):
    """The canon's own SQL gives the periods. None of them begins or ends from the window's first day to the year's last but one, so none can move."""
    import re
    found = k.printed_periods()
    assert {(date(2024, 1, 1), YEAR_END), (date(2024, 4, 1), date(2025, 3, 31)), (date(2025, 10, 1), date(2025, 12, 31))} <= found
    text = set(re.findall(r"DATE '([0-9-]+)'", k.CANON.read_text(encoding="utf-8")))
    assert text == {str(d) for pair in found for d in pair}, "a date in the canon's SQL that is read as no period"
    assert k.held(FIRST, YEAR_END) == YEAR_END
    with pytest.raises(k.ComesBack, match="the canon prints"):
        k.held(FIRST, date(2025, 1, 1))
    monkeypatch.setattr(k, "printed_periods", lambda: {(date(2024, 7, 1), date(2024, 9, 30))})       # a third quarter that prints
    assert k.held(FIRST, date(2024, 9, 30)) and k.held(date(2024, 10, 1), YEAR_END)
    drawn, days = made_up([date(2024, 10, 2)])
    with pytest.raises(k.ComesBack, match="the canon prints"):
        k.land_later([*drawn, (None, (SKU, 1), False)], [*days, FIRST], SKU, SIZES[SKU].days, sm.in_peak)
    site = [dict(number=i, at=datetime(2024, 8, 13 + 60 * (i > 9) // 60, 9) if i < 10 else datetime(2024, 10, 5, 9), email=f"{i}", first=False, subscription=None,
                 lines=[(SKU, 1, 999)]) for i in range(20)]
    with pytest.raises(k.ComesBack, match="the canon prints"):
        k.move_orders(site, SKU)


# ---------------------------------------------------------------- the jars it shares with the own site
def test_the_site_and_amazon_together_lose_no_more_than_2000_jars():
    from test_case_pack import SKU, site_plan
    site = sum(q for o in k.lost_orders(site_plan(), SKU) for x, q, _ in o["lines"] if x == SKU)
    k.move_orders(site_plan(), SKU, amazon=2000 - site)
    with pytest.raises(k.ComesBack, match="together lose more jars"):
        k.move_orders(site_plan(), SKU, amazon=2001 - site)


def test_the_build_counts_amazons_jars_before_it_writes_the_site(monkeypatch):
    from test_case_pack import SKU, site_plan, subscribers
    monkeypatch.setattr(k, "CASE_PACK_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.setattr(c, "RUN_SEED", SEED)
    monkeypatch.setattr(k, "item", lambda: (1, SKU))
    rows, subs, _ = subscribers()
    plan = lambda: {"orders": site_plan(), "cancellations": rows, "subscriptions": subs}  # noqa: E731
    monkeypatch.setattr(k, "lost_on_amazon", lambda _b, sku: [("AZ-1", 3)] if sku == SKU else [])
    k.own_site(plan())
    monkeypatch.setattr(k, "lost_on_amazon", lambda _b, _sku: [("AZ-1", 1000), ("AZ-2", 1000)])
    with pytest.raises(k.ComesBack, match="together lose more jars"):
        k.own_site(plan())


def test_the_lost_orders_are_found_again_at_their_own_ids(worlds, monkeypatch):
    (w0, _), (w, rows) = worlds
    monkeypatch.setattr(sm, "window", lambda _b, sku: w if sku == SKU else w0)
    lost = dict(k.lost_on_amazon(B, SKU))
    size, day = {line[0]: line[1:3] for line in rows[LINES]}, {o[0]: o[2] for o in rows[ORDERS]}
    assert lost and all(size[i] == (SKU, n) and str(LAST) < day[i] < str(PEAK) for i, n in lost.items())
    inside = [n for (_, (sku, n), _), was in zip(w.drawn, w.ordinary) if sku == SKU and FIRST <= was <= LAST]
    assert sorted(lost.values()) == sorted(inside) and k.lost_on_amazon(B, None) == []


# ---------------------------------------------------------------- the plant's calendar
def test_the_calendar_reads_every_order_that_moved(worlds, monkeypatch):
    _, (w, _) = worlds
    monkeypatch.setattr(sm, "window", lambda _b, _sku: w)
    monkeypatch.setattr(k, "on_amazon", lambda: SKU)
    moved = sm.days_moved(B)
    assert sum(n for sku, was, day, n in moved if sku == SKU and was.month == 8 and day > LAST) > 0
    after = Counter()
    for (_, (sku, n), _), day in zip(w.drawn, w.days):
        after[sku, day] += n
    sales = {}
    for (sku, day), n in after.items():
        sales.setdefault(sku, []).append(dict(sold_on=day, channel="amazon", units=n, order_id=""))
    own = sm.days_moved(B, True)
    assert {sku for sku, *_ in own} == {SKU} and sum(n for *_, n in own) < sum(n for *_, n in moved)
    assert Counter({(sku, day): n for sku, was, day, n in own}).keys() <= {(sku, day) for (_, (sku, _), _), day in zip(w.drawn, w.days)}
    undone = Counter()
    for (_, (sku, n), _), was in zip(w.drawn, w.ordinary):
        undone[sku, was] += n
    assert {(SKU, x["sold_on"]): x["units"] for x in cal.as_drawn(sales, own)[SKU]} == {key: n for key, n in undone.items() if key[0] == SKU}
    back = cal.as_drawn(sales, moved)
    was = Counter()
    for day, (sku, n), _ in w.drawn:
        was[sku, day] += n
    assert {(sku, x["sold_on"]): x["units"] for sku, some in back.items() for x in some} == {key: n for key, n in was.items() if key[0] in back}


WEEK = date(2024, 9, 7)


def settled_with(monkeypatch, seed, on, own, plain):
    """settle() at `seed`, disaster 1 on or not, where its own moves (`own`) or the ordinary ones (`plain`) have one stockout week decided differently."""
    placed, without, drawn = ({SKU: [dict(sold_on=WEEK, channel="amazon", units=n, order_id="")]} for n in (1, 2, 3))
    out = {1: None, 2: cal.STOCK if own else None}
    out[3] = out[2] if not plain else cal.STOCK if out[2] is None else None
    monkeypatch.setattr(cal, "resolve", lambda some, *_a, **_k: {SKU: {WEEK: out[some[SKU][0]["units"]]}})
    monkeypatch.setattr(cal.seed_over_ship, "ON", False)      # online orders alone here: no load to ship over
    monkeypatch.setattr(cal.seed_case_pack, "move_the_week", lambda verdicts, sales, *_a: (verdicts, sales, sales, frozenset()))
    monkeypatch.setattr(cal.plant, "settle", lambda *_a: None)
    monkeypatch.setattr(cal.seed_lot_errors, "settle", lambda *_a: None)
    monkeypatch.setattr(k, "active", lambda: on)
    monkeypatch.setattr(c, "RUN_SEED", seed)
    return cal.settle(placed, {WEEK}, [], drawn=drawn, ordinary=without if on else {})


@pytest.mark.parametrize("on", [False, True])
def test_run_seed_0_stops_when_an_ordinary_move_changes_a_stockout_week(monkeypatch, on):
    with pytest.raises(RuntimeError, match="changes 1 of the plant's stockout weeks"):
        settled_with(monkeypatch, 0, on, own=False, plain=True)
    assert settled_with(monkeypatch, 0, on, own=False, plain=False) == {SKU: {WEEK: None}}


@pytest.mark.parametrize("on", [False, True])
def test_any_other_world_is_built_on_its_orders_as_placed_and_says_so(monkeypatch, tmp_path, capsys, on):
    monkeypatch.setenv(cal.REPORT, str(tmp_path / "weeks"))
    assert settled_with(monkeypatch, 14, on, own=False, plain=False) == {SKU: {WEEK: None}}
    assert not (tmp_path / "weeks").exists() and "lost weeks" not in capsys.readouterr().out
    assert settled_with(monkeypatch, 14, on, own=False, plain=True) == {SKU: {WEEK: None}}
    assert (tmp_path / "weeks").read_text() == "1" and "the lost weeks changed the plant's calendar" in capsys.readouterr().out


@pytest.mark.parametrize("seed, plain", [(0, False), (14, False), (14, True)])
def test_the_disaster_comes_back_when_its_own_moves_change_a_stockout_week(monkeypatch, seed, plain):
    with pytest.raises(k.ComesBack, match="the disaster itself moves"):
        settled_with(monkeypatch, seed, True, own=True, plain=plain)


# ---------------------------------------------------------------- the ledger's entry
def test_the_loss_is_sized_in_the_entry_and_says_the_year_is_held():
    from test_case_pack import entry
    plain, more = entry(), entry(amazon=[("AZ-0000009", 2.504), ("AZ-0000010", 9.1)])
    assert more.error.cost == round(plain.error.cost + 11.6, 2) == round(sum(q.amount for q in more.consequences), 2)
    mine = [q for q in more.consequences if q.table == ORDERS]
    assert [(q.key["order_id"], q.amount) for q in mine] == [("AZ-0000009", 2.5), ("AZ-0000010", 9.1)]
    assert all("held" in q.not_in_raw and "what the year would have been above it" in q.not_in_raw for q in mine)


def test_an_orders_margin_is_what_its_fee_rows_and_its_goods_leave(worlds):
    """Read off the rows: an order's price less its own fees, its jars' storage and inbound, and its goods, before advertising."""
    rows, g9 = worlds[1][1], lambda n: B.constant("group9_ledger", n)  # noqa: E731
    fees = Counter()
    for _, _, oid, kind, _, amount in rows[FEES]:
        fees[oid] += amount * (oid is not None and kind != "returnless_refund")
    seen = {}
    for o, (oid, sku, n, _, total) in zip(rows[ORDERS], rows[LINES]):
        if sku == SKU and str(LAST) < o[2] < str(PEAK):
            seen[n] = total - fees[oid] - n * (g9("FBA_STORAGE_UNIT") + g9("FBA_INBOUND_UNIT") + k.landed_cost(B, SKU, 1))
    assert set(seen) == set(g9("PACK_MIX")) and all(k.amazon_margin(B, SKU, n, 1) == pytest.approx(v) and v > 0 for n, v in seen.items())
    assert k.amazon_margin(B, "not sold there", 1, 1) == 0


def test_the_legs_table_and_the_leg_agree_on_every_size():
    from seed_config import ALL_SKUS, LAUNCH_SKUS
    sizes = sm.listed_sizes(B, sm.pack_types(B))
    every = [p["sku"] for p in ALL_SKUS + LAUNCH_SKUS]
    assert [k.sold_on_amazon(sku) for sku in every] == [sku in sizes for sku in every] and 0 < len(sizes) < len(every)


def test_the_calendar_reads_the_sites_orders_that_moved_and_the_boxes_never_sent(monkeypatch):
    """Put back, the site's jars are the plan's, size by size and day by day; the other channels stand."""
    import seed_own_site
    from test_case_pack import SKU, cancels, site_plan
    rows, subs = cancels()
    plan = lambda: {"orders": site_plan(), "cancellations": rows, "subscriptions": subs}  # noqa: E731
    count = lambda some: Counter(key for o in some for x, q, *_ in o["lines"] for key in [(x, o["at"].date())] * q)  # noqa: E731
    planned = count(plan()["orders"])
    monkeypatch.setattr(seed_own_site, "plan", lambda *_a: plan())
    monkeypatch.setattr(k, "active", lambda: True)
    monkeypatch.setattr(k, "item", lambda: (0, SKU))
    monkeypatch.setattr(k, "lost_on_amazon", lambda *_a: [])
    placed = count(k.own_site(plan())["orders"])
    conn = type("Conn", (), {"cursor": lambda s: s, "execute": lambda *_a: None, "fetchall": lambda _s: []})()
    sales = {sku: [dict(sold_on=date(2024, 9, 3), channel="retailer", units=5, order_id="PO")] for sku, _ in planned}
    for (sku, day), n in placed.items():
        sales[sku].append(dict(sold_on=day, channel="dtc", units=n, order_id=""))
    both = cal.undone(sales, conn)
    back = both["drawn"]
    assert both["ordinary"] == back           # no Amazon order here: every move is the disaster's
    assert SKU in back and planned != placed
    assert Counter({(sku, x["sold_on"]): x["units"] for sku, some in back.items() for x in some if x["channel"] == "dtc"}) == Counter(
        {key: n for key, n in planned.items() if key[0] in back})
    assert all(sum(x["channel"] == "retailer" for x in some) == 1 for some in back.values())
    monkeypatch.setattr(k, "active", lambda: False)
    assert cal.undone(sales, conn) == {"drawn": {}, "ordinary": {}}
