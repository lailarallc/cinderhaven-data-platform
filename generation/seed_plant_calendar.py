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
import seed_plant_stockouts as plant
import seed_retailer
import seed_small_accounts
from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS, DATABASE_URL, DISCONTINUED

WEEK = timedelta(days=plant.WEEK_DAYS)
#: why a drawn week is refused
STOCK, LOOSE, NO_RUN = REFUSALS = ("stock left at its end", "another week ends empty with it that is no part of its outage",
                                   "no run completes in it: the size is leaving the catalogue, or sells nothing later that needs one")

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


def shelf(sku: str, line: str, rows: dict, dark: set, weeks: list, slug: list, least: int) -> tuple[list, dict]:
    """(costing's runs, {week the size is made in: units on hand at its end}) with the size out in `dark`. `rows` is
    weekly()'s."""
    sales = [dict(sold_on=day, channel="", order_id="", units=n) for (w, wholesale), (day, n) in sorted(rows.items())
             if not (wholesale and w in dark)]
    if not sales:
        return [], {}
    runs, _lots, _balances, snaps, _issues = seed_costing.simulate({sku: {"product_line": line}}, {}, {sku: sales}, {sku: dark},
                                                                   slug, {sku: least}, weeks=weeks)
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


def resolve(sales: dict, weeks: list, slug: list, line: dict, least: dict, drawn=plant.drawn) -> dict[str, dict]:
    """{size: {drawn week: None when it is honoured, else why it is refused}}: the module's rule."""
    out = {}
    for sku in sorted(sales):
        rows = weekly(sales[sku])
        asked = [w for w in weeks if drawn(sku, w)]
        if not asked:
            continue
        walk = lambda dark: _walk(sku, line[sku], rows, dark, weeks, slug, least[sku])  # noqa: E731
        kept, verdict = set(), {}
        stray = walk(kept)[0]                      # weeks that end empty and are accounted for: undrawn ones, outages' starts
        for w in asked:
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
            f"{by_year[y, None]} honoured; refused: " + ", ".join(f"{by_year[y, why]} ({why})" for why in REFUSALS)
            for y in sorted({y for y, _ in by_year})]


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    print("\n".join(report(settle(*read(conn)))))
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
