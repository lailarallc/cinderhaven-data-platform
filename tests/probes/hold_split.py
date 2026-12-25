"""What the co-packers' hold moves in wholesale dollars, by cause, on worlds built with no hold in them (U10; ruling 20261225-1700, question 3):
(a) what it cuts, orders again and loses, and (b) the units a drawn stockout week shorts today that the hold refuses, so they are asked for
again or served. Also the online orders not placed, whole, by the held launch and the rest. Nothing is written, nothing is judged."""
from collections import defaultdict
from datetime import date, timedelta


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing
    import seed_plant_calendar as cal
    import seed_plant_hold as ph
    from probes.hold_cut import LINES
    from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS
    conn, bundle, products = cur.connection, realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}
    line, least = {s: p["product_line"] for s, p in products.items()}, {s: A529_MIN_RUN_UNITS[p["mode"]] for s, p in products.items()}
    orders = cal.accounts_of(conn)
    sales, scan_weeks, slug = cal.read(conn, tuple([o for _, o in orders[c]] for c in ph.WHOLESALE))
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    hold = ph.window(seed_costing.slip_windows(bundle, products))
    first = hold.first - timedelta(days=6)
    own = conn.cursor()
    own.execute(cal.ONLINE_LINES, dict(a=first, b=hold.last))
    _before, unplaced = cal.settle_hold(orders, own.fetchall(), sales, weeks, slug, line, least, hold, ph.ranks(bundle), cal.seed_small_accounts._fits)
    price = lambda c, at, s: next(x.price for x in orders[c][at][1].lines if x.sku == s) / 1e5  # noqa: E731  -- cents to $K
    day = lambda c, at: orders[c][at][1].day.year  # noqa: E731
    out = defaultdict(float, {f"{y} {what}, $K": 0.0 for y in (2024, 2025) for what in (
        "cut", "ordered again", "cut and lost", "shorted today by a stockout the hold refuses")})
    for (c, at, s), n in hold.cuts.items():
        out[f"{day(c, at)} cut, $K"] += n * price(c, at, s)
    for (c, at, s), n in hold.again.items():
        out[f"{day(c, at)} ordered again, $K"] += n * price(c, at, s)
    for c, at, s, n in hold.lost:
        out[f"{day(c, at)} cut and lost, $K"] += n * price(c, at, s)
    cur.execute(LINES, (first, hold.last))
    for _a, _small, _o, d, s, units, p, sent in cur.fetchall():
        if s in hold.slip:
            out[f"{d.year} shorted today by a stockout the hold refuses, $K"] += (units - sent) * p / 1000
    paid = {}
    for t in ("shopify", "amazon"):
        own.execute(f"SELECT order_id, sku, unit_price::float8 FROM raw.{t}_order_lines")
        paid |= {(o, s): p for o, s, p in own.fetchall()}
    late = {s for s in hold.slip if products[s]["available_from"] > date(2024, 11, 1)}
    gone = defaultdict(list)
    for x in unplaced:
        gone[x[1], x[2]].append(x)
    for (ch, _o), mine in gone.items():
        what = "with the held launch in it" if any(x[3] in late for x in mine) else "of other sizes"
        out[f"online not placed, {ch}, {what}, $K"] += sum(x[4] * paid[x[2], x[3]] for x in mine) / 1000
    for ch in ("dtc", "amazon"):
        for what in ("with the held launch in it", "of other sizes"):
            out[f"online not placed, {ch}, {what}, $K"] += 0.0
    return {k: round(float(v), 3) for k, v in out.items()}
