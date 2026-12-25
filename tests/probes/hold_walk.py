"""Where the production walk finds a sale with no lot once the hold's cuts, swaps and orders left out are in (U10). seed_plant_calendar.main()'s
own steps on a world with no hold in it, in memory. Nothing is written, nothing is judged."""
import re
from collections import defaultdict
from datetime import date, timedelta


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing
    import seed_plant_calendar as cal
    import seed_plant_hold as ph
    from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS, DISCONTINUED
    conn, bundle, products = cur.connection, realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
    line, least = {s: p["product_line"] for s, p in products.items()}, {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
    orders = cal.accounts_of(conn)
    plain = lambda: tuple([o for _, o in orders[c]] for c in ph.WHOLESALE)  # noqa: E731
    sales, scan_weeks, slug = cal.read(conn, plain())
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    hold = ph.window(seed_costing.slip_windows(bundle, products))
    first = hold.first - timedelta(days=6)
    cur.execute(cal.ONLINE_LINES, dict(a=first, b=hold.last))
    before, unplaced = cal.settle_hold(orders, cur.fetchall(), sales, weeks, slug, line, least, hold, ph.ranks(bundle), cal.seed_small_accounts._fits)
    gone, sent = {(x[1], x[2]) for x in unplaced}, {(ch, o, asked): to for ch, o, asked, to, _ in hold.swaps}
    cur.execute(cal.ONLINE_LINES, dict(a=date(2000, 1, 1), b=date(2100, 1, 1)))
    online = defaultdict(int)
    for day, ch, o, sku, units in cur.fetchall():
        if (ch, o) not in gone:
            online[sent.get((ch, o, sku), sku), day, ch] += units
    for channel in ph.WHOLESALE:
        ph.apply(channel, [o for _, o in orders[channel]], hold)
    after = cal.standing(*plain(), [dict(sku=s, sold_on=d, channel=ch, units=n) for (s, d, ch), n in sorted(online.items())])
    out, k = {"held sizes": len(hold.slip), "orders left out": len(gone)}, 0
    for sku in sorted(set(hold.slip) & set(after)):
        dark = {w for w, why in before.get(sku, {}).items() if why is None and w < hold.first}
        walk = lambda: cal.shelf(sku, line[sku], cal.weekly(after[sku]), dark, weeks, slug, least[sku], hold.slip, hold.replay)  # noqa: B023, E731
        try:
            walk()
            continue
        except RuntimeError as e:
            units, on = re.search(r"sold (\d+) units on (\S+) that", str(e)).groups()
        k, on = k + 1, date.fromisoformat(on)
        kept = dict(seed_costing.SHELF_LIFE_MONTHS)
        seed_costing.SHELF_LIFE_MONTHS.update(dict.fromkeys(kept, 600))
        try:
            walk()
            dated = 1
        except RuntimeError:
            dated = 0
        finally:
            seed_costing.SHELF_LIFE_MONTHS.update(kept)
        if k <= 4:
            inside = [x for x in after[sku] if first <= x["sold_on"] <= hold.last]
            out |= {f"{k}: units short": int(units), f"{k}: days from the first week's Sunday": (on - first).days,
                    f"{k}: days from the last week's end": (on - hold.last).days, f"{k}: 1 if nothing dating out mends it": dated,
                    f"{k}: units sold in the window": sum(x["units"] for x in inside),
                    f"{k}: days from its launch to the window": (first - products[sku]["available_from"]).days,
                    f"{k}: days from the window's end to its leaving": (DISCONTINUED.get(sku, date(2100, 1, 1)) - hold.last).days,
                    f"{k}: days from its hold to its release": (hold.slip[sku][1] - hold.slip[sku][0]).days,
                    f"{k}: days from its first sale, before to after": (min(x["sold_on"] for x in after[sku]) - min(x["sold_on"] for x in sales[sku])).days}
    return out | {"sizes that sell what no lot holds": k}
