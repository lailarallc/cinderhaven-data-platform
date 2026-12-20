"""The own site's orders on the built world (tests/own_site.py; planted failures in tests/test_own_site.py).
PYTEST_DONT_REWRITE"""
from __future__ import annotations

import pytest

import own_site as site
import realism_bundle
from seed_config import ALL_SKUS, LAUNCH_SKUS

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]


def _query(db, sql):
    with db.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


@pytest.fixture(scope="module")
def reg():
    return site.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS)


@pytest.fixture(scope="module")
def world(db):
    return site.read(lambda sql: _query(db, sql))


def _none(bad):
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])


def test_own_site_dollars_by_year_and_type_are_a8_01s_to_the_cent(world, reg):
    _none(site.dollar_problems(world, reg))


def test_every_own_site_order_adds_up_to_the_cent(world):
    _none(site.identity_problems(world))


def test_every_own_site_line_sells_at_msrp(world, reg):
    _none(site.price_problems(world, reg))


def test_own_site_jars_by_year_and_type_are_a8_02s(world, reg):
    _none(site.jar_problems(world, reg))


def test_every_size_sells_its_share_of_the_own_sites_list_dollars(world, reg):
    for y, gap in site.unit_gap(world, reg).items():
        print(f"{y}: real units {gap:+.2%} against the ledger's real_dtc")
    _none(site.unit_problems(world, reg))


def test_each_code_is_on_its_own_orders_at_its_rate_and_use(world, reg):
    """The welcome code's use is below A8.16's: A8.02's $8.68 a jar leaves no room for more. Disclosed, never to be cited."""
    for y, o in site.code_use(world, reg).items():
        first = round(reg["first"][y] * o["n"]) or 1
        mean = lambda x: sum(x) / max(len(x), 1)  # noqa: E731
        print(f"{y}: welcome code on {o['welcome'] / first:.1%} of first orders (A8.16: {float(reg['terms']['first_use']):.0%}), win-back on "
              f"{o['win_back'] / max(o['n'] - first, 1):.1%} of repeats ({float(reg['terms']['repeat_use']):.0%}); "
              f"sauce jars {mean(o['coded']):.2f} with a code, {mean(o['plain']):.2f} without")
    _none(site.code_problems(world, reg))


def test_every_subscription_order_takes_a8_16s_discount_on_each_line(world, reg):
    assert any(o[1] == "subscription" for o in world["orders"].values()), "not yet generated: subscription orders (U10)"
    _none(site.box_problems(world, reg))


def test_nothing_sells_on_the_own_site_before_it_is_in_the_catalogue(db):
    early = _query(db, """SELECT count(*) FROM raw.shopify_order_lines l JOIN raw.shopify_orders o USING (order_id)
                          JOIN raw.product_master p USING (sku) WHERE o.created_at::date < p.available_from""")[0][0]
    assert early == 0
