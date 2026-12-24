"""U11 slice 9: what the promo calendar and A7.17's response do to A7.19's month index, as tests/season.py reads it. Expected, before any noise.

    python docs/sizing/promo_season.py          run seeds 0 to 11, about three minutes

Registry rates and each run seed's own calendar: no database, no built world, no truth table. The reading is the check's own: sizes on shelf from
the window's first week, launches and Costco out, each category's three-year month index with the calendar over the same without it. The level
solve holds a chain-year's units, so a month moves only against its own year."""
import contextlib
import io
import json
import os
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SEEDS, AT_ONCE = 12, 4
ROOT = Path(__file__).resolve().parents[2]


def one() -> dict:
    """{"category Mon": the month's index with the calendar over the same without}, this process's run seed; and what A7.19's own two printed
    bands read: its lowest and highest month, and pantry gifting's Q4 over Q1, the season as scanned. "everyday Q4/Q1" is gifting's before any
    promotion: no calendar moves it. "tilt later" is the tilt without the window's first year."""
    sys.argv = sys.argv[:1]
    with contextlib.redirect_stdout(io.StringIO()):
        import promo_response as pr
    import season
    import seed_config as c
    from seed_season import week_index
    reg, index = season.registry(), {}
    out, later, everyday, launches = {}, {}, None, {p["sku"] for p in c.LAUNCH_SKUS}
    total = pr.cases[pr.MAIN][0]
    for cat in ("sauces", "gifting", "condiments", "flat"):
        plain, moved = dict.fromkeys(pr.WEEKS, 0.0), dict.fromkeys(pr.WEEKS, 0.0)
        for p in c.ALL_PRODUCTS:
            s = p["sku"]
            if s not in pr.SKUS or s in launches or s in c.DISCONTINUED or season.category(p) != cat:
                continue
            i = pr.SKUS.index(s)
            for bn in pr.BASE:
                if bn == "Costco" or not pr.BASE[bn][i, 0]:
                    continue
                steady = pr.BASE[bn][i, 0] / week_index(s, pr.WEEKS[0])          # the doors of the first week, all window long
                for k, w in enumerate(pr.WEEKS):
                    here = steady * week_index(s, w)
                    plain[w] += here
                    moved[w] += here * (total[bn][i, k] / pr.BASE[bn][i, k] if pr.BASE[bn][i, k] else 1.0)
        a, b = season.by_month(moved), season.by_month(plain)
        index[cat] = {m: a[m] / b[m] * v for m, v in season.by_month({w: season.week_rate(reg, cat, w) for w in pr.WEEKS}).items()}
        out |= {f"{cat} {season.calendar.month_abbr[m]}": a[m] / b[m] for m in season.MONTHS}
        a, b = (season.by_month({w: v for w, v in x.items() if w.year > c.WINDOW_START.year}) for x in (moved, plain))
        later |= {f"{cat} {season.calendar.month_abbr[m]}": a[m] / b[m] for m in season.MONTHS}
        everyday = season.q4_over_q1(season.by_month(plain)) if cat == "gifting" else everyday
    gift = index["gifting"]
    bands = {"months outside the range": sum(not reg["range"][0] <= v <= reg["range"][1] for x in index.values() for v in x.values()),
             "gifting Q4/Q1": sum(gift[m] for m in (10, 11, 12)) / sum(gift[m] for m in (1, 2, 3)) * 92 / 90.25}      # as season.scan_problems
    return {"tilt": out, "tilt later": later, "bands": bands, "everyday Q4/Q1": everyday, "gift band": reg["gift_band"]}


def main() -> None:
    def run(seed):
        r = subprocess.run([sys.executable, __file__, "--one"], capture_output=True, text=True, check=True,
                           env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        return json.loads(r.stdout.splitlines()[-1])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        runs = list(pool.map(run, range(SEEDS)))
    got = [r["tilt"] for r in runs]
    worlds = json.loads((ROOT / "tests" / "fixtures" / "season_expectation.json").read_text(encoding="utf-8"))["worlds"].values()
    chance = statistics.NormalDist()
    print("THE SEASON AS SCANNED against A7.19's, which is of everyday sales: what the calendar alone moves a category's month by, %. Not judged.")
    print(f"{'':16}{'mean':>7}{'one seed sd':>13}{'least':>8}{'most':>8}{'seed 0':>8}{'noise sd':>10}{'seeds past 3%':>15}{'red a seed':>12}")
    reds = [1.0] * SEEDS
    for k in got[0]:
        xs = [100 * (g[k] - 1) for g in got]
        noise = 100 * statistics.stdev(w["ratios"][k] for w in worlds)
        p = [chance.cdf((-3 - x) / noise) + 1 - chance.cdf((3 - x) / noise) for x in xs]
        reds = [r * (1 - q) for r, q in zip(reds, p)]
        print(f"{k:16}{statistics.fmean(xs):7.2f}{statistics.stdev(xs):13.2f}{min(xs):8.2f}{max(xs):8.2f}{xs[0]:8.2f}{noise:10.2f}"
              f"{sum(abs(x) > 3 for x in xs):15d}{statistics.fmean(p):12.0%}")
    print(f"a right world judged as scanned, which no check does, goes red somewhere: {statistics.fmean(1 - r for r in reds):.0%} of seeds, seed 0 {1 - reds[0]:.0%}")
    lo, hi = runs[0]["gift band"]
    q = [r["bands"]["gifting Q4/Q1"] for r in runs]
    print(f"The season as scanned against A7.19's printed bands, which are of everyday sales: gifting Q4/Q1 outside {lo}-{hi} on {sum(not lo <= x <= hi for x in q)} of {SEEDS} seeds "
          f"(mean {statistics.fmean(q):.2f}, {min(q):.2f} to {max(q):.2f}); a month outside its range on "
          f"{sum(r['bands']['months outside the range'] > 0 for r in runs)}")
    z = [statistics.fmean(x) / (statistics.stdev(x) / SEEDS ** 0.5) for x in ([g[k] - 1 for g in got] for k in got[0])]
    print(f"the {len(z)} means over their standard errors: largest {max(map(abs, z)):.1f}, past 2 {sum(abs(x) > 2 for x in z)}")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    print(json.dumps(one())) if sys.argv[1:] == ["--one"] else main()
