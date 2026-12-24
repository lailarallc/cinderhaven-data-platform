"""U11 slice 1: can A6.22's solve reach the dollars deduction buckets 1 and 2 must carry (A4.01, A4.05, A4.32)? Offline.

    python docs/sizing/a622_feasibility.py                    counts the events on the offline world (about a minute)
    python docs/sizing/a622_feasibility.py --save FILE        and keeps the counts
    python docs/sizing/a622_feasibility.py --counts FILE      reads them instead: seed 0's built counts go in here later

By type, bucket and window year: the dollars and deductions needed, the trigger events, the solved P, its allowed range, whether
it is inside, and the dollars it misses its range by. The definitions are the reviewer's (owner queue 20261222-2300, for owner
review; DECISIONS 2026-12-22): ROW is the ruled reading, NO a refused one, shown so its result is on record. OPEN waits for the
owner, and nothing here chooses it: what prices a late deduction, the rate of the retailer's stale price file, and the rate of
lines keyed at the wrong price tier. Nothing here picks a reading, widens the bound or moves a rate.

Who is in the pool (owner queue 20261223-0015). A4.01's rate is on gross invoiced of every channel, A1.03's whole ladder. The
retailers and the distributors carry all of it, so P is that pool over their events; small accounts, own site and Amazon carry
none and are not counted here.

A standing setup defect counts from its setup's day. Inside the window that is the first order. Before it, the registry dates
only 2022's launches at their launch accounts (the pinned trial's listings). The other 36 sizes have no date (A7.24: "at least
one pre-window quarter"), so their surviving defects are NOT counted and label/ASN's events are a floor.

The offline world is tests/po_world.py's: the purchase orders the seeders place on made-up sales, seed 0. A5.02's order counts
and A5.37's lines hold there; which size is on which order does not. No database, nothing from truth. Split shipments (A5.13,
8% of POs at some accounts) are not written yet, so shipments run up to 5% low. That world stocks no launch, so each launch is
counted at a ceiling: on every PO of the four accounts that order most often (A7.09 authorizes it at two to four).
So the lines under a new setup's error, 262 / 482 / 701, are a CEILING. data_defect_count.py reads the shelf log and expects
154 / 400 / 432 from the same setups. 2022's launches go the other way: made-up shelves spread an account's lines over every
size, so 10 / 6 / 4 here is low; on the sizes each account carries they are 48 / 23 / 17.

SEED0 is what main draws at seed 0 today, before U11 adds A6.04's errors: neither A6.04's rates nor a ceiling.
"""
import argparse
import contextlib
import io
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation")]
import po_world
import pytest
import realism_bundle
import seed_distributor
import seed_plant_stockouts
import seed_retailer
import yaml
from deduction_solve import BOUND, CINDERHAVEN_CAUSED, HELD, RETAILER_ERROR, TRIGGERS, high, low, needed, solved
from seed_config import A622_START, ALL_SKUS, LAUNCH_SKUS, WINDOW_END, WINDOW_START, quarter_start
from seed_ladder import CENTS, MILLION, SHARE_ACCOUNT
from seed_po_revisions import CINDERHAVEN

N = 3
YEARS = [WINDOW_START.year + t for t in range(N)]
AUTO = ("Walmart", "Kroger")                       # A6.22's auto-deduct retailers
EDI = ("Walmart", "Kroger", "UNFI", "KeHE", "DPI")  # A6.03: on EDI in every year; Costco from y3
EDI_FROM_Y3 = "Costco"
#: registered rates no vendored constant holds: (rate, row, the row's words). checked() finds the words in the vendored row
RATES = {"damage": (0.008, "A6.04", "damage 0.8% of shipments"),
         "miscount": (0.010, "A6.04", "receiving miscount 1.0% of receipts"),
         "distributor receipt": (0.015, "A6.04", "receipt discrepancy 1.5% of distributor receipts"),
         "in error": (0.25, "A6.04", "deduction taken in error 25% of deductions by count"),
         "any receipt": (0.025, "A6.21", "2.5% of receipts differ from the ASN/shipped quantity"),
         "ASN": (0.06, "A5.19", "ASN (856) error rate 6% of shipments"),
         "810": (0.03, "A5.19", "810 rejection 3% (price or quantity mismatch"),
         "price entry": (0.02, "A6.04", "price-file entry 2% of SKU-quarters"),
         "misprint": (0.005, "A6.04", "label misprint 0.5% of lots"),
         "setup": (0.25, "A6.01", "25% of new SKU x partner setups go live with >=1 wrong or missing attribute"),
         "label classes": (0.10, "A2.14", "missing hierarchy level 8%, check-digit 2%"),
         "all classes": (0.225, "A2.14", "held near 20-25%"),
         "short of any receipt": (0.45, "A6.21", "genuine short 45%"),
         "lift": (1.4, "A6.22", "Auto-deduct lift (Walmart, Kroger vs manual AP) x1.4")}
MEDIAN_DAYS, PAST_A_YEAR = 90, 0.20                # A6.01
QUARTER = timedelta(days=91)
#: A6.26: label/ASN's bucket-2 dollars a control could have caught, EDI reconciliation and item setup
LABEL_SPLIT = (60, 40)
PRICING = ("pricing_error", CINDERHAVEN_CAUSED)     # its two events have no registered rate: OPEN
#: bucket-2 parts whose event a row names, but that A6.22 gives no starting value
LATER = {("spoilage_shortdated", CINDERHAVEN_CAUSED): "lot expiry, slice 6b", ("overage", CINDERHAVEN_CAUSED): "A5.13's over-ship line"}
MOST_POS = ("Walmart", "UNFI", "KeHE", "Kroger")
#: seed 0's built world on main 8942fb1, raw tables only, by year. No count of distributor shipments, late POs or EDI came with it
SEED0 = {"retailer POs": [754, 962, 1258], "retailer PO lines": [4752, 6389, 8621], "retailer shipments": [727, 950, 1227],
         "ship notice missing": [30, 28, 55], "ship notice late": [16, 23, 29], "retailer lines": [4537, 6279, 8447],
         "retailer short lines": [112, 225, 411], "retailer shipments with a short": [103, 200, 371],
         "receipt lines: carrier damage": [15, 13, 16], "receipt lines: quality rejection": [4, 5, 8],
         "receipt lines: miscount": [5, 12, 16],
         "distributor POs": [494, 520, 520], "distributor PO lines": [7395, 7838, 7548], "distributor lines": [7179, 7679, 7564],
         "distributor short lines": [210, 324, 406], "distributor shipments with a short": [156, 233, 255]}


def checked() -> dict[str, float]:
    """RATES' values, each one's words found in its vendored row."""
    rows = {r["anchor_id"]: " ".join(str(r["value"]).split()) for r in
            yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))}
    want = [(row, words) for _, row, words in RATES.values()]
    want.append(("A6.01", f"median {MEDIAN_DAYS} days, {PAST_A_YEAR:.0%} of defects persist beyond 12 months"))
    want.append(("A6.26", "label/ASN edi {} / item_setup {}".format(*LABEL_SPLIT)))
    if gone := [f"{row} no longer says {words!r}" for row, words in want if words not in rows[row]]:
        raise SystemExit("; ".join(gone))
    return {k: v[0] for k, v in RATES.items()}


def still_wrong(days: int) -> float:
    """A6.01: the share of launch defects not corrected after `days`, log-normal through its two printed points."""
    if days <= 0:
        return 1.0
    n = NormalDist()
    return 1 - n.cdf(math.log(days / MEDIAN_DAYS) / (math.log(365 / MEDIAN_DAYS) / n.inv_cdf(1 - PAST_A_YEAR)))


def set_up_before(b) -> dict[tuple[str, str], tuple[date, date]]:
    """{(account, size): (the day it was set up, its first day off that shelf)}: the setups made before the window whose day the
    registry gives, 2022's launches at their launch accounts, from the pinned trial."""
    trial = b.trial()
    name = {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    return {(chain, name[x["id"]]): (quarter_start(q), date.max if gone is None else quarter_start(gone))
            for x in trial["listings"] if x["id"] in name for chain, q, gone, _why in x["listings"] if q < 0 and gone != q}


@cache
def placed() -> list[tuple]:
    """[(account, retailer?, seed_po_revisions.Order)], every retailer's and distributor's PO after its revisions; the plant's
    calendar settled."""
    patch = pytest.MonkeyPatch()
    for m in (seed_retailer, seed_distributor):
        patch.setattr(m, "wholesale_orders", lambda _cur, accounts, price: po_world.plans(accounts, price))
    with contextlib.redirect_stdout(io.StringIO()):
        verdicts = po_world.settle(patch)
        out = [(SHARE_ACCOUNT[a], True, o) for a, o in seed_retailer.standing_pos(None, seed_retailer.stale_cells())]
        out += [(SHARE_ACCOUNT[a], False, o) for a, o in seed_distributor.standing_pos(None)]
    assert verdicts
    return out


def counts(r: dict[str, float], b) -> dict[str, list[float]]:
    """{what: count by window year} by the PO's year, for what shipped inside the window."""
    pos, first, before = placed(), {}, set_up_before(b)
    for account, _, o in sorted(pos, key=lambda x: x[2].day):
        for ln in o.lines:
            first.setdefault((account, ln.sku), o.day)
    c = defaultdict(Counter)
    for account, retail, o in pos:
        t = o.day.year - YEARS[0]
        if t not in range(N):
            continue
        c["POs placed"][t] += 1
        c["retailer POs"][t] += retail
        if o.cancel or o.ship > WINDOW_END:
            continue
        live = [ln for ln in o.lines if not ln.cancelled]
        short = [ln for ln in live if seed_plant_stockouts.out(ln.sku, o.day)]
        sent = len(live) - len(short)
        edi = account in EDI or account == EDI_FROM_Y3 and t == N - 1
        cut = {id(x.line) for x in o.rows if x.who == CINDERHAVEN and x.kind in ("cut", "cancel_line")}
        for what, k in (("shipments", 1), ("lines", sent), ("EDI shipments", edi), ("EDI lines", sent * edi),
                        ("retailer shipments", retail), ("retailer lines", sent * retail),
                        ("distributor lines", sent * (not retail)),
                        ("retailer short lines", len(short) * retail), ("retailer shipments with a short", retail and bool(short)),
                        ("hand-keyed lines", sent * (not edi)),
                        ("short lines", len(short)), ("short lines, auto-deduct", len(short) * (account in AUTO)),
                        ("short or cut lines", len({id(ln) for ln in short} | cut)), ("shipments with a short", bool(short)),
                        ("late", o.late > 0), ("late, auto-deduct", o.late > 0 and account in AUTO),
                        ("shipments with a label-class SKU", 1 - (1 - r["label classes"]) ** sent)):
            c[what][t] += k
        for ln in live:
            went_live = first[account, ln.sku]
            if ln in short:
                continue
            if (account, ln.sku) in before:
                day, off = before[account, ln.sku]
                c["lines of a defective 2022 launch setup"][t] += r["setup"] * still_wrong((o.day - day).days) * (o.day < off)
            elif went_live > WINDOW_START + QUARTER:          # set up inside the window
                c["lines of a defective new setup"][t] += r["setup"] * still_wrong((o.day - went_live).days)
        if account in MOST_POS:
            for p in LAUNCH_SKUS:
                if p["available_from"] <= o.day:
                    c["lines of a defective new setup"][t] += r["setup"] * still_wrong((o.day - p["available_from"]).days)
    return {k: [round(float(v[t]), 2) for t in range(N)] for k, v in c.items()}


def readings(n: dict[str, list[float]], r: dict[str, float]) -> list[tuple]:
    """[(type, bucket, reading, mark, why, {trigger: events by year})]. One ROW reading a type, the last one listed; pricing has none."""
    of = lambda what, rate: [x * r[rate] for x in n.get(what, [0] * N)]  # noqa: E731
    plus = lambda *xs: [sum(x) for x in zip(*xs)]  # noqa: E731
    asn, misprint = of("EDI shipments", "ASN"), of("lines", "misprint")
    invoices, entry = of("EDI shipments", "810"), of("lines", "price entry")
    label = lambda *faults: {"asn_error": asn, "label_fault": plus(misprint, *faults)}  # noqa: E731
    late, damaged = ("late_otif", 2), ("damaged_unsaleables", 2)
    miscount, fault, price = ("receiving_miscount", 1), ("label_pallet_asn", 2), PRICING
    at_retail = of("retailer lines", "miscount")
    return [
        (*late, "late at any account", "NO", "A6.22 gives no starting value for the others", {"late_shipment": n["late"]}),
        (*late, "late at Walmart and Kroger, at A10.17's mean", "ROW", "A6.22: 'late shipment, auto-deduct retailer'. Its price is OPEN, below",
         {"late_shipment": n["late, auto-deduct"]}),
        (*damaged, "0.8% of shipment lines", "NO", "A6.04 says shipments", {"unsaleable_at_receipt": of("lines", "damage")}),
        (*damaged, "0.8% of shipments", "ROW", "A6.04: 'damage 0.8% of shipments'", {"unsaleable_at_receipt": of("shipments", "damage")}),
        (*miscount, "1.0% of receipts, one a shipment", "NO", "overruled: a discrepancy exists on a line",
         {"miscount": of("retailer shipments", "miscount")}),
        (*miscount, "2.5% of every receipt line", "NO", "A6.21 gives 45% of these to shorts and 15% to over-ship",
         {"miscount": of("lines", "any receipt")}),
        (*miscount, "1.0% of retailer receipt lines", "PART", "the ruled unit, retailers alone", {"miscount": at_retail}),
        (*miscount, "and 1.5% of distributor shipment lines", "ROW", "A6.04's distributor pair, bucket 1 by A4.02; the thinnest: no row names its type",
         {"miscount": plus(at_retail, of("distributor lines", "distributor receipt"))}),
        (*fault, "standing label defects, each line", "NO", "refused: A2.14's standing defects are not a second trigger",
         label(of("lines", "label classes"))),
        (*fault, "the same, once a shipment", "NO", "refused with it", label(n["shipments with a label-class SKU"])),
        (*fault, "every defective SKU, each line", "NO", "refused with it", label(of("lines", "all classes"))),
        (*fault, "856 errors by line", "NO", "A5.19 says shipments", {"asn_error": of("EDI lines", "ASN"), "label_fault": misprint}),
        (*fault, "856 errors, misprinted lots, uncorrected setups", "ROW", "A5.19 by EDI shipment; A6.04 'of lots', as the lines from them; A6.01 a line shipped",
         label(n["lines of a defective new setup"], n["lines of a defective 2022 launch setup"])),
        (*price, "3% of invoices sent", "NO", "A5.20's EDI documents are Phase 4: no trigger in the window", {"price_mismatch": invoices}),
        (*price, "lines at a mis-entered price", "NO", "no row says which overbill, and an underbilling draws no deduction", {"price_mismatch": entry})]


def side_by_side(b, n, r) -> None:
    """The registry's volumes and rates, the offline world's counts and seed 0's."""
    g10 = lambda k: b.constant("group10_floors", k)  # noqa: E731
    per = lambda names, lines: [sum(g10("POS")[a][t] * (g10("A537_LINES")[a] if lines else 1) for a in names) for t in range(N)]  # noqa: E731
    shops, dists = g10("A110_RETAILERS"), g10("A110_DISTRIBUTORS")
    sent = {k: [x * v / 100 for x in per(shops, False)] for k, v in zip(("ship notice late", "ship notice missing"), g10("A434_ASN"))}
    registry = {"retailer POs": per(shops, False), "retailer PO lines": per(shops, True), "retailer shipments": per(shops, False), **sent,
                "receipt lines: miscount": [x * r["miscount"] for x in per(shops, True)],
                "receipt lines: carrier damage": [x * r["damage"] for x in per(shops, False)],
                "distributor POs": per(dists, False), "distributor PO lines": per(dists, True)}
    print("\nREGISTRY RATES | OFFLINE WORLD | SEED 0, MAIN 8942fb1, 2023 / 2024 / 2025 each. Carrier damage is A6.04's, by shipment. Seed 0 is"
          "\nwhat main draws before U11 adds A6.04's errors: not A6.04's rates, and no ceiling")
    cell = lambda v: " / ".join(f"{x:,.0f}" for x in v) if v else "-"  # noqa: E731
    for k, v in SEED0.items():
        print(f"  {k:<36}{cell(registry.get(k)):>24} |{cell(n.get(k)):>24} |{cell(v):>24}")


def at_seed0(n: dict[str, list[float]]) -> dict[str, list[float]]:
    """The offline counts at seed 0's volumes: line counts by its shipment lines, the rest by its retailer shipments and
    distributor POs, each channel's own where the count is one channel's."""
    def volume(world, lines, only):
        parts = {"retailer": world["retailer lines" if lines else "retailer shipments"],
                 "distributor": world["distributor lines" if lines else "distributor POs"]}
        return parts[only] if only else [sum(x) for x in zip(*parts.values())]
    here = dict(n, **{"distributor POs": [p - q for p, q in zip(n["POs placed"], n["retailer POs"])]})
    out = {}
    for k, v in n.items():
        only = next((c for c in ("retailer", "distributor") if k.startswith(c)), None)
        out[k] = [x * a / h for x, a, h in zip(v, volume(SEED0, "line" in k, only), volume(here, "line" in k, only))]
    return out


def show(p: dict) -> str:
    """The solved values, each with * when it is outside its bound."""
    return "/".join(f"{x:.2f}{'' if low(k) <= x <= high(k) else '*'}" for k, x in p.items()) or "-"


def reach(events: dict, by, mean: float) -> float:
    """The dollars a part's events carry with every probability at `by`, high() or low()."""
    return sum(c * by(k) for k, c in events.items()) * mean


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("--counts", type=Path)
    ask.add_argument("--save", type=Path)
    args = ask.parse_args()
    b, r = realism_bundle.load(), checked()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    n = json.loads(args.counts.read_text(encoding="utf-8")) if args.counts else counts(r, b)
    if args.save:
        args.save.write_text(json.dumps(n, indent=1) + "\n", encoding="utf-8", newline="\n")
    invoiced = [v * MILLION for v in g10("GROSS")]
    wholesale = [g10("wholesale")(t) * MILLION for t in range(N)]
    carriers = [v * (1 - g10("SHARE")["small"][t]) for t, v in enumerate(wholesale)]
    row = lambda name, v, f=",.0f": print(f"  {name:<72}" + "".join(f"{x:>13{f}}" for x in v))  # noqa: E731

    print("WHO IS IN THE POOL" + " " * 56 + "".join(f"{y:>13}" for y in YEARS))
    row("gross invoiced, every channel (A1.03): the pool's base", invoiced)
    row("what retailers and distributors are invoiced: they carry the pool", carriers)
    row("the pool, A4.01 on the base", [v * p for v, p in zip(invoiced, g10("OPDED"))])
    row("the pool as % of what they are invoiced", [100 * v * p / c for v, p, c in zip(invoiced, g10("OPDED"), carriers)], ".2f")
    pos = {k: v for k, v in g10("POS").items() if k != "small"}
    row("A5.02's POs, retailers and distributors", [sum(v[t] for v in pos.values()) for t in range(N)])
    row("of which on EDI (A6.03)", [sum(v[t] for k, v in pos.items() if k in EDI or k == EDI_FROM_Y3 and t == N - 1) for t in range(N)])
    row("their lines, POs x A5.37", [sum(v[t] * g10("A537_LINES")[k] for k, v in pos.items()) for t in range(N)])
    row("late at Walmart and Kroger, POs x A5.11", [sum(pos[k][t] for k in AUTO) * (1 - g10("ONTIME")[t] / 100) for t in range(N)])
    print("\nCOUNTED" + (f" in {args.counts}" if args.counts else " on the offline world") + ", retailers and distributors")
    for k, v in n.items():
        row(k, v)

    side_by_side(b, n, r)
    seed0 = at_seed0(n)

    need = needed(invoiced, b)
    pool, mean = [sum(d.values()) / CENTS for d in need], g10("A1017_MEAN")

    def how(part) -> str:
        if part in HELD:
            return "held: in_pool"
        if part == PRICING:
            return "OPEN: rates"
        if part in TRIGGERS:
            return "solved"
        if part[1] == RETAILER_ERROR:
            return "own error, no P"
        return "event, no start" if part in LATER else "NO EVENT"
    print("\nWHAT BUCKETS 1 AND 2 MUST CARRY, dollars and deductions at A10.17's means. 'own error, no P': the retailer's or distributor's"
          "\nown error, one ledger row each. 'event, no start': " + "; ".join(f"{k[0]}, {v}" for k, v in LATER.items())
          + ", no starting value in A6.22.\n'NO EVENT': no row names a Cinderhaven event. 'OPEN: rates': waits for the owner")
    for part in need[0]:
        print(f"  {part[0]:<20} b{part[1]}  {how(part):<17}" + "".join(
            f"  ${d[part] / CENTS:>9,.0f} {d[part] / CENTS / mean[part[0]]:>5.0f}" for d in need))
    row("the two buckets' dollars", pool)
    group = {}
    for part in need[0]:
        group.setdefault(how(part), []).append(part)
    dollars_of = lambda parts: [sum(d[p] for p in parts) / CENTS for d in need]  # noqa: E731
    for name, parts in group.items():
        row(f"  {name}", dollars_of(parts))
        row(f"  {name}, % of them", [100 * x / y for x, y in zip(dollars_of(parts), pool)], ".1f")

    print("\nTHE SOLVE. P is on the pool above and the retailers' and distributors' events. 'misses' is the dollars the part is short of, or"
          "\nover (-), with every P at the end of its range. 'seed 0' is the same with the events scaled to seed 0's volumes. * is outside.")
    state, best, split = defaultdict(list), {}, {}
    for (kind, bucket, name, mark, why, events), built in zip(readings(n, r), readings(seed0, r)):
        pick = lambda ev: [x for x in solved(ev, invoiced, b) if (x.kind, x.bucket) == (kind, bucket)]  # noqa: E731
        print(f"\n{kind} b{bucket}: {name}  [{mark}] {why}")
        inside = {"offline": [], "seed 0": []}
        for t, pair in enumerate(zip(pick(events), pick(built[-1]))):
            cells = []
            for at, x in zip(inside, pair):
                top, floor = reach(x.events, high, mean[kind]), reach(x.events, low, mean[kind])
                off = x.dollars - top if x.dollars > top else x.dollars - floor if x.dollars < floor else 0.0
                cells.append(f"P {show(x.probability)} {'OUT' if x.problem else 'in '} misses ${off:,.0f}")
                inside[at].append(not x.problem)
                if mark == "ROW":
                    best[at, kind, t] = min(top, x.dollars)
                    split[at, kind, t] = {k: p * x.events[k] for k, p in x.probability.items()}
            x = pair[0]
            print(f"  {x.year} ${x.dollars:>8,.0f} {x.deductions:>4.0f} needed  " + " + ".join(f"{c:,.0f} {k}" for k, c in x.events.items())
                  + "  allowed " + "/".join(f"{low(k):.2f}-{high(k):.2f}" for k in x.events) + f"  | {cells[0]}  | seed 0 {cells[1]}")
        state[kind, bucket].append((mark, name, inside))

    print("\nOPEN, FOR THE OWNER: PRICING. No reading is ruled and no rate is registered, so nothing is solved")
    row("dollars needed", dollars_of([PRICING]))
    row("deductions needed at A10.17's mean", [x / mean["pricing_error"] for x in dollars_of([PRICING])])
    row("event 1, a line keyed at the wrong price tier: hand-keyed lines, its base", n["hand-keyed lines"])
    print("    its rate a line: OPEN\n  event 2, a PO at the retailer's stale price file after an increase (A3.22): none in 2023, no price rose\n    its rate: OPEN")

    print("\nOPEN, FOR THE OWNER: WHAT PRICES A LATE DEDUCTION. A6.22 names A10.17, solved above. A10.11 signs the schedules' fines. P is then the"
          "\ndollars over what the schedules charge on every event; allowed " + f"{low('late_shipment'):.2f} to {high('late_shipment'):.2f}")
    fines, late = [g10("fines")(t) for t in range(N)], dollars_of([("late_otif", 2)])
    auto_fines = [g10("WM_FINE") * (1 - g10("ONTIME")[t] / 100) * g10("late_days")("Walmart")[1] * wholesale[t] * g10("SHARE")["Walmart"][t]
                  + fines[t]["Kroger"] * MILLION for t in range(N)]
    row("late at Walmart and Kroger", [d / f for d, f in zip(late, auto_fines)], ".2f")
    row("every late and OTIF fine", [d / (sum(f.values()) * MILLION) for d, f in zip(late, fines)], ".2f")

    print(f"\nHELD, NOT SOLVED: Cinderhaven's short-ships. The P that in_pool's dollars imply at A10.17's ${mean['short_ship']:,.0f}, by the unit named; allowed "
          f"{A622_START['short_line'] - BOUND:.2f} to {A622_START['short_line'] + BOUND:.2f}")
    short = [x / mean["short_ship"] for x in dollars_of([("short_ship", 2)])]
    row("a line the plant shorted, seed 0", [s / (x + y) for s, x, y in zip(short, SEED0["retailer short lines"], SEED0["distributor short lines"])], ".2f")
    row("a shipment with a short, seed 0", [s / (x + y) for s, x, y in zip(
        short, SEED0["retailer shipments with a short"], SEED0["distributor shipments with a short"])], ".2f")
    for name, key in (("a line the plant shorted, offline", "short lines"),
                      ("and lines Cinderhaven cut (A5.12's perceived short), offline", "short or cut lines"),
                      ("a shipment with a short, offline", "shipments with a short")):
        row(name, [s / c for s, c in zip(short, n[key])], ".2f")
    auto = [a / c for a, c in zip(n["short lines, auto-deduct"], n["short lines"])]
    row("its start if x1.4 lifts Walmart's and Kroger's lines", [A622_START["short_line"] * (1 - a + r["lift"] * a) for a in auto], ".2f")

    print("\nLABEL/ASN'S SOLVED SPLIT BESIDE A6.26'S, % of its bucket-2 dollars: EDI (856 errors) / item setup and misprints (A6.26 has no misprint)")
    for at in ("offline", "seed 0"):
        parts = [split[at, "label_pallet_asn", t] for t in range(N)]
        print(f"  {at:<10}" + "".join(f"{100 * p['asn_error'] / sum(p.values()):>10.0f} / {100 * p['label_fault'] / sum(p.values()):.0f}" for p in parts)
              + "    A6.26: {} / {}".format(*LABEL_SPLIT))

    print("\nBUCKET 1 AGAINST A6.04, deductions in error as % of deductions by count")
    share, weight = g10("A405_SHARE"), g10("A432_WEIGHTS")
    count = lambda bucket: sum(s * (weight[k][bucket - 1] if bucket else 100) / 100 / mean[k] for k, s in share.items())  # noqa: E731
    print(f"  A4.05 x A4.32 over A10.17, before A4.31's trade claims: {100 * count(1) / count(0):.1f}    A6.04: {100 * r['in error']:.0f}")
    every = [v * p * count(0) / 100 for v, p in zip(invoiced, g10("OPDED"))]
    claims = [v * g10("INVALID_TRADE") for v in invoiced]
    extra = [(r["in error"] * c - c * count(1) / count(0)) / (1 - r["in error"]) for c in every]
    row("A4.31's invalid trade claims, $, all bucket 1", claims)
    row("their mean amount at which bucket 1 is A6.04's share (no row gives one)", [d / k for d, k in zip(claims, extra)])

    print("\nA6.21 AGAINST A5.12, % of retailer lines short")
    row("A6.21: genuine shorts, of receipts", [100 * r["any receipt"] * r["short of any receipt"]] * N, ".1f")
    row("seed 0", [100 * x / y for x, y in zip(SEED0["retailer short lines"], SEED0["retailer lines"])], ".1f")

    for at in ("offline", "seed 0"):
        print(f"\nVERDICT, years inside the bound, {'on the offline world' + chr(39) + 's counts' if at == 'offline' else 'at seed 0' + chr(39) + 's volumes'}")
        for (kind, bucket), got in state.items():
            years = lambda x: ", ".join(str(y) for y, ok in zip(YEARS, x[-1][at]) if ok)  # noqa: E731
            ruled = next((years(x) or "none" for x in got if x[0] == "ROW"), "OPEN, not solved")
            refused = "; ".join(f"{x[1]} {years(x)}" for x in got if x[0] == "NO" and years(x))
            print(f"  {kind} b{bucket}: {ruled}" + (f"    (refused readings that would pass: {refused})" if refused else ""))

    print("\nTHE MOST A4.01 CAN REACH, % of gross invoiced, each line adding to the one above. A solved part is at its highest allowed P and never"
          "\nabove the dollars A4.05's mix gives it; past that the total goes higher and the mix breaks")
    share3 = g10("bucket_split")()["operational"][-1] / 100
    for at in ("offline", "seed 0"):
        print(f"  events {at}")
        solved_kinds = [k for k, bucket in TRIGGERS if (k, bucket) != PRICING]
        late_open = [min(d, high("late_shipment") * f) - best[at, "late_otif", t] for t, (d, f) in enumerate(zip(late, auto_fines))]
        steps = [("bucket 3 and the held short-ships, whole", [v * p * share3 + x for v, p, x in zip(invoiced, g10("OPDED"), dollars_of(list(HELD)))]),
                 ("the solved parts, late at A10.17's mean", [sum(best[at, k, t] for k in solved_kinds) for t in range(N)]),
                 ("bucket 1's own errors, whole", dollars_of(group["own error, no P"])),
                 ("spoilage and overage, whole", dollars_of(list(LATER))),
                 ("OPEN: late at A10.11's schedules instead", late_open),
                 ("OPEN: pricing, whole, whatever its rates", dollars_of([PRICING])),
                 ("NO EVENT: bucket 2's miscount, post-audit and other, whole", dollars_of(group["NO EVENT"]))]
        total = [0.0] * N
        for name, add in steps:
            total = [x + y for x, y in zip(total, add)]
            row("  " + name, [100 * x / v for x, v in zip(total, invoiced)], ".2f")
        row("  still short of A4.01, $", [v * p - x for v, p, x in zip(invoiced, g10("OPDED"), total)])
    row("A4.01", [100 * x for x in g10("OPDED")], ".2f")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
