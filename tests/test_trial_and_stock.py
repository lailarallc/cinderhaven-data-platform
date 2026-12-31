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

#: The hold as it was signed until 2026-12-29: a launch falls inside it. None falls inside the signed one, so on its days the plants below prove nothing.
SIGNED = realism_bundle.load()
B = SIGNED.patched(("printed", *realism_bundle.COPACK_PURCHASES),
                   {**SIGNED.copack_purchases(), "hold": dict.fromkeys(("larger", "smaller"), [date(2024, 11, 28), date(2024, 12, 1)])})
SPANS = trial_lists.spans(B, c.ALL_SKUS + c.LAUNCH_SKUS)
HELD = t.held_builds(B, c, {s: SPANS[s] for s in c.LAUNCH_CODE.values()})   # launches due inside their co-packer's hold: {size: build done}
SOLD_OUT, STAYS = "CHP-AS-009-S", "CHP-SB-006-S"   # a launch that leaves the catalogue, and one that stays


def clean():
    history = {s: (on, min(date(2026, 2, 1), (off - timedelta(days=1)).replace(day=1) if off < t.END else t.END)) for s, (on, off) in SPANS.items()}
    listed = {}
    for x in B.trial()["listings"]:
        for chain, q0, left, why in x["listings"] if x["id"] in c.LAUNCH_CODE else ():
            q = None if left is None or left + (why != "cut") >= 12 else trial_lists.quarter_day(left + (why != "cut"))
            listed[c.STORE_BANNERS[chain][1], c.LAUNCH_CODE[x["id"]]] = (trial_lists.quarter_day(q0), q, q, 0 if q else 9)
    builds = [(s, HELD.get(s, SPANS[s][0] - timedelta(days=3))) for s in c.LAUNCH_CODE.values()]
    return history, listed, builds, {s: max(done, SPANS[s][0]) for s, done in builds}


def test_a_held_launchs_build_is_late_or_the_plants_below_prove_nothing():
    assert HELD and all(done > SPANS[s][0] for s, done in HELD.items())


def test_no_launch_falls_inside_the_signed_hold():
    assert t.held_builds(SIGNED, c, {s: SPANS[s] for s in c.LAUNCH_CODE.values()}) == {}


def test_the_trial_written_as_drawn_passes():
    assert t.trial_problems(B, c, *clean()) == []


def _late_history(h, l, b, seen): h[STAYS] = (h[STAYS][0] + timedelta(days=31), h[STAYS][1])                    # noqa: E704
def _history_past_its_end(h, l, b, seen): h[SOLD_OUT] = (h[SOLD_OUT][0], date(2025, 1, 1))                       # noqa: E704
def _no_history(h, l, b, seen): del h["CHP-AS-001-S"]                                                          # noqa: E704
def _a_quarter_late(h, l, b, seen): l["Walmart", STAYS] = (date(2025, 1, 1), *l["Walmart", STAYS][1:])           # noqa: E704
def _never_listed(h, l, b, seen): del l["Walmart", STAYS]                                                      # noqa: E704
def _kept_at_one_door(h, l, b, seen): l["Kroger", SOLD_OUT] = (*l["Kroger", SOLD_OUT][:3], 1)                    # noqa: E704
def _dropped_early(h, l, b, seen): l["Walmart", STAYS] = (l["Walmart", STAYS][0], *[date(2025, 4, 1)] * 2, 0)    # noqa: E704
def _an_exit_still_listed(h, l, b, seen): l["Independent", SOLD_OUT] = (date(2024, 1, 1), None, None, 2)         # noqa: E704
def _no_build(h, l, b, seen): b.pop()                                                                          # noqa: E704
def _built_twice(h, l, b, seen): b.append(b[0])                                                                # noqa: E704
def _built_after_it_sells(h, l, b, seen): b[1] = (b[1][0], SPANS[b[1][0]][0] + timedelta(days=1))                # noqa: E704


def _late_with_no_hold(h, l, b, seen):
    i = next(i for i, (s, _) in enumerate(b) if s not in HELD)
    b[i] = (b[i][0], SPANS[b[i][0]][0] + timedelta(days=25))
    seen[b[i][0]] = b[i][1]


def _scanned_before_its_held_build(h, l, b, seen):
    s, done = next(iter(HELD.items()))
    seen[s] = done - timedelta(days=7)


def _held_build_later_than_the_slip(h, l, b, seen):
    i = next(i for i, (s, _) in enumerate(b) if s in HELD)
    b[i] = (b[i][0], b[i][1] + timedelta(days=7))
    seen[b[i][0]] = b[i][1]


@pytest.mark.parametrize("break_it", [_late_history, _history_past_its_end, _no_history, _a_quarter_late, _never_listed, _kept_at_one_door,
                                      _dropped_early, _an_exit_still_listed, _no_build, _built_twice, _built_after_it_sells,
                                      _late_with_no_hold, _scanned_before_its_held_build, _held_build_later_than_the_slip])
def test_one_item_off_the_trial_fails(break_it):
    world = copy.deepcopy(clean())
    break_it(*world)
    assert t.trial_problems(B, c, *world)


def test_a_year_a_customer_short_fails():
    assert t.customer_problems([5, 5, 5], {2023: 5, 2024: 6, 2025: 5}) == []
    assert t.customer_problems([5, 5, 5], {2023: 5, 2024: 4}) != []
