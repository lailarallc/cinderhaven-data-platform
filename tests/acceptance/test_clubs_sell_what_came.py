"""Costco's clubs sell what has arrived and no more, and lose only what they had to (owner, 2026-12-26; ruling 20261226-1600). PYTEST_DONT_REWRITE"""
from collections import defaultdict

import pytest

pytestmark = [pytest.mark.db, pytest.mark.world("pre_injection")]


def problems(sales: dict, arrivals: list, lost: list) -> list[str]:
    """`sales` {(size, week, club): units} as raw has them, `arrivals` [(size, day, units)], `lost` [(size, week, club, wanted, sold)] as truth
    has them. No size sells more than has come. A shortened row is in raw at what truth says it sold, a week that has one has sold the last pack
    there was, and its clubs share what there was in proportion to what they wanted, to a pack."""
    came, weeks, short, bad = defaultdict(list), defaultdict(lambda: defaultdict(dict)), defaultdict(dict), []
    for sku, day, n in arrivals:
        came[sku].append((day, n))
    for (sku, week, club), n in sales.items():
        weeks[sku][week][club] = n
    for sku, week, club, wanted, sold in lost:
        short[sku, week][club] = wanted
        if sales.get((sku, week, club)) != sold:
            bad.append(f"{sku} {week}: raw does not sell what truth says it sold")
    for sku in sorted(weeks):
        gone = 0
        for week, clubs in sorted(weeks[sku].items()):
            before, gone = gone, gone + sum(clubs.values())
            have = sum(n for day, n in came[sku] if day <= week)
            if gone > have:
                bad.append(f"{sku} {week}: sold more than has arrived")
            if (sku, week) in short:
                if gone != have:
                    bad.append(f"{sku} {week}: sales were cut with stock left")
                asked = {c: short[sku, week].get(c, n) for c, n in clubs.items()}
                part = (have - before) / sum(asked.values())
                if any(abs(n - asked[c] * part) >= 1 for c, n in clubs.items()):
                    bad.append(f"{sku} {week}: a club's part is not its share of what there was")
    return bad


GOOD = ({("A", 1, "x"): 6, ("A", 1, "y"): 3, ("A", 2, "x"): 2, ("A", 2, "y"): 1}, [("A", 1, 9), ("A", 2, 3)], [("A", 2, "x", 6, 2), ("A", 2, "y", 3, 1)])


def test_the_check_passes_a_right_cut_and_fails_each_wrong_one():
    sales, arrivals, lost = GOOD
    assert problems(*GOOD) == []
    assert problems({**sales, ("A", 1, "x"): 7}, arrivals, lost), "sold early"
    assert problems({**sales, ("A", 2, "x"): 0, ("A", 2, "y"): 0}, arrivals, [("A", 2, "x", 6, 0), ("A", 2, "y", 3, 0)]), "cut with stock left"
    assert problems(sales, arrivals, [("A", 2, "x", 6, 1), ("A", 2, "y", 3, 1)]), "truth and raw differ"
    assert problems({**sales, ("A", 2, "x"): 0, ("A", 2, "y"): 3}, arrivals, [("A", 2, "x", 6, 0)]), "one club took it all"


def test_costcos_clubs_sell_what_has_arrived_and_lose_only_what_they_had_to(db):
    with db.cursor() as cur:
        cur.execute("""SELECT d.sku, d.week_ending, d.store_id, d.units_sold FROM raw.scan_data d JOIN raw.stores s USING (store_id)
                       WHERE s.retailer_id = 'RET-COSTCO'""")
        sales = {tuple(r[:3]): r[3] for r in cur.fetchall()}
        cur.execute("""SELECT l.sku, s.delivery_date, l.units_shipped FROM raw.retailer_shipment_lines l
                       JOIN raw.retailer_shipments s USING (shipment_id) JOIN raw.retailer_orders o USING (order_id)
                       WHERE o.retailer_id = 'RET-COSTCO' AND s.delivery_date IS NOT NULL""")
        arrivals = cur.fetchall()
        cur.execute("SELECT sku, week_ending, store_id, units_wanted, units_sold FROM truth.sales_lost")
        lost = cur.fetchall()
    assert sales and arrivals, "no club sales or no deliveries to read"
    bad = problems(sales, arrivals, lost)
    assert bad == [], f"{len(bad)} problems"
