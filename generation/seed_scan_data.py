"""Seed raw.scan_data on A7.26's grid (U9 origin-R5), and truth.outage_episodes.

Every authorized door-SKU-week is a row, zero-unit weeks included (the one-unit floors are retired). A row's
expected units are A7.03's solved velocity for its window year times the terms groups 10 and 11 register:

    A7.02  (store ACV / banner median ACV) ** 0.6, sublinear
    A10.16 the catalogue multiplier, log-normal at SIGMA_VELOCITY across the sizes, ranked by archetype
    A11.21 the account factor, SKU x banner, log-normal at A11.21's factor solved on the window's sets (shelf_plan.account_sigma)
    A11.27 the door term, log-normal at SIGMA_DOOR less the part A7.02's ACV term already carries
    A11.28 the week term, log-normal at SIGMA_WEEK, mean one
    A7.08  60% -> 100% over a new authorization's first 8 weeks on shelf. A launch its co-packer's hold makes late (A10.07) is on no
           shelf, and sells nothing, until its opening PO arrives at the account (seed_plant_hold.shelf_waits; ruling 20261225-1700)
    A7.14  supplier-caused outage episodes, log-normal at a 5-day median and 25% past two weeks, planted at
           A7.15's count; each one is a truth.outage_episodes row and removes its days from its weeks
    A7.19's season (seed_season), and the story trends below

and units are a Poisson draw on that rate. A7.15's went-dark pairs (seed_void_patterns.went_dark_cutoffs) are
chosen on the expected rows before the solve and have no rows after their cutoffs (owner, 2026-12-16). The level is solved per window year so the MEASURED mean equals A7.03:
Costco out (club shares no POS; its own units over its own door-SKU-weeks set its level), the distributor-served
independents weighted at A7.28's 0.60 on both sides, so their per-door rate is the others'. Dollars are units x
the banner's everyday shelf in the week's window year (R2, A3.08), or the promoted price where a store ran an event: seed_promo_response,
SWITCHED OFF, which also moves the expected rows before the solve.

STORY TRENDS: at-risk and fading sizes lose A2.09's share of their pace a year. A retailer's delist-risk and borderline sizes follow
A2.24 there instead. Levels are relative, so the solve absorbs them.

Requires seed_shared.py (stores, distribution_log, product_master).
"""
from __future__ import annotations

import functools
import io
import math
import statistics
from array import array
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from operator import mul

import psycopg2

import shelf_plan
import truth_writer
from catalogue_pace import solve_others
from seed_void_patterns import check_deletion_guard, never_stocked, still_listed, went_dark_count, went_dark_cutoffs
from seed_config import (
    ALL_PRODUCTS, ALL_SKUS, CLUB_SKUS, DATABASE_URL, LAUNCH_SKUS, WINDOW_START, WINDOW_END, init_rng, keyed_rng, SCAN_SEED, OUTAGE_SEED,
    SKU_ARCHETYPES, ARCHETYPE_VELOCITY_ORDER, RETAILER_BANNER,
    DELIST_RISK_SKUS, BORDERLINE_SKUS, STORE_ACV_LOG_SD, VOID_CURATED_SKUS, shelf_price, TRIAL_PACE,
    TRIAL_DECLINE,
)
from seed_season import week_index

CHUNK_SIZE = 50000
# Bulk load (owner, 2026-12-17): with its key, two references and two indexes in place, COPY checks and indexes
# 6.7M rows one at a time (513 s at seed 0); loaded bare and given the same constraints after, 26 s. The names and
# definitions are sql/raw_schema.sql's, so the table ends exactly as the DDL makes it.
DROP_LOAD_CONSTRAINTS = """
    ALTER TABLE raw.scan_data DROP CONSTRAINT IF EXISTS scan_data_sku_fkey,
        DROP CONSTRAINT IF EXISTS scan_data_store_id_fkey, DROP CONSTRAINT IF EXISTS scan_data_pkey;
    DROP INDEX IF EXISTS raw.idx_scan_data_store, raw.idx_scan_data_week;
"""
ADD_LOAD_CONSTRAINTS = """
    ALTER TABLE raw.scan_data ADD CONSTRAINT scan_data_pkey PRIMARY KEY (sku, store_id, week_ending),
        ADD CONSTRAINT scan_data_sku_fkey FOREIGN KEY (sku) REFERENCES raw.product_master(sku),
        ADD CONSTRAINT scan_data_store_id_fkey FOREIGN KEY (store_id) REFERENCES raw.stores(store_id);
    CREATE INDEX idx_scan_data_store ON raw.scan_data(store_id);
    CREATE INDEX idx_scan_data_week ON raw.scan_data(week_ending);
"""
A702_EXPONENT = 0.6          # A7.02: velocity ~ ACV ** 0.6
A708_RAMP_WEEKS = 8          # A7.08: a new item ramps 60% -> 100% over its first 8 weeks on shelf
A708_RAMP_FLOOR = 0.6
A714_MEDIAN_DAYS = 5.0       # A7.14: episode median, days


def get_week_endings(start: date, end: date) -> list[date]:
    """Saturday week-ending dates covering the window."""
    weeks = []
    current = start + timedelta(days=(5 - start.weekday()) % 7)
    while current <= end:
        weeks.append(current)
        current += timedelta(weeks=1)
    return weeks


def outage_rng(store: str, sku: str):
    """A7.14's outage episodes for one door-SKU, on a stream of their own keyed by the pair (principle 11): a change to a
    shelf list moves only the outages of the pairs it adds or removes, and the door terms and weekly units never move
    them."""
    return keyed_rng(OUTAGE_SEED, store, sku)


def carried_in(erng, per_day: float, sigma: float) -> list[tuple[int, int]]:
    """The outages under way as the window opens: [(days run before it, whole length in days)], exact, with no history
    length (U10, ruling 20261221-1055). Episodes starting at `per_day` and lasting K days leave Poisson(per_day * E[K - 1])
    still dark on a given day, each K length-biased and its age uniform over the K - 1 days that reach it. Drawn by
    thinning: the unrounded length-biased length at rate per_day * E[length], a point uniform along it, kept when that
    point falls in the K - 1 days."""
    out = []
    mean = A714_MEDIAN_DAYS * math.sqrt(math.exp(sigma * sigma))
    for _ in range(poisson(erng, per_day * mean)):
        length = erng.lognormvariate(math.log(A714_MEDIAN_DAYS) + sigma * sigma, sigma)
        days, at = max(1, int(round(length))), erng.random() * length
        if at < days - 1:
            out.append((int(at) + 1, days))
    return out


def days_out(spans: list[tuple[date, date]], weeks: list[date], first: int, last: int) -> dict[int, float]:
    """{week index: the share of its days dark} over a shelf's own weeks, from its episodes' first and last days."""
    out, week = {}, timedelta(weeks=1)
    for start, end in spans:
        i = max(first, (start - weeks[0]).days // week.days)
        while i < last and weeks[i] - week < end:
            lo, hi = max(start, weeks[i] - week + timedelta(days=1)), min(end, weeks[i])
            if hi >= lo:
                out[i] = min(1.0, out.get(i, 0.0) + ((hi - lo).days + 1) / week.days)
            i += 1
    return out


def poisson(rng, lam: float) -> int:
    """A Poisson draw: inversion below 30, the normal approximation above (club and the fastest doors). One uniform at any
    rate, zero included, so a week an outage darkens moves its own units and no later row's (principle 11)."""
    u = rng.random()
    if lam <= 0:
        return 0
    if lam >= 30:
        return max(0, int(round(statistics.NormalDist(lam, math.sqrt(lam)).inv_cdf(u))))
    x, p = 0, math.exp(-lam)
    s = p
    while u > s:
        x += 1
        p *= lam / x
        s += p
    return x


def catalogue_multiplier(rng, sigma: float) -> dict:
    """A10.16's spread across the 39 sizes. The nine the pinned trial paces (TRIAL_PACE) sell at its ratio to the whole
    catalogue's median; the others take log-normal draws at the sigma that leaves the whole at A10.16's
    (catalogue_pace), handed out by archetype rank (ARCHETYPE_VELOCITY_ORDER) so the stories keep their places. 39 values
    are drawn whatever is fixed, so no later draw moves."""
    skus = [p["sku"] for p in ALL_SKUS]
    others = solve_others(sigma, tuple(TRIAL_PACE.values()), len(skus))
    z = [rng.normalvariate(0, 1) for _ in skus]
    drawn = [s for s in skus if s not in TRIAL_PACE]
    draws = sorted(math.exp(others * x - others * others / 2) for x in z[:len(drawn)])
    rank = sorted(drawn, key=lambda s: (ARCHETYPE_VELOCITY_ORDER.index(SKU_ARCHETYPES[s]), s))
    out = dict(zip(rank, draws))
    middle = draws[(len(skus) - 1) // 2 - sum(r < 1 for r in TRIAL_PACE.values())]    # the median of all 39
    out |= {s: r * middle for s, r in TRIAL_PACE.items()}
    print(f"The sizes the trial does not pace are drawn at sigma {others:.2f}, so all {len(skus)} spread A10.16's {sigma:.3f}")
    for p in CLUB_SKUS:
        out[p["sku"]] = 1.0        # club's level is solved on its own
    return out


def real_per_sauce_unit(b) -> dict[str, float]:
    """{sku: real units behind one of A7.03's units}. A7.03 counts wholesale dollars over the 12 oz sauce's list, so a
    size sells that list over its own for each (A3.30; group 10's SLOT_UNITS). A club pack keeps its own level, 1."""
    rate = b.constant("group10_floors", "SLOT_UNITS")
    assert len(rate) == len(ALL_SKUS), "group 10's sizes are not this catalogue's"
    out = {p["sku"]: float(r) for p, r in zip(ALL_SKUS, rate)} | {p["sku"]: 1.0 for p in CLUB_SKUS}
    return out | {p["sku"]: out[p["like"]] for p in LAUNCH_SKUS}        # a launch comes in its line's small size


@functools.lru_cache(maxsize=1)
def a209_decline() -> dict:
    """{archetype: the share of its velocity it loses a year}: A2.09's at-risk and fading sizes, no other."""
    import realism_bundle  # deferred, as in main
    return realism_bundle.load().constant("group11_compliance", "DECLINE")


# A2.24, an estimate with no source: a pair's pace at window start and end, a straight line between, in place of A2.09's yearly decline
A224_DELIST_RISK_PATH = (1.0, 0.5)
A224_BORDERLINE_PATH = (1.5, 0.5)


def story_trend(sku: str, retailer_id, progress: float) -> float:
    years = WINDOW_END.year - WINDOW_START.year                        # the window ends on 2 January of the year after
    if sku in TRIAL_PACE:         # the trial's own path: flat, or A2.09's signed share lost a year over the three years
        return (1 - TRIAL_DECLINE[sku]) ** (years * progress)
    if retailer_id and sku in DELIST_RISK_SKUS.get(retailer_id, ()):
        start, end = A224_DELIST_RISK_PATH
        return start + (end - start) * progress
    if retailer_id and sku in BORDERLINE_SKUS.get(retailer_id, ()):
        start, end = A224_BORDERLINE_PATH
        return start + (end - start) * progress
    return (1 - a209_decline().get(SKU_ARCHETYPES.get(sku), 0.0)) ** (years * progress)


def main():
    import realism_bundle
    import seed_promo_response       # deferred: the calendar it reads loads this module
    import seed_plant_hold  # deferred: the order planner it loads reads this module's weeks
    b = realism_bundle.load()
    F = lambda name: b.constant("group10_floors", name)      # noqa: E731
    episodes_by_year = F("void_episodes")()
    pace, real = F("banner_velocity")(), real_per_sauce_unit(b)   # A7.03 by chain, sauce units a live door-SKU-week
    # Costco sells in y3 only: A10.05's volume, three quarters of A5.38's y3 share at the club twin's price, over its
    # own live door-SKU-weeks
    costco_upw = [by_chain.get("Costco", 0.0) for by_chain in pace]
    s_door = math.sqrt(F("SIGMA_DOOR") ** 2 - (A702_EXPONENT * STORE_ACV_LOG_SD) ** 2)
    s_week = F("SIGMA_WEEK")
    launched = {p["sku"] for p in LAUNCH_SKUS}
    ep_sigma = episodes_by_year[0]["sigma"]

    rng = init_rng(seed=SCAN_SEED)
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    cur.execute("SELECT store_id, retailer_id, acv_musd, region, state, distributor_id FROM raw.stores")
    rows = cur.fetchall()
    account = {r[0]: r[1] or r[5] for r in rows}
    rows = [r[:5] for r in rows]
    stores = {s: (r, float(a)) for s, r, a, _g, _st in rows}
    banner = {s: (RETAILER_BANNER[r] if r else "independents") for s, (r, _a) in stores.items()}
    median = {}
    for bn in set(banner.values()):
        acvs = sorted(a for s, (_r, a) in stores.items() if banner[s] == bn)
        median[bn] = acvs[len(acvs) // 2]
    cur.execute("SELECT sku, store_id, min(authorized_date), max(deauthorized_date) FROM raw.distribution_log GROUP BY 1, 2"
                " ORDER BY 2, 1")                   # a size that has left a shelf never comes back to it (shelf_plan)
    rows_ = cur.fetchall()
    pairs = [r[:3] for r in rows_]
    closed = {(sku, store): gone for sku, store, _since, gone in rows_ if gone}
    # U9 R5 part 2: A7.14's never-stocked voids (seed_void_patterns) have no rows, no episodes, no weight in the solve
    void = never_stocked(rows_, {s: (r, g, st) for s, r, _a, g, st in rows})
    authorized, pairs = pairs, [p for p in pairs if (p[0], p[1]) not in void]
    weeks = get_week_endings(WINDOW_START, WINDOW_END)
    listed = {}
    for sku, store, since, _gone in rows_:
        listed[account[store], sku] = min(since, listed.get((account[store], sku), since))
    waits = {k: bisect_left(weeks, day) if day else len(weeks) for k, day in seed_plant_hold.shelf_waits(listed, b).items()}
    seed_plant_hold.scans_waited(sku for _account, sku in waits)
    year_of = [min(2, max(0, w.year - WINDOW_START.year)) for w in weeks]
    n_weeks = len(weeks)
    # looked up once each: the two passes below visit 6.7M door-SKU-weeks apiece
    season = {p["sku"]: [week_index(p["sku"], w) for w in weeks] for p in ALL_PRODUCTS}
    ramps = [min(1.0, A708_RAMP_FLOOR + (1 - A708_RAMP_FLOOR) * k / A708_RAMP_WEEKS) for k in range(n_weeks)]
    trend = {(sku, rid): [story_trend(sku, rid, i / n_weeks) for i in range(n_weeks)]
             for sku in season for rid in {r for r, _a in stores.values()}}
    # A7.03 divides by authorized door-SKU-weeks, so each chain's weeks count a pair never stocked or gone dark too
    # (owner, 2026-12-18): the stocked ones carry the chain's whole volume.
    # A pair's weeks run from its first day to the week before it leaves, so the size that takes its slot starts the next.
    grid = [dict.fromkeys(pace[t], 0) for t in range(3)]
    stop = {pair: bisect_left(weeks, gone) for pair, gone in closed.items()}
    for sku, store, auth in authorized:
        if banner[store] != "Costco":
            for i in range(bisect_left(weeks, auth), stop.get((sku, store), n_weeks)):
                grid[year_of[i]][banner[store]] += 1
    # the went-dark pick's windows (seed_void_patterns): the trailing 52 weeks it budgets on, the last four it
    # takes live pairs from
    year = timedelta(weeks=52)
    trail_i = next(i for i, w in enumerate(weeks) if w >= WINDOW_END - year)
    recent_i = next(i for i, w in enumerate(weeks) if w >= WINDOW_END - timedelta(weeks=4))
    print(f"Loaded {len(stores):,} stores and {len(pairs) + len(void):,} authorized door-SKUs, {len(void):,} never "
          f"stocked; {n_weeks} weeks")

    catalogue_multiplier(rng, F("SIGMA_VELOCITY"))       # its draws stand, so the streams below hold
    cat, acct, _speed = shelf_plan.velocity()

    # Pass 1: each door-SKU's static term, its episodes and its expected units by week (no week noise, mean one).
    plan = []                     # (sku, store, first week index, static term, {week index: share of days out})
    episodes = []
    expected = [dict.fromkeys(pace[t], 0.0) for t in range(3)]   # each chain's rate sum over the rows written
    tails = {}                    # a retailer's door-SKU: (first index kept, its expected terms from trail_i on)
    club = [[0.0, 0.0] for _ in range(3)]
    response = seed_promo_response.read(cur, {s: r for s, (r, _a) in stores.items()}, weeks, year_of, b)
    moved = {}                    # with the response on: a door-SKU's sales by week, over what they are with no promotion
    held = []                     # one store's sizes, kept until its whole shelf is known

    def tally(sku, store, first, last, es):
        """One door-SKU's expected weeks, into the solve and the went-dark pick."""
        bn = banner[store]
        for t, e in zip(year_of[first:last], es):
            if bn == "Costco":
                club[t][0] += e
                club[t][1] += 1
            else:
                expected[t][bn] += e
        if stores[store][0] is not None and last == n_weeks:            # a size that has left a shelf cannot go dark on it
            i0 = max(first, trail_i)
            tails[(sku, store)] = (first, i0, es[i0 - first:])

    def settle():
        """The store just finished: its sizes' weeks with the calendar in them (they come a store at a time)."""
        if held:
            store = held[0][1]
            shelf = {sku: (first, array("d", (e * real[sku] for e in es))) for sku, _s, first, _l, es in held}
            ratio = response.settle(store, stores[store][0], shelf)
            for sku, _s, first, last, es in held:
                moved[sku, store] = ratio[sku]
                tally(sku, store, first, last, array("d", map(mul, es, ratio[sku])))
            held.clear()

    for sku, store, auth in pairs:
        rid, acv = stores[store]
        bn = banner[store]
        static = (cat[sku] * acct[sku, bn] * (acv / median[bn]) ** A702_EXPONENT
                  * rng.lognormvariate(-s_door * s_door / 2, s_door))
        first, last = bisect_left(weeks, auth), stop.get((sku, store), n_weeks)
        if first >= last:
            continue
        until = closed.get((sku, store), WINDOW_END + timedelta(days=1)) - timedelta(days=1)      # its last day on the shelf
        spans = []
        erng = outage_rng(store, sku)
        for t in range(3):
            live = [i for i in range(first, last) if year_of[i] == t]
            if not live:
                continue
            # A7.15's planted episodes: a door-SKU's count in year t is Poisson at the year's rate per door-SKU
            # times the share of the year it is live
            for _ in range(poisson(erng, episodes_by_year[t]["per_door_sku"] * len(live) / 52.0)):
                start = weeks[erng.choice(live)] - timedelta(days=erng.randint(0, 6))
                days = max(1, int(round(erng.lognormvariate(math.log(A714_MEDIAN_DAYS), ep_sigma))))
                end = min(start + timedelta(days=days - 1), until)
                spans.append((start, end))
        # A7.15's rate is a steady state's, so a shelf stocked before the window opens may open dark (ruling 20261221-1055).
        # Drawn after the window's own episodes, which it never moves; the row keeps its true start, before the window
        if auth <= WINDOW_START and sku not in launched:
            for ran, days in carried_in(erng, episodes_by_year[0]["per_door_sku"] / year.days, ep_sigma):
                start = WINDOW_START - timedelta(days=ran)
                spans.append((start, min(start + timedelta(days=days - 1), until)))
        episodes += [(store, sku, start, end, "supplier") for start, end in spans]
        out = days_out(spans, weeks, first, last)
        # A7.08's ramp is a new authorization's; window-start sets were on shelf, but for the launch of that day
        # `on`, the week it starts in, is None where there is none
        on = max(first, waits.get((account[store], sku), 0)) if auth > WINDOW_START or sku in launched else None
        plan.append((sku, store, first, last, static, out, on))
        es = array("d")
        seasonal, story = season[sku], trend[sku, rid]
        for i in range(first, last):
            t = year_of[i]
            ramp = 1.0 if on is None else ramps[i - on] if i >= on else 0.0
            e = (static * ramp * seasonal[i] * story[i]
                 * (1.0 - out.get(i, 0.0)))
            es.append(e)
        if response and rid is not None:
            if held and held[0][1] != store:
                settle()
            held.append((sku, store, first, last, es))
        else:
            tally(sku, store, first, last, es)
    if response:
        settle()

    # A7.15's went-dark pairs, chosen on the expected rows before the solve, so the solve counts only the rows
    # written (owner, 2026-12-16). Every went-dark week is y3's: the latest cutoff is WENT_DARK_MAX_WEEKS back.
    def price(pair):      # a sauce unit's dollars at the size's own shelf
        return shelf_price(banner[pair[1]], pair[0], 2) * real[pair[0]]

    live, trailing, first_week = {}, {}, {}
    for pair, (first, i0, es) in tails.items():
        rid = stores[pair[1]][0]
        first_week[pair] = weeks[first]
        trailing[rid] = trailing.get(rid, 0.0) + price(pair) * sum(es)
        if pair[0] not in VOID_CURATED_SKUS.get(rid, ()) and any(es[i - i0] > 0 for i in range(max(i0, recent_i),
                                                                                                n_weeks)):
            live.setdefault(rid, []).append(pair)

    def dark_weeks(pair, cutoff):
        _first, i0, _es = tails[pair]
        return [i for i in range(i0, n_weeks) if weeks[i] > cutoff]

    def cost(pair, cutoff):
        _first, i0, es = tails[pair]
        return price(pair) * sum(es[i - i0] for i in dark_weeks(pair, cutoff))

    went_dark = went_dark_count(still_listed(void, rows_))
    cuts = went_dark_cutoffs(live, trailing, first_week, cost, went_dark)
    for pair, cutoff in cuts.items():
        _first, i0, es = tails[pair]
        for i in dark_weeks(pair, cutoff):
            assert year_of[i] == 2, "a went-dark week before y3"
            if banner[pair[1]] == "Costco":
                club[2][0] -= es[i - i0]
                club[2][1] -= 1
            else:
                expected[2][banner[pair[1]]] -= es[i - i0]
    print(f"Went-dark pairs: {len(cuts):,} (A7.15's share {went_dark:,}), rows after each cutoff "
          f"left out of the solve and the table")

    level = [{k: pace[t][k] * grid[t][k] / e if e else 0.0 for k, e in expected[t].items()} for t in range(3)]
    club_level = [costco_upw[t] * club[t][1] / club[t][0] if club[t][0] else 0.0 for t in range(3)]
    print(f"Solved levels {[{k: round(x, 3) for k, x in y.items()} for y in level]}, "
          f"club {[round(x, 3) for x in club_level]}; {len(episodes):,} episodes planted")

    # Pass 2: the rows.
    copy = "COPY raw.scan_data (sku, store_id, week_ending, units_sold, dollars_sold) FROM STDIN WITH (FORMAT text)"
    cur.execute(DROP_LOAD_CONSTRAINTS)  # bulk load, then the same key, references and indexes in one pass each
    conn.commit()                       # seed_all builds the staging views beside this load: hold no lock on the table
    loader = ThreadPoolExecutor(max_workers=1)  # one chunk loads while the next is drawn
    loading = loader.submit(int)
    lines, n, total_units = [], 0, [0, 0, 0]
    prices, dates, noise_mean = {}, [str(w) for w in weeks], -s_week * s_week / 2
    deleted, kept = {}, {}        # the guard's trailing-52w dollars by retailer
    for sku, store, first, last, static, out, on in plan:
        rid, _acv = stores[store]
        club_row = banner[store] == "Costco"
        cutoff = cuts.get((sku, store))
        seasonal, story = season[sku], trend[sku, rid]
        levels = club_level if club_row else [by_chain.get(banner[store]) for by_chain in level]
        listed = banner[store], sku, year_of[first]     # the club has no price before y3, nor a row
        if listed not in prices:
            prices[listed] = [shelf_price(*listed[:2], t) if t >= listed[2] else None for t in range(len(pace))]
        price_of = prices[listed]
        ratio = moved.get((sku, store))
        events = response.at.get((rid, sku), {}) if response else {}
        for i in range(first, last):
            t = year_of[i]
            ramp = 1.0 if on is None else ramps[i - on] if i >= on else 0.0     # off the shelf at 0: its draws are made all the same
            lam = (levels[t] * real[sku] * static * ramp * seasonal[i] * story[i] * (1.0 - out.get(i, 0.0))
                   * rng.lognormvariate(noise_mean, s_week))
            if ratio is not None:
                lam *= ratio[i - first]
            units = poisson(rng, lam)    # drawn for a went-dark week too: every other row keeps its draw
            event = events.get(i)
            dollars = round(units * (response.price(event, store, i, price_of[t]) if event else price_of[t]), 2)
            if rid is not None and i >= trail_i:
                book = deleted if cutoff is not None and weeks[i] > cutoff else kept
                book[rid] = book.get(rid, 0.0) + dollars
            if cutoff is not None and weeks[i] > cutoff:
                continue
            total_units[t] += units
            if event:
                response.sold(event, store, i, units)
            lines.append(f"{sku}\t{store}\t{dates[i]}\t{units}\t{dollars:.2f}\n")
            n += 1
            if n % CHUNK_SIZE == 0:
                loading.result()        # a chunk the database refused stops the run here
                loading = loader.submit(cur.copy_expert, copy, io.StringIO("".join(lines)))
                lines = []
    loading.result()
    loader.shutdown()
    cur.copy_expert(copy, io.StringIO("".join(lines)))
    cur.execute(ADD_LOAD_CONSTRAINTS)  # validates every row: a duplicate key or a stray SKU or store fails here
    check_deletion_guard(deleted, kept)
    truth_writer.populate_truth(conn, "outage_episodes", ("store_id", "sku", "start_date", "end_date", "cause"),
                                episodes)
    if response:
        response.write(conn, level)
    conn.commit()
    print(f"  scan_data: {n:,} rows, units by year {total_units}; outage_episodes: {len(episodes):,}")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
