"""tests/probes/case_pack_moves.py: ruling 20261225-1230's rules, and 1300's, on two small worlds made here, each on a planted break, and on seed_orders' own planner.
No database, no build."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal as D

import pytest

import ci_seeds
from probes import case_pack_moves as m

W, K, U = "RET-WALMART", "RET-KROGER", "DIST-UNFI"
A23, B23, A24, B24, A25 = date(2023, 3, 6), date(2023, 6, 5), date(2024, 3, 4), date(2024, 8, 7), date(2025, 2, 3)
PRICES = {"A": 300, "B": 200, "C": 100}


def price(_channel, _account, sku, _day):
    return PRICES[sku]


def _po(i, account, day, units, shipped=None):
    return [(i, account, day, sku, n, D(PRICES[sku]) / 100, n if shipped is None else shipped) for sku, n in units.items()]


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


def _failed(now, was=WAS) -> set[str]:
    return {name for name, ok in m.checks(was, now, price).items() if not ok}


def test_what_the_ruling_reads_passes_and_is_counted():
    assert _failed(NOW) == set()
    found = m.figures(WAS, NOW, price)
    assert [found[c] for c in m.CHECKS] == [1, 1, 1] and found["other accounts judged"] == 2
    assert found["POs of 2023 that take another size"] == 1 and found["POs of 2025 with the same sizes and other units"] == 1
    assert found["accounts whose 2025 POs moved"] == 1
    assert not any("2024" in what for what in found if what not in m.CHECKS)              # the disaster's own year is not counted


def test_the_three_accounts_may_place_other_dollars_in_2024_and_no_other_year():
    assert _failed(_world(**{**AS_READ, "R6": (K, B24, {"A": 99})})) == set()
    assert _failed(_world(**{**AS_READ, "R4": (W, A25, {"A": 13, "B": 27})})) == {m.PLACED}
    assert _failed(_world(**{**AS_READ, "R1": (W, A23, {"A": 10, "C": 61})})) == {m.PLACED}


@pytest.mark.parametrize("now", [{"D2": (U, A24, {"A": 11})}, {"S1": ("SA-1", A24, {"C": 24})}], ids=["a distributor's 2024", "the small accounts' 2024"])
def test_another_account_that_places_other_dollars_fails(now):
    assert _failed(_world(**{**AS_READ, **now})) == {m.PLACED, m.ALONE}


@pytest.mark.parametrize("at", [("D1", A23), ("D2", A24), ("D3", A25)], ids=["2023", "2024", "2025"])
def test_another_account_that_takes_another_size_at_the_same_dollars_fails(at):
    """What the two rules before it let by: the same dollars, and a PO that takes another size."""
    i, day = at
    assert _failed(_world(**{**AS_READ, i: (U, day, {"B": 15})})) == {m.ALONE}


def test_a_difference_with_no_cause_fails_though_the_dollars_agree():
    """Units moved between the sizes of an account's PO, no PO of its year taking another size and nothing moved before it."""
    was = _world(R5=(K, A23, {"A": 10, "B": 30}))
    assert _failed(_world(**{**AS_READ, "R5": (K, A23, {"A": 12, "B": 27})}), was) == {m.SIZES}
    was = _world(D3=(U, A25, {"A": 10, "B": 30}))
    assert _failed(_world(**{**AS_READ, "D3": (U, A25, {"A": 12, "B": 27})}), was) == {m.SIZES, m.ALONE}


@pytest.mark.parametrize("now", [{"R5": None}, {"R5": (K, A23 + timedelta(1), {"A": 10})}, {"R8": (K, B23, {"A": 10})}], ids=["gone", "on another day", "added"])
def test_a_po_in_one_world_only_fails(now):
    assert m.SIZES in _failed(_world(**{**AS_READ, **now}))


def test_a_po_placed_the_same_and_invoiced_otherwise_is_counted_not_judged():
    now = {**NOW, "retailer": [(*r[:6], r[6] - 1) if r[0] == "R5" else r for r in NOW["retailer"]]}
    assert _failed(now) == set() and m.figures(WAS, now, price)["POs of 2023 placed the same and invoiced otherwise"] == 1


@pytest.mark.parametrize("now, said", [({**NOW, "distributor": []}, "empty"), (WAS, "not the two worlds")])
def test_worlds_that_cannot_be_judged_stop_it(now, said):
    with pytest.raises(ValueError, match=said):
        m.checks(WAS, now, price)


def test_it_reads_no_truth_and_no_ledger():
    assert "truth" not in "".join(m.READS.values()) and set(m.READS) == {"retailer", "distributor", "small_account"}


# ---------------------------------------------------------------- the planner the rules were read off
def test_the_planner_with_a_surge_keeps_the_rules():
    """seed_orders.plan_account on made-up sales, with and without one week's surge and the order that follows it."""
    import seed_config as c
    import seed_orders
    from seed_retailer import invoiced_price, stale_cells
    drift = stale_cells()
    skus = [p["sku"] for p in c.ALL_SKUS if p["available_from"] < date(2023, 6, 1)][:12]
    first = {p["sku"]: p["available_from"] for p in c.ALL_SKUS if p["sku"] in skus}
    week = next(w for w in seed_orders.week_ends() if w > date(2024, 8, 5))

    def world(times, at=None):
        units = {s: {w: (900 - 20 * j) * (times if (j, w) == (0, week) else 1) for w in seed_orders.week_ends() if first[s] < w} for j, s in enumerate(skus)}
        plan = seed_orders.plan_account(c.init_rng(3), W, seed_orders.Sales(W, units, first, {}), lambda s, d: invoiced_price(W, s, d, drift), surge=at and (at, skus[0]))
        rows = [(f"RO-{n}", W, po.day, s, u, D("1"), u) for n, po in enumerate(plan) if po.day.year < 2026 for s, u in po.lines]
        return plan, {"retailer": rows, "distributor": WAS["distributor"], "small_account": WAS["small_account"]}
    plan, was = world(1)
    at = next((p.day, p.ship_to) for p in plan if p.day >= date(2024, 8, 6))
    now = world(10, at)[1]
    real = m.planned_at()
    p = lambda channel, account, sku, day: 100 if sku in PRICES else real(channel, account, sku, day)  # noqa: E731
    assert m.checks(was, now, p) == {m.PLACED: True, m.SIZES: True, m.ALONE: True}
    i = next(n for n, r in enumerate(now["retailer"]) if r[2].year == 2025)
    r = now["retailer"][i]
    now["retailer"][i] = (*r[:4], r[4] + 12, *r[5:])
    assert m.checks(was, now, p) == {m.PLACED: False, m.SIZES: True, m.ALONE: True}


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
    monkeypatch.setattr(ci_seeds, "_truth_values", lambda seed: [0.987654321])
    monkeypatch.setattr("seed_runs._git", lambda *a, **k: "c" * 40)
    monkeypatch.setattr("harness.harness_values", lambda: {})
    monkeypatch.setattr("harness.dsn", lambda vals: "")
    monkeypatch.setenv("DATABASE_URL", "")
    switch = "seed_case_pack.CASE_PACK_ON"
    assert ci_seeds.main(["costing", "--switch", switch]) == code
    assert built == [("c" * 40, m, ""), ("c" * 40, m, switch)]
    assert f"VERDICT: {'FAIL' if code else 'PASS'}" in capsys.readouterr().out
