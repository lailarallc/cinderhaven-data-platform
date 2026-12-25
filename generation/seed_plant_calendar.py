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

Nothing is circular: the orders do not read the calendar, and an order's plan never reads what an earlier one shipped.
"""
from __future__ import annotations

import contextlib
import io
from collections import Counter, defaultdict
from datetime import date, timedelta

import psycopg2
import psycopg2.extras

import realism_bundle
import seed_costing
import seed_distributor
import seed_dtc
import seed_plant_hold
import seed_plant_stockouts as plant
import seed_retailer
import seed_small_accounts
import truth_writer
from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS, DATABASE_URL, DISCONTINUED

WEEK = timedelta(days=plant.WEEK_DAYS)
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
        for o in orders:
            for ln in o.lines:
                if ln.current > 0:
                    sales[ln.sku].append(dict(sold_on=o.day, channel=channel, units=ln.current))
    for x in online:
        sales[x["sku"]].append(dict(sold_on=x["sold_on"], channel=x["channel"], units=int(x["units"])))
    return dict(sales)


def weekly(sales: list[dict]) -> dict:
    """{(week, wholesale?): (first day, units)} of one size's sales: all the walk reads of them."""
    rows: dict = {}
    for x in sales:
        k = plant.week_ending(x["sold_on"]), x["channel"] in plant.WHOLESALE
        day, n = rows.get(k, (x["sold_on"], 0))
        rows[k] = min(day, x["sold_on"]), n + x["units"]
    return rows


def shelf(sku: str, line: str, rows: dict, dark: set, weeks: list, slug: list, least: int, slip=None, replay=None) -> tuple[list, dict]:
    """(costing's runs, {week the size is made in: units on hand at its end}) with the size out in `dark`. `rows` is
    weekly()'s, `slip` and `replay` seed_plant_hold's."""
    sales = [dict(sold_on=day, channel="", order_id="", units=n) for (w, wholesale), (day, n) in sorted(rows.items())
             if not (wholesale and w in dark)]
    if not sales:
        return [], {}
    runs, _lots, _balances, snaps, _issues = seed_costing.simulate({sku: {"product_line": line}}, {}, {sku: sales}, {sku: dark},
                                                                   slug, {sku: least}, slip, weeks, replay)
    gone = DISCONTINUED.get(sku, date.max)
    return runs, {w: on_hand for w, _s, on_hand, *_ in snaps if w < gone}


def _walk(*world) -> tuple[set, set]:
    """({weeks the shelf ends empty while the size is made}, {weeks a run completes in}): shelf()'s, on its arguments."""
    runs, on_hand = shelf(*world)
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


def resolve(sales: dict, weeks: list, slug: list, line: dict, least: dict, drawn=plant.drawn, hold=None, settled=None) -> dict[str, dict]:
    """{size: {drawn week: None when it is honoured, else why it is refused}}: the module's rule. With seed_plant_hold's `hold`, a week
    before it keeps `settled`'s verdict (the plant had no hold in sight), and none inside it is honoured."""
    out = {}
    for sku in sorted(sales):
        rows = weekly(sales[sku])
        asked = [w for w in weeks if drawn(sku, w)]
        if not asked:
            continue
        walk = lambda dark: _walk(sku, line[sku], rows, dark, weeks, slug, least[sku],  # noqa: E731
                                  hold and hold.slip, hold and hold.replay)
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
            empty, done = walk(tried)
            if tried - empty:
                verdict[w] = STOCK
            elif empty - tried - stray - _outage_start(w, tried, rows, empty):
                verdict[w] = LOOSE
            elif w not in done and w < weeks[-1]:
                verdict[w] = NO_RUN
            else:
                kept, stray, verdict[w] = tried, empty - tried, None
        out[sku] = verdict
    return out


def honoured(verdicts: dict) -> dict[str, set]:
    return {sku: {w for w, why in v.items() if why is None} for sku, v in verdicts.items()}


def settle(sales: dict, scan_weeks, slug: list) -> dict[str, dict]:
    """Work the calendar out on `sales` and fix it for the run (seed_plant_stockouts.settle); returns resolve()'s verdicts."""
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    verdicts = resolve(sales, weeks, slug, {p["sku"]: p["product_line"] for p in ALL_PRODUCTS},
                       {p["sku"]: A529_MIN_RUN_UNITS[p["mode"]] for p in ALL_PRODUCTS})
    plant.settle(honoured(verdicts), sales)
    return verdicts


def settle_hold(orders: dict, web: list, sales: dict, weeks: list, slug: list, line: dict, least: dict, hold, rank: dict, fits) -> tuple:
    """Work out what the co-packers' hold does to the sizes it holds, and note it in `hold`. Returns (no-hold verdicts of those sizes,
    the lines of the online orders not placed). `orders` {channel: [(account, Order)]}, `web` the window's online lines."""
    mine = {s: sales[s] for s in hold.slip if s in sales}
    before, stock = resolve(mine, weeks, slug, line, least), {}
    for sku in mine:
        dark = honoured(before).get(sku, set())
        runs, on_hand = shelf(sku, line[sku], weekly(mine[sku]), dark, weeks, slug, least[sku])
        hold.replay[sku] = seed_plant_hold.replayed(runs, sku, hold.slip[sku][0])
        stock[sku] = seed_plant_hold.stock_at(runs, on_hand, hold.first)
    sent, hold.swaps, unplaced = seed_plant_hold.swap(web, stock, seed_plant_hold.families(set(stock)))
    hold.cuts = seed_plant_hold.allocate(orders, {s: n - sent.get(s, 0) for s, n in stock.items()}, hold, rank)
    seed_plant_hold.note_moves(hold, seed_plant_hold.order_again(orders, hold.cuts, hold, fits))
    return before, unplaced


def wholesale(conn) -> tuple[list, list, list]:
    """The retailers', the distributors' and the small accounts' POs, after every revision."""
    cur = conn.cursor()
    with contextlib.redirect_stdout(io.StringIO()):     # the writers print the same plans when they place them
        return ([o for _, o in seed_retailer.standing_pos(cur, seed_retailer.stale_cells())],
                [o for _, o in seed_distributor.standing_pos(cur)],
                [o for _, _, o in seed_small_accounts.standing_pos(realism_bundle.load())[2]])


def read(conn, orders=None) -> tuple[dict, set, list]:
    """(sales, scan weeks, slug sizes) from the scans, the shelf log and the online orders. `orders`: wholesale()'s."""
    orders = orders or wholesale(conn)
    rows = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    rows.execute(ONLINE)
    sales = standing(*orders, rows.fetchall())
    rows.execute("SELECT DISTINCT week_ending FROM raw.scan_data")
    return sales, {r["week_ending"] for r in rows.fetchall()}, seed_costing.slug_sizes(rows)


def report(verdicts: dict) -> list[str]:
    by_year = Counter((w.year, why) for v in verdicts.values() for w, why in v.items())
    return [f"  {y}: {sum(n for (at, _), n in by_year.items() if at == y)} size-weeks drawn out at the plant, "
            f"{by_year[y, None]} honoured; refused: " + ", ".join(f"{by_year[y, why]} ({why})" for why in (*REFUSALS, HELD))
            for y in sorted({y for y, _ in by_year})]


def accounts_of(conn) -> dict[str, list]:
    """{channel: [(account, Order)]}, each channel's in standing_pos()'s own order."""
    cur = conn.cursor()
    with contextlib.redirect_stdout(io.StringIO()):
        _shops, drafts, lives = seed_small_accounts.standing_pos(realism_bundle.load())
        return {seed_plant_hold.RETAILER: seed_retailer.standing_pos(cur, seed_retailer.stale_cells()),
                seed_plant_hold.DISTRIBUTOR: seed_distributor.standing_pos(cur),
                seed_plant_hold.SMALL: [(d[2], o) for d, (_, _, o) in zip(drafts, lives)]}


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
    """Take the online orders that were not placed out of every table, with what followed them: fees, card payment, refund, dispute and
    their share of a payout. A subscription whose first box is one of them starts with its next box, or not at all. The numbers
    of the orders left out are not used again."""
    cur, gone = conn.cursor(), {ch: sorted({x[2] for x in unplaced if x[1] == ch}) for ch in ("dtc", "amazon")}
    for table in ("amazon_fees", "amazon_order_lines", "amazon_orders"):
        cur.execute(f"DELETE FROM raw.{table} WHERE order_id = ANY(%s)", (gone["amazon"],))
    if not gone["dtc"]:
        return
    cur.execute("SELECT s.subscription_id FROM raw.shopify_subscriptions s JOIN raw.shopify_orders o USING (subscription_id) "
                "WHERE o.order_id = ANY(%s) AND o.created_at::date = s.started_date", (gone["dtc"],))
    begun = [s for s, in cur.fetchall()]
    for table in ("transactions", "refunds", "chargebacks", "order_lines", "orders"):
        cur.execute(f"DELETE FROM raw.shopify_{table} WHERE order_id = ANY(%s)", (gone["dtc"],))
    cur.execute("UPDATE raw.shopify_subscriptions s SET started_date = o.first FROM (SELECT subscription_id, min(created_at)::date AS first "
                "FROM raw.shopify_orders GROUP BY 1) o WHERE o.subscription_id = s.subscription_id AND s.subscription_id = ANY(%s)", (begun,))
    cur.execute("DELETE FROM raw.shopify_subscriptions s WHERE subscription_id = ANY(%s) AND NOT EXISTS "
                "(SELECT 1 FROM raw.shopify_orders o WHERE o.subscription_id = s.subscription_id)", (begun,))
    cur.execute("SELECT transaction_id, order_id, transaction_date::text, order_amount, processing_fee FROM raw.shopify_transactions ORDER BY 1")
    for row in seed_dtc.generate_payouts(cur.fetchall()):
        cur.execute("UPDATE raw.shopify_payouts SET gross_amount = %s, fees_amount = %s, net_amount = %s WHERE payout_id = %s AND payout_date = %s",
                    (*row[2:5], *row[:2]))
        if cur.rowcount != 1:
            raise RuntimeError("a payout moved when an order was left out")


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    seed_plant_hold.settle(None)
    if not seed_costing.SLIP_HELD_RUNS:
        print("\n".join(report(settle(*read(conn)))))
        conn.close()
        return
    bundle, products = realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
    line = {s: p["product_line"] for s, p in products.items()}
    least = {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
    orders = accounts_of(conn)
    plain = lambda: tuple([o for _, o in orders[c]] for c in plant.WHOLESALE)  # noqa: E731
    sales, scan_weeks, slug = read(conn, plain())
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    hold = seed_plant_hold.window(seed_costing.slip_windows(bundle, products))
    cur = conn.cursor()
    cur.execute(ONLINE_LINES, dict(a=hold.first - WEEK + timedelta(days=1), b=hold.last))
    before, unplaced = settle_hold(orders, cur.fetchall(), sales, weeks, slug, line, least, hold, seed_plant_hold.ranks(bundle),
                               seed_small_accounts._fits)
    write_swaps(conn, hold.swaps, unplaced)
    write_moves(conn, hold.moves, orders)
    leave_out(conn, unplaced)                      # owner, 2026-12-25
    for channel in plant.WHOLESALE:
        seed_plant_hold.apply(channel, [o for _, o in orders[channel]], hold)
    sales, scan_weeks, slug = read(conn, plain())
    held = {s: v for s, v in sales.items() if s in hold.slip}
    verdicts = (resolve({s: v for s, v in sales.items() if s not in held}, weeks, slug, line, least)
                | resolve(held, weeks, slug, line, least, hold=hold, settled=before))
    plant.settle(honoured(verdicts), sales)
    seed_plant_hold.settle(hold)
    conn.commit()
    print("\n".join(report(verdicts)))
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
