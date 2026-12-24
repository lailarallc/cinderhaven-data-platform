"""A4.01's level check (tests/rate_queries.a401_gaps) can pass and can fail: planted years, no database. And what it reads:
both deduction and both chargeback tables, every reason typed, over every channel's gross (ruling 20261223-0015)."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

import rate_queries as rq
import realism_bundle

B = realism_bundle.load()
ROW = B.constant("group10_floors", "OPDED")
TYPES = frozenset(B.constant("group10_floors", "A405_SHARE"))
FIRST = 2023  # contract: not a registry value -- the planted world's first year
KIND = sorted(TYPES)[0]


def world(rates):
    gross = {FIRST + t: 1_000_000.0 for t in range(len(rates))}
    return {y: [(KIND, g * r)] for (y, g), r in zip(gross.items(), rates)}, gross


def test_a_world_on_a4_01_passes():
    assert rq.a401_gaps(*world(ROW), ROW, TYPES, FIRST) == []


def test_a_world_just_inside_the_room_passes_and_just_outside_fails():
    assert rq.a401_gaps(*world([r - rq.ROOM * 0.99 for r in ROW]), ROW, TYPES, FIRST) == []
    assert len(rq.a401_gaps(*world([r + rq.ROOM * 1.01 for r in ROW]), ROW, TYPES, FIRST)) == len(ROW)


@pytest.mark.parametrize("year", range(3))
def test_each_year_is_judged_on_its_own(year):
    rates = list(ROW)
    rates[year] = ROW[year] / 2
    assert [g.split(":")[0] for g in rq.a401_gaps(*world(rates), ROW, TYPES, FIRST)] == [f"y{year + 1}"]


def test_a_year_with_no_gross_fails():
    rows, gross = world(ROW)
    del gross[FIRST + 1]
    assert rq.a401_gaps(rows, gross, ROW, TYPES, FIRST) == ["y2: no gross"]


def test_a_type_outside_a4_05_is_not_counted():
    rows, gross = world(ROW)
    rows = {y: r + [("slotting", gross[y])] for y, r in rows.items()}
    assert rq.a401_gaps(rows, gross, ROW, TYPES, FIRST) == []


# ---------------------------------------------------------------- what the check reads
GENERATION = Path(__file__).resolve().parents[1] / "generation"
#: the reasons each seeder names, read off its chargeback writers by hand on 2026-12-23, so the scan below is held to them
WRITTEN = {"seed_retailer": {"receiving_discrepancy"},
           "seed_distributor": set(),
           "seed_item_setup": {"label_fine"}, "seed_assessment": {"late_delivery", "late_fee", "short_case_fine", "asn_fine"}}


def reasons(source: str) -> set[str]:
    """Every chargeback reason a seeder's source can write: the third cell of a row its event writer appends, and the module's REASON,
    or the assessment's four.
    seed_retailer's old loop only spends its draws. A third cell that is no literal is a reason nobody can read here."""
    found = set()
    for f in [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)]:
        for n in ast.walk(f):
            if f.name == "generate_operational_chargebacks" and isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "append":
                cell = n.args[0].elts[2]
                assert isinstance(cell, ast.Constant), f"line {cell.lineno}: a chargeback reason that is not a literal"
                found.add(cell.value)
    named = {t.id: v for n in ast.parse(source).body if isinstance(n, ast.Assign)
             for t, v in (zip(n.targets[0].elts, n.value.elts) if isinstance(n.targets[0], ast.Tuple) and isinstance(n.value, ast.Tuple)
                          else [(n.targets[0], n.value)]) if isinstance(t, ast.Name)}
    return found | {ast.literal_eval(named[k]) for k in ("REASON", "LATE", "LATE_FEE", "SHORT_FINE", "NOTICE") if k in named}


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
