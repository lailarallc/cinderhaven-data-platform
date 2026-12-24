"""tests/trial_and_stock.py can pass and can fail: a clean world from the rows, then one thing wrong at a time. No database."""
from __future__ import annotations

import copy
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402
import trial_and_stock as t  # noqa: E402
import trial_lists  # noqa: E402

B = realism_bundle.load()
SPANS = trial_lists.spans(B, c.ALL_SKUS + c.LAUNCH_SKUS)
SOLD_OUT, STAYS = "CHP-AS-009-S", "CHP-SB-006-S"   # a launch that leaves the catalogue, and one that stays


def clean():
    history = {s: (on, min(date(2026, 2, 1), (off - timedelta(days=1)).replace(day=1) if off < t.END else t.END)) for s, (on, off) in SPANS.items()}
    listed = {}
    for x in B.trial()["listings"]:
        for chain, q0, left, why in x["listings"] if x["id"] in c.LAUNCH_CODE else ():
            q = None if left is None or left + (why != "cut") >= 12 else trial_lists.quarter_day(left + (why != "cut"))
            listed[c.STORE_BANNERS[chain][1], c.LAUNCH_CODE[x["id"]]] = (trial_lists.quarter_day(q0), q, q, 0 if q else 9)
    return history, listed, [(s, SPANS[s][0] - timedelta(days=3)) for s in c.LAUNCH_CODE.values()]


def test_the_trial_written_as_drawn_passes():
    assert t.trial_problems(B, c, *clean()) == []


def _late_history(h, l, b): h[STAYS] = (h[STAYS][0] + timedelta(days=31), h[STAYS][1])                    # noqa: E704
def _history_past_its_end(h, l, b): h[SOLD_OUT] = (h[SOLD_OUT][0], date(2025, 1, 1))                       # noqa: E704
def _no_history(h, l, b): del h["CHP-AS-001-S"]                                                          # noqa: E704
def _a_quarter_late(h, l, b): l["Walmart", STAYS] = (date(2025, 1, 1), *l["Walmart", STAYS][1:])           # noqa: E704
def _never_listed(h, l, b): del l["Walmart", STAYS]                                                      # noqa: E704
def _kept_at_one_door(h, l, b): l["Kroger", SOLD_OUT] = (*l["Kroger", SOLD_OUT][:3], 1)                    # noqa: E704
def _dropped_early(h, l, b): l["Walmart", STAYS] = (l["Walmart", STAYS][0], *[date(2025, 4, 1)] * 2, 0)    # noqa: E704
def _an_exit_still_listed(h, l, b): l["Independent", SOLD_OUT] = (date(2024, 1, 1), None, None, 2)         # noqa: E704
def _no_build(h, l, b): b.pop()                                                                          # noqa: E704
def _built_twice(h, l, b): b.append(b[0])                                                                # noqa: E704
def _built_after_it_sells(h, l, b): b[1] = (b[1][0], SPANS[b[1][0]][0] + timedelta(days=1))                # noqa: E704


@pytest.mark.parametrize("break_it", [_late_history, _history_past_its_end, _no_history, _a_quarter_late, _never_listed, _kept_at_one_door,
                                      _dropped_early, _an_exit_still_listed, _no_build, _built_twice, _built_after_it_sells])
def test_one_item_off_the_trial_fails(break_it):
    world = copy.deepcopy(clean())
    break_it(*world)
    assert t.trial_problems(B, c, *world)


def shelf(goods=1.0, build=1.0):
    """Each year flat at a level that averages the row's goods, with the row's build standing from August to September's end."""
    out = {}
    for y, (g, b) in t.stock_rows(B).items():
        weeks = [d for d in (date(y, 1, 7) + timedelta(days=7 * i) for i in range(53)) if d.year == y]
        up = [date(y, 8, 1) <= d <= date(y, 9, 30) for d in weeks]
        out |= {d: g * goods + b * build * (u - sum(up) / len(weeks)) for d, u in zip(weeks, up)}
    return out


COST, RUN = dict.fromkeys(t.YEARS, 4.0), c.A529_MIN_RUN_UNITS["co"]


def test_the_rows_own_stock_passes():
    assert t.stock_problems(B, shelf(), COST, RUN) == []


@pytest.mark.parametrize("off,says", [({"goods": 0.98}, "finished goods"), ({"goods": 1.02}, "finished goods"),
                                      ({"build": 0.95}, "Q4 build"), ({"build": 0}, "Q4 build")])
def test_stock_off_the_row_fails_on_what_is_off(off, says):
    bad = t.stock_problems(B, shelf(**off), COST, RUN)
    assert len(bad) == 3 and all(says in b for b in bad)


def test_a_year_a_customer_short_fails():
    assert t.customer_problems([5, 5, 5], {2023: 5, 2024: 6, 2025: 5}) == []
    assert t.customer_problems([5, 5, 5], {2023: 5, 2024: 4}) != []
