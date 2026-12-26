"""The series tests/survivability_check.py judges, one for each of A10.02's lines with a drop, read off a built world (U10; ruling
20261225-2130). PYTEST_DONT_REWRITE

Raw, staging, marts and costing only. The scored fill is tests/scored_terms.py's reading, A5.18's, a period at a time. On time is A5.15's
window at a retailer. A supplier's days are how far past due its oldest unpaid bill is, day by day. A supplier with no bill in the world
reads 0 every day: it is owed nothing, so nothing is late.

Costco's sell-through is A10.05's: units sold by week 10 of each twelve-week rotation over the units shipped to that rotation (ruling 20261227-0600).
A delivery serves the days from its arrival to the next one at its depot, the last to the window's end, and a rotation takes its units by how many of
those days are the rotation's. Raw names no depot, so it is worked out from the order of Costco's POs: seed_orders.schedule deals them to the
depots in turn. A PO that never arrives leaves its days to the delivery before it.
What a load sent over and Costco sent back was never the clubs' to sell, and comes off its delivery (U11, the same ruling's addition).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import survivability_check as sc

WINDOW = date(2023, 1, 1), sc.WINDOW_END
ROTATION, REVIEWED_BY = timedelta(weeks=12), timedelta(weeks=9)      # A10.05: up to twelve weeks, read by the tenth
CLUB_OPENS = date(2025, 3, 30)     # the first day of the scan week the club packs go on sale in, April 1 (A7.26)
ARRIVED = """SELECT o.retailer_id, o.requested_ship_date, s.delivery_date FROM raw.retailer_orders o JOIN raw.retailer_shipments s
    USING (order_id) WHERE s.delivery_date IS NOT NULL AND o.requested_ship_date <= '2025-12-31'"""
INVOICES = "SELECT supplier_id, due_date, paid_date FROM costing.fct_supplier_invoices"
CLUB_POS = """SELECT o.order_id, l.sku, s.ship_date, s.delivery_date, coalesce(l.units_shipped, 0), coalesce(l.units_shipped - ol.units_current, 0),
        (SELECT coalesce(sum(r.units_returned), 0) FROM raw.wholesale_returns r WHERE r.retailer_shipment_id = l.shipment_id AND r.sku = l.sku)
    FROM raw.retailer_orders o LEFT JOIN raw.retailer_shipments s USING (order_id) LEFT JOIN raw.retailer_shipment_lines l USING (shipment_id)
    LEFT JOIN raw.retailer_order_lines ol ON ol.order_id = o.order_id AND ol.sku = l.sku
    WHERE o.retailer_id = 'RET-COSTCO' ORDER BY o.po_date, o.order_id, l.sku"""
CLUB_SOLD = """SELECT d.week_ending, sum(d.units_sold)::float8 FROM raw.scan_data d JOIN raw.stores s USING (store_id)
    WHERE s.retailer_id = 'RET-COSTCO' GROUP BY 1"""


def period(day: date, kind: str) -> tuple[date, date]:
    """The calendar year or quarter, or the week from Monday, that `day` is in."""
    if kind == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    if kind == "year":
        return date(day.year, 1, 1), date(day.year, 12, 31)
    start = date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)
    after = date(start.year + (start.month == 10), (start.month + 2) % 12 + 1, 1)
    return start, after - timedelta(days=1)


def filled(rows, kind: str) -> dict:
    """{(account, period): scored in-full %}, from (requested ship date, account, asked, cuts, fill failure, reset units, reset increases):
    scored_terms.scores' arithmetic, one account and period at a time."""
    sums = defaultdict(lambda: [0.0] * 5)
    for day, account, *units in rows:
        for i, n in enumerate(units):
            sums[account, period(day, kind)][i] += float(n)
    return {k: 100 * (1 - (cuts + ff - reset) / (a - reset + up)) for k, (a, cuts, ff, reset, up) in sums.items() if a - reset + up > 0}


def arrived(rows, late_after, kind: str = "quarter") -> dict:
    """{(account, period): % of shipments on time}, from (account, requested ship date, delivery date)."""
    n, good = defaultdict(int), defaultdict(int)
    for account, asked, came in rows:
        k = account, period(asked, kind)
        n[k] += 1
        good[k] += came <= asked + timedelta(days=late_after[account])
    return {k: 100 * good[k] / n[k] for k in n}


def overdue(invoices, suppliers) -> dict:
    """{supplier: [(day, day, days its oldest unpaid bill is past due)]} for every day of the window."""
    bills = defaultdict(list)
    for who, due, paid in invoices:
        bills[who].append((due, paid))
    days = [WINDOW[0] + timedelta(days=n) for n in range((WINDOW[1] - WINDOW[0]).days + 1)]
    return {s: [(d, d, max(((d - due).days for due, paid in bills[s] if due < d and (paid is None or paid > d)), default=0)) for d in days]
            for s in suppliers}


def to_sell(rows) -> list[tuple]:
    """CLUB_POS's rows as by_depot's (order, delivery day, units), less what of a line went back: goods the clubs' stock step never lets them sell. What Costco
    kept of a load stays. The rule is the clubs' stock check's own (r7_ledger_check.club_arrivals), so the two read raw one way."""
    from r7_ledger_check import club_arrivals
    out = []
    for order, sku, left, day, n, over, back in rows:
        [(_sku, _day, units)] = club_arrivals([(sku, left, day, n, over, back)], None) if sku else [(sku, day, 0)]
        out.append((order, day, float(units)))
    return out


def by_depot(pos, depots: int) -> list[dict]:
    """[{the day it arrived: units}] a depot, from every PO's (order, delivery day, units) in PO order: each depot has every `depots`-th PO."""
    place = {order: i for i, order in enumerate(dict.fromkeys(order for order, *_ in pos))}
    out = [defaultdict(float) for _ in range(depots)]
    for order, day, units in pos:
        if day and units and day <= WINDOW[1]:  # a PO that never arrives keeps its place and takes no days
            out[place[order] % depots][day] += units
    return out


def rotations(depots, sold) -> list[tuple]:
    """[(rotation opens, week 10 ends, % of what was shipped to it that had sold)] for each whole rotation the window holds, sold in or not.
    One that nothing was shipped to reads 0."""
    first = CLUB_OPENS
    came = defaultdict(float)                   # {rotation: units}; days before the clubs open are the first one's
    for days in depots:
        arrived_on = sorted(days)
        for day, following in zip(arrived_on, [*arrived_on[1:], WINDOW[1] + timedelta(days=1)]):
            for n in range((following - day).days):
                came[max(0, (day + timedelta(days=n) - first) // ROTATION)] += days[day] / (following - day).days
    out = []
    for k in range((WINDOW[1] + timedelta(days=1) - first) // ROTATION):
        opens = first + k * ROTATION
        by = opens + REVIEWED_BY + timedelta(days=6)
        out.append((opens, by, 100 * sum(n for w, n in sold if opens <= w <= by) / came[k] if came[k] else 0.0))
    return out


def scored_rows(cur, bundle) -> list:
    """scored_terms.SQL's rows, by the ship date asked for in place of the year."""
    import scored_terms
    old = "extract(year from o.po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders) + 1 as y"
    if scored_terms.SQL.count(old) != 1:
        raise RuntimeError("scored_terms.SQL no longer reads its year as this module expects")
    cur.execute(scored_terms.SQL.replace(old, "o.requested_ship_date as y"), [list(c) for c in zip(*scored_terms.rules(bundle))])
    return [r[:7] for r in cur.fetchall()]


def late_after() -> dict:
    """{retailer id: days past the ship date asked for that its window closes}."""
    import seed_retailer
    from seed_config import RETAILER_OTIF_WINDOW_DAYS
    from seed_ladder import SHARE_ACCOUNT
    from seed_orders import TRANSIT
    return {r: TRANSIT[SHARE_ACCOUNT[r]][1] + RETAILER_OTIF_WINDOW_DAYS[k] for r, k in seed_retailer.RETAILER_KEY.items()}


def measured(cur, bundle, suppliers) -> dict:
    """{(platform id, metric): [(start, end, value)]} for every line of A10.02 with a drop."""
    ids, out = sc.account_ids(bundle), {}
    units = scored_rows(cur, bundle)
    cur.execute(ARRIVED)
    ships, after = cur.fetchall(), late_after()
    for line in sc.lines(bundle):
        rule = sc.DURATIONS[line.duration]
        if line.drop is None or rule is None:
            continue
        ident = ids[line.account]
        if line.metric in ("fill", "in-full", "on-time"):
            found = arrived(ships, after, rule[1]) if line.metric == "on-time" else filled(units, rule[1])
            series = sorted((start, end, v) for (a, (start, end)), v in found.items() if a == ident)
            if series:
                out[ident, line.metric] = series
        elif ident == sc.SUPPLIERS:
            cur.execute(INVOICES)
            out |= {(s, line.metric): v for s, v in overdue(cur.fetchall(), suppliers).items()}
        else:
            cur.execute(CLUB_POS)
            depots = by_depot(to_sell(cur.fetchall()), bundle.constant("group10_floors", "dcs")("Costco", 2))
            cur.execute(CLUB_SOLD)
            out[ident, line.metric] = rotations(depots, cur.fetchall())
    return out
