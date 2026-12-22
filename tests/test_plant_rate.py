"""tests/plant_rate.py: the solver finds a planted rate and no other, on this module's own numbers and the calendar's own
rule, and what it prints is what may be registered."""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import ci_seeds
import plant_rate as pr
import plant_terms
import realism_bundle
import seed_plant_stockouts as ps
import seed_runs

FILL = [96.0, 95.0, 94.0]           # made up
WHY = "stock left at its end"
WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(156)]


def planted(cost: list[float], floor: float = 0.0, carry: float = 0.0, seeds: int = 30):
    """Made-up worlds whose fill falls `cost` points a point of rate, `carry` of it from the year before."""
    def read(rates):
        out = []
        for s in range(seeds):
            noise = [random.Random(f"{s}:{y}").gauss(0, 0.1) for y in range(3)]
            noise = [n - sum(random.Random(f"{k}:{y}").gauss(0, 0.1) for k in range(seeds)) / seeds for y, n in enumerate(noise)]
            miss = [floor + c * r + (carry * rates[y - 1] if y else 0) + noise[y] for y, (c, r) in enumerate(zip(cost, rates))]
            out.append({"miss": miss, "out": [0.9 * r for r in rates], "drawn": list(rates), "refused": {WHY: [1.0, 2.0, 3.0]}})
        return out
    return read


@pytest.mark.parametrize("cost", ([1.0, 1.0, 1.0], [0.92, 0.9, 0.95], [1.3, 0.6, 1.1]))
def test_a_known_miss_a_point_gives_back_its_rate(cost):
    got = pr.solve(FILL, planted(cost))
    assert got["rate"] == pytest.approx([(100 - f) / c for f, c in zip(FILL, cost)], abs=0.02)
    assert got["fill"] == pytest.approx(FILL, abs=pr.REACHED) and got["fill_per_point"] == pytest.approx([-c for c in cost])
    assert all(0 < s < 0.05 for s in got["se"]) and got["worlds"] == 30 and got["refused_a_world"] == {WHY: [1, 2, 3]}
    assert got["size_weeks_out"] == pytest.approx([0.9 * r for r in got["rate"]])


def test_a_year_that_moves_the_next_is_solved_with_it():
    got = pr.solve(FILL, planted([0.9] * 3, carry=0.1))["rate"]
    assert got[1] == pytest.approx((5.0 - 0.1 * got[0]) / 0.9, abs=0.02) and got[2] == pytest.approx((6.0 - 0.1 * got[1]) / 0.9, abs=0.02)


@pytest.mark.parametrize("target,read,why", [
    (FILL, planted([3.0] * 3), "left 0 to|no answer"),                 # overshoots further each time
    (FILL, planted([0.0] * 3, floor=1.0), "left 0 to|no answer"),      # the rate moves nothing
    (FILL, planted([0.9] * 3, floor=9.0), "left 0 to"),                # the fill is under the target at no stockouts
    ([96.0, 95.0], planted([1.0] * 3), "no fill by year"),
    ([0.96, 0.95, 0.94], planted([1.0] * 3), "no fill by year"),       # shares, not points
])
def test_a_solve_with_no_answer_stops(target, read, why):
    with pytest.raises(pr.CalibrationError, match=why):
        pr.solve(target, read)


def test_the_same_run_gives_the_same_answer():
    assert pr.solve(FILL, planted([0.9] * 3)) == pr.solve(FILL, planted([0.9] * 3))


# ---------------------------------------------------------------- the calendar's own rule
def _design(online: int = 0) -> dict:
    """Six made-up sizes, each one wholesale PO a week of 3,000 units, over A5.29's minimum. A drawn week can empty but the
    window's first ones and one straight after another: with every line shorted nothing sells, so the restock stays."""
    sizes = [f"MADE-{i}" for i in range(6)]
    days = [w - timedelta(days=3) for w in WEEKS]
    sales = [[str(d), True, 3000] for d in days] + ([[str(d), False, online] for d in days] if online else [])
    return {"weeks": [str(w) for w in WEEKS], "slug": [],
            "sizes": {s: {"line": "Artisan Sauces", "least": 2000, "sales": sales} for s in sizes},
            "units": [[s, str(w), d.year - 2023, 3000] for s in sizes for w, d in zip(WEEKS, days)]}


def test_the_real_rule_gives_back_a_rate_whose_cost_is_known():
    """Every size ships the same each week, so a point of weeks kept is a point of fill: what is drawn less what is refused."""
    worlds = [pr.World(_design()) for _ in range(4)]
    got = pr.solve(FILL, lambda rates: [pr.world_mean(w, rates, 900 + i, 25) for i, w in enumerate(worlds)])
    assert got["fill"] == pytest.approx(FILL, abs=pr.REACHED)
    made = [6 * sum(w.year == y for w in WEEKS) for y in (2023, 2024, 2025)]
    refused = [100 * sum(v[y] for v in got["refused_a_world"].values()) / made[y] for y in range(3)]
    miss = [100 - f for f in got["fill"]]
    assert [d - r for d, r in zip(got["size_weeks_drawn"], refused)] == pytest.approx(miss, abs=0.005)
    assert all(0 < r < 1 for r in refused) and got["rate"] == pytest.approx(got["size_weeks_drawn"], abs=0.6)


def test_a_refused_week_costs_no_fill_and_is_counted():
    """A size too slow to empty its shelf again a week later: the second week is refused, and nothing makes up for it."""
    d = _design()
    d["sizes"] = {"MADE-0": {"line": "Artisan Sauces", "least": 2000, "sales": [[str(w), True, 100] for w in WEEKS]}}
    d["units"] = [["MADE-0", str(w), w.year - 2023, 100] for w in WEEKS]
    asked = {WEEKS[60], WEEKS[62]}
    got = pr.World(d).reading([50.0] * 3, lambda _s, w: 0.0 if w in asked else 0.99)
    n = sum(w.year == 2024 for w in WEEKS)
    assert got["drawn"][1] == pytest.approx(200 / n) and got["miss"][1] < got["drawn"][1]
    assert sum(sum(v) for v in got["refused"].values()) == round((got["drawn"][1] - got["miss"][1]) * n / 100)


def test_what_is_remembered_between_trials_changes_no_answer():
    world = pr.World(_design(online=5))
    first = pr.world_mean(world, [4.0, 5.0, 6.0], 1, 5)
    pr.world_mean(world, [9.0, 9.0, 9.0], 1, 5)
    again = pr.World(_design(online=5), dict(world.known))
    assert pr.world_mean(again, [4.0, 5.0, 6.0], 1, 5) == first == pr.world_mean(pr.World(_design(online=5)), [4.0, 5.0, 6.0], 1, 5)


def test_a_higher_rate_draws_every_week_a_lower_one_does():
    u = pr.uniform(3000, 0)
    low, high = ({w for w in WEEKS if 100 * u("A", w) < r} for r in (5, 9))
    assert low < high and pr.uniform(3000, 1)("A", WEEKS[0]) != u("A", WEEKS[0])


def test_the_fill_is_read_on_the_lines_the_gate_reads():
    assert f"requested_ship_date <= '{pr.LAST_DAY}'" in plant_terms.SQL_FILL


# ---------------------------------------------------------------- seeds, bundle, registration
def test_the_calibration_and_the_close_run_share_no_seed():
    assert not set(pr.CALIBRATION_SEEDS) & set(range(max(seed_runs.TIERS.values())))
    assert (pr.CALIBRATION_SEEDS[0], pr.CALIBRATION_SEEDS[-1], len(pr.CALIBRATION_SEEDS)) == (3000, 3029, 30)


@pytest.mark.parametrize("seed", (0, 29, 2999, 3030))
@pytest.mark.parametrize("rates", (None, "4,5,6"))
def test_any_other_seed_is_refused_before_anything_is_built(seed, rates, monkeypatch, tmp_path):
    monkeypatch.setattr(ci_seeds, "_build_scan_world", lambda *a, **k: pytest.fail("a world was built"))
    with pytest.raises(pr.CalibrationError, match="no calibration seed"):
        ci_seeds._plant_child(seed, tmp_path / "o.json", rates)


def test_a_stale_bundle_or_a_second_solve_is_refused(monkeypatch, capsys):
    monkeypatch.setattr(ps, "STOCKOUT_RATE", None)            # as before the calibration was registered
    monkeypatch.setattr(ci_seeds, "_each_world", lambda *a: pytest.fail("a world was built"))
    here = pr.bundle_id()["spec_commit"]
    assert pr.refuse_start(here)["spec_commit"] == here
    for asked in ("", "0" * 40, here[:7]):
        assert ci_seeds.main(["plant", "--spec-commit", asked]) == 1
    monkeypatch.setattr(ps, "STOCKOUT_RATE", (0.04, 0.05, 0.06))
    assert ci_seeds.main(["plant", "--spec-commit", here]) == 1
    said = capsys.readouterr().out
    assert said.count("stale bundle") == 3 and "solved once" in said


def _registered(target):
    solved = pr.solve(target, planted([0.92] * 3))
    source = pr.registration(solved, {"spec_commit": "s", "bundle": "b"}, "c")
    return tuple(round(r / 100, 6) for r in source["rate"]), source


def test_the_registered_rates_are_the_calibrations_or_none_is_registered():
    close = range(seed_runs.TIERS["close"])
    source = json.loads(pr.REGISTERED.read_text(encoding="utf-8")) if pr.REGISTERED.exists() else None
    assert pr.registration_problems(ps.STOCKOUT_RATE, source, pr.target_fill(), close) == []


def test_a_registration_that_is_not_one_calibrations_own_fails():
    target, close = pr.target_fill(), range(30)
    rate, source = _registered(target)
    ok = lambda r=rate, s=source, t=target: pr.registration_problems(r, s, t, close)  # noqa: E731
    assert ok() == []
    assert ok(s=None) and ok(r=None)
    assert ok(r=(rate[0] + 0.0001, *rate[1:])) == ["the rates are not the calibration's"]
    assert ok(s={**source, "rate": [r + 0.01 for r in source["rate"]]})[0].startswith("the calibration was edited")
    assert ok(t=[target[0], target[1], target[2] + 0.08]) == ["A5.11's fill has moved since the calibration"]

    def redone(**more):
        s = {**source, **more}
        return {**s, "digest": pr.digest(s)}
    assert ok(s=redone(seeds=[0, 29])) == ["the calibration's seeds are not the ones named for it"]
    assert ok(s=redone(worlds=29)) == ["the calibration left out a world"]
    wrong = _registered([f - 0.5 for f in target])         # solved against another fill
    assert ok(*wrong) == ["A5.11's fill has moved since the calibration"]


def test_the_plant_draws_at_the_registered_rate_and_at_a521s_until_there_is_one(monkeypatch):
    monkeypatch.setattr(ps, "_SHARE", None)
    monkeypatch.setattr(ps, "STOCKOUT_RATE", None)
    assert [ps.share(date(y, 6, 1)) for y in (2023, 2024, 2025)] == list(realism_bundle.load().constant("group10_floors", "STOCKOUT"))
    monkeypatch.setattr(ps, "_SHARE", None)
    monkeypatch.setattr(ps, "STOCKOUT_RATE", (0.01, 0.02, 0.03))
    assert [ps.share(date(y, 6, 1)) for y in (2023, 2024, 2025, 2026)] == [0.01, 0.02, 0.03, 0.03]


def test_the_whole_tier_prints_what_may_be_registered(monkeypatch, capsys):
    monkeypatch.setattr(ps, "STOCKOUT_RATE", None)            # as before the calibration was registered
    read = planted([0.92] * 3)
    asked = []

    def worlds(seeds, child, say=""):
        asked.append(list(seeds))
        cmd = child(0)
        return dict(zip(seeds, read([float(r) for r in cmd[cmd.index("--rates") + 1].split(",")]) if "--rates" in cmd else [{}] * 30))
    monkeypatch.setattr(ci_seeds, "_each_world", worlds)
    assert ci_seeds.main(["plant", "--spec-commit", pr.bundle_id()["spec_commit"]]) == 0
    assert all(a == list(pr.CALIBRATION_SEEDS) for a in asked)
    names: dict = {}
    exec("\n".join(x for x in capsys.readouterr().out.splitlines() if x.startswith("STOCKOUT_RATE")), names)
    assert pr.registration_problems(names["STOCKOUT_RATE"], names["STOCKOUT_RATE_FROM"], pr.target_fill(), range(30)) == []


def test_the_calibration_reads_the_world_as_the_role_that_cannot_read_truth():
    import inspect
    body = inspect.getsource(ci_seeds._plant_child)
    assert "_reader_conn()" in body and "_harness_conn" not in body and "truth." not in inspect.getsource(pr)


def test_the_workflows_plant_job_runs_alone():
    flow = yaml.safe_load((Path(ci_seeds.ROOT) / ".github" / "workflows" / "seed-runs.yml").read_text(encoding="utf-8"))
    runs = {t: [j for j, x in flow["jobs"].items() if "if" in x and f"'{t}'" in x["if"] and "==" in x["if"]]
            for t in ("mid", "close", "bias", "plant")}
    assert runs == {"mid": ["plan"], "close": ["plan"], "bias": ["bias"], "plant": ["plant"]}
