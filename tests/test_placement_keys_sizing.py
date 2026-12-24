"""docs/sizing/placement_keys.py on test_bucket3's made-up channel: the race beside the pick it replaced. No type and no cent moves, a day moves only after
a second look, and freeing a load redeals the old pick and not the new one. No database."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))
import placement_keys as pk  # noqa: E402
from seed_config import init_rng  # noqa: E402
from test_bucket3 import B, BASE, ORDERS, TAKEN, USED  # noqa: E402

CALL = dict(name="made up", state=init_rng(7).getstate(), orders=ORDERS, taken=TAKEN, used=USED, base=BASE, b=B, bucket="b3", skip=())
#: every order of one fortnight taken for one type, so some rows must look past their first day
SHUT = TAKEN | {(o[0], "short_ship") for o in ORDERS if (o[2].year, o[2].month) == (2024, 3)}


def test_the_watched_draw_is_the_seeders_own():
    assert pk.placed(CALL, TAKEN, pk.LAND)[1] == pk.sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, BASE, B)


def test_the_race_moves_no_type_or_cent_and_no_day_before_a_second_look():
    (then, was), (at, now) = (pk.placed(CALL, SHUT, land) for land in (pk.in_turn, pk.LAND))
    assert pk.sums(was) == pk.sums(now) and sum(a[0] != b[0] for a, b in zip(then, at)) > len(at) / 2
    moved, early, again = pk.day_moves(then, at)
    assert moved > 0 and again > 0 and early == 0


def test_the_day_check_sees_a_day_moved_with_no_second_look():
    at = pk.placed(CALL, TAKEN, pk.LAND)[0]
    late = [r for r in at if r[1] == r[2]]
    assert pk.day_moves(late, late) == (0, 0, 0)
    assert pk.day_moves(late, [(late[0][0], late[0][1] + 1, late[0][1] + 1, late[0][3]), *late[1:]]) == (1, 1, 0)


def test_freeing_a_load_moves_a_few_rows_now_and_redealt_them_before():
    now, _, n = pk.redealt(CALL, pk.LAND, "short_ship", 5)
    before, _, _ = pk.redealt(CALL, pk.in_turn, "short_ship", 5)
    print(f"before {before}, now {now}, of {n}")
    assert sum(now) <= 5 < sum(before)
