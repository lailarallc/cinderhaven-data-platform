"""The own site and the promo calendar on the finished world, read with disaster 1's link (tests/disaster_1_linked.py; planted failures in
tests/test_disaster_1_link.py). Each stands in for an unlinked test that is judged on the build without the disaster
(judged_without_disaster_1.json). A failure is a name: a figure here is the answer key's. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import disaster_1_linked as linked
import promo_calendar
import realism_bundle

pytestmark = [pytest.mark.db, pytest.mark.world("final")]


@pytest.fixture(scope="module")
def site_failed(db):
    def query(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    return linked.site_failed(query, realism_bundle.load())


@pytest.fixture(scope="module")
def calendar_failed(db):
    with db.cursor() as cur:
        w = promo_calendar.built(cur, realism_bundle.load())
    return linked.calendar_failed(w, realism_bundle.load())


@pytest.mark.parametrize("check", linked.SITE)
def test_the_own_site_as_it_was_planned_keeps_its_rows(site_failed, check):
    off = [name for name in (linked.LANDED, check) if name in site_failed]
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"


@pytest.mark.parametrize("check", linked.CALENDAR)
def test_the_calendar_less_the_disasters_event_keeps_its_rows(calendar_failed, check):
    off = [name for name in (linked.EVENT, check) if name in calendar_failed]
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"
