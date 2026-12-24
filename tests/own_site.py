"""The own site's orders against group 8 and Table D (ruled by the reviewer, 2026-12-19, for owner review). PYTEST_DONT_REWRITE

- dollars: `subtotal`, merchandise after the code and before shipping and tax, is A8.01's own-site dollars by year and
  order type, to the cent;
- identity: lines at list, less `discount_amount`, is `subtotal`; plus shipping and tax is `total`; on every order;
- price: every line sells at its product's MSRP (A3.18), so a discount is never hidden in a price;
- the disaster's own orders are left out of every check here, A8.02's jar count with them: they carry its code, and printed figures
  are "without the disaster" (owner, 2026-12-24);
- jars: an order type's quantities, each counted as 12 oz sauces by its size's MSRP over the sauce's, are A8.02's jars;
- codes: A8.16's two codes, at its rates, each on its own kind of order; the win-back at its use, and the welcome code at
  the use A8.02's dollars leave room for, worked out here from the registered figures, never typed;
- units: each size's units are its share of the year's list dollars at its own MSRP, so a wrong size mix fails here.
Money is whole cents and jars are exact fractions. The targets come from the vendored registry, never from the seeder.
"""
from __future__ import annotations

import math
import re
import statistics
from collections import defaultdict
from fractions import Fraction

import yaml

import trial_lists

YEARS = (2023, 2024, 2025)
KINDS = ("one_time", "subscription")
HALF_JAR = Fraction(1, 2)  # contract: not a registry value -- jars are whole, so half a jar a year is the room
ORDERS_SQL = """SELECT order_id, extract(year FROM created_at)::int, CASE WHEN subscription_id IS NULL THEN 'one_time'
    ELSE 'subscription' END, subtotal, shipping_cost, total_tax, total, discount_amount FROM raw.shopify_orders
    WHERE discount_code IS DISTINCT FROM 'BUSINESS25'"""
CODES_SQL = """SELECT order_id, discount_code, email, created_at FROM raw.shopify_orders
    WHERE discount_code IS DISTINCT FROM 'BUSINESS25' ORDER BY created_at, order_number"""
CHANCE = 4  # contract: not a registry value -- standard errors; chance alone passes it about once in 16,000 looks
LINES_SQL = """SELECT order_id, sku, quantity, unit_price, line_total FROM raw.shopify_order_lines JOIN raw.shopify_orders USING (order_id)
    WHERE discount_code IS DISTINCT FROM 'BUSINESS25'"""


def whole(x) -> int:
    c = Fraction(str(x)) * 100
    assert c.denominator == 1, f"{x} is not whole cents"
    return int(c)


def read(query) -> dict:
    """orders: {id: (year, kind, subtotal, shipping, tax, total, discount)}; lines: [(id, sku, quantity, price, total)]."""
    return {"orders": {i: (y, k, *map(whole, money)) for i, y, k, *money in query(ORDERS_SQL)},
            "lines": [(i, s, q, whole(p), whole(v)) for i, s, q, p, v in query(LINES_SQL)],
            "codes": [(i, c, e) for i, c, e, _at in query(CODES_SQL)]}


def code_terms(text: str) -> dict:
    """A8.16's four figures, read off the row's own words."""
    first, welcome = re.search(r"(\d+)% of first orders use one, average (\d+)% off \(WELCOME\d+\)", text).groups()
    repeat, back = re.search(r"(\d+)% of repeat one-time orders use a win-back code at (\d+)%", text).groups()
    box, = re.search(r"Subscribe & Save discount (\d+)%", text).groups()
    pc = lambda x: Fraction(int(x), 100)  # noqa: E731
    return {"first_use": pc(first), "welcome": pc(welcome), "repeat_use": pc(repeat), "win_back": pc(back), "box": pc(box)}


def registry(bundle, products) -> dict:
    """products: seed_config.ALL_SKUS, whose order is the real-units fixture's slot order, then LAUNCH_SKUS, in the trial's.
    The fixture's flat shares give a jar's average price; the sizes sold are the trial's, each on its days (trial_lists)."""
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    msrp = {p["sku"]: whole(p["msrp"]) for p in products}
    slots = trial_lists.window_start(bundle, products)
    flat = [defaultdict(float) for _ in YEARS]
    for key, w in g9("REAL_UNITS")["amazon_slots"].items():      # the catalogue's flat dollar shares, by year and slot
        t, slot = key.split("|")
        to = ([p["sku"] for p in slots if p["mode"] == slot.removeprefix("launch_")] if slot.startswith("launch_")
              else [slots[int(slot)]["sku"]])
        for s in to:
            flat[int(t)][s] += w / len(to)
    shares = [trial_lists.dollar_shares(days, msrp, sum(w.values()) / sum(v / msrp[s] for s, v in w.items()))
              for days, w in zip(trial_lists.days_on_sale(bundle, products), flat)]
    sub = [Fraction(str(x)) for x in g9("SS_SHARE")]
    site = [Fraction(str(g9("own_site_dollars")(t))) * 100 for t in range(len(YEARS))]
    price = {(y, k): Fraction(str(g9("JAR_ONE_TIME")[t] if k == "one_time" else g9("JAR_SS"))) for t, y in enumerate(YEARS) for k in KINDS}
    jars = {(y, k): Fraction(str(g9("AOV")[k])) / p for (y, k), p in price.items()}
    row = next(r for r in yaml.safe_load((bundle.vendor / "anchors.yml").read_text(encoding="utf-8")) if r["anchor_id"] == "A8.16")
    sauce, = {msrp[p["sku"]] for p in products if (p["kind"], p["size_index"]) == ("sauce", 0)}
    return {"msrp": msrp, "sauce": sauce, "shares": dict(zip(YEARS, shares)), "jars": jars,
            "dollars": {(y, k): site[t] * (sub[t] if k == "subscription" else 1 - sub[t])
                        for t, y in enumerate(YEARS) for k in KINDS},
            "terms": code_terms(" ".join(row["value"].split())), "cut": {y: 1 - price[y, "one_time"] / Fraction(sauce, 100) for y in YEARS},
            "first": dict(zip(YEARS, (Fraction(str(x)) for x in g9("FIRST_ORDER_SHARE")))),
            "real": {y: g9("real_dtc")(t) for t, y in enumerate(YEARS)}}


def welcome_room(reg: dict, y: int) -> Fraction:
    """The share of first orders the welcome code can reach once the win-back has its use: every dollar between list and
    A8.02's realized jar is a code's (ruling 20261219-2330)."""
    f, k = reg["first"][y], reg["terms"]
    return (reg["cut"][y] - (1 - f) * k["repeat_use"] * k["win_back"]) / (f * k["welcome"])


def sauce_units(reg: dict, rows) -> Fraction:
    """rows: (sku, quantity). Read from quantities, never from the line's dollars."""
    return sum((Fraction(q * reg["msrp"][s], reg["sauce"]) for s, q in rows), Fraction(0))


def dollar_problems(w: dict, reg: dict) -> list[str]:
    got = defaultdict(int)
    for y, k, subtotal, *_ in w["orders"].values():
        got[y, k] += subtotal
    return [f"{y} {k}: ${got.get((y, k), 0) / 100:,.2f} against ${float(reg['dollars'].get((y, k), 0)) / 100:,.2f}"
            for y, k in sorted(set(got) | set(reg["dollars"]))
            if (y, k) not in reg["dollars"] or abs(got.get((y, k), 0) - reg["dollars"][y, k]) > Fraction(1, 2)]


def identity_problems(w: dict) -> list[str]:
    listed, bad = defaultdict(int), []
    for i, s, q, price, total in w["lines"]:
        listed[i] += total
        if total != q * price or q < 1:
            bad.append(f"{i} {s}: {q} at {price} cents is not {total}")
    for i, (_y, _k, subtotal, ship, tax, total, off) in w["orders"].items():
        if i not in listed:
            bad.append(f"{i} has no line")
        elif listed[i] - off != subtotal or subtotal + ship + tax != total or min(subtotal, ship, tax, off) < 0:
            bad.append(f"{i}: lines {listed[i]} less {off} against {subtotal}; with {ship} and {tax} against {total}")
    return bad if w["orders"] else ["no own-site order was read"]


def price_problems(w: dict, reg: dict) -> list[str]:
    return sorted({f"{s} at {p / 100:.2f} against {reg['msrp'].get(s, 0) / 100:.2f}"
                   for _i, s, _q, p, _v in w["lines"] if p != reg["msrp"].get(s)})


def _rows(w: dict, by) -> dict:
    out = defaultdict(lambda: defaultdict(int))
    for i, s, q, *_ in w["lines"]:
        out[by(w["orders"][i])][s] += q
    return out


def jar_problems(w: dict, reg: dict) -> list[str]:
    n, rows = defaultdict(int), _rows(w, lambda o: o[:2])
    for o in w["orders"].values():
        n[o[:2]] += 1
    bad = []
    for key in sorted(reg["dollars"]):
        got, want = sauce_units(reg, rows[key].items()), n[key] * reg["jars"][key]
        if not n[key] or abs(got - want) > HALF_JAR:
            bad.append(f"{key[0]} {key[1]}: {float(got):,.1f} sauce jars on {n[key]} orders against {float(want):,.1f}")
    return bad


def code_use(w: dict, reg: dict) -> dict[int, dict]:
    """By year: orders, first orders and each code's count, with the sauce jars of code and no-code one-time baskets."""
    jars = defaultdict(Fraction)
    for i, s, q, *_ in w["lines"]:
        jars[i] += Fraction(q * reg["msrp"].get(s, 0), reg["sauce"])
    out = {y: {"n": 0, "welcome": 0, "win_back": 0, "coded": [], "plain": []} for y in YEARS}
    for i, code, _e in w["codes"]:
        y, kind = w["orders"][i][:2]
        if kind == "one_time" and y in out:
            o = out[y]
            o["n"] += 1
            o["coded" if code else "plain"].append(float(jars[i]))
            for k, name in CODE_NAMES.items():
                o[k] += code == name
    return out


CODE_NAMES = {"welcome": "WELCOME15", "win_back": "COMEBACK10"}


def code_problems(w: dict, reg: dict) -> list[str]:
    bad, seen, listed = [], set(), defaultdict(int)
    for i, _s, _q, _p, total in w["lines"]:
        listed[i] += total
    rate = {CODE_NAMES[k]: reg["terms"][k] for k in CODE_NAMES}
    for i, code, email in w["codes"]:
        _y, kind, *_rest, off = w["orders"][i]
        if code is not None and (kind != "one_time" or code not in rate):
            bad.append(f"{i}: {code} on a {kind} order")
        elif code == CODE_NAMES["welcome"] and email in seen:
            bad.append(f"{i}: the welcome code on an order that is not the customer's first")
        elif kind == "one_time" and abs(off - rate.get(code, 0) * listed[i]) > (1 if code else 0):
            bad.append(f"{i}: {off} cents off {listed[i]} with {code}")
        seen.add(email)
    for y, o in code_use(w, reg).items():
        first = round(reg["first"][y] * o["n"])
        want = {"welcome": float(welcome_room(reg, y)) * first, "win_back": round(reg["terms"]["repeat_use"] * (o["n"] - first))}
        sizes = o["coded"] + o["plain"]
        if len(o["coded"]) < 2 or len(o["plain"]) < 2:
            bad.append(f"{y}: no code use to judge")
            continue
        # the dollars are fixed and who uses a code is drawn blind, so the count moves only with the baskets drawn
        room = CHANCE * statistics.stdev(sizes) / statistics.mean(sizes) * math.sqrt(len(o["coded"])) + 1
        if abs(o["welcome"] - want["welcome"]) > room:
            bad.append(f"{y}: {o['welcome']} welcome codes against {want['welcome']:,.0f} (room {room:,.0f})")
        if o["win_back"] != want["win_back"]:
            bad.append(f"{y}: {o['win_back']} win-back codes against {want['win_back']}")
        gap = statistics.mean(o["coded"]) - statistics.mean(o["plain"])
        se = statistics.stdev(sizes) * math.sqrt(1 / len(o["coded"]) + 1 / len(o["plain"]))
        if abs(gap) > CHANCE * se:
            bad.append(f"{y}: code baskets hold {gap:+.2f} sauce jars against the rest, {abs(gap) / se:.1f} standard errors")
    return bad


def box_problems(w: dict, reg: dict) -> list[str]:
    """Subscribe & Save is A8.16's 15% on every line, to the cent as the checkout rounds it."""
    off, rate = defaultdict(int), reg["terms"]["box"]
    for i, _s, _q, _p, total in w["lines"]:
        off[i] += total - math.floor(total * (1 - rate) + HALF_JAR)
    return [f"{i}: {o[6]} cents off against {off[i]}" for i, o in w["orders"].items() if o[1] == "subscription" and o[6] != off[i]]


def unit_problems(w: dict, reg: dict) -> list[str]:
    """Each size's units against its share of the year's list dollars, within the unit that rounding can move."""
    bad, rows = [], _rows(w, lambda o: o[0])
    for y in YEARS:
        listed = sum(q * reg["msrp"][s] for s, q in rows[y].items())
        want = {s: share * listed / reg["msrp"][s] for s, share in reg["shares"][y].items()}
        bad += [f"{y} {s}: {rows[y].get(s, 0)} units against {want.get(s, 0):,.1f}" for s in sorted(set(want) | set(rows[y]))
                if not rows[y].get(s) or abs(rows[y][s] - want.get(s, 0)) >= 1]
    return bad


def unit_gap(w: dict, reg: dict) -> dict[int, float]:
    """Real units over the ledger's `real_dtc`, less one. Disclosed: the ledger averages the wholesale list, not MSRP."""
    return {y: sum(q for q in r.values()) / reg["real"][y] - 1 for y, r in sorted(_rows(w, lambda o: o[0]).items()) if y in YEARS}
