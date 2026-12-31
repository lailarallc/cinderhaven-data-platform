"""The promo calendar on the built world (plan U11 slice 4; tests/promo_calendar.py, planted failures in
tests/test_promo_calendar.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import promo_calendar as pc
import realism_bundle

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]
CHECKS = ("types", "counts", "lengths", "promoted weeks", "cycles", "listings", "depths", "funding", "windows", "rates", "costs")


@pytest.fixture(scope="module")
def found(db):
    with db.cursor() as cur:
        world = pc.built(cur, realism_bundle.load())
    assert world["events"] and world["windows"]
    return pc.problems(world, realism_bundle.load())


@pytest.mark.parametrize("check", CHECKS)
def test_the_calendar_keeps_its_rows(found, check):
    assert set(found) == set(CHECKS)
    assert found[check] == [], f"{len(found[check])}; first: " + "; ".join(found[check][:4])
