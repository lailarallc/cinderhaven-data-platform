"""A7.03's ruler and the grid it divides by (ruling 20261220-1900): the seeder's own door dates, offline, no database."""
from __future__ import annotations

import random
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import realism_bundle  # noqa: E402
import scan_draws as sd  # noqa: E402
import seed_config as c  # noqa: E402
import seed_shared  # noqa: E402
from seed_scan_data import get_week_endings  # noqa: E402

B = realism_bundle.load()
F = lambda n: B.constant("group10_floors", n)  # noqa: E731
ENDS = get_week_endings(c.WINDOW_START, c.WINDOW_END)
WEIGHTS = sd.chain_weights(B)
A703 = [x["upw"] for x in F("scan_identity")()]


def seeded_grid(seed: int, closing: bool = True) -> list[dict]:
    """The built grid by chain and year, from the real seed_stores and seed_distribution_log."""
    got = {}
    with pytest.MonkeyPatch.context() as m:
        m.setattr(seed_shared, "copy_rows", lambda cur, table, cols, rows: got.__setitem__(table, (cols, rows)))
        stores = seed_shared.seed_stores(None, random.Random(seed))
        seed_shared.seed_distribution_log(None, random.Random(seed), stores)
    chain = {s["store_id"]: s["banner"] for s in stores}
    cols, rows = got["raw.distribution_log"]
    at = [cols.index(x) for x in ("store_id", "authorized_date", "deauthorized_date")]
    day = lambda d: d and date.fromisoformat(str(d))  # noqa: E731
    n = Counter((chain[r[at[0]]], day(r[at[1]]), day(r[at[2]]) if closing else None) for r in rows)
    return sd.built_grid([(b, d, gone, k) for (b, d, gone), k in n.items() if b != "Costco"], ENDS)


@pytest.fixture(scope="module")
def grid():
    return seeded_grid(1)


def grid_problems(built) -> list[str]:
    """Each chain-year's built grid against the registered one: half a week for each new door-SKU, since a part week counts
    whole, and exact where no door opens on a ramp."""
    live, doors, carried, ramp = F("live_door_sku_weeks"), F("A704_DOORS"), F("AUTH_ALL"), F("A708_RAMP")
    bad = []
    for t in range(3):
        for b in WEIGHTS[t]:
            new = max(0, doors[b][t] - doors[b][t - 1]) if t and ramp.get(b, [1.0] * 3)[t] < 1 else 0
            room = 0.5 * new * carried[b][t] + 1e-6
            if abs(built[t].get(b, 0) - live(b, t)) > room:
                bad.append(f"{b} y{t + 1}")
    return bad


def test_the_built_grid_is_the_registered_one_to_half_a_week_a_new_door(grid):
    assert grid_problems(grid) == []
    assert seeded_grid(2) == grid, "the grid moved with the seed"


def test_a_shelf_counted_past_its_last_day_fails():
    """Sizes leave shelves from 2023, and the size that takes the slot is already counted."""
    assert {"Walmart y2", "Kroger y2", "WF y2", "Walmart y3", "Kroger y3", "WF y3"} <= set(grid_problems(seeded_grid(1, closing=False)))
    weeks = lambda gone: sd.built_grid([("Kroger", ENDS[0], gone, 1)], ENDS)  # noqa: E731
    assert (weeks(ENDS[4])[0], weeks(None)[0]) == ({"Kroger": 4}, {"Kroger": 52})


@pytest.mark.parametrize("off", [0.98, 1.02])
def test_a_grid_two_percent_off_fails_for_every_chain(grid, off):
    live = F("live_door_sku_weeks")
    for t in range(3):
        for b in WEIGHTS[t]:
            assert grid_problems([{**g, b: live(b, t) * off} if i == t else g for i, g in enumerate(grid)]) == [f"{b} y{t + 1}"]


def sold(grid, off=()):
    """Each chain selling exactly its registered pace on the built grid, the chains in `off` at 1% over."""
    pace = F("banner_velocity")()
    return [{b: pace[t][b] * grid[t][b] * (1.01 if b in off else 1) for b in WEIGHTS[t]} for t in range(3)]


def test_an_honest_world_reads_a703_and_the_old_blend_did_not(grid):
    assert sd.blend(sold(grid), grid, WEIGHTS) == pytest.approx(A703, abs=1e-9)
    share = F("A728_DISTRIBUTOR_REPORTING")
    w = lambda b: share if b == "independents" else 1.0  # noqa: E731
    units = sold(grid)[1]
    old = sum(units[b] * w(b) for b in units) / sum(grid[1][b] * w(b) for b in units)
    assert (round(old, 5), round(A703[1], 5)) == (3.69209, 3.69146)


def test_a_chain_one_percent_off_its_pace_moves_the_reading_by_its_weight(grid):
    moved = {b: sd.blend(sold(grid, (b,)), grid, WEIGHTS)[1] - A703[1] for b in WEIGHTS[1]}
    assert {b: round(x, 4) for b, x in moved.items()} == {
        "Walmart": 0.0128, "Kroger": 0.0075, "WF": 0.0067, "independents": 0.0051, "Regional": 0.0035, "Sprouts": 0.0013}


def test_a_chain_that_sold_nothing_anywhere_is_an_error_not_a_smaller_blend(grid):
    with pytest.raises(KeyError):
        sd.blend([{b: u for b, u in y.items() if b != "Kroger"} for y in sold(grid)], grid, WEIGHTS)
