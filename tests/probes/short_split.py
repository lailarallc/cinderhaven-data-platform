"""Wholesale dollars asked for and not shipped, by year, by whether the co-packers' hold holds the size, and by when the order falls
against the hold (U10; ruling 20261225-1700, question 3). Run on worlds built with the hold and without it: the difference is where the
fill moves. Nothing is written, nothing is judged."""
from collections import defaultdict
from datetime import date


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing
    from probes.hold_cut import LINES
    from seed_config import ALL_PRODUCTS
    held = seed_costing.slip_windows(realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS})
    first, last = min(on for on, _ in held.values()), max(until for _, until in held.values())
    out = defaultdict(float)
    for y, when in ((2023, "before"), (2024, "before"), (2024, "inside"), (2025, "inside"), (2025, "after")):
        for who in ("held", "other"):
            for what in ("asked", "short"):
                out[f"{y} {when} the hold, {who} sizes, {what} $K"] = 0.0
    cur.execute(LINES, (date(2023, 1, 1), date(2025, 12, 31)))
    for _a, _small, _o, d, sku, units, price, sent in cur.fetchall():
        when = "before" if d < first else "inside" if d <= last else "after"
        key = f"{d.year} {when} the hold, {'held' if sku in held else 'other'} sizes"
        out[f"{key}, asked $K"] += units * price / 1000
        out[f"{key}, short $K"] += (units - sent) * price / 1000
    return {k: round(float(v), 3) for k, v in out.items()}
