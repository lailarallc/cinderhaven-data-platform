"""Other sellers' listings of the brand's sizes on Amazon, the Buy Box they take and the price monitor that reads them (plan U11, slice 11a, build c).

seed_marketplace.py writes the rows, in every world: these are ordinary ones, behind no switch. Two kinds of listing, one reseller each:

- **Under the brand's price** (A11.33, A11.34). It takes the Buy Box for as long as it is up, so A11.02's 95% says how many there are and nothing else does.
  One on a size at a time. No draw of lost days stands apart from the listings.
- **Standing** (A11.35): up for as long as the size is on sale. It never asks less than the brand does on Amazon or on its own site, so it takes nothing and
  the monitor stays quiet on it.

The monitor reads every listing up on a Saturday, the day each week of raw.amazon_buy_box ends, against the own site's everyday price (A3.12, from 2023). From
2025 a listing under the size's advertised-price policy has a notice on the first reading that finds it (A3.13's ladder). Before that there is no policy, so
there is no violation: only the price gap. On the same Saturdays from 2025 it reads the own site's everyday prices against that policy
(seed_map_policy.everyday).

Nothing is known of a listing before the window opens, so one already up is listed from the day it is first seen. How many units it holds is in no row: empty."""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from datetime import date, timedelta
from typing import NamedTuple

import seed_map_policy
from seed_config import IN_CATALOGUE_FROM, keyed_rng
from seed_ladder import CENTS, PERCENT
from seed_plant_stockouts import WEEK_DAYS, week_ending

LISTING_SEED = 971           # a listing under the brand's price: a stream for each size and week
STANDING_SEED = 972          # which sizes have standing listings: a stream for each size
MOVED_SEED = 973             # the day an order moves to: a stream for each order
HELD = 0.95                  # A11.02: the share of the time the brand holds the Buy Box
LASTS = (7, 14, 21)          # A11.33 (owner, 2026-12-24): days one listing under the brand's price is up: least, usual, most
UNDER = (10, 15, 20)         # A11.34 (owner, 2026-12-24): % under the brand's Amazon price: least, usual, most
OFFERS = 2.2                 # A11.35: sellers on a listing on an ordinary day, the brand's own among them
CURE_DAYS = 30               # A3.13: from the notice to the delisting request
HALVES = 2
SHARE_PLACES = 4             # raw.amazon_buy_box holds a share to four places
WEEK = timedelta(days=WEEK_DAYS)
DAY = timedelta(days=1)

COLUMNS = {
    "raw.amazon_3p_listings": ["listing_id", "sku", "seller_name", "listed_date", "delisted_date", "listed_price", "units_listed"],
    "raw.amazon_buy_box": ["sku", "week_ending", "buy_box_share"],
    "raw.map_price_monitor": list(seed_map_policy.READING_COLUMNS),
}


class Listing(NamedTuple):
    """One reseller's offer on one size. `gone`: the first day it is no longer up; None while it is still up on the window's last day."""
    first: date
    sku: str
    cents: int
    gone: date | None = None
    units: int | None = None

    def up(self, day: date) -> bool:
        return self.first <= day and (self.gone is None or day < self.gone)


class Size(NamedTuple):
    """What the listings read of a size: the brand's price on Amazon and on its own site, in cents, and its days on sale in the window."""
    amazon: int
    own_site: int
    days: Sequence[date]


class Found(NamedTuple):
    listings: list[Listing]
    refused: int                         # listings the calendar has no room for (`no_room`)


# ---------------------------------------------------------------- the listings
def chance() -> float:
    """The chance that a listing under the brand's price goes up on a size on a day it has none: what leaves the brand HELD of the days when each lasts
    LASTS' usual length."""
    return 1 / (1 + LASTS[1] * HELD / (1 - HELD))


def offers_under(sku: str, since: date, until: date) -> Iterator[tuple[date, int, float]]:
    """(first day, days up, share under the brand's price) of each one that goes up on `sku` from `since` to the day before `until`. Both ranges are read as
    a peak at the usual value that falls to nothing at the ends (ruling 20261225-0200). A week's draws are its own, used or not."""
    (short, usual, long), (least, middle, most), p = LASTS, UNDER, chance()
    free, week = since, week_ending(since)
    while week - WEEK + DAY < until:
        rng = keyed_rng(LISTING_SEED, sku, week)
        draws = [rng.random() for _ in range(WEEK_DAYS)]
        days = short + rng.randint(0, usual - short) + rng.randint(0, long - usual)
        depth = rng.triangular(least, most, middle) / PERCENT
        for i, x in enumerate(draws):
            day = week - WEEK + DAY * (i + 1)
            if free <= day < until and x < p:
                yield day, days, depth
                free = day + days * DAY
                break                    # it is up into the next week at least
        week += WEEK


def lost_days(listings: Sequence[Listing], sizes: dict[str, Size]) -> dict[str, set[date]]:
    """{size: the days on sale on which a listing under the brand's price is up}: the days the Buy Box is lost."""
    out: dict = {sku: set() for sku in sizes}
    for x in listings:
        size = sizes[x.sku]
        if x.cents < size.amazon:
            last = x.gone or size.days[-1] + DAY
            out[x.sku] |= {x.first + i * DAY for i in range((last - x.first).days)}.intersection(size.days)
    return out


def whole_weeks(days: set[date]) -> set[date]:
    """Those of `days` in a week that is in `days` from its Sunday to its Saturday."""
    n = Counter(map(week_ending, days))
    return {d for d in days if n[week_ending(d)] == WEEK_DAYS}


def no_room(lost: set[date], days: Sequence[date], span: Callable[[date], object]) -> bool:
    """Whether some `span` of the size's days (a month, on one side of Amazon's peak dates) is wholly in weeks lost whole. Its orders would have no day of
    that span to go to."""
    gone = whole_weeks(lost)
    return bool({span(d) for d in gone} - {span(d) for d in days if d not in gone})


def undercutting(sku: str, size: Size, span: Callable[[date], object]) -> Found:
    """The size's listings under the brand's price. One that would leave a span with no room is refused, and none is drawn in its place."""
    since, start, until = min(IN_CATALOGUE_FROM[sku], size.days[0]), size.days[0], size.days[-1] + DAY
    kept, refused = [], 0
    for first, days, depth in offers_under(sku, since, until):
        gone = first + days * DAY
        if gone <= start:
            continue
        x = Listing(max(first, start), sku, round(size.amazon * (1 - depth)), gone if gone < until else None)
        if no_room(lost_days([*kept, x], {sku: size})[sku], size.days, span):
            refused += 1
        else:
            kept.append(x)
    return Found(kept, refused)


def standing(sizes: dict[str, Size]) -> list[Listing]:
    """The other sellers' listings. A11.35's average less the brand's own and the ones under its price, over the sizes. Its median is the brand alone, so
    more than half the sizes have none; the most that leaves room for do, dealt as evenly as they go (session reading, for review)."""
    many = round(len(sizes) * (OFFERS - 1 - (1 - HELD)))
    those = sorted(sizes, key=lambda s: (keyed_rng(STANDING_SEED, s).random(), s))[:(len(sizes) - 1) // HALVES]
    return [Listing(sizes[s].days[0], s, max(sizes[s].amazon, sizes[s].own_site)) for s in (those[i % len(those)] for i in range(many))]


def draw(sizes: dict[str, Size], span: Callable[[date], object]) -> Found:
    """Every ordinary listing of the window. A size that leaves the catalogue takes its listings with it."""
    under = [undercutting(sku, size, span) for sku, size in sizes.items()]
    last = max(size.days[-1] for size in sizes.values())
    found = [*standing(sizes), *(x for f in under for x in f.listings)]
    left = {sku: size.days[-1] + DAY for sku, size in sizes.items() if size.days[-1] < last}
    return Found(sorted(x if x.gone else x._replace(gone=left.get(x.sku)) for x in found), sum(f.refused for f in under))


# ---------------------------------------------------------------- the orders of a week lost whole
def new_day(sku: str, pack: int, day: date, nth: int, size: Size, lost: set[date], span: Callable[[date], object]) -> date:
    """The day the `nth` order of `pack` jars on `day` is placed on instead: any of its span's days on sale that is in no week lost whole."""
    return keyed_rng(MOVED_SEED, sku, pack, day, nth).choice([d for d in size.days if span(d) == span(day) and d not in lost])


# ---------------------------------------------------------------- the rows
def numbered(listings: Sequence[Listing]) -> dict[str, Listing]:
    """{listing id: listing}, numbered by first day. Every listing is numbered here, ordinary or not, so neither its id nor its seller's name says more."""
    return {f"LST-{i:04d}": x for i, x in enumerate(sorted(listings, key=lambda x: (x.first, x.sku, x.cents, x.gone or date.max)), 1)}


def seller(listing_id: str) -> str:
    """Resellers have no real name here: each is the number of its listing."""
    return f"Reseller {listing_id.rpartition('-')[2]}"


def buy_box(listings: Sequence[Listing], sizes: dict[str, Size]) -> list[tuple]:
    """raw.amazon_buy_box: a row for each week a size is on sale all seven days of. Its share is its held days over seven."""
    lost, out = lost_days(listings, sizes), []
    for sku, size in sizes.items():
        for week, n in sorted(Counter(map(week_ending, size.days)).items()):
            if n == WEEK_DAYS:
                out.append((sku, str(week), round(sum(week_ending(d) == week for d in size.days if d not in lost[sku]) / WEEK_DAYS, SHARE_PLACES)))
    return out


def readings(listed: dict[str, Listing], sizes: dict[str, Size]) -> list[tuple]:
    """raw.map_price_monitor's rows with no id yet: every listing up on a week's Saturday against the own site's everyday price. It fires when it is lower."""
    out = []
    for i, x in listed.items():
        size = sizes[x.sku]
        day = week_ending(x.first)
        while day <= size.days[-1] and x.up(day):
            out.append((x.sku, str(day), "3p_vs_dtc", x.cents / CENTS, size.own_site / CENTS, i, None, x.cents < size.own_site))
            day += WEEK
    return out


def ladder(notice: date, gone: date | None) -> str:
    """A3.13's: a notice, 30 days to cure, a delisting request."""
    cured = notice + CURE_DAYS * DAY
    said = f"notice sent {notice}"
    if gone is None:
        return said
    return f"{said}, listing gone within the {CURE_DAYS}-day cure" if gone <= cured else f"{said}, delisting requested {cured}"


def losses(listed: dict[str, Listing], sizes: dict[str, Size], read: Sequence[tuple], policy: Sequence[tuple], account: str) -> list[tuple]:
    """raw.marketplace_events' rows with no id yet: a buy_box_loss for each listing under the brand's price, on its first day. `policy`: raw.map_policy's."""
    asked, notice = {sku: (since, price) for sku, since, price in policy}, defaultdict(lambda: date.max)
    for sku, day, _basis, price, _own, i, *_ in read:
        since, least = asked[sku]
        if date.fromisoformat(day) >= since and price < least:
            notice[i] = min(notice[i], date.fromisoformat(day))
    return [(account, str(x.first), "buy_box_loss", x.sku, None, None, ladder(notice[i], x.gone) if i in notice else None, f"Buy Box lost to listing {i}")
            for i, x in listed.items() if x.cents < sizes[x.sku].amazon]


def rows(listings: Sequence[Listing], sizes: dict[str, Size], account: str) -> tuple[dict[str, list[tuple]], list[tuple]]:
    """({table: its rows}, the loss events with no id yet)."""
    listed = numbered(listings)
    read = readings(listed, sizes)
    return ({"raw.amazon_3p_listings": [(i, x.sku, seller(i), str(x.first), x.gone and str(x.gone), x.cents / CENTS, x.units) for i, x in listed.items()],
             "raw.amazon_buy_box": buy_box(listings, sizes),
             "raw.map_price_monitor": seed_map_policy.numbered([*read, *seed_map_policy.everyday()])},
            losses(listed, sizes, read, seed_map_policy.policy(), account))
