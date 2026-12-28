"""truth.consequence_chains: what each missed target leads to (plan U10; A10.02, A10.04, A10.07, A10.12; ruling 20261225-2130, for owner review).

It runs last, on the built world, and writes truth alone: raw holds the orders, the invoices and nothing of a review. A breach is worked out
here from the built orders and paid dates, never listed. A run of quarters below an account's drop line in A10.02 is one breach:

- Whole Foods and Sprouts: a delist review, the consequence A10.02 prints, dated up to half a year after the breach is complete (A7.10: two
  reviews a year). It may fall after the window. The orders do not move: A10.04 names the migration to the distributor, already in A5.38.
- A supplier: A10.07's priority loss and late fee, each on the day its own oldest unpaid bill reaches the line, then the credit hold and the release
  on the ledger's days, the ones production stops on: "the hold falls on every supplier the same day". Costing bills by the run, so a supplier's own
  bill may reach the hold's line a day or two into it; one that never does, or does outside it, stops the build. A payment run that pays part can take
  its bills back under the line; if they reach it again inside the same hold, that breach gets a chain of its own, which ends in the same release and names
  the same hold (owner, 2026-12-28), so a hold is recorded once a supplier. Cash in advance is a stage only where the first
  bill after the release was paid the day it was raised.
- Costco (A10.05, A10.09; ruling 20261227-1100): "not renewed" at the window's end, in every world, because its dollars a club-week are under the
  band. That chain is A10.05's own: no line of A10.02 carries its metric, so it answers no check. Where the last rotation alone is under A10.02's
  sell-through line, a second chain says "no re-order", the same event. An earlier rotation under the line gets no chain, and the check fails.
- Walmart, Kroger, UNFI and KeHE: no built world crosses their lines, and the pinned trial draws none at Walmart. One that did stops the build.

`cause` is worked out too (ruling 20261226-1730). Two things are undone, each alone and then together: truth.hold_moves, and the lines disaster 1 cut and left
unshipped, which the script names (raw's reason code is the same for both). The breach is the one's whose undoing alone clears its quarters; both are named where
either would clear it, or only the two together; where nothing does, it is the scored misses'.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

import psycopg2

import realism_bundle
import seed_case_pack
from seed_config import CLUB_FROM, DATABASE_URL, PRICE_ACCOUNT, RETAILER_OTIF_WINDOW_DAYS, WINDOW_END, WINDOW_START, keyed_rng
from seed_ladder import PERCENT, SHARE_ACCOUNT
from seed_orders import TRANSIT
from seed_retailer import RETAILER_KEY
from truth_writer import populate_truth

#: The window's last day. WINDOW_END is two days on, in a quarter nothing is judged in.
LAST_DAY = date(WINDOW_END.year, 1, 1) - timedelta(days=1)
REVIEW_SEED = 1050                  # when an account's review falls: a stream of its own, keyed by the account and the breach
REVIEWS_A_YEAR = 2                  # A7.10: Whole Foods and Sprouts review twice a year
YEAR_DAYS, WEEK_DAYS = 365, 7
QUARTER_MONTHS, PAST_A_QUARTER = 3, 95    # days that carry a quarter's first day into the next one's first month
SPANS = {"two consecutive quarters": (2, "quarter"), "two quarters": (2, "quarter"), "eight weeks": (8, "week"),
         "at the annual review": (1, "year")}      # A10.02's words, as periods running
FAR = 10**6                         # days ahead no change is ever made: it always counts, or never does
SCORED = ("fill", "in-full")
REVIEWED = ("Whole Foods", "Sprouts")
REVIEW = "delist review"
HOLD, MISSES = "co-packer hold: allocation shortage", "scored misses"
DISASTER = "case-pack disaster: allocation shortage"
BOTH = f"{HOLD}; {DISASTER}"
CASH = "bills paid late: part-held AP runs"
SAME_HOLD = f"{CASH}; the same hold as this supplier's breach before"
CLUB = "RET-COSTCO"
ROTATION_WEEKS, REVIEW_WEEK = 12, 10        # A10.05: a rotation's length, and the week its sell-through is read by
CLUB_BAND_LOW = 500                         # A10.05: the least a club should bring in a week, in dollars, to be renewed
CLUB_WEEK, NOT_RENEWED = "dollars per club-week", "not renewed"
COLUMNS = ("chain_id", "stage_seq", "account_id", "sku", "metric", "breach_period_start", "breach_period_end", "stage", "stage_date", "cause")

#: A line's units as its account scores them: asked for, cut, never filled, and what a retailer's early change takes out of the count (A5.18).
LINES = """
    WITH rules AS (SELECT * FROM unnest(%s::text[], %s::float[], %s::float[]) AS t (account, theirs, ours)),
    orders AS (SELECT 'retailer' AS channel, order_id, retailer_id AS account, requested_ship_date AS asked_for FROM raw.retailer_orders
        UNION ALL SELECT 'distributor', order_id, distributor_id, requested_ship_date FROM raw.distributor_orders),
    rev AS (SELECT r.*, o.account, r.days_before_requested_ship >= CASE r.initiated_by WHEN 'retailer' THEN theirs ELSE ours END AS early
        FROM public_staging.stg_po_revisions r JOIN orders o USING (channel, order_id) JOIN rules USING (account)),
    own AS (SELECT channel, order_id, sku, sum(greatest(units_before - units_after, 0)) AS cut,
            sum(greatest(units_before - units_after, 0)) FILTER (WHERE early) AS cut_early,
            sum(greatest(units_after - units_before, 0)) FILTER (WHERE early AND initiated_by = 'retailer') AS up_early
        FROM rev WHERE sku IS NOT NULL GROUP BY 1, 2, 3),
    called AS (SELECT DISTINCT ON (channel, order_id) channel, order_id, early AND reason_code <> 'late_cancel' AS resets FROM rev
        WHERE sku IS NULL AND revision_type = 'cancel_order' ORDER BY channel, order_id, revision_number)
    SELECT o.account, o.asked_for, l.order_id, l.sku, l.units_originally_requested, l.retailer_reduction + l.cinderhaven_reduction, l.fill_failure,
        coalesce(own.cut_early, 0) + CASE WHEN called.resets THEN l.retailer_reduction + l.cinderhaven_reduction - coalesce(own.cut, 0) ELSE 0 END,
        coalesce(own.up_early, 0)
    FROM public_marts.fct_po_line_reconciliation l JOIN orders o USING (channel, order_id) JOIN rules USING (account)
    LEFT JOIN own USING (channel, order_id, sku) LEFT JOIN called USING (channel, order_id) WHERE o.asked_for <= %s"""
ARRIVED = """SELECT o.retailer_id, o.requested_ship_date, s.delivery_date FROM raw.retailer_orders o JOIN raw.retailer_shipments s USING (order_id)
    WHERE s.delivery_date IS NOT NULL AND o.requested_ship_date <= %s"""
MOVES = "SELECT order_id, sku, units, again_order_id FROM truth.hold_moves WHERE channel <> 'small_account'"
#: Costco's POs, each with its place in the order they were raised: (place, PO date, day it landed, units shipped, dollars invoiced).
#: Units and dollars less what Costco sent back: its return, or more than a case over with none yet, which is on its way past the window's end.
CLUB_KEPT = """(l.units_shipped - coalesce(r.units_returned, CASE WHEN l.units_shipped - ol.units_current > p.case_pack_qty
                                                                 THEN l.units_shipped - ol.units_current ELSE 0 END))"""
CLUB_POS = f"""SELECT dense_rank() OVER (ORDER BY o.po_date, o.order_id) - 1, o.po_date, s.delivery_date, coalesce(sum({CLUB_KEPT}), 0),
        coalesce(sum({CLUB_KEPT} * ol.unit_price), 0)
    FROM raw.retailer_orders o LEFT JOIN raw.retailer_shipments s USING (order_id) LEFT JOIN raw.retailer_shipment_lines l USING (shipment_id)
    LEFT JOIN raw.retailer_order_lines ol ON ol.order_id = o.order_id AND ol.sku = l.sku LEFT JOIN raw.product_master p ON p.sku = l.sku
    LEFT JOIN raw.wholesale_returns r ON r.retailer_shipment_id = l.shipment_id AND r.sku = l.sku
    WHERE o.retailer_id = %s GROUP BY o.po_date, o.order_id, s.shipment_id, s.delivery_date ORDER BY 1, 3"""
CLUB_SOLD = """SELECT d.week_ending, sum(d.units_sold) FROM raw.scan_data d JOIN raw.stores s USING (store_id) WHERE s.retailer_id = %s GROUP BY 1"""
BILLS = "SELECT supplier_id, invoice_date, due_date, paid_date FROM costing.fct_supplier_invoices"


def rules(b) -> list[tuple]:
    """[(account id, days ahead from which its own change leaves the count, the same for a cut of Cinderhaven's)] (A5.18's readings)."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    out, read = [], {ident for _w, ident, metric, *_ in drop_lines(b) if metric in SCORED}
    for ident, a in PRICE_ACCOUNT.items():
        if ident not in read:
            continue
        theirs = float(g10("A518_CUTOFF")[a]) - mean(g10("A506_TRANSIT")[a]) if a in g10("A518_CUTOFF") else -FAR
        out.append((ident, theirs, g10("A505_LATE_DAYS") + 1 if a in g10("A110_DISTRIBUTORS") else FAR))
    return out


def period(day: date, kind: str) -> tuple[date, date]:
    """The calendar year or quarter, or the week from Monday, that `day` is in."""
    if kind == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=WEEK_DAYS - 1)
    if kind == "year":
        return date(day.year, 1, 1), date(day.year + 1, 1, 1) - timedelta(days=1)
    first = day.replace(month=day.month - (day.month - 1) % QUARTER_MONTHS, day=1)
    return first, (first + timedelta(days=PAST_A_QUARTER)).replace(day=1) - timedelta(days=1)


def drop_lines(b) -> list[tuple]:
    """[(account as A10.02 words it, its id, metric, unit, drop, duration)] of the lines the row gives a drop."""
    ids = b.constant("group10_floors", "A1002_ACCOUNT_IDS")
    rows = b.printed("group10_floors", "A10.02", b.constant("group10_floors", "A1002_LINES_LABEL"))
    return [(who, ids[who], metric, unit, drop, lasts) for who, metric, unit, _t, _tol, drop, lasts, _c in rows if drop is not None]


def undone(lines: list, moves: list, disaster: dict) -> list:
    """`lines` with the hold's moves put back: a cut's units off the line's cuts, and off what the later order was asked for. And with `disaster`'s lines put
    back, {(order, size): units cut}: the cut's units off the line's cuts, and what was left of the line shipped, since the disaster shipped none of it."""
    cut, more = defaultdict(int), defaultdict(int)
    for order, sku, units, again in moves:
        cut[order, sku] += units
        if again is not None:
            more[again, sku] += units
    return [(who, day, order, sku, asked - more[order, sku], cuts - cut[order, sku] - disaster.get((order, sku), 0), 0 if (order, sku) in disaster else failed, *rest)
            for who, day, order, sku, asked, cuts, failed, *rest in lines]


def cause(clears) -> str:
    """`clears(hold, disaster)`: is the breach gone with the hold's moves undone, the disaster's lines, or both?"""
    alone = clears(True, False), clears(False, True)
    if alone == (True, False):
        return HOLD
    if alone == (False, True):
        return DISASTER
    return BOTH if all(alone) or clears(True, True) else MISSES


def scored(lines: list, account: str, kind: str) -> dict:
    """{period: % scored in full} at one account, by the ship date it asked for."""
    sums = defaultdict(lambda: [0, 0])
    for who, day, _order, _sku, asked, cuts, failed, reset, up in lines:
        if who == account:
            total = sums[period(day, kind)]
            total[0] += cuts + failed - reset
            total[1] += asked - reset + up
    return {k: PERCENT * float(1 - missed / of) for k, (missed, of) in sums.items() if of > 0}


def on_time(ships: list, account: str, kind: str) -> dict:
    """{period: % delivered inside the account's window} at one retailer."""
    window = {r: TRANSIT[SHARE_ACCOUNT[r]][1] + RETAILER_OTIF_WINDOW_DAYS[k] for r, k in RETAILER_KEY.items()}
    n, good = defaultdict(int), defaultdict(int)
    for who, asked_for, came in ships:
        if who == account:
            n[period(asked_for, kind)] += 1
            good[period(asked_for, kind)] += came <= asked_for + timedelta(days=window[account])
    return {k: PERCENT * good[k] / n[k] for k in n}


def runs(series: dict, drop: float, need: int) -> list[list]:
    """The runs of periods below the drop, one after another in `series`, at least `need` long."""
    out, run = [], []
    for k in [*sorted(series), None]:
        if k is not None and series[k] < drop:
            run.append(k)
            continue
        if len(run) >= need:
            out.append(run)
        run = []
    return out


def review_date(account: str, metric: str, start: date, end: date) -> date:
    """The account's next review after the breach is complete: any day of the half year that holds one."""
    return end + timedelta(days=keyed_rng(REVIEW_SEED, account, metric, start).randint(1, YEAR_DAYS // REVIEWS_A_YEAR))


def account_chains(b, lines: list, ships: list, moves: list, disaster: dict) -> list[tuple]:
    """[(account, metric, breach start, breach end, [(stage, date)], cause)] for every account's breach, in A10.02's order."""
    out = []
    for who, ident, metric, unit, drop, lasts in drop_lines(b):
        if lasts not in SPANS or unit != "pct":
            continue                                   # Costco's sell-through is club_chains', and a supplier's days are supplier_chains'
        need, kind = SPANS[lasts]
        series = scored(lines, ident, kind) if metric in SCORED else on_time(ships, ident, kind)
        if not series:
            raise RuntimeError(f"{who} {metric}: no order to read")
        for run in runs(series, drop, need):
            if who not in REVIEWED:
                raise RuntimeError(f"{who} {metric}: below its drop line long enough to count, and no rule says what follows")
            start, end = run[0][0], run[-1][1]

            def clears(hold, script):
                was = scored(undone(lines, moves if hold else [], disaster if script else {}), ident, kind)
                return not runs({k: was[k] for k in run if k in was}, drop, need)
            out.append((ident, metric, start, end, [(REVIEW, review_date(ident, metric, start, end))], cause(clears)))
    return out


def club_rotations(pos: list, sold: list, depots: int) -> list[tuple]:
    """[(first day, the day week 10 ends, last day, % sold by week 10 of what was shipped to it)] of each rotation, from CLUB_POS's and CLUB_SOLD's rows.
    A delivery serves its depot until the next one there, the last until the window's end, and a rotation takes the part of its units that the days they
    share are of the days it serves (ruling 20261227-0600). tests/survivability_series.py reads the same rule in its own code, and the two are held equal."""
    after, long = LAST_DAY + timedelta(days=1), timedelta(weeks=ROTATION_WEEKS)
    opens = CLUB_FROM - timedelta(days=(CLUB_FROM.weekday() + 1) % WEEK_DAYS)     # a scan week starts on a Sunday
    served = []                                                                   # [(from, to, units)]
    for depot in range(depots):
        landed = defaultdict(float)
        for place, _raised, day, units, _dollars in pos:
            if place % depots == depot and day and units and day <= LAST_DAY:
                landed[day] += float(units)
        days = sorted(landed)
        served += [(day, to, landed[day]) for day, to in zip(days, [*days[1:], after])]
    out = []
    while opens + long <= after:
        ends, by = opens + long, opens + timedelta(weeks=REVIEW_WEEK) - timedelta(days=1)
        early = WINDOW_START if not out else opens                                # what came before the clubs open is the first rotation's
        came = sum(units * max((min(to, ends) - max(day, early)).days, 0) / (to - day).days for day, to, units in served)
        went = sum(float(n) for week, n in sold if opens <= week <= by)
        out.append((opens, by, ends - timedelta(days=1), PERCENT * went / came if came else 0.0))
        opens = ends
    return out


def club_chains(b, pos: list, sold: list) -> list[tuple]:
    """account_chains' rows for Costco: not renewed in every world, and "no re-order" where its last rotation alone is under A10.02's line."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    club_weeks = g10("costco_annual_units")()[0] * g10("CLUB_TWIN_PRICE") / g10("club_week_dollars")()       # the row's own divisor
    if sum(float(dollars) for *_, dollars in pos) / club_weeks >= CLUB_BAND_LOW:
        raise RuntimeError("Costco's dollars a club-week are not under the band, and no rule says why it did not renew")
    [(metric, drop, lasts, leads_to)] = [(m, d, t, c) for _w, m, _u, _t, _tol, d, t, c in b.printed(
        "group10_floors", "A10.02", g10("A1002_LINES_LABEL")) if g10("A1002_ACCOUNT_IDS")[_w] == CLUB]
    if lasts != f"by week {REVIEW_WEEK}":
        raise RuntimeError("A10.02's Costco line is not read by A10.05's week")
    read = club_rotations(pos, sold, g10("dcs")("Costco", LAST_DAY.year - WINDOW_START.year))
    if any(raised > read[-1][2] for _place, raised, *_ in pos):
        raise RuntimeError("Costco raised a PO after its last rotation ended, so it did not go without a re-order")
    out = [(CLUB, CLUB_WEEK, CLUB_FROM, LAST_DAY, [(NOT_RENEWED, LAST_DAY)], "dollars per club-week under the band")]
    under = [r for r in read if r[3] < drop]
    if under == read[-1:]:
        start, by, _ends, _value = read[-1]
        out.append((CLUB, metric, start, by, [(leads_to, LAST_DAY)], f"under {drop}% {lasts}: the same event as {NOT_RENEWED}"))
    return out


def days_past(bills: list) -> dict:
    """{day of the window: how many days past due the oldest unpaid of one supplier's `bills` is}. `bills` [(raised, due, paid or None)]."""
    out, day = {}, WINDOW_START
    while day <= LAST_DAY:
        out[day] = max(((day - due).days for _raised, due, paid in bills if due < day and (paid is None or paid > day)), default=0)
        day += timedelta(days=1)
    return out


def holds(b) -> dict:
    """{supplier id: (the day its hold starts, the day it is released)}: the ledger's, which seed_costing.slip_windows stops production on."""
    from seed_costing import COPACKER_ID, MATERIALS_ID  # deferred: costing loads the order planner
    found = {COPACKER_ID[role]: days for role, days in b.copack_purchases()["hold"].items()} | {MATERIALS_ID: b.materials_purchases()["hold"]}
    return {who: tuple(days) for who, days in found.items() if all(days)}


def supplier_chains(b, bills: list) -> list[tuple]:
    """account_chains' rows for each supplier whose oldest bill reaches A10.07's hold: one for each run of days at the line, the hold itself on the first."""
    fee, priority, hold = b.constant("group10_floors", "SUPPLIER_DAYS")
    [(metric, drop)] = [(m, d) for _w, _i, m, unit, d, _l in drop_lines(b) if unit == "days"]
    if drop != hold:
        raise RuntimeError("A10.02's supplier line is not A10.07's hold")
    mine, out, held, recorded = defaultdict(list), [], holds(b), set()
    for who, *bill in bills:
        mine[who].append(tuple(bill))
    for who in sorted(mine):
        past = days_past(mine[who])
        at = [d for d in past if past[d] >= hold]
        while at:
            start = at[0]
            end = next((d - timedelta(days=1) for d in past if d > start and past[d] < hold), LAST_DAY)
            before = lambda line: next((d + timedelta(days=1) for d in sorted(past, reverse=True)  # noqa: E731
                                        if d < start and past[d] < line), WINDOW_START)
            on, free = held.get(who, (None, None))
            if on is None or not on <= start <= end < free:
                raise RuntimeError(f"{who}: its bills pass the hold's line outside the ledger's hold")
            at = [d for d in at if d > end]
            if who in recorded:
                out.append((who, metric, start, end, [("release", free)], SAME_HOLD))
                continue
            recorded.add(who)
            stages = [("priority loss", before(priority)), ("late fee", before(fee)), ("credit hold", on), ("release", free)]
            after = min((x for x in mine[who] if x[0] >= free), default=None)
            if after and after[0] == after[2]:
                stages.append(("cash in advance", after[0]))
            out.append((who, metric, start, end, stages, CASH))
    if held.keys() - recorded:
        raise RuntimeError(f"{sorted(held.keys() - recorded)}: on hold in the ledger, with no bill that reaches the line")
    return out


def chain_rows(chains: list) -> list[tuple]:
    """COLUMNS' rows, a chain's stages numbered in date order."""
    return [(n, seq, who, None, metric, start, end, stage, day, cause)
            for n, (who, metric, start, end, stages, cause) in enumerate(chains, 1)
            for seq, (stage, day) in enumerate(sorted(stages, key=lambda x: x[1]), 1)]


def main():
    print("Writing what the missed targets lead to...")
    b = realism_bundle.load()
    conn = psycopg2.connect(DATABASE_URL)
    with conn.cursor() as cur:
        def rows(sql, *args):
            cur.execute(sql, args)
            return cur.fetchall()
        lines = rows(LINES, *(list(c) for c in zip(*rules(b))), LAST_DAY)
        chains = account_chains(b, lines, rows(ARRIVED, LAST_DAY), rows(MOVES), seed_case_pack.took()) + supplier_chains(b, rows(BILLS)) \
            + club_chains(b, rows(CLUB_POS, CLUB), rows(CLUB_SOLD, CLUB))
    populate_truth(conn, "consequence_chains", COLUMNS, chain_rows(chains))
    conn.commit()
    conn.close()
    print("  truth.consequence_chains: written")   # never a count (seed_all.report_truth)
