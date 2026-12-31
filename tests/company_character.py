"""The company-character checks (plan U7, R9's suite; spec:02 Part 1). PYTEST_DONT_REWRITE

R9 has no row in spec:03: it is the growth curve and the character parameters of 02 Part 1, written before
generation like the rest. The expected values come from the vendored bundle -- A1.01's ladder is group 9's `GROSS`
on `GROSS_PRE`, and A1.02's rates are read off it -- never typed here.

The error path is the regen's reason to exist: a flat or near-flat window on any channel fails loudly (02 Part 1
names the flat window the single most detectable synthetic tell). "Near-flat" is read off the ladder, not typed: a
window year whose growth sits closer to flat than to the ladder's rate for that year fails.

This suite reads no truth.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED_CONFIG = ROOT / "generation" / "seed_config.py"
WINDOW = (2023, 2024, 2025)

#: R9's character figures that are outputs, never seeder constants (03:54; plan U13): the filing rate derives from
#: filing capacity (A4.06), the write-off share from A4.09, net catalogue growth from A1.10.
FORBIDDEN = ("DISPUTE_FILING_RATE", "WRITE_OFF_SHARE_OF_GROSS", "NEW_SKUS_PER_YEAR")

def shipped(channel: str) -> str:
    """A wholesale channel's shipped and invoiced dollars as a table: each line's units shipped, and never more than
    were ordered, at its order line's price, dated by its PO, as the orders are planned (seed_ladder.order_dollars)."""
    return (f"(select o.po_date, least(l.units_shipped, ol.units_current) * ol.unit_price as invoiced from raw.{channel}_shipment_lines l"
            f" join raw.{channel}_shipments s using (shipment_id) join raw.{channel}_orders o on o.order_id = s.order_id"
            f" join raw.{channel}_order_lines ol on ol.order_id = s.order_id and ol.sku = l.sku) {channel}_invoiced")


#: Each channel this unit's world reads, as (table, date column, dollars column). Every window year must carry
#: revenue on every channel: an empty channel fails, it is never skipped. A1.01 is shipped and invoiced gross (owner,
#: 2026-12-21): a wholesale channel is read on what shipped, not on what was ordered.
CHANNELS = {
    "retailer": (shipped("retailer"), "po_date", "invoiced"),
    "distributor": (shipped("distributor"), "po_date", "invoiced"),
    "small_account": (shipped("small_account"), "po_date", "invoiced"),
    "amazon": ("raw.amazon_orders", "order_date", "total_value"),
    "own_site": ("raw.shopify_orders", "created_at", "subtotal"),
}

#: What the rest of the suite reads that later units write: each a named failing assertion in the world run,
#: removed in the commit that lands its input (plan U7's first-green table).
OWED = (
    "U10: own-site orders by order type; net catalogue growth (A1.10); scan revenue on A1.04's identity",
    "U11: the deduction rate on A4.01, the filing rate on A4.06 by count and dollar, the write-off on A4.09; A1.11's "
    "ceiling search",
)


def ladder_rates(bundle) -> list[float]:
    """A1.02's rate for each window year, read off A1.01's ladder: y1 on the window start, then year on year."""
    gross = list(bundle.constant("group9_ledger", "GROSS"))
    prev = [bundle.constant("group9_ledger", "GROSS_PRE")] + gross[:-1]
    return [g / p - 1 for g, p in zip(gross, prev)]


#: each channel's accounts in group 9's SHARE (A5.38); the two consumer channels read group 9's own dollars
WHOLESALE_CHANNEL = {"retailer": ("Walmart", "Kroger", "WF", "Regional", "Sprouts", "Costco"),
                     "distributor": ("UNFI", "KeHE", "DPI"), "small_account": ("small",)}
CONSUMER_CHANNEL = {"amazon": "amazon_dollars", "own_site": "own_site_dollars"}


def channel_dollars(bundle, channel: str) -> list[float]:
    """The channel's registered dollars by window year: the ladder through A5.38's shares, or A8.01's and A11.01's."""
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    years = range(len(g9("GROSS")))
    if channel in CONSUMER_CHANNEL:
        return [g9(CONSUMER_CHANNEL[channel])(t) for t in years]
    return [g9("GROSS")[t] * 1e6 * (1 - g9("S_DTC")) * sum(g9("SHARE")[a][t] for a in WHOLESALE_CHANNEL[channel]) / 100
            for t in years]


def channel_rates(bundle, channel: str) -> list[float]:
    """The channel's own registered growth by window year; the first is the ladder's, no channel having a window
    start of its own (ruled by the reviewer, 2026-12-17: small accounts shrink in y2, own site grows 6% in y3)."""
    d = channel_dollars(bundle, channel)
    return ladder_rates(bundle)[:1] + [now / prev - 1 for prev, now in zip(d, d[1:])]


def flat_years(channel: str, dollars: dict, rates: list[float], years=WINDOW) -> list[str]:
    """Each window year a channel has no revenue, and each year after the first whose growth sits closer to flat
    than to `rates`' for that year, the channel's own (channel_rates). The first window year has no prior year inside
    a channel's own series, so its growth is the whole-company ladder's (A1.01's window start), owed with the
    ladder's tolerance."""
    bad = [f"{channel}: no revenue in {y}" for y in years if not dollars.get(y)]
    for i, y in enumerate(years[1:], start=1):
        prev, now = dollars.get(years[i - 1]), dollars.get(y)
        if not prev or not now:
            continue
        growth, rate = now / prev - 1, rates[i]
        if abs(growth) <= abs(growth - rate):
            bad.append(f"{channel}: {y} grew {growth:+.1%}, closer to flat than to its registered {rate:.1%}")
    return bad


def counterfactual_paths(bundle) -> tuple[list[float], list[float]]:
    """(the registered ladder, the same company had it held A1.02's first-year rate all window), $M by window year."""
    actual = list(bundle.constant("group9_ledger", "GROSS"))
    first, path = ladder_rates(bundle)[0], [actual[0]]
    for _ in actual[1:]:
        path.append(path[-1] * (1 + first))
    return actual, path


def counterfactual_deltas(bundle) -> dict:
    """What the slowdown cost, $M: at the window's last year and over the whole window, from the two paths."""
    gap = [c - a for a, c in zip(*counterfactual_paths(bundle))]
    return {"window_end": gap[-1], "cumulative": sum(gap)}


def forbidden_constants(src: str) -> list[str]:
    """The FORBIDDEN names the character block assigns at module level."""
    names = set()
    for node in ast.parse(src).body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        names |= {t.id for t in targets if isinstance(t, ast.Name)}
    return sorted(names & set(FORBIDDEN))


def read_channel(conn, channel: str) -> dict:
    """{window year: dollars} for one channel."""
    table, day, dollars = CHANNELS[channel]
    with conn.cursor() as cur:
        cur.execute(f"select extract(year from {day})::int, sum({dollars}) from {table} "
                    f"where extract(year from {day}) between %s and %s group by 1", (WINDOW[0], WINDOW[-1]))
        return {y: float(v) for y, v in cur.fetchall() if v is not None}
