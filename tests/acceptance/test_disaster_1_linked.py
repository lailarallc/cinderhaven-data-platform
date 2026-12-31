"""The own site, the promo calendar, scan revenue, the retailers' deduction mix, wholesale by account and the promotions reader, read with disaster 1's link (tests/disaster_1_linked.py; planted failures in
tests/test_disaster_1_link.py, test_disaster_1_scans.py and test_case_pack_world.py). Each stands in for an unlinked test that is judged on the build without the disaster
(judged_without_disaster_1.json). A failure is a name: a figure here is the answer key's. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import bucket3
import company_character
import disaster_1_linked as linked
import promo_calendar
import realism_bundle
import scan_revenue

pytestmark = pytest.mark.db
final, built = pytest.mark.world("final"), pytest.mark.world("pre_injection")        # each beside the unlinked test it stands in for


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


@final
@pytest.mark.parametrize("check", linked.SITE)
def test_the_own_site_as_it_was_planned_keeps_its_rows(site_failed, check):
    off = [name for name in (linked.LANDED, check) if name in site_failed]
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"


@final
@pytest.mark.parametrize("check", linked.CALENDAR)
def test_the_calendar_less_the_disasters_event_keeps_its_rows(calendar_failed, check):
    off = [name for name in (linked.EVENT, check) if name in calendar_failed]
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"


def _ask(cur):
    def ask(sql, args):
        cur.execute(sql, args)
        return cur.fetchall()
    return ask


@built
def test_scan_revenue_keeps_its_checks_with_the_surges_units_at_the_scripts_price(db):
    with db.cursor() as cur:
        off = linked.scan_failed(scan_revenue.read(cur, realism_bundle.load()), _ask(cur))
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"


@built
def test_the_retailers_mix_keeps_its_dollars_with_the_rows_taken_put_back(db):
    gross = bucket3.carried({c: company_character.read_channel(db, c) for c in company_character.CHANNELS})["retailer"]
    with db.cursor() as cur:
        off = linked.mix_failed(bucket3.structural_with_ids(cur, "retailer"), _ask(cur), gross, realism_bundle.load())
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"


@pytest.fixture(scope="module")
def wholesale_failed(db):
    with db.cursor() as cur:
        return linked.wholesale_failed(db, realism_bundle.load(), _ask(cur))


@built
@pytest.mark.parametrize("check", linked.WHOLESALE)
def test_wholesale_keeps_its_rows_with_the_cuts_units_put_back(wholesale_failed, check):
    off = [name for name in (linked.CUTS, check) if name in wholesale_failed]
    assert not off, f"with disaster 1's link, off: {', '.join(off)}"


@built
def test_the_days_check_catches_a_late_payment_a_moved_share_and_a_move_left_out(db):
    """Planted on the built world, with the hold's moves undone in the days check (owner, 2026-12-29)."""
    with db.cursor() as cur:
        missed = linked.days_missed(db, realism_bundle.load(), _ask(cur))
    assert not missed, f"the days check is wrong on: {', '.join(missed)}"


@built
def test_the_promotions_reader_finds_no_price_cut_with_the_surge_at_the_shelf(db):
    with db.cursor() as cur:
        off = linked.promotions_failed(cur)
    assert not off, "with disaster 1's link, off: the promotions reader"


@pytest.fixture(scope="module")
def season_failed(db):
    with db.cursor() as cur:
        return linked.season_failed(cur)


@built
@pytest.mark.parametrize("check", linked.SEASON)
def test_the_season_keeps_its_rows_with_the_surge_at_the_shelf(season_failed, check):
    assert check not in season_failed, f"with disaster 1's link, off: {check}"


@built
def test_the_promotions_test_is_red_exactly_where_its_cause_says(db):
    with db.cursor() as cur:
        same = linked.cause_agrees(cur)
    assert same, "the promotions test and its cause disagree"
