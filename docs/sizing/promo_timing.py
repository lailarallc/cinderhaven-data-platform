"""U11 slice 9: when in the year should a category be promoted? No registered row says, and no sourcing note does: A7.18 gives counts and lengths, A3.10
depths, A7.16 shares, and Kroger's cycle and Whole Foods' month are the only timing. So the built calendar leaves it to chance. This prices that choice
beside two others. It builds none of them: the generator is not touched, and each option lives in this script's own processes.

    python docs/sizing/promo_timing.py SPEC OUT_FOLDER 0-29        every option on these spent seeds, each kept as it finishes, then the table
    python docs/sizing/promo_timing.py --table OUT_FOLDER          the table again, from the kept results
SPEC is a checkout of the spec repo, or vendor/realism: the hold lines read its ledger. Blocks of seeds can run side by side and their files be put
in one folder. Seeds past 29 are refused: this is a sizing and spends nothing.

**Options**
- **chance**: as built.
- **season**: every category's events in proportion to its own A7.19 season. A place's year is drawn as built and kept with the chance its events'
  mean index gives it, each event's against the size's best week. A7.19 is the only number in it, but no row says promotions follow the season:
  that is a rule to rule on.
- **ahead, one** and **ahead, most**: gifting's events placed ahead of November and December. How many of them, and how far ahead, is a number no row
  carries, so this prints the two ends and picks neither. "One": every gifting place has at least one event opening in the last quarter. "Most": as many
  as fit between 1 October and the year's end, back to back, the rest as built. The quarter is the one A7.19's own gifting band is read on; that
  too is a choice. A place that gifting does not hold all quarter is left as built, and the count of them is printed.

**Read, expected and before any noise, from registry rates and each seed's own calendar.** No database, no built world, no truth, no injected error.
- Gifting's Q4 over Q1 twice, always by name: **the season as scanned**, promotions in it, and **everyday sales**, before them, which is what A7.19
  describes (owner, 2026-12-24) and which no option may move;
- units at a promoted price, against A7.16's 25% and 32%;
- the six allowances at A4.13's middle rates, against A4.14's 14%, and the billback and MCB part. A4.16 is slotting, paid at authorization, once a new
  size: no option moves it, so it is said and not priced;
- orders and their wholesale dollars by year, for the accounts whose sales the lift moves, and the last quarter's part of them. Invoiced dollars are
  these less what the plant leaves unshipped, which no row gives a month;
- the lift's first supplier hold, on both lines (promo_hold_seeds.py's method)."""
import contextlib
import io
import json
import os
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPTIONS = ("chance", "season", "ahead, one", "ahead, most")
NO_ROW = {"chance": "none", "season": "none, but the rule itself is in no row", "ahead, one": "how many events, how far ahead",
          "ahead, most": "how many events, how far ahead"}
AT_ONCE, SPENT = 4, 29
QUARTER = (10, 11, 12)                                                # the last quarter, as A7.19's gifting band reads it
YEARS = ("2023", "2024", "2025")


# ---------------------------------------------------------------- the options, put into this process's calendar
def by_season(calendar, honest):
    """An honest year, kept with the chance the events' own weeks give it."""
    from seed_season import week_index

    def lay_out(rng, banner, weeks, held, kinds, tails):
        ends = [w + timedelta(days=6) for w in weeks]
        best = {sku: max(week_index(sku, e) for e in ends) for sku, _since, _until in held}
        for _ in range(calendar.TRIES):
            out = honest(rng, banner, weeks, held, kinds, tails)
            keep = 1.0
            for sku, first, last, _k in out:
                n = ((last - first).days + 1) // 7
                keep *= statistics.fmean(week_index(sku, first + timedelta(days=7 * i + 6)) for i in range(n)) / best[sku]
            if rng.random() < keep:
                return out
        raise RuntimeError(f"{banner} {weeks[0]}: no year of {kinds} kept")
    return lay_out


def is_gifting(sku: str) -> bool:
    from seed_season import CATEGORY, _KIND
    return CATEGORY.get(_KIND[sku]) == "gifting"


def ahead(calendar, honest, most: bool, left: list):
    """Gifting's places alone. `left`: the places that stay as built, because gifting does not hold them all quarter."""
    def lay_out(rng, banner, weeks, held, kinds, tails):
        late = [i for i, w in enumerate(weeks) if (w + timedelta(days=6)).month in QUARTER]
        opens, closes = weeks[late[0]], weeks[-1] + timedelta(days=6)
        holds = any(is_gifting(s) and since <= opens and until >= closes for s, since, until in held)
        if not holds:
            if any(is_gifting(s) for s, _since, _until in held):
                left.append((banner, weeks[-1].year, tuple(s for s, _since, _until in held)))
            return honest(rng, banner, weeks, held, kinds, tails)
        if most:
            kept = calendar.starts
            calendar.starts = lambda r, b, w, runs: packed(calendar, kept, r, b, w, runs, late[0])
            try:
                return honest(rng, banner, weeks, held, kinds, tails)
            finally:
                calendar.starts = kept
        for _ in range(calendar.TRIES):
            out = honest(rng, banner, weeks, held, kinds, tails)
            if any(first >= opens for _sku, first, _last, _k in out):
                return out
        raise RuntimeError(f"{banner} {weeks[0]}: no year of {kinds} opens an event in the last quarter")
    return lay_out


def packed(calendar, honest, rng, banner, weeks, runs, start: int) -> list[int]:
    """The first week of each event with as many as fit from week `start` on: a cycle's openings there, or back to back up to the year's end."""
    if banner in calendar.AD_CYCLE or banner == "WF":
        seen = set()
        while True:                                                    # every opening the cycle has, from the cycle's own rule
            before = len(seen)
            for _ in range(50):
                seen.update(honest(rng, banner, weeks, runs))
            if len(seen) == before:
                break
        late, early = sorted(i for i in seen if i >= start)[-len(runs):], [i for i in seen if i < start]
        return sorted(rng.sample(sorted(early), len(runs) - len(late)) + late)
    order, at, end = list(range(len(runs))), {}, len(weeks)
    rng.shuffle(order)
    for k in order:
        if end - runs[k] >= start:
            end -= runs[k]
            at[k] = end
    rest = [k for k in order if k not in at]
    spare = start - sum(runs[k] for k in rest)                         # the rest inside the first three quarters, every layout alike
    slots = sorted(rng.sample(range(spare + len(rest)), len(rest)))
    for j, k in enumerate(rest):
        at[k] = slots[j] - j + sum(runs[x] for x in rest[:j])
    return [at[k] for k in range(len(runs))]


LEFT: list = []


def place(option: str) -> None:
    import seed_promo_calendar as calendar
    if option not in OPTIONS:
        raise SystemExit(f"{option!r} is none of {OPTIONS}")
    if option == "season":
        calendar.lay_out = by_season(calendar, calendar.lay_out)
    elif option != "chance":
        calendar.lay_out = ahead(calendar, calendar.lay_out, option == "ahead, most", LEFT)


# ---------------------------------------------------------------- one seed, one option
def one(spec: str, seed: int, option: str) -> dict:
    """In a process of its own, the seed and the option in its environment: promo_response.py and those it starts read both."""
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("promo_hold_seeds.py")), spec, "--one", str(seed)], capture_output=True, text=True, check=True)
    holds = json.loads(r.stdout.splitlines()[-1])                     # a process of its own: the spec's ledger and the vendored one share a name
    with contextlib.redirect_stdout(io.StringIO()):
        import promo_season
        season = promo_season.one()
        import promo_response as pr
        import promo_timing                                           # the copy promo_response.py put the option in with
        lines = pr.headline()
    gifts = gifting_weeks(pr.promos)
    worth = {k: {y: sum(v for (a, _q), v in pr.quarter[k].items() if a == int(y)) for y in YEARS} for k in pr.plans}
    late = {y: pr.quarter["with"][int(y), 4] / worth["with"][y] for y in YEARS}
    return {"seed": seed, "option": option, "gifting Q4/Q1, season as scanned": season["bands"]["gifting Q4/Q1"],
            "gifting Q4/Q1, everyday sales": season["everyday Q4/Q1"], "lines": lines, "pos": {k: len(p) for k, p in pr.plans.items()},
            "ordered": worth, "last quarter": late, "net": holds["net"], "goods": holds["goods"], "left as built": len(set(promo_timing.LEFT)),
            "gifting weeks": gifts}


def gifting_weeks(promos) -> list[int]:
    """Gifting's promoted weeks by calendar month, all chains and years, a size at a chain counted once a week."""
    out = [0] * 12
    for _id, sku, _account, first, last, *_ in promos:
        if is_gifting(sku):
            for i in range(((last - first).days + 1) // 7):
                out[(first + timedelta(days=7 * i + 6)).month - 1] += 1
    return out


# ---------------------------------------------------------------- the table
def table(found: list[dict]) -> str:
    out, mean = [], statistics.fmean
    seeds = {o: {f["seed"]: f for f in found if f["option"] == o} for o in OPTIONS}
    if len({frozenset(v) for v in seeds.values()}) != 1:
        raise SystemExit("the options do not hold the same seeds: " + ", ".join(f"{o} {len(v)}" for o, v in seeds.items()))
    everyday = {s: {round(v[s]["gifting Q4/Q1, everyday sales"], 9) for v in seeds.values()} for s in seeds["chance"]}
    if any(len(v) != 1 for v in everyday.values()):
        raise SystemExit("an option moved everyday sales: the season there is A7.19's, and no calendar may move it")
    out.append(f"{len(everyday)} spent seeds, {min(everyday)} to {max(everyday)}. Expected, from registry rates. Mean (least to most).")

    def line(name, read, fmt):
        out.append(f"{name:62}" + "".join(f"{f'{fmt(mean(xs))} ({fmt(min(xs))} to {fmt(max(xs))})':>34}" for o in OPTIONS for xs in [[read(f) for f in seeds[o].values()]]))
    out.append(f"{'':62}" + "".join(f"{o:>34}" for o in OPTIONS))
    out.append(f"{'a number no row carries':62}" + "".join(f"{NO_ROW[o]:>34}" for o in OPTIONS))
    two = lambda x: f"{x:.2f}"  # noqa: E731
    line("gifting Q4/Q1, SEASON AS SCANNED (recorded, no pass mark)", lambda f: f["gifting Q4/Q1, season as scanned"], two)
    line("gifting Q4/Q1, EVERYDAY SALES (A7.19: 1.10 to 1.35)", lambda f: f["gifting Q4/Q1, everyday sales"], two)
    line("gifting's promoted weeks in the last quarter, % of its year's", lambda f: 100 * sum(f["gifting weeks"][m - 1] for m in QUARTER) / sum(f["gifting weeks"]), two)
    for key, what in (("measured units at a promoted price, %", "A7.16: 25 in 2023, 32 in 2025"),
                      ("all six allowances at the middle rates, % of gross", "A4.14: 14; no slotting in it"), ("billback and MCB, % of gross", "A4.31's flow: 9"),
                      ("billback and MCB, $000", "")):
        for t, y in enumerate(YEARS):
            line(f"{key} {y}" + (f" ({what})" if what and not t else ""), lambda f: f["lines"][key][t], two if "%" in key else lambda x: f"{x:,.0f}")
    line("orders, three years, with the lift", lambda f: f["pos"]["with"], lambda x: f"{x:,.0f}")
    for y in YEARS:
        line(f"ordered at wholesale {y}, $M", lambda f: f["ordered"]["with"][y] / 1e6, lambda x: f"{x:.3f}")
    for y in YEARS:
        line(f"the last quarter's part of {y}'s ordered dollars, %", lambda f: 100 * f["last quarter"][y], two)
    line("gifting place-years left as built", lambda f: f["left as built"], lambda x: f"{x:.0f}")
    for key, name in (("net", "first hold, net of what the orders bring in"), ("goods", "first hold, goods only")):
        out.append(f"{name}: earliest, and against chance by seed")
        for o in OPTIONS:
            days = {s: f[key] for s, f in seeds[o].items()}
            was = {s: f[key] for s, f in seeds["chance"].items()}
            n = [sum(days[s] < was[s] for s in days), sum(days[s] == was[s] for s in days), sum(days[s] > was[s] for s in days)]
            out.append(f"  {o:14} {min(days.values())} to {max(days.values())}; {n[0]} earlier, {n[1]} the same, {n[2]} later; not in 2024: {sum(d[:4] != '2024' for d in days.values())}")
        out += [f"  seed {s:<4}" + "".join(f"{seeds[o][s][key]:>14}" for o in OPTIONS) for s in sorted(everyday)]
    out.append(f"seed {min(everyday)}, gifting's promoted weeks by month, January to December")
    out += [f"  {o:14}" + "".join(f"{n:5d}" for n in seeds[o][min(everyday)]["gifting weeks"]) for o in OPTIONS]
    return "\n".join(out)


def kept(folder: Path) -> list[dict]:
    got = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("seed_*.json"))]
    if len({f["commit"] for f in got}) != 1:
        raise SystemExit(f"{folder} holds {len({f['commit'] for f in got})} commits' results, not one's")
    return got


def main(spec: str, folder: Path, words: str) -> None:
    first, _, last = words.partition("-")
    seeds = range(int(first), int(last or first) + 1)
    if seeds.stop > SPENT + 1:
        raise SystemExit(f"spent seeds only, 0 to {SPENT}")
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("commit first: a kept seed names the commit it ran at")
    commit = git("rev-parse", "HEAD")
    folder.mkdir(parents=True, exist_ok=True)
    path = lambda s, o: folder / f"seed_{s}_{o.replace(', ', '_')}.json"  # noqa: E731

    def run(job):
        seed, option = job
        if path(seed, option).exists():
            return
        r = subprocess.run([sys.executable, __file__, "--one", spec, str(seed), option], capture_output=True, text=True, env=os.environ | {
            "CINDERHAVEN_RUN_SEED": str(seed), "PROMO_TIMING": option, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        if r.returncode:
            raise RuntimeError(f"seed {seed}, {option}: {r.stderr[-900:]}")
        part = path(seed, option).with_suffix(".part")
        part.write_text(json.dumps(json.loads(r.stdout.splitlines()[-1]) | {"commit": commit}), encoding="utf-8")
        part.replace(path(seed, option))
        print(f"seed {seed}, {option}: kept", flush=True)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(run, [(s, o) for s in seeds for o in OPTIONS]))
    print(table(kept(folder)))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:2] == ["--one"]:
        print(json.dumps(one(sys.argv[2], int(sys.argv[3]), sys.argv[4])))
    elif sys.argv[1:2] == ["--table"] and len(sys.argv) == 3:
        print(table(kept(Path(sys.argv[2]))))
    elif len(sys.argv) == 4:
        main(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
    else:
        raise SystemExit(__doc__)
