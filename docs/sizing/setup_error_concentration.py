"""U11, before slice 6a: A6.16's "top 20% of SKUs carry 60% of item-setup errors" beside A6.01's 25%, and the bridge the two give to
A2.14's sizes wrong in Cinderhaven's own file (owner queue question 20261223-1230). Offline, under a minute:

    python docs/sizing/setup_error_concentration.py

Expectations only: made-up draws from registry rates on the shelf log's setups, on a stream no seeder has. Nothing here is the world's
own errors or its product file (an aggregate of truth is truth, DECISIONS 2026-11-09).
"""
import random
import statistics
import sys
from collections import Counter
from datetime import timedelta
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "tests"), str(ROOT / "generation")]
import data_defect_count as ddc
import seed_config as c
from setup_error_clocks import RATE, follow

DRAWS, STREAM = 20000, 20261223
TOP, CARRY = .20, .60                            # A6.16: the top 20% of SKUs, 60% of the errors
CATALOGUE = [p["sku"] for p in c.ALL_PRODUCTS]


def bridge(bad: float) -> tuple[float, float]:
    """(a setup's chance of an error on a size wrong in the own file, on any other), when `bad` of sizes are wrong there, the worst 20% are
    all among them and carry 60%, and the whole reads A6.01's 25%. A share of sizes is taken as the same share of setups."""
    high = CARRY * RATE / TOP
    return high, (RATE - bad * high) / (1 - bad)


def world(made, bad: float, high: float, low: float, exact: bool) -> dict:
    """Made-up worlds: which sizes are wrong in the own file, then which setups go live wrong."""
    r, per = random.Random(STREAM), Counter(s for _, s, _ in made)
    n, got = round(bad * len(CATALOGUE)), {k: [] for k in ("errors", "wrong", "sizes 20%", "catalogue 20%", "more than one")}
    for _ in range(DRAWS):
        wrong = set(r.sample(CATALOGUE, n)) if exact else {s for s in CATALOGUE if r.random() < bad}
        hits = Counter({s: sum(r.random() < (high if s in wrong else low) for _ in range(k)) for s, k in per.items()})
        total = sum(hits.values())
        got["errors"].append(total)
        got["wrong"].append(sum(n for s, n in hits.items() if s in wrong))
        if total:
            ranked = sorted(hits.values(), reverse=True)
            got["sizes 20%"].append(sum(ranked[:round(TOP * len(per))]) / total)
            got["catalogue 20%"].append(sum(ranked[:round(TOP * len(CATALOGUE))]) / total)
            got["more than one"].append(sum(x > 1 for x in ranked) / sum(x > 0 for x in ranked))
    return got


def main() -> None:
    log = ddc.shelf_log()
    made, _, lines = ddc.lines_in_error(log)
    per = Counter(s for _, s, _ in made)
    print(f"{len(made)} setups with a day, on {len(per)} of {len(CATALOGUE)} sizes; setups a size: " + ", ".join(f"{k}: {n} sizes" for k, n in sorted(Counter(per.values()).items())))
    ranked = sorted(per.values(), reverse=True)
    for name, k in (("sizes with a setup", round(TOP * len(per))), ("the catalogue", round(TOP * len(CATALOGUE)))):
        print(f"  the busiest 20% of {name} ({k} sizes) hold {100 * sum(ranked[:k]) / len(made):.0f}% of the setups")
    print(f"  errors expected {RATE * len(made):.2f}")
    start = {p["sku"]: p["available_from"] for p in c.LAUNCH_SKUS + c.CLUB_SKUS} | {s: d for _, s, d in made if d < c.WINDOW_START}
    new = sum(s in start and d < start[s] + timedelta(days=182) for _, s, d in made)
    share = new / len(made)
    print(f"  {new} of them are of a size in its first two quarters; at A6.18's 2.5 times, inside A6.01's 25%: {100 * 2.5 * RATE / (2.5 * share + 1 - share):.1f}% "
          f"and {100 * RATE / (2.5 * share + 1 - share):.1f}%")

    print("\nTHE BRIDGE: chance a setup goes live wrong, on a size wrong in the own file and on any other")
    for bad in (.20, .225, .25):
        high, low = bridge(bad)
        print(f"  {100 * bad:.1f}% of sizes wrong: {100 * high:.1f}% and {100 * low:.1f}%, {high / low:.1f} times; they carry {100 * bad * high / RATE:.0f}% of the errors")

    mix = [v / 100 for v in c.A214_MIX.values()]
    print("\n  A2.14's five classes, held in the badly kept share of sizes that makes its total:")
    for bad in (.20, .225, .25):
        lo, hi = max(mix), 1.0
        for _ in range(60):
            q = (lo + hi) / 2
            lo, hi = (q, hi) if q * (1 - prod(1 - x / q for x in mix)) < bad else (lo, q)
        print(f"    {100 * bad:.1f}% wrong, inside {100 * hi:.1f}% of sizes")

    print("\nMADE-UP WORLDS, mean and middle 90%")
    every = {"drawn apart, 25% each": (.225, RATE, RATE, True)}
    for bad in (.20, .225, .25):
        every[f"bridge at {100 * bad:.1f}%, exact count of sizes"] = (bad, *bridge(bad), True)
    every["wrong sizes carry 60%, at 22.5%"] = (.225, CARRY * RATE / .225, (1 - CARRY) * RATE / .775, True)
    every["bridge at 22.5%, each size on its own"] = (.225, *bridge(.225), False)
    every["every setup of a wrong size goes wrong"] = (.225, 1.0, (RATE - .225) / .775, True)
    for name, how in every.items():
        got = world(made, *how)
        show = lambda k, x=100: (f"{x * statistics.mean(got[k]):.0f} ({x * statistics.quantiles(got[k], n=20)[0]:.0f} to {x * statistics.quantiles(got[k], n=20)[-1]:.0f})")  # noqa: E731,B023
        print(f"  {name:<44} errors {statistics.mean(got['errors']):.1f} ({show('errors', 1).split('(')[1][:-1]}), A6.01 reads {100 * statistics.mean(got['errors']) / len(made):.1f}%; "
              f"most-hit 20% of the {len(per)} sizes carry {show('sizes 20%')}%, of the catalogue {show('catalogue 20%')}%; erring sizes with more than one {show('more than one')}%")

        pooled = [100 * sum(got["wrong"][i:i + 30]) / sum(got["errors"][i:i + 30]) for i in range(0, DRAWS - 30, 30)]
        print(f"      sizes wrong in the own file carry {100 * sum(got['wrong']) / sum(got['errors']):.0f}% of the errors; over 30 seeds together "
              f"{min(pooled):.0f} to {max(pooled):.0f}% in {len(pooled)} tries")

    print("\nWHAT IT DOES TO THE MONEY: chance a setup is charged, and the lines, are the same on average; the spread is not")
    charged = {m: follow(*m, log, lines, c.A622_START["label_fault"])["charged"] for m in made}
    for name, how in every.items():
        bad, high, low, exact = how
        r, n, out = random.Random(STREAM + 1), round(bad * len(CATALOGUE)), []
        for _ in range(DRAWS):
            wrong = set(r.sample(CATALOGUE, n)) if exact else {s for s in CATALOGUE if r.random() < bad}
            out.append(sum(charged[m] * (high if m[1] in wrong else low) for m in made))
        print(f"  {name:<44} charged errors expected {statistics.mean(out):.1f}; over which sizes are wrong, sd {statistics.pstdev(out):.1f}")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
