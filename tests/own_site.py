"""The own site's orders against group 8 and Table D (ruled by the reviewer, 2026-12-19, for owner review). PYTEST_DONT_REWRITE

- dollars: `subtotal`, merchandise after the code and before shipping and tax, is A8.01's own-site dollars by year and
  order type, to the cent;
- identity: lines at list, less `discount_amount`, is `subtotal`; plus shipping and tax is `total`; on every order;
- price: every line sells at its product's MSRP (A3.18), so a discount is never hidden in a price;
- jars: an order type's quantities, each counted as 12 oz sauces by its size's MSRP over the sauce's, are A8.02's jars;
- units: each size's units are its share of the year's list dollars at its own MSRP, so a wrong size mix fails here.
Money is whole cents and jars are exact fractions. The targets come from the vendored registry, never from the seeder.
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction

YEARS = (2023, 2024, 2025)
KINDS = ("one_time", "subscription")
HALF_JAR = Fraction(1, 2)  # contract: not a registry value -- jars are whole, so half a jar a year is the room
ORDERS_SQL = """SELECT order_id, extract(year FROM created_at)::int, CASE WHEN subscription_id IS NULL THEN 'one_time'
    ELSE 'subscription' END, subtotal, shipping_cost, total_tax, total, discount_amount FROM raw.shopify_orders"""
LINES_SQL = "SELECT order_id, sku, quantity, unit_price, line_total FROM raw.shopify_order_lines"


def whole(x) -> int:
    c = Fraction(str(x)) * 100
    assert c.denominator == 1, f"{x} is not whole cents"
    return int(c)


def read(query) -> dict:
    """orders: {id: (year, kind, subtotal, shipping, tax, total, discount)}; lines: [(id, sku, quantity, price, total)]."""
    return {"orders": {i: (y, k, *map(whole, money)) for i, y, k, *money in query(ORDERS_SQL)},
            "lines": [(i, s, q, whole(p), whole(v)) for i, s, q, p, v in query(LINES_SQL)]}


def registry(bundle, products) -> dict:
    """products: seed_config.ALL_SKUS, whose order is the real-units fixture's slot order."""
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    msrp = {p["sku"]: whole(p["msrp"]) for p in products}
    shares = [defaultdict(float) for _ in YEARS]
    for key, w in g9("REAL_UNITS")["amazon_slots"].items():      # the catalogue's flat dollar shares, by year and slot
        t, slot = key.split("|")
        to = ([p["sku"] for p in products if p["mode"] == slot.removeprefix("launch_")] if slot.startswith("launch_")
              else [products[int(slot)]["sku"]])
        for s in to:
            shares[int(t)][s] += w / len(to)
    sub = [Fraction(str(x)) for x in g9("SS_SHARE")]
    site = [Fraction(str(g9("own_site_dollars")(t))) * 100 for t in range(len(YEARS))]
    jars = {"one_time": Fraction(str(g9("AOV")["one_time"])) / Fraction(str(g9("JAR_ONE_TIME"))),
            "subscription": Fraction(str(g9("AOV")["subscription"])) / Fraction(str(g9("JAR_SS")))}
    sauce, = {msrp[p["sku"]] for p in products if (p["kind"], p["size_index"]) == ("sauce", 0)}
    return {"msrp": msrp, "sauce": sauce, "shares": dict(zip(YEARS, shares)), "jars": jars,
            "dollars": {(y, k): site[t] * (sub[t] if k == "subscription" else 1 - sub[t])
                        for t, y in enumerate(YEARS) for k in KINDS},
            "real": {y: g9("real_dtc")(t) for t, y in enumerate(YEARS)}}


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
        got, want = sauce_units(reg, rows[key].items()), n[key] * reg["jars"][key[1]]
        if not n[key] or abs(got - want) > HALF_JAR:
            bad.append(f"{key[0]} {key[1]}: {float(got):,.1f} sauce jars on {n[key]} orders against {float(want):,.1f}")
    return bad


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
