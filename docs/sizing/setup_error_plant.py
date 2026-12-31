"""U11 slice 6a: what planting the item-setup errors and the corrected product file does, sized before the world moves. Offline, about
six minutes:

    python docs/sizing/setup_error_plant.py

Expectations only. The product files and the errors drawn here are made up, at run seeds no world uses (RUNS_FROM and up), on
data_defect_count.py's shelf log and offline lines. An aggregate of truth is truth (DECISIONS 2026-11-09), so nothing here reads one.
"""
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "tests"), str(ROOT / "generation")]
import data_defect_count as ddc
import realism_bundle
import seed_config as c
import seed_error_injection as inj
import seed_item_setup as setup
from deduction_solve import needed
from seed_ladder import CENTS, MILLION, SHARE_ACCOUNT
from setup_error_clocks import a407

RUNS_FROM, FILES, WORLDS = 10**6, 4000, 1000
B = realism_bundle.load()
g10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
YEARS = ddc.YEARS


def files() -> tuple[list[float], Counter]:
    """(A4.34's strong, moderate and weak shares of sizes, how many of the worst-kept 20% have a clean file) over made-up files."""
    tier, clean = [0, 0, 0], Counter()
    for i in range(FILES):
        c.RUN_SEED = RUNS_FROM + i
        file, worst = c.compute_defect_profile(), c.worst_kept()
        clean[sum(not file[s]["classes"] for s in worst)] += 1
        for d in file.values():
            tier[0 if d["quality_score"] >= c.EVIDENCE_DQ_STRONG_MIN else 2 if d["quality_score"] < c.EVIDENCE_DQ_WEAK_MAX else 1] += 1
    return [100 * n / sum(tier) for n in tier], clean


def worlds(made, log, lines) -> list[dict]:
    """Made-up worlds of errors and charges: an account's lines spread evenly over the sizes it carries, each its own load."""
    out = []
    per_day = {}
    for y in YEARS:
        for account in {a for a, *_ in made}:
            on = len({s for a, s, since, gone in log if a == account and since <= date(y, 7, 1) < gone})
            per_day[account, y] = lines[SHARE_ACCOUNT[account], y] / on / 365 if on else 0.0
    gone_on = defaultdict(lambda: date.min)
    for a, s, _, gone in log:
        gone_on[a, s] = max(gone_on[a, s], gone)
    for i in range(WORLDS):
        c.RUN_SEED = RUNS_FROM + i
        rng, worst = c.keyed_rng(0, "sizing"), c.worst_kept()
        costs, dollars, errors = [], Counter(), inj.setup_errors(made)
        for e in errors:
            cost, day = 0.0, max(e.live, c.WINDOW_START)
            end = min(e.corrected, gone_on[e.account, e.sku], date(YEARS[-1] + 1, 1, 1))
            for y in YEARS:
                span = (min(end, date(y + 1, 1, 1)) - max(day, date(y, 1, 1))).days
                mean = max(0, span) * per_day[e.account, y]
                for _ in range(int(mean) + (rng.random() < mean % 1)):
                    if rng.random() < setup.chance(e.account):
                        paid = setup.fine(rng, B)
                        cost += paid
                        dollars[y] += paid
            if cost:
                costs.append((e, cost))
        try:
            inj.hidden_chances([setup.error_of(e, v) for e, v in costs])
            refused = False
        except ValueError:
            refused = True
        out.append(dict(errors=len(errors), worst=sum(e.sku in worst for e in errors), charged=len(costs), dollars=dollars, refused=refused))
    return out


def main() -> None:
    print("1. THE PRODUCT FILE, wrong in", round(c.A616_CARRY[0] * len(c.ALL_PRODUCTS) / 100), "of", len(c.ALL_PRODUCTS), "sizes: classes in sizes",
          {k: round(c.A214_MIX[k] * len(c.ALL_PRODUCTS) / 100) for k in c.OWN_FILE_FIELDS})
    tier, clean = files()
    print("  A4.34's product-data shares, %: " + " / ".join(f"{x:.1f}" for x in tier) + "   signed " + " / ".join(f"{x}" for x in g10("A434_DATA")))
    wrong = sum(k * n for k, n in clean.items()) / FILES
    print(f"  of the 10 sizes the score ranks last, {wrong:.2f} have a clean file on average; none does in {100 * clean[0] / FILES:.0f}% of files")
    often, seldom = inj.launch_rates()
    size = c.A616_CARRY[0] * len(c.ALL_PRODUCTS) / 100
    print(f"  a setup goes live wrong {100 * often:.1f}% / {100 * seldom:.1f}%; the worst-kept sizes carry 60% of the errors, the sizes with a wrong file "
          f"{100 * ((size - wrong) * often + wrong * seldom) / (c.A601_LAUNCH_DEFECTS / 100 * len(c.ALL_PRODUCTS)):.1f}%")

    print("\n2. A4.07 BY THE SPEC'S FUNCTION (its print reads the row, not the file: it does not move until the close)")
    for name, data in (("A4.34 as signed", g10("A434_DATA")), ("the corrected file", tier)):
        m = a407(list(data))
        print(f"  {name:<22}" + " / ".join(f"{m[k]:.2f}" for k in ("strong", "moderate", "weak", "won", "partial", "blended")))

    print("\n3. THE ERRORS AND THEIR CHARGES, made-up worlds")
    c.RUN_SEED = 0
    log = ddc.shelf_log()
    made, _, lines = ddc.lines_in_error(log)
    got = worlds(made, log, lines)
    c.RUN_SEED = 0
    print(f"  errors {statistics.mean(w['errors'] for w in got):.2f} expected on {len(made)} setups, charged {statistics.mean(w['charged'] for w in got):.2f}")
    need = needed([v * MILLION for v in g10("GROSS")], B)
    for y, n in zip(YEARS, need):
        paid = [w["dollars"][y] for w in got]
        print(f"  {y}: label charges ${statistics.mean(paid):,.0f} (sd ${statistics.pstdev(paid):,.0f}); A6.26's 40% of A4.01's label/ASN bucket-2 dollars "
              f"${n['label_pallet_asn', 2] / CENTS * .4:,.0f}")
    print(f"  A6.07 cannot hold on these errors alone, so the frame would refuse them as a batch, in {sum(w['refused'] for w in got)} of {len(got):,} worlds")

    print("\n4. THE 30-SEED BAR on the share of errors the worst-kept sizes carry, pooled")
    n = round(30 * statistics.mean(w["errors"] for w in got))
    tail = lambda p, lo, hi: 1 - sum(comb(n, k) * p**k * (1 - p)**(n - k) for k in range(n + 1) if lo <= k / n <= hi)  # noqa: E731
    pooled = [sum(w["worst"] for w in got[i:i + 30]) / sum(w["errors"] for w in got[i:i + 30]) for i in range(0, WORLDS - 29, 30)]
    print(f"  {len(pooled)} made-up runs of 30: {100 * min(pooled):.0f} to {100 * max(pooled):.0f}%, mean {100 * statistics.mean(pooled):.1f}%, sd {100 * statistics.stdev(pooled):.1f}")
    for half in (.08, .10, .12):
        print(f"  60% +/- {100 * half:.0f} points: a right world fails {100 * tail(.6, .6 - half, .6 + half):.2f}% on counting alone, errors placed without a look at the file "
              f"pass {100 * (1 - tail(.2, .6 - half, .6 + half)):.4f}%")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
