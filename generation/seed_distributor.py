"""Seed generator for the distributor pipeline.

Tables generated (50 SKUs, 3-year window):
  - distributor_orders (~9,000 orders)
  - distributor_order_lines (~40,000 lines)
  - sku_distributors (the sizes each distributor orders)
  - distributor_shipments (~9,000)
  - distributor_shipment_lines (~40,000)
  - distributor_remittances (~110)
  - distributor_deductions (~2,500)
  - distributor_disputes (~470)
  - distributor_chargebacks (~670)

Requires seed_shared.py to have been run first (distributors, products exist).

Usage:
    python generation/seed_distributor.py
"""
from __future__ import annotations

import io
import psycopg2
import psycopg2.extras
from collections import defaultdict
from datetime import date, timedelta

import realism_bundle
import seed_assessment
import seed_plant_hold
import seed_plant_stockouts
import seed_deductions
import seed_item_setup
import seed_lot_errors
import seed_over_settlement
import seed_remittance_residual
import seed_over_ship
import seed_payment_carry
import seed_payment_days
import seed_po_revisions as po
import seed_trade_claims
from seed_ladder import CENTS, SHARE_ACCOUNT, account_targets, cents
from seed_orders import wholesale_orders
from truth_writer import populate_truth
from seed_config import (
    ALL_SKUS, DATABASE_URL, DISTRIBUTORS, CARRIERS,
    DISPUTE_OUTCOMES,
    WINDOW_START, WINDOW_END, init_rng, wholesale_price,
    compute_defect_profile,
    FULFILLMENT_SEED,
    EVIDENCE_DQ_STRONG_MIN,
                trade_rate, REMITTANCE_RESIDUAL_TARGET, REMITTANCE_SEED,
)


COPY_CHUNK_SIZE = 50_000

def copy_rows(cur, table: str, columns: list[str], rows: list[tuple]):
    cols = ", ".join(columns)
    sql = f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT text, NULL '\\N')"
    for start in range(0, len(rows), COPY_CHUNK_SIZE):
        chunk = rows[start:start + COPY_CHUNK_SIZE]
        buf = io.StringIO()
        for row in chunk:
            line = "\t".join("\\N" if v is None else str(v) for v in row)
            buf.write(line + "\n")
        buf.seek(0)
        cur.copy_expert(sql, buf)


# distributor_id -> seed_config key (fill targets)
DISTRIBUTOR_KEY = {
    "DIST-UNFI": "unfi",
    "DIST-KEHE": "kehe",
    "DIST-DPI": "dpi",
}

def generate_orders_and_lines(plan):
    """Distributor orders and their lines from seed_po_revisions, [(account, Order)] in date order, at their current
    units: a cancelled line stays, at none."""
    orders, lines = [], []
    for num, (did, o) in enumerate(plan, 1):
        order_id = f"DO-{num:06d}"
        rows = []
        for ln in o.lines:
            unit_price = wholesale_price(did, ln.sku, o.day)   # A3.04/A3.05
            rows.append((order_id, ln.sku, ln.current, unit_price, round(ln.current * unit_price, 2)))
        orders.append((order_id, did, f"DPO-{did[-4:]}-{num:06d}", str(o.day),
                       sum(r[2] for r in rows), round(sum(r[4] for r in rows), 2)))
        lines.extend(rows)
    return orders, lines


def generate_shipments(rng, orders, lives, fill_rng, defect, eligible_share):
    """One shipment per order, shorted per-line by the causal model.

    Main-rng draws keep their original count and order; the two timing
    draws are dummies, since `lives`, each order's
    seed_po_revisions.Order, sets its dates (A5.06, A5.11).
    units_shipped comes from the per-line allocation on the isolated
    fill_rng = Random(FULFILLMENT_SEED + 10) stream. A cancelled order
    or line is drawn like any other, so it moves no other order's fill,
    and is not returned.
    """
    shipments = []
    shipment_lines = []
    empty = 0

    for i, (order, o) in enumerate(zip(orders, lives)):
        order_id = order[0]
        dist_key = DISTRIBUTOR_KEY[order[1]]
        po_date = date.fromisoformat(order[3])
        rng.randint(1, 4)
        rng.randint(2, 10)
        carrier = rng.choice(CARRIERS)

        # U10, A5.21: a line ships none of a size out at the plant in its PO date's week, all of it otherwise; its reason
        # is drawn either way, so the calendar moves no other line's
        order_line_rows = []
        for ln in o.lines:
            sku, units = ln.sku, ln.planned
            cause = seed_plant_stockouts.reason(fill_rng)
            out = seed_plant_stockouts.out(sku, po_date)
            sent = 0 if out else seed_over_ship.shipped(order_id, sku, units)      # U11: over, or short while a load is out
            order_line_rows.append([sku, units, sent, cause if sent < units else None, ln.original, ln.cancelled])
        if o.cancel:
            continue
        order_line_rows = [l[:5] for l in order_line_rows if not l[5]]

        units_shipped = sum(l[2] for l in order_line_rows)
        if not units_shipped:   # every size out at the plant: nothing leaves the dock, the lines stand as fill failures
            empty += 1
            continue
        shipment_id = f"DS-{i+1:06d}"

        shipments.append((
            shipment_id, order_id, str(o.ship),
            str(o.arrives) if o.arrives <= WINDOW_END else None,
            carrier, units_shipped,
        ))
        for sku, units, shipped, reason, original in order_line_rows:
            shipment_lines.append((shipment_id, sku, units, shipped, reason, original))

    print(f"  POs with every size out at the plant, so no shipment: {empty}")
    return shipments, shipment_lines


def generate_remittances(rng, orders, billed, shipped):
    """Each remittance pays what its month's orders shipped and were invoiced (`billed`, order -> $; A1.01 is shipped
    and invoiced gross, owner 2026-12-21), on A9.11's day (seed_payment_days; `shipped`, order -> ship day). A month not paid
    inside the window keeps its number and its draws, and has no row. Legacy rng draws preserved verbatim (stream preservation). The
    deduction_rate draw is a dummy — Group E replaces the amounts with
    causal reconstruction in finalize_remittances. Returns rem_meta
    mapping rem_id -> (distributor_id, year, month)."""
    by_dist_month = defaultdict(list)
    for order in orders:
        dist_id = order[1]
        po_date = date.fromisoformat(order[3])
        month_key = (dist_id, po_date.year, po_date.month)
        by_dist_month[month_key].append(order)

    remittances = []
    rem_num = 0
    remittance_order_map = {}
    rem_meta = {}

    for (did, year, month), month_orders in sorted(by_dist_month.items()):
        rem_num += 1
        rem_id = f"DREM-{rem_num:04d}"
        gross = sum(billed.get(o[0], 0.0) for o in month_orders)
        deduction_rate = rng.uniform(0.05, 0.12)
        total_ded = round(gross * deduction_rate, 2)
        net = round(gross - total_ded, 2)
        rng.randint(28, 60)   # the old payment day's draw, kept so the stream holds
        received = seed_payment_days.received(did, month_orders, billed, shipped)
        if received is None:
            continue

        remittances.append((
            rem_id, did, str(received),
            round(gross, 2), round(net, 2), total_ded,
        ))
        rem_meta[rem_id] = (did, year, month)
        for o in month_orders:
            remittance_order_map[o[0]] = rem_id

    return remittances, remittance_order_map, rem_meta


def finalize_remittances(rem_rng, legacy_rows, rem_meta, deductions, chargebacks):
    """Group E: causal remittance reconstruction (§3.3) — distributor.

    Same constraints as retailer finalize_remittances (see seed_retailer.py).
    Distributor deduction amount is at index [5], chargeback amount at [4].
    """
    raised, cb_of, worked, payments = defaultdict(list), defaultdict(list), [], []
    ded_by_rem = defaultdict(float)
    for d in deductions:
        if d[3]:
            ded_by_rem[d[3]] += float(d[5])
            raised[d[3]].append(seed_payment_carry.Item(d[6], (d[2], d[4]), cents(float(d[5])), "deduction", d))

    cb_by_pm = defaultdict(float)
    for cb in chargebacks:
        cb_by_pm[(cb[1], cb[0])] += float(cb[4])
        cb_of[cb[1], cb[0]].append(cb)

    final = []
    agg_known = 0.0
    agg_shortfall = 0.0
    drawn = 0

    for row in legacy_rows:
        rem_id, dist_id = row[0], row[1]
        received_date = row[2]
        gross = float(row[3])

        did, year, month = rem_meta[rem_id]
        key = DISTRIBUTOR_KEY[dist_id]

        itemized = round(max(0.0, ded_by_rem.get(rem_id, 0.0)), 2)
        trade = round(max(0.0, trade_rate(key, year - WINDOW_START.year) * gross), 2)   # A11.29's card
        month_str = str(date(year, month, 1))
        cb = round(max(0.0, cb_by_pm.get((dist_id, month_str), 0.0)), 2)
        known = itemized + trade + cb

        while drawn < int(rem_id.split("-")[1]):   # a payment not written still has its draw, so no other payment's moves
            drawn += 1
            r_raw = rem_rng.gauss(REMITTANCE_RESIDUAL_TARGET, 0.005)
        r = max(0.01, min(0.03, r_raw))
        # once A4.19's is on, the residual is a part of the lines and is named after they are numbered: nothing goes on top of them
        timing_residual = round(known * r / (1.0 - r), 2) if known > 0 and not seed_remittance_residual.RESIDUAL_ON else 0.0
        timing_residual = max(0.0, timing_residual)

        worked.append((row, itemized, trade, cb, timing_residual))
        payments.append(seed_payment_carry.Payment(received_date, rem_id, dist_id, cents(gross) - cents(trade) - cents(timing_residual)))
        raised[rem_id] += [seed_payment_carry.Item(str(x[0]), (str(x[2]), str(x[3])), cents(float(x[4])), "chargeback", x) for x in cb_of[dist_id, month_str]]

    # what does not fit on a payment goes on the next (seed_payment_carry), and its trade is never the line that gives way
    carried = seed_payment_carry.carries(payments, raised)
    more_itemized, more_cb = (seed_payment_carry.moved(carried, kind) for kind in ("deduction", "chargeback"))
    for row, itemized, trade, cb, timing_residual in worked:
        rem_id, dist_id, received_date = row[:3]
        gross = float(row[3])
        if rem_id in more_itemized:
            itemized = round(itemized + more_itemized[rem_id], 2)
        if rem_id in more_cb:
            cb = round(cb + more_cb[rem_id], 2)
        total_deductions = round(itemized + trade + cb + timing_residual, 2)
        net = round(gross - total_deductions, 2)

        agg_known += (itemized + trade + cb)
        agg_shortfall += total_deductions

        final.append((
            rem_id, dist_id, received_date,
            round(gross, 2), net, total_deductions,
            trade, cb, timing_residual,
        ))

    return final, agg_known, agg_shortfall, carried


def generate_deductions(rng, orders, remittance_map):
    """The old random draw. The caller keeps only its promo billbacks (seed_deductions.KEPT), until U11 writes the trade
    claims; shipment events and bucket 3's own draw (seed_deductions) write the rest.
    """
    dist_ded_types = ["short_ship", "pricing_error", "promo_billback", "damaged", "late_delivery"]
    deductions = []
    ded_num = 0

    for order in orders:
        if rng.random() > 0.20:
            continue
        order_id = order[0]
        dist_id = order[1]
        po_date = date.fromisoformat(order[3])
        order_value = float(order[5])
        rem_id = remittance_map.get(order_id)

        n_deds = rng.choices([1, 2], weights=[80, 20])[0]
        for _ in range(n_deds):
            ded_num += 1
            ded_type = rng.choice(dist_ded_types)
            amount = round(order_value * rng.uniform(0.02, 0.10), 2)
            ded_date = po_date + timedelta(days=rng.randint(20, 50))
            if ded_date > WINDOW_END:
                continue

            deductions.append((
                f"DD-{ded_num:06d}", dist_id, order_id, rem_id,
                ded_type, amount, str(ded_date),
            ))

    return deductions


def generate_disputes(rng, deductions):
    disputes = []
    disp_num = 0

    for ded in deductions:
        if rng.random() > 0.35:
            continue
        disp_num += 1
        ded_date = date.fromisoformat(ded[6])
        filed = ded_date + timedelta(days=rng.randint(3, 25))
        if filed > WINDOW_END:
            continue

        outcome = rng.choices(DISPUTE_OUTCOMES, weights=[25, 30, 30, 15])[0]
        ded_amount = float(ded[5])
        if outcome == "won":
            recovered = ded_amount
        elif outcome == "partial":
            recovered = round(ded_amount * rng.uniform(0.25, 0.70), 2)
        elif outcome == "pending":
            recovered = None
        else:
            recovered = 0.0

        closed = None
        if outcome != "pending":
            closed = filed + timedelta(days=rng.randint(14, 75))
            if closed > WINDOW_END:
                closed = None

        labor = round(rng.uniform(0.25, 3.0), 2)

        disputes.append((
            f"DDISP-{disp_num:05d}", ded[0], str(filed),
            outcome, recovered, str(closed) if closed else None, labor,
        ))

    return disputes


def standing_pos(cur) -> list:
    """[(account, seed_po_revisions.Order)]: the distributors' POs as they stand after every revision, before any ships."""
    plan = po.wholesale(wholesale_orders(cur, [d["distributor_id"] for d in DISTRIBUTORS], wholesale_price),
                        wholesale_price)
    seed_plant_hold.apply("distributor", [o for _, o in plan])  # A10.07's cuts, once the plant's calendar has settled them
    return plan


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    rng = init_rng(seed=200)

    print("\nGenerating distributor orders and lines...")
    plan = standing_pos(cur)
    lives = [o for _, o in plan]
    orders, lines = generate_orders_and_lines(plan)
    copy_rows(cur, "raw.distributor_orders",
              ["order_id", "distributor_id", "po_number", "po_date",
               "total_units", "total_value", "requested_ship_date",
               "order_status", "cancelled_date", "cancelled_by"],
              [(*row, str(o.requested), *o.columns) for row, o in zip(orders, lives)])
    print(f"  distributor_orders: {len(orders)} rows")

    copy_rows(cur, "raw.distributor_order_lines",
              ["order_id", "sku", "units_ordered", "unit_price", "line_total",
               "units_originally_requested", "units_current", "units_acknowledged", "revision_count", "is_cancelled"],
              [(*row, *ln.columns) for row, ln in zip(lines, [ln for o in lives for ln in o.lines])])
    print(f"  distributor_order_lines: {len(lines)} rows")
    print("\n".join(po.report([(SHARE_ACCOUNT[account], o) for account, o in plan], realism_bundle.load())))

    account = {o[0]: o[1] for o in orders}
    listed = sorted({(l[1], account[l[0]]) for l in lines})      # a distributor carries what it orders
    copy_rows(cur, "raw.sku_distributors", ["sku", "distributor_id"], listed)
    print(f"  sku_distributors: {len(listed)} rows")

    print("Generating shipments...")
    # Isolated fulfillment stream (design §6.2); offset from the retailer
    # pipeline's sub-streams so the channels never share a sequence.
    fill_rng = init_rng(FULFILLMENT_SEED + 10)
    defect = compute_defect_profile()
    eligible_share = sum(defect[l[1]]["quality_score"] < EVIDENCE_DQ_STRONG_MIN for l in lines) / len(lines)

    shipments, shipment_lines = generate_shipments(
        rng, orders, lives, fill_rng, defect, eligible_share)
    copy_rows(cur, "raw.distributor_shipments",
              ["shipment_id", "order_id", "ship_date", "delivery_date",
               "carrier", "units_shipped"],
              shipments)
    print(f"  distributor_shipments: {len(shipments)} rows")

    copy_rows(cur, "raw.distributor_shipment_lines",
              ["shipment_id", "sku", "units_ordered", "units_shipped",
               "shortfall_reason", "units_originally_requested"],
              shipment_lines)
    print(f"  distributor_shipment_lines: {len(shipment_lines)} rows")

    lines_by_shipment = defaultdict(list)
    for sid, sku, units_ordered, units_shipped, reason, _original in shipment_lines:
        lines_by_shipment[sid].append((sku, units_ordered, units_shipped, reason))
    price_by_order_sku = {(order_id, sku): price
                          for order_id, sku, _units, price, _total in lines}

    # the lines shipped under a setup error, charged on their own streams; then the revisions, whose data_defect rows need a charged error
    label_cb = seed_item_setup.charges(seed_item_setup.by_pair(plan), account, shipments, lines_by_shipment, realism_bundle.load())
    po.name_the_causes(plan, {(c.account, c.sku) for c in label_cb})
    revisions = po.table_rows("distributor_order_id", [(row[0], o) for row, o in zip(orders, lives)])
    copy_rows(cur, "raw.po_revisions", po.COLUMNS, revisions)
    print(f"  po_revisions, distributors: {len(revisions)} rows")

    # what each order shipped and was invoiced, to the cent: its remittance's gross, A11.29's trade and A4.01's pool
    # are drawn on it (owner, 2026-12-21: A1.01 is shipped and invoiced gross)
    billed_value = defaultdict(float)
    for s in shipments:
        for sku, uo, us, _r in lines_by_shipment[s[0]]:
            billed_value[s[1]] += cents(seed_over_ship.invoiced(us, uo) * price_by_order_sku[(s[1], sku)]) / CENTS

    # A11.29's card on what each order invoiced: accrued, not taken (owner queue 20261223-2140, ruled by the reviewer). The orders were written
    # before anything shipped, so their trade follows here
    accrued = seed_over_settlement.accrued(orders, billed_value, lambda a, y: trade_rate(DISTRIBUTOR_KEY[a], y - WINDOW_START.year))
    psycopg2.extras.execute_values(cur, """UPDATE raw.distributor_orders AS o SET trade_allowance = v.trade::numeric
           FROM (VALUES %s) AS v (trade, id) WHERE o.order_id = v.id""", [(t, o) for o, t in accrued.items()])

    print("Generating remittance skeletons...")
    legacy_remittances, rem_map, rem_meta = generate_remittances(rng, orders, billed_value, {s[1]: s[2] for s in shipments})
    skeleton_rows = [
        (r[0], r[1], r[2], r[3], r[4], r[5], 0, 0, 0)
        for r in legacy_remittances
    ]
    copy_rows(cur, "raw.distributor_remittances",
              ["remittance_id", "distributor_id", "received_date",
               "gross_amount", "net_amount", "total_deductions",
               "trade_allowance", "chargebacks_applied", "timing_residual"],
              skeleton_rows)
    print(f"  remittance skeletons: {len(legacy_remittances)} (placeholder amounts; finalized in Group E)")

    # ── Group C2: causal distributor money tables ────────────────────
    # Every legacy generator below still runs on the main rng with its
    # ORIGINAL input list, so the seed=200 stream stays byte-stable.
    # The causal replacement happens in what gets WRITTEN: legacy
    # short_ship/late_delivery rows (and the disputes attached to those
    # deductions) are filtered out and the event-driven rows ride
    # seed_assessment's streams.

    print("Generating deductions...")
    legacy_deductions = generate_deductions(rng, orders, rem_map)
    billed = {s[1] for s in shipments}   # a cancelled PO is drawn on, and deducts nothing
    # the old random billbacks stop when the trade claims start (seed_trade_claims, off)
    kept_deductions = [] if seed_trade_claims.CLAIMS_ON else [d for d in legacy_deductions if d[4] in seed_deductions.KEPT and d[2] in billed]
    po_year = {o[0]: int(o[3][:4]) for o in orders}
    invoiced = defaultdict(float)
    for order_id, v in billed_value.items():
        invoiced[po_year[order_id]] += v
    bundle = realism_bundle.load()
    pool_base = seed_deductions.pool_base(invoiced, seed_deductions.online_gross(cur, bundle), "distributor", bundle)
    # what the distributors charge for each load (U11, seed_assessment). None of them has a schedule for a late one
    loads = seed_assessment.loads(shipments, lines_by_shipment, {row[0]: (row[1], o.late) for row, o in zip(orders, lives)}, price_by_order_sku)
    fines = seed_assessment.short_fines(loads, bundle)
    misprint_cb = seed_lot_errors.charges(loads, {(c.shipment_id, c.sku) for c in label_cb}, bundle)      # off (slice 13)
    # the plant's short lines, one deduction each, inside A4.01's pool before any other row is placed beside them (owner,
    # 2026-12-21: inside the pool, not on top of it). The fines are not rescaled and take none of this budget (ruling 20261223-1456)
    shorted = seed_assessment.short_pays(loads)
    pooled = seed_deductions.in_pool([(c.day, c.amount) for c in shorted], pool_base, bundle)

    def claimed(c, amount):
        return (None, c.load.account, c.load.order_id, rem_map.get(c.load.order_id), seed_assessment.DEDUCTED_AS[c.reason], amount, str(c.day))
    spoiled = seed_assessment.damages(loads, bundle)
    counted = seed_assessment.miscounts(loads, "distributor", bundle, {(c.load.shipment_id, c.sku) for c in spoiled})
    aged = seed_assessment.short_dated(loads, seed_lot_errors.filled(), bundle)       # slice 6b
    behind = [(claimed(c, c.amount), c) for c in spoiled + counted + seed_assessment.overage_fees(loads, bundle) + aged if c.amount]      # the claims an error stands behind
    seed_assessment.check_days(fines, shorted + [c for _, c in behind])
    others = kept_deductions + [claimed(c, v) for c, v in zip(shorted, pooled) if v] + [d for d, _ in behind]
    ship_day = {s[1]: date.fromisoformat(s[2]) for s in shipments}
    names = seed_deductions.order_names((o[0], o[1], o[3]) for o in orders)
    placed_on = [(o[0], date.fromisoformat(o[3]), ship_day[o[0]], billed_value[o[0]], names[o[0]]) for o in orders if o[0] in ship_day]

    def drawn(rows):
        return [(None, account[order_id], order_id, rem_map.get(order_id), kind, amount, str(day)) for order_id, kind, amount, day in rows]
    charged = ([(d[2], d[4], float(d[5])) for d in others]
               + [(f.load.order_id, seed_assessment.TYPE[f.reason], f.amount) for f in fines]
               + [(c.order_id, seed_lot_errors.CHARGE_TYPE, c.amount) for c in misprint_cb])
    real = seed_assessment.happened(loads, spoiled + counted + aged, fines=fines) | seed_lot_errors.happened(loads)
    structural = drawn(seed_deductions.structural(init_rng(seed_deductions.DISTRIBUTOR_SEED), placed_on, charged, real, pool_base, bundle))
    spent = defaultdict(float)
    for order_id, _, amount in charged + [(d[2], d[4], d[5]) for d in structural]:
        spent[order_id] += amount
    own = drawn(seed_assessment.own_errors(init_rng(seed_assessment.OWN_DISTRIBUTOR_SEED), placed_on, real, spent, pool_base, bundle))
    trade_claims = []            # [(deduction, claim)]: parts of the trade allowance of the payment each is taken from
    chargebacks = ([(c.month, c.account, seed_item_setup.REASON, c.sku, c.amount, c.order_id, c.shipment_id) for c in seed_lot_errors.beside(label_cb, misprint_cb)]
                   + [f.row for f in fines])

    def by_date(rows):
        return sorted(rows, key=lambda d: (d[6], d[2], d[4], d[5]))
    # ── Group E: causal remittance reconstruction (§3.3), worked out here because a claim needs its payment's allowance and moves nothing in it:
    # a claim is already in the trade allowance, and taking it again would pay it twice
    dist_rem_rng = init_rng(REMITTANCE_SEED + 10)
    final_remittances, dist_known, dist_shortfall, carried = finalize_remittances(
        dist_rem_rng, legacy_remittances, rem_meta, by_date(others + structural + own), chargebacks)
    if seed_trade_claims.CLAIMS_ON:
        trade_claims = [((None, c.account, order_id, rem, seed_trade_claims.KIND, c.amount, str(day)), c) for c, order_id, rem, day in seed_trade_claims.taken(
            cur, "distributor", orders, billed_value, {o: rem_map[o] for o in ship_day if o in rem_map}, {s[1]: {sku for sku, *_ in lines_by_shipment[s[0]]} for s in shipments},
            legacy_remittances, {row[0]: row[6] for row in final_remittances}, bundle)]
    # numbered by date across every source, so an id says nothing about which draw wrote the row
    ranked = by_date(others + structural + own + [d for d, _ in trade_claims])
    number = {id(d): f"DD-{n:06d}" for n, d in enumerate(ranked, 1)}
    # the payments were worked out before the ids: a deduction one of them could not hold names the payment that took it
    carried = seed_payment_carry.numbered(carried, number)
    deductions = seed_payment_carry.where_taken([(number[id(d)], *d[1:]) for d in ranked], carried)
    copy_rows(cur, "raw.distributor_deductions",
              ["deduction_id", "distributor_id", "order_id", "remittance_id",
               "deduction_type", "amount", "deduction_date"],
              deductions)
    print(f"  distributor_deductions: {len(deductions)} rows")    # never by source: what is left over would count the distributors' errors
    populate_truth(conn, "deduction_errors", seed_assessment.TRUTH_COLUMNS,
                   [(number[id(d)], "distributor", d[4], d[6], None, None) for d in own]
                   + [(number[id(d)], "distributor", reason, d[6], None, None) for d, c in trade_claims for reason in c.reasons]
                   + [(number[id(d)], seed_assessment.BEHIND.get(c.reason, "distributor"), c.reason, str(c.occurred),
                       c.load.shipment_id, c.sku) for d, c in behind])
    populate_truth(conn, "uncharged_events", seed_assessment.UNCHARGED_COLUMNS, seed_assessment.uncharged("distributor", loads, fines, counted))

    print("Generating disputes...")
    # ── Group D: the legacy dispute generator still runs verbatim on
    # the main rng (the chargeback draws that follow depend on its
    # stream position), but its output is fully replaced: every written
    # deduction — kept legacy types and event-driven rows alike — gets
    # §2.5 evidence assembly and §2.4 tier-conditioned outcomes on
    # draws of its own (seed_disputes.draws).
    legacy_disputes = generate_disputes(rng, legacy_deductions)
    print(f"  legacy dispute stream preserved "
          f"({len(legacy_disputes)} candidate rows, replaced by Group D)")

    print("Generating chargebacks...")
    copy_rows(cur, "raw.distributor_chargebacks",
              ["month", "distributor_id", "reason", "sku", "amount", "order_id", "shipment_id"],
              chargebacks)
    print(f"  distributor_chargebacks: {len(chargebacks)} rows")

    print("Finalizing remittances (Group E)...")
    seed_payment_carry.record(conn, cur, "distributor", carried)
    seed_trade_claims.check_the_card([(d[3], d[5]) for d, _ in trade_claims], {row[0]: row[6] for row in final_remittances})
    if seed_over_settlement.OVERSETTLE_ON:      # after the check above: a claim's room is what accrued, never the excess
        final_remittances, over = seed_over_settlement.on_payments(final_remittances, rem_meta, seed_over_settlement.by_month(orders, accrued),
            ("remittance", "account", "day", "gross", "net", "deductions", "trade"))
        dist_known, dist_shortfall = dist_known + over, dist_shortfall + over
    if seed_remittance_residual.RESIDUAL_ON:      # it moves no dollar: the lines, the fines and the net above stand
        keys = seed_deductions.deduction_keys(names, ((d[0], d[2], d[4], d[6], d[5]) for d in deductions))
        lumps, split = seed_remittance_residual.lumps(
            [(row[0], row[1], str(date(*rem_meta[row[0]][1:], 1)), row[3]) for row in final_remittances],
            [(keys[d[0]], d[1], d[3], d[4], d[5], d[6]) for d in deductions], seed_payment_carry.fines(chargebacks, carried, rem_meta), bundle)
        final_remittances = [(*row[:-1], lumps[row[0]]) for row in final_remittances]
        populate_truth(conn, seed_remittance_residual.TRUTH_TABLE, seed_remittance_residual.TRUTH_COLUMNS, split)
    # One statement, not one per row (bulk write, owner 2026-12-17); the same values land in the same columns.
    psycopg2.extras.execute_values(cur, """UPDATE raw.distributor_remittances AS r
           SET net_amount = v.net::numeric, total_deductions = v.ded::numeric,
               trade_allowance = v.trade::numeric, chargebacks_applied = v.cb::numeric,
               timing_residual = v.resid::numeric
           FROM (VALUES %s) AS v (net, ded, trade, cb, resid, id)
           WHERE r.remittance_id = v.id""",
        [(row[4], row[5], row[6], row[7], row[8], row[0]) for row in final_remittances])
    dist_classif = dist_known / dist_shortfall * 100 if dist_shortfall > 0 else 100
    dist_residual_pct = (dist_shortfall - dist_known) / dist_shortfall * 100 if dist_shortfall > 0 else 0
    print(f"  distributor_remittances: {len(final_remittances)} rows")
    if seed_remittance_residual.RESIDUAL_ON:
        gross = sum(row[3] for row in final_remittances)
        print(f"\n  === Residual: {sum(lumps.values()) / gross:.2%} of remittance gross (A4.19: 1.5 to 2.5%), inside the lines ===\n")
    else:
        print(f"\n  === Classification rate: {dist_classif:.2f}% (target >=97%) ===")
        print(f"  === Residual: {dist_residual_pct:.2f}% of shortfall (target 1-3%) ===\n")

    conn.commit()
    print("\nDistributor pipeline committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
