"""Which sizes each chain lists, and when (R4; ruled 2026-12-20, owner queue 20261220-0110).

The pinned trial decides where each launch is listed and when it leaves, and when a size leaves the catalogue. The platform
decides nothing of that again. A7.35's drawn order (BANNER_ASSORTMENT) decides the rest, and A7.26's count holds every day:

  - a launch takes a slot that is open that day (the year's growth, or one just left); with none open it displaces the
    slowest mature size at that account on this run seed's own velocity (A10.18);
  - a slot still open is filled the same day with the next size in the chain's order, never one removed there before.

An independent door carries its own drawn set. A launch goes to the number of doors group 9's slotting charges, in place of each
door's slowest size, until it leaves the catalogue."""
from __future__ import annotations

from datetime import date
from functools import lru_cache

from seed_config import (
    ALL_SKUS, ARCHETYPE_DISTRIBUTION, ASSORTMENT_COUNTS, BANNER_ASSORTMENT, CLUB_FROM, CLUB_SKUS, DISCONTINUED, LAUNCH_CODE,
    LAUNCHED_2022, PRUNED_SIZES, SCAN_SEED, SKU_ARCHETYPES, STORE_BANNERS, init_rng, quarter_start,
)

ACCOUNT_SEED = 385                      # each size's account factor at each chain, drawn before any shelf is planned
REFILL_SEED = 386                       # the sizes past the end of a chain's drawn order
LAUNCH_DOOR_SEED = 387                  # which independent doors take a launch, and what refills a door
QUARTERS = range(12)                    # mirror-exempt: the window's quarters, three years of four
BANNERS = ("Walmart", "Kroger", "WF", "Sprouts", "Regional", "independents")


def _bundle():
    import realism_bundle  # deferred, as in seed_ladder
    return realism_bundle.load()


def account_sigma(b=None) -> float:
    """The sigma each size's account factor is drawn at: A11.21's factor solved on the window's carried sets, read by name.
    SIGMA_ACCOUNT is A11.21's target for the spread a whole carried set leaves, not the factor (ruling 20261221-0030)."""
    return (b or _bundle()).printed("group11_compliance", "A11.21", "the factor on the window, row")[0]


def year_of(q: int) -> int:
    return q // 4


def launch_listings(b=None) -> dict:
    """{(chain, size): (first day, first day off it or None)} for the window's launches, as the trial ran them."""
    out = {}
    for x in (b or _bundle()).trial()["listings"]:
        if x["id"] in LAUNCH_CODE:
            for chain, q0, left, why in x["listings"]:
                gone = None if left is None else quarter_start(left + (why != "cut"))
                out[chain, LAUNCH_CODE[x["id"]]] = (quarter_start(q0), gone)
    return out


def cohort_delists(b=None) -> dict:
    """{(chain, size): first day off it} for a 2022 launch its chain drops inside the window."""
    b = b or _bundle()
    start = b.trial()["window_start"]["skus"]
    name = {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in start}
    return {(chain, name[x["id"]]): quarter_start(left + (why != "cut")) for x in b.trial()["listings"] if x["id"] in name
            for chain, _q0, left, why in x["listings"] if left is not None and left >= 0}


def cohort_setups(b=None) -> dict:
    """{(chain, size): the day it was set up there} for the 2022 launches still on that chain's shelf when the window opens."""
    b = b or _bundle()
    name = {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in b.trial()["window_start"]["skus"]}
    return {(chain, name[x["id"]]): quarter_start(q0) for x in b.trial()["listings"] if x["id"] in name
            for chain, q0, left, _why in x["listings"] if q0 < 0 and (left is None or left >= 0)}


@lru_cache(maxsize=None)
def velocity():
    """(multiplier, factor, speed). multiplier: {size: its national velocity, before any trend}. factor: {(size, chain): its
    account factor}. speed(size, quarter, chain): what it sells there in the middle of a quarter, its story included. A launch
    sells at the trial's ratio to the live median of its first quarter, and carries the trial's account factors where the
    trial lists it (ruled 2026-12-20)."""
    from seed_scan_data import catalogue_multiplier, story_trend  # deferred: it reads this module
    b = _bundle()
    sigma = account_sigma(b)
    cat = catalogue_multiplier(init_rng(SCAN_SEED), b.constant("group10_floors", "SIGMA_VELOCITY"))
    sizes = [p["sku"] for p in ALL_SKUS]
    rng = init_rng(ACCOUNT_SEED)
    factor = {(s, bn): rng.lognormvariate(-sigma * sigma / 2, sigma) for s in sizes + sorted(LAUNCH_CODE.values())
              for bn in BANNERS}
    factor |= {(p["sku"], "Costco"): rng.lognormvariate(-sigma * sigma / 2, sigma) for p in CLUB_SKUS}
    trial = b.trial()
    for x in trial["listings"]:
        if x["id"] in LAUNCH_CODE:
            factor |= {(LAUNCH_CODE[x["id"]], chain): eps for chain, eps in x["eps"].items()}

    def pace(sku, q, retailer=None):
        return cat[sku] if sku in launched else cat[sku] * story_trend(sku, retailer, (q + 0.5) / len(QUARTERS))

    def speed(sku, q, chain):
        return pace(sku, q, STORE_BANNERS[chain][0]) * factor[sku, chain]

    launched, ratio = {}, dict(trial["pace"])
    for x in trial["launches"]:
        q, sku = x["quarter"], LAUNCH_CODE[x["id"]]
        live = sorted(pace(s, q) for s in sizes + list(launched) if quarter_start(q) < DISCONTINUED.get(s, date.max))
        first, r = ratio[x["id"]][0]
        assert first == q, f"{sku}: its first reading is quarter {first}'s"
        cat[sku] = r * (live[(len(live) - 1) // 2] + live[len(live) // 2]) / 2
        launched[sku] = q
    return cat, factor, speed


def _order(chain: str) -> list[str]:
    """The chain's drawn order, then the sizes A7.35's weights would list next, on a stream of their own."""
    launch_account = chain in {c for c, _s in launch_listings()}
    order = list(BANNER_ASSORTMENT[chain])
    pool = sorted({p["sku"] for p in ALL_SKUS} - set(order) - set(LAUNCHED_2022) - (PRUNED_SIZES if launch_account else set()))
    rng = init_rng(REFILL_SEED)
    while pool:
        pick = rng.choices(pool, weights=[ARCHETYPE_DISTRIBUTION[SKU_ARCHETYPES[s]] for s in pool])[0]
        pool.remove(pick)
        order.append(pick)
    return order


@lru_cache(maxsize=None)
def chain_shelf(chain: str) -> list[tuple[str, date, date | None, str]]:
    """[(size, first day, first day off the list or None, what put it there: start, growth, launch or refill)]."""
    if chain == "Costco":                   # its accepted club packs, from the day they exist
        return [(s, CLUB_FROM, None, "start") for s in BANNER_ASSORTMENT[chain]]
    speed = velocity()[-1]
    counts, order = ASSORTMENT_COUNTS[chain], _order(chain)
    launches = {s: d for (c, s), d in launch_listings().items() if c == chain}
    drops = {s: d for (c, s), d in cohort_delists().items() if c == chain}
    open_q = next(t for t in range(3) if counts[t]) * 4 if any(counts) else 0
    on, used, out = {}, set(), []

    def add(sku, day, why):
        on[sku] = (day, why)
        used.add(sku)

    def take(sku, day):
        first, why = on.pop(sku)
        out.append((sku, first, day, why))

    for q in QUARTERS[open_q:]:
        day, size = quarter_start(q), counts[year_of(q)]
        for s in sorted(on):
            ends = [d for d in (launches.get(s, (None, None))[1], drops.get(s), DISCONTINUED.get(s)) if d]
            if ends and min(ends) <= day:
                take(s, day)
        before = counts[year_of(q) - 1] if q % 4 == 0 and q > open_q else size
        for s in sorted(s for s, (first, _gone) in launches.items() if first == day):
            if len(on) >= size:
                mature = [x for x in on if x not in LAUNCHED_2022 and x not in launches]
                take(min(mature, key=lambda x: (speed(x, q, chain), x)), day)
            add(s, day, "launch")
        for s in order:
            if len(on) >= size:
                break
            if s not in used and day < DISCONTINUED.get(s, date.max):
                add(s, day, "start" if q == open_q else "growth" if size > before and len(on) >= before else "refill")
    out += [(s, first, None, why) for s, (first, why) in on.items()]
    return sorted(out, key=lambda r: (r[1], r[0]))


def taking_doors(t: int, b=None) -> int:
    """The independent doors that take a new size in window year t: group 9's slotting(t) charges one case at each."""
    b = b or _bundle()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    return round(g10("AUTH_ALL")["independents"][t] * g10("A704_DOORS")["independents"][t] / g10("SKUS"))


def door_shelves(doors: list[dict]) -> list[tuple[str, str, date, date | None, str]]:
    """[(size, store, first day, first day off it or None, why)] for the independents. `doors`: [{store_id, start (its
    first day), order (its own drawn set, in order), counts by year from its entry year, entry}]."""
    speed = velocity()[-1]
    rng = init_rng(LAUNCH_DOOR_SEED)
    weight = {p["sku"]: ARCHETYPE_DISTRIBUTION[SKU_ARCHETYPES[p["sku"]]] for p in ALL_SKUS}
    first_day = {LAUNCH_CODE[x["id"]]: quarter_start(x["quarter"]) for x in _bundle().trial()["launches"]}
    on = {d["store_id"]: {} for d in doors}
    used = {d["store_id"]: set() for d in doors}
    out = []

    def take(store, sku, day):
        first, why = on[store].pop(sku)
        out.append((sku, store, first, day, why))

    for q in QUARTERS:
        day, t, end = quarter_start(q), year_of(q), quarter_start(q + 1)
        live = [d for d in doors if d["start"] < end and d["entry"] <= t]
        for d in live:
            for s in sorted(s for s in on[d["store_id"]] if DISCONTINUED.get(s, date.max) <= day):
                take(d["store_id"], s, day)
        for sku in (s for s, start in first_day.items() if start == day):
            ready = sorted(d["store_id"] for d in live if d["start"] <= day)
            taking = set(rng.sample(ready, min(len(ready), taking_doors(t))))
            for d in (d for d in live if d["store_id"] in taking):
                shelf = on[d["store_id"]]
                if len(shelf) >= d["counts"][t]:
                    mature = [x for x in shelf if x not in first_day]
                    take(d["store_id"], min(mature, key=lambda x: (speed(x, q, "independents"), x)), day)
                shelf[sku] = (day, "launch")
                used[d["store_id"]].add(sku)
        for d in live:
            shelf, seen = on[d["store_id"]], used[d["store_id"]]
            opened = not seen - set(first_day)
            came = max(day, d["start"])
            for s in d["order"]:
                if len(shelf) >= d["counts"][t]:
                    break
                if s not in seen and came < DISCONTINUED.get(s, date.max):
                    shelf[s] = (came, "start" if opened else "growth" if q % 4 == 0 else "refill")
                    seen.add(s)
            while len(shelf) < d["counts"][t]:
                pool = sorted(s for s in weight if s not in seen and came < DISCONTINUED.get(s, date.max))
                s = rng.choices(pool, weights=[weight[x] for x in pool])[0]
                shelf[s] = (came, "refill")
                seen.add(s)
    for store, shelf in on.items():
        out += [(s, store, first, None, why) for s, (first, why) in shelf.items()]
    return out
