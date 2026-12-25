"""What the retailers score as in full, and A5.12's aggregate short-ship, against the built world across seeds (plan U10, for
owner review). PYTEST_DONT_REWRITE

The score is A5.18's, account by account, on the same readings the row was computed with (A518_READINGS): a retailer's change made
at or before the account's cutoff resets the order it scores; Costco resets nothing; a distributor resets every retailer change
and Cinderhaven's cuts made more than 48 hours ahead; everyone else resets every retailer change and no cut of Cinderhaven's. A
late cancel is a miss everywhere. Over-ship is never credited. Accounts are weighted by the units they first asked for.

THE TOLERANCE RULE, set before any result was computed with it: 17(a)'s, as po_terms. One seed's reading is recorded and never
failed; the mean over a run's seeds sits within z sd / sqrt(n) of the row, the six legs a family of their own.

Both readings move with Cinderhaven's own cuts (A5.12's cr), which run light until U11 writes A5.10's data_defect rows and U10
builds the co-packer hold's.

Over-ship is U11's too, so the short-ship's row nets off units the world does not yet ship.
"""
from __future__ import annotations

from fractions import Fraction

YEARS = (1, 2, 3)  # contract: not a registry value -- the window's years
FAMILY = "scored"

SQL = """
    with rules as (select * from unnest(%s::text[], %s::float[], %s::float[]) as t (account, retailer_from, ours_from)),
    orders as (select 'retailer' as channel, order_id, retailer_id as account, po_date, requested_ship_date from raw.retailer_orders
              union all select 'distributor', order_id, distributor_id, po_date, requested_ship_date from raw.distributor_orders
              union all select 'small_account', order_id, 'small', po_date, requested_ship_date from raw.small_account_orders),
    changes as (select channel, order_id, sku, account,
             case when units_before > units_after then units_before - units_after else 0 end as cut,
             case when units_after > units_before then units_after - units_before else 0 end as raised, initiated_by,
             days_before_requested_ship as ahead
        from public_staging.stg_po_revisions join orders using (channel, order_id) where sku is not null),
    credited as (select channel, order_id, sku,
             sum(cut) filter (where initiated_by = 'retailer' and ahead >= retailer_from) as rr,
             sum(raised) filter (where initiated_by = 'retailer' and ahead >= retailer_from) as ri,
             sum(cut) filter (where initiated_by = 'cinderhaven' and ahead >= ours_from) as cr
        from changes join rules using (account) group by 1, 2, 3),
    called as (select distinct on (channel, order_id) channel, order_id,
             reason_code <> 'late_cancel' and days_before_requested_ship >= case initiated_by when 'retailer' then retailer_from
                 else ours_from end as resets
        from public_staging.stg_po_revisions join orders using (channel, order_id) join rules using (account)
        where sku is null and revision_type = 'cancel_order' order by channel, order_id, revision_number),
    line as (select extract(year from o.po_date)::int - (select min(extract(year from po_date))::int from raw.retailer_orders) + 1 as y,
             o.account, r.units_originally_requested as asked, r.fill_failure as ff,
             r.retailer_reduction + r.cinderhaven_reduction as cuts, r.over_ship + r.retailer_increase as beyond,
             coalesce(c.rr, 0) + coalesce(c.cr, 0) + case when k.resets then
                 r.retailer_reduction + r.cinderhaven_reduction - coalesce(own.cut, 0) else 0 end as reset, coalesce(c.ri, 0) as reset_up
        from public_marts.fct_po_line_reconciliation r join orders o using (channel, order_id)
        left join credited c using (channel, order_id, sku) left join called k using (channel, order_id)
        left join (select channel, order_id, sku, sum(cut) as cut from changes group by 1, 2, 3) own using (channel, order_id, sku)
        where o.requested_ship_date <= '2025-12-31')
    select y, account, sum(asked), sum(cuts), sum(ff), sum(reset), sum(reset_up), sum(beyond) from line group by 1, 2"""


def rules(bundle) -> list[tuple[str, float, float]]:
    """[(account, days ahead from which a retailer's change resets the order, the same for a cut of Cinderhaven's)]."""
    from seed_config import PRICE_ACCOUNT
    g = lambda k: bundle.constant("group10_floors", k)  # noqa: E731
    never, always, out = 10**6, -10**6, [("small", -10**6, 10**6)]
    for ident, a in PRICE_ACCOUNT.items():
        if a in g("A518_CUTOFF"):
            row = (float(g("A518_CUTOFF")[a] - Fraction(sum(g("A506_TRANSIT")[a]), 2)), never)
        elif a in g("A110_DISTRIBUTORS"):
            row = (always, g("A505_LATE_DAYS") + 1)
        else:
            row = (never, never) if a == "Costco" else (always, never)
        out.append((ident, *row))
    return out


def name(kind: str, year: int) -> str:
    return f"{kind}_owed_u11[y{year}]"


def centres(bundle) -> dict[str, float]:
    """{gate: the row's %}: A5.11's scored in-full and A5.12's aggregate short-ship, whose y2 is its endpoints' midpoint."""
    first, last = bundle.printed("group10_floors", "A5.12", "A5.12's aggregate short-ship")
    full = bundle.constant("group10_floors", "INFULL")
    return {**{name("a518_scored_in_full", y): float(full[y - 1]) for y in YEARS},
            **{name("a512_short_ship", y): first + (last - first) * (y - 1) / (len(YEARS) - 1) for y in YEARS}}


def scores(rows) -> dict[str, float]:
    """{gate: the world's %} from SQL's rows: (year, account, asked, cuts, fill failure, reset units, reset increases,
    units over-shipped or added)."""
    out = {}
    for y in YEARS:
        mine = [tuple(map(float, r[2:])) for r in rows if r[0] == y]
        asked = sum(r[0] for r in mine)
        if not asked:
            raise RuntimeError(f"no order in window year {y}")
        full = sum(a * (1 - (cuts + ff - reset) / (a - reset + up)) for a, cuts, ff, reset, up, _ in mine if a)
        out[name("a518_scored_in_full", y)] = 100 * full / asked
        out[name("a512_short_ship", y)] = 100 * sum(cuts + ff - beyond for _, cuts, ff, _, _, beyond in mine) / asked
    return out


def measure(cur) -> dict[str, float]:
    import realism_bundle
    cur.execute(SQL, [list(c) for c in zip(*rules(realism_bundle.load()))])
    return scores(cur.fetchall())
