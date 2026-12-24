"""U11 slice 4, the promo calendar at seed 0: what was built beside its rows, and the figures no row gives, sized. Offline: the
seeder's own functions and the vendored registry, no database. Prints only:
    python docs/sizing/promo_calendar.py

1. Events by chain and year beside A7.18's band and A3.11's expected count, with promoted weeks.
2. Events by type, depth and funding.
3. A7.18's "feature week 1" read as a one-week feature (built) or as the ad in a TPR's first week.
4. MCB windows by distributor and year; the lengths weighed (a calendar month is built); the depth two rows can be read to give.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import pc_guard; pc_guard.require("a sizing")
import promo_calendar as pc
import realism_bundle
from seed_ladder import account_targets

EXPECTED = (233, 312.5, 330)                        # A3.11, y1 to y3
BINDING = {"WF": (47, 46, 44), "Sprouts": (45, 44, 42), "Regional": (41, 40, 38), "Kroger": (32, 31, 34),
           "Walmart": (34, 33, 32)}                 # A3.10: % off at which the shelf price meets wholesale
AVERAGE_MONTH = 365.25 / 12 / 7                     # weeks

b = realism_bundle.load()
w = pc.offline(b)
bad = {k: v for k, v in pc.problems(w, b).items() if v}
print("\nchecks:", bad or "clean")
events, windows = pc.events(w), pc.windows(w)
sizes = b.constant("group10_floors", "AUTH_ALL")

print("\n1. events, the row's band, promoted weeks a size")
for t, y in enumerate(pc.YEARS):
    here = [e for e in events if pc.year_of(e["first"]) == y]
    for a, name in pc.BANNERS.items():
        mine = [e for e in here if e["account"] == a]
        if mine:
            low, high = (n * sizes[name][t] for n in pc.rows()["events"][name])
            weeks = sum(map(pc.weeks_of, mine)) / sizes[name][t]
            print(f"  {y} {name:9} {len(mine):4}  band {low}-{high}  on {sizes[name][t]} sizes  {weeks:.1f} weeks a size")
    print(f"  {y} all       {len(here):4}  A3.11 expects {EXPECTED[t]}")

print("\n2. type, depth and funding")
for t, y in enumerate(pc.YEARS):
    here = [e for e in events if pc.year_of(e["first"]) == y]
    print(f"  {y} type {dict(Counter(e['type'] for e in here))}  depth {dict(Counter(pc.tier(e['depth']) for e in here))}"
          f"  funding {dict(Counter(e['funding'] for e in here))}")
    below = sum(e["depth"] * 100 > BINDING[pc.BANNERS[e["account"]]][t] for e in here)
    print(f"       deeper than A3.10's binding depth: {below} ({below / len(here):.1%})")

print("\n3. 'feature week 1' as the ad in a TPR's first week: a feature event would run 2 to 4 weeks, not 1")
features = [e for e in events if e["type"] == "feature"]
print(f"  {len(features)} feature events; +{len(features) * 2} promoted weeks at the TPR's middle length, on "
      f"{sum(map(pc.weeks_of, events))}, before the row's weekly totals cap them")

print("\n4. MCB windows")
print(" ", dict(sorted(Counter((x["account"], x["first"].year) for x in windows).items())))
for name, weeks in (("two weeks", 2), ("four weeks", 4), ("a calendar month", AVERAGE_MONTH), ("two months", 2 * AVERAGE_MONTH)):
    print(f"  length {name:17} a size is on deal {pc.rows()['windows'] * weeks / (365.25 / 7):.0%} of the year")
mid = {"A4.13's MCB rate": sum(pc.rows()["mcb"]) / 2,
       "A3.10's mix": sum(share * (low + high) / 2 for share, low, high in pc.rows()["depth"].values()) / 10_000}
dollars = defaultdict(float)
for a in pc.DISTRIBUTORS:
    for y, cents in account_targets(a).items():
        dollars[y] += cents / 100
for y, d in sorted(dollars.items()):
    line = "; ".join(f"{k} {m:.1%}: ${d / 2 * m:,.0f}" for k, m in mid.items())
    print(f"  {y} depth, half the distributors' ${d:,.0f} on deal (month windows, no lift): {line}")
