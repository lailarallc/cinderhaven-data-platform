"""A7.32 and A1.04 judged on the shelves this catalogue has (tests/shelf_expectation.py; ruling 20261220-2200, for owner review).
The expected figures are committed before any run is judged on them, and each planted failure must fail a gate."""
from __future__ import annotations

import json
import math

import pytest

import door_math
import seed_runs
import shelf_expectation as se

CLOSE_RUN = 30  # contract: not a registry value -- seeds in a close run


@pytest.fixture(scope="module")
def found():
    return se.load()


@pytest.fixture(scope="module")
def gates():
    every = seed_runs._platform_gates()
    return every, {g.name: g for g in every}


def _verdicts(gates, worlds: list[dict]) -> dict[str, bool]:
    every, named = gates
    return {k: seed_runs.judge(named[k], [{"seed": i, "passed": True, "statistic": w[k]} for i, w in enumerate(worlds)],
                               k=seed_runs.family_size(every, named[k]))["passed"] for k in se.KEYS}


def test_the_figures_come_from_enough_worlds_none_of_them_a_close_runs(found):
    seeds = [int(s) for s in found["worlds"]]
    assert len(seeds) >= 200 and min(seeds) >= CLOSE_RUN
    assert set(found["plants"]) == set(se.PLANTS) and all(len(v) >= CLOSE_RUN for v in found["plants"].values())


def test_the_gates_replace_the_signed_rows_and_keep_the_family(gates):
    every, named = gates
    assert set(se.KEYS) <= set(named)
    assert not [n for n in named if n.startswith(("a732_no_sales_quarter_share", "a104_scan_revenue"))]
    assert {n for n in se.KEYS if named[n].apart} == {k for k in se.KEYS if k.startswith(se.REVENUE)}
    assert all(0 < named[k].centre_se < named[k].centre / 100 for k in se.KEYS)


def test_an_honest_close_run_passes(found, gates):
    worlds = list(found["worlds"].values())
    assert all(_verdicts(gates, worlds[i:i + CLOSE_RUN]).values() for i in range(0, len(worlds) - CLOSE_RUN + 1, CLOSE_RUN))


@pytest.mark.parametrize("fault", se.PLANTS)
def test_each_planted_failure_fails_a_gate(found, gates, fault):
    worlds = list(found["plants"][fault].values())
    for i in range(0, len(worlds) - CLOSE_RUN + 1, CLOSE_RUN):
        assert not all(_verdicts(gates, worlds[i:i + CLOSE_RUN]).values()), f"{fault}, worlds {i} on"


@pytest.mark.parametrize("year", (1, 2, 3))
@pytest.mark.parametrize("off", (0.997, 1.003))
def test_dollars_three_tenths_of_a_percent_off_in_one_year_fail(found, gates, year, off):
    key = f"{se.REVENUE}[y{year}]"
    worlds = [w | {key: w[key] * off} for w in list(found["worlds"].values())[:CLOSE_RUN]]
    assert not _verdicts(gates, worlds)[key]


def test_a_shelfs_dark_days_count_from_its_own_first_day():
    quarters, _ = door_math._a732_quarters()
    full = lambda first: {(t, w): d[-1] for t, w, d in door_math._a732_dark_days(first)}  # noqa: E731
    from_start, opened = door_math._a732_dark_days(0), door_math._a732_dark_days(quarters[4][1])
    assert len(opened) == len(quarters) - 4 and opened[0][2][-1] < from_start[4][2][-1] / 10
    assert opened[-1][2][-1] < from_start[-1][2][-1]


def test_a_shelf_stocked_before_the_window_opens_dark_at_y1s_steady_share():
    """1 - exp(-rate a day x mean days), the same on the window's first day as on its hundredth: a steady state."""
    import realism_bundle
    F = lambda n: realism_bundle.load().constant("group10_floors", n)  # noqa: E731
    y1, warm = F("void_episodes")()[0], se.darkness()[-1]
    steady = 1 - math.exp(-y1["per_door_sku"] / 364 * F("A714_EPISODE_DAYS")[0] * math.exp(y1["sigma"] ** 2 / 2))
    y1_weeks = [1 - x for x in warm[1][:52]]
    assert max(y1_weeks) - min(y1_weeks) < 1e-4 and y1_weeks[0] == pytest.approx(steady, rel=0.02)   # whole days, not hours
    assert all(sum(d) == pytest.approx(1) for d in warm[0])
    cold = door_math._a732_dark_days(0)
    assert [w[-1] > d[-1] for w, (_t, _n, d) in zip(warm[0], cold)] == [True] * len(cold)


def test_the_rows_carry_these_worlds_means_and_a_row_off_them_is_owed(monkeypatch):
    assert se.OWED == ()
    rows = se.signed()
    monkeypatch.setattr(se, "signed", lambda: {k: v * 1.001 for k, v in rows.items()})
    owed = se.owed()
    assert len(owed) == 6 and all(line.startswith("U10: A") and "gap" in line for line in owed)
    assert {line.split(",")[0] for line in owed} == {"U10: A7.32", "U10: A1.04"}


# ---------------------------------------------------------------- A11.21's spread at the account (owner, 2026-12-23)
def test_the_spread_is_read_on_the_same_worlds_as_the_two_rows(found):
    assert list(found["spread"]) == list(found["worlds"])


def test_a_committed_world_works_out_again(found):
    seed = se.FIRST_SEED
    assert se.spread_readings([seed])[str(seed)] == [pytest.approx(y, rel=1e-6) for y in found["spread"][str(seed)]]


def test_the_spread_pools_worlds_by_door_weight_and_ignores_the_level():
    """Two sizes a factor e apart either side of their mean read 1, whatever the weights, and a world twice as heavy counts twice."""
    even = [[2.0, 0.0, 2.0]] * 3
    assert se.account_spread({"0": even}) == [1.0] * 3
    flat = [[4.0, 0.0, 0.0]] * 3
    assert se.account_spread({"0": even, "1": flat}) == [pytest.approx(math.sqrt(1 / 3))] * 3
    shifted = [[2.0, 6.0, 2.0 + 2 * 9.0]] * 3
    assert se.account_spread({"0": shifted}) == [pytest.approx(1.0)] * 3


def test_the_spec_prints_the_spread_these_worlds_have(found):
    """A11.21's 0.80 / 0.75 / 0.82 are a copy of this file's measurement; a world that moves it makes the signed row owed."""
    printed = json.loads((se.ROOT / "vendor/realism/fixtures/built_shelves.json").read_text(encoding="utf-8"))["account_spread"]
    assert printed == [pytest.approx(s, abs=1e-6) for s in se.account_spread(found["spread"])]
