"""No Costco size sells more than has arrived, in any week, on the built world (owner, 2026-12-26). PYTEST_DONT_REWRITE"""
from collections import defaultdict

import pytest

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]


def oversold(sales, arrivals) -> list[str]:
    """`sales` [(size, week ending, units)], `arrivals` [(size, day, units)]: the size-weeks whose sales to date pass what has come."""
    came, gone, bad = defaultdict(list), defaultdict(int), []
    for sku, day, n in arrivals:
        came[sku].append((day, n))
    for sku, week, n in sorted(sales):
        gone[sku] += n
        have = sum(k for day, k in came[sku] if day <= week)
        if gone[sku] > have:
            bad.append(f"{sku} {week}: {gone[sku]} sold, {have} arrived")
    return bad


def test_the_check_fails_on_a_pack_sold_early():
    assert oversold([("A", 1, 5), ("A", 2, 5)], [("A", 1, 5), ("A", 2, 5)]) == []
    assert oversold([("A", 1, 6), ("A", 2, 4)], [("A", 1, 5), ("A", 2, 5)]) == ["A 1: 6 sold, 5 arrived"]


def test_no_club_size_sells_more_than_has_arrived(db):
    with db.cursor() as cur:
        cur.execute("""SELECT d.sku, d.week_ending, sum(d.units_sold)::int FROM raw.scan_data d JOIN raw.stores s USING (store_id)
                       WHERE s.retailer_id = 'RET-COSTCO' GROUP BY 1, 2""")
        sales = cur.fetchall()
        cur.execute("""SELECT l.sku, coalesce(s.delivery_date, s.ship_date), l.units_shipped FROM raw.retailer_shipment_lines l
                       JOIN raw.retailer_shipments s USING (shipment_id) JOIN raw.retailer_orders o USING (order_id)
                       WHERE o.retailer_id = 'RET-COSTCO'""")
        arrivals = cur.fetchall()
    assert sales and arrivals, "no club sales or no deliveries to read"
    bad = oversold(sales, arrivals)
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:4])
