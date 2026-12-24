"""A11.29's rate-card trade and A4.14's 14% on the built world (ruled by the reviewer, 2026-12-18, for owner review).
PYTEST_DONT_REWRITE

Gross is A1.01's: on wholesale, what shipped and was invoiced, each shipped unit at its order line's price, dated by its
PO (owner, 2026-12-21; tests/company_character.py reads A1.01 the same way). An order that shipped nothing has no gross.

Judged in parts, the card's each exact; nothing here is an allowance but the half cent a stored figure rounds to:
- every retailer and distributor order, paid or not, records the card for its year on what it invoiced, to the cent, and its
  month's orders add up to the month's card (owner queue 20261224-0545, ruled by the reviewer, for owner review);
- every retailer and distributor remittance pays one account's orders of one month, and its trade is the card's rate for
  the ORDER year on what those orders invoiced. A floored row must prove its floor, and a month with no remittance must be
  due after the window (tests/payment_days.py);
- every small-account order, paid or not, records the card for its year on what it invoiced, and every payment takes exactly
  its order's trade (ruled by the reviewer, 2026-12-19, for owner review). The order holds what is owed, the payment what
  was taken: one fact in two places, never added together;
- A4.14's own arm, the orders' accrued trade as 14% of all gross, is judged across seeds (tests/trade_terms.py; owner, 2026-12-21).
The card is the vendored `trade_rate_card`, never `seed_config.trade_rate`: the seeder does not grade itself.
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction

ACCOUNTS = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-REGIONAL": "Regional",
            "RET-SPROUTS": "Sprouts", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE", "DIST-DPI": "DPI"}
YEARS = (2023, 2024, 2025)
HALF_CENT = Fraction(1, 200)  # contract: not a registry value -- a dollar figure stored to the cent
CENT = Fraction(1, 100)  # contract: not a registry value -- the cent a floored row's remainder is stored to

#: each order's invoiced dollars: its shipped units at their order line's price; none where it shipped nothing
INVOICED = """(SELECT o.order_id, o.{acct} acct, o.po_date, coalesce(sum(l.units_shipped * ol.unit_price), 0) v
        FROM raw.{ch}_orders o LEFT JOIN raw.{ch}_shipments s ON s.order_id = o.order_id
        LEFT JOIN raw.{ch}_shipment_lines l ON l.shipment_id = s.shipment_id
        LEFT JOIN raw.{ch}_order_lines ol ON ol.order_id = o.order_id AND ol.sku = l.sku GROUP BY 1, 2, 3)"""
RETAILER, DISTRIBUTOR, SMALL = (INVOICED.format(ch=ch, acct=f"{ch}_id") for ch in ("retailer", "distributor", "small_account"))
ORDERS_SQL = f"""SELECT acct, date_trunc('month', po_date)::date, sum(v) FROM (
        SELECT acct, po_date, v FROM {RETAILER} r UNION ALL SELECT acct, po_date, v FROM {DISTRIBUTOR} d) o GROUP BY 1, 2"""
ACCRUED_SQL = " UNION ALL ".join(f"""SELECT i.order_id, i.acct, date_trunc('month', i.po_date)::date, i.v, o.trade_allowance
        FROM raw.{ch}_orders o JOIN {part} i USING (order_id)""" for ch, part in (("retailer", RETAILER), ("distributor", DISTRIBUTOR)))
SMALL_SQL = f"SELECT extract(year FROM po_date)::int, sum(v) FROM {SMALL} o GROUP BY 1"
#: A8.01's dollars: `subtotal` is merchandise after the code; `total` adds shipping and sales tax, which are not sales
#: (ruled by the reviewer, 2026-12-19, for owner review).
DIRECT_SQL = """SELECT y, sum(v) FROM (SELECT extract(year FROM created_at)::int y, subtotal v FROM raw.shopify_orders
        UNION ALL SELECT extract(year FROM order_date)::int, total_value FROM raw.amazon_orders) d GROUP BY 1"""
REMITTANCES_SQL = """
    SELECT r.remittance_id, r.retailer_id, r.received_date, r.gross_amount, r.trade_allowance, r.net_amount,
           r.timing_residual, coalesce((SELECT sum(amount) FROM raw.retailer_deductions d
                                        WHERE d.remittance_id = r.remittance_id), 0) FROM raw.retailer_remittances r
    UNION ALL
    SELECT r.remittance_id, r.distributor_id, r.received_date, r.gross_amount, r.trade_allowance, r.net_amount,
           r.timing_residual, coalesce((SELECT sum(amount) FROM raw.distributor_deductions d
                                        WHERE d.remittance_id = r.remittance_id), 0) FROM raw.distributor_remittances r"""
CHARGEBACKS_SQL = """SELECT retailer_id, date_trunc('month', month)::date, sum(amount) FROM raw.retailer_chargebacks GROUP BY 1, 2
    UNION ALL SELECT distributor_id, date_trunc('month', month)::date, sum(amount) FROM raw.distributor_chargebacks GROUP BY 1, 2"""
#: A world built before the order table had a trade column recorded none: no column is no trade.
SMALL_COLUMN_SQL = """SELECT count(*) FROM information_schema.columns WHERE table_schema = 'raw'
    AND table_name = 'small_account_orders' AND column_name = 'trade_allowance'"""
SMALL_ORDERS_SQL = f"""SELECT o.order_id, o.small_account_id, extract(year FROM o.po_date)::int, i.v, %s
        FROM raw.small_account_orders o JOIN {SMALL} i USING (order_id)"""
SMALL_PAYMENTS_SQL = "SELECT remittance_id, small_account_id, trade_allowance FROM raw.small_account_remittances"


def read(query) -> dict:
    """The world's side. `query` runs one SELECT and returns its rows."""
    import payment_days
    import realism_bundle
    has = query(SMALL_COLUMN_SQL)[0][0]
    return {"orders": {(a, m): Fraction(v) for a, m, v in query(ORDERS_SQL)},
            "small": {y: Fraction(v) for y, v in query(SMALL_SQL)},
            "direct": {y: Fraction(v) for y, v in query(DIRECT_SQL)},
            "chargebacks": {(a, m): Fraction(v) for a, m, v in query(CHARGEBACKS_SQL)},
            "remittances": [(i, a, d, *map(Fraction, rest)) for i, a, d, *rest in query(REMITTANCES_SQL)],
            "order_trade": [(i, a, m, Fraction(v), Fraction(t)) for i, a, m, v, t in query(ACCRUED_SQL)],
            "open": payment_days.unpaid(payment_days.read(query), payment_days.terms(realism_bundle.load())),
            "small_orders": [(i, a, y, Fraction(v), Fraction(t)) for i, a, y, v, t
                             in query(SMALL_ORDERS_SQL % ("trade_allowance" if has else "0"))],
            "small_payments": [(i, a, Fraction(t)) for i, a, t in query(SMALL_PAYMENTS_SQL)]}


def registry(bundle) -> dict:
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    return {"cards": [g9("trade_rate_card")(t) for t in range(len(YEARS))], "trade": Fraction(str(g9("TRADE"))),
            "direct": Fraction(str(g9("S_DTC")))}


def rate(reg: dict, account: str, year: int) -> Fraction:
    """The card's rate. An account off A5.38's mix that year carries the residual, the one rate all but Kroger carry."""
    card = reg["cards"][YEARS.index(year)]
    residual, = {v for k, v in card.items() if k != "Kroger"}
    return card.get(account, residual)


def pair(w: dict) -> tuple[dict, list[str]]:
    """{(account, order month): remittance}: one to one, on equal dollars to the cent, received after the month opens. A month in
    `open`, its payment due after the window (tests/payment_days.py), has none; nor has one that invoiced nothing."""
    months, out, bad = defaultdict(list), {}, []
    for (a, m), v in w["orders"].items():
        months[a, v].append(m)
    for r in sorted(w["remittances"], key=lambda r: (r[1], r[2], r[0])):
        fits = sorted(m for m in months[r[1], r[3]] if m <= r[2] and (r[1], m) not in out)
        if fits:
            out[r[1], fits[0]] = r
        else:
            bad.append(f"{r[0]}: ${float(r[3]):,.2f} at {r[1]} pays no month's orders")
    bad += [f"{a} {m:%Y-%m}: ${float(v):,.2f} of orders with no remittance" for (a, m), v in sorted(w["orders"].items())
            if v and (a, m) not in out and (a, m) not in w["open"]]
    bad += [f"{a} {m:%Y-%m}: paid, though its payment is due after the window" for a, m in sorted(w["open"] & set(out))]
    return out, bad


def order_problems(w: dict, reg: dict) -> list[str]:
    """Each order to the cent on what it invoiced, and each account-month's orders to the half cent on what the month invoiced."""
    bad, months, seen = [], defaultdict(Fraction), defaultdict(Fraction)
    for i, a, m, v, t in w["order_trade"]:
        want = rate(reg, ACCOUNTS[a], m.year) * v
        months[a, m] += t
        seen[a, m] += v
        if abs(t - want) > (CENT if v else 0):
            bad.append(f"{i} ({a}): accrued ${float(t):,.2f} against the card's ${float(want):,.2f}")
    if seen != w["orders"]:
        bad.append("the orders that accrue trade are not the orders that were invoiced")
    return bad + [f"{a} {m:%Y-%m}: its orders accrued ${float(t):,.2f} against the card's ${float(rate(reg, ACCOUNTS[a], m.year) * seen[a, m]):,.2f}"
                  for (a, m), t in sorted(months.items()) if abs(t - rate(reg, ACCOUNTS[a], m.year) * seen[a, m]) > HALF_CENT]


def remittance_problems(w: dict, reg: dict) -> tuple[list[str], list[tuple]]:
    """(what is wrong, the floored rows as (account, month, dollars under the card))."""
    paired, bad = pair(w)
    floored = []
    for (a, m), (rid, _, _, gross, trade, net, residual, deducted) in sorted(paired.items()):
        want = rate(reg, ACCOUNTS[a], m.year) * gross
        if abs(trade - want) <= HALF_CENT:
            continue
        left = max(Fraction(0), gross - deducted - w["chargebacks"].get((a, m), Fraction(0)) - residual)
        if trade < want and net == 0 and abs(trade - left) <= CENT:
            floored.append((a, m, want - trade))
        else:
            bad.append(f"{rid} ({a}, {m:%Y-%m}): trade ${float(trade):,.2f} against the card's ${float(want):,.2f}")
    return bad, floored


def small_due(w: dict, reg: dict) -> Fraction:
    return sum((rate(reg, "small", y) * v for y, v in w["small"].items()), Fraction(0))


def small_trade(w: dict) -> Fraction:
    return sum((o[4] for o in w["small_orders"]), Fraction(0))


def small_problem(w: dict, reg: dict) -> str | None:
    """Each order on its own, to the half cent it is stored to: no total, so no two orders can offset."""
    bad = [(i, t, rate(reg, "small", y) * v) for i, _a, y, v, t in w["small_orders"]
           if abs(t - rate(reg, "small", y) * v) > HALF_CENT]
    if w["small_orders"] and not bad:
        return None
    first = "; ".join(f"{i} ${float(t):,.2f} for ${float(due):,.2f}" for i, t, due in sorted(bad)[:3])
    return (f"small accounts' rate-card trade is ${float(small_trade(w)):,.2f} against A11.29's card on their orders, "
            f"${float(small_due(w, reg)):,.2f}; {len(bad)} of {len(w['small_orders'])} orders off it: {first}")


def small_payment_problems(w: dict) -> list[str]:
    """A payment carries no order id: SAR-000123 pays SAO-000123, the same shop's, and takes its trade to the cent."""
    orders, seen, bad = {i.removeprefix("SAO-"): (a, t) for i, a, _y, _v, t in w["small_orders"]}, set(), []
    for rid, account, trade in sorted(w["small_payments"]):
        num = rid.removeprefix("SAR-")
        if num not in orders or num in seen:
            bad.append(f"{rid} pays no order of its own")
        elif orders[num] != (account, trade):
            bad.append(f"{rid}: {account} ${float(trade):,.2f} against its order's {orders[num][0]} ${float(orders[num][1]):,.2f}")
        seen.add(num)
    return bad if w["small_payments"] else ["no small-account payment was read"]


def gross(w: dict) -> Fraction:
    return sum(w["orders"].values()) + sum(w["small"].values()) + sum(w["direct"].values())


def recorded(w: dict) -> Fraction:
    """Accrued, on the orders: A4.14's 14% is booked at the event (DECISIONS#A4.15, owner-signed 2026-09-11)."""
    return sum((o[4] for o in w["order_trade"]), Fraction(0)) + small_trade(w)


def terms(w: dict, reg: dict) -> dict[str, float]:
    """The bridge, in shares of all gross: findings with no pass mark. The last is an explanation only: it holds at any
    direct share, so it never judges A4.14."""
    g, (_, floored) = gross(w), remittance_problems(w, reg)
    card = sum((rate(reg, ACCOUNTS[a], m.year) * v for (a, m), v in w["orders"].items()), Fraction(0)) + small_due(w, reg)
    explained = reg["trade"] * (1 - sum(w["direct"].values()) / g) / (1 - reg["direct"])
    out = {"card on all wholesale": card / g, "less small accounts": (small_trade(w) - small_due(w, reg)) / g,
           "recorded trade": recorded(w) / g,
           "floored rows": len(floored), "explained by the direct share": explained}
    return {k: float(v) for k, v in out.items()}
