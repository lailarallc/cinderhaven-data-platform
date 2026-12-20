"""Bucket 3's deductions in the built world, both channels (ruling 20261220-0030). PYTEST_DONT_REWRITE

The types no shipment event writes are bucket 3's alone until U11, so they are held to their dollars and amounts here.
Short-ship and late rows share a type with the event rows: they are held to at least bucket 3's dollars, and the split
itself is tested on the draw (tests/test_bucket3.py).
"""
from __future__ import annotations

from collections import defaultdict

import pytest

import bucket3 as b3
import realism_bundle

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
B = realism_bundle.load()
SHARED = {"short_ship", "late_otif"}  # an event row may carry the type
CHANNELS = {"retailer": "retailer_orders", "distributor": "distributor_orders"}


@pytest.fixture(params=sorted(CHANNELS))
def channel(request, db):
    c = request.param
    with db.cursor() as cur:
        cur.execute(f"select extract(year from po_date)::int, sum(total_value)::float from raw.{c}_orders group by 1")
        gross = dict(cur.fetchall())
        cur.execute(f"select deduction_type, amount::float, deduction_date from raw.{c}_deductions order by deduction_id")
        rows = cur.fetchall()
        cur.execute(f"select o.order_id, max(o.total_value)::float, sum(d.amount)::float from raw.{c}_deductions d "
                    f"join raw.{c}_orders o using (order_id) group by 1")
        return gross, rows, cur.fetchall()


def test_each_types_dollars_sit_on_the_mix(channel):
    gross, rows, _ = channel
    bad = b3.mix_problems(B, gross, rows)
    assert [x for x in bad if not any(k in x for k in SHARED)] == []


def test_the_shared_types_hold_at_least_bucket_3s_dollars(channel):
    gross, rows, _ = channel
    got = defaultdict(float)
    for kind, amount, day in rows:
        got[day.year, kind] += amount
    assert [k for k, v in b3.want(B, gross).items() if k[1] in SHARED and got[k] < 0.99 * v] == []


def test_amounts_sit_at_a10_17s_means_and_widths(channel):
    assert [x for x in b3.amount_problems(B, channel[1]) if x.split(":")[0] not in SHARED] == []


def test_january_and_february_carry_the_spike(channel):
    assert b3.spike_problems(B, [r for r in channel[1] if r[0] in B.constant("group10_floors", "A1017_MEAN")
                                 and r[0] not in SHARED]) == []


def test_no_order_is_deducted_past_its_value(channel):
    assert b3.value_problems(channel[2]) == []


def test_only_the_registered_types_are_written(channel):
    assert {r[0] for r in channel[1]} <= set(B.constant("group10_floors", "A1017_MEAN")) | {"promo_billback", "slotting"}
