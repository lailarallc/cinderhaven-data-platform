"""tests/bucket3.py's checks, each proven able to fail, on seed_deductions' own rows for a made-up channel."""
from __future__ import annotations

import sys
from collections import defaultdict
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
    days=i * 1090 // 3000), 9000.0 + i % 7 * 1000) for i in range(3000)]
USED = {o[0]: 4000.0 for o in ORDERS[::3]}
TAKEN = {(o[0], "short_ship") for o in ORDERS[::5]}


@pytest.fixture(scope="module")
def drawn():
    return sd.bucket3(init_rng(7), ORDERS, TAKEN, USED, B)


def _rows(drawn):
    return [(k, a, d) for _, k, a, d in drawn]


def _gross():
    out = defaultdict(float)
    for _, d, _, v in ORDERS:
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
