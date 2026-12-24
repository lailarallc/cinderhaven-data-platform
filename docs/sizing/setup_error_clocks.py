"""U11, before slice 6a: the sizes behind the owner-queue question 20261223-0040 (A6.09 on two clocks, detections before the window,
A2.14's standing defects, errors that cost nothing). Offline, about two minutes:

    python docs/sizing/setup_error_clocks.py

Every figure is an expectation from registry rates on the shelf log's setup days and a622_feasibility.py's offline volumes. No setup error
is drawn and no defect profile is drawn: an aggregate of truth is truth (DECISIONS 2026-11-09).
"""
import sys
from datetime import date, timedelta
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "tests"), str(ROOT / "generation")]
import a622_feasibility as a622
import data_defect_count as ddc
import realism_bundle
import seed_config as c
import seed_error_injection as inj
import yaml
from deduction_solve import RETAILER_ERROR, TRIGGERS, high, low, needed
from seed_ladder import CENTS, MILLION, SHARE_ACCOUNT

B = realism_bundle.load()
g10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
#: the product file before slice 6a: each field blank on its own, and a wrong check digit on 2% of sizes
OLD_MISSING = {"case_length_in": 0.12, "case_width_in": 0.12, "case_height_in": 0.12, "unit_weight_lbs": 0.08, "case_weight_lbs": 0.08,
               "brand_owner": 0.02, "country_of_origin": 0.03, "subcategory": 0.10}
OLD_CHECK_DIGIT = 0.02

YEARS, N, row = ddc.YEARS, len(ddc.YEARS), ddc.row
RATE = c.A601_LAUNCH_DEFECTS / 100
NEVER = c.A607_NEVER_DETECTED[0] / 100
LIFT = 1.4                                       # A6.22's auto-deduct lift, checked in a622_feasibility.RATES
STAFF_LINE = 0.074                               # A6.04: "manual order line 7.4%", checked in main()
FOUND = c.A610_LAG_DAYS["item_setup"] / c.A601_PERSISTENCE[0]    # A6.10's median over A6.01's; one spread serves both
wrong_after = inj.still_wrong
found_by = lambda days: 1 - wrong_after(days / FOUND) if days > 0 else 0.0  # noqa: E731


def price(account: str, p: float) -> float:
    return min(1.0, p * (LIFT if SHARE_ACCOUNT[account] in a622.AUTO else 1))


def follow(account, sku, day, log, lines, p) -> dict[str, float]:
    """One setup, given that it goes live wrong: the chances over the day it is corrected and the day it is found. A size's lines are
    its account's shared evenly over the sizes it carries, the first of them one interval after go-live or the window's first day."""
    carried, gone = {}, max(g for a, s, _, g in log if (a, s) == (account, sku))
    for y in YEARS:
        on = {s for a, s, since, g in log if a == account and since <= date(y, 7, 1) < g}
        carried[y] = len(on)
    out = dict.fromkeys(("no line", "lines, none charged", "charged", "in time, first line", "in time, first charge"), 0.0)
    shipped, d, end, uncharged = 0.0, 0, min(gone, inj.LEDGER_END + timedelta(days=1)), 1.0
    first_age = max(0, (c.WINDOW_START - day).days)
    keep = 1 - price(account, p)

    def settle(share, age, corrected):
        n = int(shipped)
        out["no line" if not n else "lines, none charged"] += share * (keep ** n)
        out["charged"] += share * (1 - keep ** n)
        if corrected and not first_age:
            out["in time, first line"] += share * found_by(age) * (n == 0)
            out["in time, first charge"] += share * found_by(age) * keep ** n

    at = max(day, c.WINDOW_START)
    while at < end:
        age = (at - day).days
        shipped += lines[SHARE_ACCOUNT[account], at.year] / carried[at.year] / 365 if carried[at.year] else 0
        settle(wrong_after(age) - wrong_after(age + 1), age + 1, True)      # corrected during this day
        at += timedelta(days=1)
    settle(wrong_after((at - day).days), 0, False)                          # still wrong when it leaves the shelf, or at the end
    return out


def tiers(chances: list[float], check: float) -> list[float]:
    """compute_defect_profile's score, exactly: the shares of sizes at A4.34's strong, moderate and weak, for one-penalty defects with
    these chances and a wrong check digit at `check`."""
    missing = [1.0]
    for p in chances:
        missing = [(missing[i] if i < len(missing) else 0) * (1 - p) + (missing[i - 1] * p if i else 0) for i in range(len(missing) + 1)]
    out = [0.0] * 3
    for hit, w in ((0, 1 - check), (1, check)):
        for digit in (range(20, 36) if hit else [0]):
            for n, q in enumerate(missing):
                for each in range(6, 13):
                    for noise in range(-3, 6):
                        s = max(40, min(95, 82 - digit - n * each + noise))
                        out[0 if s >= c.EVIDENCE_DQ_STRONG_MIN else 2 if s < c.EVIDENCE_DQ_WEAK_MAX else 1] += (
                            w * q / 7 / 9 / (16 if hit else 1))
    return [100 * x for x in out]


def a407(data: list[float]) -> dict:
    """A4.07's evidence mix and recovery by the spec's own function, on other product-data shares."""
    if str(realism_bundle.VENDOR) not in sys.path:
        sys.path.append(str(realism_bundle.VENDOR))
    import group10_floors as g
    g.A434_DATA = data
    for k in [k for k in g._MIX if k != "queues"]:
        del g._MIX[k]
    return g.dispute_mix()


def main() -> None:
    log = ddc.shelf_log()
    made, _, lines = ddc.lines_in_error(log)
    inside, six = [m for m in made if m[2] >= c.WINDOW_START], [m for m in made if m[2] < c.WINDOW_START]
    start = c.A622_START["label_fault"]
    say = lambda name, v, f=".2f": print(f"  {name:<92}{v:>9{f}}")  # noqa: E731
    total = lambda some, p, key: sum(RATE * follow(*m, log, lines, p)[key] for m in some)  # noqa: E731

    print("1. A6.09 ON THE ITEM-SETUP STREAM, the window's setups, expected")
    errors = RATE * len(inside)
    say("errors", errors)
    for key in ("in time, first line", "in time, first charge"):
        both = total(inside, start, key)
        say(f"found, and corrected before the {key[9:]}: a ceiling, for found must come first", both * (1 - NEVER))
    print("    (30% can never be found, A6.07; the first line ships when a whole line has accrued, or at the window's first day. data_defect_count.py's ceiling\n"
          "     is another definition: by the size's next PO, every error findable)")
    waits = sorted(365 * len({q[1] for q in log if q[0] == a and q[2] <= day < q[3]}) / lines[SHARE_ACCOUNT[a], day.year] for a, _, day in inside)
    say("days from go-live to the size's next PO at that account, median", waits[len(waits) // 2], ".1f")
    say("A6.09's 25%", errors * c.A609_RESOLUTION["corrected"] / 100)

    print("\n   THE OTHER STREAMS: events a year, and the most that can escape a charge at A6.22's probabilities")
    r = a622.checked()
    a604 = next(x["value"] for x in yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8")) if x["anchor_id"] == "A6.04")
    assert f"manual order line {100 * STAFF_LINE:.1f}%" in " ".join(a604.split())
    n = a622.counts(r, B)
    events = {"short_line": n["short lines"]}
    for kind, bucket, _, mark, _, ev in a622.readings(n, r):
        if mark == "ROW" and (kind, bucket) in TRIGGERS:
            for k, v in ev.items():
                events[k] = v
    events["label_fault"] = [x * r["misprint"] for x in n["lines"]]         # setups are errors, not lines: counted apart below
    invoiced = [v * MILLION for v in g10("GROSS")]
    mean = g10("A1017_MEAN")
    own = [sum(v / CENTS / mean[k] for (k, b), v in d.items() if b == RETAILER_ERROR and (k, b) not in TRIGGERS) for d in needed(invoiced, B)]
    keyed = [x * STAFF_LINE for x in n["hand-keyed lines"]]
    spare = {}
    for k, v in events.items():
        spare[k] = [sum(x * (1 - p) for x in v) for p in (high(k), c.A622_START[k], low(k))]
        print(f"  {k:<30}" + " / ".join(f"{x:,.0f}" for x in v) + f"   P {c.A622_START[k]:.2f}; uncharged in three years "
              f"{spare[k][1]:,.0f} ({spare[k][0]:,.0f} to {spare[k][2]:,.0f})")
    print(f"  {'order lines keyed wrong':<30}" + " / ".join(f"{x:,.0f}" for x in keyed) + "   A6.04's 7.4%; no row says how many reach a charge")
    print(f"  {'partner error: the deduction':<30}" + " / ".join(f"{x:,.0f}" for x in own) + "   none can be corrected first")
    for label, keys in (("with short lines", list(events)), ("without short lines", [k for k in events if k != "short_line"])):
        able = sum(sum(events[k]) for k in keys) + sum(keyed)
        rows, most = able + sum(own) + errors, sum(spare[k][1] for k in keys) + sum(keyed)
        print(f"  {label}: {rows:,.0f} rows in three years, {100 * sum(own) / rows:.1f}% partner errors; A6.09's 25% is {rows / 4:,.0f}; the most that can be "
              f"corrected first, every keyed line among them, {most:,.0f}")
        print(f"    if the able streams draw 25% of their own: {100 * able / 4 / rows:.1f}% of all rows; to bring all rows to 25% they would draw {100 * rows / 4 / able:.1f}%; "
              f"item setup's whole 25% is {100 * errors / 4 / rows:.2f} points")

    print("\n2. 2022'S SIX LAUNCH SETUPS, expected")
    ages = [(c.WINDOW_START - d).days for *_, d in six]
    say("errors", RATE * len(six))
    say("still wrong on the window's first day", sum(RATE * wrong_after(d) for d in ages))
    early = sum(RATE * wrong_after(d) * found_by(d) for d in ages)
    say("  of them found before the window, if every error could be found", early)
    say("  of them found before the window, at A6.07's 70%", early * (1 - NEVER))
    hit = 0.0
    for m, d in zip(six, ages):
        hit += RATE * found_by(d) * (1 - NEVER) * follow(*m, log, lines, start)["charged"]
    say("  and charged in the window, so that the frame would take them", hit)
    say("chance that a seed has at least one such row", 100 * (1 - prod(1 - RATE * found_by(d) * (1 - NEVER) * follow(*m, log, lines, start)["charged"]
                                                                       for m, d in zip(six, ages))), ".0f")

    print("\n3. WHAT EACH ROW COUNTS")
    before = {(a, s) for a, s, since, _ in log if since <= c.WINDOW_START}
    dated = {(a, s) for a, s, _ in six}
    undated = before - dated
    pairs = {(a, s) for a, s, *_ in log}
    print(f"  setups on the shelf log {len(pairs)}, standing on day one {len(before)}, with a day {len(before & dated)}, without {len(undated)}")
    for y in YEARS:
        end = date(y, 12, 31)
        live = {(a, s) for a, s, since, gone in log if since <= end < gone}
        sizes = {s for _, s in live}
        clean = {s: 1.0 for s in sizes}
        for a, s, day in made:
            if day <= end and (a, s) in live:
                clean[s] *= 1 - RATE * wrong_after((end - day).days)
        held = {s: sum(s == u and (a, u) in live for a, u in undated) for s in sizes}
        share = lambda x: 100 * sum(1 - clean[s] * (1 - x) ** held[s] for s in sizes) / len(sizes)  # noqa: E731,B023
        need = []
        for goal in (20, 22.5, 25):
            lo, hi = 0.0, 1.0
            for _ in range(50):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if share(mid) < goal else (lo, mid)
            need.append(100 * hi)
        age = (end - c.WINDOW_START).days + 1
        cap = RATE * wrong_after(age)
        print(f"  end {y}: {len(sizes)} sizes, {len(live)} setups, {sum(held.values())} undated; sizes with a wrong setup, dated only {share(0):.1f}%; undated setups "
              f"wrong needed for 20 / 22.5 / 25%: {' / '.join(f'{x:.1f}%' for x in need)}; the most A6.01 leaves wrong at that age {100 * cap:.1f}%, giving {share(cap):.1f}% of sizes")

    print("\n   CINDERHAVEN'S OWN FILE")
    mix, size = [v / 100 for v in c.A214_MIX.values()], len(c.ALL_PRODUCTS)
    apart = 1 - prod(1 - x for x in mix)
    print(f"  {size} catalogue rows; A2.14's 20 to 25% is {.2 * size:.1f} to {.25 * size:.1f}; classes in rows: "
          + ", ".join(f"{k} {v * size / 100:.1f}" for k, v in c.A214_MIX.items()))
    main_any = 1 - prod(1 - x for x in OLD_MISSING.values()) * (1 - OLD_CHECK_DIGIT)
    dims = 1 - prod(1 - v for k, v in OLD_MISSING.items() if k.startswith("case_") and k.endswith("_in"))
    other = 1 - prod(1 - v for k, v in OLD_MISSING.items() if not (k.startswith("case_") and k.endswith("_in")))
    print(f"  main's profile {100 * main_any:.1f}%: any case dimension {100 * dims:.1f}%, the five fields with no class in A2.14 {100 * other:.1f}%; A2.14's classes drawn apart {100 * apart:.1f}%")
    for goal in (.20, .225, .25):
        lo, hi = max(mix), 1.0
        for _ in range(60):
            q = (lo + hi) / 2
            lo, hi = (q, hi) if q * (1 - prod(1 - x / q for x in mix)) < goal else (lo, q)
        print(f"  both hold at {100 * goal:.1f}%: the classes fall independently inside {100 * hi:.1f}% of sizes, badly kept files")
    print("\n   A4.34'S PRODUCT-DATA TIERS, %, and A4.07 by the spec's function")
    now = tiers(list(OLD_MISSING.values()), OLD_CHECK_DIGIT)
    new = tiers(mix[:-1], mix[-1])
    for name, data in (("A4.34, signed", g10("A434_DATA")), ("main's rates through the score", now), ("A2.14's classes through the same score", new)):
        m = a407(list(data))
        print(f"  {name:<42}" + " / ".join(f"{x:.1f}" for x in data) + "   A4.07 " + " / ".join(f"{m[k]:.1f}" for k in ("strong", "moderate", "weak", "won", "partial", "blended")))

    print("\n4. ERRORS THAT COST NOTHING, expected")
    for p in (low("label_fault"), start, high("label_fault")):
        for name, some in (("window", inside), ("2022's six", six)):
            e = {k: total(some, p, k) for k in ("no line", "lines, none charged", "charged")}
            print(f"  P {p:.2f} {name:<11} no line {e['no line']:.2f}, lines and none charged {e['lines, none charged']:.2f}, charged {e['charged']:.2f}")
    _, wrong, _ = ddc.lines_in_error(log)
    by_year = [sum(v for (a, at), v in wrong.items() if at == y) for y in YEARS]
    fees = [sum(v * min(1.0, start * (LIFT if a in a622.AUTO else 1)) for (a, at), v in wrong.items() if at == y) for y in YEARS]
    row("lines under an error", by_year, ",.0f")
    row("their chargebacks at the start value and the lift, $", [f * mean["label_pallet_asn"] for f in fees], ",.0f")
    need = [d[("label_pallet_asn", 2)] / CENTS for d in needed(invoiced, B)]
    row("A6.26's 40% of label/ASN's bucket-2 dollars, $", [x * a622.LABEL_SPLIT[1] / 100 for x in need], ",.0f")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
