"""What a deduction or a chargeback from each kind of event is worth (plan U11, slice 6a's second half; generation/seed_assessment.py).

Expectations only, on test_seed_ladder's made-up sales: no database, no built world, no drawn error. A year is the PO's.
Each event is priced at A6.22's STARTING value, never its bound's edge, and nothing here is fitted to A4.01.

    python docs/sizing/assessment.py                    each table prints as it is ready: the first line takes about a minute

assessment_close.py has the cash to the hold date and the events nobody charged for.
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from datetime import timedelta
from functools import partial
from pathlib import Path
from statistics import NormalDist, mean as average
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from a622_feasibility import N, YEARS, checked, counts, placed  # noqa: E402  (it puts tests/ and generation/ on the path)
import seed_assessment  # noqa: E402
import seed_deductions  # noqa: E402
import seed_error_injection  # noqa: E402
import seed_over_ship  # noqa: E402
import realism_bundle  # noqa: E402
import seed_plant_stockouts  # noqa: E402
from deduction_solve import needed  # noqa: E402
from seed_config import A622_LIFT, A622_START, WINDOW_END  # noqa: E402
from seed_ladder import CENTS, MILLION, SHARE_ACCOUNT  # noqa: E402

print = partial(print, flush=True)                  # noqa: A001  a table is on screen as soon as it is worked out
row = lambda name, v, spec=",.0f": print(f"{name:<62}" + "".join(f"{x:>12{spec}}" for x in v))  # noqa: E731

LIFTED = ("Walmart", "Kroger")
#: the typed constants this slice retires, copied here so the script still says what they paid once they are gone:
#: account -> P(late chargeback), its rate on what shipped; the clamps; and the late deduction's P, rate and clamp
OLD_LATE = {"Walmart": (0.85, 0.15), "Kroger": (0.70, 0.12), "Costco": (0.50, 0.08), "WF": (0.60, 0.12), "Sprouts": (0.55, 0.11),
            "Regional": (0.30, 0.06), "UNFI": (0.30, 0.06), "KeHE": (0.25, 0.05), "DPI": (0.15, 0.04)}
OLD_CLAMP = {True: (75.0, 1500.0), False: (50.0, 1200.0)}
OLD_DEDUCTION = {True: (0.70, 0.03, (25.0, 500.0)), False: (0.45, 0.025, (20.0, 400.0))}

SETUP = (27_000, 54_000, 57_000)                    # slice 6a's label charges, expected (DECISIONS 2026-12-23)


def clamp(v: float, ends) -> float:
    return min(ends[1], max(ends[0], v))


ID = {name: rid for rid, name in SHARE_ACCOUNT.items()}
#: a draw's middle in each of 25 equal parts of its curve, so a mean after the unit cap needs no random draw
STEPS = [NormalDist().inv_cdf((i + 0.5) / 25) for i in range(25)]


def capped(kind: str, price: float, came: int, b) -> float:
    """What a claim of `kind` is expected to come to on this line: seed_assessment's own size and unit cap, over the whole curve."""
    return average(price * seed_assessment.units_for(v, price, came) for v in curve(kind, b))


def curve(kind: str, b) -> list[float]:
    """A10.17's dollars for the type, one from the middle of each equal part of its curve."""
    return [seed_assessment.size(SimpleNamespace(lognormvariate=lambda mu, sd, z=z: math.exp(mu + sd * z)), kind, b) for z in STEPS]


def stale_file(pos, b) -> list[tuple[float, float, float]]:
    """[(deductions, lines each, dollars each)] by the PO's year, expected, for a retailer's stale price file: every PO after an increase as
    likely as the next, over the whole of A10.17's curve, its lines in an order drawn on a made-up seed for each part of it."""
    rng, goals, by = random.Random(1), [seed_assessment.cents(v) for v in curve("pricing_error", b)], defaultdict(list)
    for account, retail, o in pos:
        t = o.day.year - YEARS[0]
        if not retail or t not in range(1, N) or o.cancel or o.arrives > seed_error_injection.LEDGER_END:
            continue
        gaps = [round(ln.planned * (ln.price - CENTS * old)) for ln in o.lines
                if not ln.cancelled and ln.planned and not seed_plant_stockouts.out(ln.sku, o.day)
                and ln.price == round(CENTS * seed_assessment.wholesale_price(ID[account], ln.sku, o.day))
                and (old := seed_assessment.last_years_price(ID[account], ln.sku, o.day))]
        low, high = seed_deductions.COMPLIANCE
        falls = min(1.0, max(0.0, ((seed_error_injection.LEDGER_END - o.ship).days - low + 1) / (high - low + 1)))    # its chance to be deducted inside the window
        for goal in goals if gaps and falls else ():
            rng.shuffle(gaps)
            k = seed_assessment.nearest(gaps, goal)
            by[t].append((falls, k, sum(gaps[:k]) / CENTS))
    out = []
    for t, due in enumerate(seed_assessment.stale_deductions(b)):
        weight = sum(w for w, *_ in by[t])
        out.append((due, *(sum(x[0] * x[i] for x in by[t]) / weight for i in (1, 2))) if due else (0.0, 0.0, 0.0))
    return out


def main() -> None:
    b, r = realism_bundle.load(), checked()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mean, p = g10("A1017_MEAN"), A622_START
    got, n = defaultdict(lambda: [0.0] * N), defaultdict(lambda: [0.0] * N)

    def add(name, t, count, dollars):
        n[name][t] += count
        got[name][t] += count * dollars

    tiers = {k: [[] for _ in range(N)] for k in ("up", "down", "underbilled", "overbilled", "chance")}     # "chance": of the slip going up
    fees, leaves = [0.0] * N, defaultdict(float)
    seen = [defaultdict(float) for _ in range(N)]
    for account, retail, o in placed():
        t = o.day.year - YEARS[0]
        if t not in range(N) or o.cancel or o.arrives > WINDOW_END:
            continue
        live = [ln for ln in o.lines if not ln.cancelled]
        short = [ln for ln in live if seed_plant_stockouts.out(ln.sku, o.day)]
        sent = [ln for ln in live if ln not in short]
        if not sent:
            continue
        lift = A622_LIFT if account in LIFTED else 1
        P = lambda k: min(1.0, p[k] * lift)  # noqa: E731
        value = lambda lines: sum(ln.planned * ln.price for ln in lines) / CENTS  # noqa: E731
        add("miscount b1", t, len(sent) * (r["miscount"] * P("miscount") if retail else r["distributor receipt"] * P("miscount")),
            mean["receiving_miscount"])
        if retail:
            add("ship notice b2", t, r["ASN"] * P("asn_error"), mean["label_pallet_asn"])
            add("damage b2", t, r["damage"] * P("unsaleable_at_receipt"), mean["damaged_unsaleables"])
        else:
            add("damage b2", t, r["damage"] * P("unsaleable_at_receipt"), mean["damaged_unsaleables"])
        add("NOT BUILT short lines at A6.22 x A10.17 (the pool sets these)", t, len(short) * P("short_line"), mean["short_ship"])
        rate = g10("WM_FINE") if account == "Walmart" else g10("FINE_SHORT").get(account, 0)
        add("short-case fines, A10.11, P 1", t, bool(short), rate * value(short))
        over = len(sent) * seed_over_ship.lines_over(t) / 100 * (1 - seed_over_ship.A513_MIX["other"] / 100)
        fees[t] += over
        gone = o.ship + timedelta(days=sum(seed_deductions.SHORTAGE) // 2)
        if gone <= seed_error_injection.LEDGER_END:
            leaves[gone.year, (gone.month + 2) // 3] += over * mean["overage"]
        for ln in sent:
            seen[t][ln.price / CENTS, ln.planned] += 1
        hand_keyed = retail and seed_assessment.hand_keyed(ID[account], o.day)
        for ln in sent if hand_keyed else ():
            under, over = seed_assessment.next_tiers(ID[account], ln.sku, o.day)
            now = seed_assessment.wholesale_price(ID[account], ln.sku, o.day)
            up, down = [(x and abs(x - now)) and abs(x - now) * ln.planned for x in (over, under)]
            for k, v in (("up", up), ("down", down)):
                if v:
                    tiers[k][t].append(v)
            tiers["overbilled"][t].append((up or 0) * (0.5 if down else 1))
            tiers["chance"][t].append(bool(up) * (0.5 if down else 1))
            tiers["underbilled"][t].append((down or 0) * (0.5 if up else 1))
        if o.late:
            if account == "Walmart":
                add("late b2, Walmart", t, p["late_shipment"], g10("WM_FINE") * value(sent))
            elif account == "Kroger":
                add("late b2, Kroger", t, p["late_shipment"], g10("KROGER_PER_DAY") * o.late)
            elif account == "Regional":
                add("late fee at Regional, P 1", t, 1, sum(g10("REGIONAL_LATE")) / 2)
            chance, share = OLD_LATE[account]
            add("RETIRED late chargebacks", t, chance, clamp(share * value(sent), OLD_CLAMP[retail]))
            chance, share, ends = OLD_DEDUCTION[retail]
            add("RETIRED late deductions", t, chance, clamp(share * value(live), ends))

    invoiced = [v * MILLION for v in g10("GROSS")]
    need = needed(invoiced, b)
    own = [k for k in need[0] if k[1] == 1 and k[0] not in ("receiving_miscount", "pricing_error")]
    row("DOLLARS, expected", YEARS, "d")
    for name in sorted(got):
        row("  " + name, got[name])
        row("      rows", n[name], ",.1f")
    b1 = [sum(d[k] for k in own) / CENTS for d in need]
    row("  own errors b1, less miscount and pricing", b1)
    row("      rows", [sum(d[k] / CENTS / mean[k[0]] for k in own) for d in need], ",.1f")
    late = [x + y for x, y in zip(got["late b2, Walmart"], got["late b2, Kroger"])]
    count = [x + y for x, y in zip(n["late b2, Walmart"], n["late b2, Kroger"])]
    print("\nLATE, the schedules' average beside A10.17's mean")
    row("  a fine at Walmart", [x / y for x, y in zip(got["late b2, Walmart"], n["late b2, Walmart"])])
    row("  a fine at Kroger", [x / y for x, y in zip(got["late b2, Kroger"], n["late b2, Kroger"])])
    row("  both", [x / y for x, y in zip(late, count)])
    row("  A10.17", [mean["late_otif"]] * N, ",.2f")
    print("\nWHAT EACH PART NEEDS (A4.01 x A4.05 x A4.32)")
    for k in (("late_otif", 2), ("label_pallet_asn", 2), ("receiving_miscount", 1), ("damaged_unsaleables", 2), ("short_ship", 2)):
        row(f"  {k[0]} b{k[1]}", [d[k] / CENTS for d in need])
    old = [x + y for x, y in zip(got["RETIRED late chargebacks"], got["RETIRED late deductions"])]
    new = [sum(x) for x in zip(late, got["ship notice b2"], got["miscount b1"], b1)]
    print("\nNET, the first commit's charges less the late rows retired (the old miscounts, at face value, are not priced)")
    row("  retired", old)
    row("  built", new)
    row("  net", [x - y for x, y in zip(new, old)])
    row("  net, points of all gross", [100 * (x - y) / v for x, y, v in zip(new, old, invoiced)], ".2f")
    pool = [v * rate for v, rate in zip(invoiced, g10("OPDED"))]
    third = [x * g10("bucket_split")()["operational"][-1] / 100 for x in pool]
    ours = [sum(x) for x in zip(third, [d["short_ship", 2] / CENTS for d in need], SETUP, new)]
    row("  A4.01 as it would read, % of gross: bucket 3, plant shorts, setup errors, and what is built",
        [100 * x / v for x, v in zip(ours, invoiced)], ".2f")
    row("  A4.01", [100 * x for x in g10("OPDED")], ".2f")
    row("  disputes the clerk can file (A9.06)", g10("DISPUTE_CAPACITY"))

    rate = seed_assessment.A602_KEYSTROKE * seed_assessment.A619_KEYED_PRICE["tier_confusion"] / 100 / 100
    over = [rate * sum(v) * p["price_mismatch"] for v in tiers["overbilled"]]
    more = [sum(x) for x in zip(over, *(got[k] for k in ("damage b2", "late fee at Regional, P 1", "short-case fines, A10.11, P 1")))]
    stale = stale_file(placed(), b)
    taken = [x * dollars for x, _, dollars in stale]
    print("\nWITH DAMAGE, REGIONAL'S FEE, THE SHORT-CASE FINES, THE OVERBILLED LINES AND THE RETAILERS' STALE PRICE FILE")
    row("  the first four", more)
    row("  the stale price file", taken)
    row("  A4.01 as it would read, % of gross", [100 * (x + y + z) / v for x, y, z, v in zip(ours, more, taken, invoiced)], ".2f")

    low, high = g10("A1017_BAND")["pricing_error"]
    wrong = [rate * sum(v) * p["price_mismatch"] for v in tiers["chance"]]
    print("\nA RETAILER'S STALE PRICE FILE. How many of a PO's lines it covers is a result, not registered")
    row("  deductions, the middle of A3.21's 2 to 4%", [x for x, *_ in stale], ",.1f")
    row("  lines a deduction covers", [x for _, x, _ in stale], ",.1f")
    row("  dollars a deduction, once a PO can hold no more", [x for *_, x in stale], ",.2f")
    row("  every pricing_error deduction, a stale file's and an overbilled line's", [(x + y) / (n + m) for x, y, (n, *_), m in zip(taken, over, stale, wrong)], ",.2f")
    row("  A10.17's pricing_error", [mean["pricing_error"]] * N, ",.2f")
    print(f"\nPRICE DIFFERENCES, beside A3.21's ${low} to ${high}")
    row("  wrong tier, a line one tier up (overbilled)", [average(v) for v in tiers["up"]])
    row("  wrong tier, a line one tier down (underbilled)", [average(v) for v in tiers["down"]])
    row("  overbilled lines' deductions, dollars", over)
    row("  UNDERBILLED, revenue lost, switch off, dollars", [rate * sum(v) for v in tiers["underbilled"]])

    print("\nTHE OVERAGE FEE, switch off: every retailer's and distributor's line that ships over (A5.13, less its unsized 10%)")
    row("  lines", fees, ",.1f")
    row("  dollars, by the PO's year", [x * mean["overage"] for x in fees])
    row("  dollars with the unsized 10%", [x * mean["overage"] / (1 - seed_over_ship.A513_MIX["other"] / 100) for x in fees])
    for q in range(1, 5):
        row(f"  dollars deducted in quarter {q}", [leaves[y, q] for y in YEARS])

    print("\nSIDE BY SIDE, never closed")
    row("  a miscount after the unit cap", [sum(n * capped("receiving_miscount", *k, b) for k, n in x.items()) / sum(x.values()) for x in seen], ",.2f")
    row("  A10.17's miscount", [mean["receiving_miscount"]] * N, ",.2f")
    rows_of = {q: sum(g10("A405_SHARE")[k] * w[q] / mean[k] for k, w in g10("A432_WEIGHTS").items() if k in mean) for q in range(3)}
    row("  bucket 1's share of the count, % (A4.05 x A4.32 over A10.17)", [100 * rows_of[0] / sum(rows_of.values())] * N, ".1f")
    row("  A6.04's", [25.0] * N, ".1f")
    c = counts(r, b)
    print("\nTHE OTHER QUESTIONS' EVENTS")
    row("  wrong tier, 0.28% of hand-keyed lines", [0.0028 * x for x in c["hand-keyed lines"]], ",.1f")
    row("  misprinted labels, 0.5% of lines", [r["misprint"] * x for x in c["lines"]], ",.1f")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
