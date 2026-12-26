"""tests/bucket3.py's checks, each proven able to fail, on seed_deductions' own rows for a made-up channel."""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import bucket3 as b3  # noqa: E402
import realism_bundle  # noqa: E402
import seed_deductions as sd  # noqa: E402
from seed_config import init_rng  # noqa: E402

B = realism_bundle.load()
ORDERS = [(f"O{i:05d}", date(2023, 1, 2) + timedelta(days=i * 1090 // 3000), date(2023, 1, 5) + timedelta(
    days=i * 1090 // 3000), 9000.0 + i % 7 * 1000, f"N{i:05d}") for i in range(3000)]
USED = {o[0]: 4000.0 for o in ORDERS[::3]}
TAKEN = {(o[0], "short_ship") for o in ORDERS[::5]}


@pytest.fixture(scope="module")
def drawn():
    return sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, B)


def _rows(drawn):
    return [(k, a, d) for _, k, a, d in drawn]


def _gross():
    out = defaultdict(float)
    for _, d, _, v, _ in ORDERS:
        out[d.year] += v
    return out


def test_the_drawn_rows_pass(drawn):
    assert b3.mix_problems(B, _gross(), _rows(drawn)) == []
    assert b3.amount_problems(B, _rows(drawn)) == []
    assert b3.spike_problems(B, {"retailer": _rows(drawn), "distributor": _rows(drawn)}) == []


def test_no_order_is_deducted_past_its_value_or_twice_for_one_event(drawn):
    value, taken = {o[0]: o[3] for o in ORDERS}, defaultdict(float, USED)
    for o, _, a, _ in drawn:
        taken[o] += a
    assert b3.value_problems([(o, value[o], d) for o, d in taken.items()]) == []
    assert not {(o, k) for o, k, _, _ in drawn} & TAKEN


def test_every_deduction_follows_its_order_by_a4_24s_days(drawn):
    shipped = {o[0]: o[2] for o in ORDERS}
    for o, k, _, day in drawn:
        lo, hi = sd.LAG.get(k, sd.SHORTAGE)
        assert lo <= (day - shipped[o]).days <= hi, (o, k)


def test_a_type_on_another_types_dollars_fails(drawn):
    rows = [("other" if k == "spoilage_shortdated" else k, a, d) for k, a, d in _rows(drawn)]
    assert len(b3.mix_problems(B, _gross(), rows)) == 6
    assert any(x.startswith("spoilage") for x in b3.amount_problems(B, rows))


def test_types_that_resemble_each_other_fail(drawn):
    bad = b3.amount_problems(B, [(k, 350.0 + i % 9, d) for i, (k, _, d) in enumerate(_rows(drawn))])
    assert {x.split(":")[0] for x in bad} == {k for k, _, _ in _rows(drawn)}


def _flat(rows):
    return [(k, a, date(d.year, i % 12 + 1, 15)) for i, (k, a, d) in enumerate(rows)]


def test_a_flat_world_fails_the_spike(drawn):
    rows = _rows(drawn)
    bad = b3.spike_problems(B, {"retailer": _flat(rows), "distributor": _flat(rows)})
    assert [x.split(":")[0] for x in bad] == ["both channels", "distributor", "retailer"]


def test_one_flat_channel_fails_on_its_own(drawn):
    rows = _rows(drawn)
    assert any(x.startswith("distributor") for x in b3.spike_problems(B, {"retailer": rows, "distributor": _flat(rows)}))


def test_a_channel_with_no_rows_fails_the_spike(drawn):
    assert any(x.startswith("distributor") for x in b3.spike_problems(B, {"retailer": _rows(drawn), "distributor": []}))


def test_a_channels_year_is_its_own_reading(drawn):
    """What the cross-seed gates record: one flat year moves that year's reading alone."""
    rows = [r for r in _rows(drawn) if r[2].year != 2024] + _flat([r for r in _rows(drawn) if r[2].year == 2024])
    assert b3.spike(rows, (2024,))[0] == pytest.approx(1.0, abs=0.01)
    assert b3.spike(rows, (2025,)) == b3.spike(_rows(drawn), (2025,))


def test_an_order_deducted_past_its_value_fails():
    assert len(b3.value_problems([("O1", 100.0, 100.0), ("O2", 100.0, 100.5)])) == 1


def test_a_deduction_no_order_can_carry_is_refused():
    with pytest.raises(RuntimeError, match="no order can carry"):
        sd.bucket3(init_rng(7), ORDERS, TAKEN, {o[0]: o[3] for o in ORDERS}, B)


def test_the_same_seed_gives_the_same_rows(drawn):
    assert sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, B) == drawn


@pytest.mark.parametrize("placed", [date(2023, 1, 2), date(2023, 3, 1), date(2024, 6, 3)])
def test_one_order_more_moves_only_the_deductions_it_wins(drawn, placed):
    """Rule 11: an order more, on a day others ship too, wins some deductions and resizes the pool by its own dollars, which may add a row.
    Every other row keeps its order, type and day. Two knock-ons are shared on purpose and do not arise in this plan (ruling 20261226-0600): an order
    that loses a row keeps the room it would have taken, and may then carry a later one; and an order that opens a day no other order can carry a
    deduction on gives that day its weight, so the type's days that year are dealt again."""
    new = ("O-new", placed, placed + timedelta(days=3), 9000.0, "N-new")
    rows = lambda out: Counter((o, k, d) for o, k, _, d in out)  # noqa: E731
    was, now = rows(drawn), rows(sd.bucket3(init_rng(7), [new, *ORDERS], TAKEN, USED, B))
    assert sum((was - now).values()) <= sum(n for r, n in now.items() if r[0] == "O-new")


def test_the_plants_short_ships_are_a405s_short_ship_share_of_a401s_pool_at_a432s_bucket_2():
    """Owner, 2026-12-21: the plant's short-ship deductions and chargebacks sit inside A4.01's pool. Each year's rows sum
    to A4.01 x A4.05's short_ship share x A4.32's bucket-2 weight of the year's gross invoiced, to the cent, whatever
    the events drew; their sizes against each other stay the events'."""
    from datetime import date
    import seed_deductions as sd
    b = realism_bundle.load()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    want = [r * g10("A405_SHARE")["short_ship"] / 100 * g10("A432_WEIGHTS")["short_ship"][1] / 100 for r in g10("OPDED")]
    assert sd.plant_short_share(b) == pytest.approx(want)
    rows = [(date(2023, 3, 1), 100.0), (date(2023, 9, 1), 300.0), (date(2024, 5, 1), 50.0), (date(2025, 1, 2), 7.0)]
    invoiced = {2023: 1e6, 2024: 2e6, 2025: 3e6}
    got = sd.in_pool(rows, invoiced, b)
    for t, y in enumerate((2023, 2024, 2025)):
        assert round(sum(v for (d, _), v in zip(rows, got) if d.year == y), 2) == round(invoiced[y] * want[t], 2)
    assert got[1] == pytest.approx(3 * got[0], abs=0.02)
    doubled = sd.in_pool(rows + [(date(2023, 6, 1), 400.0)], invoiced, b)
    assert round(sum(doubled[:2]) + doubled[-1], 2) == round(invoiced[2023] * want[0], 2), "more shorts add no dollar"
