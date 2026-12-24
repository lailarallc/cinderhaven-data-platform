"""What moves if the chains change their lists at their spring and fall reviews (A7.10, A7.08) and not on quarter firsts.
A sizing for the owner, 2026-12-24: nothing here is built. PYTEST_DONT_REWRITE

    python docs/sizing/list_reviews.py plan                 # the changes by date, from the shelf plan alone
    python docs/sizing/list_reviews.py run VARIANT WORLDS [SKIP]   # on GitHub, by-hand.yml; "spread" for A11.21's reading

No row gives a month. Spring is read as 1 April and fall as 1 October, the shelf plan's own quarter firsts. The variants:
  growth    A7.26's yearly growth at Walmart, Kroger, Whole Foods and Regional arrives on 1 April, not 1 January
  refills   the same, and a slot that empties between reviews stays empty until the next one
  launches  the same, and the pinned trial's launches, their delistings and their exits wait for the next review
Not moved: the brand's own yearly prune (A11.26's annual planning cycle) and the independents, who take a size at any time (A10.18).

Each world is worked out by tests/shelf_expectation.py on its own seeds, so a variant is compared with the same world today. It is
read twice: at A7.03's pace as it stands, and with the pace re-derived so that each chain's year sells what it sells today."""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
VARIANTS = ("today", "growth", "refills", "launches")
CHAINS = ("Walmart", "Kroger", "WF", "Sprouts", "Regional")
REVIEWS = (1, 3)                 # the quarters whose first day is a review
FIRST_SEED = 2400                # shelf_expectation's


def shift_trial(b) -> None:
    """The trial's launches, and every delisting and exit of a launch, moved to the next review."""
    trial = b.trial()
    wait = lambda q: q + (q % 4 not in REVIEWS)  # noqa: E731
    by = {x["id"]: wait(x["quarter"]) - x["quarter"] for x in trial["launches"]}
    for x in trial["launches"]:
        x["quarter"] += by[x["id"]]
    for x in trial["listings"]:
        k = by.get(x["id"], 0)
        for row in x["listings"]:
            row[1] += k
            if row[2] is not None and row[2] >= 0:
                gone = wait(row[2] + k + (row[3] != "cut"))
                row[2] = gone - (row[3] != "cut")
    trial["pace"] = [(i, [[q + by.get(i, 0), r] for q, r in rows]) for i, rows in trial["pace"]]
    for x in trial["exits"]:
        if x["id"] in by:
            x["quarter"] = wait(x["quarter"] + by[x["id"]] + 1) - 1


def apply(variant: str) -> None:
    """Changes the seeders' shelf plan in this process alone. The plan's rules are shelf_plan.chain_shelf's."""
    if variant == "today":
        return
    import realism_bundle
    if variant == "launches":
        shift_trial(realism_bundle.load())
    import shelf_plan as sp
    from seed_config import ASSORTMENT_COUNTS, BANNER_ASSORTMENT, CLUB_FROM, DISCONTINUED, LAUNCHED_2022, quarter_start

    def chain_shelf(chain):
        if chain == "Costco":
            return [(s, CLUB_FROM, None, "start") for s in BANNER_ASSORTMENT[chain]]
        speed, counts, order = sp.velocity()[-1], ASSORTMENT_COUNTS[chain], sp._order(chain)
        launches = {s: d for (c, s), d in sp.launch_listings().items() if c == chain}
        drops = {s: d for (c, s), d in sp.cohort_delists().items() if c == chain}
        open_q = next(t for t in range(3) if counts[t]) * 4
        on, used, out = {}, set(), []
        for q in range(open_q, 12):
            day, t = quarter_start(q), q // 4
            size = counts[t - 1] if q % 4 < REVIEWS[0] and t and counts[t - 1] else counts[t]
            for s in sorted(on):
                ends = [d for d in (launches.get(s, (None, None))[1], drops.get(s), DISCONTINUED.get(s)) if d]
                if ends and min(ends) <= day:
                    out.append((s, on[s][0], day, on.pop(s)[1]))
            for s in sorted(s for s, (first, _g) in launches.items() if first == day):
                if len(on) >= size:
                    slow = min((x for x in on if x not in LAUNCHED_2022 and x not in launches), key=lambda x: (speed(x, q, chain), x))
                    out.append((slow, on[slow][0], day, on.pop(slow)[1]))
                on[s] = (day, "launch")
                used.add(s)
            if variant != "growth" and q != open_q and q % 4 not in REVIEWS:
                continue
            for s in order:
                if len(on) >= size:
                    break
                if s not in used and day < DISCONTINUED.get(s, date.max):
                    on[s] = (day, "start" if q == open_q else "filled")
                    used.add(s)
        return sorted(out + [(s, first, None, why) for s, (first, why) in on.items()], key=lambda r: (r[1], r[0]))
    sp.chain_shelf = chain_shelf


def grid() -> dict:
    """{chain y1..3: door-SKU-weeks on the list}, the sum A7.03's pace is multiplied by."""
    from bisect import bisect_left

    import seed_config as c
    import seed_scan_data as scan
    import seed_shared
    rows, keep = {}, seed_shared.copy_rows
    seed_shared.copy_rows = lambda cur, table, cols, data: rows.__setitem__(table, data)
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    seed_shared.copy_rows = keep
    chain = {s["store_id"]: s["banner"] for s in stores}
    weeks, out = scan.get_week_endings(c.WINDOW_START, c.WINDOW_END), Counter()
    edge = [0] + [next(i for i, w in enumerate(weeks) if w.year == y) for y in (2024, 2025)] + [len(weeks)]
    day = lambda x: x if x is None or isinstance(x, date) else date.fromisoformat(x)  # noqa: E731
    for _sku, store, first, gone in rows["raw.distribution_log"]:
        i, j = bisect_left(weeks, day(first)), len(weeks) if gone is None else bisect_left(weeks, day(gone))
        for t in range(3):
            out[f"{chain[store]} y{t + 1}"] += max(0, min(j, edge[t + 1]) - max(i, edge[t]))
    return dict(out)


def one(variant: str, seed: int, dark: str, was: str) -> dict:
    """This process's world, or its grid alone when there is no `dark`."""
    apply(variant)
    if not dark:
        return grid()
    if dark == "spread":
        import shelf_expectation as sx
        return sx.spread_sums()
    import realism_bundle
    import shelf_expectation as sx
    if was:
        b, now, then = realism_bundle.load(), grid(), json.loads(was)
        pace = b.constant("group10_floors", "banner_velocity")()
        held = [{k: v * then[f"{k} y{t + 1}"] / now[f"{k} y{t + 1}"] if now.get(f"{k} y{t + 1}") else v for k, v in pace[t].items()}
                for t in range(3)]
        b._overrides["constant", "group10_floors", "banner_velocity"] = lambda: held
    return sx.world(seed, "", json.loads(Path(dark).read_text(encoding="utf-8")))


def spread(variant: str, worlds: int) -> None:
    """A11.21's reading at the account, on the same worlds today and under the variant."""
    import shelf_expectation as sx
    seeds = [str(s) for s in range(FIRST_SEED, FIRST_SEED + worlds)]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        got = dict(zip(seeds, pool.map(lambda s: ask(variant, s, "spread"), seeds)))
    was = {s: sx.load()["spread"][s] for s in seeds}
    print(f"{variant}: A11.21's spread at the account, {worlds} worlds:", " / ".join(f"{v:.4f}" for v in sx.account_spread(was)),
          "->", " / ".join(f"{v:.4f}" for v in sx.account_spread(got)))


def ask(variant, seed, dark="", was="") -> dict:
    r = subprocess.run([sys.executable, __file__, "one", variant, str(seed), dark, was], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    if r.returncode:
        raise RuntimeError(f"{variant} seed {seed}: {r.stderr[-1500:]}")
    return json.loads(r.stdout.splitlines()[-1])


def show_plan() -> None:
    for v in VARIANTS:
        r = subprocess.run([sys.executable, __file__, "dates", v], capture_output=True, text=True)
        print(v, r.stdout.splitlines()[-1] if not r.returncode else r.stderr[-1500:])


def dates(variant) -> dict:
    apply(variant)
    import shelf_plan as sp
    on, off = Counter(), Counter()
    for ch in CHAINS:
        for _s, first, gone, why in sp.chain_shelf(ch):
            on[f"{first:%m-%d}"] += first > date(2023, 1, 1)
            if gone:
                off[f"{gone:%m-%d}"] += 1
    return {"listed after the first day": dict(sorted(on.items())), "off": dict(sorted(off.items()))}


def run(variant: str, worlds: int, skip: int = 0) -> None:
    import shelf_expectation as sx
    seeds = range(FIRST_SEED + skip, FIRST_SEED + skip + worlds)
    today = sx.load()["worlds"]
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(os.cpu_count()) as pool:
        dark = Path(folder) / "dark.json"
        dark.write_text(json.dumps(sx.darkness()), encoding="utf-8")
        check = ask("today", FIRST_SEED, str(dark))
        print("the fixture's first world is this code's:", check == today[str(FIRST_SEED)])
        was, now = pool.submit(ask, "today", FIRST_SEED), pool.submit(ask, variant, FIRST_SEED)
        was, now = was.result(), now.result()
        for t in (1, 2, 3):
            a, b = (sum(v for k, v in g.items() if k.endswith(f"y{t}")) for g in (was, now))
            print(f"door-SKU-weeks y{t}: {a:,} -> {b:,} ({b / a - 1:+.2%}); " + ", ".join(
                f"{k[:-3]} {now[k] / was[k] - 1:+.1%}" for k in sorted(was) if k.endswith(f"y{t}") and now[k] != was[k]))
        for words, held in (("A7.03's pace as it stands", ""), ("the pace re-derived, each chain selling what it sells today", json.dumps(was))):
            got = list(pool.map(lambda s: ask(variant, s, str(dark), held), seeds))
            print(f"-- {words}, {worlds} worlds")
            for k in sx.KEYS:
                gap = [g[k] - today[str(s)][k] for g, s in zip(got, seeds)]
                a = statistics.fmean(today[str(s)][k] for s in seeds)
                print(f"{k}: {a:.4f} -> {a + statistics.fmean(gap):.4f}, moves {statistics.fmean(gap):+.4f} "
                      f"(se {statistics.stdev(gap) / len(gap) ** 0.5:.4f})")


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    if what == "one":
        print(json.dumps(one(rest[0], int(rest[1]), rest[2], rest[3])))
    elif what == "dates":
        print(json.dumps(dates(rest[0])))
    elif what == "spread":
        spread(rest[0], int(rest[1]))
    elif what == "plan":
        show_plan()
    else:
        run(rest[0], *map(int, rest[1:]))
