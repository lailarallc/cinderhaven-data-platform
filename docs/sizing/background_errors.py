"""U11 slice 5: what over-ship and the other background errors come to in a year, off the registry's rates. Offline.

    python docs/sizing/background_errors.py                   under a minute; prints only

Everything here is an expectation: a registered rate times a count or a size of the orders in the offline world. No error is
drawn, no database is opened and nothing comes from truth. The world is tests/po_world.py's: the purchase orders the seeders place
on made-up sales, seed 0, after their revisions and the plant's stockouts, and the small accounts' beside them. A5.02's order
counts, A5.37's lines and A1.01's dollars hold there; which size is on which order does not, so the units a wrong case pack makes
are an estimate. Retailers ship 42%, 29% and 9% more lines here than on main's seed 0, so the counts that read them are given on
both. Split shipments (A5.13) are not written yet, so shipments run up to 5% low.

Nothing here picks a reading. A5.13's "other 10%" has no size in any row, so it is shown as nothing and as one more case.
"""
import contextlib
import io
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation"), str(ROOT / "docs" / "sizing")]
import a622_feasibility as f
import realism_bundle
import seed_plant_stockouts
import seed_small_accounts
import yaml
from seed_config import ALL_PRODUCTS, WINDOW_END
from seed_costing import cost_path
from seed_error_injection import A619_FACTOR, A619_KEYED_QUANTITY
from seed_ladder import CENTS, MILLION
from seed_po_revisions import PACK

N, YEARS = f.N, f.YEARS
B = realism_bundle.load()
g9 = lambda n: B.constant("group9_ledger", n)   # noqa: E731
g10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
#: rates and mixes no vendored constant holds: (values, row, the row's own words). checked() finds the words
ROWS = {"over-ship": ((0.3, 0.4, 0.5), "A5.13", "Over-ship: 0.3% -> 0.5% of lines (R7: +1 case keying 60%, cases-as-eaches x12 30%, other 10%)"),
        "mix": ((0.60, 0.30, 0.10), "A5.13", "+1 case keying 60%, cases-as-eaches x12 30%, other 10%"),
        "receipts over": (0.025 * 0.15, "A6.21", "over-ship 15%"),
        "keyed UOM": (0.03, "A6.02", "0.4 / 3.0"),
        "keyed quantity": (0.004, "A6.02", "0.4 / 3.0"),
        "written off": ((0.3, 0.35, 0.4), "A6.11", "inventory written off to error 0.3 -> 0.4"),
        "855": (0.02, "A5.19", "2% keying"),
        "carrier late": (0.04, "A6.04", "carrier-caused late 4%"),
        "lost POD": (0.05, "A6.04", "lost POD 5%"),
        "retailer PO keying": (0.01, "A6.04", "PO keying 1% of manual POs")}
#: A6.19: the units a mistyped quantity adds, over the quantity meant: x10 at 55% and x2 at 25%, upward; +/-1 nets to nothing
MISTYPED = sum(p * (A619_FACTOR.get(k, 1) - 1) for k, p in A619_KEYED_QUANTITY.items()) / sum(A619_KEYED_QUANTITY.values())
FIXED = 12                                       # A5.13's printed factor; A6.19 says the size's own pack
#: A1.01's gate on the mean of 30 seeds, $M, and the mean it read (spec u10-close-table line 4, platform run 51170360148)
GATE_TOP, BUILT = (29.388, 36.703, 42.200), (29.178, 36.595, 42.008)
#: the estimate this checks (owner queue 20261222-1930, correction 4), $M
EARLIER = (0.09, 0.15, 0.22)


def row(name, v, fmt=",.1f") -> None:
    print(f"  {name:<82}" + "".join(f"{format(x, fmt):>11}" for x in v))


def checked() -> None:
    rows = {r["anchor_id"]: " ".join(str(r["value"]).split()) for r in
            yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))}
    if gone := [f"{a} no longer says {words!r}" for _, a, words in ROWS.values() if words not in rows[a]]:
        raise SystemExit("; ".join(gone))


def orders() -> list[tuple]:
    """[(account, retailer?, distributor?, Order)], every wholesale PO placed in the window."""
    out = [(a, r, not r, o) for a, r, o in f.placed()]
    with contextlib.redirect_stdout(io.StringIO()):
        out += [("small", False, False, o) for _, _, o in seed_small_accounts.standing_pos(B)[2]]
    return [x for x in out if x[3].day.year in YEARS]


def lines(world) -> tuple[list[tuple], list[float]]:
    """[(year index, account, units shipped, pack, unit price $, unit cost $)] for each line shipped; and units first ordered."""
    cost, path = {p["sku"]: float(p["cogs_per_unit"]) for p in ALL_PRODUCTS}, cost_path(B)
    out, asked = [], [0] * N
    for account, _, _, o in world:
        t = o.day.year - YEARS[0]
        asked[t] += sum(ln.original for ln in o.lines)
        if o.cancel or o.ship > WINDOW_END:
            continue
        out += [(t, account, ln.current, PACK[ln.sku], ln.price / CENTS, cost[ln.sku] * path[t]) for ln in o.lines
                if not ln.cancelled and ln.current > 0 and not seed_plant_stockouts.out(ln.sku, o.day)]
    return out, asked


def main() -> None:
    checked()
    r, world = f.checked(), orders()
    sent, asked = lines(world)
    total = lambda what, only=lambda x: True: [sum(what(x) for x in sent if x[0] == t and only(x)) for t in range(N)]  # noqa: E731
    rate, (case, times, other) = [x / 100 for x in ROWS["over-ship"][0]], ROWS["mix"][0]
    edi = lambda a, t: a in f.EDI or a == f.EDI_FROM_Y3 and t == N - 1  # noqa: E731
    big = lambda x: x[1] != "small"  # noqa: E731
    print(f"{'':<84}" + "".join(f"{y:>11}" for y in YEARS))
    print("THE WORLD")
    n, units, dollars = total(lambda x: 1), total(lambda x: x[2]), total(lambda x: x[2] * x[4])
    n_big = total(lambda x: 1, big)
    row("lines shipped, every wholesale account", n, ",.0f")
    row("  of them retailers' and distributors'", n_big, ",.0f")
    row("units first ordered", asked, ",.0f")
    row("wholesale shipped, $M", [x / MILLION for x in dollars], ",.3f")

    print("\n1. OVER-SHIP: A5.13's rate is of LINES, A5.12's of UNITS")
    row("A5.13: lines over-shipped, all wholesale", [a * b for a, b in zip(n, rate)])
    row("  the retailers' and distributors'", [a * b for a, b in zip(n_big, rate)])
    want = [a * b for a, b in zip(asked, rate)]
    row("A5.12: extra units, at the same rate of units first ordered", want, ",.0f")
    extra = {"60% one case, 30% own case pack, other nothing": lambda x: case * x[3] + times * x[2] * (x[3] - 1),
             "the same, other as one more case": lambda x: (case + other) * x[3] + times * x[2] * (x[3] - 1),
             "the same, other as A6.19's mistyped quantity": lambda x: case * x[3] + times * x[2] * (x[3] - 1) + other * MISTYPED * x[2],
             "60% one case, 30% a fixed 12, other nothing": lambda x: case * x[3] + times * x[2] * (FIXED - 1),
             "the one-case part alone": lambda x: case * x[3],
             "every over-shipped line by one case": lambda x: x[3]}
    size = {}
    for what, fn in extra.items():
        u = [a * b for a, b in zip(total(fn), rate)]
        d = [a * b for a, b in zip(total(lambda x, fn=fn: fn(x) * x[4]), rate)]
        c = [a * b for a, b in zip(total(lambda x, fn=fn: fn(x) * x[5]), rate)]
        size[what] = d
        print(f"  {what}")
        row("    extra units a year", u, ",.0f")
        row("    as % of units first ordered", [100 * a / b for a, b in zip(u, asked)], ",.3f")
        row("    at the invoice price, $M", [x / MILLION for x in d], ",.4f")
        row("    at cost, $M", [x / MILLION for x in c], ",.4f")
        row("    A5.12's perceived short-ship, rr + cr + ff - os - ri, with it, %", [
            y["rr"] + y["cr"] + y["ff"] - 100 * u[t] / asked[t] - float(y["ri"]) for t, y in ((0, g10("A512_Y1")), (N - 1, g10("A512_Y3")))], ",.2f")
    first = next(iter(extra.values()))
    for whose, only in (("every hand-keyed line, small accounts too", lambda x: not edi(x[1], x[0])),
                        ("the partners' hand-keyed lines", lambda x: big(x) and not edi(x[1], x[0]))):
        on, k = total(lambda x: 1, only), [a * b for a, b in zip(n, rate)]
        d = [a / b * c for a, b, c in zip(total(lambda x: first(x) * x[4], only), on, k)]
        size[f"the first mix, all on {whose}"] = d
        print(f"  the same count of lines, first mix, all on {whose}")
        row("    of those lines, % over-shipped", [100 * a / b for a, b in zip(k, on)], ",.2f")
        row("    as % of units first ordered", [100 * a / b * c / e for a, b, c, e in zip(total(first, only), on, k, asked)], ",.3f")
        row("    at the invoice price, $M", [x / MILLION for x in d], ",.4f")
        row("    at cost, $M", [a / b * c / MILLION for a, b, c in zip(total(lambda x: first(x) * x[5], only), on, k)], ",.4f")
    row("lines that would give A5.12's units at A5.13's mix, % of lines", [100 * w / x for w, x in zip(want, total(first))], ",.3f")
    row("extra units a line needs for both rows to hold", [w / (a * b) for w, a, b in zip(want, n, rate)], ",.0f")
    row("  the mean line shipped, units", [a / b for a, b in zip(units, n)], ",.0f")
    by_size = [sorted(x[2] * (x[3] - 1) * x[4] for x in sent if x[0] == t) for t in range(N)]
    row("one own-pack slip, extra $ at the invoice price: median", [v[len(v) // 2] for v in by_size], ",.0f")
    row("  mean", [sum(v) / len(v) for v in by_size], ",.0f")
    row("  one in a hundred is above", [v[len(v) * 99 // 100] for v in by_size], ",.0f")
    row("  largest", [v[-1] for v in by_size], ",.0f")
    row("one year's spread from the draw alone, own pack, $M (one sd)", [
        math.sqrt(times * rate[t] * sum(v * v for v in by_size[t])) / MILLION for t in range(N)], ",.3f")

    print("\n   WHO PAYS FOR THE EXTRA UNITS")
    room = [a - b for a, b in zip(GATE_TOP, BUILT)]
    row("A1.01's gate: its top less the 30-seed mean, $M", room, ",.3f")
    row("the earlier estimate of billing them, $M", EARLIER, ",.3f")
    row("A5.12's rate of units, at the mean invoice price of what ships, $M", [
        w * d / u / MILLION for w, d, u in zip(want, dollars, units)], ",.3f")
    print("  billing them, less that room, $M (+ is past the gate's top)")
    for what, d in size.items():
        row(f"  {what}", [x / MILLION - y for x, y in zip(d, room)], "+,.3f")
    cost = total(lambda x: x[2] * x[5])
    row("not billing them: A5.12's rate of units, at the mean cost of what ships, $M", [
        w * d / u / MILLION for w, d, u in zip(want, cost, units)], ",.3f")
    row("A6.11's inventory written off to error, 0.3 -> 0.4% of gross, $M", [
        a * p / 100 for a, p in zip(g9("GROSS"), ROWS["written off"][0])], ",.3f")
    pool = [a * b * g10("A405_SHARE")["overage"] / 100 * MILLION for a, b in zip(g9("GROSS"), g9("OPDED"))]
    weights = g10("A432_WEIGHTS")["overage"]
    for b, whose in ((1, "taken wrongly"), (2, "Cinderhaven's"), (3, "structural")):
        d = [p * weights[b - 1] / 100 for p in pool]
        row(f"A4.05's overage, bucket {b}, {whose}, $", d, ",.0f")
        row("  deductions at A10.17's mean", [x / g10("A1017_MEAN")["overage"] for x in d], ",.0f")
    need = [p * weights[1] / 100 / g10("A1017_MEAN")["overage"] for p in pool]
    row("bucket 2's deductions for each over-shipped retailer or distributor line (over 1: too few)", [
        a / (b * c) for a, b, c in zip(need, n_big, rate)], ",.2f")
    kept = lambda what: f.SEED0[what]  # noqa: E731
    built = [a + b for a, b in zip(kept("retailer lines"), kept("distributor lines"))]
    row("  the same on main's seed 0 lines", [a / (b * c) for a, b, c in zip(need, built, rate)], ",.2f")

    count = {k: [0] * N for k in ("shipments", "retailer shipments", "distributor shipments", "EDI shipments", "POs", "EDI POs",
                                  "manual POs, partners", "manual POs, small", "late")}
    for account, retail, dist, o in world:
        t = o.day.year - YEARS[0]
        count["POs"][t] += retail or dist
        count["EDI POs"][t] += edi(account, t)
        count["manual POs, partners"][t] += (retail or dist) and not edi(account, t)
        count["manual POs, small"][t] += account == "small"
        if o.cancel or o.ship > WINDOW_END:
            continue
        for k, yes in (("shipments", True), ("retailer shipments", retail), ("distributor shipments", dist),
                       ("EDI shipments", edi(account, t)), ("late", o.late > 0)):
            count[k][t] += yes
    of = lambda k, p: [x * p for x in count[k]]  # noqa: E731
    at_retail = total(lambda x: 1, lambda x: big(x) and x[1] not in ("UNFI", "KeHE", "DPI"))
    at_dist = total(lambda x: 1, lambda x: x[1] in ("UNFI", "KeHE", "DPI"))
    print("\n   A6.21: 15% OF THE 2.5% OF RECEIPTS THAT DIFFER ARE OVER")
    over = ROWS["receipts over"][0]
    row("of retailer receipt lines", [x * over for x in at_retail])
    row("of retailer shipments", of("retailer shipments", over))
    row("A5.13 on the same retailer lines", [a * b for a, b in zip(at_retail, rate)])
    row("the two on main's seed 0 retailer lines: A6.21", [x * over for x in kept("retailer lines")])
    row("  A5.13", [a * b for a, b in zip(kept("retailer lines"), rate)])

    print("\n2. THE OTHER STREAMS: EXPECTED EVENTS A YEAR")
    keyed = total(lambda x: 1, lambda x: big(x) and not edi(x[1], x[0]))
    small = total(lambda x: 1, lambda x: not big(x))
    uom, slip = ROWS["keyed UOM"][0], ROWS["keyed quantity"][0]
    row("hand-keyed lines, retailers and distributors", keyed, ",.0f")
    row("hand-keyed lines, small accounts", small, ",.0f")
    row("  A6.02: units confused, 3% of the partners' keyed lines", [x * uom for x in keyed])
    row("  A6.02: units confused, small accounts'", [x * uom for x in small])
    row("  A6.02: quantity mistyped, 0.4%, partners'", [x * slip for x in keyed])
    row("  A6.02: quantity mistyped, small accounts'", [x * slip for x in small])
    row("  A5.13: its own-pack share of lines, all wholesale", [a * b * times for a, b in zip(n, rate)])
    hand = lambda x: not edi(x[1], x[0])  # noqa: E731
    row("  $M at the invoice price if every confused keyed line shipped", [
        uom * x / MILLION for x in total(lambda x: x[2] * (x[3] - 1) * x[4], hand)], ",.3f")
    row("  $M if every mistyped keyed quantity shipped", [slip * MISTYPED * x / MILLION for x in total(lambda x: x[2] * x[4], hand)], ",.3f")
    row("acknowledgments keyed wrong, 2% of every partner's POs", of("POs", ROWS["855"][0]))
    row("  of EDI partners' POs", of("EDI POs", ROWS["855"][0]))
    row("ship-notice errors, 6% of EDI partners' shipments (the ruled unit)", of("EDI shipments", r["ASN"]))
    row("  of every retailer's shipments (what the world draws today)", of("retailer shipments", r["ASN"]))
    seen = [a + b for a, b in zip(kept("ship notice missing"), kept("ship notice late"))]
    row("  main's seed 0, late or never sent", seen, ",.0f")
    row("retailer miscounts, 1.0% of retailer receipt lines", [x * r["miscount"] for x in at_retail])
    row("  main's seed 0", kept("receipt lines: miscount"), ",.0f")
    row("distributor receipt discrepancies, 1.5% of their lines", [x * r["distributor receipt"] for x in at_dist])
    row("the two on main's seed 0 lines: retailers 1.0%", [x * r["miscount"] for x in kept("retailer lines")])
    row("  distributors 1.5%", [x * r["distributor receipt"] for x in kept("distributor lines")])
    row("carrier damage, 0.8% of retailer shipments", of("retailer shipments", r["damage"]))
    row("  of distributor shipments", of("distributor shipments", r["damage"]))
    row("  main's seed 0, retailer receipt lines", kept("receipt lines: carrier damage"), ",.0f")
    row("quality rejections, no row; main's seed 0", kept("receipt lines: quality rejection"), ",.0f")
    row("proof of delivery lost, 5% of partners' and small accounts' shipments", of("shipments", ROWS["lost POD"][0]))
    row("carrier-caused late, 4% of shipments", of("shipments", ROWS["carrier late"][0]))
    row("  or 30% of the late ones", of("late", 0.30))
    row("retailer PO keying, 1% of the partners' manual POs", of("manual POs, partners", ROWS["retailer PO keying"][0]))
    row("  of small accounts' POs", of("manual POs, small", ROWS["retailer PO keying"][0]))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
