"""U11 slice 9: why the promo calendar has fewer events at the year's end, and what letting one cross it would do. Nothing here is built.

    python docs/sizing/promo_year_edge.py                spent run seeds 0 to 29, both rules, about five minutes
    python docs/sizing/promo_year_edge.py --one RULE     one run seed (the environment's), as json

The calendar alone: no sale, no database. `seed_promo_calendar.lay_out` keeps every event inside its calendar year and takes every layout as equally
likely. An event of eight weeks can cover the year's first week in one position and a week in the middle in eight.

Two rules are read:
- **inside**: as built;
- **across**: a place's year is laid out on a circle, so an event can open in late December and end in January. It belongs to the year it opens in, as
  A7.18's counts are read today. The next year's events keep off its tail. Kroger's and Whole Foods' events still open with their cycle and month.
  The window's first January has no tail before it, and a tail past the window's end is not sold."""
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEEDS, AT_ONCE, EDGE = 30, 4, 4                                        # EDGE: weeks at each end of the year
RULES = ("inside", "across")


def across() -> None:
    """Replace the seeder's layout, in this process alone."""
    import seed_promo_calendar as cal
    tails = {}                                                         # {(banner, size, the year it opened in): the last day of the event that ran over}

    def lay_out(rng, banner, weeks, held, kinds):
        total, n = cal.PROMOTED_WEEKS.get(banner, (0, len(weeks))), len(weeks)
        mine = {sku for sku, _since, _until in held}
        busy = max((t for (b, sku, year), t in tails.items() if b == banner and sku in mine and year < weeks[0]), default=weeks[0])      # last year's tail
        for _ in range(cal.TRIES):
            runs = cal.lengths(rng, kinds, *total)
            at = cal.starts(rng, banner, weeks, runs) if sum(runs) <= n else None
            order = range(len(runs))
            if banner not in cal.AD_CYCLE and banner != "WF":
                turn = rng.randrange(n)
                at = [(i + turn) % n for i in at]
                order = sorted(order, key=at.__getitem__)
            out = []
            for k in order:
                first, last = weeks[at[k]], weeks[at[k]] + timedelta(weeks=runs[k]) - timedelta(days=1)
                sku = next((s for s, since, until in held if since <= first and last <= until), None)
                if sku is None or first <= busy != weeks[0] or (out and first <= out[-1][2]):
                    break
                out.append((sku, first, last, k))
            else:
                if out and out[-1][2] > weeks[-1] + timedelta(days=6):
                    tails[banner, out[-1][0], weeks[0]] = out[-1][2]
                return out
        raise RuntimeError(f"{banner} {weeks[0]}: no layout of {kinds} fits {held}")
    cal.lay_out = lay_out


def one(rule: str) -> dict:
    sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
    import promo_calendar as pc
    import realism_bundle
    import seed_promo_calendar as cal
    if rule == "across":
        across()
    world = pc.offline(realism_bundle.load())
    events = pc.events(world)
    on, places = defaultdict(int), defaultdict(int)
    for a, banner in pc.BANNERS.items():
        if banner not in cal.EVENTS:
            continue
        for y in sorted({pc.year_of(e["first"]) for e in events if e["account"] == a}):
            weeks = cal.year_weeks(y)
            for i in range(len(weeks)):
                k = i if i < EDGE else i - len(weeks) if i >= len(weeks) - EDGE else "middle"
                places[banner, k] += len(cal.places(banner, y, weeks[0].replace(year=min(cal.account_targets(a)), month=1, day=1)))
                on[banner, k] += sum(e["account"] == a and e["first"] <= weeks[i] <= e["last"] for e in events)
    year = defaultdict(int)
    for e in events:
        for w in range(pc.weeks_of(e)):
            year[str((e["first"] + timedelta(weeks=w, days=6)).year)] += 1
    problems = {k: len(v) for k, v in pc.problems(world, realism_bundle.load()).items() if v}
    return {"share": {f"{b}|{k}": on[b, k] / places[b, k] for b, k in places}, "events": len(events), "weeks": year, "problems": problems,
            "crossing": sum(pc.year_of(e["first"]) != (e["last"]).year for e in events)}


def main() -> None:
    def run(job):
        rule, seed = job
        r = subprocess.run([sys.executable, __file__, "--one", rule], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
        if r.returncode:
            raise RuntimeError(f"{job}: {r.stderr[-600:]}")
        return json.loads(r.stdout.splitlines()[-1])
    jobs = [(rule, s) for rule in RULES for s in range(SEEDS)]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        got = dict(zip(jobs, pool.map(run, jobs)))
    ends = [*range(EDGE), "middle", *range(-EDGE, 0)]
    for rule in RULES:
        runs = [got[rule, s] for s in range(SEEDS)]
        print(f"{rule}: share of a chain's places on promotion, by week of the year, first {EDGE}, middle, last {EDGE}; mean of {SEEDS} seeds")
        for b in dict.fromkeys(k.split("|")[0] for k in runs[0]["share"]):
            print(f"  {b:9}" + "".join(f"{statistics.fmean(r['share'][f'{b}|{k}'] for r in runs):8.1%}" for k in ends))
        print(f"  events {statistics.fmean(r['events'] for r in runs):.0f}, running over a year's end {statistics.fmean(r['crossing'] for r in runs):.1f}; "
              f"promoted size-weeks by calendar year " + ", ".join(f"{y} {statistics.fmean(r['weeks'].get(y, 0) for r in runs):.0f}" for y in ("2023", "2024", "2025", "2026")))
        print("  the calendar's own checks that fail, seeds:", {k: sum(k in r["problems"] for r in runs) for r0 in runs for k in r0["problems"]} or "none")


if __name__ == "__main__":
    print(json.dumps(one(sys.argv[2]))) if sys.argv[1:2] == ["--one"] else main()
