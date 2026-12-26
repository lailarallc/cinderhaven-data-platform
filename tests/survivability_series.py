"""The series tests/survivability_check.py judges, one for each of A10.02's lines with a drop, read off a built world (U10; ruling
20261225-2130). PYTEST_DONT_REWRITE

Raw, staging, marts and costing only. The scored fill is tests/scored_terms.py's reading, A5.18's, a period at a time. On time is A5.15's
window at a retailer. A supplier's days are how far past due its oldest unpaid bill is, day by day. A supplier with no bill in the world
reads 0 every day: it is owed nothing, so nothing is late.

Costco's sell-through is A10.05's: units sold by week 10 of each twelve-week rotation over the units that arrived for that rotation, a delivery up
to a week before it opens among them. Its stores sell ahead of their first delivery today, so it reads over 100% and cannot fail until Costco's
arrivals are put right (a slice of its own).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import survivability_check as sc

WINDOW = date(2023, 1, 1), sc.WINDOW_END
ROTATION, REVIEWED_BY = timedelta(weeks=12), timedelta(weeks=9)      # A10.05: up to twelve weeks, read by the tenth
ARRIVED = """SELECT o.retailer_id, o.requested_ship_date, s.delivery_date FROM raw.retailer_orders o JOIN raw.retailer_shipments s
    USING (order_id) WHERE s.delivery_date IS NOT NULL AND o.requested_ship_date <= '2025-12-31'"""
INVOICES = "SELECT supplier_id, due_date, paid_date FROM costing.fct_supplier_invoices"
#: What a load brought and Costco sent back was never there to sell
CLUB_SHIPPED = """SELECT coalesce(s.delivery_date, s.ship_date), sum(l.units_shipped - coalesce(r.units_returned, 0))::float8 FROM raw.retailer_shipments s
    JOIN raw.retailer_shipment_lines l USING (shipment_id) LEFT JOIN raw.wholesale_returns r ON r.retailer_shipment_id = l.shipment_id AND r.sku = l.sku
    JOIN raw.retailer_orders o USING (order_id) WHERE o.retailer_id = 'RET-COSTCO' GROUP BY 1"""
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


def rotations(shipped, sold) -> list[tuple]:
    """[(rotation opens, week 10 ends, % of what arrived for it that had sold)] from the first week a club sold."""
    sold = sorted((w, n) for w, n in sold if n)
    out, opens = [], sold[0][0]
    while opens + REVIEWED_BY <= sold[-1][0]:
        by = opens + REVIEWED_BY
        came = sum(n for d, n in shipped if (not out or d > opens - timedelta(days=7)) and d <= by)
        out.append((opens - timedelta(days=6), by, 100 * sum(n for w, n in sold if opens <= w <= by) / came))
        opens += ROTATION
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
            cur.execute(CLUB_SHIPPED)
            shipped = cur.fetchall()
            cur.execute(CLUB_SOLD)
            out[ident, line.metric] = rotations(shipped, cur.fetchall())
    return out
