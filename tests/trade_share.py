"""A11.29's rate-card trade and A4.14's 14% on the built world (ruled by the reviewer, 2026-12-18, for owner review).
PYTEST_DONT_REWRITE

Gross is A1.01's: on wholesale, what shipped and was invoiced, each shipped unit at its order line's price, dated by its
PO (owner, 2026-12-21; tests/company_character.py reads A1.01 the same way). An order that shipped nothing has no gross.

Judged in parts, the card's each exact; nothing here is an allowance but the half cent a stored figure rounds to:
- every wholesale order, small accounts' too, paid or not, records the card for its year on what it invoiced: what is accrued. A
  retailer's or distributor's order is held to the cent, because its month's orders add up to the month's card (owner queue 20261223-2140);
- every retailer and distributor remittance pays one account's orders of one month, and what it takes is what they accrued, with
  A4.15's excess of earlier months on top once OVERSETTLE_ON. No line is ever under the card and no
  payment is below zero: what does not fit goes on the next (seed_payment_carry). A small account's payment takes its own
  order's, and the same excess. The order holds what is owed, the payment what was taken: never added together;
- A4.14's own arm, accrued trade as 14% of all gross, is judged across seeds (tests/trade_terms.py; owner, 2026-12-21).
A4.15's excess (`takes`): each account-month's is 8 to 15% of what it accrued, once, on the first payment at least 30 days after the month's
own that can carry the band's top; where a channel pays order by order, on one 30 to 60 days after or never (owner queue 20261224-0705). A month with no remittance must be due after the window
(tests/payment_days.py). Worked out here from raw alone, with the row's own figures, so the seeder does not grade itself.
The card is the vendored `trade_rate_card`, never `seed_config.trade_rate`: the seeder does not grade itself.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction

import yaml

import realism_bundle
import seed_over_settlement
import seed_remittance_residual
import seed_trade_claims

ACCOUNTS = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-REGIONAL": "Regional",
            "RET-SPROUTS": "Sprouts", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE", "DIST-DPI": "DPI"}
YEARS = (2023, 2024, 2025)
HALF_CENT = Fraction(1, 200)  # contract: not a registry value -- a dollar figure stored to the cent
CENT = Fraction(1, 100)  # contract: not a registry value -- the cent an order's own figure may be off by

#: each order's invoiced dollars: its shipped units, none above what the line ordered, at its price; none where it shipped nothing
INVOICED = """(SELECT o.order_id, o.{acct} acct, o.po_date, coalesce(sum(least(l.units_shipped, ol.units_current) * ol.unit_price), 0) v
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
#: a trade claim is part of its payment's trade allowance (seed_trade_claims), so it is not taken a second time beside it
BESIDE = f" AND d.deduction_type <> '{seed_trade_claims.KIND}'" if seed_trade_claims.CLAIMS_ON else ""
#: the residual is an amount on top of the lines until A4.19's is written, and a part of them from then on: nothing more to take from a net
ON_TOP = "0" if seed_remittance_residual.RESIDUAL_ON else "r.timing_residual"
REMITTANCES_SQL = f"""
    SELECT r.remittance_id, r.retailer_id, r.received_date, r.gross_amount, r.trade_allowance, r.net_amount,
           {ON_TOP}, coalesce((SELECT sum(amount) FROM raw.retailer_deductions d
                                        WHERE d.remittance_id = r.remittance_id{BESIDE}), 0) FROM raw.retailer_remittances r
    UNION ALL
    SELECT r.remittance_id, r.distributor_id, r.received_date, r.gross_amount, r.trade_allowance, r.net_amount,
           {ON_TOP}, coalesce((SELECT sum(amount) FROM raw.distributor_deductions d
                                        WHERE d.remittance_id = r.remittance_id{BESIDE}), 0) FROM raw.distributor_remittances r"""
CHARGEBACKS_SQL = """SELECT retailer_id, date_trunc('month', month)::date, sum(amount) FROM raw.retailer_chargebacks GROUP BY 1, 2
    UNION ALL SELECT distributor_id, date_trunc('month', month)::date, sum(amount) FROM raw.distributor_chargebacks GROUP BY 1, 2"""
#: What each payment nets in chargebacks, its own month's or one carried to it
APPLIED_SQL = " UNION ALL ".join(f"SELECT remittance_id, chargebacks_applied FROM raw.{c}_remittances" for c in ("retailer", "distributor"))
#: A world built before the order table had a trade column recorded none: no column is no trade.
SMALL_COLUMN_SQL = """SELECT count(*) FROM information_schema.columns WHERE table_schema = 'raw'
    AND table_name = 'small_account_orders' AND column_name = 'trade_allowance'"""
SMALL_ORDERS_SQL = f"""SELECT o.order_id, o.small_account_id, extract(year FROM o.po_date)::int, i.v, %s, date_trunc('month', o.po_date)::date
        FROM raw.small_account_orders o JOIN {SMALL} i USING (order_id)"""
SMALL_PAYMENTS_SQL = "SELECT remittance_id, small_account_id, trade_allowance, received_date, net_amount FROM raw.small_account_remittances"


def read(query) -> dict:
    """The world's side. `query` runs one SELECT and returns its rows."""
    import payment_days
    has = query(SMALL_COLUMN_SQL)[0][0]
    return {"orders": {(a, m): Fraction(v) for a, m, v in query(ORDERS_SQL)},
            "small": {y: Fraction(v) for y, v in query(SMALL_SQL)},
            "direct": {y: Fraction(v) for y, v in query(DIRECT_SQL)},
            "chargebacks": {(a, m): Fraction(v) for a, m, v in query(CHARGEBACKS_SQL)},
            "applied": {i: Fraction(v) for i, v in query(APPLIED_SQL)},
            "remittances": [(i, a, d, *map(Fraction, rest)) for i, a, d, *rest in query(REMITTANCES_SQL)],
            "order_trade": [(i, a, m, Fraction(v), Fraction(t)) for i, a, m, v, t in query(ACCRUED_SQL)],
            "open": payment_days.unpaid(payment_days.read(query), payment_days.terms(realism_bundle.load())),
            "small_orders": [(i, a, y, Fraction(v), Fraction(t), m) for i, a, y, v, t, m
                             in query(SMALL_ORDERS_SQL % ("trade_allowance" if has else "0"))],
            "small_payments": [(i, a, Fraction(t), d, Fraction(n)) for i, a, t, d, n in query(SMALL_PAYMENTS_SQL)]}


def registry(bundle) -> dict:
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    band = lambda row, words: tuple(map(int, re.search(r"(\d+)-(\d+)" + words, next(  # noqa: E731
        " ".join(r["value"].split()) for r in rows if r["anchor_id"] == row)).groups()))
    return {"cards": [g9("trade_rate_card")(t) for t in range(len(YEARS))], "trade": Fraction(str(g9("TRADE"))),
            "direct": Fraction(str(g9("S_DTC"))), "over": [Fraction(x, 100) for x in band("A4.15", "% above rate-card accrual")],
            "lag": band("A4.30", " day lag"), "over mean": Fraction(str(g9("OVERSETTLE")))}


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


def takes(months: dict, payments: dict, reg: dict, latest: int | None = None) -> tuple[dict, list]:
    """({payment: [(account, month, accrued, days after the month's own payment)]}, [(account, month, accrued) no payment takes]). `months`:
    {(account, month): (accrued, the day of its own payment, or None)}; `payments`: {account: [(day, id, net before any excess)]};
    `latest`: the most days after its own payment a month can be taken, where there is a most."""
    room = {rid: net for rows in payments.values() for _, rid, net in rows}
    out, left = defaultdict(list), []
    for (a, m), (due, paid) in sorted(months.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if not due:
            continue
        top = Fraction(round(due * reg["over"][1] * 100), 100)
        for day, rid, _ in sorted(payments.get(a, ())) if paid else ():
            if day >= paid + timedelta(days=reg["lag"][0]) and room[rid] >= top and (latest is None or (day - paid).days <= latest):
                room[rid] -= top
                out[rid].append((a, m, due, (day - paid).days))
                break
        else:
            left.append((a, m, due))
    return dict(out), left


def wholesale_takes(w: dict, reg: dict) -> tuple[dict, list]:
    """`takes` on the retailers' and distributors' payments. A month not paid inside the window accrued all the same, and is never taken."""
    accrued = defaultdict(Fraction)
    for _, a, m, _, t in w["order_trade"]:
        accrued[a, m] += t
    months, payments = {k: (v, None) for k, v in accrued.items()}, defaultdict(list)
    for (a, m), r in pair(w)[0].items():
        months[a, m] = accrued[a, m], r[2]
        payments[a].append((r[2], r[0], r[5] + r[4] - accrued[a, m]))
    return takes(months, payments, reg)


def small_takes(w: dict, reg: dict) -> tuple[dict, list]:
    """`takes` on the small accounts' payments. raw says how the channel pays: two payments for one shop's one month, and it is order by order,
    where an excess is taken inside the row's lag or not at all. A shop with one order in every month shows nothing by itself."""
    paid = {i.removeprefix("SAR-"): d for i, _, _, d, _ in w["small_payments"]}
    trade, months, payments, own = {}, {}, defaultdict(list), defaultdict(int)
    for i, a, _, _, t, m in w["small_orders"]:
        num = i.removeprefix("SAO-")
        trade[num] = t
        if t:
            due, day = months.get((a, m), (Fraction(0), date.min))
            mine = paid.get(num)
            own[a, m] += mine is not None
            months[a, m] = due + t, max(day, mine) if day and mine else None
    for i, a, t, d, n in w["small_payments"]:
        payments[a].append((d, i, n + t - trade.get(i.removeprefix("SAR-"), t)))
    return takes(months, payments, reg, reg["lag"][1] if max(own.values(), default=0) > 1 else None)


def band(taken: list, reg: dict) -> tuple[Fraction, Fraction]:
    """The least and the most the months a payment took can add to it, each stored to the cent."""
    due, cents = sum((x[2] for x in taken), Fraction(0)), len(taken) * HALF_CENT
    return reg["over"][0] * due - cents, reg["over"][1] * due + cents


def excess(w: dict, reg: dict) -> dict:
    """A4.15 as the world shows it, both kinds of payment: $ taken over what was accrued, over the months it was taken for; the months whose
    payment came later than the row's lag, the calendar holding none inside it, and the longest lag, in days; and the months
    never taken, those not paid inside the window among them, with what they accrued, and the small accounts' part of them."""
    accrued, found = defaultdict(Fraction), []
    for _, a, m, _, t in w["order_trade"]:
        accrued[a, m] += t
    over = {r[0]: r[4] - accrued[a, m] for (a, m), r in pair(w)[0].items()}
    trade = {i.removeprefix("SAO-"): t for i, _, _, _, t, _ in w["small_orders"]}
    over |= {i: t - trade[i.removeprefix("SAR-")] for i, _, t, _, _ in w["small_payments"]}
    left, small = [], small_takes(w, reg)
    for got, rest in (wholesale_takes(w, reg), small):
        found += [(rid, x) for rid, xs in got.items() for x in xs]
        left += rest
    due = sum((x[2] for _, x in found), Fraction(0))
    late = [x for _, x in found if x[3] > reg["lag"][1]]
    return {"taken": sum((over[r] for r in {r for r, _ in found}), Fraction(0)), "on": due, "months": len(found), "late": len(late), "longest": max((x[3] for _, x in found), default=0),
            "late $": sum((x[2] for x in late), Fraction(0)), "never": len(left), "never $": sum((x[2] for x in left), Fraction(0)),
            "never, small": len(small[1]), "never $, small": sum((x[2] for x in small[1]), Fraction(0))}


def remittance_problems(w: dict, reg: dict, on: bool | None = None) -> list[str]:
    """What is wrong. `on`: whether A4.15's excess is written. A payment's own column says which chargebacks it nets, because one that did not fit
    is on another than its month's; r7_ledger_check.carry_problems holds that column's dollars to the chargebacks themselves."""
    on = seed_over_settlement.OVERSETTLE_ON if on is None else on
    paired, bad = pair(w)
    took = wholesale_takes(w, reg)[0] if on else {}
    for (a, m), (rid, _, _, gross, trade, net, residual, deducted) in sorted(paired.items()):
        want = rate(reg, ACCOUNTS[a], m.year) * gross
        if net < 0:
            bad.append(f"{rid} ({a}, {m:%Y-%m}): pays ${float(net):,.2f}")
        if rid in took:
            low, high = band(took[rid], reg)
            if not low - HALF_CENT <= trade - want <= high + HALF_CENT:
                bad.append(f"{rid} ({a}, {m:%Y-%m}): ${float(trade - want):,.2f} over the card, where ${float(low):,.2f} to ${float(high):,.2f} is due")
            elif abs(gross - deducted - w["applied"][rid] - residual - trade - net) > CENT:
                bad.append(f"{rid} ({a}, {m:%Y-%m}): its net does not carry what it took")
        elif abs(trade - want) > HALF_CENT:
            bad.append(f"{rid} ({a}, {m:%Y-%m}): trade ${float(trade):,.2f} against the card's ${float(want):,.2f}")
    return bad


def small_due(w: dict, reg: dict) -> Fraction:
    return sum((rate(reg, "small", y) * v for y, v in w["small"].items()), Fraction(0))


def small_trade(w: dict) -> Fraction:
    return sum((o[4] for o in w["small_orders"]), Fraction(0))


def small_problem(w: dict, reg: dict) -> str | None:
    """Each order on its own, to the half cent it is stored to: no total, so no two orders can offset."""
    bad = [(i, t, rate(reg, "small", y) * v) for i, _a, y, v, t, _m in w["small_orders"]
           if abs(t - rate(reg, "small", y) * v) > HALF_CENT]
    if w["small_orders"] and not bad:
        return None
    first = "; ".join(f"{i} ${float(t):,.2f} for ${float(due):,.2f}" for i, t, due in sorted(bad)[:3])
    return (f"small accounts' rate-card trade is ${float(small_trade(w)):,.2f} against A11.29's card on their orders, "
            f"${float(small_due(w, reg)):,.2f}; {len(bad)} of {len(w['small_orders'])} orders off it: {first}")


def small_payment_problems(w: dict, reg: dict, on: bool | None = None) -> list[str]:
    """A payment carries no order id: SAR-000123 pays SAO-000123, the same shop's, and takes its trade to the cent, with A4.15's excess of
    earlier months once `on`."""
    on = seed_over_settlement.OVERSETTLE_ON if on is None else on
    took = small_takes(w, reg)[0] if on else {}
    orders, seen, bad = {i.removeprefix("SAO-"): (a, t) for i, a, _y, _v, t, _m in w["small_orders"]}, set(), []
    for rid, account, trade, *_ in sorted(w["small_payments"]):
        num = rid.removeprefix("SAR-")
        if num not in orders or num in seen:
            bad.append(f"{rid} pays no order of its own")
        elif rid in took and orders[num][0] == account:
            low, high = band(took[rid], reg)
            if not low <= trade - orders[num][1] <= high:
                bad.append(f"{rid}: ${float(trade - orders[num][1]):,.2f} over its order's, where ${float(low):,.2f} to ${float(high):,.2f} is due")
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
    g = gross(w)
    card = sum((rate(reg, ACCOUNTS[a], m.year) * v for (a, m), v in w["orders"].items()), Fraction(0)) + small_due(w, reg)
    explained = reg["trade"] * (1 - sum(w["direct"].values()) / g) / (1 - reg["direct"])
    out = {"card on all wholesale": card / g, "less small accounts": (small_trade(w) - small_due(w, reg)) / g,
           "recorded trade": recorded(w) / g,
           "explained by the direct share": explained}
    if seed_over_settlement.OVERSETTLE_ON:
        x = excess(w, reg)
        out |= {"taken over accrued": x["taken"] / x["on"], "share of months taken late": x["late"] / x["months"], "longest lag, days": x["longest"],
                "months never taken": x["never"], "$ they accrued": x["never $"],
                "small accounts' months never taken": x["never, small"], "$ those accrued": x["never $, small"]}
    return {k: float(v) for k, v in out.items()}
