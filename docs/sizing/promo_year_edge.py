"""U11 slice 9: why the promo calendar had fewer events at the year's end, and what letting one cross it did (owner queue 20261224-0705).

    python docs/sizing/promo_year_edge.py                spent run seeds 0 to 29, both rules, about five minutes
    python docs/sizing/promo_year_edge.py --one RULE     one run seed (the environment's), as json

The calendar alone: no sale, no database. Before 2026-12-24 every event stayed inside its calendar year, every such layout as likely as any other. An
event of eight weeks could cover the year's first week in one position and a week in the middle in eight.

Two rules are read:
- **inside**: as it was. This script puts it back;
- **across**: as built. A place's year is laid out on a circle, so an event can open in late December and end in January. It belongs to the year it opens in, as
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


def inside() -> None:
    """Put the old rule back, in this process alone."""
    import seed_promo_calendar as cal
    built = cal.starts

    def starts(rng, banner, weeks, runs):
        if banner in cal.AD_CYCLE or banner == "WF":
            return built(rng, banner, weeks, runs)
        slots = sorted(rng.sample(range(len(weeks) - sum(runs) + len(runs)), len(runs)))
        return [slot - k + sum(runs[:k]) for k, slot in enumerate(slots)]
    cal.starts = starts


def one(rule: str) -> dict:
    sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
    import promo_calendar as pc
    import realism_bundle
    import seed_promo_calendar as cal
    if rule == "inside":
        inside()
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
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    print(json.dumps(one(sys.argv[2]))) if sys.argv[1:2] == ["--one"] else main()
