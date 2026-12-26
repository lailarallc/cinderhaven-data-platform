"""tests/probes/case_pack_moves.py: ruling 20261225-1500's four rules, on two small worlds made here, each on a planted break, and on the seeders' own planner.
No database, no build."""
from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

import ci_seeds
from probes import case_pack_moves as m

W, K, U = "RET-WALMART", "RET-KROGER", "DIST-UNFI"
A23, B23, A24, B24, A25 = date(2023, 3, 6), date(2023, 6, 5), date(2024, 3, 4), date(2024, 8, 7), date(2025, 2, 3)
PRICES = {"A": 300, "B": 200, "C": 100}


def price(_channel, _account, sku, _day):
    return PRICES[sku]


def _po(i, account, day, units, shipped=None):
    return [(i, account, day, sku, n, D(PRICES[sku]) / 100, n if shipped is None else shipped, n) for sku, n in units.items()]


def _world(**pos):
    """The two channels' POs, each replaced by name."""
    plan = {"R1": (W, A23, {"A": 10, "B": 30}), "R2": (W, B23, {"A": 20}), "R3": (W, B24, {"A": 10}), "R4": (W, A25, {"A": 10, "B": 30}),
            "R5": (K, A23, {"A": 10}), "R6": (K, B24, {"A": 10}), "R7": (K, A25, {"A": 10}), **{i: p for i, p in pos.items() if i[0] == "R"}}
    other = {"D1": (U, A23, {"A": 10}), "D2": (U, A24, {"A": 10}), "D3": (U, A25, {"A": 10}), **{i: p for i, p in pos.items() if i[0] == "D"}}
    small = {"S1": ("SA-1", A24, {"C": 12}), **{i: p for i, p in pos.items() if i[0] == "S"}}
    return {name: [r for i, p in rows.items() if p for r in _po(i, *p)] for name, rows in (("retailer", plan), ("distributor", other), ("small_account", small))}


WAS = _world()
#: As the ruling reads it: the surge's order; a PO of 2023 takes another size and another of that year moves by the same dollars; 2025 carries it.
AS_READ = {"R1": (W, A23, {"A": 10, "C": 60}), "R3": (W, B24, {"A": 40}), "R4": (W, A25, {"A": 12, "B": 27})}
NOW = _world(**AS_READ)


@pytest.fixture(autouse=True)
def january(monkeypatch, request):
    """The fourth rule plans Walmart, which these small worlds cannot: it has its own tests below."""
    if "pair" not in request.fixturenames:
        monkeypatch.setattr(m, "by_january", lambda *_a: True)


def _failed(now, was=WAS) -> set[str]:
    return {name for name, ok in m.checks(was, now, price).items() if not ok}


def test_what_the_ruling_reads_passes_and_is_counted():
    assert _failed(NOW) == set()
    found = m.figures(WAS, NOW, price)
    assert [found[c] for c in m.CHECKS] == [1, 1, 1, 1] and found["other accounts judged"] == 3
    assert found["POs of 2023 that take another size"] == 1 and found["POs of 2025 with the same sizes and other units"] == 1
    assert found["accounts whose 2025 POs moved"] == 1
    assert not any("2024" in what for what in found if what not in m.CHECKS)              # the disaster's own year is not counted


def test_the_three_accounts_may_place_other_dollars_in_2024_and_no_other_year():
    was, at = _world(R6=(K, B24, {"A": 10})), {**NOW, "retailer": [(*r[:7], r[7] - 4) if r[0] == "R6" else r for r in NOW["retailer"]]}
    assert _failed(at, was) == set()                                    # Kroger's cut: fewer current units, the same first asked for
    assert _failed(_world(**{**AS_READ, "R4": (W, A25, {"A": 13, "B": 27})})) == {m.PLACED}
    assert _failed(_world(**{**AS_READ, "R1": (W, A23, {"A": 10, "C": 61})})) == {m.PLACED}


@pytest.mark.parametrize("now", [{"D2": (U, A24, {"A": 11})}, {"S1": ("SA-1", A24, {"C": 24})}], ids=["a distributor's 2024", "the small accounts' 2024"])
def test_another_account_that_places_other_dollars_fails(now):
    assert _failed(_world(**{**AS_READ, **now})) == {m.PLACED, m.ALONE}


@pytest.mark.parametrize("at", [("D1", A23), ("D2", A24), ("D3", A25)], ids=["2023", "2024", "2025"])
def test_another_account_that_takes_another_size_at_the_same_dollars_fails(at):
    """What the two rules before it let by: the same dollars, and a PO that takes another size."""
    i, day = at
    assert _failed(_world(**{**AS_READ, i: (U, day, {"B": 15})})) == {m.ALONE} | ({m.OTHER_YEARS} if day.year != 2024 else set())


@pytest.mark.parametrize("day", [A23, A24, A25], ids=["2023", "2024", "2025"])
def test_kroger_and_sprouts_may_not_differ_either(day):
    """At the same dollars, in any year: their cuts leave the sizes and the units first asked for."""
    was = _world(R9=("RET-SPROUTS", day, {"A": 10, "B": 30}))
    failed = _failed(_world(**{**AS_READ, "R9": ("RET-SPROUTS", day, {"A": 12, "B": 27})}), was)
    assert failed == {m.ALONE} | ({m.OTHER_YEARS} if day.year != 2024 else set())


@pytest.mark.parametrize("now", [{"R4": None}, {"R4": (W, A25 + timedelta(1), {"A": 12, "B": 27})}, {"R8": (W, B23, {"A": 10})}], ids=["gone", "on another day", "added"])
def test_a_po_of_walmarts_in_one_world_only_fails(now):
    assert m.OTHER_YEARS in _failed(_world(**{**AS_READ, **now}))


def test_the_dollars_are_the_lines_not_cancelled_at_their_current_units():
    """Units first asked for are worked back through drawn revisions, and a cancelled line's units are ordered again on another PO."""
    first_asked_otherwise = {**NOW, "retailer": [(*r[:4], r[4] + 6, *r[5:]) if r[0] == "R4" and r[3] == "A" else r for r in NOW["retailer"]]}
    assert _failed(first_asked_otherwise) == set()
    row = lambda i, day, units, live: (i, W, day, "A", units, D("3"), live, live)  # noqa: E731
    cancelled = {**WAS, "retailer": [*WAS["retailer"], row("R8", B23, 10, 0), row("R9", B23, 5, 15)]}       # R8's ten are on R9
    live = {**NOW, "retailer": [*NOW["retailer"], row("R8", B23, 10, 10), row("R9", B23, 5, 5)]}
    assert _failed(live, cancelled) == set()
    lost = {**NOW, "retailer": [*NOW["retailer"], row("R8", B23, 10, 0), row("R9", B23, 5, 5)]}
    assert _failed(lost, cancelled) == {m.PLACED}


def test_a_po_placed_the_same_and_invoiced_otherwise_is_counted_not_judged():
    now = {**NOW, "retailer": [(*r[:6], r[6] - 1, r[7]) if r[0] == "R5" else r for r in NOW["retailer"]]}
    assert _failed(now) == set() and m.figures(WAS, now, price)["POs of 2023 placed the same and invoiced otherwise"] == 1


@pytest.mark.parametrize("now, said", [({**NOW, "distributor": []}, "empty"), (WAS, "not the two worlds")])
def test_worlds_that_cannot_be_judged_stop_it(now, said):
    with pytest.raises(ValueError, match=said):
        m.checks(WAS, now, price)


def test_it_reads_no_truth_and_no_ledger():
    assert "truth" not in "".join(m.READS.values()) and set(m.READS) == {"retailer", "distributor", "small_account"}


# ---------------------------------------------------------------- the planner the rules were read off
@pytest.fixture(scope="module")
def pair():
    """Walmart's made-up sales with the surge and without, as the disaster moves them, each planned and lived through its revisions: (the prices, the two
    Sales, the two worlds)."""
    from random import Random
    import seed_config as c
    import seed_orders
    import seed_po_revisions
    g = Random(1)
    skus = [p["sku"] for p in c.ALL_SKUS if p["available_from"] < date(2023, 6, 1)][:12]
    first = {p["sku"]: p["available_from"] for p in c.ALL_SKUS if p["sku"] in skus}
    level = {s: g.uniform(3000, 40000) for s in skus}
    units = {s: {w: float(round(level[s] * g.lognormvariate(0, 0.08))) for w in seed_orders.week_ends() if first[s] < w} for s in skus}
    size, year = units[skus[0]], [w for w in seed_orders.week_ends() if w.year == 2024]
    week = next(w for w in year if w > date(2024, 8, 5))
    others = [w for w in year if w != week]
    less = {w: round(size[w] * 0.02) for w in others}
    moved = {**size, **{w: size[w] - n for w, n in less.items()}, week: size[week] + sum(less.values())}
    off, on = (seed_orders.Sales(W, {**units, skus[0]: x}, first, {}) for x in (size, moved))
    real = m.planned_at()
    p = lambda channel, account, sku, day: PRICES.get(sku) or real(channel, account, sku, day)  # noqa: E731

    def world(sales):
        plan = seed_orders.plan_account(c.init_rng(seed_orders.STREAMS[W]), W, sales, lambda s, d: p("retailer", W, s, d) / 100)
        lived = [o for _, o in seed_po_revisions.wholesale([(W, po) for po in plan], lambda _a, s, d: p("retailer", W, s, d) / 100, window={W: 0})]
        rows = [(f"RO-{n}", W, o.day, ln.sku, ln.original, D(1), ln.current, ln.current) for n, o in enumerate(lived) if o.day.year < 2026 for ln in o.lines]
        assert any(ln.cancelled for o in lived for ln in o.lines)                  # kept cancels, whose units are on another PO
        return {"retailer": rows, "distributor": WAS["distributor"], "small_account": WAS["small_account"], m.SALES: sales}
    return p, off, on, world(off), world(on)


def test_the_planner_and_the_revisions_keep_the_four_rules(pair):
    p, _off, _on, was, now = pair
    assert m.checks(was, now, p) == dict.fromkeys(m.CHECKS, True)
    assert m.moved(was, now)["retailer", W, 2023]                                       # and 2023 did move
    i = next(n for n, r in enumerate(now["retailer"]) if r[2].year == 2025 and r[7])
    r = now["retailer"][i]
    broken = {**now, "retailer": [*now["retailer"][:i], (*r[:7], r[7] + 12), *now["retailer"][i + 1:]]}
    assert m.checks(was, broken, p) == {**dict.fromkeys(m.CHECKS, True), m.PLACED: False}


def test_2023_that_moves_for_another_reason_fails(pair):
    """A week of 2023's own sales; the year's total not held; raw's 2023 standing still while the plan's moves; the plan's standing still while raw's moves."""
    p, off, on, was, now = pair
    found, size = m.moved(was, now), next(s for s in on.units if on.units[s] != off.units[s])
    assert m.by_january(was, now, p, found)

    def but(week, n):
        return {**now, m.SALES: replace(on, units={**on.units, size: {**on.units[size], week: on.units[size][week] + n}})}
    assert not m.by_january(was, but(next(w for w in on.units[size] if w.year == 2023), 500), p, found)
    assert not m.by_january(was, but(next(w for w in on.units[size] if w.year == 2024), 500), p, found)
    assert not m.by_january(was, now, p, {}) and not m.by_january(was, was, p, found)


def test_2023_that_moves_by_the_plan_itself_and_not_by_the_weeks_put_back_fails(pair, monkeypatch):
    p, _off, on, was, now = pair
    plan = m.plan_2023
    monkeypatch.setattr(m, "plan_2023", lambda sales, price: plan(sales, price)[::-1] if sales is not was[m.SALES] else plan(sales, price))
    assert not m.by_january(was, now, p, m.moved(was, now))


def test_what_is_put_back_comes_off_the_surges_week_and_stops_where_it_cannot():
    from seed_orders import Sales
    last23, jan, may, aug = date(2023, 12, 30), date(2024, 1, 6), date(2024, 5, 4), date(2024, 8, 10)
    def pair_of(a, b):  # noqa: E306
        return (Sales(W, {"A": dict(zip((last23, jan, may, aug), x))}, {}) for x in (a, b))
    off, on = pair_of((50, 100, 100, 100), (50, 90, 95, 115))
    back = m.put_back(off, on, date(2024, 1, 3))
    assert back.units["A"] == {last23: 50, jan: 100, may: 95, aug: 105} and sum(back.units["A"].values()) == sum(on.units["A"].values())
    assert m.put_back(off, on, date(2024, 8, 5)) is None                                                  # a 2023 PO covers the surge itself
    assert m.put_back(*pair_of((50, 100, 100, 1), (50, 40, 159, 2)), date(2024, 1, 3)).units["A"][may] == 99
    assert m.put_back(*pair_of((50, 100, 5, 5), (50, 40, 35, 35)), date(2024, 1, 3)) is None              # the week cannot take it
    assert m.put_back(*pair_of((50, 100, 100, 100), (50, 90, 95, 116)), date(2024, 1, 3)) is None         # the year does not hold
    assert m.put_back(*pair_of((50, 100, 100, 100), (49, 100, 100, 101)), date(2024, 1, 3)) is None       # 2023's own sales differ


# ---------------------------------------------------------------- the job
@pytest.mark.parametrize("now, code", [(NOW, 0), (_world(**{**AS_READ, "D2": (U, A24, {"A": 11})}), 1)])
def test_the_job_builds_this_commit_off_then_on(monkeypatch, capsys, tmp_path, now, code):
    built = []

    def world(commit, vals, reads, on=""):
        built.append((commit, reads, on))
        return now if on else WAS
    monkeypatch.setattr(m, "planned_at", lambda: price)
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(ci_seeds, "_built_at", world)
    monkeypatch.setattr(ci_seeds, "_truth_read", lambda seed: [(SimpleNamespace(name="g", pooled=False), [0.987654321])])
    monkeypatch.setattr("seed_runs._git", lambda *a, **k: "c" * 40)
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    switch = "seed_case_pack.CASE_PACK_ON"
    assert ci_seeds.main(["costing", "--switch", switch]) == code
    assert built == [("c" * 40, m, ""), ("c" * 40, m, switch)]
    assert f"VERDICT: {'FAIL' if code else 'PASS'}" in capsys.readouterr().out
