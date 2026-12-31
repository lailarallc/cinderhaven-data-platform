"""A Costco club sells no more of a size than has arrived (owner, 2026-12-26).

The scans are written before anything ships, so they are what the clubs' members would have bought. This step runs once the retailers' shipments
are known and walks each size's weeks in order: what arrived by a week's end and has not sold is what the week can sell, and a week that wanted
more sells that and no more. What it could not sell is lost, not carried to a later week. The clubs share a size's stock as one pool, because
the deliveries go to depots and no row says which club a depot serves. A short week is shared over its clubs in proportion to what each would
have sold, in whole packs, so nothing is drawn and no other row moves. An empty week stays a row at zero, as every authorized week without a
sale does. Orders were planned on the scans as first written and stay as they were: nobody re-orders a delivery the plant could not fill.

No other account's sales read its deliveries. Raw shows that a club was empty; what it would have sold is truth.sales_lost's, one row for each row
of the scans this step shortens (ruling 20261226-1600). A shipment with no delivery date has not arrived. Goods over the order that Costco sends back are not the clubs' to sell,
from the day they land (A5.13's over-shipped loads; seed_over_ship.refused).

Requires seed_scan_data.py and seed_retailer.py.
"""
from __future__ import annotations

from collections import defaultdict

import psycopg2
from psycopg2.extras import execute_values

import seed_over_ship
from seed_config import DATABASE_URL
from truth_writer import populate_truth

CLUB = "RET-COSTCO"
WANTED = """SELECT d.sku, d.week_ending, d.store_id, d.units_sold FROM raw.scan_data d JOIN raw.stores s USING (store_id)
            WHERE s.retailer_id = %s ORDER BY 1, 2, 3"""
ARRIVED = """SELECT l.sku, s.delivery_date, s.order_id, l.units_shipped FROM raw.retailer_shipments s
             JOIN raw.retailer_shipment_lines l USING (shipment_id) JOIN raw.retailer_orders o USING (order_id)
             WHERE o.retailer_id = %s AND s.delivery_date IS NOT NULL ORDER BY 1, 2, 3"""


def landed(lines: list, refused) -> list:
    """`sold`'s arrivals of ARRIVED's rows: what shipped, less what of it goes back."""
    return [(sku, day, int(n) - refused(order, sku)) for sku, day, order, n in lines]


def shared(wanted: dict, units: int) -> dict:
    """{club: units} of `units` packs over clubs that wanted `wanted`, more in all: in proportion, the odd packs to the largest parts left over."""
    total = sum(wanted.values())
    got = {k: w * units // total for k, w in wanted.items()}
    left = sorted(wanted, key=lambda k: (-(wanted[k] * units % total), k))
    for k in left[:units - sum(got.values())]:
        got[k] += 1
    return got


def sold(wanted: list, arrived: list) -> dict:
    """{(size, week, club): units} of the rows that sell less than `wanted` [(size, week, club, units)], from `arrived` [(size, day, units)]."""
    weeks, came, out = defaultdict(lambda: defaultdict(dict)), defaultdict(list), {}
    for sku, week, club, n in wanted:
        weeks[sku][week][club] = int(n)
    for sku, day, n in arrived:
        came[sku].append((day, int(n)))
    for sku in sorted(weeks):
        gone = 0
        for week in sorted(weeks[sku]):
            asked = weeks[sku][week]
            on_hand = sum(n for day, n in came[sku] if day <= week) - gone
            if sum(asked.values()) > on_hand:
                got = shared(asked, on_hand)
                out |= {(sku, week, club): n for club, n in got.items() if n < asked[club]}
                asked = got
            gone += sum(asked.values())
    return out


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    cur.execute(WANTED, (CLUB,))
    wanted = cur.fetchall()
    cur.execute(ARRIVED, (CLUB,))
    short = sold(wanted, landed(cur.fetchall(), seed_over_ship.refused))
    if short:
        # a row's dollars are its units at one price, so its price is read back off it
        execute_values(cur, """UPDATE raw.scan_data d SET units_sold = v.units, dollars_sold = round(d.dollars_sold / d.units_sold * v.units, 2)
                               FROM (VALUES %s) v (sku, week, club, units)
                               WHERE d.sku = v.sku AND d.week_ending = v.week AND d.store_id = v.club""", [(*k, n) for k, n in short.items()])
        populate_truth(conn, "sales_lost", ("sku", "week_ending", "store_id", "units_wanted", "units_sold"),
                       [(s, w, c, n, short[s, w, c]) for s, w, c, n in wanted if (s, w, c) in short])
    conn.commit()
    conn.close()
    print("  Costco's clubs held to what has arrived")   # never how much: an aggregate of truth is truth


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
