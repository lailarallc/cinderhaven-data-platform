"""Seasonality (plan U10, origin-R3): A7.19's Census grocery index, with its lift for three categories.

A day's level is its month's index over the month's days, times the category's lift in the lifted months. Scan reads a
product's week; the order seeders read a day's level for the whole catalogue and pick an order's products by their lifts.
The own site keeps A8.17's shape (group 8), and Amazon's months are group 9's.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from functools import lru_cache
from statistics import fmean

from seed_config import ALL_PRODUCTS, ALL_SKUS, catalogue_on

#: A7.19's overlay, percent by category, and the months it covers. No lift names dried goods, the spice or snacks.
OVERLAY = {"sauces": 20, "gifting": 25, "condiments": 10}
OVERLAY_MONTHS = {"sauces": (5, 6, 7, 8), "gifting": (11, 12), "condiments": (5, 6, 7)}
#: a product's category, by its catalogue kind: honey, maple and oils are the row's gifting
CATEGORY = {"sauce": "sauces", "condiment jar": "condiments", "condiment tub": "condiments",
            "honey": "gifting", "maple": "gifting", "oil": "gifting"}
PEAK = (11, 12)                          # the months A7.19's fill dip covers
WEEK = timedelta(weeks=1).days
PERCENT = 100

_KIND = {p["sku"]: p["kind"] for p in ALL_PRODUCTS}


@lru_cache(maxsize=None)
def _index() -> tuple[float, ...]:
    import realism_bundle  # deferred, as in seed_ladder
    return tuple(realism_bundle.load().constant("group9_ledger", "A719_INDEX"))


def lift(sku: str, month: int) -> float:
    cat = CATEGORY.get(_KIND[sku])
    return 1 + OVERLAY[cat] / PERCENT if cat and month in OVERLAY_MONTHS[cat] else 1.0


def baseline(d: date) -> float:
    """The index on one day: its month's, over the days the month has."""
    return _index()[d.month - 1] / monthrange(d.year, d.month)[1]


def day_index(sku: str, d: date) -> float:
    return baseline(d) * lift(sku, d.month)


def week_index(sku: str, end: date) -> float:
    return fmean(day_index(sku, end - timedelta(days=i)) for i in range(WEEK))


@lru_cache(maxsize=None)
def _catalogue_lift(month: int) -> float:
    return fmean(lift(p["sku"], month) for p in ALL_SKUS)


def order_level(d: date) -> float:
    """A day's level over the whole catalogue, so each category's orders keep its own months."""
    return baseline(d) * _catalogue_lift(d.month)


def peak_share() -> float:
    """The peak months' share of a year's orders."""
    by_month = [i * _catalogue_lift(m) for m, i in enumerate(_index(), 1)]
    return sum(by_month[m - 1] for m in PEAK) / sum(by_month)


def pick(rng, count: int, d: date) -> list[dict]:
    """`count` different products on sale on `d`, for an order placed then, each as likely as its lift."""
    return sorted(catalogue_on(d), key=lambda p: rng.random() ** (1 / lift(p["sku"], d.month)), reverse=True)[:count]
