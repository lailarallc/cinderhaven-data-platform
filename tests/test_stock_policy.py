"""The plant's stock policy (owner's ruling 1, 2026-12-24): what it plans to hold is A9.21, how long a run takes reads A5.29. Fast
tier, no database: seed_costing.simulate on a flat made-up demand."""
from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation")]

import realism_bundle  # noqa: E402
import seed_costing as sc  # noqa: E402
from seed_config import A529_LEAD_WEEKS  # noqa: E402

WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(157)]
A_DAY = 1000


def _made(monkeypatch, mode, stop=None):
    """(runs, {week: units on hand}) of one size selling A_DAY units every day, up to `stop`."""
    monkeypatch.setitem(sc.MODE, "s", mode)
    if stop:
        monkeypatch.setitem(sc.DISCONTINUED, "s", stop)
    sales = {"s": [dict(sold_on=w - timedelta(days=k), channel="dtc", order_id=f"{w}{k}", units=A_DAY)
                   for w in WEEKS for k in range(7) if not stop or w - timedelta(days=k) < stop]}
    runs, _l, _b, snaps, _i = sc.simulate({"s": {"product_line": "Artisan Sauces"}}, {}, sales, {}, [], {"s": 2000}, weeks=WEEKS)
    return runs, {w: on_hand for w, _s, on_hand, *_ in snaps}


def test_the_plan_is_a921s_days():
    policy = sc.stock_policy()
    assert (policy.goods, policy.build_share) == ([38, 40, 42], 0.40)
    assert [sc.SAFETY_DAYS + c / 2 for c in policy.cover] == policy.goods


class ReadsTheHeldStock(sc.StockPolicy):
    """The planted break: a plan that reads A9.12, the stock held, as it did before 2026-12-27."""

    def __init__(self, bundle):
        super().__init__(bundle)
        self.goods = [d - bundle.constant("group9_ledger", "DAYS_RAW_PACK") for d in bundle.constant("group9_ledger", "DIO")]
        self.build_share = bundle.constant("group9_ledger", "BUILD_PCT")


class Held:
    """The bundle with A9.12's stock held at other figures, made up: three days and ten points lower."""

    def constant(self, module, name):
        found = realism_bundle.load().constant(module, name)
        return [d - {"DIO": 3, "BUILD_PCT": 0.10}[name] for d in found] if name in ("DIO", "BUILD_PCT") else found


def test_the_plan_does_not_move_with_the_stock_held():
    plan = lambda policy: (policy.goods, policy.build_share)  # noqa: E731
    now = plan(sc.StockPolicy(realism_bundle.load()))
    assert plan(sc.StockPolicy(Held())) == now
    reads = plan(ReadsTheHeldStock(realism_bundle.load()))
    assert reads != now and plan(ReadsTheHeldStock(Held())) != reads      # the planted break is off the plan, and moves


def test_the_plan_is_the_ledgers_a921():
    """The plan the build works to is the one the spec prints under A9.21; the planted break reads A9.12 and is not."""
    b = realism_bundle.load()
    a921 = (b.constant("group9_ledger", "PLAN_GOODS_DAYS"), b.constant("group9_ledger", "PLAN_BUILD_PCT"))
    plan = lambda policy: (policy.goods, policy.build_share)  # noqa: E731
    assert plan(sc.StockPolicy(b)) == a921 != plan(ReadsTheHeldStock(b))


READS_A912 = re.compile(r"""["'.](DIO|DAYS_RAW_PACK|BUILD_PCT)\b""")


def test_no_generator_reads_a912s_days():
    """The plan was the one reader (ruling 20261227-2355). The ledger's own series still carry A9.12 to the supplier's invoices."""
    found = [p.name for p in sorted((ROOT / "generation").glob("*.py")) if READS_A912.search(p.read_text(encoding="utf-8"))]
    assert not found and READS_A912.search('g9("DIO")') and READS_A912.search("ledger.DIO[0]")


def test_the_q4_build_is_the_ledgers_ramp():
    """Nothing before August, all of it at the end of September, none left on 31 December."""
    policy, share = sc.stock_policy(), sc.PLANNED_BUILD_SHARE
    for t, year in enumerate((2023, 2024, 2025)):
        held = lambda m, d: policy.safety(date(year, m, d)) - sc.SAFETY_DAYS  # noqa: E731
        assert held(7, 31) == 0 < held(8, 1) < held(9, 1) < held(9, 30)
        assert held(9, 30) == pytest.approx(share * policy.goods[t])
        assert held(12, 31) == pytest.approx(0)


@pytest.mark.parametrize("mode", ["in", "co"])
def test_a_run_takes_its_plants_lead_time(monkeypatch, mode):
    runs, _ = _made(monkeypatch, mode)
    assert {(done - ordered).days for _r, _s, _x, ordered, done, *_ in runs} == {7 * A529_LEAD_WEEKS[mode]}


@pytest.mark.parametrize("mode", ["in", "co"])
def test_a_flat_demand_is_held_at_about_the_rows_days(monkeypatch, mode):
    """Within a week's sales a year: a shelf looked at once a week cannot be nearer than that. The build is in the average."""
    policy, (_, held) = sc.stock_policy(), _made(monkeypatch, mode)
    for t, year in enumerate((2023, 2024, 2025)):
        days = [n / A_DAY for w, n in held.items() if w.year == year]
        built = [policy.safety(w) - sc.SAFETY_DAYS for w in held if w.year == year]
        assert abs(sum(days) / len(days) - policy.goods[t] - sum(built) / len(built)) < 7, year


def test_a_planned_shelf_never_ends_a_week_empty(monkeypatch):
    for mode in A529_LEAD_WEEKS:
        assert all(_made(monkeypatch, mode)[1].values())


def test_a_size_that_leaves_the_catalogue_is_not_made_for_sales_it_will_not_have(monkeypatch):
    gone = date(2024, 9, 1)
    runs, held = _made(monkeypatch, "in", stop=gone)
    assert held[max(held)] <= 2000, "more than a minimum run is left on the shelf"
