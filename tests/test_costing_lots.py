"""U9: every unit sold leaves the oldest lot, at what that lot was billed. Pure functions; the world's own tests are
tests/acceptance/test_costing_reconciliation.py and test_costing_dollars.py, which these import."""
from __future__ import annotations

import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests" / "acceptance")]

import seed_costing as sc  # noqa: E402
from test_costing_dollars import COSTS, RUNS, M, dollar_gaps  # noqa: E402
from test_costing_reconciliation import WAITING, not_yet_sold, unit_gaps  # noqa: E402

WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(156)]
PRODUCTS = {s: {"product_line": "Artisan Sauces", "cogs_per_unit": 2.10} for s in ("a", "b")}

MIN_RUN = {"a": 2000, "b": 5000}   # contract: not a registry value -- any two minimums; the world test reads A5.29


def _sales(seed=1):
    rng = random.Random(seed)
    out = {}
    for s, mean in (("a", 40), ("b", 900)):
        out[s] = [dict(sold_on=date(2023, 1, 1) + timedelta(days=d), channel="dtc", order_id=f"{s}{d}",
                       units=rng.randint(1, 2 * mean) * (6 if d % 365 > 300 else 1))
                  for d in range(0, 1097, rng.choice((1, 2)))]
    return out


def _world(sales=None, outs=None):
    sales = _sales() if sales is None else sales
    demand = {s: {w: 1 for w in WEEKS} for s in PRODUCTS}
    runs, lots, balances, snaps, issues = sc.simulate(PRODUCTS, demand, sales, outs or {}, ["b"], MIN_RUN)
    sold = {s: sum(x["units"] for x in v) for s, v in sales.items()}
    prices = sc.bill_prices(PRODUCTS, sold, [0.98, 1.01, 1.02])   # contract: not a registry value -- the lots test the bill, not the path
    return dict(sales=sales, runs=runs, lots=lots, balances=balances, snaps=snaps, issues=issues, sold=sold,
                prices=prices, cogs=sc.cogs_by_month(issues, lots, runs, prices))


OUTS = {"b": {WEEKS[60], WEEKS[61], WEEKS[110]}, "a": {WEEKS[5], WEEKS[155]}}


@pytest.fixture(scope="module", params=[None, OUTS], ids=["plain", "stockout weeks"])
def w(request):
    return _world(outs=request.param)


def _held(w):
    last = max(x[0] for x in w["snaps"])
    return {s: oh + it for d, s, oh, it, _ in w["snaps"] if d == last}


def test_units_made_are_units_sold_plus_stock(w):
    made = defaultdict(int)
    for r in w["runs"]:
        made[r[1]] += r[5]
    assert unit_gaps(made, w["sold"], _held(w)) == {}


def test_goods_billed_are_cogs_plus_stock_at_cost(w):
    basis = defaultdict(int)
    for s, v in w["sales"].items():
        for x in v:
            basis[s, sc.month_start(x["sold_on"])] += x["units"]
    runs = [(r[1], r[4], r[5], str(sc.goods_billed(w["prices"], r))) for r in w["runs"]]
    costs = [(s, mo, u, str(w["cogs"][s, mo])) for (s, mo), u in basis.items()]
    assert dollar_gaps(runs, costs, _held(w)) == {}
    month_cost = [(s, mo, u, str(w["prices"][s, mo])) for (s, mo), u in basis.items()]
    assert dollar_gaps(runs, month_cost, _held(w)), "costed at the month's own price, it must not close"


# ---------------------------------------------------------------- an online order still waiting at the last snapshot (ruling 20261227-1700)
#: The dollars suite's own small world, and two more of February's units sold in March that have not left: 15 made, 13 sold, 4 held, 2 waiting.
SOLD_WAITING = [*COSTS[:2], ("a", M, 3, "2.20")]


def _gaps(costs=SOLD_WAITING, held=4, waiting=2):
    """(units, dollars): does each check find a gap."""
    stays = not_yet_sold({"a": held}, {"a": waiting} if waiting else {})
    return bool(unit_gaps({"a": 15}, {"a": sum(c[2] for c in costs)}, stays)), bool(dollar_gaps(RUNS, costs, stays))


def test_units_an_order_waits_for_are_sold_and_are_not_stock():
    assert _gaps() == (False, False)
    assert _gaps(costs=COSTS, waiting=0) == (False, False), "nothing waiting: as it was"


@pytest.mark.parametrize("what,change,found", [
    ("a unit neither sold, held nor waiting", dict(held=3), (True, True)),
    ("stock nobody made", dict(held=5), (True, True)),
    ("the waiting order left out", dict(waiting=0), (True, True)),
    ("one unit more counted as waiting", dict(waiting=3), (True, True)),
    ("a waiting unit costed at the older lot", dict(costs=[*COSTS[:2], ("a", M, 3, "2.1333")]), (False, True)),
])
def test_a_break_beside_a_waiting_order_is_still_found(what, change, found):
    assert _gaps(**change) == found, what


def test_more_waiting_than_held_is_an_error_for_any_one_size():
    for held in ({"a": 1, "b": 9}, {"b": 9}):
        with pytest.raises(ValueError, match="more units wait than are held"):
            not_yet_sold(held, {"a": 2})


def _waiting_at_the_end():
    """A walk whose last snapshot has an online order waiting, nothing on hand, and stock on its way: (runs, issues, held, waiting)."""
    from test_over_ship import SKU, WEEKS as ALL, _load, _online_sales, _walk
    for at in range(len(ALL) - 2, len(ALL) - 14, -1):
        _over, (runs, _lots, _balances, snaps, issues) = _walk([_load(at, 10 ** 6, weeks_out=20)], _online_sales())
        day, _sku, on_hand, in_transit, _rate = snaps[-1]
        waiting = sum(n for _lc, _s, x, n in issues if x["channel"] == "dtc" and x.get("ship_date") and x["ship_date"] > day)
        if waiting and not on_hand:
            return runs, issues, {SKU: on_hand + in_transit}, {SKU: waiting}
    pytest.fail("no load left an order waiting at the end: the case is not exercised")


def test_a_walk_that_ends_with_an_order_waiting_closes_and_a_unit_gone_does_not():
    runs, issues, held, waiting = _waiting_at_the_end()
    (sku, n), = held.items()
    made, sold = {sku: sum(r[5] for r in runs)}, {sku: sum(i[3] for i in issues)}
    assert unit_gaps(made, sold, held) == {sku: -waiting[sku]}, "as the check was: the waiting units counted twice"
    assert unit_gaps(made, sold, not_yet_sold(held, waiting)) == {}
    assert unit_gaps(made, sold, not_yet_sold({sku: n - 1}, waiting)) == {sku: 1}


@pytest.mark.db
def test_only_an_online_unit_sold_by_the_last_snapshot_and_gone_after_it_waits(db):
    """On the built world, in a transaction that is rolled back: one row planted for each side of each term."""
    def waiting(cur):
        cur.execute(WAITING)
        return dict(cur.fetchall())
    with db.cursor() as cur:
        cur.execute("SELECT lot_code, sku FROM costing.dim_inventory_lots ORDER BY 1 LIMIT 1")
        lot, sku = cur.fetchone()
        was = waiting(cur).get(sku, 0)
        for channel, sold, left, counts in (
                ("dtc", 0, 1, True), ("amazon", -9, 1, True), ("dtc", -9, 0, False), ("dtc", 1, 8, False), ("dtc", 0, None, False),
                ("retailer", 0, 1, False), ("distributor", 0, 1, False), ("small_account", 0, 1, False)):
            cur.execute("SAVEPOINT one")
            cur.execute("INSERT INTO costing.fct_lot_shipments (lot_code, channel, order_id, sku, units, sold_on, ship_date) "
                        "SELECT %s, %s, 'PLANTED', %s, 7, max(snapshot_date) + %s::int, max(snapshot_date) + %s::int FROM costing.fct_inventory_snapshot",
                        (lot, channel, sku, sold, left))
            assert (waiting(cur).get(sku, 0) - was == 7) is counts, (channel, sold, left)
            cur.execute("ROLLBACK TO SAVEPOINT one")


def test_every_unit_sold_has_a_lot_made_by_then(w):
    made_on = {lc: d for lc, _, _, d, _, _ in w["lots"]}
    size = {lc: u for lc, *_, u in w["lots"]}
    by_line, by_lot = defaultdict(int), defaultdict(int)
    for lc, s, x, n in w["issues"]:
        assert made_on[lc] <= x["sold_on"]
        by_line[s, x["order_id"]] += n
        by_lot[lc] += n
    assert by_line == {(s, x["order_id"]): x["units"] for s, v in w["sales"].items() for x in v}
    assert all(n <= size[lc] for lc, n in by_lot.items())


def test_the_oldest_lot_leaves_first(w):
    order = {lc: i for i, (lc, *_) in enumerate(w["lots"])}
    for s in PRODUCTS:
        seq = [order[lc] for lc, sku, _, _ in w["issues"] if sku == s]
        assert seq == sorted(seq)


def test_the_balances_are_the_snapshot(w):
    by = defaultdict(int)
    for d, _, s, u in w["balances"]:
        by[d, s] += u
    assert all(by[d, s] == oh for d, s, oh, _, _ in w["snaps"])


def _slow(seed, dark=()):
    """A nine-month size selling a few units a day against a minimum run that would last it longer: its lots date out."""
    rng = random.Random(seed)
    sales = [dict(sold_on=date(2023, 1, 1) + timedelta(days=d), channel="dtc", order_id=str(d), units=rng.randint(1, 9))
             for d in range(0, 1090, rng.randint(1, 6))]
    got = sc.simulate({"slow": {"product_line": "Snack Bites"}}, {}, {"slow": sales}, {"slow": set(dark)}, [], {"slow": 2000}, weeks=WEEKS)
    return sales, *got


def past_expiry(lots, balances, issues) -> tuple[int, int]:
    """(units sold after their lot's expiry, units in a balance after it)."""
    ends = {lot[0]: lot[4] for lot in lots}
    return sum(n for lc, _, x, n in issues if x["sold_on"] > ends[lc]), sum(u for w, lc, _, u in balances if w > ends[lc])


@pytest.mark.parametrize("seed", range(12))
def test_a_dated_lot_is_written_off_and_every_sale_is_still_made(seed):
    sales, runs, lots, balances, snaps, issues = _slow(seed)
    assert past_expiry(lots, balances, issues) == (0, 0)
    assert sum(n for *_, n in issues) == sum(x["units"] for x in sales)
    last, sold = snaps[-1], defaultdict(int)
    for lc, _, _, n in issues:
        sold[lc] += n
    left = sum(r[5] for r in runs) - sum(sold.values()) - last[2] - last[3]
    gone = sum(lot[5] - sold[lot[0]] for lot in lots if lot[4] < last[0] + timedelta(days=7))
    assert left == gone > 0, "every unit made is sold, held, on the way, or in a lot that dated out"
    assert not [w for w, _, on_hand, *_ in snaps if not on_hand], "a write-off never empties a planned shelf"


@pytest.mark.parametrize("seed", range(12))
def test_a_stockout_week_with_dated_lots_still_sells_every_unit_in_date(seed):
    sales, _, lots, balances, _, issues = _slow(seed, dark={WEEKS[30 + seed], WEEKS[75 + seed], WEEKS[76 + seed], WEEKS[130]})
    assert past_expiry(lots, balances, issues) == (0, 0)
    assert sum(n for *_, n in issues) == sum(x["units"] for x in sales)


def _goods_back(seed):
    """A load over that leaves with units of the first lot and comes back when that lot is past its date."""
    import seed_over_ship as so
    left, back = date(2023, 6, 1), date(2024, 6, 1)
    sales, *_ = _slow(seed)
    sales.append(dict(sold_on=left, channel="retailer", order_id="R1", units=40))
    over = so.Walk([so.Load("R1", "slow", "slip", left, left, back, 60, back)])
    got = sc.simulate({"slow": {"product_line": "Snack Bites"}}, {}, {"slow": sales}, {}, [], {"slow": 2000}, weeks=WEEKS, over=over)
    return sales, over, *got


@pytest.mark.parametrize("seed", range(4))
def test_goods_that_date_out_on_their_way_back_are_written_off(seed):
    sales, over, _runs, lots, balances, _snaps, issues = _goods_back(seed)
    assert over.sent == {("R1", "slow"): 60} and lots[0][4] < date(2024, 6, 1)
    assert past_expiry(lots, balances, issues) == (0, 0)
    assert sum(n for *_, n in issues) == sum(x["units"] for x in sales)


def test_a_lot_kept_past_its_date_is_sold_when_nothing_dates_out(monkeypatch):
    """The fault this slice removes: with a shelf life nobody enforces, the same size sells old stock."""
    monkeypatch.setitem(sc.SHELF_LIFE_MONTHS, "Snack Bites", 60)
    _, _, lots, balances, _, issues = _slow(0)
    short = [(*lot[:4], lot[3] + timedelta(days=270), lot[5]) for lot in lots]
    assert min(past_expiry(short, balances, issues)) > 0


def test_a_held_back_reorder_runs_stock_down_to_nothing():
    """With no week held back, stock never reaches zero; held back throughout, it does, and every sale is still met."""
    def empty(x):
        return sum(1 for d, s, oh, *_ in x["snaps"] if s == "b" and oh == 0 and d < WEEKS[-30])
    dark = _world(outs={"b": set(WEEKS)})
    assert empty(_world()) == 0 < empty(dark)
    assert sum(n for _, s, _, n in dark["issues"] if s == "b") == dark["sold"]["b"]


def test_sales_past_the_last_scan_week_are_inside_a_snapshot():
    sales = {"a": [dict(sold_on=date(2026, 1, 1), channel="dtc", order_id="x", units=3)]}
    x = _world(sales)
    assert max(s[0] for s in x["snaps"]) >= date(2026, 1, 1) and sum(n for *_, n in x["issues"]) == 3


def test_no_sales_is_an_error():
    with pytest.raises(RuntimeError, match="no units sold"):
        sc.simulate(PRODUCTS, {}, {}, {}, [], MIN_RUN)


class _Bundle:
    """One co-pack invoice a co-packer, dated after every run."""
    def supplier_terms(self, _cls):
        return 30

    def copack_purchases(self):
        return {"days": [{"day": date(2026, 1, 1), "larger": 0.1, "smaller": 0.0}]}


def _causes(monkeypatch, runs):
    """{(size, day ordered): (surcharge, fee, credit)} for each run, billed alone."""
    monkeypatch.setattr(sc, "goods_billed", lambda prices, run: 10_000.0)
    return {(r[1], r[3]): sc.copack_invoices(_Bundle(), [r], {}, {(r_, 2026): 1.0 for r_ in ("larger", "smaller")})[0][8:] for r in runs}


def _runs(units):
    sid = sc.COPACKER_ID["larger"]
    return [(f"RUN-{i:05d}", "a", sid, d, d + timedelta(days=42), u, "reorder_point")
            for i, (d, u) in enumerate(zip(WEEKS[:60], units), 1)]


def test_a_runs_invoice_causes_are_its_own(monkeypatch):
    base = _causes(monkeypatch, _runs([9000] * 60))
    fewer = _causes(monkeypatch, _runs([9000] * 60)[7:])                      # seven runs gone, every later run renumbered
    assert fewer == {k: base[k] for k in fewer}
    assert _causes(monkeypatch, _runs([5000] * 60)) == base                   # nor does a run's size
    assert {c[1] for c in base.values()} == {0}                               # no small-run fee: no run is small
    assert {c[0] > 0 for c in base.values()} == {c[2] > 0 for c in base.values()} == {True, False}   # the causes do vary


def test_a_shipments_store_does_not_depend_on_the_runs_or_the_causes():
    draw = lambda ship, sku: sc.store_rng(ship, sku).random()  # noqa: E731
    assert draw("RET-A:2024-01-02:1", "a") == draw("RET-A:2024-01-02:1", "a")
    assert len({draw("RET-A:2024-01-02:1", "a"), draw("RET-A:2024-01-02:1", "b"), draw("RET-B:2024-01-02:1", "a"), sc.cause_rng("a", WEEKS[0]).random()}) == 4


def small_runs(rows, minimum):
    """rows: (run id, size, units). The runs under their size's minimum."""
    return [r[0] for r in rows if r[2] < minimum[r[1]]]


def test_no_run_is_under_its_sizes_minimum(w):
    rows = [(r[0], r[1], r[5]) for r in w["runs"]]
    assert small_runs(rows, MIN_RUN) == []
    assert any(r[6] == "launch_build" for r in w["runs"])
    assert small_runs(rows + [("RUN-X", "a", 1)], MIN_RUN) == ["RUN-X"]        # seed 3's one-unit run, 2026-12-17


def test_a_shortfall_is_raised_to_the_minimum_and_a_large_one_is_not():
    held = {"a": set(WEEKS[20:40]), "b": set(WEEKS[20:40])}                    # a slow size and a fast one, held back
    sizes = defaultdict(list)
    for r in _world(outs=held)["runs"]:
        sizes[r[1]].append(r[5])
    assert MIN_RUN["a"] in sizes["a"] and any(u > MIN_RUN["b"] for u in sizes["b"])
