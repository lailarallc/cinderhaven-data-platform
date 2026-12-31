"""Bucket 3's deductions in the built world, both channels (ruling 20261220-0030). PYTEST_DONT_REWRITE

Errors write the same types, so each deduction an error stands behind is taken out first and what is left is held to bucket 3's
dollars and amounts, in a world with errors and in one without (bucket3.structural_rows). The plant's short-pays go by their order, which had a
line shipped short: tests/test_assessment.py proves the split on the seeders' own rows. No failure prints a dollar or a count.
"""
from __future__ import annotations

from dataclasses import dataclass

import pytest

import bucket3 as b3
import company_character as cc
import realism_bundle
from trade_share import BESIDE

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
B = realism_bundle.load()
CHANNELS = {"retailer": "retailer_orders", "distributor": "distributor_orders"}


@dataclass(repr=False)          # pytest prints a failed test's arguments, and what is left of raw less the errors is truth's
class Channel:
    gross: dict
    rows: list
    kinds: set
    orders: list


@pytest.fixture(params=sorted(CHANNELS))
def channel(request, db):
    c = request.param
    with db.cursor() as cur:
        # A4.01's pool sits on every channel's gross invoiced, and the two carriers split it by their own (ruling 20261223-0015)
        gross = b3.carried({k: cc.read_channel(db, k) for k in cc.CHANNELS})[c]
        rows, kinds = b3.structural_rows(cur, c), {r[0] for r in b3.read_rows(cur, c)}
        cur.execute(f"select o.order_id, max(o.total_value)::float, sum(d.amount)::float from raw.{c}_deductions d "
                    f"join raw.{c}_orders o using (order_id) where true{BESIDE} group by 1")
        return Channel(gross, rows, kinds, cur.fetchall())


def test_each_types_dollars_sit_on_the_mix(channel):
    assert b3.mix_problems(B, channel.gross, channel.rows) == []


def test_amounts_sit_at_a10_17s_means_and_widths(channel):
    assert b3.amount_problems(B, channel.rows) == []


def test_january_and_february_carry_the_spike(db):
    with db.cursor() as cur:
        assert b3.spike_problems(B, {c: b3.calendar_rows(B, b3.structural_rows(cur, c), ()) for c in CHANNELS}) == []


def test_no_order_is_deducted_past_its_value(channel):
    assert b3.value_problems(channel.orders) == []


def test_only_the_registered_types_are_written(channel):
    assert channel.kinds <= set(B.constant("group10_floors", "A1017_MEAN")) | {"promo_billback", "slotting"}
