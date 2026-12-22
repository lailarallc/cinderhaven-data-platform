"""The plant's stockout weeks (A5.21): the draw, and the one calendar every reader shares (plan U10, for owner review).

A size is out at the plant for a whole week, Sunday to Saturday (the scan weeks' own convention), or it is not. Each
size-week is drawn on its own stream, keyed by the size and the week (principle 11), at one rate for the week's window
year (`drawn`): STOCKOUT_RATE once it is calibrated and registered, A5.21's share from the vendored bundle until then.
Nothing else is drawn here: no length, no depth, no season.

A drawn week is honoured only where the size's shelf can end it empty (owner, 2026-12-21: no short unless the shelf is
empty, so a size that cannot empty does not short). `seed_plant_calendar` decides that once, on what every channel's
orders stand at, before any shipment is written, and hands the answer to `settle`. A refused week is a week like any
other: nothing is shorted in it, and nothing makes up for it.

Who reads the calendar (`out`), all in seed_all.py's one process:
- the wholesale writers (`seed_retailer`, `seed_distributor`, `seed_small_accounts`). A line whose size is out in the week
  of its PO date ships none of it: that is the only fill failure they write (A5.21: a fill miss without a stockout week is
  a data defect, U11's);
- `seed_costing`, after them, which times production so the size's shelf is empty at the end of each of its weeks, and
  stops the run if the orders it reads are not the ones the calendar was settled on (`check`).
The PO date is the week, because costing takes a wholesale sale off the shelf on its PO date (owner, 2026-12-02: every
unit sold is made by its sale date).
"""
from __future__ import annotations

from datetime import date, timedelta

from seed_config import ALL_PRODUCTS, DISCONTINUED, WINDOW_START, keyed_rng

PLANT_STOCKOUT_SEED = 1040   # A5.21's size-weeks: a stream of their own (principle 11)
WEEK_ENDS_ON = 5             # Saturday, date.weekday()'s number: raw.scan_data's week_ending
WEEK_DAYS = 7

#: the shortfall reasons a plant stockout can carry. Never `carrier` (nothing left the dock) or `data_defect` (A5.21: a
#: fill miss with no stockout week is a data defect, U11's)
PLANT_CAUSES = ("allocation", "production")
#: the channels whose lines a plant stockout shorts: every other sale is made as it was sold
WHOLESALE = ("retailer", "distributor", "small_account")

#: The rate a size-week is drawn out at, by window year, and the calibration it came from: both set once, from what
#: `tests/ci_seeds.py plant` prints, never adjusted after (owner, 2026-12-22; tests/plant_rate.py). It is solved so that
#: the mean internal fill over the calibration worlds is A5.11's; A5.21's share is then what the rate builds. None: the
#: rate is not calibrated yet, and A5.21's share is the rate.
STOCKOUT_RATE: tuple | None = (0.0391, 0.0504, 0.0618)
STOCKOUT_RATE_FROM: dict | None = {
    'rate': [3.91, 5.04, 6.18],
    'se': [0.0214, 0.0228, 0.0191],
    'target_fill': [96.36325852036575, 95.2823145527501, 94.20137058513443],
    'fill': [96.3669, 95.2862, 94.2007],
    'fill_per_point': [-0.8967, -0.9016, -0.8813],
    'size_weeks_out': [3.1322, 4.5145, 5.6393],
    'size_weeks_drawn': [3.8886, 5.0132, 6.157],
    'refused_a_world': {'stock left at its end': [16.05, 9.54, 13.27], 'another week ends empty with it that is no part of its outage': [0.0, 0.0, 1.1], 'no run completes in it: the size is leaving the catalogue, or sells nothing later that needs one': [0.22, 0.15, 0.13]},
    'worlds': 30,
    'redraws': 50,
    'trials': 3,
    'spec_commit': 'cbd8518c100fb9b8f1e4b071fb466100fecac2ea',
    'bundle': '95d6fa0d7f89a5b7210fbd735d844f923130f25c384155ef61e59688fa0e227b',
    'commit': '172984d2080e7a92634a717460b9e0f622fc5ec1',
    'seeds': [3000, 3029],
    'digest': '7c24922b4e98f3fdb36376f1be98e1b9d2fcbb8c0857064d684cfe38a3cdae4a',
}

_SHARE: list | None = None
_CALENDAR: dict | None = None    # {size: the weeks it is out}, settled once a run
_STANDING: dict | None = None    # by_week() of the orders it was settled on
#: a size's first day in the catalogue; a chain may order it ahead (seed_costing.opens_on), before the plant has made any
_FROM = {p["sku"]: p["available_from"] for p in ALL_PRODUCTS}


def week_ending(day: date) -> date:
    """The Saturday that ends `day`'s week, as raw.scan_data's week_ending and costing's snapshots."""
    return day + timedelta(days=(WEEK_ENDS_ON - day.weekday()) % WEEK_DAYS)


def share(week: date) -> float:
    """The rate for the window year the week ends in (a week past the window is y3's)."""
    global _SHARE
    if _SHARE is None:
        import realism_bundle  # deferred, as seed_config's readers: generation/ is on every seeder's path
        _SHARE = list(STOCKOUT_RATE or realism_bundle.load().constant("group10_floors", "STOCKOUT"))
    return _SHARE[min(max(week.year - WINDOW_START.year, 0), len(_SHARE) - 1)]


def can_be_out(sku: str, week: date) -> bool:
    """May `sku` be drawn out in `week`? Never from the week a size leaves the catalogue: the plant no longer makes it
    (costing's last run is before that week), so selling out what is left is not a stockout. Nor before the week it enters
    the catalogue: nothing of it has been made, so its shelf has no week to end empty, and an order placed ahead ships
    from the launch build."""
    if sku in DISCONTINUED and week >= DISCONTINUED[sku]:
        return False
    return not (sku in _FROM and week < week_ending(_FROM[sku]))


def drawn(sku: str, day: date) -> bool:
    """Is `sku` drawn out at the plant in the week that holds `day`?"""
    week = week_ending(day)
    return can_be_out(sku, week) and keyed_rng(PLANT_STOCKOUT_SEED, sku, week).random() < share(week)


def by_week(sales: dict) -> dict:
    """{(size, week, wholesale?): units} of {size: [sale]}: what the calendar is settled on, and what costing must read."""
    units: dict = {}
    for sku, rows in sales.items():
        for x in rows:
            k = sku, week_ending(x["sold_on"]), x["channel"] in WHOLESALE
            units[k] = units.get(k, 0) + int(x["units"])
    return {k: n for k, n in units.items() if n}


def settle(calendar: dict, sales: dict) -> None:
    """Fix the run's calendar, {size: weeks out}, and the orders as they stand that it was worked out on."""
    global _CALENDAR, _STANDING
    _CALENDAR, _STANDING = {s: frozenset(w) for s, w in calendar.items()}, by_week(sales)


def check(sales: dict) -> None:
    """Stop the run unless `sales`, before any short, are the ones the calendar was settled on."""
    if _STANDING is None:
        raise RuntimeError("the plant's calendar is not settled: seed_all.py runs seed_plant_calendar before the orders")
    got = by_week(sales)
    off = sorted(k for k in got.keys() | _STANDING.keys() if got.get(k) != _STANDING.get(k))
    if off:
        raise RuntimeError(f"the plant's calendar was settled on other orders: {len(off)} size-weeks differ, {off[:3]}")


def out(sku: str, day: date) -> bool:
    """Is `sku` out at the plant in the week that holds `day`? The settled calendar's answer: the shelf ends it empty."""
    if _CALENDAR is None:
        raise RuntimeError("the plant's calendar is not settled: seed_all.py runs seed_plant_calendar before the orders")
    return week_ending(day) in _CALENDAR.get(sku, ())


def reason(rng, mix: dict) -> str:
    """A plant short's reason: one draw on `rng`, the account's own mix over the plant's causes alone."""
    causes = [c for c in PLANT_CAUSES if mix.get(c)]
    return rng.choices(causes, weights=[mix[c] for c in causes])[0]
