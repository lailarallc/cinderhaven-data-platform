"""Retailer and distributor payments at A9.11's days to pay (owner queue 20261224-0545, ruled by the reviewer, for owner review).
PYTEST_DONT_REWRITE

One payment covers one account's orders of one PO month. Its day is worked out here from raw and the vendored row alone, so the seeder
does not grade itself: the month's dollar-weighted mean ship day plus the account's days, rounded to the nearest whole day with a half
going up, and never before the month's last shipment. The payment is written if that day is inside the window. Otherwise the orders are
open receivables, and nothing says they were paid. A month that invoiced nothing has no payment.

Exact: every payment due is there, on its day, for its dollars, and there is no other. No tolerance.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction

from seed_config import WINDOW_END

ACCOUNTS = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-REGIONAL": "Regional",
            "RET-SPROUTS": "Sprouts", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE", "DIST-DPI": "DPI"}
HALF = Fraction(1, 2)

INVOICES_SQL = " UNION ALL ".join(f"""SELECT o.{ch}_id, date_trunc('month', o.po_date)::date, s.ship_date, sum(least(l.units_shipped, ol.units_current) * ol.unit_price),
        count(DISTINCT o.order_id)
        FROM raw.{ch}_orders o JOIN raw.{ch}_shipments s USING (order_id) JOIN raw.{ch}_shipment_lines l USING (shipment_id)
        JOIN raw.{ch}_order_lines ol ON ol.order_id = o.order_id AND ol.sku = l.sku GROUP BY 1, 2, 3""" for ch in ("retailer", "distributor"))
PAYMENTS_SQL = """SELECT retailer_id, received_date, gross_amount FROM raw.retailer_remittances
        UNION ALL SELECT distributor_id, received_date, gross_amount FROM raw.distributor_remittances"""


def read(query) -> dict:
    """`query` runs one SELECT and returns its rows. {"months": {(account, PO month): [(ship day, $)]}, "payments": [(account, day, $)],
    "orders": {(account, PO month): how many invoiced}}."""
    months, orders = defaultdict(list), Counter()
    for a, m, day, v, n in query(INVOICES_SQL):
        if v:
            months[a, m].append((day, Fraction(v)))
            orders[a, m] += n
    return {"months": dict(months), "orders": orders, "payments": [(a, d, Fraction(v)) for a, d, v in query(PAYMENTS_SQL)]}


def terms(bundle) -> dict[str, int]:
    return bundle.constant("group9_ledger", "DAYS_TO_PAY")


def due(invoices: list[tuple], days: int) -> tuple[date, bool]:
    """(the day one month's payment is due, whether its last shipment held it back)."""
    mean = sum(d.toordinal() * v for d, v in invoices) / sum(v for _, v in invoices)
    day, last = date.fromordinal(math.floor(mean + days + HALF)), max(d for d, _ in invoices)
    return max(day, last), day < last


def unpaid(w: dict, days: dict) -> set[tuple]:
    """The account-months whose payment is due after the window."""
    return {(a, m) for (a, m), rows in w["months"].items() if due(rows, days[ACCOUNTS[a]])[0] > WINDOW_END}


def problems(w: dict, days: dict) -> list[str]:
    late = unpaid(w, days)
    want = Counter((a, due(rows, days[ACCOUNTS[a]])[0], sum(v for _, v in rows)) for (a, m), rows in w["months"].items() if (a, m) not in late)
    got = Counter(w["payments"])
    say = lambda what, x: [f"{what}: {a} {d}, ${float(v):,.2f}" for a, d, v in sorted(x.elements())]  # noqa: E731
    return (say("due and not there", want - got) + say("there and not due", got - want)) if w["months"] else ["no invoice was read"]


def built(w: dict, days: dict) -> dict[str, tuple[float, int]]:
    """{account: (dollar-weighted days from shipping to payment over its paid months, how many were held to their last shipment)}. Read
    off the payments themselves; a held month counts in the second figure only."""
    on, out = defaultdict(list), {}
    for a, d, v in w["payments"]:
        on[a, v].append(d)
    for a in sorted({a for a, _ in w["months"]}):
        dollars = lag = held = 0
        for (b, _m), rows in sorted(w["months"].items()):
            v = sum(x for _, x in rows)
            if b != a or not on[a, v]:
                continue
            day = on[a, v].pop(0)
            if due(rows, days[ACCOUNTS[a]])[1]:
                held += 1
                continue
            dollars += v
            lag += sum((day - s).days * x for s, x in rows)
        out[a] = (float(lag / dollars) if dollars else math.nan, held)
    return out
