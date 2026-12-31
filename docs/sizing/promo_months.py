"""U11 slice 9: does the promo calendar have months of its own? Two readings a seed, each seed kept as it finishes. The limits are the reviewer's
(owner queue 20261224-0145-U11-season-and-promotions, point 4), set before any new seed is drawn.

    python docs/sizing/promo_months.py OUT_FOLDER 1720-1749            seeds already spent: a check of this script, no verdict on the calendar
    python docs/sizing/promo_months.py OUT_FOLDER 2600-2719            the registered block, once, after its registration is on main
    python docs/sizing/promo_months.py OUT_FOLDER 1720-1749 --plant    the same seeds on a calendar that favours March: it must be found

- **tilt**: the 48 category-months promo_season.py gives: the month index with the calendar's lift in it over the index without. Expected, no noise.
- **weeks**: from the calendar alone, the share of a category's store-weeks on shelf that are on promotion, a month's over its year's. No sales in
  it, so it is the stronger of the two. A year counts if the category is on a promoted chain's shelf every week of it and is promoted at all. A seed
  where it has no such year (a thin category sold at the independents alone) has no reading for it, and is left out of its months' means.

Each is 0 where the calendar favours no month. A mean over the seeds is judged on its own standard error:
- gifting March, up, and December over the four categories together, down, each past NAMED standard errors that way: a season. They are what 12
  seeds showed;
- every category-month past FAMILY standard errors either way: a season. December's four are judged here one by one as well.
January without the window's first year is printed under the verdicts, recorded and never judged: that January has no year before it, so no event
runs into it (owner queue 20261224-0705). Seeds 1750 to 1869 were read the same way on the calendar before events could cross the year's end.
Nothing is computed again after the run. A seed already in OUT_FOLDER is not run again, and a folder holds one commit's results."""
import contextlib
import io
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AT_ONCE = 4
NAMED, FAMILY = 2.0, 3.5                  # the ruling's limits, in standard errors of the mean over the seeds
READINGS = ("tilt", "weeks")
LATER = " later"                          # the same without the window's first year: recorded, never judged
CATEGORIES = ("sauces", "gifting", "condiments", "flat")
FAVOURED = 3                              # the plant's month


def favour_a_month() -> None:
    """The plant: every place's year is laid out twice, and the layout with more of its weeks in March is kept."""
    import seed_promo_calendar as calendar
    honest = calendar.starts

    def starts(rng, banner, weeks, runs):
        def there(at):
            return sum(weeks[i + k].month == FAVOURED for i, n in zip(at, runs) for k in range(n) if i + k < len(weeks))
        return max((honest(rng, banner, weeks, runs) for _ in range(2)), key=there)
    calendar.starts = starts


def promoted_weeks() -> tuple[dict[str, float], dict[str, float]]:
    """({"category Mon": the month's promoted share of store-weeks on shelf over its year's, less one}, the same without the window's first year),
    this run seed's calendar alone."""
    import season
    import seed_config as c
    import seed_shared
    from seed_scan_data import get_week_endings
    got = {}
    seed_shared.copy_rows = lambda cur, table, cols, data: got.__setitem__(table, data)
    with contextlib.redirect_stdout(io.StringIO()):
        stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
        listings = seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
        seed_shared.seed_promo_tables(None, stores, listings)
    day = lambda x: x if x is None or isinstance(x, date) else date.fromisoformat(x)  # noqa: E731
    weeks = [w for w in get_week_endings(c.WINDOW_START, c.WINDOW_END) if w.year <= c.WINDOW_START.year + 2]
    account = {s["store_id"]: s["retailer_id"] for s in stores}
    kept = {p["sku"]: season.category(p) for p in c.ALL_PRODUCTS if p["sku"] not in {x["sku"] for x in c.LAUNCH_SKUS} and p["sku"] not in c.DISCONTINUED}
    events = defaultdict(list)
    for _id, sku, a, first, last, *_ in got["raw.promotions"]:
        events[a, sku].append((day(first), day(last)))
    promoted = {key: {w for w in weeks if any(first <= w <= last for first, last in spans)} for key, spans in events.items()}
    chains = {a for a, _ in events}
    shelf, on = ({cat: dict.fromkeys(weeks, 0) for cat in CATEGORIES} for _ in range(2))
    doors = defaultdict(int)
    for sku, store, since, gone in listings:
        if account[store] in chains and sku in kept:
            doors[account[store], sku, day(since), day(gone)] += 1
    for (a, sku, since, gone), n in doors.items():
        for w in weeks:
            if since <= w and (gone is None or w < gone):
                shelf[kept[sku]][w] += n
                on[kept[sku]][w] += n * (w in promoted.get((a, sku), ()))
    out, later = {}, {}
    for cat in CATEGORIES:
        whole = {y for y in {w.year for w in weeks} if all(shelf[cat][w] for w in weeks if w.year == y) and any(on[cat][w] for w in weeks if w.year == y)}
        for found, years in ((out, whole), (later, whole - {c.WINDOW_START.year})):
            if years:
                index = season.by_month({w: on[cat][w] / shelf[cat][w] for w in weeks if w.year in years})
                found |= {f"{cat} {season.calendar.month_abbr[m]}": index[m] - 1 for m in season.MONTHS}
    return out, later


def one(seed: int, plant: bool) -> dict:
    import promo_season
    got = promo_season.one()
    tilt, later = ({k: v - 1 for k, v in got[x].items()} for x in ("tilt", "tilt" + LATER))
    weeks, weeks_later = promoted_weeks()
    return {"seed": seed, "plant": plant, "tilt": tilt, "weeks": weeks, "tilt" + LATER: later, "weeks" + LATER: weeks_later}


def read(found: list[dict], reading: str, month: str) -> list[float]:
    """A category-month, one value a seed that has it. "December": the mean of its categories'."""
    if month != "December":
        return [f[reading][month] for f in found if month in f[reading]]
    return [statistics.fmean(xs) for f in found if (xs := [f[reading][f"{c} Dec"] for c in CATEGORIES if f"{c} Dec" in f[reading]])]


def in_errors(xs: list[float]) -> tuple[float, float]:
    mean = statistics.fmean(xs)
    return mean, mean / (statistics.stdev(xs) / len(xs) ** 0.5)


def verdict(found: list[dict], reading: str) -> list[str]:
    """What is a season in one reading. The two named tests, and the family."""
    out = []
    mean, z = in_errors(read(found, reading, "gifting Mar"))
    out += [f"gifting Mar {mean:+.2%}, {z:.1f} standard errors"] if z > NAMED else []
    mean, z = in_errors(read(found, reading, "December"))
    out += [f"December, the four together {mean:+.2%}, {z:.1f} standard errors"] if z < -NAMED else []
    for k in found[0]["tilt"]:
        mean, z = in_errors(read(found, reading, k))
        if abs(z) > FAMILY and not (k == "gifting Mar" and z > 0):
            out.append(f"{k} {mean:+.2%}, {z:.1f} standard errors")
    return out


def seeds(words: str) -> list[int]:
    first, _, last = words.partition("-")
    return list(range(int(first), int(last or first) + 1))


def main() -> None:
    folder, block, plant = Path(sys.argv[1]), seeds(sys.argv[2]), "--plant" in sys.argv
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("commit first: a kept seed names the commit it ran at")
    commit = git("rev-parse", "HEAD")
    folder.mkdir(parents=True, exist_ok=True)
    path = lambda s: folder / f"seed_{s}.json"  # noqa: E731
    for s in block:
        if path(s).exists() and (json.loads(path(s).read_text())["commit"], json.loads(path(s).read_text())["plant"]) != (commit, plant):
            raise SystemExit(f"{path(s)} is another commit's or another calendar's: use another folder")

    def run(seed):
        if path(seed).exists():
            return
        r = subprocess.run([sys.executable, __file__, "--one", str(seed), *(["--plant"] if plant else [])], capture_output=True, text=True,
                           env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        if r.returncode:
            raise RuntimeError(f"seed {seed}: {r.stderr[-600:]}")
        part = path(seed).with_suffix(".part")
        part.write_text(json.dumps(json.loads(r.stdout.splitlines()[-1]) | {"commit": commit}))
        part.replace(path(seed))
    print(f"{len(block)} seeds, {sum(path(s).exists() for s in block)} already kept, on {commit}{', the planted calendar' if plant else ''}", flush=True)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(run, block))
    found = [json.loads(path(s).read_text()) for s in block]
    print(f"{'':16}" + "".join(f"{r + ' mean':>14}{'std errors':>12}{'seeds':>7}" for r in READINGS))
    for k in [*found[0]["tilt"], "December"]:
        print(f"{k:16}" + "".join(f"{m:14.2%}{z:12.1f}{len(xs):7d}" for xs in (read(found, r, k) for r in READINGS) for m, z in [in_errors(xs)]))
    for r in READINGS:
        bad = verdict(found, r)
        print(f"{r}: " + ("a season: " + "; ".join(bad) if bad else "chance: no month past its limit"))
    print("January without the window's first year, recorded and not judged:")
    for k in (f"{cat} Jan" for cat in CATEGORIES):
        print(f"{k:16}" + "".join(f"{m:14.2%}{z:12.1f}{len(xs):7d}" for xs in (read(found, r + LATER, k) for r in READINGS) for m, z in [in_errors(xs)]))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1] == "--one":
        planted, number = "--plant" in sys.argv, int(sys.argv[2])
        sys.argv = sys.argv[:1]                                                     # promo_response reads the command line
        sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
        if planted:
            favour_a_month()
        print(json.dumps(one(number, planted)))
    else:
        main()
