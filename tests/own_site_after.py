"""What follows an own-site order: where it ships, what it costs, what is refunded or disputed (A8.03, A8.04, A8.11 to A8.14,
A8.17, A8.20, A8.21). PYTEST_DONT_REWRITE

Targets come from the registry's rows and group 8's generator, never from the seeder. A share is judged to four standard
errors of its own count; money and counts that the rows fix are judged exactly. Readings ruled by the reviewer, 2026-12-19, for
owner review (20261219-2350): a new retailer is one whose first doors open inside the window; the window's first month has no
disputes; a glass order is mostly glass by value; 12% of every dispute is won, as if all were contested.
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import yaml

from own_site import CHANCE, whole

ROOT = Path(__file__).resolve().parent.parent
CENSUS = ROOT / "generation" / "reference" / "census_state_population_2024.csv"
#: The generator's names for the registry's reasons, in the rows' order.
CHARGEBACK_REASONS = ("fraudulent", "product_not_received", "not_as_described", "subscription_canceled")
REFUND_REASONS = ("breakage_in_transit", "late_or_never_arrived", "wrong_item", "taste_or_quality")
REFUND_DAYS = 30  # contract: not a registry value -- the longest a refund takes, so later orders' refunds may be unseen
#: disaster 2's orders all carry it. The signed figures are printed without the disaster (owner, 2026-12-24), so the site is read less the code's orders
CODE = "BUSINESS25"
ORDERS_SQL = """SELECT o.order_id, o.discount_code, o.created_at::date, o.email, o.ship_to_state, o.subscription_id IS NOT NULL, o.subtotal,
    o.total_tax, o.total, o.financial_status, o.fulfillment_status, o.fulfillment_cost, t.order_amount, t.processing_fee, t.platform_fee, t.net_amount, t.gateway,
    t.card_brand FROM raw.shopify_orders o JOIN raw.shopify_transactions t USING (order_id)"""
FIELDS = ("day", "email", "state", "subscription", "subtotal", "tax", "total", "status", "sent", "shipped", "charged", "fee",
          "platform", "kept", "gateway", "card")
MONEY = ("subtotal", "tax", "total", "shipped", "charged", "fee", "platform", "kept")
LINES_SQL = "SELECT order_id, sku, quantity, line_total FROM raw.shopify_order_lines"
REFUNDS_SQL = "SELECT order_id, refund_date::date, refund_amount, reason FROM raw.shopify_refunds"
CHARGEBACKS_SQL = "SELECT order_id, chargeback_date, chargeback_amount, reason, outcome FROM raw.shopify_chargebacks"
DOORS_SQL = """SELECT s.retailer_id, s.state, min(d.authorized_date) FROM raw.distribution_log d JOIN raw.stores s USING (store_id)
    GROUP BY 1, 2"""


def read(query) -> dict:
    orders, coded = {}, set()
    for i, code, *row in query(ORDERS_SQL):
        if code == CODE:
            coded.add(i)
            continue
        orders[i] = dict(zip(FIELDS, row))
        orders[i].update({k: whole(orders[i][k]) for k in MONEY}, lines=[])
    for i, sku, q, v in query(LINES_SQL):
        if i not in coded:
            orders[i]["lines"].append((sku, q, whole(v)))
    return {"orders": orders, "refunds": [(i, d, whole(v), r) for i, d, v, r in query(REFUNDS_SQL) if i not in coded],
            "chargebacks": [(i, d, whole(v), r, o) for i, d, v, r, o in query(CHARGEBACKS_SQL) if i not in coded], "doors": query(DOORS_SQL)}


def population() -> dict[str, int]:
    rows = csv.DictReader(l for l in CENSUS.read_text(encoding="utf-8").splitlines() if not l.startswith("#"))
    return {r["state"]: int(r["population"]) for r in rows}


def terms(rows: dict[str, str]) -> dict:
    """The rows' own words: A8.04's reasons and win rate, A8.14's refunds, A8.17's halo, A8.20's multiplier and shares."""
    f = lambda a, p: [Fraction(x) / 100 for x in re.search(p, rows[a]).groups()]  # noqa: E731
    lift, weeks = re.search(r"\+(\d+)% new-customer acquisition for (\d+) weeks after each new retailer authorization", rows["A8.17"]).groups()
    return {"disputes": f("A8.04", r"fraud (\d+) / item not received (\d+) / not as described \(breakage\) (\d+) / subscription-cancel disputes (\d+)"),
            "won": f("A8.04", r"win rate on representment (\d+)%")[0],
            "refunded": f("A8.14", r"Refunds: ([\d.]+)% of DTC orders")[0],
            "glass": f("A8.14", r"glass orders ([\d.]+)% breakage-driven refund vs ([\d.]+)% non-glass"),
            "breakage": f("A8.14", r"of refunds by year, ([\d.]+)% over the window")[0],
            "other_reasons": f("A8.14", r"The other reasons share the rest (\d+) : (\d+) : (\d+), late or never arrived, wrong item, taste or quality"),
            "lift": Fraction(int(lift), 100), "weeks": int(weeks),
            "halo": Fraction(re.search(r"halo multiplier \(([\d.]+) in states with authorized doors", rows["A8.20"])[1]),
            "top": {s: float(v) for s, v in re.findall(r"\b([A-Z]{2}) (\d+\.\d)\b", rows["A8.20"])}}


def registry(bundle, products, packaging) -> dict:
    """products: seed_config.ALL_SKUS; packaging: its SKU_PACKAGING."""
    g8, g9 = (lambda n: bundle.constant("group8_dtc", n)), (lambda n: bundle.constant("group9_ledger", n))
    rows = {r["anchor_id"]: " ".join(str(r["value"]).split())
            for r in yaml.safe_load((bundle.vendor / "anchors.yml").read_text(encoding="utf-8"))}
    exact = lambda x: Fraction(str(x))  # noqa: E731
    msrp = {p["sku"]: whole(p["msrp"]) for p in products}
    sauce, = {msrp[p["sku"]] for p in products if (p["kind"], p["size_index"]) == ("sauce", 0)}
    often, cost = g8("SURCHARGE")
    return {**terms(rows), "population": population(), "mix": g8("MIX"), "lag": g8("LAG"),
            "disputes_by_month": bundle.series("chargebacks_by_network"),
            "jar": {s: Fraction(v, sauce) for s, v in msrp.items()}, "glass_skus": {s for s, p in packaging.items() if p == "glass"},
            "parcel": exact(g9("CARTON")) + exact(g9("PICK")) + exact(g9("PACK_MATERIAL")),
            "per_unit": {p["sku"]: exact(g9("CASE_RATE")) / exact(g9("CASE_LB")) * exact(p["unit_weights"][2]) + exact(g9("PER_UNIT"))
                         for p in products},
            "surcharge": (exact(often), exact(cost)), "payment": exact(g9("PAYMENT")), **expected(g8, g9)}


def expected(g8, g9) -> dict:
    """By year: new customers, the ledger's parcel and 3PL bills with their rates an order and a jar's worth, and the disputes that
    fall off each edge."""
    n, out = [g8("orders")(t) for t in range(len(g8("YEARS")))], {}
    jars, pound = g9("JARS_PER_ORDER"), g9("CASE_RATE") / g9("CASE_LB")
    out["jars"] = jars
    out["parcels"] = [sum(o[k] * (g9("CARTON") + pound * g9("parcel_lb")(k, t)) for k in o) for t, o in enumerate(n)]
    out["threepl"] = [sum(o[k] * g9("threepl_order")(k, t) for k in o) for t, o in enumerate(n)]
    fixed = {"parcels": g9("CARTON"), "threepl": g9("PICK") + g9("PACK_MATERIAL")}
    a_jar = {"parcels": [pound * g9("parcel_lb")("one_time", t) / jars["one_time"][t] for t in range(len(n))],
             "threepl": [(g9("threepl_order")("one_time", t) - fixed["threepl"]) / jars["one_time"][t] for t in range(len(n))]}
    out["rates"] = {k: (fixed[k], a_jar[k]) for k in fixed}
    out["new"] = [round(g8("new_customers")(t)) for t in range(len(n))]
    out["years"] = list(g8("YEARS"))
    months, last = g8("monthly_orders")(), g8("YEARS")[-1]
    out["unseen"] = (g8("chargebacks")()[g8("YEARS")[0], 1], months[last, 12] * g8("peak_rate")(last))
    return out


def off(name: str, got: int, n: int, share) -> list[str]:
    """[] when `got` of `n` is `share` to CHANCE standard errors."""
    p = float(share)
    room = CHANCE * (n * p * (1 - p)) ** 0.5
    return [] if abs(got - n * p) <= room else [f"{name}: {got:,} of {n:,} is {got / max(n, 1):.2%}, want {p:.2%} within {room / max(n, 1):.2%}"]


# ---------------------------------------------------------------- where it ships
def shares(reg, doors) -> dict[str, float]:
    """A8.20: population times the halo where the brand has doors, over all states."""
    open_in = {s for _r, s, _d in doors}
    w = {s: p * float(reg["halo"] if s in open_in else 1) for s, p in reg["population"].items()}
    return {s: x / sum(w.values()) for s, x in w.items()}


def homes(one_time: list[date], doors, reg, n: int) -> dict[str, float]:
    """The share of `n` customers each state is due: A8.20's for everyone, but for the first buyers of a new retailer's first weeks,
    whose states send A8.17's lift more than the year's own rate (the rule halo_problems checks to a whole customer)."""
    share, start, span = shares(reg, doors), date(reg["years"][0], 1, 1), timedelta(weeks=reg["weeks"])
    due, rest, lift = Counter(), float(n), 1 + float(reg["lift"])
    for t, y in enumerate(reg["years"]):
        days, groups = [d for d in one_time if d.year == y], []
        for _r, first, states in new_retailers(doors, start, reg["weeks"]):       # a day in two launches' weeks counts once
            others = [d for d in days if not first <= d < first + span]
            groups.append((len(days) - len(others), states, sum(share[s] for s in states)))
            days = others
        rate = reg["new"][t] / max(len(days) + sum(k * (1 - part + part * lift) for k, _s, part in groups), 1)
        for k, states, part in groups:
            rest -= rate * k * (1 - part + part * lift)
            due.update({s: rate * k * p * (lift if s in states else 1) for s, p in share.items()})
    return {s: (rest * p + due[s]) / n for s, p in share.items()}


def home_problems(got: dict[str, int], n: int, due: dict[str, float]) -> list[str]:
    return [b for s, p in due.items() for b in off(s, got.get(s, 0), n, p)]


def state_problems(world, reg) -> list[str]:
    home = defaultdict(set)
    for o in world["orders"].values():
        home[o["email"]].add(o["state"])
    bad = [f"a customer ships to {sorted(map(str, s))}" for s in home.values() if len(s) != 1][:5]
    got = Counter(s for x in home.values() for s in x)
    bad += [f"{s} is not a state" for s in got if s not in reg["population"]]
    one_time = [o["day"] for o in world["orders"].values() if not o["subscription"]]
    return bad + home_problems(got, len(home), homes(one_time, world["doors"], reg, len(home)))


def new_retailers(doors, start: date, weeks: int) -> list[tuple]:
    """(retailer, first day, the states where it opens doors in its first `weeks`), for each retailer new inside the window."""
    by = defaultdict(list)
    for r, s, d in doors:
        if r:
            by[r].append((d, s))
    out = []
    for r, x in sorted(by.items()):
        first = min(d for d, _ in x)
        if first > start + timedelta(weeks=weeks):
            out.append((r, first, {s for d, s in x if d < first + timedelta(weeks=weeks)}))
    return out


def halo_problems(new: list[tuple], one_time: list[date], doors, reg, start: date) -> list[str]:
    """`new`: each new customer's (first day, state); `one_time`: every one-time order's day. In a new retailer's first weeks its
    states send `lift` more new customers than the rest of the year's rate gives them, to a whole customer, and the other states
    no more; the year's count stays A8.02's."""
    bad, share = [], shares(reg, doors)
    for t, y in enumerate(reg["years"]):
        days, mine = [d for d in one_time if d.year == y], [(d, s) for d, s in new if d.year == y]
        if len(mine) != reg["new"][t]:
            bad.append(f"{y}: {len(mine):,} new customers, want {reg['new'][t]:,}")
        for r, first, states in [e for e in new_retailers(doors, start, reg["weeks"]) if e[1].year == y]:
            inside = lambda d: first <= d < first + timedelta(weeks=reg["weeks"])  # noqa: E731,B023
            n, part = sum(map(inside, days)), sum(share[s] for s in states)
            lift = 1 + float(reg["lift"])
            rate = reg["new"][t] / (len(days) - n + n * (1 - part + part * lift))
            got = Counter(s in states for d, s in mine if inside(d))
            for lifted, want in ((True, rate * n * part * lift), (False, rate * n * (1 - part))):
                if abs(got[lifted] - want) >= 1:
                    bad.append(f"{r} {y}: {got[lifted]:,} new customers in {'its' if lifted else 'the other'} states, want {want:.1f}")
    return bad


def wave_problems(new: list[tuple], one_time: list[date], doors, reg, start: date) -> list[str]:
    """Outside those weeks a year's new customers come at one rate, so a lift on any other wave of doors shows by month."""
    span = timedelta(weeks=reg["weeks"])
    lifted = [first for _r, first, _s in new_retailers(doors, start, reg["weeks"])]
    out = lambda d: not any(first <= d < first + span for first in lifted)  # noqa: E731
    days, got = Counter((d.year, d.month) for d in one_time if out(d)), Counter((d.year, d.month) for d, _s in new if out(d))
    bad = []
    for y in reg["years"]:
        rate = sum(n for ym, n in got.items() if ym[0] == y) / sum(n for ym, n in days.items() if ym[0] == y)
        bad += [b for ym, n in sorted(days.items()) if ym[0] == y for b in off(f"new customers in {ym[0]}-{ym[1]:02d}", got[ym], n, rate)]
    return bad


# ---------------------------------------------------------------- disputes
def network(card: str) -> str:
    return card if card in ("visa", "mastercard") else "other"


def card_problems(world, reg) -> list[str]:
    got = Counter(network(o["card"]) for o in world["orders"].values())
    return [b for net, p in reg["mix"].items() for b in off(f"{net} orders", got[net], len(world["orders"]), p)]


def chargeback_problems(world, reg) -> list[str]:
    """Group 8's count for each month and network to a whole dispute, on last month's orders. The window's first month has
    none: its orders came before the window (A8.03's lag)."""
    orders, bad, got, why = world["orders"], [], Counter(), Counter()
    won = 0
    for i, d, v, reason, outcome in world["chargebacks"]:
        o = orders[i]
        got[network(o["card"]), f"{d:%Y-%m}"] += 1
        why[reason] += 1
        won += outcome == "won"
        months = (d.year - o["day"].year) * 12 + d.month - o["day"].month
        bad += [f"{i}: {what}" for what, wrong in (
            (f"disputed {months} months after its order", months != reg["lag"]), ("disputed for more or less than it paid", v != o["total"]),
            ("a cancelled subscription on a one-time order", reason == "subscription_canceled" and not o["subscription"]),
            (f"outcome {outcome}", outcome not in ("won", "lost"))) if wrong]
    for net, months in reg["disputes_by_month"].items():
        for n, (ym, want) in enumerate(sorted(months.items())):
            want = 0 if n < reg["lag"] else want
            if abs(got[net, ym] - want) >= 1:
                bad.append(f"{net} {ym}: {got[net, ym]} disputes, want {want:.1f}")
    n = len(world["chargebacks"])
    for reason, p in zip(CHARGEBACK_REASONS, reg["disputes"], strict=True):
        bad += off(reason, why[reason], n, p)
    ids = [c[0] for c in world["chargebacks"]]
    return bad + off("disputes won", won, n, reg["won"]) + ([] if len(ids) == len(set(ids)) else ["an order is disputed twice"])


# ---------------------------------------------------------------- refunds
def mostly_glass(order, reg) -> bool:
    """A glass order is mostly glass by value (ruling 20261219-2350)."""
    return 2 * sum(v for s, _q, v in order["lines"] if s in reg["glass_skus"]) > sum(v for *_, v in order["lines"])


def reason_mix(reg, glass: int, rest: int) -> list[float]:
    """Each reason's share of refunds, in REFUND_REASONS' order, for that many glass orders and others: breakage is A8.14's two
    rates over its 4.5%, and the other three split what is left as the row does."""
    (g, dry), others = reg["glass"], reg["other_reasons"]
    broke = float((g * glass + dry * rest) / (reg["refunded"] * (glass + rest)))
    return [broke, *(float(p / sum(others)) * (1 - broke) for p in others)]


def glass_by_year(world, reg) -> dict[int, tuple[float, float]]:
    """{year: (share of orders that are glass orders, breakage's expected share of refunds)}: printed, no pass mark."""
    n = Counter((o["day"].year, mostly_glass(o, reg)) for o in world["orders"].values())
    return {y: (n[y, True] / (n[y, True] + n[y, False]), reason_mix(reg, n[y, True], n[y, False])[0]) for y in sorted({y for y, _ in n})}


def refund_problems(world, reg, last: date) -> list[str]:
    """Breakage's share follows from the orders placed, never from the breakage counted (ruling 20261220-1500)."""
    orders, bad, why, broke = world["orders"], [], Counter(), Counter()
    disputed = {c[0] for c in world["chargebacks"]}
    seen = {i: o for i, o in orders.items() if o["day"] <= last - timedelta(days=REFUND_DAYS)}
    count = 0
    back = {}
    for i, d, v, reason in world["refunds"]:
        o = orders[i]
        bad += [f"{i}: {what}" for what, wrong in (
            ("refunded twice", i in back), ("refunded and disputed", i in disputed), ("refunded before it was placed", d < o["day"]),
            (f"refunded {v} of {o['total']} cents", not 0 < v <= o["total"])) if wrong]
        back[i] = v
        if i in seen:
            count += 1
            why[reason] += 1
            broke[mostly_glass(o, reg)] += reason == REFUND_REASONS[0]
    n = Counter(mostly_glass(o, reg) for o in seen.values())
    bad += off("orders refunded", count, len(seen), reg["refunded"])
    for glass, p in zip((True, False), reg["glass"], strict=True):
        bad += off(f"breakage refunds on {'glass' if glass else 'non-glass'} orders", broke[glass], n[glass], p)
    for reason, p in zip(REFUND_REASONS, reason_mix(reg, n[True], n[False]), strict=True):
        bad += off(reason, why[reason], count, p)
    for i, o in orders.items():
        want = "paid" if i not in back else "refunded" if back[i] == o["total"] else "partially_refunded"
        if o["status"] != want:
            bad.append(f"{i}: marked {o['status']}, its refunds say {want}")
    return bad


# ---------------------------------------------------------------- what it costs
def cost_problems(world, reg) -> list[str]:
    """Each order's parcel on its own weight and 3PL on its own units (A8.12, A8.13; owner, 2026-12-22), with or without A8.12's surcharge, which a year's orders
    draw to a whole order."""
    often, extra = reg["surcharge"]
    bad, drew, n = [], Counter(), Counter()
    for i, o in world["orders"].items():
        base = 100 * (reg["parcel"] + sum(q * reg["per_unit"][s] for s, q, _v in o["lines"]))
        n[o["day"].year] += 1
        over = o["shipped"] - base
        if abs(over - 100 * extra) <= Fraction(1, 2):
            drew[o["day"].year] += 1
        elif abs(over) > Fraction(1, 2):
            bad.append(f"{i}: shipping it cost {o['shipped']} cents, want {float(base):.1f}, with or without {float(100 * extra):.0f}")
    return bad + [f"{y}: {drew[y]:,} parcels drew the surcharge, want {float(often * n[y]):,.1f}" for y in n
                  if abs(drew[y] - often * n[y]) >= 1]


def bill_problems(world, reg) -> list[str]:
    """A year's parcels and 3PL, worked from its orders' jars, against group 8's parcel and the ledger's 3PL: half an order and
    half a jar of each type, the room whole orders and whole jars leave. A jar's worth weighs, and counts, what the ledger's
    catalogue does: a world's own sizes differ, and `bill_gap` prints by how much."""
    bad, n, jars = [], Counter(), Counter()
    for o in world["orders"].values():
        n[o["day"].year] += 1
        jars[o["day"].year] += sum(q * reg["jar"][s] for s, q, _v in o["lines"])
    for t, y in enumerate(reg["years"]):
        for name, (order, by_year) in reg["rates"].items():
            jar = by_year[t]
            got, want = float(order * n[y] + jar * float(jars[y])), reg[name][t]
            room = float(order + jar * (1 + max(reg["jars"]["one_time"])))
            if abs(got - want) > room:
                bad.append(f"{y} {name}: ${got:,.0f}, want ${want:,.0f} within ${room:,.0f}")
    return bad


def bill_gap(world, reg) -> dict[int, float]:
    """By year: what these orders cost to ship and pick, surcharges out, over the ledger's bill, less 1. A finding, not judged."""
    got = Counter()
    for o in world["orders"].values():
        got[o["day"].year] += float(reg["parcel"] + sum(q * reg["per_unit"][s] for s, q, _v in o["lines"]))
    return {y: got[y] / (reg["parcels"][t] + reg["threepl"][t]) - 1 for t, y in enumerate(reg["years"])}


def tax_problems(world) -> list[str]:
    """A8.19: the brand is registered in no state until a Florida notice, and Florida exempts this food, so it collects none."""
    return [f"{i}: {o['tax']} cents of sales tax" for i, o in world["orders"].items() if o["tax"]]


def sent_problems(world) -> list[str]:
    """Group 8 counts settled orders and every one pays its parcel and 3PL, so every one shipped."""
    return [f"{i}: {o['sent']}" for i, o in world["orders"].items() if o["sent"] != "fulfilled"]


def register_row(world, reg) -> list[str]:
    """The carry-forward register's "Returns -- DTC": glass returns above non-glass; every refund reason present."""
    orders, back = world["orders"], {r[0] for r in world["refunds"]}
    n, got = Counter(mostly_glass(o, reg) for o in orders.values()), Counter(mostly_glass(orders[i], reg) for i in back)
    bad = [] if n[True] and n[False] and got[True] / n[True] > got[False] / n[False] else ["glass orders are refunded no more than the rest"]
    return bad + [f"no refund for {r}" for r in REFUND_REASONS if r not in {x[3] for x in world["refunds"]}]


def fee_problems(world, reg) -> list[str]:
    """A8.11's payment on `subtotal`, to the half cent; no row charges a platform fee."""
    bad = []
    for i, o in world["orders"].items():
        bad += [f"{i}: {what}" for what, wrong in (
            (f"fee {o['fee']} on {o['subtotal']}", abs(o["fee"] - reg["payment"] * o["subtotal"]) > Fraction(1, 2)),
            (f"platform fee {o['platform']}", o["platform"] != 0), ("charged other than its total", o["charged"] != o["total"]),
            ("kept other than charge less fees", o["kept"] != o["charged"] - o["fee"] - o["platform"]),
            (f"paid through {o['gateway']}", o["gateway"] != "shopify_payments")) if wrong]
    return bad
