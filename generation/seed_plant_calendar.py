"""Which of the plant's drawn stockout weeks happen (A5.21, U10; owner, 2026-12-21, for owner review).

A short needs a cause, and a short with stock on the shelf has none: no short unless the shelf is empty, so a size that
cannot empty does not short. This step runs after the scans and the online orders and before any wholesale shipment. It
places every channel's orders as they stand after their revisions, in memory (seed_retailer.standing_pos, seed_distributor.standing_pos,
seed_small_accounts.standing_pos: the same functions on the same streams the writers then call, so the same orders), reads the
online ones, and settles one calendar in seed_plant_stockouts, which the writers and costing both read.

The rule, size by size, in week order. A drawn week is tried with the weeks already honoured: the wholesale lines in those
weeks ship none, and costing's own production walk (seed_costing.simulate) runs on what is left, with A5.29's minimum run,
the launch build, the lead time, the pipeline and the stock carried in. The week is honoured only when
- its shelf, and every honoured week's before it, ends empty;
- a run of the size completes in it, for the week after (none does in the last week before a size leaves the catalogue); and
- no other week ends empty because of it, but the weeks its own outage starts in. A size whose every sale of the week is
  shorted sold out at its last sale before it, so the shelf ends that week and any quiet week after it empty too, and the
  refill is late by the whole outage. Those weeks are the outage's only when they run up to the week with nothing sold
  between and a line is shorted in the week (`_outage_start`). Nothing is shorted in them: nobody ordered.

The rule holds at week ends, which is what costing's snapshots show. Inside a stockout week the shelf still holds what the
online orders of that week take: they ship, and only wholesale lines are shorted.

Else it is refused: the size is not out, nothing is shorted, and the stock carries on into the next stretch. Refused weeks
are never made up for: no redraw, no moved week, no length, no depth. So the built share is at or under the drawn one.

While loads ship over (U11, seed_over_ship; off today) every walk carries them, on the orders themselves. A week a load
empties is no other week's fault, so it refuses no drawn week; the orders the shelf then cannot fill go short.

Amazon's orders of a week its Buy Box is lost whole are placed on other days of their month (seed_marketplace). The calendar is always the one of the
orders as placed. It is worked out again for those sizes with the orders on the days drawn. Run seed 0 stops if one week is decided differently: it is
the recorded world, and the move may not deal it again. Any other world is built and says so. Disaster 1's own moves are judged apart: where they change
a week, the disaster comes back (slice 11a, build c; ruling 20261225-1400).

Nothing is circular: the orders do not read the calendar, and an order's plan never reads what an earlier one shipped.
"""
from __future__ import annotations

import contextlib
import io
import os
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import psycopg2
import psycopg2.extras

import realism_bundle
import seed_case_pack
import seed_config
import seed_costing
import seed_distributor
import seed_dtc
import seed_lot_errors
import seed_marketplace
import seed_over_ship
import seed_plant_hold
import seed_plant_stockouts as plant
import seed_retailer
import seed_price_inversion
import seed_small_accounts
import truth_writer
from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS, DATABASE_URL, DISCONTINUED
from seed_ladder import SHARE_ACCOUNT

WEEK = timedelta(days=plant.WEEK_DAYS)
AMAZON, SITE = "amazon", "dtc"   # the channels ONLINE gives its orders
ACCOUNT = {name: account for account, name in SHARE_ACCOUNT.items()}
#: why a drawn week is refused
STOCK, LOOSE, NO_RUN = REFUSALS = ("stock left at its end", "another week ends empty with it that is no part of its outage",
                                   "no run completes in it: the size is leaving the catalogue, or sells nothing later that needs one")
HELD = "the size's co-packer holds its runs: what it can ship is allocated, not shorted"

ONLINE_LINES = """
    SELECT o.created_at::date, 'dtc', o.order_id, l.sku, l.quantity FROM raw.shopify_order_lines l JOIN raw.shopify_orders o USING (order_id)
    WHERE o.created_at::date BETWEEN %(a)s AND %(b)s
    UNION ALL SELECT o.order_date, 'amazon', o.order_id, l.sku, l.quantity FROM raw.amazon_order_lines l JOIN raw.amazon_orders o USING (order_id)
    WHERE o.order_date BETWEEN %(a)s AND %(b)s"""

ONLINE = """
    SELECT ol.sku, o.created_at::date AS sold_on, 'dtc' AS channel, sum(ol.quantity) AS units
    FROM raw.shopify_order_lines ol JOIN raw.shopify_orders o USING (order_id) GROUP BY 1, 2
    UNION ALL
    SELECT l.sku, o.order_date, 'amazon', sum(l.quantity)
    FROM raw.amazon_order_lines l JOIN raw.amazon_orders o USING (order_id) GROUP BY 1, 2"""


def standing(retailers: list, distributors: list, small: list, online: list[dict]) -> dict[str, list[dict]]:
    """{size: [sale]}: each line's units after every revision, on its PO date, with the online orders as they were placed."""
    sales = defaultdict(list)
    for channel, orders in (("retailer", retailers), ("distributor", distributors), ("small_account", small)):
        for i, o in enumerate(orders, 1):
            for ln in o.lines:
                if ln.current > 0:
                    sales[ln.sku].append(dict(sold_on=o.day, channel=channel, units=ln.current,
                                              order_id=seed_over_ship.order_id(channel, i)))
    for x in online:
        sales[x["sku"]].append(dict(sold_on=x["sold_on"], channel=x["channel"], units=int(x["units"]), order_id=""))
    return dict(sales)


def weekly(sales: list[dict]) -> dict:
    """{(week, wholesale?): (first day, units)} of one size's sales: all the walk reads of them."""
    rows: dict = {}
    for x in sales:
        k = plant.week_ending(x["sold_on"]), x["channel"] in plant.WHOLESALE
        day, n = rows.get(k, (x["sold_on"], 0))
        rows[k] = min(day, x["sold_on"]), n + x["units"]
    return rows


def shelf(sku: str, line: str, rows: dict, dark: set, weeks: list, slug: list, least: int, slip=None, replay=None,
          over=None, orders=()) -> tuple[list, dict]:
    """(costing's runs, {week the size is made in: units on hand at its end}) with the size out in `dark`. `rows` is
    weekly()'s, `slip` and `replay` seed_plant_hold's; with loads shipping over, `over` is their seed_over_ship.Walk and the size's
    `orders` are walked instead."""
    sales = [dict(sold_on=day, channel="", order_id="", units=n) for (w, wholesale), (day, n) in sorted(rows.items())
             if not (wholesale and w in dark)]
    if over is not None:
        sales = [x for x in orders if x["channel"] not in plant.WHOLESALE or plant.week_ending(x["sold_on"]) not in dark]
    if not sales:
        return [], {}
    runs, _lots, _balances, snaps, _issues = seed_costing.simulate({sku: {"product_line": line}}, {}, {sku: sales}, {sku: dark},
                                                                   slug, {sku: least}, slip, weeks, over=over, replay=replay)
    gone = DISCONTINUED.get(sku, date.max)
    return runs, {w: on_hand for w, _s, on_hand, *_ in snaps if w < gone}


def _walk(*world, **loads) -> tuple[set, set]:
    """({weeks the shelf ends empty while the size is made}, {weeks a run completes in}): shelf()'s, on its arguments."""
    runs, on_hand = shelf(*world, **loads)
    return {w for w, n in on_hand.items() if not n}, {r[4] for r in runs}


def _outage_start(w: date, dark: set, rows: dict, empty: set) -> set:
    """The empty weeks before `w` that are its outage's: back from it with nothing sold or shorted in between, to the week
    the size sold out in. None when no line is shorted in `w`: an empty shelf nobody met is no outage's."""
    out: set = set()
    if (w, True) not in rows:
        return out
    at = w - WEEK
    while at in empty and at not in dark:
        out.add(at)
        if (at, True) in rows or (at, False) in rows:     # the size sold out in this week
            break
        at -= WEEK
    return out


def resolve(sales: dict, weeks: list, slug: list, line: dict, least: dict, drawn=plant.drawn, loads=(), hold=None, settled=None) -> dict[str, dict]:
    """{size: {drawn week: None when it is honoured, else why it is refused}}: the module's rule, with `loads` shipping over. With
    seed_plant_hold's `hold`, a week before it keeps `settled`'s verdict (the plant had no hold in sight), and none inside it is honoured."""
    out, over = {}, defaultdict(list)
    for x in loads:
        over[x.sku].append(x)
    for sku in sorted(sales):
        rows = weekly(sales[sku])
        asked = [w for w in weeks if drawn(sku, w)]
        if not asked:
            continue

        def walk(dark):
            """_walk's, and the weeks a load ended empty."""
            gone = seed_over_ship.Walk(over[sku]) if over[sku] else None
            empty, done = _walk(sku, line[sku], rows, dark, weeks, slug, least[sku], hold and hold.slip,
                                hold and hold.replay, over=gone, orders=sales[sku])
            return empty, done, {w for _, w in gone.emptied} if gone else set()
        verdict = {w: settled[sku][w] if w < hold.first else HELD for w in asked if w <= hold.last} if hold else {}
        kept = {w for w, why in verdict.items() if why is None}
        stray = walk(kept)[0]                      # weeks that end empty and are accounted for: undrawn ones, outages' starts
        for w in asked:
            if w in verdict:
                continue
            if w + WEEK >= DISCONTINUED.get(sku, date.max):   # the last week it is made: what still sells is on the shelf
                verdict[w] = NO_RUN
                continue
            tried = kept | {w}
            empty, done, loaded = walk(tried)
            if tried - empty:
                verdict[w] = STOCK
            elif empty - tried - stray - loaded - _outage_start(w, tried, rows, empty):
                verdict[w] = LOOSE
            elif w not in done and w < weeks[-1]:
                verdict[w] = NO_RUN
            else:
                kept, stray, verdict[w] = tried, empty - tried, None
        out[sku] = verdict
    return out


def honoured(verdicts: dict) -> dict[str, set]:
    return {sku: {w for w, why in v.items() if why is None} for sku, v in verdicts.items()}


def as_drawn(sales: dict, moved: list, channel: str = AMAZON) -> dict[str, list[dict]]:
    """{size: its sales with the channel's orders on the days they were drawn on}, for each size of `moved`: (size, the day drawn, the day placed on, jars),
    seed_marketplace.days_moved's or seed_case_pack.site_moved's. Either day may be None."""
    units = defaultdict(Counter)
    for sku, was, day, jars in moved:
        for on, n in ((was, jars), (day, -jars)):
            if on:
                units[sku][on] += n
    out = {}
    for sku, change in units.items():
        for x in sales.get(sku, []):
            if x["channel"] == channel:
                change[x["sold_on"]] += x["units"]
        if min(change.values()) < 0:
            raise RuntimeError(f"the {channel} orders of {sku} are not the ones that moved")
        out[sku] = [x for x in sales.get(sku, []) if x["channel"] != channel] + [dict(sold_on=day, channel=channel, units=n, order_id="")
                                                                        for day, n in sorted(change.items()) if n]
    return out


#: The environment variable with the file that tells tests/harness.py how many weeks the ordinary moves changed. No file, none did.
REPORT = "CINDERHAVEN_CALENDAR_REPORT"


def _decided_otherwise(one: dict, other: dict) -> int:
    """How many stockout weeks two calendars, honoured()'s, do not share."""
    return sum(len(one.get(sku, set()) ^ other.get(sku, set())) for sku in one.keys() | other.keys())


def judge_moves(verdicts: dict, work, drawn: dict | None = None, ordinary: dict | None = None) -> None:
    """Hold the calendar `verdicts` to the one of the orders on the days they were drawn (the module's rule). `work(sales)`: resolve()'s verdicts."""
    placed_ = honoured(verdicts)
    without = placed_ | (honoured(work(ordinary)) if ordinary else {})
    before = without | (honoured(work(drawn)) if drawn else {})
    if _decided_otherwise(placed_, without):
        raise seed_case_pack.ComesBack("calendar")
    if off := _decided_otherwise(without, before):
        if seed_config.RUN_SEED == 0:
            raise RuntimeError(f"moving online orders out of the weeks they were lost in changes {off} of the plant's stockout weeks: it may change none")
        print(f"  the lost weeks changed the plant's calendar: {off} of its stockout weeks")
        if at := os.environ.get(REPORT):
            Path(at).write_text(str(off))


def settle(sales: dict, scan_weeks, slug: list, loads: list | None = None, who: dict | None = None, drawn: dict | None = None,
           ordinary: dict | None = None, hold=None, before: dict | None = None) -> dict[str, dict]:
    """Work the calendar out on `sales` and fix it for the run (seed_plant_stockouts.settle); returns resolve()'s verdicts.
    `loads`: what ships over (over_shipped()), needed while seed_over_ship is on. `who`: {a retailer order's id: its account}, needed while disaster 1 is
    (seed_case_pack.move_the_week). `drawn`: as_drawn()'s sales, every online order back on its day drawn; `ordinary`: with only disaster 1's own moves
    undone. Each holds the sizes it changes. `hold`: seed_plant_hold's, its cuts already on `sales`; `before`: its sizes' verdicts with no hold."""
    if seed_over_ship.active() and loads is None:
        raise RuntimeError("loads ship over in this run, and the calendar was given none: settle it through settled()")
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    line = {p["sku"]: p["product_line"] for p in ALL_PRODUCTS}
    least = {p["sku"]: A529_MIN_RUN_UNITS[p["mode"]] for p in ALL_PRODUCTS}
    held = {s: v for s, v in sales.items() if s in hold.slip} if hold else {}
    work = lambda those: resolve(those, weeks, slug, line, least, loads=loads or ())  # noqa: E731
    verdicts = work({s: v for s, v in sales.items() if s not in held}) | (
        resolve(held, weeks, slug, line, least, loads=loads or (), hold=hold, settled=before) if held else {})
    judge_moves(verdicts, work, drawn, ordinary)
    verdicts, standing_, sales, served = seed_case_pack.move_the_week(
        verdicts, sales, who or {}, lambda sku, mine, out: resolve({sku: mine}, weeks, slug, line, least, out, loads or ())[sku])
    dark = honoured(verdicts)
    plant.settle(dark, standing_, served)
    if loads is not None:
        over = seed_over_ship.Walk(loads)
        for sku in sorted({x.sku for x in loads}):
            _walk(sku, line[sku], {}, dark.get(sku, set()), weeks, slug, least[sku], hold and hold.slip, hold and hold.replay, over=over, orders=sales[sku])
        if over.unserved:        # a line served first would wait, and its shipment says it left on its day (ruling 20261227-0010)
            raise seed_case_pack.ComesBack("short")
        seed_over_ship.settle(loads, over)
    seed_lot_errors.settle(standing_, scan_weeks, slug, hold)       # which co-packed lots are mislabelled, off (slice 13)
    return verdicts


def over_shipped(orders: tuple) -> list:
    """placed()'s lines, each with its chance of shipping over."""
    return seed_over_ship.candidates([(account, seed_over_ship.order_id(channel, i), o) for channel, some in zip(plant.WHOLESALE, orders)
                                      for i, (account, o) in enumerate(some, 1)], realism_bundle.load())


def settle_hold(orders: dict, web: list, sales: dict, weeks: list, slug: list, line: dict, least: dict, hold, rank: dict, fits, loads=()) -> tuple:
    """Work out what the co-packers' hold does to the sizes it holds, and note it in `hold`. Returns (no-hold verdicts of those sizes,
    the lines of the online orders not placed). `orders` {channel: [(account, Order)]}, `web` the window's online lines,
    `loads` what ships over on these orders: the shelf the hold finds is the one they left."""
    mine = {s: sales[s] for s in hold.slip if s in sales}
    before, stock = resolve(mine, weeks, slug, line, least, loads=loads), {}
    for sku in mine:
        dark = honoured(before).get(sku, set())
        over = [x for x in loads if x.sku == sku]
        gone = seed_over_ship.Walk(over) if over else None
        runs, on_hand = shelf(sku, line[sku], weekly(mine[sku]), dark, weeks, slug, least[sku], over=gone, orders=mine[sku])
        hold.replay[sku] = seed_plant_hold.replayed(runs, sku, hold.slip[sku][0])
        stock[sku] = seed_plant_hold.stock_at(runs, on_hand, hold.first)
        if gone:        # and goods back that week end, as a run that completed there, less what online orders a load left short still wait for
            opens = hold.first - WEEK
            back = sum(gone.sent.get((x.order, sku), 0) for x in over if x.back and plant.week_ending(x.back) == opens)
            stock[sku] = max(0, stock[sku] + back - gone.owing.get((sku, opens), 0))
    sent, hold.swaps, unplaced = seed_plant_hold.swap(web, stock, seed_plant_hold.families(set(stock)))
    hold.cuts = seed_plant_hold.allocate(orders, {s: n - sent.get(s, 0) for s, n in stock.items()}, hold, rank)
    seed_plant_hold.note_moves(hold, seed_plant_hold.order_again(orders, hold.cuts, hold, fits))
    return before, unplaced


def placed(conn) -> tuple[list, list, list]:
    """[(account, PO)] of the retailers, the distributors and the small accounts, after every revision."""
    cur = conn.cursor()
    with contextlib.redirect_stdout(io.StringIO()):     # the writers print the same plans when they place them
        return ([(SHARE_ACCOUNT[a], o) for a, o in seed_retailer.standing_pos(cur, seed_retailer.stale_cells())],
                [(SHARE_ACCOUNT[a], o) for a, o in seed_distributor.standing_pos(cur)],
                [("small", o) for _, _, o in seed_small_accounts.standing_pos(realism_bundle.load(), seed_price_inversion.converted(cur))[2]])


def wholesale(conn) -> tuple[list, list, list]:
    """placed()'s POs alone."""
    return tuple([o for _, o in some] for some in placed(conn))


def read(conn, orders=None) -> tuple[dict, set, list]:
    """(sales, scan weeks, slug sizes) from the scans, the shelf log and the online orders. `orders`: wholesale()'s."""
    orders = orders or wholesale(conn)
    rows = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    rows.execute(ONLINE)
    sales = standing(*orders, rows.fetchall())
    rows.execute("SELECT DISTINCT week_ending FROM raw.scan_data")
    return sales, {r["week_ending"] for r in rows.fetchall()}, seed_costing.slug_sizes(rows)


def undone(sales: dict, conn) -> dict[str, dict[str, list[dict]]]:
    """settle()'s `drawn` and `ordinary` on this run's own moved orders: Amazon's, and with disaster 1 on the own site's too, which are all the
    disaster's. A world with no such order has none."""
    b, on, sold = realism_bundle.load(), seed_case_pack.active(), {x["channel"] for v in sales.values() for x in v}
    site = seed_case_pack.site_moved(b, conn.cursor()) if on and SITE in sold else []

    def back(moved: list) -> dict:
        out = as_drawn(sales, moved)
        return out | as_drawn({**sales, **out}, site, SITE)
    amazon = lambda *mine: seed_marketplace.days_moved(b, *mine) if AMAZON in sold else []  # noqa: E731
    return {"drawn": back(amazon()), "ordinary": back(amazon(True)) if on else {}}


def settled(conn, say=lambda _line: None) -> dict[str, dict]:
    """Settle the run's calendar, and with seed_over_ship on the loads that ship over; returns resolve()'s verdicts."""
    if not seed_over_ship.active() and not seed_case_pack.active():
        world = read(conn)
        return settle(*world, **undone(world[0], conn))
    orders, b = placed(conn), realism_bundle.load()
    world = read(conn, tuple([o for _, o in some] for some in orders))
    who = {seed_over_ship.order_id("retailer", i): ACCOUNT[name] for i, (name, _) in enumerate(orders[0], 1)}
    if not seed_over_ship.active():
        return settle(*world, who=who, **undone(world[0], conn))
    lines = over_shipped(orders)
    seed_over_ship.return_rate(b)       # refused here, before any order is written, while no row gives it
    loads = seed_over_ship.draw(lines, b)
    for line in expected(lines, *world):
        say(line)
    return settle(*world, loads, who, **undone(world[0], conn))


def expected(lines: list, sales: dict, scan_weeks, slug: list) -> list[str]:
    """seed_over_ship.expected's print for these orders. It works a calendar and a shelf of its own with no load in either, so it
    reads nothing drawn of the slips, and settles nothing."""
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    line = {p["sku"]: p["product_line"] for p in ALL_PRODUCTS}
    least = {p["sku"]: A529_MIN_RUN_UNITS[p["mode"]] for p in ALL_PRODUCTS}
    dark = honoured(resolve(sales, weeks, slug, line, least))
    on_hand = {s: shelf(s, line[s], weekly(v), dark.get(s, set()), weeks, slug, least[s])[1] for s, v in sales.items()}
    return seed_over_ship.expected(lines, on_hand, lambda sku, day: plant.week_ending(day) in dark.get(sku, ()))


def report(verdicts: dict) -> list[str]:
    by_year = Counter((w.year, why) for v in verdicts.values() for w, why in v.items())
    return [f"  {y}: {sum(n for (at, _), n in by_year.items() if at == y)} size-weeks drawn out at the plant, "
            f"{by_year[y, None]} honoured; refused: " + ", ".join(f"{by_year[y, why]} ({why})" for why in (*REFUSALS, HELD))
            for y in sorted({y for y, _ in by_year})]


def accounts_of(conn) -> dict[str, list]:
    """{channel: [(account, Order)]}, each channel's in standing_pos()'s own order."""
    cur = conn.cursor()
    with contextlib.redirect_stdout(io.StringIO()):
        _shops, drafts, lives = seed_small_accounts.standing_pos(realism_bundle.load(), seed_price_inversion.converted(cur))
        return {seed_plant_hold.RETAILER: seed_retailer.standing_pos(cur, seed_retailer.stale_cells()),
                seed_plant_hold.DISTRIBUTOR: seed_distributor.standing_pos(cur),
                seed_plant_hold.SMALL: [(d[2], o) for d, (_, _, o) in zip(drafts, lives)]}


def named(orders: dict) -> tuple:
    """accounts_of()'s orders as over_shipped() takes them: each channel's, by the registry's name for the account."""
    return tuple([("small" if channel == seed_plant_hold.SMALL else SHARE_ACCOUNT[a], o) for a, o in orders[channel]] for channel in plant.WHOLESALE)


def write_swaps(conn, swaps: list, unplaced: list) -> None:
    """Each swapped online line's size and name, nothing else of it; the size asked for is kept in truth only, and there alone is an order
    that was not placed, with nothing sent."""
    name = {p["sku"]: p["product_name"] for p in ALL_PRODUCTS}
    cur = conn.cursor()
    for channel, order, asked, sent, _units in swaps:
        if channel == "dtc":
            cur.execute("UPDATE raw.shopify_order_lines SET sku = %s, product_name = %s WHERE order_id = %s AND sku = %s",
                        (sent, name[sent], order, asked))
        else:
            cur.execute("UPDATE raw.amazon_order_lines SET sku = %s WHERE order_id = %s AND sku = %s", (sent, order, asked))
        if cur.rowcount != 1:
            raise RuntimeError("a swapped online line is not one line")
    truth_writer.populate_truth(conn, "online_swaps", ("channel", "order_id", "sku_asked", "sku_sent", "units"),
                                swaps + [(channel, order, sku, None, units) for _day, channel, order, sku, units in unplaced])


#: how each channel's writer numbers its orders, from 1 in standing_pos()'s order
ORDER_ID = {seed_plant_hold.RETAILER: "RO-", seed_plant_hold.DISTRIBUTOR: "DO-", seed_plant_hold.SMALL: "SAO-"}


def write_moves(conn, moves: list, orders: dict) -> None:
    """Each wholesale cut and the order its units went on to, None when no later one could take them. Raw shows the cut as any other of
    Cinderhaven's, and the later order as asked for whole; only truth ties the two (ruling 20261225-1700)."""
    name = lambda channel, place: None if place is None else f"{ORDER_ID[channel]}{place + 1:06d}"  # noqa: E731
    price = lambda channel, place, sku: next(x.price for x in orders[channel][place][1].lines if x.sku == sku)  # noqa: E731
    truth_writer.populate_truth(conn, "hold_moves", ("channel", "order_id", "sku", "units", "again_order_id", "price_cents"),
                                [(channel, name(channel, place), sku, units, name(channel, at), price(channel, place, sku))
                                 for channel, place, sku, units, at in moves])


def leave_out(conn, unplaced: list) -> None:
    """Take the online orders that were not placed out of every table, with what followed them: fees, card payment, refund, dispute,
    price policy flag and their share of a payout. A subscription whose first box is one of them starts with its next box, or not at all, and then it is not
    cancelled either. The numbers
    of the orders left out are not used again."""
    cur, gone = conn.cursor(), {ch: sorted({x[2] for x in unplaced if x[1] == ch}) for ch in ("dtc", "amazon")}
    for table in ("amazon_fees", "amazon_order_lines", "amazon_orders"):
        cur.execute(f"DELETE FROM raw.{table} WHERE order_id = ANY(%s)", (gone["amazon"],))
    if not gone["dtc"]:
        return
    cur.execute("SELECT s.subscription_id FROM raw.shopify_subscriptions s JOIN raw.shopify_orders o USING (subscription_id) "
                "WHERE o.order_id = ANY(%s) AND o.created_at::date = s.started_date", (gone["dtc"],))
    begun = [s for s, in cur.fetchall()]
    for table in ("map_violations", "shopify_transactions", "shopify_refunds", "shopify_chargebacks", "shopify_order_lines", "shopify_orders"):
        cur.execute(f"DELETE FROM raw.{table} WHERE order_id = ANY(%s)", (gone["dtc"],))
    cur.execute("UPDATE raw.shopify_subscriptions s SET started_date = o.first FROM (SELECT subscription_id, min(created_at)::date AS first "
                "FROM raw.shopify_orders GROUP BY 1) o WHERE o.subscription_id = s.subscription_id AND s.subscription_id = ANY(%s)", (begun,))
    for table in ("shopify_subscription_cancellations", "shopify_subscriptions"):
        cur.execute(f"DELETE FROM raw.{table} s WHERE subscription_id = ANY(%s) AND NOT EXISTS "
                    "(SELECT 1 FROM raw.shopify_orders o WHERE o.subscription_id = s.subscription_id)", (begun,))
    cur.execute("SELECT transaction_id, order_id, transaction_date::text, order_amount, processing_fee FROM raw.shopify_transactions ORDER BY 1")
    for row in seed_dtc.generate_payouts(cur.fetchall()):
        cur.execute("UPDATE raw.shopify_payouts SET gross_amount = %s, fees_amount = %s, net_amount = %s WHERE payout_id = %s AND payout_date = %s",
                    (*row[2:5], *row[:2]))
        if cur.rowcount != 1:
            raise RuntimeError("a payout moved when an order was left out")


def settled_with_hold(conn) -> dict[str, dict]:
    """Settle the run's calendar with the co-packers' hold in it (A10.07), and write what the hold does online and to truth.

    The orders moved out of lost weeks, and disaster 1's, are judged on the orders before the hold: the plant had no hold in sight. The hold then cuts, and
    the calendar is settled once, on what is left. Disaster 1's size is made in-house, so it is never a held one. Loads that ship over are drawn on the
    orders before the hold too, which finds the shelf they left (seed_over_ship.after_the_hold)."""
    bundle, products = realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
    line = {s: p["product_line"] for s, p in products.items()}
    least = {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
    orders = accounts_of(conn)
    plain = lambda: tuple([o for _, o in orders[c]] for c in plant.WHOLESALE)  # noqa: E731
    sales, scan_weeks, slug = read(conn, plain())
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    loads = None
    if seed_over_ship.active():
        lines = over_shipped(named(orders))
        seed_over_ship.return_rate(bundle)      # refused here, before any order is written, while no row gives it
        loads = seed_over_ship.draw(lines, bundle)
        for said in expected(lines, sales, scan_weeks, slug):
            print(said)
    work = lambda those: resolve(those, weeks, slug, line, least, loads=loads or ())  # noqa: E731
    if any(moves := undone(sales, conn).values()):
        judge_moves(work(sales), work, *moves)
    hold = seed_plant_hold.window(seed_costing.slip_windows(bundle, products))
    seed_case_pack.check_not_held(hold.slip)
    cur = conn.cursor()
    cur.execute(ONLINE_LINES, dict(a=hold.first - WEEK + timedelta(days=1), b=hold.last))
    before, unplaced = settle_hold(orders, cur.fetchall(), sales, weeks, slug, line, least, hold, seed_plant_hold.ranks(bundle),
                                   seed_small_accounts._fits, loads or ())
    write_swaps(conn, hold.swaps, unplaced)
    write_moves(conn, hold.moves, orders)
    leave_out(conn, unplaced)                      # owner, 2026-12-25
    for channel in plant.WHOLESALE:
        seed_plant_hold.apply(channel, [o for _, o in orders[channel]], hold)
    who = {seed_over_ship.order_id(seed_plant_hold.RETAILER, i): a for i, (a, _) in enumerate(orders[seed_plant_hold.RETAILER], 1)}
    if loads is not None:
        loads = seed_over_ship.after_the_hold(loads, over_shipped(named(orders)))
    verdicts = settle(*read(conn, plain()), loads, who, hold=hold, before=before)
    seed_plant_hold.settle(hold)
    return verdicts


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    seed_plant_hold.settle(None)
    verdicts = settled_with_hold(conn) if seed_costing.SLIP_HELD_RUNS else settled(conn, print)
    conn.commit()
    print("\n".join(report(verdicts)))
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
