"""tests/bucket3.py's checks, each proven able to fail, on seed_deductions' own rows for a made-up channel."""
from __future__ import annotations

import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from functools import cache
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import bucket3 as b3  # noqa: E402
import realism_bundle  # noqa: E402
import seed_deductions as sd  # noqa: E402
from seed_config import init_rng  # noqa: E402

B = realism_bundle.load()
#: a made-up channel. BASE is a quarter of what its orders came to, so that the dearest deduction of thirty seeds fits one
ORDERS = [(f"O{i:05d}", date(2023, 1, 2) + timedelta(days=i * 1090 // 3000), date(2023, 1, 5) + timedelta(
    days=i * 1090 // 3000), 36000.0 + i % 7 * 4000, f"N{i:05d}") for i in range(3000)]
USED = {o[0]: 4000.0 for o in ORDERS[::3]}
TAKEN = {(o[0], "short_ship") for o in ORDERS[::5]}


ONLINE = {2023: 1_100_000.0, 2024: 1_200_000.0, 2025: 1_300_000.0}   # made up: the own site's and Amazon's dollars


def _invoiced():
    out = defaultdict(float)
    for _, d, _, v, _ in ORDERS:
        out[d.year] += v / 4
    return out


BASE = sd.pool_base(_invoiced(), ONLINE, "retailer", B)


@pytest.fixture(scope="module")
def drawn():
    return sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, BASE, B)


def _rows(drawn):
    return [(k, a, d) for _, k, a, d in drawn]


def test_the_drawn_rows_pass(drawn):
    assert b3.mix_problems(B, BASE, _rows(drawn)) == []
    assert b3.amount_problems(B, _rows(drawn)) == []
    assert b3.spike_problems(B, {"retailer": _rows(drawn), "distributor": _rows(drawn)}) == []


def test_no_order_is_deducted_past_its_value_or_twice_for_one_event(drawn):
    value, taken = {o[0]: o[3] for o in ORDERS}, defaultdict(float, USED)
    for o, _, a, _ in drawn:
        taken[o] += a
    assert b3.value_problems([(o, value[o], d) for o, d in taken.items()]) == []
    assert not {(o, k) for o, k, _, _ in drawn} & TAKEN


def test_every_deduction_follows_its_order_by_a4_24s_days(drawn):
    shipped = {o[0]: o[2] for o in ORDERS}
    for o, k, _, day in drawn:
        lo, hi = sd.LAG.get(k, sd.SHORTAGE)
        assert lo <= (day - shipped[o]).days <= hi, (o, k)


def test_no_late_deduction_is_drawn_and_one_with_no_late_load_behind_it_fails(drawn):
    """Ruling 20261227-2200: A10.11's schedules on real late and short loads are the whole of the type. One planted row, however small, is seen."""
    rows = _rows(drawn)
    assert "late_otif" in B.constant("group10_floors", "A1017_MEAN") and not any(k == "late_otif" for k, *_ in rows)
    assert b3.mix_problems(B, BASE, [*rows, ("late_otif", 0.01, date(2024, 5, 1))]) == ["(2024, 'late_otif'): not its dollars"]


@pytest.mark.parametrize("bucket", ("b1", "b3"))
def test_leaving_the_late_type_out_moves_no_other_types_dollars(monkeypatch, bucket):
    """The share it had is not dealt to the others: every amount of every other type is the one drawn beside it before."""
    def amounts():
        out = defaultdict(list)
        for _, k, a, d in sd.bucket_rows(init_rng(7), ORDERS, TAKEN, USED, BASE, B, bucket):
            out[k, d.year].append(a)
        return {k: sorted(v) for k, v in out.items()}
    now = amounts()
    monkeypatch.setattr(sd, "EVENTS_ONLY", ())
    was = amounts()
    assert {k for k, _ in was} - {k for k, _ in now} == {"late_otif"} and now == {k: v for k, v in was.items() if k[0] != "late_otif"}


def test_a_type_on_another_types_dollars_fails(drawn):
    rows = [("other" if k == "spoilage_shortdated" else k, a, d) for k, a, d in _rows(drawn)]
    assert len(b3.mix_problems(B, BASE, rows)) == 6
    assert any(x.startswith("spoilage") for x in b3.amount_problems(B, rows))


def test_types_that_resemble_each_other_fail(drawn):
    bad = b3.amount_problems(B, [(k, 350.0 + i % 9, d) for i, (k, _, d) in enumerate(_rows(drawn))])
    assert {x.split(":")[0] for x in bad} == {k for k, _, _ in _rows(drawn)}


def _flat(rows):
    return [(k, a, date(d.year, i % 12 + 1, 15)) for i, (k, a, d) in enumerate(rows)]


def test_a_flat_world_fails_the_spike(drawn):
    rows = _rows(drawn)
    bad = b3.spike_problems(B, {"retailer": _flat(rows), "distributor": _flat(rows)})
    assert [x.split(":")[0] for x in bad] == ["both channels", "distributor", "retailer"]


def test_one_flat_channel_fails_on_its_own(drawn):
    rows = _rows(drawn)
    assert any(x.startswith("distributor") for x in b3.spike_problems(B, {"retailer": rows, "distributor": _flat(rows)}))


def test_a_channel_with_no_rows_fails_the_spike(drawn):
    assert any(x.startswith("distributor") for x in b3.spike_problems(B, {"retailer": _rows(drawn), "distributor": []}))


def test_a_channels_year_is_its_own_reading(drawn):
    """What the cross-seed gates record: one flat year moves that year's reading alone."""
    rows = [r for r in _rows(drawn) if r[2].year != 2024] + _flat([r for r in _rows(drawn) if r[2].year == 2024])
    assert b3.spike(rows, (2024,))[0] == pytest.approx(1.0, abs=0.01)
    assert b3.spike(rows, (2025,)) == b3.spike(_rows(drawn), (2025,))


def test_an_order_deducted_past_its_value_fails():
    assert len(b3.value_problems([("O1", 100.0, 100.0), ("O2", 100.0, 100.5)])) == 1


def test_a_deduction_no_order_can_carry_is_refused():
    with pytest.raises(RuntimeError, match="no order can carry"):
        sd.bucket3(init_rng(7), ORDERS, TAKEN, {o[0]: o[3] for o in ORDERS}, BASE, B)


def test_the_same_seed_gives_the_same_rows(drawn):
    assert sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, BASE, B) == drawn


def in_turn(rng, weight, span, value, fits, _row, _names):
    """The plant: the order picked off the list of those that fit by one number, as land did until ruling 20261224-1830."""
    left = list(weight)
    while any(left):
        n = rng.choices(range(len(left)), weights=left)[0]
        if free := [k for k in range(*span[n]) if fits(k)]:
            return n, rng.choices(free, weights=[value[k] for k in free])[0]
        left[n] = 0.0
    return None


def redrawn(rng, weight, span, value, fits, _row, _names):
    """The plant: the day drawn again with the order whenever the order is refused, as bucket_rows did until 2026-12-24."""
    for _ in range(10_000):
        n = rng.choices(range(len(weight)), weights=weight)[0]
        i, j = span[n]
        k = rng.choices(range(i, j), weights=value[i:j])[0]
        if fits(k):
            return n, k
    return None


#: a bad autumn: nine in ten of the orders behind January's and February's short-pays and fines really went wrong
BAD = {(o, k) for i, (o, _, shipped, *_) in enumerate(ORDERS) if i % 10 and shipped.month in (10, 11, 12, 1) for k in ("short_ship", "late_otif", "receiving_miscount")}


def _sizes(rows):
    return sorted((k, day.year, a) for _, k, a, day in rows)


def test_where_a_deduction_lands_changes_no_amount(drawn, monkeypatch):
    """Owner queue 20261224-0155, condition 6: the same amounts by type and year, whatever is refused and however the day is drawn."""
    want = _sizes(drawn)
    assert _sizes(sd.bucket3(init_rng(7), ORDERS, BAD, {}, BASE, B)) == want
    monkeypatch.setattr(sd, "land", redrawn)
    again = sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, BASE, B)
    assert _sizes(again) == want and again != drawn


def test_a_refused_order_moves_no_deduction_to_another_day(monkeypatch):
    """2024 and 2025, where every day has orders behind it: the days are the same whatever orders are refused. The plant's are not."""
    days = lambda taken: [r[1:] for r in sd.bucket3(init_rng(7), late, taken, {}, base, B)]  # noqa: E731
    late, base = [(o, p - timedelta(days=700), s - timedelta(days=700), v, name) for o, p, s, v, name in ORDERS] + [
        (f"N{o}", p, s, v, f"N{name}") for o, p, s, v, name in ORDERS], BASE
    same = lambda: sorted(days(set())) == sorted(days(BAD | {(f"N{o}", k) for o, k in BAD}))  # noqa: E731
    assert same()
    monkeypatch.setattr(sd, "land", redrawn)
    assert not same()


# ---------------------------------------------------------------- each deduction's own draws (ruling 20261224-1830)
#: ORDERS as three accounts place them, named as the seeders name them
PLACED = [(i, f"A{n % 3}", day) for n, (i, day, *_) in enumerate(ORDERS)]


def named(placed=PLACED, orders=ORDERS):
    names = sd.order_names(placed)
    return [(*o[:4], names[o[0]]) for o in orders]


def _on(rows, name=lambda order: order):
    """{(type, year, its number, the largest first): (order, day)}."""
    out, seen = {}, defaultdict(int)
    for o, k, a, d in sorted(rows, key=lambda r: (r[1], r[3].year, -r[2], r[3], name(r[0]))):
        out[k, d.year, seen[k, d.year]] = name(o), d, a
        seen[k, d.year] += 1
    return out


def moved(a: dict, b: dict) -> int:
    assert a.keys() == b.keys()
    return sum(a[k] != b[k] for k in a)


def one_run(monkeypatch, *things) -> None:
    """The plant: these draws ("amounts", "day") made in turn over every type and year, as bucket_rows did until ruling 20261225-0030."""
    real, build, run = sd.keyed_rng, sd.bucket_rows, {}

    def start(*args):
        run.update({thing: init_rng(3) for thing in things})                 # a build starts its runs again
        return build(*args)
    monkeypatch.setattr(sd, "bucket_rows", start)
    monkeypatch.setattr(sd, "keyed_rng", lambda *key: run.get(key[-1]) or real(*key))


def freed() -> int:
    """How many deductions sit elsewhere, over five loads freed one after another."""
    was = _on(sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, BASE, B))
    return sum(moved(was, _on(sd.bucket3(init_rng(7), ORDERS, TAKEN - {t}, USED, BASE, B))) for t in sorted(TAKEN)[::120][:5])


def test_a_load_that_is_freed_moves_only_the_deductions_it_wins(monkeypatch):
    assert freed() <= 5
    monkeypatch.setattr(sd, "land", in_turn)
    assert freed() > 5


def one_order_more(rename) -> int:
    """How many of the 2,721 deductions sit elsewhere once an order of ten times the dollars joins early in the list and every later id shifts by one.
    `rename` names the orders."""
    n = next(i for i, o in enumerate(ORDERS) if o[1] == date(2023, 3, 1))
    joined = [*ORDERS[:n], ("new", *ORDERS[n][1:3], 10 * ORDERS[n][3]), *ORDERS[n:]]
    ids = [f"O{i:05d}" for i in range(len(joined))]
    after, placed = [(i, *o[1:4]) for i, o in zip(ids, joined)], [*PLACED[:n], ("new", "A9", ORDERS[n][1]), *PLACED[n:]]
    placed = [(i, *p[1:]) for i, p in zip(ids, placed)]
    back = {i: o[0] for i, o in zip(ids, joined)}
    taken, used = ({(i, "short_ship") for i in ids if (back[i], "short_ship") in TAKEN}, {i: USED[back[i]] for i in ids if back[i] in USED})
    a = sd.bucket3(init_rng(7), rename(PLACED, ORDERS), TAKEN, USED, BASE, B)
    b = sd.bucket3(init_rng(7), rename(placed, after), taken, used, BASE, B)
    return moved(_on(a), _on(b, back.get))


def test_one_order_more_moves_only_what_it_wins():
    """Keyed on the id, a place in the list, it moves nearly every deduction after it."""
    assert 0 < one_order_more(named) <= 40
    assert one_order_more(lambda _placed, orders: [(*o[:4], o[0]) for o in orders]) > 1000


def test_an_orders_name_shifts_for_its_own_account_and_day_alone():
    day = date(2024, 5, 1)
    was = sd.order_names([("1", "A", day), ("2", "A", day), ("3", "B", day), ("4", "A", date(2024, 5, 2))])
    now = sd.order_names([("1", "A", str(day)), ("2", "C", str(day)), ("3", "A", day), ("4", "B", day), ("5", "A", date(2024, 5, 2))])
    assert list(was.values()) == [n for i, n in now.items() if i != "2"] and len(set(now.values())) == 5


def test_an_order_wins_as_often_as_its_dollars_say():
    dollars = {"A": 1000.0, "B": 3000.0, "C": 6000.0}
    won = Counter(min(dollars, key=lambda o: sd.wait((0.5, "other", 2024, n), o, dollars[o])) for n in range(20_000))
    assert {o: won[o] / 20_000 for o in dollars} == pytest.approx({"A": 0.1, "B": 0.3, "C": 0.6}, abs=0.012)     # over 3 standard errors


def test_a_draw_of_nothing_still_has_a_wait(monkeypatch):
    for byte in (b"\x00", b"\xff"):
        monkeypatch.setattr(sd, "blake2b", lambda *_a, digest_size, byte=byte: SimpleNamespace(digest=lambda: byte * digest_size))
        assert 0 <= sd.wait((0.5, "other", 2024, 0), "A", 1.0) < 100


def test_a_deduction_that_finds_no_order_on_its_day_moves_no_other_day(monkeypatch):
    """Every order behind the days of two months is taken for one type. The rows that must look again move; no other's day does. With the days in one run,
    a second look moves every later one."""
    shut = {(o[0], "short_ship") for o in ORDERS if date(2024, 2, 1) <= o[2] <= date(2024, 3, 31)}

    def later():
        a, b = (_on(sd.bucket3(init_rng(7), ORDERS, taken, {}, BASE, B)) for taken in (set(), shut))
        assert sum(a[k][1] != b[k][1] for k in a if k[0] == "short_ship"), "nothing had to look again"
        return sum(a[k][1] != b[k][1] for k in a if k[0] != "short_ship")
    assert later() == 0
    one_run(monkeypatch, "day")
    assert later() > 100


# ---------------------------------------------------------------- a type and year's own streams (ruling 20261225-0030)
#: two type-years, one dealt early and one later
TIPS = [(2023, "label_pallet_asn"), (2024, "short_ship")]


def _a_row_more_at(year: int, kind: str) -> float:
    """The factor on the year's pool at which the type's count, its dollars over their mean, rounds up by one."""
    g10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
    share = g10("bucket_split")()["operational"][2] / 100 * g10("within_bucket_mix")()["mix"]["b3"][kind] / 100
    count = BASE[year] * g10("OPDED")[year - 2023] * share / g10("A1017_MEAN")[kind]
    return (round(count) + 0.5) / count


def _dealt(year: int, factor: float) -> dict:
    """{(type, year): [(cents, order, day)], the largest first} with that year's pool times `factor`."""
    out = defaultdict(list)
    for o, k, a, d in sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, {y: v * (factor if y == year else 1) for y, v in BASE.items()}, B):
        out[k, d.year].append((round(100 * a), o, d))
    return {k: sorted(v, key=lambda r: (-r[0], r[1])) for k, v in out.items()}


def _tipped(year: int, kind: str) -> tuple[int, int]:
    """(rows of every other type and year on another day or at other dollars, rows of the type-year itself that sit elsewhere) when its count goes up by one. The
    cents a year's rounding leaves go on a type's largest row, so a row moves in dollars when it does by more than a cent for each of the type's rows."""
    at = _a_row_more_at(year, kind)
    a, b = _dealt(year, at * (1 - 2e-6)), _dealt(year, at * (1 + 2e-6))
    assert {k for k in a if len(a[k]) != len(b[k])} == {(kind, year)} and len(b[kind, year]) == len(a[kind, year]) + 1
    others = sum(abs(x[0] - y[0]) > len(a[k]) or x[2] != y[2] for k in a if k != (kind, year) for x, y in zip(a[k], b[k]))
    return others, len({r[1:] for r in a[kind, year]} - {r[1:] for r in b[kind, year]})


@pytest.mark.parametrize("year,kind", TIPS)
def test_one_row_more_in_a_type_and_year_deals_no_other_again(monkeypatch, year, kind):
    """A row's number is its place in the draw, so its own type and year keep their places too. What may still move is a row whose order the new one filled."""
    others, own = _tipped(year, kind)
    assert others <= 5 and own <= 1
    for thing in ("amounts", "day"):
        with monkeypatch.context() as m:
            one_run(m, thing)
            assert _tipped(year, kind)[0] > 100, thing


def test_the_rows_are_placed_largest_first_and_told_by_their_place_in_the_draw():
    """Ruling 20261225-0030, section 9. Numbered by size, the row that joins renames every smaller one."""
    of = lambda dollars: sd.amounts(init_rng(4), dollars, 100.0, (40.0, 250.0), 2.56)  # noqa: E731
    was, now = of(100 * 10_000), of(100 * 10_100)
    assert len(now) == len(was) + 1 and [c for _, c in was] == sorted((c for _, c in was), reverse=True) and [n for n, _ in was] != sorted(n for n, _ in was)

    def same(was, now):
        """Whether each number still names the row it did, by its size beside the mean of them all; its day is drawn on that number."""
        a, b = ({n: c / sum(c for n, c in rows if n < len(was)) for n, c in rows} for rows in (was, now))
        return all(b[n] == pytest.approx(a[n], rel=0.001) for n in a)
    by_size = lambda rows: list(enumerate(c for _, c in rows))  # noqa: E731
    assert same(was, now) and not same(by_size(was), by_size(now))


def test_a_type_and_years_dollars_are_its_pools_to_the_cent(drawn):
    """So A4.01's yearly rate cannot move when the amounts are dealt again: a type's rows add up to its share of the year's pool, and every one falls in the year."""
    g10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
    mix, share = g10("within_bucket_mix")()["mix"]["b3"], g10("bucket_split")()["operational"][2]
    want = {(k, y): round(BASE[y] * 100 * rate * share / 100 * part / 100) for y, rate in zip(sorted(BASE), g10("OPDED")) for k, part in mix.items()
            if k not in sd.EVENTS_ONLY}
    for rows in (drawn, sd.bucket3(init_rng(8), ORDERS, TAKEN, USED, BASE, B)):
        got = defaultdict(int)
        for _, k, a, d in rows:
            got[k, d.year] += round(100 * a)
        assert got == want


def test_the_days_first_looked_at_are_the_ones_drawn_before_the_race(monkeypatch):
    """Ruling 20261224-1830: with an order free on every day, the race changes which order carries a deduction and nothing else."""
    def rows():
        return sd.bucket3(init_rng(7), ORDERS, set(), {}, BASE, B)
    now = rows()
    monkeypatch.setattr(sd, "land", in_turn)
    was = rows()
    late = lambda rs: Counter(r[1:] for r in rs if r[3].year > 2023)  # noqa: E731
    assert late(now) == late(was) and _sizes(now) == _sizes(was) and Counter(now) != Counter(was)


def recoded(code) -> int:
    """How many of 500 deductions change their reason code when one more is drawn before them. `code(key, codes)` gives one."""
    keys, codes = [f"RET-A:2024-01-02:{n}" for n in range(500)], [f"C{i}" for i in range(4)]
    was = [code(k, codes) for k in keys]
    now = [code(k, codes) for k in ["one more", *keys]][1:]
    return sum(a != b for a, b in zip(was, now, strict=True))


def test_one_deduction_more_changes_no_others_reason_code():
    """Ruling 20261224-1830, section 3. The old draw, in turn on one stream, is the plant."""
    assert recoded(sd.reason_code) == 0 and sd.reason_code("any", []) is None

    class InTurn:
        def __init__(self):
            self.rng, self.n = init_rng(sd.CODE_SEED), 0

        def __call__(self, _key, codes):
            if self.n == 500:                            # the second build starts the stream again
                self.rng = init_rng(sd.CODE_SEED)
            self.n += 1
            return self.rng.choice(codes)
    assert recoded(InTurn()) > 100
    got = Counter(sd.reason_code(f"k{n}", ["A", "B", "C", "D"]) for n in range(8000))
    assert all(abs(n / 8000 - 1 / 4) < 0.02 for n in got.values()) and len(got) == 4


def test_the_plants_short_ships_are_a405s_short_ship_share_of_a401s_pool_at_a432s_bucket_2():
    """Owner, 2026-12-21: the plant's short-ship deductions and chargebacks sit inside A4.01's pool. Each year's rows sum
    to A4.01 x A4.05's short_ship share x A4.32's bucket-2 weight of the year's base, to the cent, whatever
    the events drew; their sizes against each other stay the events'."""
    from datetime import date
    import seed_deductions as sd
    b = realism_bundle.load()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    want = [r * g10("A405_SHARE")["short_ship"] / 100 * g10("A432_WEIGHTS")["short_ship"][1] / 100 for r in g10("OPDED")]
    assert sd.plant_short_share(b) == pytest.approx(want)
    rows = [(date(2023, 3, 1), 100.0), (date(2023, 9, 1), 300.0), (date(2024, 5, 1), 50.0), (date(2025, 1, 2), 7.0)]
    invoiced = {2023: 1e6, 2024: 2e6, 2025: 3e6}
    got = sd.in_pool(rows, invoiced, b)
    for t, y in enumerate((2023, 2024, 2025)):
        assert round(sum(v for (d, _), v in zip(rows, got) if d.year == y), 2) == round(invoiced[y] * want[t], 2)
    assert got[1] == pytest.approx(3 * got[0], abs=0.02)
    doubled = sd.in_pool(rows + [(date(2023, 6, 1), 400.0)], invoiced, b)
    assert round(sum(doubled[:2]) + doubled[-1], 2) == round(invoiced[2023] * want[0], 2), "more shorts add no dollar"


# ---------------------------------------------------------------- the base (ruling 20261223-0015)
G9 = lambda n: B.constant("group9_ledger", n)  # noqa: E731
YEARS = (2023, 2024, 2025)


def _registered():
    """{channel: {year: dollars}} on the registered curve: A5.38's shares, A8.01's and A11.01's dollars."""
    import company_character as cc
    return {c: dict(zip(YEARS, cc.channel_dollars(B, c))) for c in cc.CHANNELS}


def _bases(world):
    online = {y: world["own_site"][y] + world["amazon"][y] for y in YEARS}
    return {c: sd.pool_base(world[c], online, c, B) for c in b3.CARRIERS}


def test_the_two_carriers_bases_add_to_every_channels_gross():
    """So the pool is A4.01's rate on all of A1.03's gross, small accounts, own site and Amazon included."""
    got = _bases(_registered())
    for t, y in enumerate(YEARS):
        assert sum(base[y] for base in got.values()) == pytest.approx(G9("GROSS")[t] * 1e6)


def test_the_carriers_split_the_base_by_what_each_is_invoiced():
    """The seeder's base, from the parts built when it runs, against tests/bucket3.carried, from the whole world."""
    world = _registered()
    want = b3.carried(world)
    for c, base in _bases(world).items():
        assert base == {y: pytest.approx(want[c][y]) for y in YEARS}, c


def test_the_built_online_dollars_are_in_the_base():
    world = _registered()
    more = world | {"amazon": {y: v + 1_000_000.0 for y, v in world["amazon"].items()}}
    for y in YEARS:
        assert sum(_bases(more)[c][y] - _bases(world)[c][y] for c in b3.CARRIERS) == pytest.approx(1_000_000.0)


def test_bucket_3_on_the_channels_own_dollars_alone_fails_the_mix(drawn):
    """What main drew before the ruling: the pool taken on the carrier's own invoiced dollars."""
    short = sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, _invoiced(), B)
    assert b3.mix_problems(B, BASE, _rows(short))
    assert b3.mix_problems(B, BASE, _rows(drawn)) == []


class _Online:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql):
        assert sql == sd.ONLINE_SQL

    def fetchall(self):
        return self.rows


def test_a_window_year_with_no_online_dollars_stops_the_seeder():
    assert sd.online_gross(_Online([(2022, 9.0), *ONLINE.items()]), B) == ONLINE
    with pytest.raises(RuntimeError, match=r"no own-site or Amazon dollars in \[2024\]"):
        sd.online_gross(_Online([(2023, 1.0), (2025, 1.0)]), B)


def test_a_channel_missing_from_the_built_world_is_no_base():
    world = _registered()
    del world["amazon"][2024]
    with pytest.raises(ValueError, match="amazon"):
        b3.carried(world)


def test_the_seeders_online_dollars_are_the_columns_the_checks_read():
    import company_character as cc
    for c in ("own_site", "amazon"):
        table, day, dollars = cc.CHANNELS[c]
        assert table in sd.ONLINE_SQL and f"extract(year from {day})" in sd.ONLINE_SQL and dollars in sd.ONLINE_SQL


# ---------------------------------------------------------------- bucket 3 alone, on the truth side of the seed runs
RUNS = 30


@cache
def alone_gates():
    import seed_runs
    return [replace(g, waiting="") for g in seed_runs._platform_gates() if g.name.split("[")[0] in b3.ALONE]     # judged here on made-up readings alone


def failed(by_seed: list) -> set[str]:
    """The gates that fail on `by_seed`, each seed's {channel: its structural rows}."""
    return judged([b3.alone_spikes(B, rows) for rows in by_seed])


def judged(stats: list[dict]) -> set[str]:
    """The gates that fail on each seed's {gate: its reading}, judged as a run judges them."""
    from types import SimpleNamespace
    import seed_runs
    outcomes, gates = [{"seed": i} for i in range(len(stats))], alone_gates()
    return {g.name for g in gates if not seed_runs.judge(
        g, outcomes, SimpleNamespace(read=lambda name: {i: s[name] for i, s in enumerate(stats)}), k=seed_runs.family_size(gates, g))["passed"]}


@pytest.fixture(scope="module")
def seeds():
    return [{c: _rows(sd.bucket3(init_rng(100 * i + j), ORDERS, TAKEN, USED, BASE, B)) for j, c in enumerate(b3.CARRIERS)} for i in range(RUNS)]


def flattened(seeds, only):
    """The rows `only` names spread evenly over their year, every other row left alone."""
    return [{c: [r for r in rows if not only(c, r)] + _flat([r for r in rows if only(c, r)]) for c, rows in by.items()} for by in seeds]


def test_the_alone_gates_are_truth_side_centred_on_the_fixture_and_a_family_of_their_own():
    import seed_runs
    import spike_expectation as e
    gates, whole = alone_gates(), seed_runs._platform_gates()
    assert {g.name for g in gates} == {f"{name}[{c} {y}]" for name in b3.ALONE for c in b3.CARRIERS for y in b3.SPIKE_YEARS} == set(e.centres())
    assert all(g.truth_side and (g.centre, g.centre_se) == e.centres()[g.name] and g.family == e.FAMILY for g in gates)
    assert {seed_runs.family_size(whole, g) for g in gates} == {8} and {g.name for g in whole if g.family == e.FAMILY} == {g.name for g in gates}


def test_the_fixture_is_one_whole_block_and_sits_near_a7_19s_multiple():
    import spike_expectation as e
    found = e.load()
    seeds = [int(s) for s in found["worlds"]]
    assert seeds == list(range(seeds[0], seeds[0] + e.WORLDS)) and found["redraws"] == e.REDRAWS
    assert min(e.FIRST_SEED, seeds[0]) >= RUNS        # never a close run's seeds
    assert all(abs(c - B.constant("group10_floors", "A719_SPIKE")) < 0.1 for c, _ in e.centres().values())


def fixture_from(monkeypatch, first: int) -> list:
    """The platform's eight spike gates with the committed readings under another block's seeds."""
    import seed_runs
    import spike_expectation as e
    found = e.load()
    worlds = {str(first + i): w for i, w in enumerate(found["worlds"].values())}
    monkeypatch.setattr(e, "load", lambda: {**found, "worlds": worlds})
    return [g for g in seed_runs._platform_gates() if g.name.split("[")[0] in b3.ALONE]


class NoStore:
    def write(self, *_a):
        raise AssertionError("a waiting gate was measured")
    read = write


def test_no_spike_gate_reads_a_world_or_passes_or_fails_on_the_old_centres(monkeypatch, capsys):
    """The centres of 3100 to 3163 come from worlds that drew the day again (owner queue 20261224-0155): the gates wait for the new ones."""
    import seed_runs as sr
    old = fixture_from(monkeypatch, 3100)
    assert len(old) == 8 and all(g.waiting.startswith("waiting for centres") for g in old)
    for g in old:
        with pytest.raises(RuntimeError, match="may read no world"):
            g.check(0)
    for other in (True, False):
        gates = [*old, sr.Gate("other", "hard", lambda _s, ok=other: sr.Outcome(passed=ok))]
        entry = sr.seed_entry(0, lambda _s: None, gates, truth_store=NoStore())
        assert set(entry["outcomes"]) == {"other"}
        for sent in (None, {g.name: False for g in old}):                            # judged here, and by GitHub's truth job
            rec = sr._judged(sr.RunRecord("c", [0], {g.name: [] for g in gates}), [entry], None, gates, NoStore(), truth_verdicts=sent)
            assert all(rec.verdicts[g.name]["passed"] is None for g in old) and rec.passed is other
    monkeypatch.setattr(sr, "write_record", lambda _rec: "")
    for name in ("_print_scan_terms", "_print_shelves", "_print_slowest"):
        monkeypatch.setattr(sr, name, lambda _rec: None)
    sr._report(rec)
    lines = [ln for ln in capsys.readouterr().out.splitlines() if "bucket3_alone" in ln]
    assert len(lines) == 8 and all("waiting for centres" in ln and "PASS" not in ln and "FAIL" not in ln for ln in lines)


def test_the_spike_gates_wait_until_their_own_block_is_drawn_and_no_longer(monkeypatch):
    import spike_expectation as e
    import ci_seeds
    import r7_ledger_check
    assert any("wait for their centres" in line for line in r7_ledger_check.OWED_BY_U11) == bool(e.waiting())       # owed until the fixture is drawn
    monkeypatch.setattr(ci_seeds, "refuse_stale", lambda *_a: None)
    fixture_from(monkeypatch, 3100)
    with pytest.raises(RuntimeError, match="waiting for centres"):
        ci_seeds.main(["calibrated", "--tier", "close"])
    assert ci_seeds.main(["calibrated", "--tier", "mid"]) == 0
    assert not any(g.waiting for g in fixture_from(monkeypatch, e.FIRST_SEED)) and ci_seeds.main(["calibrated", "--tier", "close"]) == 0


def near_the_centres(shift=None) -> list[dict]:
    """Thirty seeds' readings around the fixture's centres, scattered as its worlds are; `shift` {gate: how far off its centre}."""
    import spike_expectation as e
    worlds, rng = list(e.load()["worlds"].values()), init_rng(5)
    spread = {k: statistics.stdev(w[k] for w in worlds) for k in worlds[0]}
    noise = [rng.gauss(0, 1) for _ in range(RUNS)]
    mean = statistics.fmean(noise)
    return [{k: c + (n - mean) * spread[k] + (shift or {}).get(k, 0) for k, (c, _) in e.centres().items()} for n in noise]


def test_a_mean_off_its_expected_figure_by_more_than_17as_width_fails_and_by_less_passes():
    """Owner queue 20261223-2358, point 7. The width is the seeds' own and the centre's error, for a family of eight."""
    import seed_runs
    import spike_expectation as e
    assert judged(near_the_centres()) == set()
    for k, (_, se) in e.centres().items():
        sd = statistics.stdev(r[k] for r in near_the_centres())
        wide = seed_runs.family_z(8) * (sd ** 2 / RUNS + se ** 2) ** 0.5
        assert judged(near_the_centres({k: 1.05 * wide})) == judged(near_the_centres({k: -1.05 * wide})) == {k}
        assert judged(near_the_centres({k: 0.95 * wide})) == set()


def test_thirty_seeds_at_a7_19s_multiple_pass_alone(seeds):
    assert failed(seeds) == set()


def test_the_day_drawn_again_fails_the_short_ship_gates_and_drawn_once_passes(monkeypatch):
    """Condition 8 of owner queue 20261224-0155, on thirty made-up seeds after a bad autumn. No gate reads short_ship alone: the event types' hold it."""
    worlds = lambda: [{c: _rows(sd.bucket3(init_rng(100 * i + j), ORDERS, BAD, {}, BASE, B)) for j, c in enumerate(b3.CARRIERS)} for i in range(RUNS)]  # noqa: E731
    assert failed(worlds()) == set()
    monkeypatch.setattr(sd, "land", redrawn)
    assert {f"bucket3_alone_spike_event_types[{c} {y}]" for c in b3.CARRIERS for y in b3.SPIKE_YEARS} <= failed(worlds())


def test_a_flat_channel_year_fails_its_own_two_gates(seeds):
    bad = failed(flattened(seeds, lambda c, r: c == "distributor" and r[2].year == 2025))
    assert bad == {f"{name}[distributor 2025]" for name in b3.ALONE}


def test_the_dropped_types_flat_alone_are_seen_and_the_public_gates_rows_do_not_hold_them(seeds):
    import seed_assessment as sa
    flat = flattened(seeds, lambda _c, r: r[0] in sa.event_types())
    assert {n for n in failed(flat) if n.startswith("bucket3_alone_spike_event_types")} == {
        f"bucket3_alone_spike_event_types[{c} {y}]" for c in b3.CARRIERS for y in b3.SPIKE_YEARS}
    assert b3.calendar_rows(B, flat[0]["retailer"]) == b3.calendar_rows(B, seeds[0]["retailer"])


def test_half_the_spike_fails(seeds):
    """Every other January and February row moved to a summer month: about 1.2 times, half of A7.19's rise."""
    def halved(rows):
        n, out = 0, []
        for k, a, d in rows:
            n += d.month in b3.SPIKE_MONTHS
            out.append((k, a, d.replace(month=7) if d.month in b3.SPIKE_MONTHS and n % 7 == 0 else d))
        return out
    assert len(failed([{c: halved(rows) for c, rows in by.items()} for by in seeds])) == 8


def test_short_ship_flat_alone_is_seen(seeds):
    """The type no gate read before: its rows are bucket 3's once the plant's short-pays are out (structural_rows)."""
    flat = flattened(seeds, lambda _c, r: r[0] == "short_ship")
    assert {f"bucket3_alone_spike_event_types[retailer {y}]" for y in b3.SPIKE_YEARS} <= failed(flat)


def test_an_errors_deduction_and_a_plants_short_pay_are_out_before_the_spike_is_read():
    """What makes these gates bucket 3's alone, on the query itself: D2 is named in truth, D3 sits on an order with a line shipped short. D4's order
    shipped whole, and D5 is no short_ship."""
    import po_world
    rows = [dict(deduction_id=f"D{i}", deduction_type=k, amount="1.0", deduction_date="2024-01-05", order_id=o)
            for i, k, o in ((1, "other", "O1"), (2, "other", "O1"), (3, "short_ship", "O1"), (4, "short_ship", "O2"), (5, "late_otif", "O1"))]
    cur = po_world.Sql({"truth.deduction_errors": [dict(deduction_id="D2")], "raw.retailer_deductions": rows,
                        "raw.retailer_shipments": [dict(shipment_id=f"S{n}", order_id=f"O{n}") for n in (1, 2)],
                        "raw.retailer_shipment_lines": [dict(shipment_id="S1", units_shipped="90", units_ordered="100"),
                                                        dict(shipment_id="S2", units_shipped="100", units_ordered="100")]})
    assert b3.structural_rows(cur, "retailer") == [(k, 1.0, date(2024, 1, 5)) for k in ("other", "short_ship", "late_otif")]
