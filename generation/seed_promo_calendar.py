"""The promo calendar (plan U11, origin-R8): A7.18's events, A3.10's depths, and the distributors' MCB windows.

Dates, types, depths and funding only. What an event sells, costs and deducts is slice 9's: `promo_cost` is written empty,
and nothing here reads a sale. seed_shared writes both tables, before every pipeline.

A retailer-year is A7.26's places on the shelf times A7.18's events a place, so a size on the list all year carries the row's
count and two sizes that share a place share it. An event starts and ends inside its size's listing, in whole scan weeks
(Sunday to Saturday), and one size runs one event at a time at a chain. A year's events are those whose first Saturday it holds.
An event may run over the year's end: no row says it stops there (owner queue 20261224-0705). The next year's keep off its tail.

How A7.18's durations are read (DECISIONS 2026-12-22):
- a TPR runs 2 to 4 weeks, at the natural chains too, and "feature week 1" is a feature's length: one week;
- a place's promoted weeks add up to the row's 12 to 20 (Kroger, Regional) or 8 to 12 (Whole Foods, Sprouts). The lengths
  are drawn evenly among all that do. Walmart's rollbacks have their own length and count, and no total in the row;
- Kroger starts an event with its 4-week ad cycle and Whole Foods with its month, one a cycle; the others start any week, each as
  likely as any other: the year is laid on a circle and turned by a week drawn evenly.
Costco has none: its rotation is the event.

`marks` says which events went wrong (A4.18). It is SWITCHED OFF (MARKS_ON), and seed_shared writes it to truth alone.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from functools import cache

import seed_case_pack
import seed_error_injection as injection
import shelf_plan
from seed_config import RETAILER_BANNER, RETAILERS, WINDOW_START, keyed_rng
from seed_ladder import account_targets
from seed_orders import dpi_doors, week_ends
from seed_season import WEEK

PROMO_SEED = 1200                        # each draw's own stream: this seed, what is drawn, the account and the year
MARK_SEED = 1203                         # each event's own stream: this seed, the account, the size and the first day
#: off until slice 9 is switched on: the response and the trade claims both read the marks, and neither runs without them
MARKS_ON = False
PHANTOM, DOUBLE_FUNDED = "phantom", "double_funded"
#: A7.18: events a size a year, by banner; MCB windows a size a year at a distributor
EVENTS = {"Kroger": (6, 8),  # mirror-exempt: A7.18 prints it; the bundle series it matches is A10.07's co-pack lead
          "Walmart": (3, 4), "WF": (4, 6), "Sprouts": (4, 6), "Regional": (8, 10)}
MCB_WINDOWS = 6
#: A7.18: weeks an event runs, shortest and longest, and a size's promoted weeks a year
WEEKS = {"TPR": (2, 4), "feature": (1, 1), "rollback": (4, 8)}
PROMOTED_WEEKS = {"Kroger": (12, 20), "Regional": (12, 20), "WF": (8, 12), "Sprouts": (8, 12)}
AD_CYCLE = {"Kroger": 4}                 # A7.18's weeks; Whole Foods' cycle is the calendar month
#: A3.10: % of events, and the depth's range in % off the everyday shelf
DEPTHS = {"TPR": (60, 10, 20), "feature": (30, 20, 30), "deep": (10, 30, 40)}
FUNDING = {"billback": 70, "off_invoice": 30}       # A3.24: % of grocery events, as A3.10 counts grocery (Walmart in it)
TRIES = 10_000                           # deals or layouts tried before the seeder stops: the rows no longer fit each other
BASIS = 10_000                           # every rate is drawn in hundredths of a percent, so no depth sits on two tiers
PERCENT = BASIS // 100
MONTHS = 12

EVENT_COLUMNS = ("promo_id", "sku", "retailer_id", "start_week", "end_week", "discount_depth_pct", "promo_type", "promo_cost",
                 "funding_mechanism")
WINDOW_COLUMNS = ("mcb_id", "sku", "distributor_id", "start_date", "end_date", "mcb_rate_pct")


# ---------------------------------------------------------------- the retailers' events
def year_weeks(year: int) -> list[date]:
    """The Sundays that open the year's scan weeks: a week belongs to the year of its Saturday."""
    return [w - timedelta(days=WEEK - 1) for w in week_ends() if w.year == year]


def places(banner: str, year: int, first_doors: date) -> list[list[tuple[str, date, date]]]:
    """The chain's places on the shelf in `year`, each as the sizes that held it in turn: (size, first day, last day). Its list
    is planned for the whole window, so nothing on it counts before its first year with doors (Sprouts' is 2024)."""
    opens, closes = date(year, 1, 1), date(year + 1, 1, 1) - timedelta(days=1)
    held: list[list] = []
    for sku, since, gone, _why in shelf_plan.chain_shelf(banner):          # by first day
        since, last = max(since, first_doors), gone - timedelta(days=1) if gone else date.max
        if since > closes or last < opens:
            continue
        free = next((p for p in held if p[-1][2] < since), None)
        if free is None:
            held.append([(sku, since, last)])
        else:
            free.append((sku, since, last))
    return held


def split(shares: dict[str, int], n: int) -> list[str]:
    """`n` events divided by `shares`, largest remainder: the mix holds to within one event in every retailer-year."""
    exact = {k: n * v / sum(shares.values()) for k, v in shares.items()}
    out = {k: int(v) for k, v in exact.items()}
    for k in sorted(exact, key=lambda k: out[k] - exact[k])[:n - sum(out.values())]:
        out[k] += 1
    return [k for k, m in out.items() for _ in range(m)]


def event_type(banner: str, tier: str) -> str:
    """Walmart's are rollbacks at any depth. A deep cut is a TPR elsewhere (start ruling 2)."""
    return "rollback" if banner == "Walmart" else "feature" if tier == "feature" else "TPR"


@cache
def ways(kinds: tuple[str, ...], low: int, high: int) -> int:
    """How many sets of lengths these events can run whose sum is `low` to `high`."""
    if not kinds:
        return int(low <= 0 <= high)
    a, b = WEEKS[kinds[0]]
    return sum(ways(kinds[1:], low - w, high - w) for w in range(a, b + 1))


def lengths(rng, kinds: tuple[str, ...], low: int, high: int) -> list[int]:
    """The events' weeks, every set with a sum in the range as likely as any other."""
    out = []
    for i, kind in enumerate(kinds):
        a, b = WEEKS[kind]
        options = list(range(a, b + 1))
        w = rng.choices(options, weights=[ways(kinds[i + 1:], low - x, high - x) for x in options])[0]
        out.append(w)
        low, high = low - w, high - w
    return out


def starts(rng, banner: str, weeks: list[date], runs: list[int]) -> list[int]:
    """The index of each event's first week, in `runs`' order, none overlapping: a cycle's first week, or any. Any means any: the events and the
    free weeks go round a circle, turned by a week drawn evenly, so one can open late in the year and end in the next."""
    if banner in AD_CYCLE:
        opens = list(range(0, len(weeks), AD_CYCLE[banner]))
    elif banner == "WF":
        month = [(w + timedelta(days=WEEK - 1)).month for w in weeks]
        opens = [i for i, m in enumerate(month) if i == 0 or m != month[i - 1]]
    else:                                                       # every layout of the events and the free weeks alike
        spare = len(weeks) - sum(runs)
        out = []
        for k, slot in enumerate(sorted(rng.sample(range(spare + len(runs)), len(runs)))):
            out.append(slot - k + sum(runs[:k]))
        turn = rng.randrange(len(weeks))
        return [(i + turn) % len(weeks) for i in out]
    return sorted(rng.sample(opens, len(runs)))


def lay_out(rng, banner: str, weeks: list[date], held: list[tuple[str, date, date]], kinds: tuple[str, ...], tails: dict[str, date]) -> list[tuple]:
    """One place's year: [(size, first week, last day, which of `kinds`)], by day, drawn again until each event sits inside the listing of the
    size that holds the place, and after `tails`, {size: the last day of its last event the year before}."""
    total = PROMOTED_WEEKS.get(banner, (0, len(weeks)))
    for _ in range(TRIES):
        runs = lengths(rng, kinds, *total)
        out = []
        for k, i in enumerate(starts(rng, banner, weeks, runs)):
            first, last = weeks[i], weeks[i] + timedelta(weeks=runs[k]) - timedelta(days=1)
            sku = next((s for s, since, until in held if since <= first and last <= until), None)
            if sku is None or first <= tails.get(sku, date.min):
                break
            out.append((sku, first, last, k))
        else:
            return sorted(out, key=lambda e: e[1])
    raise RuntimeError(f"{banner} {weeks[0]}: no layout of {kinds} fits {held}")


def account_year(retailer_id: str, year: int) -> list[tuple]:
    """[(size, account, first week, last day, depth, type, funding)] for one retailer-year."""
    def stream(what):
        return keyed_rng(PROMO_SEED, what, retailer_id, year)
    banner = RETAILER_BANNER[retailer_id]
    weeks, held = year_weeks(year), places(banner, year, date(min(account_targets(retailer_id)), 1, 1))
    tails = {e[0]: e[3] for e in account_year(retailer_id, year - 1)} if year - 1 in account_targets(retailer_id) else {}
    rng = stream("calendar")
    counts = [rng.randint(*EVENTS[banner]) for _ in held]
    tiers = split({k: v[0] for k, v in DEPTHS.items()}, sum(counts))
    total = PROMOTED_WEEKS.get(banner, (0, len(weeks)))
    for _ in range(TRIES):                                      # a hand of features alone cannot fill a place's weeks: deal again
        rng.shuffle(tiers)
        hands = [tiers[sum(counts[:i]):sum(counts[:i + 1])] for i in range(len(counts))]
        kinds = [tuple(event_type(banner, t) for t in h) for h in hands]
        if all(ways(k, *total) for k in kinds):
            break
    else:
        raise RuntimeError(f"{retailer_id} {year}: no deal of {len(tiers)} events reaches {total} promoted weeks at every place")
    depth, funding = stream("depth"), split(FUNDING, sum(counts))
    stream("funding").shuffle(funding)
    out = []
    for place, hand, kind in zip(held, hands, kinds):
        for sku, first, last, k in lay_out(rng, banner, weeks, place, kind, tails):
            _share, low, high = DEPTHS[hand[k]]
            out.append((sku, retailer_id, first, last, depth.randrange(low * PERCENT, high * PERCENT) / BASIS, kind[k],
                        funding.pop()))
    return out


def promotions() -> list[tuple]:
    """raw.promotions' rows, by date. `promo_cost` is empty: it needs the units an event sells (slice 9)."""
    events = [e for r in RETAILERS if RETAILER_BANNER[r["retailer_id"]] in EVENTS
              for year in sorted(account_targets(r["retailer_id"])) for e in account_year(r["retailer_id"], year)]
    events = seed_case_pack.match_event(events)              # disaster 1, off: Sprouts' price match
    events.sort(key=lambda e: (e[2], e[1], e[0]))
    return [(f"PROMO-{i:04d}", sku, account, first, last, depth, kind, None, funded)
            for i, (sku, account, first, last, depth, kind, funded) in enumerate(events, 1)]


# ---------------------------------------------------------------- the distributors' windows
def carried_months(stores: list[dict], listings: list[tuple], b) -> dict[tuple[str, str], list[date]]:
    """{(distributor, size): the months some door it serves lists the size from the first day to the last}. The doors are
    seed_orders': UNFI serves Whole Foods' too, and a fixed part of KeHE's are DPI's while DPI is an account."""
    serves = defaultdict(set)
    for s in stores:
        serves[s["store_id"]].add("DIST-UNFI" if s["banner"] == "WF" else s.get("distributor_id"))
    early = {store for _sku, store, since, _gone in listings if since.year == WINDOW_START.year}
    for store in dpi_doors(sorted(s for s, who in serves.items() if "DIST-KEHE" in who), early, b):
        serves[store].add("DIST-DPI")
    spans = defaultdict(set)
    for sku, store, since, gone in listings:
        for account in serves[store] - {None}:
            spans[account, sku].add((since, gone or date.max))
    out = {}
    for (account, sku), seen in sorted(spans.items()):
        firsts = [date(y, m, 1) for y in sorted(account_targets(account)) for m in range(1, MONTHS + 1)]
        nexts = [date(d.year + d.month // MONTHS, d.month % MONTHS + 1, 1) for d in firsts]
        out[account, sku] = [d for d, after in zip(firsts, nexts) if any(since <= d and gone >= after for since, gone in seen)]
    return out


def mcb_windows(stores: list[dict], listings: list[tuple], b) -> list[tuple]:
    """raw.distributor_mcb_windows' rows: A7.18's six a size a year, each opening a month of its own; a size listed part of a
    year has its part of the six. The allowance is A4.13's MCB rate. A window runs its opening month, first day to last (owner
    queue 20261222-2345, provisional: the source is in DECISIONS)."""
    low, high = b.constant("group10_floors", "A413_MCB")
    out = []
    for (account, sku), months in carried_months(stores, listings, b).items():
        for year in sorted({d.year for d in months}):
            here = [d for d in months if d.year == year]
            rng = keyed_rng(PROMO_SEED, "mcb", account, sku, year)
            for first in sorted(rng.sample(here, int(MCB_WINDOWS * len(here) / MONTHS + rng.random()))):
                after = date(first.year + first.month // MONTHS, first.month % MONTHS + 1, 1)
                out.append((sku, account, first, after - timedelta(days=1), rng.randint(round(low * BASIS), round(high * BASIS)) / BASIS))
    out.sort(key=lambda w: (w[2], w[1], w[0]))
    return [(f"MCB-{i:05d}", *w) for i, w in enumerate(out, 1)]


# ---------------------------------------------------------------- the events that went wrong
def mark(sku: str, account: str, first: date, b) -> str | None:
    """Whether this event never ran, or was funded twice: A4.18's two bands at their midpoints, as A4.31 is derived. One draw an event, keyed by
    what the event is and never by its number, so no other event moves it."""
    phantom, double = (sum(b.constant("group10_floors", n)) / len(b.constant("group10_floors", n)) for n in ("A418_PHANTOM", "A418_DOUBLE"))
    u = keyed_rng(MARK_SEED, account, sku, first).random()
    return PHANTOM if u < phantom else DOUBLE_FUNDED if u < phantom + double else None


def marks(events: list[tuple], windows: list[tuple], b) -> dict[str, str]:
    """{promo_id or mcb_id: its mark}. Only an event that is claimed for can be claimed for wrongly: a billback event or an MCB window
    (A4.31's two). An off-invoice allowance is on the invoice and nobody claims it. A world with no injected errors has no marks."""
    if not (MARKS_ON and injection.injecting()):
        return {}
    named = [dict(zip(EVENT_COLUMNS, e)) for e in events]
    claimed = [(e["promo_id"], e["sku"], e["retailer_id"], e["start_week"]) for e in named if e["funding_mechanism"] == "billback"]
    return {i: m for i, *key in claimed + [w[:4] for w in windows] if (m := mark(*key, b))}
