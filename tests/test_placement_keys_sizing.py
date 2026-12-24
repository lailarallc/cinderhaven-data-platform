"""docs/sizing/placement_keys.py on test_bucket3's made-up channel: the keyed race has the dollars' own chances, moves only what wants the freed load,
and today's pick moves far more. No database, and no seeder reads it."""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))
import placement_keys as pk  # noqa: E402
from seed_config import init_rng  # noqa: E402
from test_bucket3 import B, BASE, ORDERS, TAKEN, USED  # noqa: E402

CALL = dict(name="made up", state=init_rng(7).getstate(), orders=ORDERS, taken=TAKEN, used=USED, base=BASE, b=B, bucket="b3", skip=())


def test_the_wrapped_draw_is_the_seeders_own():
    assert pk.placed(CALL, TAKEN, False)[1] == pk.sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, BASE, B)


def test_the_keyed_race_moves_no_type_dollar_or_day():
    now, then = (pk.placed(CALL, TAKEN, own)[1] for own in (False, True))
    assert pk.shape(now) == pk.shape(then) and Counter(now) != Counter(then)


def test_an_order_wins_as_often_as_its_dollars_say():
    dollars = {"A": 1000.0, "B": 3000.0, "C": 6000.0}
    won = Counter(min(dollars, key=lambda o: pk.waits(str(n), o, dollars[o])) for n in range(20_000))
    assert {o: won[o] / 20_000 for o in dollars} == pytest.approx({"A": 0.1, "B": 0.3, "C": 0.6}, abs=0.012)     # over 3 standard errors


def test_freeing_a_load_moves_a_few_keyed_rows_and_redeals_todays():
    keyed, n = pk.redealt(CALL, True, "short_ship", 5)
    today, _ = pk.redealt(CALL, False, "short_ship", 5)
    print(f"today {today}, keyed {keyed}, of {n}")
    assert sum(keyed) <= 5 * 2 < sum(today)
