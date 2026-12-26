"""Why the plant makes less than A9.12's 40% Q4 build (owner, 2026-12-26). seed_costing.simulate on made-up demand, no database and no
world: each row adds one thing the built worlds have, over many draws, since one draw's months are noise. October's mean less July's, in days
of the year's average sales, and as a share of the plan's own on the same measure (the plan draws down through October).

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/holiday_build.py in; docs/sizing/holiday_build.py co"
"""
from __future__ import annotations

import random
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "generation"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import seed_costing as sc  # noqa: E402
from seed_config import A529_MIN_RUN_UNITS  # noqa: E402
from stock_gap import A_WEEK, OUT, SOLD, WEEKS, YEARS  # noqa: E402

DRAWS, SIZES = 40, 60
BUILD_WEEKS = range(8, 11)      # August to October: the weeks the build is made and first drawn on
#: name: the season, stockout weeks outside the build's months, stockout weeks inside them
CASES = {"level sales, never out": (0, 0, 0), "the season, never out": (1, 0, 0), "out, but never August to October": (1, 1, 0),
         "out only August to October": (1, 0, 1), "out at any time, as built": (1, 1, 1)}


def draw(mode: str, seed: int, season: int, outside: int, inside: int) -> dict:
    """{(year, month): days held}, {year: units a day}."""
    rng, held, sold = random.Random(seed), {}, {}
    for _ in range(SIZES):
        shift = rng.randrange(7) / 7 + 0.5
        units = [max(7, int(shift * A_WEEK * (SOLD[min((w.year - 2023) * 12 + w.month - 1, 35)] / (sum(SOLD) / 36) if season else 1))) for w in WEEKS]
        out, last = set(), 0
        for i, w in enumerate(WEEKS):          # drawn in every case, so the cases share their demand and their weeks out
            if i > 12 and i - last >= 4 and rng.random() < OUT[min(w.year - 2023, 2)] * 1.15:
                out.add(w)
                last = i
        opens = rng.randrange(12)
        units = [0] * opens + [max(1, int(u * rng.uniform(0.7, 1.3))) for u in units[opens:]]
        out = {w for w in out if w >= WEEKS[opens + 8] and (inside if w.month in BUILD_WEEKS else outside)}
        sales = {"s": [dict(sold_on=w, channel="dtc", order_id=str(w), units=u) for w, u in zip(WEEKS, units) if u]}
        snaps = sc.simulate({"s": {"product_line": "Artisan Sauces"}}, {}, sales, {"s": out}, [], {"s": A529_MIN_RUN_UNITS[mode]}, weeks=WEEKS)[3]
        for w, _s, on_hand, *_ in snaps:
            held.setdefault((w.year, w.month), []).append((w, on_hand))
        for w, u in zip(WEEKS, units):
            sold[w.year] = sold.get(w.year, 0) + u
    a_day = {y: sold[y] / sum(w.year == y for w in WEEKS) / 7 for y in YEARS}
    return {(y, m): sum(u for _, u in v) / len({w for w, _ in v}) / a_day[y] for (y, m), v in held.items() if y in a_day}


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    sc.MODE["s"] = mode = sys.argv[1]
    policy = sc.stock_policy()

    def planned(y, m):
        weeks = [w for w in WEEKS if (w.year, w.month) == (y, m)]
        return sum(policy.safety(w) for w in weeks) / len(weeks)
    plan = [planned(y, 10) - planned(y, 7) for y in YEARS]
    print(f"{mode}: the plan's build on this measure, days", [round(p, 1) for p in plan], "of", [round(policy.build_share * g, 1) for g in policy.goods])
    for name, how in CASES.items():
        runs = [draw(mode, seed, *how) for seed in range(DRAWS)]
        got = [[r[y, 10] - r[y, 7] for r in runs] for y in YEARS]
        mean = [sum(g) / DRAWS for g in got]
        error = [(sum((x - m) ** 2 for x in g) / (DRAWS - 1) / DRAWS) ** 0.5 for g, m in zip(got, mean)]
        year = [sum(sum(r[y, m] for m in range(1, 13)) / 12 for r in runs) / DRAWS for y in YEARS]
        print(f"{mode} {name:34} build " + "  ".join(f"{y}: {m:5.1f} +/-{e:3.1f} ({100 * m / p:3.0f}%)" for y, m, e, p in zip(YEARS, mean, error, plan))
              + "   year's mean " + " / ".join(f"{x:4.1f}" for x in year))


if __name__ == "__main__":
    main()
