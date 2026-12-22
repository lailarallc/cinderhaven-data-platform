"""The plant's stockout weeks (A5.21), drawn before any order ships (plan U10, for owner review).

A size is out at the plant for a whole week, Sunday to Saturday (the scan weeks' own convention), or it is not. Each
size-week is drawn on its own stream, keyed by the size and the week (principle 11), at A5.21's share for the week's
window year, read from the vendored bundle. Nothing else is drawn here: no length, no depth, no season.

Who reads it (the manufacturer-stockout order, U18's partition row, routed to U10's start and not ruled there):
- the wholesale writers (`seed_retailer`, `seed_distributor`, `seed_small_accounts`) run first. A line whose size is out
  in the week of its PO date ships none of it: that is the only fill failure they write (A5.21: a fill miss without a
  stockout week is a data defect, U11's);
- `seed_costing` runs after them, and times production so the size's shelf is empty at the end of each of its weeks.
Both read this function; neither reads the other. The PO date is the week, because costing takes a wholesale sale off
the shelf on its PO date (owner, 2026-12-02: every unit sold is made by its sale date).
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

_SHARE: list | None = None
#: a size's first day in the catalogue; a chain may order it ahead (seed_costing.opens_on), before the plant has made any
_FROM = {p["sku"]: p["available_from"] for p in ALL_PRODUCTS}


def week_ending(day: date) -> date:
    """The Saturday that ends `day`'s week, as raw.scan_data's week_ending and costing's snapshots."""
    return day + timedelta(days=(WEEK_ENDS_ON - day.weekday()) % WEEK_DAYS)


def share(week: date) -> float:
    """A5.21's plant stockout share for the window year the week ends in (a week past the window is y3's)."""
    global _SHARE
    if _SHARE is None:
        import realism_bundle  # deferred, as seed_config's readers: generation/ is on every seeder's path
        _SHARE = list(realism_bundle.load().constant("group10_floors", "STOCKOUT"))
    return _SHARE[min(max(week.year - WINDOW_START.year, 0), len(_SHARE) - 1)]


def out(sku: str, day: date) -> bool:
    """Is `sku` out at the plant in the week that holds `day`? Never from the week a size leaves the catalogue: the plant
    no longer makes it (costing's last run is before that week), so selling out what is left is not a stockout. Nor before
    the week it enters the catalogue: nothing of it has been made, so its shelf has no week to end empty, and an order
    placed ahead ships from the launch build."""
    week = week_ending(day)
    if sku in DISCONTINUED and week >= DISCONTINUED[sku]:
        return False
    if sku in _FROM and week < week_ending(_FROM[sku]):
        return False
    return keyed_rng(PLANT_STOCKOUT_SEED, sku, week).random() < share(week)


def reason(rng, mix: dict) -> str:
    """A plant short's reason: one draw on `rng`, the account's own mix over the plant's causes alone."""
    causes = [c for c in PLANT_CAUSES if mix.get(c)]
    return rng.choices(causes, weights=[mix[c] for c in causes])[0]
