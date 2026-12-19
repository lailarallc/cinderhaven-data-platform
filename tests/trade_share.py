"""A11.29's rate-card trade and A4.14's 14% on the built world (ruled by the reviewer, 2026-12-18, for owner review).
PYTEST_DONT_REWRITE

Judged in parts, each exact; nothing here is an allowance but the half cent a stored figure rounds to:
- every retailer and distributor remittance pays one account's orders of one month, and its trade is the card's rate for
  the ORDER year on those dollars. A floored row must prove its floor;
- small accounts' recorded trade is the card on their orders;
- A4.14's own arm: recorded trade on all orders placed in the window is 14% of all gross placed in it.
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

ORDERS_SQL = """SELECT acct, date_trunc('month', po_date)::date, sum(v) FROM (
        SELECT retailer_id acct, po_date, total_value v FROM raw.retailer_orders
        UNION ALL SELECT distributor_id, po_date, total_value FROM raw.distributor_orders) o GROUP BY 1, 2"""
SMALL_SQL = "SELECT extract(year FROM po_date)::int, sum(total_value) FROM raw.small_account_orders GROUP BY 1"
DIRECT_SQL = """SELECT y, sum(v) FROM (SELECT extract(year FROM created_at)::int y, total v FROM raw.shopify_orders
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
#: The tier's remittance table has no trade column until a unit writes one (U8's DDL): no column is no trade.
SMALL_COLUMN_SQL = """SELECT count(*) FROM information_schema.columns WHERE table_schema = 'raw'
    AND table_name = 'small_account_remittances' AND column_name = 'trade_allowance'"""
SMALL_TRADE_SQL = "SELECT coalesce(sum(trade_allowance), 0) FROM raw.small_account_remittances"


def read(query) -> dict:
    """The world's side. `query` runs one SELECT and returns its rows."""
    has = query(SMALL_COLUMN_SQL)[0][0]
    return {"orders": {(a, m): Fraction(v) for a, m, v in query(ORDERS_SQL)},
            "small": {y: Fraction(v) for y, v in query(SMALL_SQL)},
            "direct": {y: Fraction(v) for y, v in query(DIRECT_SQL)},
            "chargebacks": {(a, m): Fraction(v) for a, m, v in query(CHARGEBACKS_SQL)},
            "remittances": [(i, a, d, *map(Fraction, rest)) for i, a, d, *rest in query(REMITTANCES_SQL)],
            "small_trade": Fraction(query(SMALL_TRADE_SQL)[0][0]) if has else Fraction(0)}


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
    """{(account, order month): remittance}: one to one, on equal dollars to the cent, received after the month opens."""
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
            if (a, m) not in out]
    return out, bad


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


def small_problem(w: dict, reg: dict, rows: int = 0) -> str | None:
    """`rows`: the tier's stored trade figures, half a cent each."""
    due, got = small_due(w, reg), w["small_trade"]
    if abs(got - due) <= HALF_CENT * max(rows, 1):
        return None
    return f"small accounts' rate-card trade is ${float(got):,.2f} against A11.29's card on their orders, ${float(due):,.2f}"


def gross(w: dict) -> Fraction:
    return sum(w["orders"].values()) + sum(w["small"].values()) + sum(w["direct"].values())


def recorded(w: dict) -> Fraction:
    return sum((r[4] for r in w["remittances"]), Fraction(0)) + w["small_trade"]


def share_problem(w: dict, reg: dict) -> str | None:
    got, all_gross, direct = recorded(w), gross(w), sum(w["direct"].values())
    if abs(got - reg["trade"] * all_gross) <= HALF_CENT * (len(w["remittances"]) + 1):
        return None
    pc = lambda x: f"{float(100 * x):.2f}%"  # noqa: E731
    return (f"recorded trade is {pc(got / all_gross)} of all gross against A4.14's {pc(reg['trade'])}; direct-to-consumer is "
            f"{pc(direct / all_gross)} of it against A8.01's {pc(reg['direct'])}, and small accounts' trade is "
            f"${float(w['small_trade']):,.0f} of ${float(small_due(w, reg)):,.0f}")


def terms(w: dict, reg: dict) -> dict[str, float]:
    """The bridge, in shares of all gross: findings with no pass mark. The last is an explanation only: it holds at any
    direct share, so it never judges A4.14."""
    g, (_, floored) = gross(w), remittance_problems(w, reg)
    card = sum((rate(reg, ACCOUNTS[a], m.year) * v for (a, m), v in w["orders"].items()), Fraction(0)) + small_due(w, reg)
    floors = sum((d for *_, d in floored), Fraction(0))
    explained = reg["trade"] * (1 - sum(w["direct"].values()) / g) / (1 - reg["direct"])
    out = {"card on all wholesale": card / g, "less small accounts": (w["small_trade"] - small_due(w, reg)) / g,
           "less floored rows": -floors / g, "recorded trade": recorded(w) / g,
           "floored rows": len(floored), "explained by the direct share": explained}
    return {k: float(v) for k, v in out.items()}
