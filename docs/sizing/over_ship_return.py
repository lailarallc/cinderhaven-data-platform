"""U11 slice 5: the case-pack slips' goods come back at Cinderhaven's freight (owner, 2026-12-23). What the return costs under each
freight figure there is, and what the goods' absence does to stock, fill, cash and the supplier hold. Offline.

By hand on GitHub, on a made-up run seed: pricing the orders draws setup errors and stale price cells, so on a built world's seed
nothing it prints may be sent (tests/ci_by_hand.py). Every stream of the made-up world starts from that seed (seed_config.init_rng, keyed_rng).

    seed=5000 docs/sizing/over_ship_return.py                 about a minute; prints only. A5.41's wait, 3 and 7 days, from the day
                                                              a load is found (owner queue 20261223-1415)
    seed=5000 docs/sizing/over_ship_return.py --wait 5 14     another wait, at small shops and at retailers and distributors
    seed=5000 docs/sizing/over_ship_return.py --wait 0 0 --dock
                                                              A6.10's 3 days counted from the dock: ruling 20261223-1330's table
    seed=5000 docs/sizing/over_ship_return.py --walk          about a minute: costing's own walk of the shelf, one slip at a
                                                              time, for the close table (close_table)

The shelf is seed_costing.simulate's under seed_costing.stock_policy, so both parts read the plant's present stock. The figures of
2026-12-23 were sized before that policy, on about twice the stock.

The hold dates below read the vendored ledger, the signed one (keystroke_hold.basis checks it by hash), each cost alone and paid on one
day. The close table's order, every cost on the one before it, is over_ship_hold.py, which starts --walk itself and reads its last line.

Expectations only: A5.13's count, spread over every line by A6.02's and A6.32's rates for its entry channel, times that line's own
size. No error is drawn, no database is opened and nothing comes from truth. The world is background_errors.py's. Its online
orders are made up (tests/po_world.py), so the plant's shelf is an estimate.

No row priced a partner-to-Cinderhaven return, so this printed what each candidate would give; the owner registered A5.40 from it.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation"), str(ROOT / "docs" / "sizing"), str(ROOT / "vendor" / "realism")]
import background_errors as be
import group9_ledger as G
import group10_floors as F
import po_world
import seed_orders
import seed_over_ship as over_ship
import seed_plant_calendar as calendar
import seed_plant_stockouts as plant
import seed_config
import seed_small_accounts
from seed_config import A529_MIN_RUN_UNITS, A610_LAG_DAYS, ALL_PRODUCTS, WINDOW_END
from seed_costing import cost_path, week_ends
from seed_ladder import CENTS, MILLION
from seed_po_revisions import PACK

N, YEARS, row = be.N, be.YEARS, be.row
PRODUCT = {p["sku"]: p for p in ALL_PRODUCTS}
MANUAL, EDI = 0.074, 0.001                       # A6.02's and A6.32's line error rates, manual and EDI
EDI_BAND = (0.0005, 0.005)                       # A6.32
PARCEL = 22                                      # A3.26's middle, $ a 13 lb case
REDELIVERY = 250                                 # A5.24's accessorial, $
FREIGHT_IN = 0.07                                # A3.01, of manufactured cost
#: A5.40, return freight, $ a hundredweight, 2023 to 2025 (owner, 2026-12-23): typed here until the bundle that holds the row is vendored
RETURN_CWT = (31.31, 32.05, 33.31)
#: A5.41, days a load waits at a small shop, and at a retailer or distributor (owner, 2026-12-23): typed here until the same
WAIT = (3, 7)
EDI_EVERY = 10                                   # --walk takes one EDI line in ten, at ten times its chance: each has 1/74 a keyed line's


def candidates(world, edi_rate=EDI) -> list[dict]:
    """Every line that ships, with the extra its own-pack slip would send and the slips expected of it in its year."""
    cost, out = cost_path(be.B), []
    for account, _, _, o in world:
        t = o.day.year - YEARS[0]
        if o.cancel or o.ship > WINDOW_END:
            continue
        edi = account in be.f.EDI or account == be.f.EDI_FROM_Y3 and t == N - 1
        for ln in o.lines:
            if ln.cancelled or ln.current <= 0 or plant.out(ln.sku, o.day):
                continue
            p, extra = PRODUCT[ln.sku], ln.current * (PACK[ln.sku] - 1)
            out.append(dict(t=t, account=account, sku=ln.sku, edi=edi, extra=extra, left=o.ship, weight=edi_rate if edi else MANUAL,
                            cases=extra / PACK[ln.sku], lb=extra / PACK[ln.sku] * p["case_weight_lbs"], price=extra * ln.price / CENTS,
                            cost=extra * float(p["cogs_per_unit"]) * cost[t]))
    for t in range(N):
        mine = [x for x in out if x["t"] == t]
        slips = len(mine) * be.ROWS["over-ship"][0][t] / 100 * be.ROWS["mix"][0][1]
        whole = sum(x["weight"] for x in mine)
        for x in mine:
            x["p"] = slips * x["weight"] / whole
    return out


def days_out(account: str, wait: tuple = WAIT, dock: bool = False) -> int:
    """A5.06's transit there, A6.10's median to find a unit slip, A5.41's wait, and the same transit back. The 3 days to find it run
    from the day it ships, and it is not found before it arrives; with `dock`, from the day it arrives."""
    low, high = seed_small_accounts.TRANSIT_DAYS if account == "small" else seed_orders.TRANSIT[account]
    there, find = (low + high) / 2, A610_LAG_DAYS["uom_keying"]
    return round((there + find if dock else max(there, find)) + there) + wait[account != "small"]


def shelves(world) -> dict[str, dict]:
    """{size: {week end: units on hand}}: costing's own walk on the standing orders and the settled stockout weeks."""
    channel = lambda retail, dist: "retailer" if retail else "distributor" if dist else "small_account"  # noqa: E731
    by = defaultdict(list)
    for _, retail, dist, o in world:
        by[channel(retail, dist)].append(o)
    sales = calendar.standing(by["retailer"], by["distributor"], by["small_account"], po_world.online_sales())
    weeks = week_ends(set(seed_orders.week_ends()), max(x["sold_on"] for v in sales.values() for x in v))
    out = {}
    for sku, rows in sales.items():
        dark = {w for w in weeks if plant.out(sku, w)}
        p = PRODUCT[sku]
        out[sku] = calendar.shelf(sku, p["product_line"], calendar.weekly(rows), dark, weeks, [], A529_MIN_RUN_UNITS[p["mode"]])[1]
    return out


def short(x: dict, shelf: dict, wait: int) -> tuple[bool, float]:
    """(more than the shelf holds the week it leaves?, units others' orders go short before it is back). It ships no more than is there."""
    first = plant.week_ending(x["left"])
    held = shelf.get(first, 0)
    gone, back, worst, w = min(x["extra"], held), x["left"] + timedelta(days=wait), 0.0, first + timedelta(days=7)
    while w <= plant.week_ending(back) and w in shelf:
        if w < back or w - timedelta(days=7) < back:     # out for some of that week: its orders meet a shelf without it
            worst = max(worst, gone - shelf[w])
        w += timedelta(days=7)
    return x["extra"] > held, worst


def emptied(x: dict, shelf: dict, wait: int) -> list[date]:
    """The week ends, before the goods are back, at which the slip leaves a shelf empty that would have held something."""
    first = plant.week_ending(x["left"])
    gone, back = min(x["extra"], shelf.get(first, 0)), x["left"] + timedelta(days=wait)
    return [w for w in shelf if first <= w < back and 0 < shelf[w] <= gone]


def hold(lump: float = 0.0, when: date = date(2023, 1, 2)) -> date:
    """The first supplier hold when $M `lump` leaves the bank on `when` and never comes back (the ledger's own call, reversed)."""
    return F.holds(G.daily_ledger(call=(-lump, when)))[0] if lump else F.hold_day()


# ---------------------------------------------------------------- the close table: costing's own walk, one slip at a time
def online_at_a101() -> list[dict]:
    """The online orders at A1.01's dollars, one a size a week, each size selling alike at its shelf price. The made-up 60 a week
    of tests/po_world.py is under half of it, and how many wait is asked of these."""
    rows = [x for x in ONLINE_SALES() if x["sold_on"].year in YEARS]
    listed = Counter()
    for x in rows:
        listed[x["sold_on"].year] += float(PRODUCT[x["sku"]]["msrp"])
    return [dict(x, units=round(po_world.ONLINE_GROSS[x["sold_on"].year] / listed[x["sold_on"].year])) for x in rows]


ONLINE_SALES = po_world.online_sales


def _one_size(job: tuple) -> dict:
    """What each slip of one size does to its shelf, times its chance: {(what, year): amount}."""
    sku, rows, dark, weeks, slips, path = job
    p, out = PRODUCT[sku], Counter()
    unit = float(p["cogs_per_unit"])
    price = {x["order_id"]: x["price"] for x in rows}
    left = [x for x in rows if x["channel"] not in plant.WHOLESALE or plant.week_ending(x["sold_on"]) not in dark]

    def walked(loads):
        over = over_ship.Walk(loads)
        runs, lots, _b, snaps, issues = calendar.seed_costing.simulate({sku: {"product_line": p["product_line"]}}, {}, {sku: left}, {sku: dark},
                                                                  [], {sku: A529_MIN_RUN_UNITS[p["mode"]]}, weeks=weeks, over=over)
        made = {r[0]: r[4] for r in runs}
        bill = {lot: unit * path[min(max(made[rid].year - YEARS[0], 0), N - 1)] for lot, _s, rid, *_ in lots}
        goods = Counter()
        for lot, _s, x, n in issues:
            goods[x["sold_on"].year] += n * bill[lot]
        return over, goods, issues, bill, {w: n for w, _s, n, *_ in snaps}
    _over, base, plain, plain_bill, held = walked([])
    was = {}
    for lot, _s, x, _n in plain:
        was.setdefault((x["channel"], x["sold_on"]), plain_bill[lot])
    out["held"] = held
    for load, chance, t in slips:
        if load.back is None:
            sent = 0 if plant.week_ending(load.sold_on) in dark else min(load.wanted, held.get(plant.week_ending(load.left), 0))
            out["kept, slips", t] += chance * bool(sent)
            out["kept, $ at cost", t] += chance * sent * unit * path[t]
            continue
        over, goods, issues, bill, now = walked([load])
        out["loads", t] += chance * bool(over.sent)
        out["cwt", t] += chance * sum(over.sent.values()) / p["case_pack_qty"] * p["case_weight_lbs"] / 100
        for (order, _s), n in over.short.items():
            y = DAY[order].year - YEARS[0]
            out["short, units", y] += chance * n
            out["short, $", y] += chance * n * price[order] / CENTS
        for w, n in now.items():
            if w.year in YEARS:
                out["weeks emptied", w.year - YEARS[0]] += chance * (bool(held[w]) - bool(n))
        for y in YEARS:
            out["goods, $", y - YEARS[0]] += chance * (goods[y] - base[y])
        for lot, _s, x, n in issues:
            if x["channel"] in plant.WHOLESALE or not x.get("ship_date"):
                continue
            y, late = x["sold_on"].year - YEARS[0], (plant.week_ending(x["ship_date"]) - plant.week_ending(x["sold_on"])).days // 7
            out["waits, units", y] += chance * n
            out["waits, unit-weeks", y] += chance * n * late
            out["waits, over 4 weeks", y] += chance * n * (late > 4)
            out["waits, over the year end", y] += chance * n * (x["ship_date"].year > x["sold_on"].year)
            out["waits, after the window", y] += chance * n * (x["ship_date"] > WINDOW_END)
            out["waits, goods $", y] += chance * n * (bill[lot] - was[x["channel"], x["sold_on"]])
            out["longest"] = max(out["longest"], late)
        out["never sent", t] += chance * over.owed(sku)
    return out


DAY: dict = {}


def _share_days(days: dict) -> None:
    DAY.update(days)


def costs(got: dict) -> dict:
    """The close table's three lines of `got`, close_table's sums, $ by year, and the online units a load would leave unsold."""
    year = lambda k: [float(got[k, t]) for t in range(N)]  # noqa: E731
    return {"return freight": [a * r for a, r in zip(year("cwt"), RETURN_CWT)], "cases partners keep, at cost": year("kept, $ at cost"),
            "sales lost on short orders, a ceiling": year("short, $"), "never sent": sum(year("never sent"))}


def close_table(wait: tuple, dock: bool) -> None:
    """The costs of U11's loads that no other table sizes, by year: the cases partners keep, the orders left short, and what the online
    orders at an emptied shelf do. seed_costing.simulate and seed_over_ship.Walk, on the settled orders, with one slip in it at a
    time and each times its registered chance: two loads of a size out together are not in it."""
    po_world.online_sales = online_at_a101
    world, b = be.orders(), be.B
    by = defaultdict(list)
    for account, retail, dist, o in world:
        by["retailer" if retail else "distributor" if dist else "small_account"].append((account, o))
    orders = [(account, over_ship.order_id(c, i), o) for c in plant.WHOLESALE for i, (account, o) in enumerate(by[c], 1)]
    sales = calendar.standing(*([o for _, o in by[c]] for c in plant.WHOLESALE), po_world.online_sales())
    cents_of = {(oid, ln.sku): ln.price for _, oid, o in orders for ln in o.lines}
    for sku, rows in sales.items():
        for x in rows:
            x["price"] = cents_of.get((x["order_id"], sku), 0)
    weeks = week_ends(set(seed_orders.week_ends()), max(x["sold_on"] for v in sales.values() for x in v))
    slips, seen = defaultdict(list), 0
    for x in over_ship.candidates(orders, b):
        transit = (x.door - x.left).days
        found = x.door + timedelta(days=A610_LAG_DAYS["uom_keying"]) if dock else over_ship.found_on(x.left, x.door)
        back = found + timedelta(days=wait[x.buyer != over_ship.SHOP] + transit)
        seen += x.edi
        times = 1 if not x.edi else EDI_EVERY if seen % EDI_EVERY == 0 else 0
        for kind, home, n in ((over_ship.OWN_PACK, back, times), (over_ship.ONE_CASE, None, 1)):
            if n:
                slips[x.sku].append((over_ship.Load(x.order, x.sku, kind, x.sold_on, x.left, home, x.extra(kind),
                                                   found if home else None), x.chance[kind] * n, x.year))
    jobs = [(s, rows, {w for w in weeks if plant.out(s, w)}, weeks, slips[s], cost_path(b)) for s, rows in sales.items()]
    got, longest = Counter(), 0
    with ProcessPoolExecutor(6, initializer=_share_days, initargs=({oid: o.day for _, oid, o in orders},)) as pool:
        for some in pool.map(_one_size, sorted(jobs, key=lambda j: -len(j[4]))):
            some.pop("held")
            longest = max(longest, some.pop("longest", 0))
            got.update(some)
    v = lambda k: [got[k, t] for t in range(N)]  # noqa: E731
    print(f"{'':<84}" + "".join(f"{y:>11}" for y in YEARS))
    print(f"4. FOR THE CLOSE TABLE: a wait of {wait[0]} and {wait[1]} days, the 3 days to find a load from the {'dock' if dock else 'ship day'}")
    sold = [sum(x["units"] for r in sales.values() for x in r if not x["order_id"] and x["sold_on"].year == y) for y in YEARS]
    asked = [sum(x["units"] for r in sales.values() for x in r if x["order_id"] and x["sold_on"].year == y) for y in YEARS]
    row("case-pack loads that ship something over", v("loads"))
    row("  their return freight at A5.40, $", [a * r for a, r in zip(v("cwt"), RETURN_CWT)], ",.0f")
    row("one-case slips that ship", v("kept, slips"))
    row("  kept cases, at manufactured cost, $", v("kept, $ at cost"), ",.0f")
    row("wholesale units left short", v("short, units"), ",.0f")
    row("  gross lost on them, at invoice price, $", v("short, $"), ",.0f")
    row("  points off internal fill", [100 * a / c for a, c in zip(v("short, units"), asked)], ",.4f")
    row("size-weeks emptied", v("weeks emptied"), ",.2f")
    row("cost of goods, all of the loads' effects, $", v("goods, $"), ",.0f")
    row("online units sold, for scale", sold, ",.0f")
    row("online units that wait", v("waits, units"), ",.2f")
    row("  weeks they wait, mean", [a / c if c else 0 for a, c in zip(v("waits, unit-weeks"), v("waits, units"))], ",.1f")
    row("  of them more than four weeks", v("waits, over 4 weeks"), ",.2f")
    row("  of them shipped in the next calendar year", v("waits, over the year end"), ",.3f")
    row("  of them shipped after the window", v("waits, after the window"), ",.3f")
    row("  what waiting does to cost of goods, by order date, $", v("waits, goods $"), ",.2f")
    row("online units no later stock fills: a lost sale", v("never sent"), ",.4f")
    print(f"  the longest any slip would make one wait, weeks: {longest}")
    print(json.dumps(costs(got)))


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("--wait", nargs=2, type=int, default=WAIT, metavar=("SHOPS", "PARTNERS"))
    ask.add_argument("--dock", action="store_true")
    ask.add_argument("--walk", action="store_true")
    asked = ask.parse_args()
    if seed_config.RUN_SEED in range(30):
        raise SystemExit("a built world's run seed: start it with seed=5000")
    if asked.walk:
        return close_table(tuple(asked.wait), asked.dock)
    out = lambda account: days_out(account, tuple(asked.wait), asked.dock)  # noqa: E731
    world = be.orders()
    lines = candidates(world)
    total = lambda fn, some=lines: [sum(x["p"] * fn(x) for x in some if x["t"] == t) for t in range(N)]  # noqa: E731
    n = total(lambda x: 1)
    print(f"{'':<84}" + "".join(f"{y:>11}" for y in YEARS))
    print("1. THE SLIPS, SPREAD BY ENTRY CHANNEL")
    row("case-pack slips a year (A5.13's 30%)", n)
    row("  at EDI accounts", total(lambda x: x["edi"]))
    row("  at retailers and distributors keyed by hand", total(lambda x: not x["edi"] and x["account"] != "small"))
    row("  at small accounts", total(lambda x: x["account"] == "small"))
    price, cost, pounds, cases = (total(lambda x, k=k: x[k]) for k in ("price", "cost", "lb", "cases"))
    row("extra goods at invoice price, $", price, ",.0f")
    row("extra goods at cost, $", cost, ",.0f")
    row("extra units", total(lambda x: x["extra"]), ",.0f")
    row("  as % of units first ordered", [100 * a / b for a, b in zip(total(lambda x: x["extra"]), be.lines(world)[1])], ",.3f")
    for edge in EDI_BAND:
        other = candidates(world, edge)
        row(f"  at invoice price with A6.32 at {100 * edge:g}%, $", total(lambda x: x["price"], other), ",.0f")
    row("a slip, mean: invoice price, $", [a / b for a, b in zip(price, n)], ",.0f")
    row("  cases", [a / b for a, b in zip(cases, n)], ",.0f")
    row("  pounds", [a / b for a, b in zip(pounds, n)], ",.0f")
    row("  share under 150 lb, %", [100 * a / b for a, b in zip(total(lambda x: x["lb"] < 150), n)], ",.0f")

    print("\n   THE RETURN, $ A YEAR, UNDER EACH FREIGHT FIGURE (none is a return rate)")
    parcel = [G.amazon_parcel_in_freight(t) + G.own_site_dollars(t) / MILLION * s for t, s in enumerate((0.250, 0.261, 0.272))]
    whole = [(G.FREIGHT_PCT * G.GROSS[t] - parcel[t]) / (G.GROSS[t] * (1 - G.S_DTC)) for t in range(N)]
    row("A5.24 less the parcels, A9.01's way: outbound freight, % of wholesale dollars", [100 * x for x in whole], ",.2f")
    priced = {"A5.24, that rate on the goods' invoice price": [a * b for a, b in zip(price, whole)],
              "A5.24, 5.5% as printed": [a * G.FREIGHT_PCT for a in price],
              "A5.24's redelivery, $250 a slip": [x * REDELIVERY for x in n],
              "A3.01's freight-in, 7% of manufactured cost": [x * FREIGHT_IN for x in cost],
              "A3.26's parcel, $22 a 13 lb case, by weight": [x / 13 * PARCEL for x in pounds],
              "A5.40, a published LTL rate, $ a hundredweight": [a / 100 * b for a, b in zip(pounds, RETURN_CWT)]}
    for what, v in priced.items():
        row(what, v, ",.0f")
        row("  a slip", [a / b for a, b in zip(v, n)], ",.0f")
    ebitda = G.pnl()["ebitda"]
    print("   A9.02's EBITDA, $M, if the return is added to the P&L (it prints three decimals)")
    row("  as signed", ebitda, ",.3f")
    for what, v in priced.items():
        row(f"  {what}", [a - b / MILLION for a, b in zip(ebitda, v)], ",.3f")
    big = total(lambda x: x["account"] != "small")
    row("A10.17's overage fee, if every retailer's and distributor's slip drew one, $", [
        x * be.g10("A1017_MEAN")["overage"] for x in big], ",.0f")

    print("\n2. WHILE THE GOODS ARE OUT")
    shelf = shelves(world)
    units = [sum(ln.current for *_, o in world if o.day.year == y and not o.cancel for ln in o.lines if not ln.cancelled) for y in YEARS]
    row(f"days out, mean (transit twice, 3 days to find, {asked.wait[0]} and {asked.wait[1]} to start back)", [
        a / b for a, b in zip(total(lambda x: out(x["account"])), n)])
    row("goods out on an average day, at cost, $", [a / 365 for a in total(lambda x: x["cost"] * out(x["account"]))], ",.0f")
    there = lambda x: min(x["extra"], shelf[x["sku"]].get(plant.week_ending(x["left"]), 0)) / x["extra"]  # noqa: E731
    row("extra goods at invoice price if a slip ships no more than the shelf holds, $", total(lambda x: x["price"] * there(x)), ",.0f")
    fill = [100 - x for x in F.A511_INTERNAL]
    for what, scale in (("as above", 1), ("two weeks longer", None)):
        wait = lambda x, s=scale: out(x["account"]) + (0 if s else 14)  # noqa: E731
        got = {id(x): short(x, shelf[x["sku"]], wait(x)) for x in lines}
        print(f"  back in the days {what}")
        row("    slips larger than all the plant holds of the size, %", [
            100 * a / b for a, b in zip(total(lambda x: got[id(x)][0]), n)])
        lost = total(lambda x: got[id(x)][1])
        row("    slips that leave another order short, a year", total(lambda x: got[id(x)][1] > 0), ",.1f")
        row("    units other orders go short, a year", lost, ",.0f")
        row("    points off internal fill", [100 * a / b for a, b in zip(lost, units)], ",.4f")
    row("  A5.11's internal fill, as signed", [100 - x for x in fill], ",.4f")

    print("\n   CAPPED AT THE SHELF (ruled 2026-12-23): the return, and what the shorts do to gross and to A5.21")
    sent = total(lambda x: x["lb"] * there(x))
    capped = [a / 100 * b for a, b in zip(sent, RETURN_CWT)]
    light = lambda x: x["lb"] * there(x) < 150  # noqa: E731
    mixed = total(lambda x: x["lb"] * there(x) * (PARCEL / 13 if light(x) else RETURN_CWT[x["t"]] / 100))
    row("slips that meet an empty shelf and ship nothing extra", total(lambda x: there(x) == 0))
    row("the return at A5.40, $", capped, ",.0f")
    row("  with slips under 150 lb at A3.26's parcel rate, $", mixed, ",.0f")
    row("A9.02's EBITDA with it, $M", [a - b / MILLION for a, b in zip(ebitda, capped)], ",.4f")
    row("  with the parcels", [a - b / MILLION for a, b in zip(ebitda, mixed)], ",.4f")
    row("outbound freight's share of the goods' price (A9.01), $", [
        a * b for a, b in zip(total(lambda x: x["price"] * there(x)), whole)], ",.0f")
    print(f"  the first supplier hold with 2023's and 2024's paid on 2 January 2023: {hold(sum(mixed[:2]) / MILLION)}")
    year = {y: t for t, y in enumerate(YEARS)}
    size_weeks = [sum(w.year == y for s in shelf.values() for w in s) for y in YEARS]
    for what, more in (("as above", 0), ("two weeks longer", 14)):
        print(f"  back in the days {what}")
        dollars = total(lambda x, m=more: short(x, shelf[x["sku"]], out(x["account"]) + m)[1] * x["price"] / x["extra"])
        row("    others' orders short, at invoice price, $", dollars, ",.0f")
        empty = [0.0] * N
        for x in lines:
            for w in emptied(x, shelf[x["sku"]], out(x["account"]) + more):
                if w.year in year:
                    empty[year[w.year]] += x["p"]
        row("    size-weeks a slip leaves empty, points of A5.21's share", [100 * a / b for a, b in zip(empty, size_weeks)], ",.3f")

    print("\n   CASH AND THE FIRST SUPPLIER HOLD (group 9's daily ledger, run in memory)")
    print(f"  as signed: {hold()}")
    for what, v in priced.items():
        print(f"  {what}: 2023's and 2024's, ${sum(v[:2]):,.0f}, all paid on 2 January 2023: {hold(sum(v[:2]) / MILLION)}")
    low, high = 0.0, 1.0
    if hold(high) == hold():
        print("  $1M paid that day does not move it")
    else:
        for _ in range(9):
            mid = (low + high) / 2
            low, high = (mid, high) if hold(mid) == hold() else (low, mid)
        print(f"  the least paid that day that moves it: ${high * MILLION:,.0f}, to {hold(high)}")
    ranked = sorted(x["cost"] for x in lines if x["t"] == 1 and not x["edi"])
    for what, v in (("mean", cost[1] / n[1]), ("one in a hundred", ranked[len(ranked) * 99 // 100]), ("largest", ranked[-1])):
        days = [hold(v / MILLION, date(2024, m, 2)) for m in (10, 12)]
        print(f"  the plant remakes a slip's goods, never recovered; {what} hand-keyed 2024 slip at cost ${v:,.0f}, paid 2 Oct / 2 Dec: "
              + " / ".join(map(str, days)))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
