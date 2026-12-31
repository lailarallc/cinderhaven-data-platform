"""A4.01's level is judged on the average of the datasets (seed_runs.py's a401_deduction_rate gates): the gates can pass and can fail, on planted datasets and
no database. And what a dataset's rate reads:
both deduction and both chargeback tables, every reason typed, over every channel's gross (ruling 20261223-0015)."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

import rate_queries as rq
import realism_bundle
import seed_runs

B = realism_bundle.load()
ROW = B.constant("group10_floors", "OPDED")
TYPES = frozenset(B.constant("group10_floors", "A405_SHARE"))
FIRST = 2023  # contract: not a registry value -- the planted world's first year
KIND = sorted(TYPES)[0]


YEARS_READ = len(ROW)
N = seed_runs.RULED_SEED_COUNT


def world(rates):
    gross = {FIRST + t: 1_000_000.0 for t in range(len(rates))}
    return {y: [(KIND, g * r)] for (y, g), r in zip(gross.items(), rates)}, gross


def read(rates) -> dict:
    return rq.a401_rates(*world(rates), TYPES, FIRST, YEARS_READ)


class Store:
    def __init__(self, stats):
        self.stats = stats

    def read(self, gate):
        return {seed: rates[gate] for seed, rates in self.stats.items()}


def judged(datasets: list) -> list[bool]:
    """The run's own three gates, as a run judges them, over planted datasets (each a list of the three years' rates, shares of gross)."""
    store, seeds = Store({i: read(r) for i, r in enumerate(datasets)}), [{"seed": i} for i in range(len(datasets))]
    gates = {g.name: g for g in seed_runs._platform_gates() if g.name in rq.a401_bands(ROW)}
    assert list(gates) == [rq.a401_name(t) for t in range(YEARS_READ)]
    verdicts = [seed_runs.judge(g, seeds, store) for g in gates.values()]
    assert all(v == {"kind": "mean", "truth_side": True, "passed": v["passed"]} for v in verdicts), "more than pass or fail leaves"
    return [v["passed"] for v in verdicts]


def apart(by: float, wide: float = 0.0) -> list:
    """N datasets whose average is A4.01's row and `by`, each `wide` over or under that average, turn about."""
    return [[r + by + (wide if i % 2 else -wide) for r in ROW] for i in range(N)]


def test_datasets_that_average_a4_01_pass_though_each_alone_is_outside_the_room():
    assert judged(apart(0.0, wide=4 * rq.ROOM)) == [True] * YEARS_READ


@pytest.mark.parametrize("side", [-1, 1])
def test_an_average_just_inside_the_room_passes_and_just_outside_fails(side):
    assert judged(apart(side * rq.ROOM * 0.99)) == [True] * YEARS_READ
    assert judged(apart(side * rq.ROOM * 1.01)) == [False] * YEARS_READ


@pytest.mark.parametrize("year", range(3))
def test_each_year_is_judged_on_its_own(year):
    datasets = apart(0.0)
    for d in datasets:
        d[year] *= 1.1
    assert judged(datasets) == [t != year for t in range(YEARS_READ)]


def test_the_room_is_an_eighth_of_a_point_whatever_the_datasets_spread_or_number():
    """It is the row's own, never the datasets' width: a wide scatter buys no room, and more datasets take none away."""
    bands = rq.a401_bands(ROW)
    for g in (g for g in seed_runs._platform_gates() if g.name in bands):
        assert g.centre is None and all(g.band(n) == bands[g.name] for n in (2, N)) and g.band(N)[1] - g.band(N)[0] == pytest.approx(0.25)
    assert judged(apart(rq.ROOM * 1.01, wide=4 * rq.ROOM)) == [False] * YEARS_READ


def test_a_dataset_the_store_does_not_hold_fails_the_average():
    g = next(g for g in seed_runs._platform_gates() if g.name == rq.a401_name(0))
    assert not seed_runs.judge(g, [{"seed": 0}, {"seed": 1}], Store({0: read(ROW)}))["passed"]


def test_a_year_with_no_gross_or_no_deduction_stops_the_reading():
    rows, gross = world(ROW)
    del gross[FIRST + 1]
    with pytest.raises(RuntimeError, match="y2: no gross"):
        rq.a401_rates(rows, gross, TYPES, FIRST, YEARS_READ)
    with pytest.raises(RuntimeError, match="y3: no deduction"):
        read([*ROW[:2], 0.0])


def test_a_type_outside_a4_05_is_not_counted():
    rows, gross = world(ROW)
    rows = {y: r + [("slotting", gross[y])] for y, r in rows.items()}
    assert rq.a401_rates(rows, gross, TYPES, FIRST, YEARS_READ) == read(ROW)


def test_the_line_a_dataset_prints_says_it_is_read_and_names_the_published_one():
    assert rq.a401_line(0, {rq.a401_name(0): 1.23456}) == "A4.01 READ, NOT JUDGED, dataset 0 (the published one), % of gross: y1 1.235"
    assert "published" not in rq.a401_line(7, read(ROW))


# ---------------------------------------------------------------- what the check reads
GENERATION = Path(__file__).resolve().parents[1] / "generation"
#: the reasons each seeder names, read off its chargeback writers by hand on 2026-12-23, so the scan below is held to them
WRITTEN = {"seed_retailer": set(),
           "seed_distributor": set(),
           "seed_item_setup": {"label_fine"}, "seed_assessment": {"late_delivery", "late_fee", "short_case_fine", "asn_fine"}}


def reasons(source: str) -> set[str]:
    """Every chargeback reason a seeder's source can write: the module's REASON, or the assessment's four. The channel seeders write none of
    their own: seed_retailer's last, a line refused on quality, went with A6.21's split, and its old loop only spends its draws."""
    named = {t.id: v for n in ast.parse(source).body if isinstance(n, ast.Assign)
             for t, v in (zip(n.targets[0].elts, n.value.elts) if isinstance(n.targets[0], ast.Tuple) and isinstance(n.value, ast.Tuple)
                          else [(n.targets[0], n.value)]) if isinstance(t, ast.Name)}
    return {ast.literal_eval(named[k]) for k in ("REASON", "LATE", "LATE_FEE", "SHORT_FINE", "NOTICE") if k in named}


@pytest.mark.parametrize("module", sorted(WRITTEN))
def test_every_reason_a_seeder_can_write_has_a_type(module):
    got = reasons((GENERATION / f"{module}.py").read_text(encoding="utf-8"))
    assert got == WRITTEN[module]
    assert got - set(rq.CHARGEBACK_TYPE) == set()


def test_the_table_names_a405s_types_and_no_reason_nobody_writes():
    assert set(rq.CHARGEBACK_TYPE.values()) <= TYPES
    assert set(rq.CHARGEBACK_TYPE) == set.union(*WRITTEN.values())


class Conn:
    """The world's rows, `rows` {table: [(year, kind, dollars)]} and `gross` {table: {year: dollars}}: a table gives its
    rows only to a query that names it."""

    def __init__(self, rows, gross):
        self.rows, self.gross = rows, gross

    def cursor(self):
        return self

    __enter__ = lambda self: self  # noqa: E731
    __exit__ = lambda self, *_a: None  # noqa: E731

    def execute(self, sql, _args=None):
        self.answer = [(t, *r) for t, rs in self.rows.items() if t in sql for r in rs]
        if not self.answer:
            self.answer = [x for t, years in self.gross.items() if t in sql for x in years.items()]

    def fetchall(self):
        return self.answer


ORDERS = {"raw.retailer_orders": 40.0, "raw.distributor_orders": 30.0, "raw.small_account_orders": 5.0,
          "raw.amazon_orders": 10.0, "raw.shopify_orders": 15.0}
YEARS = range(FIRST, FIRST + 3)


def conn(rows, orders=ORDERS):
    return Conn(rows, {t: {y: v for y in YEARS} for t, v in orders.items()})


ONE_OF_EACH = {"raw.retailer_deductions": [(FIRST, "short_ship", 1.0)], "raw.distributor_deductions": [(FIRST, "late_otif", 2.0)],
               "raw.retailer_chargebacks": [(FIRST, "label_fine", 4.0)], "raw.distributor_chargebacks": [(FIRST, "late_delivery", 8.0)]}


def test_all_four_tables_count_over_every_channels_gross():
    rows, gross = rq.read_by_year(conn(ONE_OF_EACH))
    assert rows == {FIRST: [("short_ship", 1.0), ("late_otif", 2.0), ("label_pallet_asn", 4.0), ("late_otif", 8.0)]}
    assert gross == {y: 100.0 for y in YEARS}
    assert rq.deduction_rate(rows[FIRST], gross[FIRST], TYPES) == pytest.approx(0.15)
    assert (rq.read_rows(conn(ONE_OF_EACH)), rq.read_gross(conn(ONE_OF_EACH))) == (rows[FIRST], 300.0)


@pytest.mark.parametrize("table", ["raw.retailer_chargebacks", "raw.distributor_chargebacks"])
def test_a_reason_outside_the_table_fails_the_check(table):
    with pytest.raises(rq.UnmappedReason, match=f"{table}: .*'temperature'"):
        rq.read_by_year(conn(ONE_OF_EACH | {table: [(FIRST, "temperature", 1.0)]}))


@pytest.mark.parametrize("table", sorted(ORDERS))
def test_a_channel_with_no_dollars_fails_the_check(table):
    with pytest.raises(RuntimeError, match="gross is every channel's"):
        rq.read_by_year(conn(ONE_OF_EACH, {t: v for t, v in ORDERS.items() if t != table}))
