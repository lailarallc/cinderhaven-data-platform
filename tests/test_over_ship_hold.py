"""docs/sizing/over_ship_hold.py and over_ship_return.py: where the sizing's world comes from, whose stock it reads, and the order the hold adds costs in.
The ledger and the sizing themselves run on a runner. No database, and no drawn figure."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "generation"), str(ROOT / "vendor" / "realism")]
import answer_key  # noqa: E402
import over_ship_hold as h  # noqa: E402
import over_ship_return as sizing  # noqa: E402
import seed_config  # noqa: E402
import seed_costing  # noqa: E402

COSTS = {name: [i, i + 1, i + 2] for i, name in zip((10, 20, 30), h.OURS)} | {"never sent": 0.0}      # made up
ONE, TWO = {date(2024, 8, 12): 5.0, date(2025, 3, 1): 1.0}, {date(2025, 3, 1): 7.0}
TABLE = ["order changes on data errors, a ceiling", "return freight", "cases partners keep, at cost", "sales lost on short orders, a ceiling",
         "wrong tier billed too low", "short-dated over the pool's share, 30-world average"]


# ---------------------------------------------------------------- the hold

def order_problems(rows) -> list[str]:
    """What keeps `rows`, jobs()'s, from section 1a's order, each cost on the ones before it."""
    added = [r for r in rows if r[0].startswith("+ ")]
    out = [] if [r[0] for r in added] == [f"+ {n}" for n in (*TABLE, h.keystroke_hold.NAME, h.price_inversion_hold.NAME)] else ["the order"]
    return out + [r[0] for i, r in enumerate(added, 1) if len(r[1]) != min(i, len(TABLE)) or i > 1 and r[1][:len(added[i - 2][1])] != added[i - 2][1]]


def test_each_of_the_three_costs_is_alone_and_then_every_cost_is_on_the_ones_before_it():
    rows = h.jobs(COSTS, ONE, TWO)
    assert [r[:2] for r in rows[:3]] == [(f"{name}, alone", (tuple(COSTS[name]),)) for name in h.OURS]
    assert order_problems(rows) == []
    assert [r[2] for r in rows[-2:]] == [ONE, {date(2024, 8, 12): 5.0, date(2025, 3, 1): 8.0}] and not any(r[2] for r in rows[:-2])


def test_two_costs_the_other_way_round_are_found():
    rows = h.jobs(COSTS, ONE, TWO)
    rows[4], rows[5] = rows[5], rows[4]
    assert "the order" in order_problems(rows) and len(order_problems(rows)) > 1


def test_the_three_costs_are_this_runs_and_the_others_the_tables():
    now, was = dict(h.in_order(COSTS)), dict(h.price_inversion_hold.EARLIER)
    assert list(now) == TABLE
    assert {n for n in now if now[n] == was[n]} == set(TABLE) - set(h.OURS)
    assert all(now[n] == tuple(COSTS[n]) for n in h.OURS)


def test_a_line_section_1a_no_longer_names_stops_the_run(monkeypatch):
    monkeypatch.setattr(h.price_inversion_hold, "EARLIER", h.price_inversion_hold.EARLIER[:2])
    with pytest.raises(SystemExit, match="no longer has"):
        h.in_order(COSTS)


@pytest.fixture
def run(monkeypatch):
    """main() with the ledger, the sizing and the disasters' costs made up: run(signed row, costs) gives the names of the rows it asked for."""
    class Here:
        def __init__(self, *_a, **_k): pass
        def __enter__(self): return self
        def __exit__(self, *_a): return False
        def submit(self, fn, job): return type("Done", (), {"result": lambda _self: fn(job)})()
        map = staticmethod(map)

    def start(signed, costs=COSTS):
        asked = []
        monkeypatch.setattr(h, "ProcessPoolExecutor", Here)
        monkeypatch.setattr(h, "sized", lambda: ("the table", costs))
        monkeypatch.setattr(h.promo_cash, "setup", lambda: (None, None))
        monkeypatch.setattr(h.promo_cash, "SPEC", str(ROOT / "vendor" / "realism"))
        monkeypatch.setattr(h.keystroke_hold, "basis", lambda _folder: None)         # test_keystroke_hold.py's: it refuses the ledger signed since
        monkeypatch.setattr(h.keystroke_hold, "unsent", lambda _b: [])
        monkeypatch.setattr(h.keystroke_hold, "expected", lambda _b, _d: {"cost": ONE})
        monkeypatch.setattr(h.price_inversion_hold, "expected", lambda _b, _g: TWO)
        monkeypatch.setattr(h.price_inversion_hold, "case", lambda job: asked.append(job[0]) or signed)
        return asked
    return start


SIGNED = "signed rows", "2024-11-28", "5.995 on 2024-12-01", "-0.592 / -0.988 / -1.181"


def test_the_signed_line_comes_back_first_or_nothing_after_it_runs(run, capsys):
    asked = run(SIGNED)
    h.main()
    assert asked == ["signed rows", *(name for name, *_ in h.jobs(COSTS, ONE, TWO))] and "the table" in capsys.readouterr().out
    asked = run((SIGNED[0], "2024-11-15", *SIGNED[2:]))
    with pytest.raises(SystemExit, match="signed line does not come back"):
        h.main()
    assert asked == ["signed rows"]


def test_an_online_sale_never_sent_stops_the_run_after_its_rows_are_printed(run):
    asked = run(SIGNED, COSTS | {"never sent": 0.01})
    with pytest.raises(SystemExit, match="STOP"):
        h.main()
    assert len(asked) == 12


def test_the_hold_refuses_a_made_up_seed(monkeypatch):
    monkeypatch.setattr(seed_config, "RUN_SEED", h.SIZED_ON)
    with pytest.raises(SystemExit, match="run seed 0"):
        h.main()


# ---------------------------------------------------------------- the sizing's world

def test_the_sizing_is_started_on_a_seed_the_table_gives_to_sizings_and_no_world_is_built_on(monkeypatch):
    said = []

    def started(args, **how):
        said.append((args, how["env"]["CINDERHAVEN_RUN_SEED"]))
        return subprocess.CompletedProcess(args, 0, "a table\nof two lines\n" + json.dumps(COSTS) + "\n")
    monkeypatch.setattr(h.subprocess, "run", started)
    assert h.sized() == ("a table\nof two lines", COSTS)
    [(args, seed)] = said
    assert args[1].endswith("over_ship_return.py") and args[2:] == ["--walk"] and seed == str(h.SIZED_ON)
    assert h.SIZED_ON not in answer_key.BUILT
    rows = re.findall(r"^\| \**(\d+) to (\d+)\**[^|]*\| ([^|]*)\|", (ROOT / "docs" / "sizing" / "promo_slice9_plan.md").read_text(encoding="utf-8"), re.M)
    [what] = [what for first, last, what in rows if int(first) <= h.SIZED_ON <= int(last)]
    assert "sizings that draw errors" in what


def test_a_sizing_that_failed_gives_no_hold(monkeypatch):
    monkeypatch.setattr(h.subprocess, "run", lambda args, **_k: subprocess.CompletedProcess(args, 1, "{}"))
    with pytest.raises(SystemExit, match="did not finish"):
        h.sized()


@pytest.mark.parametrize("argv", [["x"], ["x", "--walk"]])
def test_the_sizing_refuses_a_built_worlds_seed_before_it_draws(monkeypatch, argv):
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(sizing.be, "orders", lambda: pytest.fail("it drew the orders"))
    with pytest.raises(SystemExit, match="seed=5000"):
        sizing.main()


def test_the_figures_handed_on_are_the_tables_own_lines():
    got = Counter({("cwt", 0): 2.0, ("cwt", 2): 1.0, ("kept, $ at cost", 1): 3.0, ("short, $", 2): 4.0, ("never sent", 1): 0.5})
    assert sizing.costs(got) == {h.OURS[0]: [2 * sizing.RETURN_CWT[0], 0.0, sizing.RETURN_CWT[2]], h.OURS[1]: [0.0, 3.0, 0.0],
                                 h.OURS[2]: [0.0, 0.0, 4.0], "never sent": 0.5}


# ---------------------------------------------------------------- the stock it reads

SKU = next(p["sku"] for p in seed_config.ALL_PRODUCTS if p["mode"] == "in")
WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(60)]
SALES = [{"sold_on": w, "order_id": f"RO-{i:06d}", "channel": "retailer", "units": 600, "price": 500} for i, w in enumerate(WEEKS)]


def _held() -> tuple[float, float]:
    """Units on hand over the walk, as each half of the script reads them: --walk's own shelf, and the plain table's."""
    p = sizing.PRODUCT[SKU]
    walk = sizing._one_size((SKU, SALES, set(), WEEKS, [], (1.0, 1.0, 1.0)))["held"]
    plain = sizing.calendar.shelf(SKU, p["product_line"], sizing.calendar.weekly(SALES), set(), WEEKS, [], sizing.A529_MIN_RUN_UNITS[p["mode"]])[1]
    return sum(walk.values()), sum(plain.values())


def reads_the_present_stock(held, monkeypatch) -> bool:
    """Does `held` move when A9.12's policy does?"""
    before, now = held(), seed_costing.stock_policy()

    class Twice:
        safety, run_cover = staticmethod(lambda day: 2 * now.safety(day)), staticmethod(lambda day: 2 * now.run_cover(day))
    monkeypatch.setattr(seed_costing, "stock_policy", lambda: Twice)
    return all(b > a for a, b in zip(before, held(), strict=True))


def test_both_halves_read_costings_present_stock_policy(monkeypatch):
    assert reads_the_present_stock(_held, monkeypatch)


def test_a_shelf_of_its_own_would_be_found(monkeypatch):
    frozen = _held()
    assert not reads_the_present_stock(lambda: frozen, monkeypatch)
