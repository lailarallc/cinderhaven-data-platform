"""Other sellers' listings on Amazon, the Buy Box and the price monitor (slice 11a, build c; ruling 20261225-0200): each rule on the rows as written, and on
planted faults. The two shares under a minimum are worked out here from the owner's numbers, apart from the generator, and read against pooled draws.

No world is built and no database read. The built rows are judged in the database tier."""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from random import Random

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import realism_bundle  # noqa: E402
import seed_all  # noqa: E402
import seed_config as c  # noqa: E402
import seed_case_pack  # noqa: E402
import seed_listings as s  # noqa: E402
import seed_map_policy  # noqa: E402
import seed_marketplace as sm  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402

# contract: A11.02; A11.33 and A11.34 (owner, 2026-12-24); A11.35; A3.12's minimum on the $8.99 jar; A3.13's ladder
HELD, SHORT, USUAL, LONG = 0.95, 7, 14, 21
LEAST, MIDDLE, MOST = 0.10, 0.15, 0.20
OTHERS = 2.2 - 1 - 0.05
JAR, JARS_MINIMUM = 899, 749
CURE = 30
POLICY_FROM = date(2025, 1, 1)
SPENT = range(2600, 2720)                 # run seeds already used up, fixed before anything here was drawn; a pool has no world behind it
SIGMAS = 4
DAY = timedelta(days=1)

B = realism_bundle.load()
SIZES = sm.listed_sizes(B, sm.pack_types(B))
MINIMUM = {sku: round(100 * price) for sku, _, price in seed_map_policy.policy()}
SINCE = {sku: since for sku, since, _ in seed_map_policy.policy()}
SOLD = {p["sku"]: p for p in c.ALL_SKUS + c.LAUNCH_SKUS}
MSRP = {sku: round(100 * p["msrp"]) for sku, p in SOLD.items()}
#: Every size the own site sells, each Saturday of 2025 it is in the catalogue: the last before the window ends is 27 December
OWN_SITE = {(sku, d) for sku, p in SOLD.items() for d in (date(2025, 1, 4) + 7 * k * DAY for k in range(52))
            if p["available_from"] <= d < c.DISCONTINUED.get(sku, date.max)}
QUARTERS = [(date(2025, a, 1), date(2025, a + 2, 31 if a in (1, 10) else 30)) for a in (1, 4, 7, 10)]


# ---------------------------------------------------------------- what the owner's numbers give, worked out apart from the generator
def by_day(since: date, until: date) -> dict[date, tuple[float, float]]:
    """{day: (chance the size has no such listing as the day opens, chance one goes up on it)}, for a size with none before `since`."""
    lasts = Counter(SHORT + a + b for a in range(USUAL - SHORT + 1) for b in range(LONG - USUAL + 1))
    all_ = sum(lasts.values())
    assert sum(n * k for n, k in lasts.items()) / all_ == USUAL
    p = 1 / (1 + USUAL * HELD / (1 - HELD))
    free, up, out = 1.0, [], {}
    for i in range((until - since).days):
        free += sum(up[i - n] * k / all_ for n, k in lasts.items() if i >= n)
        up.append(free * p)
        out[since + i * DAY] = free, up[-1]
        free -= up[-1]
    return out


def below(price: int, minimum: int) -> float:
    """The chance that a listing under the brand's `price` is under `minimum`, both in cents: the depth's straight-sided peak past the line."""
    x, half = 1 - (minimum - 0.5) / price, (MOST - LEAST) * (MOST - MIDDLE)
    return max(0, MOST - x) ** 2 / half if x >= MIDDLE else 1 - max(0, x - LEAST) ** 2 / half


def expected_share(skus) -> float:
    """Of the listings on `skus` seen in a quarter of 2025, the share under the size's own minimum."""
    under = seen = 0.0
    for sku in skus:
        days = SIZES[sku].days
        chances = by_day(min(c.IN_CATALOGUE_FROM[sku], days[0]), days[-1] + DAY)
        for a, b in QUARTERS:
            on = [d for d in days if a <= d <= b]
            if on:
                some = 1 - chances[on[0]][0] + sum(chances[d][1] for d in on)
                under += some * below(SIZES[sku].amazon, MINIMUM[sku])
                seen += some + round(len(SIZES) * OTHERS) / len(SIZES)
    return under / seen


SAUCES = [sku for sku, size in SIZES.items() if size.amazon == JAR]
SHARES = {"the 12 oz sauces": SAUCES, "every size": list(SIZES)}


def test_the_rulings_arithmetic_holds_and_the_builds_own_share_is_about_5_in_100():
    """The ruling's 5.4% and 2.6% are for a size on sale for good, a quarter of 91.25 days with no whole ones, and prices finer than a cent. expected_share
    takes the calendar, the sizes that come and go, whole listings and whole cents: 5.1% and 2.7%."""
    assert {MINIMUM[sku] for sku in SAUCES} == {JARS_MINIMUM} and (len(SAUCES), len(SIZES)) == (11, 38)
    seen = (1 - HELD) * (91.25 + USUAL) / USUAL
    ruled = {which: seen / (seen + OTHERS) * sum(below(SIZES[x].amazon, MINIMUM[x] + 0.5) for x in skus) / len(skus) for which, skus in SHARES.items()}
    assert [round(100 * x, 1) for x in ruled.values()] == [5.4, 2.6]
    assert [round(100 * expected_share(skus), 1) for skus in SHARES.values()] == [5.1, 2.7]       # ruling 20261225-0330, point a: both, to one decimal


BUILT_WITH = seed_case_pack.CASE_PACK_ON      # the switch as the built world had it, before the fixture below turns it off


@pytest.fixture(scope="module", autouse=True)
def _without_disaster_1():
    """The ordinary listings' rows. The disaster's two resellers are test_case_pack.py's."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(seed_case_pack, "CASE_PACK_ON", False)
        yield


@pytest.fixture(scope="module")
def pool():
    """[the listings of each spent run seed]."""
    was, out = c.RUN_SEED, []
    try:
        for c.RUN_SEED in SPENT:
            out.append(s.draw(SIZES, sm.span).listings)
    finally:
        c.RUN_SEED = was
    return out


def counted(listings, skus) -> tuple[int, int]:
    """(those under their size's minimum, all) of the listings on `skus` seen in each quarter of 2025, added over the quarters."""
    seen = [x for x in listings if x.sku in skus for a, b in QUARTERS if x.first <= b and (x.gone is None or x.gone > a)]
    return sum(x.cents < MINIMUM[x.sku] for x in seen), len(seen)


def off_by(counts, share: float) -> float:
    """How many of its own standard errors the pooled share lies from `share`. A world is one draw: its quarters share listings."""
    gaps = [u - share * n for u, n in counts]
    mean = sum(gaps) / len(gaps)
    return abs(mean) / (sum((g - mean) ** 2 for g in gaps) / (len(gaps) - 1) / len(gaps)) ** 0.5


@pytest.mark.parametrize("which", SHARES)
def test_the_share_under_a_minimum_is_what_the_owners_numbers_give(pool, which):
    skus = set(SHARES[which])
    assert off_by([counted(x, skus) for x in pool], expected_share(skus)) < SIGMAS


@pytest.mark.parametrize("which", SHARES)
@pytest.mark.parametrize("fault", ["all under it", "a flat depth", "no other sellers"])
def test_a_pool_with_another_share_is_found(pool, which, fault):
    skus, rng = set(SHARES[which]), Random(5)

    def changed(x):
        price = SIZES[x.sku].amazon
        if x.cents >= price:
            return None if fault == "no other sellers" else x
        cents = {"all under it": MINIMUM[x.sku] - 1, "a flat depth": round(price * (1 - rng.uniform(LEAST, MOST)))}.get(fault, x.cents)
        return x._replace(cents=cents)
    broken = [[y for y in map(changed, listings) if y] for listings in pool]
    assert off_by([counted(x, skus) for x in broken], expected_share(skus)) > SIGMAS


def lost_gaps(pool, apart=1.0) -> float:
    """How many standard errors the pooled lost days lie from what A11.02's 95% gives over each size's days on sale."""
    want = 0.0
    for sku, size in SIZES.items():
        chances = by_day(min(c.IN_CATALOGUE_FROM[sku], size.days[0]), size.days[-1] + DAY)
        want += sum(1 - chances[d][0] + chances[d][1] for d in size.days)
    assert want / sum(len(x.days) for x in SIZES.values()) == pytest.approx(1 - HELD, abs=0.001)
    got = [apart * sum(map(len, s.lost_days(x, SIZES).values())) for x in pool]
    return off_by([(n, 1) for n in got], want)


def test_the_brand_loses_the_box_on_5_days_in_100(pool):
    assert lost_gaps(pool) < SIGMAS < lost_gaps(pool, apart=1.2)


def test_how_long_and_how_far_under_stay_in_the_owners_ranges(pool):
    under = [x for listings in pool for x in listings if x.cents < SIZES[x.sku].amazon]
    whole = [(x.gone - x.first).days for x in under if x.gone and x.first > SIZES[x.sku].days[0] and x.gone <= SIZES[x.sku].days[-1]]
    assert (min(whole), max(whole)) == (SHORT, LONG) and sum(whole) / len(whole) == pytest.approx(USUAL, abs=SIGMAS * 3 / len(whole) ** 0.5)
    half_a_cent = 0.5 / min(x.amazon for x in SIZES.values())
    assert all(LEAST - half_a_cent <= 1 - x.cents / SIZES[x.sku].amazon <= MOST + half_a_cent for x in under)


def test_the_other_sellers_leave_more_than_half_the_sizes_alone(pool):
    for listings in pool:
        held = Counter(x.sku for x in listings if x.cents >= SIZES[x.sku].amazon)
        assert sum(held.values()) == round(OTHERS * len(SIZES)) and 2 * len(held) < len(SIZES)
        assert max(held.values()) - min(held.values()) <= 1


def test_another_size_moves_no_others_listings_under_the_brands_price():
    under = lambda sizes: {x for x in s.draw(sizes, sm.span).listings if x.cents < sizes[x.sku].amazon}  # noqa: E731
    fewer = dict(list(SIZES.items())[1:])
    assert under(fewer) == {x for x in under(SIZES) if x.sku in fewer}


# ---------------------------------------------------------------- the rows
@pytest.fixture(scope="module")
def rows():
    return sm.plan(B)


def _day(x) -> date | None:
    return date.fromisoformat(str(x)) if x else None


def problems(rows, sold_under=frozenset()) -> set[str]:
    """What is wrong with the three tables, the loss events and Amazon's orders, read as the database would give them back. `sold_under`: the ids of the
    own-site readings a violation names (disaster 2's), which are no ordinary week's."""
    out, live, lost = set(), {}, defaultdict(set)
    ids = [r[0] for r in rows["raw.amazon_3p_listings"]]
    if ids != [f"LST-{i:04d}" for i in range(1, len(ids) + 1)] or [r[2] for r in rows["raw.amazon_3p_listings"]] != [f"Reseller {i[4:]}" for i in ids]:
        out.add("an id or a name of its own form")
    if [_day(r[3]) for r in rows["raw.amazon_3p_listings"]] != sorted(_day(r[3]) for r in rows["raw.amazon_3p_listings"]):
        out.add("listings not numbered by day")
    for i, sku, _, first, gone, price, units in rows["raw.amazon_3p_listings"]:
        days, a, b = SIZES[sku].days, _day(first), _day(gone) or date.max
        live[i] = sku, a, b, round(100 * float(price))
        if units is not None:
            out.add("units no row gives")
        if live[i][3] < SIZES[sku].amazon:
            on = {d for d in days if a <= d < b}
            if on & lost[sku]:
                out.add("two under the brand's price at once")
            lost[sku] |= on

    weeks = {(sku, w): n for sku, size in SIZES.items() for w, n in Counter(map(s.week_ending, size.days)).items() if n == 7}
    box = {(sku, _day(w)): float(share) for sku, w, share in rows["raw.amazon_buy_box"]}
    if set(box) != set(weeks):
        out.add("a week on sale with no share, or a share with no week")
    for (sku, w), share in box.items():
        if abs(share - (1 - sum(w - i * DAY in lost[sku] for i in range(7)) / 7)) > 0.0001:
            out.add("a share that is not its held days over seven")

    day = {o[0]: _day(o[2]) for o in rows["raw.amazon_orders"]}
    if any(box.get((line[1], s.week_ending(day[line[0]]))) == 0 for line in rows["raw.amazon_order_lines"]):
        out.add("an order in a week lost whole")

    want = {(i, d) for i, (sku, a, b, _) in live.items() for d in (s.week_ending(a) + 7 * k * DAY for k in range(160)) if d < b and d <= SIZES[sku].days[-1]}
    read = [r for r in rows["raw.map_price_monitor"] if r[3] == "3p_vs_dtc"]
    if sorted(want) != sorted((r[6], _day(r[2])) for r in read):
        out.add("not one reading a listing a week")
    own = [r for r in rows["raw.map_price_monitor"] if r[3] == "dtc_vs_map" and r[0] not in sold_under]
    if sorted((r[1], _day(r[2])) for r in own) != sorted(OWN_SITE):
        out.add("not one own-site reading a size a week from 2025")
    if any(round(100 * float(r[4])) != MSRP[r[1]] or round(100 * float(r[5])) != MINIMUM[r[1]] or r[6] is not None or _day(r[7]) != SINCE[r[1]] for r in own):
        out.add("an own-site reading that is not the size's price against its policy")
    if any(r[8] for r in own):
        out.add("an ordinary own-site price in breach")
    if [r[0] for r in rows["raw.map_price_monitor"]] != [f"MPR-{i:05d}" for i in range(1, len(rows["raw.map_price_monitor"]) + 1)]:
        out.add("readings not numbered")
    found = {}
    for _, sku, when, _, seen, own, i, since, fired in read:
        if i not in live:
            out.add("a reading of no listing")
            continue
        if (sku, round(100 * float(seen)), round(100 * float(own)), since) != (live[i][0], live[i][3], SIZES[sku].own_site, None):
            out.add("a reading that is not its listing's")
        if bool(fired) != (live[i][3] < SIZES[sku].own_site):
            out.add("it fires on another rule")
        if _day(when) >= POLICY_FROM and live[i][3] < MINIMUM[sku]:
            found[i] = min(_day(when), found.get(i, date.max))

    events = {e[8].rpartition(" ")[2]: e for e in rows["raw.marketplace_events"] if e[3] == "buy_box_loss"}
    if set(events) != {i for i, (sku, *_, price) in live.items() if price < SIZES[sku].amazon}:
        out.add("not one loss a listing under the brand's price")
    for i, (_, account, when, _, sku, shop, amount, said, _) in events.items():
        if i not in live:
            continue
        if (account, _day(when), sku, shop, amount) != (sm.ACCOUNT_ID, live[i][1], live[i][0], None, None):
            out.add("a loss that is not its listing's")
        if bool(said) != (i in found):
            out.add("a notice with no violation, or a violation with no notice")
        if said and str(found.get(i)) not in said:
            out.add("a notice on another day than the reading's")
    return out


def test_the_rows_pass_every_rule(rows):
    assert problems(rows) == set()


def _with(rows, table, at, **changes):
    columns = sm.COLUMNS[table]
    row = tuple((dict(zip(columns, rows[table][at])) | changes).values())
    return {**rows, table: [*rows[table][:at], row, *rows[table][at + 1:]]}


def _one(rows, table, want) -> int:
    return next(i for i, r in enumerate(rows[table]) if want(dict(zip(sm.COLUMNS[table], r))))


def _cheap(r) -> bool:
    return round(100 * r["listed_price"]) < SIZES[r["sku"]].amazon and r["listed_date"] > "2023-02"


def _own(r) -> bool:
    return r["basis"] == "dtc_vs_map"


LISTINGS, BOX, MONITOR, EVENTS = "raw.amazon_3p_listings", "raw.amazon_buy_box", "raw.map_price_monitor", "raw.marketplace_events"


@pytest.mark.parametrize("said, broken", [
    ("a share that is not its held days over seven", lambda r: _with(r, BOX, _one(r, BOX, lambda x: x["buy_box_share"] == 1), buy_box_share=0.95)),
    ("a share that is not its held days over seven", lambda r: _with(r, LISTINGS, _one(r, LISTINGS, _cheap), listed_price=99.0)),
    ("not one loss a listing under the brand's price", lambda r: _with(r, LISTINGS, _one(r, LISTINGS, _cheap), listed_price=99.0)),
    ("a week on sale with no share, or a share with no week", lambda r: {**r, BOX: r[BOX][1:]}),
    ("two under the brand's price at once", lambda r: {**r, LISTINGS: [*r[LISTINGS], r[LISTINGS][_one(r, LISTINGS, _cheap)]]}),
    ("an id or a name of its own form", lambda r: _with(r, LISTINGS, 3, listing_id="LST-D1")),
    ("an id or a name of its own form", lambda r: _with(r, LISTINGS, 3, seller_name="Bargain Bin")),
    ("a reading of no listing", lambda r: {**r, LISTINGS: r[LISTINGS][1:]}),
    ("listings not numbered by day", lambda r: _with(r, LISTINGS, 0, listed_date="2025-06-01")),
    ("units no row gives", lambda r: _with(r, LISTINGS, 0, units_listed=40)),
    ("not one reading a listing a week", lambda r: {**r, MONITOR: r[MONITOR][1:]}),
    ("not one own-site reading a size a week from 2025", lambda r: {**r, MONITOR: [x for x in r[MONITOR] if x[3] == "3p_vs_dtc"]}),
    ("not one own-site reading a size a week from 2025", lambda r: _with(r, MONITOR, _one(r, MONITOR, _own), reading_date="2025-01-06")),
    ("an own-site reading that is not the size's price against its policy", lambda r: _with(r, MONITOR, _one(r, MONITOR, _own), observed_price=6.74)),
    ("an own-site reading that is not the size's price against its policy", lambda r: _with(r, MONITOR, _one(r, MONITOR, _own), map_effective_date="2024-01-01")),
    ("an ordinary own-site price in breach", lambda r: _with(r, MONITOR, _one(r, MONITOR, _own), fired=True)),
    ("readings not numbered", lambda r: _with(r, MONITOR, 0, reading_id="MPR-X")),
    ("a reading that is not its listing's", lambda r: _with(r, MONITOR, 0, observed_price=1.0)),
    ("it fires on another rule", lambda r: _with(r, MONITOR, 0, fired=not r[MONITOR][0][8])),
    ("a loss that is not its listing's", lambda r: _with(r, EVENTS, _one(r, EVENTS, lambda x: x["event_type"] == "buy_box_loss"), event_date="2022-01-01")),
    ("a notice with no violation, or a violation with no notice", lambda r: _with(
        r, EVENTS, _one(r, EVENTS, lambda x: x["event_type"] == "buy_box_loss" and x["event_date"] < "2024-11"), resolution="notice sent 2024-01-06"))])
def test_each_rule_finds_its_fault(rows, said, broken):
    assert said in problems(broken(rows))


def test_an_order_left_in_a_week_lost_whole_is_found(rows):
    sku, week, _ = next(r for r in rows[BOX] if r[2] == 0)
    line = next(i for i, r in enumerate(rows["raw.amazon_order_lines"]) if r[1] == sku)            # an order's row and its line's are at one place
    assert "an order in a week lost whole" in problems(_with(rows, "raw.amazon_orders", line, order_date=week))


def test_a_made_up_disaster_row_is_no_different_in_form(rows):
    """Disaster 1's two resellers go through the same function (test_case_pack_amazon.py). The count is only this test's way to find them again."""
    ordinary = s.draw(SIZES, sm.span).listings
    planted = [s.Listing(date(2024, 8, 12), SAUCES[0], 549, date(2024, 9, 2), 1000) for _ in range(2)]
    listed = s.numbered([*ordinary, *planted])
    at = [i for i, x in listed.items() if x.units]
    assert len(at) == 2 and all(re.fullmatch(r"LST-\d{4}", i) and s.seller(i) == f"Reseller {i[4:]}" for i in listed)
    assert "LST-0001" < at[0] < max(listed) and [x.first for x in listed.values()] == sorted(x.first for x in listed.values())


def test_the_tables_have_their_writer():
    assert not {LISTINGS, BOX, MONITOR} & set(seed_all.AWAITING_WRITER)


@pytest.mark.parametrize("gone, said", [
    (None, "notice sent 2025-03-01"), (date(2025, 3, 20), "notice sent 2025-03-01, listing gone within the 30-day cure"),
    (date(2025, 5, 1), "notice sent 2025-03-01, delisting requested 2025-03-31")])
def test_the_ladder_is_a_notice_30_days_and_a_request(gone, said):
    assert s.ladder(date(2025, 3, 1), gone) == said and (date(2025, 3, 31) - date(2025, 3, 1)).days == CURE


# ---------------------------------------------------------------- the orders that move
def moved_wrong(drawn, now) -> set[str]:
    """`drawn`: orders_drawn's; `now`: each one's day."""
    out = set()
    for (was, (sku, _), _), day in zip(drawn, now, strict=True):
        if (was.year, was.month) != (day.year, day.month):
            out.add("over a month end")
        if sm.in_peak(was) != sm.in_peak(day):
            out.add("over a peak date")
        if day not in SIZES[sku].days:
            out.add("on a day it is not on sale")
    return out


@pytest.fixture(scope="module")
def drawn():
    return sm.orders_drawn(B, sm.pack_types(B))


def test_an_order_moves_inside_its_month_and_its_side_of_the_peak_dates(drawn):
    found = s.draw(SIZES, sm.span).listings
    now = sm.placed_on(drawn, SIZES, found)
    lost = {sku: s.whole_weeks(days) for sku, days in s.lost_days(found, SIZES).items()}
    assert moved_wrong(drawn, now) == set()
    assert {i for i, (x, day) in enumerate(zip(drawn, now)) if x[0] != day} == {i for i, (day, (sku, _), _) in enumerate(drawn) if day in lost[sku]} != set()


@pytest.mark.parametrize("was, day, said", [(date(2024, 5, 31), date(2024, 6, 1), "over a month end"), (date(2024, 10, 14), date(2024, 10, 15), "over a peak date"),
                                            (date(2023, 3, 1), date(2026, 3, 1), "on a day it is not on sale")])
def test_an_order_moved_too_far_is_found(was, day, said):
    assert said in moved_wrong([(was, (SAUCES[0], 1), False)], [day])


def test_a_listing_that_leaves_a_span_no_day_is_refused(monkeypatch):
    """1 to 14 January 2023 are two whole weeks, and the peak dates end on the 14th."""
    starts = iter([(date(2023, 1, 1), 14, 0.15), (date(2023, 3, 5), 14, 0.15)])
    monkeypatch.setattr(s, "offers_under", lambda *_a: starts)
    found = s.undercutting(SAUCES[0], SIZES[SAUCES[0]], sm.span)
    assert found.refused == 1 and [x.first for x in found.listings] == [date(2023, 3, 5)]


# ---------------------------------------------------------------- the plant's calendar
SALES = {"A": [dict(sold_on=date(2024, 5, 7), channel="retailer", units=9, order_id="1"), dict(sold_on=date(2024, 5, 20), channel="amazon", units=3, order_id="")]}


def test_the_calendar_is_worked_out_again_on_the_days_drawn():
    got = cal.as_drawn(SALES, [("A", date(2024, 5, 8), date(2024, 5, 20), 2)])
    assert [(x["sold_on"].day, x["channel"], x["units"]) for x in got["A"]] == [(7, "retailer", 9), (8, "amazon", 2), (20, "amazon", 1)]
    with pytest.raises(RuntimeError, match="not the ones"):
        cal.as_drawn(SALES, [("A", date(2024, 5, 8), date(2024, 5, 20), 4)])


@pytest.mark.parametrize("differs", [False, True])
def test_a_stockout_week_decided_differently_stops_the_run(monkeypatch, differs):
    week, before = date(2024, 5, 11), {"A": [dict(SALES["A"][0])]}
    monkeypatch.setattr(cal, "resolve", lambda sales, *_a, **_k: {"A": {week: cal.STOCK if differs and sales is before else None}})
    monkeypatch.setattr(cal.seed_case_pack, "move_the_week", lambda verdicts, sales, *_a: (verdicts, sales, sales, frozenset()))
    monkeypatch.setattr(cal.seed_over_ship, "ON", False)      # no load here to ship over
    monkeypatch.setattr(cal.plant, "settle", lambda *_a: None)
    monkeypatch.setattr(cal.seed_lot_errors, "settle", lambda *_a: None)       # the lots' walk needs a settled calendar, and none is here
    monkeypatch.setattr(c, "RUN_SEED", 0)
    if differs:
        with pytest.raises(RuntimeError, match="changes 1 of the plant's stockout weeks"):
            cal.settle(SALES, {week}, [], drawn=before)
    else:
        assert cal.settle(SALES, {week}, [], drawn=before) == {"A": {week: None}}


@pytest.mark.db
def test_the_built_rows_pass_every_rule(db, monkeypatch):
    monkeypatch.setattr(seed_case_pack, "CASE_PACK_ON", BUILT_WITH)
    got = {}
    with db.cursor() as cur:
        for table in (LISTINGS, BOX, MONITOR, EVENTS, "raw.amazon_orders", "raw.amazon_order_lines"):
            cur.execute(f"SELECT {', '.join(sm.COLUMNS[table])} FROM {table} ORDER BY 1, 2")
            got[table] = cur.fetchall()
        cur.execute("SELECT DISTINCT reading_id FROM raw.map_violations")
        named = {r for (r,) in cur.fetchall()}
    db.rollback()
    assert bool(named) == cal.seed_price_inversion.active(), "violations and disaster 2 do not go together"
    assert named == {r[0] for r in got[MONITOR] if r[3] == "dtc_vs_map" and r[8]}, "an own-site reading in breach that no violation names, or the reverse"
    assert problems(got, named) == ({"two under the brand's price at once"} if cal.seed_case_pack.on_amazon() in SIZES else set())       # disaster 1's two, side by side
